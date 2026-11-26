# Mobilitains website: migration from Django to Hugo

Status: plan, 2026-11-26.
Source: `transport-nantes/tn_web` (Django 4.2), DB dump `pg_2026-11-26.sql`, live site https://www.mobilitains.fr/.
Target: static Hugo site in this repo, deployed as Cloudflare Workers static assets.

## Goals and non-goals

Phase 1 (this plan): ship a Hugo site that reproduces today's public content and look, with
every URL that matters either served or redirected, and the Django server no longer needed for
the public site.

Phase 2 (later): rewrite stale content, prune pages, maybe restyle.  Phase 1 deliberately
does not rewrite content; it only flags it (see "Content review list").

Out of scope:

- **Mobilito** becomes its own application.  The Hugo site only has to keep `/mobilito/*`
  working during the transition (see "Cutover").
- **Mailing and email sending** move to an external service (Brevo or similar).  This plan
  specifies what we need from it (see "Mailing service requirements") and how the site links
  to it, nothing more.

## What exists today

Numbers come from the 2026-11-26 dump.  Traffic figures are human (non-bot) hits from the
`utm_utm` table, which logs every request since 2022-01; it is a usable page-view log.

### Public content in the database

| Kind (Django model) | URL | Published | Notes |
|---|---|---|---|
| Article (`TopicBlogItem`) | `/tb/t/<slug>/` | 61 slugs (of 67) | Body = up to 3 markdown blocks, 3 CTAs, header image, body image, OG/Twitter metadata. Templates `content.html` (57) and `communique_presse_1.html` (4). Versioned: servable version = latest `publication_date` per slug. Last edit 2024-06. |
| Press release (`TopicBlogPress`) | `/tb/p/<slug>/`, index `/tb/communiques-de-presse/` | 14 | 2022-06 to 2024-10. Also emailed to the press list (that part moves to the mailing service). |
| Launcher (`TopicBlogLauncher`) | home page carousel | 6 | Image + headline + teaser pointing at an article. |
| Panel (`TopicBlogPanel`) | `/tb/panel/<slug>/`, embeddable | 4 | `left-bike`, `left-car`, `left-pedestrian`, `left-tc`. |
| Mailing-list pitch (`TopicBlogMailingListPitch`) | `/tb/mlp/<slug>/` | 1 | `assemblee-generale-2022`; obsolete. |
| Email (`TopicBlogEmail`) | `/tb/e/<slug>/` | 28 | Newsletters; web view of sent emails. |
| Petition (`mailing_list.Petition`) | `/ml/petition/<slug>/` | 11 | Régionales 2021, closed in practice. ~2,900 hits / 24 months. |
| Survey (`surveys`) | `/questionnaire/...` | 6 surveys, 391 responses | Candidate questionnaires: Municipales 2020 (×2), Régionales 2021, Départementales 2021, Présidentielles 2022 (0 responses), Nationales 2024. Results pages get the most traffic after the home page (~40k hits / 24 months, much of it likely crawlers). `/questionnaire/liste/x` currently returns 500. |
| Observatoire (`geoplan`) | `/observatoire/nantes/velopolitain[...]` | 1 map, 13 layers, 17 GeoJSON snapshots | Leaflet/folium map; data last updated 2021-06-18. ~1,800 hits / 24 months. |
| Press mentions (`press`) | `/presse/` | 2 | 2021–2022. |

### Public content in Django templates (not in the DB)

- Home page `/` (`asso_tn/index.html`): launcher carousel + `item_teaser_index` for
  `ligne-johanna-rolland-pour-plus-de-mobilite` + four "mpanels" (projects, qui sommes-nous,
  newsletter signup for `general-quarterly`, volunteer).  Also served at `/index2`.
- `/l/mentions-legales`, `/l/jobs` (stale job ad), `/l/crowdfunding-2021` (stale).
- `/l/nous-contacter`: currently returns 500; footer uses a `mailto:` instead.
- `404.html`.
- Base layout `asso_tn/base_mobilitain.html`: Bootstrap 4.5 (CDN), jQuery, Font Awesome kit,
  Montserrat, `asso_tn/mobilitains.css`, Matomo (`wa.mobilitains.fr`, site 3), nav + footer
  with hard-coded links to article slugs.

### Custom markdown syntax

Article/press/panel bodies use a non-standard notation, `[[class:label]]((arg))`, parsed by
`topicblog/tn_links.py` before markdown2.  HTML in bodies is escaped, so there is no raw HTML
to worry about, and no `![]()` images.  Usage in published content:

| Class | Uses | Meaning | Hugo equivalent |
|---|---|---|---|
| `slug` | 80 | link to `/tb/t/<arg>/` | plain markdown link to the new article URL (resolved at export time) |
| `externe` | 62 | external link | plain markdown link |
| `EXTERNE` | 17 | external link styled as button with arrow | shortcode `{{< button-externe >}}` |
| `news` | 18 | embedded newsletter signup form for a list | shortcode `{{< newsletter list="..." >}}` → link/embed of the mailing-service form |
| `action` / `cta` | 12 | CTA button to an article | shortcode `{{< cta >}}` |
| `petition` | 11 | link to petition page | link to archived petition page |
| `contact` | 9 | button opening a `mailto:` with subject | shortcode `{{< contact >}}` |
| `don` | 4 | donation buttons (generic, large, membership, fixed amount) | shortcode `{{< don >}}` pointing at the donation provider |
| `panel` | 0 in published bodies | embed a panel | shortcode `{{< panel >}}` (kept because panels exist) |

24 links in bodies are absolute `https://www.mobilitains.fr/...` and 4 point at
`static.mobilitains.fr`; the exporter rewrites both to site-relative paths.

### Assets

- Static files: `static.mobilitains.fr` (production `STATIC_URL`).  Local
  `transport_nantes/static` is 102 MB, of which `asso_tn` is 91 MB (mostly large JPEGs) and
  `download/` holds PDFs (livre blanc, charte informatique, RAC, réseau vélo).
- Uploaded media: `assets.mobilitains.fr` (production `MEDIA_URL`, folders `header/`,
  `body/`, `launcher/`, `opengraph/`, `twitter/`, `photo/`, `press_mention/`).  The local
  `media/` directory is **not** a complete copy (8 header images vs 72 referenced), so media
  must be pulled from production.

### Dynamic features and their fate

| Feature | Django app | Phase 1 decision |
|---|---|---|
| Mobilito | `mobilito` | Separate application.  Keep `/mobilito/*` routed to it (or to Django until it exists). |
| Mailing-list signup, unsubscribe, preferences, petition signing | `mailing_list` | External mailing service (spec below).  Site embeds/links the service's forms. |
| Newsletter & press-release sending, open/click tracking | `topicblog` (email/press), SES | External mailing service. |
| Donations | `stripe_app` (Stripe Checkout + dj-stripe webhook), 68 donations, last 2023-06 | **Decision needed** (see below).  Site keeps `/donation/` and `/donation/<amount>/` as redirects to the provider. |
| Candidate surveys | `surveys` | Freeze: export results to static pages; no new responses. |
| Petitions | `mailing_list` | Freeze: static archive pages with text, marked closed. |
| Observatoire du Vélopolitain map | `geoplan` | Export GeoJSON to static files, render with Leaflet in Hugo.  (Or drop: data is 2021.  See decisions.) |
| Photo contest 2022 | `photo` | **Drop.** Redirect `/photo/*` to the home page. |
| Click & collect | `clickcollect` | **Drop** (already unrouted). |
| Press mentions | `press` | Fold the 2 entries into a static `/presse/` page. |
| Accounts, dashboard, admin, captcha, SES webhook | `authentication`, `dashboard`, `captcha`, `django_ses` | Drop.  No logins on a static site. |
| Request logging | `utm` | Drop; use Cloudflare Web Analytics and/or Matomo. |
| Unrouted / dev-only apps | `velopolitain_observatoire`, `open_graph`, `gom_jabbar`, `legal`, `observatoire`, `grand_nantes`, `communications` | Drop.  Spot-check `communications` and `legal` for anything public before cutover. |
| Editing UI | `topicblog` admin | Replaced by editing markdown in git. |

## Target design

### Repository layout

```
config/_default/hugo.toml      site config (lang fr, permalinks, markup, menus)
content/
  _index.md                    home
  articles/<slug>.md           from TopicBlogItem
  communiques/<slug>.md        from TopicBlogPress
  lettres/<slug>.md            from TopicBlogEmail (web archive of newsletters)
  petitions/<slug>.md          archived petitions
  questionnaires/...           archived survey results (generated)
  observatoire/velopolitain.md
  mentions-legales.md, presse.md, jobs.md, ...
data/
  launchers.yaml               home carousel
  panels/<slug>.md or yaml     panels
  redirects source (see below)
layouts/                       ported from base_mobilitain.html + topicblog templates
  _default/baseof.html, single.html, list.html
  partials/ (nav, footer, head-meta/og, hero, cta, newsletter-form, mpanels)
  shortcodes/ (cta, button-externe, contact, don, newsletter, panel)
  404.html
assets/css/mobilitains.css     processed by Hugo Pipes (fingerprinted)
static/                        PDFs, favicon, images that are not page resources
tools/export/                  one-shot exporter (Python) from Postgres to content/
wrangler.jsonc                 Cloudflare Workers static-assets config
static/_redirects, static/_headers
```

Images: put each article's images next to it as a page bundle
(`content/articles/<slug>/index.md` + images) so Hugo can resize them.  The 91 MB of
`asso_tn` JPEGs should go through Hugo image processing (multiple widths, WebP) rather than
being served at full size.  Keep originals out of the deploy if they are only used resized.

### URLs

Recommendation: clean URLs now, with 301s from every old URL, generated by the exporter.

| Old | New |
|---|---|
| `/tb/t/<slug>/` | `/<slug>/` for the nav/footer pages, `/articles/<slug>/` otherwise (or all under `/articles/`; choose once) |
| `/tb/p/<slug>/`, `/tb/communiques-de-presse/` | `/communiques/<slug>/`, `/communiques/` |
| `/tb/e/<slug>/` | `/lettres/<slug>/` |
| `/l/mentions-legales`, `/l/jobs` | `/mentions-legales/`, `/jobs/` |
| `/ml/petition/<slug>/` | `/petitions/<slug>/` |
| `/questionnaire/...` | `/questionnaires/...` (shape follows the exported result pages) |
| `/observatoire/nantes/velopolitain[/...]` | `/observatoire/velopolitain/` |
| `/donation/`, `/donation/<n>/` | donation provider URL (302) |
| `/ml/inscrire`, `/ml/newsletters-signup`, `/ml/unsub/...`, `/ml/manage/...` | mailing-service signup / preference page |
| `/photo/*`, `/l/crowdfunding-2021`, `/l/nous-contacter`, `/index2`, `/tb/mlp/*`, `/presse/admin/*`, `/auth/*`, `/d/*` | home or nearest page |

Workers static assets read `_redirects` (up to 2,000 static + 100 dynamic rules), which is
enough.  Old emails contain `/ml/unsub/newsletter/<token>` links: these must land on a page
that tells people how to unsubscribe via the new service (we cannot honour old tokens
without the database).

Alternative if we want zero risk in phase 1: keep `/tb/t/<slug>/` etc. as Hugo permalinks
and defer renaming.  This costs a second redirect pass later, so I'd only do it if the
redirect work slips.

### Look and feel

Port `base_mobilitain.html` and `topicblog/content.html` faithfully: Bootstrap 4.5, same CSS,
same nav/footer, same hero with header image, same OG/Twitter meta logic (`first_not_empty`
fallback chain becomes a Hugo partial).  Self-host Bootstrap/jQuery/fonts if convenient, but
no redesign in phase 1.  Drop the non-prod banner, CSRF cookie script and django-compressor.

Menus and footer links go in `hugo.toml` menus so they are edited in one place.

### Exporter (`tools/export/`)

A re-runnable Python script reading the Postgres dump (loaded in a throwaway container) that:

1. Selects the servable version of each slug (latest `publication_date <= now()`) for
   items, press, launchers, panels, emails.
2. Writes markdown with front matter: `title`, `slug`, `date` (first publication),
   `lastmod` (publication), `header_image`, `header_title`, `header_description`,
   `description` (social), `og_*`, `twitter_*`, `ctas: [{label, target}]`, `body_image`,
   `body_image_alt`, `aliases` not used (redirects go to `_redirects`), and `author_notes`
   as a front-matter comment field so nothing is lost.
3. Concatenates the three body blocks with the CTA shortcodes and body image in between, in
   the order `content.html` renders them.
4. Converts `[[class:label]]((arg))` to links/shortcodes per the table above, resolving
   `slug` targets to new URLs and reporting dangling slugs.
5. Normalises `\r\n`, and un-does nothing else: since source HTML was escaped, markdown is
   plain.
6. Copies referenced media into page bundles, failing loudly on missing files.
7. Exports survey results, petitions, and the observatoire GeoJSON (latest snapshot per
   layer) to content/data files.
8. Emits `_redirects` from the old→new mapping, plus a CSV of all old URLs for checking.

Run it until cutover; after cutover the markdown in git is the source of truth and the
exporter is deleted (or kept in history).

Markdown rendering differences: Django used markdown2; Hugo uses Goldmark.  Expect small
differences (lists without blank lines, underscores in words, line breaks).  Catch them with
the comparison check below rather than guessing.

## Mailing service requirements (Brevo or equivalent)

What the site and association need from the service, derived from what Django does today:

**Lists to migrate** (current subscribed counts; subscriber = latest event is `sub`):

| List | Subscribed | Keep? |
|---|---|---|
| `operation-pieton` | 115 | review |
| `elus-nantes-metropole` | 98 | yes (contacts, not opt-in newsletter: check GDPR basis) |
| `general-quarterly` (Trimestriel) | 94 | yes, main newsletter |
| `elus-region-pays-de-la-loire` | 94 | yes (as above) |
| `elus-dept-44` | 62 | yes (as above) |
| `press-general` | 49 | yes, press releases |
| `general-annonces` | 22 | merge into quarterly? |
| `ligne-johanna-rolland` | 19 | review |
| `projet-pieton`, `grande-mobilite`, `petite-mobilite`, `velopolitain` (0) | 10, 7, 6, 0 | review / merge |
| `regionales-2021-*` (11 petition lists) | 2–21 each | archive as contacts with a "signed petition X" attribute, not as live lists |
| `donors-2022`, `donors-2023` | 1, 2 | belongs with donation records |
| `test-mailing-list`, `assemblee-generale-2022` | — | drop |

**Contact data:** email, first name, last name, commune, postal code; subscription date per
list (from `mailing_list_mailinglistevent`); unsubscribes must be imported as unsubscribed /
blocklisted, not dropped.

**Must have:**

- Hosted or embeddable signup form (no server of ours), French UI, double opt-in, a CAPTCHA
  or equivalent bot protection.  Fields: email required; first/last name, commune, postal code
  optional; multiple list checkboxes on the full form; a one-field quick form for embedding
  in articles (`[[news:...]]` today, 18 places) with the list preselected.
- Hosted preference centre and one-click unsubscribe (List-Unsubscribe headers).
- Campaign editor for the quarterly newsletter and press releases, with a web-view link
  (or we publish the web version on the Hugo site under `/lettres/` and link to it).
- Sending from the mobilitains.fr domain (SPF/DKIM/DMARC) with reasonable deliverability.
- Open/click statistics per campaign (Django tracked these per recipient).
- Import of existing contacts with consent date; CSV export at any time.
- EU data hosting and a DPA (GDPR); Brevo is French, which helps.
- Free or nonprofit tier covering ~400 contacts and a few campaigns per year.

**Nice to have:** petition-style forms (if we run petitions again), segmentation by commune /
postal code, API so a later Worker could subscribe people from Mobilito.

**Site side:** a `newsletter` shortcode and the home-page panel render the service's form (or
a button to it); `/ml/*` redirects to the service's signup/preference pages.

## Hosting and deployment

- Cloudflare Worker with static assets (`wrangler.jsonc`: `assets.directory = "public"`,
  `not_found_handling = "404-page"`, `html_handling` default).  Build with a pinned Hugo
  version (extended, for image processing), deploy with `wrangler deploy`.
- `_headers`: long cache for fingerprinted CSS/JS/images, security headers equivalent to
  Django's (`X-Frame-Options: DENY`, `nosniff`, `Referrer-Policy`).
- CI (GitHub Actions or Cloudflare Workers Builds): build on push, deploy `main` to
  production, branches to preview URLs.
- `assets.mobilitains.fr` and `static.mobilitains.fr`: after cutover nothing on the new site
  needs them, but external links (press, social posts, PDFs shared directly) do.  Keep both
  hostnames serving the old files (as-is, or redirecting to new paths) for at least a year.
- Analytics: keep Matomo (`wa.mobilitains.fr`) or switch to Cloudflare Web Analytics.  Decide
  once; the partial is trivial either way.
- Bot noise: the site gets thousands of `/wp-*`, `.php`, `/.env` probes.  A static site
  makes these harmless 404s; no action needed beyond not putting a Worker in their path.

## Cutover

1. Mobilito: until the new app is live, the Worker serves static assets and proxies
   `/mobilito/*` to the Django origin (`run_worker_first: ["/mobilito/*"]` plus a few lines
   of fetch-forwarding).  Once Mobilito has its own home, change that to a redirect or
   route.  Mobilito traffic is real (~10k `ajax/create-event` calls / year), so this must not
   break.
2. Mailing service set up and contacts imported before the switch, so signup forms on the
   new site work on day one.
3. Donation provider set up (or Django `/donation/` kept behind the same proxy until then).
4. Content freeze on Django admin; final export run; commit.
5. Deploy to a preview hostname; run the checks below.
6. Switch `www.mobilitains.fr` (and the bare domain) to the Worker.  Keep the Django
   server running, unexposed, for a few weeks as a fallback.
7. After the fallback window: final DB dump archived; shut down Django; decommission SES
   webhook, Stripe webhook, Celery etc.

## Verification

- **URL coverage:** every path with ≥5 human hits in `utm_utm` over 24 months (excluding
  probe noise) must return 200 or a 301 to a 200 on the preview.  Script it from the dump.
- **Content parity:** for each article, fetch old and new pages, extract main-content text,
  and diff.  Expected differences only from Goldmark vs markdown2.
- **Links:** run a link checker (e.g. `lychee` or `htmltest`) on the built site; no
  internal 404s, no remaining `/tb/`, `static.mobilitains.fr`, `assets.mobilitains.fr`
  links in output.
- **Social cards:** spot-check OG/Twitter meta on home, a few articles, a press release.
- **Forms:** newsletter signup end-to-end with a test address; donation button reaches the
  provider.
- **Mobilito:** exercise `/mobilito/` and event creation through the proxy.
- Lighthouse on home and one article; should improve substantially (image resizing).

## Work breakdown

1. Hugo skeleton, config, `wrangler.jsonc`, CI build, deploy an empty page to a preview
   Worker. *(small)*
2. Port layout, CSS, nav/footer, OG partial, 404, home page with carousel and mpanels.
   *(medium)*
3. Exporter: articles, press releases, launchers, panels, emails; shortcodes for TN link
   syntax; media download from production. *(medium–large; the core of the job)*
4. Static pages from templates: mentions légales, jobs, presse. *(small)*
5. Archives: petitions, survey results, observatoire map. *(medium; surveys and map are the
   bulk; drop either if decided)*
6. Redirect map and `_redirects`; Mobilito proxy Worker. *(small–medium)*
7. Mailing service: choose, configure, import, wire forms. *(medium, mostly outside the repo)*
8. Donations provider and buttons. *(small once decided)*
9. Verification scripts and fixes. *(medium)*
10. Cutover and decommission. *(small, careful)*

## Decisions needed

1. **Donations:** Stripe Payment Links (closest to today, cheap, no tax receipts generated),
   HelloAsso (free for associations, generates reçus fiscaux, common in France), or keep
   Django's Stripe flow alive behind the proxy for now.  I'd lean HelloAsso if the
   association issues tax receipts, otherwise Stripe Payment Links.
2. **URLs:** clean URLs + redirects now (recommended), or keep `/tb/t/...` for phase 1.
3. **Surveys:** archive all six as static results, archive only the ones with responses, or
   drop with a redirect.  They carry most of the non-home traffic.
4. **Observatoire map:** archive (2021 data, labelled as such) or drop.
5. **Newsletter web archive** (`/tb/e/`, 28 emails): publish under `/lettres/` or drop.
6. **Analytics:** Matomo or Cloudflare Web Analytics.
7. **Media hostnames:** keep `static.`/`assets.mobilitains.fr` as legacy hosts (where are
   they hosted today? the repo doesn't say) or redirect them into the new site.
8. **Mailing service:** confirm Brevo against the requirements above; confirm the legal basis
   for the `elus-*` and `press-general` lists.

## Content review list (phase 2, flagged during export)

Not to be fixed in phase 1, but recorded so nothing is forgotten:

- `/l/jobs`: 2021 job ad ("chargé-e de com militant-e").
- `/l/crowdfunding-2021`: past campaign.
- Contact address `jevousaide@transport-nantes.com` in footer and `contact` buttons: old
  domain.
- Footer social links (Twitter/X, LinkedIn URL with `transport-nantes`).
- Articles last touched in 2021–2022 (most of the 61); near-duplicate slugs
  (`ligne-johanna-rolland-pour-plus-de-mobilite` / `-x3`, `operation-pieton` / `-44` / `-en`,
  `index`, `pont-saint-mihiel*` series, `ligne-johanna-rolland-2021` / `-2030`).
- Election material (Régionales 2021, Présidentielles 2022, Nationales 2024) that reads as
  current.
- Home page lead story (`ligne-johanna-rolland-pour-plus-de-mobilite`, 2022).
- 4 donation buttons in articles, which will point at whichever provider is chosen.
