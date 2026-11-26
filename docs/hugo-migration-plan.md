# Mobilitains website: migration from Django to Hugo

Status: plan, revision 2, 2026-11-26 (decisions from first review folded in).
Source: `transport-nantes/tn_web` (Django 4.2), DB dump `pg_2026-11-26.sql`, live site
https://www.mobilitains.fr/, production host `nantes-6p` (194.195.242.20).
Target: static Hugo site in this repo, deployed as Cloudflare Workers static assets.

## Goals and non-goals

Phase 1 (this plan): ship a Hugo site that reproduces today's public content and look, with
every URL that matters either served or redirected, and the Django server no longer needed for
the public site.

Phase 2 (later): rewrite stale content, prune pages, maybe restyle, set up fundraising.
Phase 1 deliberately does not rewrite content; it only flags it (see "Content review list").

Out of scope for phase 1:

- **Mobilito** becomes its own application.  The Hugo site only has to keep `/mobilito/*`
  working during the transition (see "Cutover").
- **Mailing and email sending** move to an external service (Brevo or similar).  This plan
  specifies what we need from it (see "Mailing service requirements") and how the site links
  to it.  Setting it up is Jeff's, in progress.
- **Donations.**  Dropped for now; fundraising gets rethought once the site is settled.

## Decisions taken

| # | Topic | Decision |
|---|---|---|
| 1 | Donations | None in phase 1.  `/donation/*` redirects to the home page.  The exporter strips any remaining `[[don:...]]` markup and reports where. |
| 2 | URLs | Clean URLs now, 301s from every old URL. |
| 3 | Candidate surveys | One data object per survey, pages rendered at build time.  Design below; still open to discussion. |
| 4 | Observatoire / Vélopolitain map | Dropped.  `/observatoire/*` redirects to the `velopolitain` article. |
| 5 | Newsletter web archive (`/tb/e/`) | Published under `/lettres/`; may be pruned later. |
| 6 | Analytics | Cloudflare Web Analytics (see "Analytics").  Matomo is dead and is removed. |
| 7 | Static and media files | Pulled read-only from `nantes-6p:/var/www/` (see "Assets"). |
| 8 | Mailing service | Brevo, being set up by Jeff.  Assume it is ready before cutover. |
| — | Photo contest, click & collect, `/l/jobs`, `/l/crowdfunding-2021` | Dropped, redirected. |
| — | `jevousaide@transport-nantes.com` | Dropped (spam only).  Replacement contact channel: open question below. |

## What exists today

Numbers come from the 2026-11-26 dump.  Traffic figures are human (non-bot) hits from the
`utm_utm` table, which logs every request since 2022-01; it is a usable page-view log.

### Public content in the database

| Kind (Django model) | URL | Published | Phase 1 |
|---|---|---|---|
| Article (`TopicBlogItem`) | `/tb/t/<slug>/` | 61 slugs (of 67) | Migrate all.  Body = up to 3 markdown blocks, 3 CTAs, header image, body image, OG/Twitter metadata.  Servable version = latest `publication_date` per slug. |
| Press release (`TopicBlogPress`) | `/tb/p/<slug>/`, index `/tb/communiques-de-presse/` | 14 (2022-06 to 2024-10) | Migrate to `/communiques/`. |
| Launcher (`TopicBlogLauncher`) | home page carousel | 6 | Migrate to `data/launchers.yaml`. |
| Panel (`TopicBlogPanel`) | `/tb/panel/<slug>/`, embeddable | 4 | Migrate as `panel` shortcode content. |
| Email (`TopicBlogEmail`) | `/tb/e/<slug>/` | 28 | Migrate to `/lettres/`. |
| Mailing-list pitch | `/tb/mlp/<slug>/` | 1 (`assemblee-generale-2022`) | Drop, redirect. |
| Petition | `/ml/petition/<slug>/` | 11 (Régionales 2021) | Static archive pages, marked closed. |
| Candidate survey | `/questionnaire/...` | 6 surveys | Data objects, see below. |
| Observatoire (`geoplan`) | `/observatoire/nantes/velopolitain[...]` | 1 map | Drop. |
| Photo contest (`photo`) | `/photo/...` | 17 entries | Drop. |
| Press mentions (`press`) | `/presse/` | 2 | Static `/presse/` page (see note). |

**Press mentions note.**  The production DB has 2 entries (20minutes, actuNantes) and the live
`/presse/` shows exactly those two.  A 2024-06 local sqlite copy has 6.  I found no larger list
in the DB, the older sqlite backups, the `tn_web` git history, the deployed code, or the old
Flask site (`old/TN_flask_web` has an empty `presse.html`).  `tn_web/PRESS.txt` is a list of
journalist contacts, not coverage.  The "several dozen articles" page may have lived on the
pre-Django `transport-nantes.com` site, or may be the press-release index plus the ~1,050
press-release sends.  If it turns up, it becomes `data/press_mentions.yaml`; otherwise
`/presse/` starts with the 2–6 known entries.

### Public content in Django templates (not in the DB)

- Home page `/` (`asso_tn/index.html`): launcher carousel + `item_teaser_index` for
  `ligne-johanna-rolland-pour-plus-de-mobilite` + four "mpanels" (projects, qui sommes-nous,
  newsletter signup for `general-quarterly`, volunteer).  Also served at `/index2`.
- `/l/mentions-legales`: migrate.
- `/l/jobs`, `/l/crowdfunding-2021`: drop.
- `/l/nous-contacter`: currently returns 500.  Drop.
- `404.html`: migrate.
- Base layout `asso_tn/base_mobilitain.html`: Bootstrap 4.5 (CDN), jQuery, Font Awesome kit,
  Montserrat, `asso_tn/mobilitains.css`, nav + footer with hard-coded links to article slugs.
  Footer links to "Faire un don" and "Jobs" go; "Nous contacter" pending the contact decision.

### Custom markdown syntax

Article/press/panel bodies use a non-standard notation, `[[class:label]]((arg))`, parsed by
`topicblog/tn_links.py` before markdown2.  HTML in bodies is escaped, so there is no raw HTML
to worry about, and no `![]()` images.  Usage in published content:

| Class | Uses | Meaning | Hugo equivalent |
|---|---|---|---|
| `slug` | 80 | link to `/tb/t/<arg>/` | plain markdown link to the new URL (resolved at export time) |
| `externe` | 62 | external link | plain markdown link |
| `EXTERNE` | 17 | external link styled as a button with an arrow | shortcode `button-externe` |
| `news` | 18 | embedded newsletter signup for a list | shortcode `newsletter list="..."` → Brevo form |
| `action` / `cta` | 12 | CTA button to an article | shortcode `cta` |
| `petition` | 11 | link to petition page | link to archived petition page |
| `contact` | 9 | button opening a `mailto:` with subject | shortcode `contact`; target address pending the contact decision |
| `don` | 4 in the dump | donation buttons | stripped, reported |
| `panel` | 0 in published bodies | embed a panel | shortcode `panel` |

24 links in bodies are absolute `https://www.mobilitains.fr/...` and 4 point at
`static.mobilitains.fr`; the exporter rewrites both to site-relative paths.

### Assets on `nantes-6p` (read-only)

`/var/www/static.mobilitains.fr` (125 MB) and `/var/www/assets.mobilitains.fr` (198 MB) are
the document roots behind `static.` and `assets.mobilitains.fr`.

| Path | Size | Needed |
|---|---|---|
| `static…/asso_tn/` | 98 MB | yes: logo, favicon, CSS, mpanel and hero images (`images-libres/`, etc.).  Only files referenced by layouts or content. |
| `static…/download/` | 22 MB | yes: 5 files (livre blanc, charte informatique ×2, RAC 2021-05, futur réseau vélo 2021-02).  Linked from content. |
| `static…/{surveys,flags}/` | 2 MB | maybe, for survey pages (party/region flags?) |
| `static…/{admin,CACHE,debug_toolbar,geoplan,mobilito,photo,press,stripe_app,topicblog}/` | — | no |
| `assets…/{header,body,launcher,opengraph,twitter}/` | 143 MB | yes, only files referenced by published objects |
| `assets…/press_mention/` | 0.3 MB | yes (press mention thumbnails) |
| `assets…/{photo,mobilito}/` | 57 MB | no (photo contest dropped; Mobilito goes with its app) |

Method: `rsync -a jeff@194.195.242.20:/var/www/{static,assets}.mobilitains.fr/ <local
scratch>` (pull only; nothing is written on the host), then the exporter copies the files it
needs into page bundles and fails loudly on any referenced file that is missing.  The local
`tn_web` media and static copies are incomplete and are not used.

The host also serves `/var/www/municipales-2026.mobilitains.fr`, a small static site (one
`index.html`, its own git repo).  See open questions.

### Dynamic features and their fate

| Feature | Django app | Phase 1 |
|---|---|---|
| Mobilito | `mobilito` | Separate application.  `/mobilito/*` keeps working via the Worker (see "Cutover"). |
| Mailing-list signup, unsubscribe, preferences | `mailing_list` | Brevo forms and preference centre. |
| Newsletter & press-release sending, tracking | `topicblog`, SES | Brevo. |
| Donations | `stripe_app` | Dropped for now. |
| Candidate surveys (answering) | `surveys` | Closed.  Results become data (below). |
| Petitions (signing) | `mailing_list` | Closed.  Text archived. |
| Observatoire map | `geoplan` | Dropped. |
| Photo contest | `photo` | Dropped. |
| Click & collect | `clickcollect` | Dropped (already unrouted). |
| Press mentions | `press` | Static data. |
| Accounts, dashboard, admin, captcha, SES webhook | various | Dropped. |
| Request logging | `utm` | Replaced by Cloudflare Web Analytics. |
| Unrouted / dev-only apps | `velopolitain_observatoire`, `open_graph`, `gom_jabbar`, `legal`, `observatoire`, `grand_nantes`, `communications` | Dropped. |
| Editing UI | `topicblog` admin | Replaced by editing markdown in git. |

## Target design

### Repository layout

```
config/_default/hugo.toml      site config (lang fr, permalinks, markup, menus)
content/
  _index.md                    home
  <slug>/index.md              nav/footer articles (page bundles with images)
  articles/<slug>/index.md     other articles
  communiques/<slug>/index.md  press releases
  lettres/<slug>/index.md      newsletter web archive
  petitions/<slug>.md          archived petitions
  questionnaires/_content.gotmpl  content adapter generating survey pages from data
  mentions-legales.md, presse.md
data/
  launchers.yaml               home carousel
  press_mentions.yaml
  surveys/<survey-slug>.yaml   one file per candidate survey
layouts/                       ported from base_mobilitain.html + topicblog templates
  _default/baseof.html, single.html, list.html
  partials/ (nav, footer, head-meta/og, hero, cta, newsletter-form, mpanels, analytics)
  shortcodes/ (cta, button-externe, contact, newsletter, panel)
  questionnaires/ (survey, commune, responder, question views)
  404.html
assets/css/mobilitains.css     processed by Hugo Pipes (fingerprinted)
static/                        PDFs (download/), favicon, _redirects, _headers
tools/export/                  one-shot exporter (Python) from Postgres to content/ and data/
wrangler.jsonc                 Cloudflare Workers static-assets config
```

The 91 MB of `asso_tn` JPEGs go through Hugo image processing (several widths, WebP) rather
than being served at full size.

### URLs

| Old | New |
|---|---|
| `/tb/t/<slug>/` | `/<slug>/` for nav/footer pages, `/articles/<slug>/` for the rest |
| `/tb/p/<slug>/`, `/tb/communiques-de-presse/` | `/communiques/<slug>/`, `/communiques/` |
| `/tb/e/<slug>/` | `/lettres/<slug>/` |
| `/l/mentions-legales` | `/mentions-legales/` |
| `/ml/petition/<slug>/` | `/petitions/<slug>/` |
| `/questionnaire/...` | `/questionnaires/<survey>/...` (one rule per old identifier, generated from the data) |
| `/presse/` | `/presse/` |
| `/ml/inscrire`, `/ml/newsletters-signup`, `/ml/unsub/...`, `/ml/manage/...` | Brevo signup / preference page, or a local `/lettres/inscription/` page embedding the Brevo form |
| `/observatoire/*` | `/velopolitain/` |
| `/donation/*`, `/photo/*`, `/l/jobs`, `/l/crowdfunding-2021`, `/l/nous-contacter`, `/index2`, `/tb/mlp/*`, `/tb/panel/*`, `/presse/admin/*`, `/auth/*`, `/d/*` | `/` |

Workers static assets read `_redirects` (up to 2,000 static + 100 dynamic rules).  The
survey identifier URLs (~1,000 old paths) are the largest block; if the count gets near the
limit, use splat rules plus a small `/questionnaire/*` handler in the Worker instead.

Old emails contain `/ml/unsub/newsletter/<token>` links.  Without the database those tokens
mean nothing, so they land on a page explaining how to unsubscribe through Brevo.

### Look and feel

Port `base_mobilitain.html` and `topicblog/content.html` faithfully: Bootstrap 4.5, same CSS,
same nav/footer, same hero with header image, same OG/Twitter meta logic (the
`first_not_empty` fallback chain becomes a partial).  Self-host Bootstrap/jQuery/fonts if
convenient, but no redesign in phase 1.  Drop the non-prod banner, CSRF cookie script,
django-compressor and Matomo.

Menus and footer links go in `hugo.toml` menus so they are edited in one place.

### Exporter (`tools/export/`)

A re-runnable Python script reading the Postgres dump (loaded in a throwaway container) and
the rsync'd asset trees, which:

1. Selects the servable version of each slug (latest `publication_date <= now()`) for
   items, press releases, launchers, panels, emails.
2. Writes markdown with front matter: `title`, `slug`, `date` (first publication),
   `lastmod` (publication), `header_image`, `header_title`, `header_description`,
   `description` (social), `og_*`, `twitter_*`, `ctas: [{label, target}]`, `body_image`,
   `body_image_alt`, and `author_notes` so nothing is lost.
3. Concatenates the three body blocks with the CTA shortcodes and body image in between, in
   the order `content.html` renders them.
4. Converts `[[class:label]]((arg))` to links/shortcodes per the table above, resolving
   `slug` targets to new URLs and reporting dangling slugs and stripped `don` markup.
5. Normalises `\r\n`.
6. Copies referenced media into page bundles, failing loudly on missing files.
7. Exports petitions and survey data files.
8. Emits `_redirects` from the old→new mapping, plus a CSV of all old URLs for checking.

Run it until cutover; after cutover the markdown in git is the source of truth and the
exporter is retired.

Django used markdown2; Hugo uses Goldmark.  Expect small differences (lists without blank
lines, underscores in words, line breaks).  The content-parity check below catches them.

## Candidate surveys as data

### What there is

| Survey | Questions | Communes | Responders | Answers |
|---|---|---|---|---|
| `municipales-2020` | 10 | 5 | 20 | 49 |
| `municipales-2020-2` | 10 | 2 | 3 | 20 |
| `regionales-2021` | 7 | 10 | 27 | 193 |
| `departementales-2021` | 2 | 15 | 59 | 120 |
| `presidentielles-2022` | 9 | 1 | 2 | 0 |
| `elections-nationales-2024` | 5 | 9 | 3 | 9 |

Django models: `Survey` → `SurveyCommune` (really "constituency": commune, region, canton,
circonscription) → `SurveyResponder` (a list/candidate: `liste`, `tete_de_liste`, `url`,
`twitter_*`, `facebook`, emails, `validated`) → `SurveyResponse` (free text per question).
`validated` is false for almost everyone and is not used for display.

### Proposal: one data file per survey, pages from a content adapter

`data/surveys/<slug>.yaml`, one per survey, self-contained:

```yaml
slug: regionales-2021
title: "Régionales 2021"
election_date: 2021-06-20        # added by hand; not in the DB
status: archived                 # archived | open | draft
description: |                   # markdown
  ...
legacy:                           # only for redirects; never rendered
  identifier: kgiesTNPQD
questions:
  - id: q1                       # stable, human-chosen, used in URLs
    number: "1"
    title: "..."
    text: |
      ...
    legacy_identifier: ...
constituencies:                  # was SurveyCommune
  - id: pays-de-la-loire
    name: "Pays de la Loire"
    legacy_identifier: ...
responders:
  - id: liste-x
    constituency: pays-de-la-loire
    list_name: "..."
    lead_candidate: "..."
    links: {web: ..., twitter: ..., facebook: ...}
    legacy_identifier: ...
    answers:
      q1: |
        ...
      q2: |
        ...
```

A Hugo content adapter (`content/questionnaires/_content.gotmpl`, Hugo ≥ 0.126) iterates over
`hugo.Data.surveys` and generates the pages: survey index, one page per constituency, and
optionally per responder and per question.  Adding a survey is adding a file; dropping one is
deleting it (its old URLs then fall back to a `/questionnaires/` redirect).

Why this fits what you described:

- **Keep some, drop some.**  Each survey is one file; nothing else references it except the
  generated redirects.
- **Presentation will change a lot.**  The data is shaped after the domain (survey →
  constituency → responder → answers), not after today's Django views.  Layouts can change
  from "one page per responder × question" (what Django does, ~1,000 URLs) to "one page per
  survey with filters" without touching the data.  I'd start with one page per survey plus
  one per constituency, and redirect all the fine-grained old URLs to the constituency page.
  That keeps `_redirects` small and the page count sane.
- **New surveys.**  Collecting answers is outside Hugo.  Any form tool (Brevo form, a
  form service, a spreadsheet, or later a small Worker) works as long as a script turns its
  export into this YAML shape.  A JSON Schema for the file in `tools/` lets CI validate new
  files.

Points to discuss:

1. **Personal data.**  `email_liste` and `email_person` are not published today and must not
   go into the repo.  The exporter omits them.  Lists' public web/social links stay.
   Candidate names and public answers are already public.
2. **YAML vs JSON.**  YAML for hand editing (long French answers as block scalars).  JSON if
   files will mostly be machine-written.  Hugo reads both.
3. **Answers as markdown?**  Today they are plain text.  Treat them as markdown going
   forward but escape/render conservatively for the archived ones.
4. **Empty surveys.**  `presidentielles-2022` has no answers: export the questions (they
   document the association's positions) or drop the file.
5. **Data in `data/` vs pages in `content/`.**  An alternative is one page bundle per
   survey with the data as a resource (`content/questionnaires/regionales-2021/survey.yaml`).
   Same flexibility, keeps the survey's description, images and data together.  I lean
   slightly towards this, since a survey's intro text and images belong next to its data; the
   content adapter is then unnecessary unless we want per-constituency pages.

## Analytics

Goal: page views, referrers, rough geography/devices, no cookies, no consent banner, no
server to run.

| Option | Cookies / consent | Cost | What you get | Limits |
|---|---|---|---|---|
| **Cloudflare Web Analytics** (recommended) | No cookies, no local storage, no fingerprinting; no consent banner needed | Free | Page views, visits, top pages, referrers, countries, browsers/devices, Core Web Vitals | Ad blockers block the beacon (undercounts); ~6 months retention; no custom events or goals; basic filtering only |
| Cloudflare zone HTTP analytics | Server-side, nothing in the page | Free, already on | Requests, bandwidth, status codes, countries | Counts bots and every asset request; not a page-view metric.  Useful for 404/redirect monitoring after cutover |
| Workers Analytics Engine | Server-side | Free tier covers this traffic | Custom page-view events with whatever fields we choose, SQL API | Requires running the Worker on every HTML request and building our own dashboard (Grafana, or a small page) |
| GoatCounter / Umami Cloud / Plausible | Cookieless | GoatCounter free for non-commercial; Umami Cloud has a free tier; Plausible paid | More analytics features, custom events, longer retention | Third party outside Cloudflare |

Recommendation: Cloudflare Web Analytics with the beacon snippet added manually in a
`partials/analytics.html` (one `<script>` with the site token), only in production builds.
Automatic injection is aimed at proxied zones and Pages; the manual snippet works the same
everywhere and is explicit.  Use zone analytics in the first weeks after cutover to watch 404s.
If we later want event tracking (newsletter signups, CTA clicks), add GoatCounter or
Analytics Engine then.

The privacy notice in `mentions-legales` should say which analytics are used and that no
cookies are set.

## Mailing service requirements (Brevo or equivalent)

What the site and association need from the service, derived from what Django does today.

**Lists to migrate** (current subscribed counts; subscriber = latest event is `sub`):

| List | Subscribed | Keep? |
|---|---|---|
| `operation-pieton` | 115 | review |
| `elus-nantes-metropole` | 98 | yes (contacts, not opt-in: check GDPR basis) |
| `general-quarterly` (Trimestriel) | 94 | yes, main newsletter |
| `elus-region-pays-de-la-loire` | 94 | yes (as above) |
| `elus-dept-44` | 62 | yes (as above) |
| `press-general` | 49 | yes, press releases |
| `general-annonces` | 22 | merge into quarterly? |
| `ligne-johanna-rolland` | 19 | review |
| `projet-pieton`, `grande-mobilite`, `petite-mobilite`, `velopolitain` | 10, 7, 6, 0 | review / merge |
| `regionales-2021-*` (11 petition lists) | 2–21 each | import as contacts with a "signed petition X" attribute, not as live lists |
| `donors-2022`, `donors-2023` | 1, 2 | keep with donation records for phase 2 |
| `test-mailing-list`, `assemblee-generale-2022` | — | drop |

**Contact data:** email, first name, last name, commune, postal code; subscription date per
list (from `mailing_list_mailinglistevent`); unsubscribes imported as unsubscribed /
blocklisted, not dropped.

**Must have:**

- Hosted or embeddable signup form (no server of ours), French UI, double opt-in, bot
  protection.  Fields: email required; first/last name, commune, postal code optional;
  multiple list checkboxes on the full form; a one-field quick form for embedding in articles
  (`[[news:...]]` today, 18 places) with one list preselected.
- Hosted preference centre and one-click unsubscribe (List-Unsubscribe headers).
- Campaign editor for the quarterly newsletter and press releases.  The web version of each
  newsletter is published on the Hugo site under `/lettres/`.
- Sending from the mobilitains.fr domain (SPF/DKIM/DMARC).
- Open/click statistics per campaign.
- Import of existing contacts with consent date; CSV export at any time.
- EU data hosting and a DPA (GDPR).
- Free or nonprofit tier covering ~400 contacts and a few campaigns per year.

**Nice to have:** petition-style forms, segmentation by commune / postal code, an API so a
later Worker (or Mobilito) can subscribe people, a form usable for collecting candidate survey
answers.

**Site side:** a `newsletter` shortcode and the home-page panel render the Brevo form (or a
button to it); `/ml/*` redirects as above.

## Hosting and deployment

- Cloudflare Worker with static assets (`wrangler.jsonc`: `assets.directory = "public"`,
  `not_found_handling = "404-page"`).  Build with a pinned Hugo extended version (≥ 0.126
  for content adapters), deploy with `wrangler deploy`.
- `_headers`: long cache for fingerprinted CSS/JS/images, security headers equivalent to
  Django's (`X-Frame-Options: DENY`, `nosniff`, `Referrer-Policy`).
- CI (GitHub Actions or Cloudflare Workers Builds): build on push, deploy `main` to
  production, branches to preview URLs.
- `static.` and `assets.mobilitains.fr`: external links (press, social posts, shared PDFs)
  point at them.  Keep them serving from `nantes-6p` for at least a year after cutover, or
  move the few files that matter (`download/*.pdf`, OG images) into the Hugo site and redirect
  the hostnames.  Decide when `nantes-6p` is decommissioned.
- Bot noise: the site gets thousands of `/wp-*`, `.php`, `/.env` probes.  A static site
  makes these harmless 404s.

## Cutover

1. Mobilito: until the new app is live, the Worker serves static assets and proxies
   `/mobilito/*` to the Django origin (`run_worker_first: ["/mobilito/*"]` plus a few lines
   of fetch-forwarding).  Mobilito traffic is real (~10k `ajax/create-event` calls a year),
   so this must not break.
2. Brevo set up and contacts imported, so signup forms on the new site work on day one.
3. Content freeze on Django admin; final export run; commit.
4. Deploy to a preview hostname; run the checks below.
5. Switch `www.mobilitains.fr` (and the bare domain) to the Worker.  Keep Django running,
   unexposed except for `/mobilito/*`, for a few weeks as a fallback.
6. After the fallback window and once Mobilito has moved: archive a final DB dump, shut down
   Django, Stripe and SES webhooks, Celery.

## Verification

- **URL coverage:** every path with ≥5 human hits in `utm_utm` over 24 months (excluding
  probe noise) returns 200 or a 301 to a 200 on the preview.  Script it from the dump.
- **Content parity:** for each article, fetch old and new pages, extract main-content text,
  and diff.  Expected differences only from Goldmark vs markdown2.
- **Links:** run a link checker (`lychee` or `htmltest`) on the built site; no internal 404s,
  no remaining `/tb/`, `static.mobilitains.fr`, `assets.mobilitains.fr` or
  `transport-nantes.com` links in output.
- **Social cards:** spot-check OG/Twitter meta on home, a few articles, a press release.
- **Forms:** newsletter signup end-to-end with a test address.
- **Mobilito:** exercise `/mobilito/` and event creation through the proxy.
- **Analytics:** beacon present on production build only; page views appear in the dashboard.
- Lighthouse on home and one article.

## Work breakdown

1. Hugo skeleton, config, `wrangler.jsonc`, CI build, deploy a placeholder to a preview
   Worker. *(small)*
2. Port layout, CSS, nav/footer, OG partial, analytics partial, 404, home page with carousel
   and mpanels. *(medium)*
3. Pull assets from `nantes-6p` (read-only rsync). *(small)*
4. Exporter: articles, press releases, launchers, panels, newsletters; shortcodes for the
   TN link syntax; media into page bundles. *(medium–large; the core of the job)*
5. Static pages: mentions légales (with analytics notice), presse. *(small)*
6. Petitions archive. *(small)*
7. Surveys: export to data, schema, layouts. *(medium)*
8. Redirect map, `_redirects`, Mobilito proxy in the Worker. *(small–medium)*
9. Brevo forms wired into shortcodes and home page (once Brevo exists). *(small)*
10. Verification scripts and fixes. *(medium)*
11. Cutover and decommission. *(small, careful)*

## Open questions

1. **Contact channel** replacing `jevousaide@`: a new address (e.g. a `contact@` alias with
   filtering), a Brevo or other hosted form, or nothing but social links.  Affects the footer
   and 9 `contact` buttons in content.
2. **`municipales-2026.mobilitains.fr`** (static site on `nantes-6p`): fold into this Hugo
   site (it is the natural home for a new candidate survey), or leave it standalone?
3. **The press coverage list:** where did the "several dozen articles" page live?
4. **Surveys:** the discussion points above, especially per-survey data file vs per-survey
   page bundle, and how fine-grained the generated pages should be.

## Content review list (phase 2, flagged during export)

Not to be fixed in phase 1, but recorded so nothing is forgotten:

- `faire-un-don`, `devenir-ambassadeur` and other articles that ask for money or membership
  while donations are off.
- Footer social links (Twitter/X, LinkedIn URL with `transport-nantes`).
- Any other `transport-nantes.com` addresses or links in content.
- Articles last touched in 2021–2022 (most of the 61); near-duplicate slugs
  (`ligne-johanna-rolland-pour-plus-de-mobilite` / `-x3`, `operation-pieton` / `-44` / `-en`,
  `index`, `pont-saint-mihiel*` series, `ligne-johanna-rolland-2021` / `-2030`).
- Articles that point at the dropped Observatoire map (`a-propos-du-velopolitain`,
  `CP-observatoire-velopolitain-2021-07-06`).
- Election material (Régionales 2021, Présidentielles 2022, Nationales 2024) that reads as
  current.
- Home page lead story (`ligne-johanna-rolland-pour-plus-de-mobilite`, 2022).
