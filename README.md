# Mobilitains website

Static Hugo site for <https://www.mobilitains.fr/>, migrated from the old
Django site.  See `docs/hugo-migration-plan.md` for the plan and its
decisions.  Licensed AGPL-3.0 (`LICENSE`).

## Set-up

Hugo is installed from PyPI into a project-local virtualenv; nothing needs
to be installed system-wide.

```sh
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
```

## Working on the site

```sh
.venv/bin/hugo server     # preview on http://localhost:1313/
tools/check.sh            # lint, tests and a strict build; run before committing
```

The same can be done in Docker without a host venv
(`./docker/docker-manage.sh serve`, `./docker/docker-manage.sh test`);
see `docker/README.md`.

## Layout

| Path | What |
|---|---|
| `config/_default/hugo.toml` | site config, menus, home page panels |
| `content/<slug>/` | pages linked from the nav and footer |
| `content/articles/`, `communiques/`, `lettres/` | articles, press releases, newsletters |
| `data/launchers.yaml`, `data/panels/` | home page launchers, embeddable panels |
| `layouts/` | templates, partials and shortcodes |
| `assets/` | CSS and images processed by Hugo |
| `tools/export/` | one-off exporter from the old Django database |

## Exporter

Until cutover, content is regenerated from the production database dump
(loaded in a local Postgres container) and a read-only copy of the old
asset trees in `.legacy/`:

```sh
.venv/bin/python tools/export/export.py
```

It replaces the files it wrote last time (`tools/export/manifest.txt`),
and writes `tools/export/report.md` (things needing a human look) and
`tools/export/url-map.csv` (old URL to new URL).  After cutover the
markdown in git is the source of truth and the exporter is retired.
