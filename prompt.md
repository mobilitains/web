# Prompt for the next agent: build the Mobilitains Hugo site (phase 1)

You are continuing a migration of https://www.mobilitains.fr/ from a Django site to a static
Hugo site in this repo, deployed on Cloudflare Workers static assets.  The planning is done.

**Read `docs/hugo-migration-plan.md` first.**  Its "Decisions taken" table is authoritative;
do not reopen those decisions.  If something in the plan turns out to be wrong or impossible,
say so and propose a change rather than silently deviating.

## Rules

- Work on a branch (start `hugo-phase1` from `hugo-migration-plan`).  Commit as you go, in
  reviewable steps.  **Never push.**
- Keep each commit well under 100 MB (batch image imports across commits if needed).
- The repo will be public, licensed AGPL-3.0 (`LICENSE`).  Never commit: DB dumps, email
  addresses of subscribers, candidates (`email_liste`, `email_person`) or journalists
  (`tn_web/PRESS.txt`), mailing-list exports, credentials.
- `nantes-6p` (ssh `jeff@194.195.242.20`) is **read-only**: you may read under `/var/www/`;
  never write, modify, restart or install anything there.
- Do not deploy to Cloudflare without asking Jeff; he will provide credentials when we get
  there.
- Phase 1 does not rewrite content.  When you notice stale or broken content, record it in
  the exporter report or the plan's "Content review list", and move on.
- Content is French.  Keep it French, with correct accents and typography.

## Environment (as of 2026-11-26)

- **Old Django code:** `/home/jeff/src/jma/transport-nantes/tn_web/transport_nantes/`.
  Key files: `asso_tn/templates/asso_tn/base_mobilitain.html` and `index.html` (layout, home),
  `topicblog/templates/topicblog/content.html` (article layout), `topicblog/models.py`,
  `topicblog/tn_links.py` (the `[[class:label]]((arg))` syntax), `asso_tn/templatetags/`,
  `surveys/`, `mailing_list/`.
- **Database:** the production dump `pg_2026-11-26.sql` is loaded in Docker container
  `tnpg` (postgres:16, database `tn`, user `postgres`, password `pg`).  No host port is
  published; from the host connect to `172.17.0.2:5432`, or use
  `docker exec tnpg psql -U postgres -d tn ...`.  The container has no restart policy: if it is
  stopped, `docker start tnpg` (and re-check its IP with
  `docker inspect -f '{{range .NetworkSettings.Networks}}{{.IPAddress}}{{end}}' tnpg`).  If it
  is gone, recreate it from
  `/home/jeff/src/jma/transport-nantes/db-backups-tn_web/pg_2026-11-26.sql` (create role
  `tn_prod_django` and database `tn` first; ownership errors are harmless).
  The servable version of a TopicBlog object is the row with the latest
  `publication_date <= now()` per slug.  `utm_utm` is a page-view log since 2022 (use it for
  URL-coverage checks; it contains lots of bot probes).
- **Legacy files:** `.legacy/` (git-ignored) holds read-only copies, pulled 2026-11-26, of
  `/var/www/static.mobilitains.fr`, `/var/www/assets.mobilitains.fr` and
  `/var/www/municipales-2026.mobilitains.fr` from `nantes-6p`.  Refresh with
  `rsync -a jeff@194.195.242.20:/var/www/<dir>/ .legacy/<dir>/` if needed.  The local
  `tn_web` static/media copies are incomplete: do not use them.
- **Live site** for visual and content comparison: https://www.mobilitains.fr/ (Cloudflare
  in front; it still runs Django).
- **Tools on this host:** Python 3.14, Node 22, `rsync`, `pandoc`.  Hugo is *not* installed
  system-wide, by design (see below).

## Toolchain decisions

- **Project-local Python venv** at `.venv/` (git-ignored) with a pinned `requirements.txt`:
  `hugo==0.170.1` (PyPI build of Hugo; verified to do WebP resizing), plus the exporter's
  deps (`psycopg2-binary` or `psycopg`, `PyYAML`).  Nobody should need Hugo installed on
  their machine; document `python3 -m venv .venv && .venv/bin/pip install -r
  requirements.txt` in the README.  CI uses the same file.
- **Wrangler** is pinned as an npm devDependency in `package.json`, used only at the deploy
  step.
- Hugo version stays pinned; bump deliberately.

## What to do

Follow the plan's "Work breakdown".  Suggested first milestone, then stop and show Jeff:

1. Skeleton: `requirements.txt`, `.venv` instructions, `config/_default/hugo.toml` (French,
   menus, permalinks per the plan's URL table), `.gitignore` (`public/`, `resources/`,
   `.venv/`, `.legacy/`, `node_modules/`), README.
2. Layout port: base layout, nav, footer, OG/Twitter partial, hero, 404, CSS from
   `.legacy/static.mobilitains.fr/asso_tn/mobilitains.css` (plus whatever the compressed
   `CACHE/css/output.*.css` contains that the source CSS does not).  Faithful to the current
   look; no redesign.  Footer without "Faire un don", "Jobs", "Nous contacter".
3. Exporter in `tools/export/` for articles, press releases, launchers, panels and
   newsletters, with the shortcodes it needs.  Requirements:
   - re-runnable and deterministic (stable ordering and formatting), so re-runs give clean
     diffs;
   - writes a report (dangling slugs, stripped `don`/`contact` markup, missing media,
     absolute links rewritten) to a file outside `content/`;
   - copies only referenced media from `.legacy/` into page bundles.
4. Home page with the launcher carousel and the mpanels.

At that point `hugo server` should show a browsable site with the real content.  Compare a
few pages against the live site, then report to Jeff with what's done, what differs, and the
exporter report.

Later milestones (same plan): petitions, surveys (data files + content adapter, including
the one-off `municipales-2026` conversion from `.legacy/municipales-2026.mobilitains.fr/index.html`),
`/presse/`, mentions légales, `_redirects` and `_headers`, the Mobilito proxy in the Worker,
analytics partial, verification scripts, then deploy (with Jeff).
