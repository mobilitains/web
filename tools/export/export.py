"""Export the old Django site's TopicBlog content to Hugo.

Reads the production dump loaded in Postgres and the read-only legacy
asset trees in .legacy/, and writes:

  content/<slug>/, content/articles/<slug>/   articles (TopicBlogItem)
  content/communiques/<slug>/                 press releases
  content/lettres/<slug>/                     newsletter web archive
  content/petitions/<slug>/                   closed petitions (archive)
  data/press_mentions.yaml, assets/press/     press mentions (/presse/)
  data/surveys/<slug>.yaml, assets/surveys/   candidate surveys (surveys.py)
  data/launchers.yaml, assets/launchers/      home page launchers
  data/panels/<slug>.yaml, assets/panels/     panels
  static/download/                            files linked from content
  static/_redirects                           old URL -> new URL (301s)
  tools/export/report.md                      what needs a human look
  tools/export/url-map.csv                    old URL -> new URL

Re-runnable: files written by the previous run (listed in
tools/export/manifest.txt) are removed first, and output is
deterministic so re-runs give clean diffs.

Internal author notes are never written to the repository: they
contain personal email addresses.  They go to tools/export/private/,
which git ignores.

Usage: .venv/bin/python tools/export/export.py [--dsn DSN] [--allow-missing]
"""

import argparse
import csv
import io
import os
import re
import shutil
import sys
from collections import defaultdict
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from urllib.parse import unquote, urlsplit
from zoneinfo import ZoneInfo

import psycopg
import yaml
from psycopg.rows import dict_row

sys.path.insert(0, str(Path(__file__).resolve().parent))
import surveys  # noqa: E402
from tnlinks import transform  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
LEGACY = ROOT / ".legacy"
ASSETS_SRC = LEGACY / "assets.mobilitains.fr"
STATIC_SRC = LEGACY / "static.mobilitains.fr"
EXPORT_DIR = ROOT / "tools" / "export"
MANIFEST = EXPORT_DIR / "manifest.txt"
PARIS = ZoneInfo("Europe/Paris")

DEFAULT_DSN = "host=172.17.0.2 port=5432 dbname=tn user=postgres password=pg"

# Articles linked from the nav and footer live at the site root.
ROOT_SLUGS = {
    "velopolitain",
    "la-grande-mobilite",
    "qui-sommes-nous",
    "devenir-benevole",
}

# Published objects that are not real content.
SKIP = {
    ("email", "test-email"): "test object, not real content",
}

# Articles dropped from the new site (simplification, 2026-11-28: obsolete
# or off the image the association now projects), with where their old
# URLs redirect.  Links to them from kept pages are treated like links to
# other dropped pages: slug links lose the link, CTAs go, absolute links
# point at the redirect.
_PONT = "/articles/pont-saint-mihiel-victoire/"
DROPPED = {
    "la-petite-mobilite": "/",
    "devenir-ambassadeur": "/devenir-benevole/",
    "a-propos-du-velopolitain": "/velopolitain/",
    "benevolat-membre-ca": "/devenir-benevole/",
    "benevolat-operation-pieton": "/devenir-benevole/",
    "benevolat-vision-mobilite": "/devenir-benevole/",
    "benevole-redaction-relecture": "/devenir-benevole/",
    "benevole-reseaux-sociaux": "/devenir-benevole/",
    "climat-mobilite": "/la-grande-mobilite/",
    "hierarchie-transport": "/la-grande-mobilite/",
    "ville-dynamique-compacte": "/la-grande-mobilite/",
    "conflit-pieton-velo-voiture": "/",
    "espace-public-notre-lieu-de-vie": "/",
    "partage-espace-public": "/",
    "signaletique-velo-pieton": "/",
    "operation-pieton": "/",
    "operation-pieton-44": "/",
    "operation-pieton-en": "/",
    "operation-pieton-participer": "/",
    "pont-saint-mihiel": _PONT,
    "pont-saint-mihiel-conflits-dans-la-piste-cyclable": _PONT,
    "pont-saint-mihiel-les-bouchons-arrivent": _PONT,
    "pont-saint-mihiel-plus-de-velos-que-de-voitures": _PONT,
    "pont-saint-mihiel-plus-quun-pont": _PONT,
    "pont-saint-mihiel-velorution": _PONT,
    "pont-saint-mihiel-velorution-mars": _PONT,
    "pont-saint-mihiel-voitures-qui-mettent-en-danger": _PONT,
}

# Text changes to exported articles decided before cutover, applied to the
# converted body so that re-runs keep them.  Each anchor must occur
# exactly once, or the run fails: a changed source must be looked at.
ITEM_EDITS = {
    # The every-page "Qui sommes-nous ?" panel was dropped; its text
    # moves here.
    "qui-sommes-nous": [
        (
            "# Notre mission\n",
            "Les Mobilitains agissent pour une mobilité plus fluide, sécurisée"
            " et plus vertueuse pour les piétons, les cyclistes, les voyageurs"
            " des transports en commun, et les automobilistes.\n\n"
            "# Notre mission\n",
        ),
    ],
    # All three missions listed were dropped (see DROPPED).
    "devenir-benevole": [
        (
            "\n\n## Quelques propositions du moment\n\n"
            "* Participez à l'opération piéton - une compétition photo citoyenne"
            " ouverte à toute et tous sur la thème de l'expérience piétonne\n"
            "* Participer à la rédaction et la relecture - la transformation de"
            " nos idées en textes et images percutants\n"
            "* Partciper aux réseaux sociaux - un seul réseau ou plusieurs, seul"
            " ou en petit groupe, tout est possible\n",
            "\n",
        ),
    ],
}

PETITION_HERO = "asso_tn/traffic-1600.jpg"

# Old URLs outside the exported objects (see the plan's URL table).
# /mobilito/, /auth/, /captcha/ and the /l/ account pages are not here: the
# Worker proxies them to Django (worker/index.js).
EXACT_REDIRECTS = [
    ("/l/mentions-legales", "/mentions-legales/"),
    ("/ml/inscrire", "/lettres/inscription/"),
    ("/ml/newsletters-signup", "/lettres/inscription/"),
    ("/l/jobs", "/"),
    ("/l/crowdfunding-2021", "/"),
    ("/l/nous-contacter", "/"),
    ("/index2", "/"),
    ("/donation/", "/"),
    ("/photo/", "/"),
    ("/observatoire/", "/velopolitain/"),
    ("/d/", "/"),
    ("/presse/admin/", "/"),
    ("/tb/e/", "/lettres/"),
]

# Prefix rules.  Cloudflare allows 100 of these; exact rules come first.
# A splat may match the empty string, but "/x/*" does not match "/x",
# which EXACT_REDIRECTS covers.
SPLAT_REDIRECTS = [
    ("/static/download/*", "/download/:splat"),
    # Malformed links shared with an unexpanded "pas trouvé" marker.
    ("/tb/t/velopolitain/*", "/velopolitain/"),
    # Survey URLs not in the map (e.g. surveys since dropped).
    ("/questionnaire/*", "/questionnaires/"),
    ("/ml/*", "/lettres/inscription/"),
    ("/observatoire/*", "/velopolitain/"),
    ("/donation/*", "/"),
    ("/photo/*", "/"),
    ("/presse/admin/*", "/"),
    ("/d/*", "/"),
    # Anything else under the old TopicBlog app (/tb/mlp/, /tb/panel/,
    # /tb/la/, unknown slugs): the plan sends these to the home page.
    ("/tb/*", "/"),
]


def fixed_redirect(path: str) -> str | None:
    """Where EXACT_REDIRECTS or SPLAT_REDIRECTS send an old path, if anywhere."""
    for old, new in EXACT_REDIRECTS:
        if path in (old, old.rstrip("/")):
            return new
    for old, new in SPLAT_REDIRECTS:
        prefix = old.removesuffix("*")
        if path.startswith(prefix):
            return new.replace(":splat", path[len(prefix) :])
    return None


SITE_HOSTS = {"www.mobilitains.fr", "mobilitains.fr"}
EMAIL_RE = re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")
MD_LINK_RE = re.compile(r"\]\((https?://(?:www\.|static\.)?mobilitains\.fr/[^)\s]*)\)")
PLAIN_SITE_URL_RE = re.compile(r"(?<![(<])https?://(?:www\.)?mobilitains\.fr/[^\s)>]*")
HEADING_RE = re.compile(r"^(#{1,6})([^#\s])", re.MULTILINE)


def servable(table: str) -> str:
    """SQL for the servable version of each slug of a TopicBlog table."""
    return (
        f"select distinct on (slug) * from topicblog_{table} "
        "where publication_date <= now() "
        "order by slug, publication_date desc"
    )


@dataclass
class Report:
    entries: dict[str, list[str]] = field(default_factory=lambda: defaultdict(list))

    def add(self, category: str, where: str, detail: str) -> None:
        self.entries[category].append(f"`{where}`: {detail}")

    def render(self, counts: dict[str, int]) -> str:
        out = ["# Exporter report", ""]
        out.append("Generated by `tools/export/export.py`.  Do not edit by hand.")
        out.append("")
        out.append("## Exported")
        out.append("")
        for k, v in counts.items():
            out.append(f"* {k}: {v}")
        for category in sorted(self.entries):
            items = sorted(set(self.entries[category]))
            out += ["", f"## {category} ({len(items)})", ""]
            out += [f"* {i}" for i in items]
        return "\n".join(out) + "\n"


class Writer:
    """Writes files and records them in the manifest."""

    def __init__(self) -> None:
        self.written: set[str] = set()
        self.previous: set[str] = set()
        if MANIFEST.exists():
            self.previous = set(MANIFEST.read_text().splitlines())

    def claim(self, path: Path) -> None:
        """Refuse to write a path twice, or over a file we did not write."""
        rel = str(path.relative_to(ROOT))
        if rel in self.written:
            raise RuntimeError(f"two exported objects map to {rel}")
        if path.exists() and rel not in self.previous:
            raise RuntimeError(f"refusing to overwrite hand-written {rel}")
        self.written.add(rel)

    def remove_previous(self) -> None:
        for line in sorted(self.previous):
            p = ROOT / line
            if p.is_file():
                p.unlink()
        # Remove directories left empty.
        for top in ("content", "data", "assets", "static"):
            for d in sorted((ROOT / top).rglob("*"), reverse=True):
                if d.is_dir() and not any(d.iterdir()):
                    d.rmdir()

    def text(self, path: Path, content: str) -> None:
        self.claim(path)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content)

    def copy(self, src: Path, dst: Path) -> None:
        rel = str(dst.relative_to(ROOT))
        if rel in self.written and dst.read_bytes() == src.read_bytes():
            return  # the same file referenced twice (e.g. a shared download)
        self.claim(dst)
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(src, dst)

    def save_manifest(self, failed: bool = False) -> None:
        # After a failed run, keep the old entries too, so that files from
        # either run are cleaned up by the next one.
        paths = self.written | self.previous if failed else self.written
        MANIFEST.write_text("\n".join(sorted(paths)) + "\n")


def iso(dt: datetime | None) -> str | None:
    if dt is None:
        return None
    return dt.astimezone(PARIS).replace(microsecond=0).isoformat()


def clean(text: str | None) -> str:
    return (text or "").replace("\r\n", "\n").replace("\r", "\n").strip()


def shortcode_arg(value: str) -> str:
    """Quote a shortcode parameter value."""
    # Hugo's quoted strings cannot hold newlines and treat a backslash as
    # an escape; raw (backtick) strings take anything but a backtick.
    if any(c in value for c in '"\\\n'):
        if "`" in value:
            raise ValueError(f"cannot quote shortcode argument {value!r}")
        return f"`{value}`"
    return f'"{value}"'


def front_matter(data: dict) -> str:
    def prune(v):
        if isinstance(v, dict):
            v = {k: prune(x) for k, x in v.items()}
            return {k: x for k, x in v.items() if x not in (None, "", {}, [])}
        return v

    body = yaml.safe_dump(prune(data), allow_unicode=True, sort_keys=False, width=1000)
    return f"---\n{body}---\n"


class Exporter:
    def __init__(self, conn, allow_missing: bool) -> None:
        self.conn = conn
        self.allow_missing = allow_missing
        self.report = Report()
        self.writer = Writer()
        self.missing: list[str] = []
        self.url_map: dict[str, str] = {}
        self.dropped_map: dict[str, str] = {}
        self.private_notes: dict[str, str] = {}
        self.counts: dict[str, int] = {}

    # -- data ---------------------------------------------------------

    def rows(self, table: str) -> list[dict]:
        with self.conn.cursor(row_factory=dict_row) as cur:
            cur.execute(servable(table))
            return list(cur.fetchall())

    def load(self) -> None:
        items = self.rows("topicblogitem")
        self.items = [r for r in items if r["slug"].lower() not in DROPPED]
        self.dropped = {
            r["slug"].lower(): r["slug"] for r in items if r["slug"].lower() in DROPPED
        }
        if unknown := sorted(DROPPED.keys() - self.dropped.keys()):
            raise RuntimeError(f"DROPPED names unknown articles: {unknown}")
        for low, slug in sorted(self.dropped.items()):
            self.report.add("Dropped", f"item/{slug}", f"redirected to {DROPPED[low]}")
        self.press = self.rows("topicblogpress")
        self.emails = [
            r for r in self.rows("topicblogemail") if ("email", r["slug"]) not in SKIP
        ]
        for (kind, slug), why in SKIP.items():
            self.report.add("Skipped", f"{kind}/{slug}", why)
        self.launchers = self.rows("topicbloglauncher")
        self.panels = self.rows("topicblogpanel")
        with self.conn.cursor() as cur:
            cur.execute(
                "select p.*, m.list_created from mailing_list_petition p "
                "join mailing_list_mailinglist m on m.id = p.mailing_list_id "
                "order by p.slug"
            )
            cols = [c.name for c in cur.description]
            self.petition_rows = [dict(zip(cols, r, strict=True)) for r in cur]
            cur.execute(
                "select * from press_pressmention "
                "order by article_publication_date desc, newspaper_name, id"
            )
            cols = [c.name for c in cur.description]
            self.press_mentions = [dict(zip(cols, r, strict=True)) for r in cur]
        self.petitions = {r["slug"].lower(): r["slug"] for r in self.petition_rows}
        surveys.load(self)

        # New page paths, keyed by lower-cased slug: new URLs are lower
        # case, and links in content are resolved ignoring case.
        self.item_path = {}
        for r in self.items:
            s = r["slug"].lower()
            self.item_path[s] = f"/{s}" if s in ROOT_SLUGS else f"/articles/{s}"
        self.press_path = {
            r["slug"].lower(): f"/communiques/{r['slug'].lower()}" for r in self.press
        }
        self.email_path = {
            r["slug"].lower(): f"/lettres/{r['slug'].lower()}" for r in self.emails
        }

        for r in self.items:
            self.url_map[f"/tb/t/{r['slug']}/"] = (
                self.item_path[r["slug"].lower()] + "/"
            )
        # Kept apart from url_map, so links to them are reported as links
        # to dropped pages; redirects() adds them back.
        self.dropped_map = {
            f"/tb/t/{slug}/": DROPPED[low] for low, slug in self.dropped.items()
        }
        for r in self.press:
            self.url_map[f"/tb/p/{r['slug']}/"] = (
                self.press_path[r["slug"].lower()] + "/"
            )
        for r in self.emails:
            self.url_map[f"/tb/e/{r['slug']}/"] = (
                self.email_path[r["slug"].lower()] + "/"
            )
        self.url_map["/tb/communiques-de-presse/"] = "/communiques/"
        for low, slug in self.petitions.items():
            self.url_map[f"/ml/petition/{slug}/"] = f"/petitions/{low}/"

    # -- media --------------------------------------------------------

    def media(self, where: str, field_value: str, bundle: Path) -> str | None:
        """Copy an asset (e.g. 'header/x.jpg') into a bundle; return its name."""
        if not field_value:
            return None
        src = ASSETS_SRC / field_value
        if not src.is_file():
            self.missing.append(f"{where}: {field_value}")
            self.report.add("Missing media", where, field_value)
            return None
        self.writer.copy(src, bundle / field_value)
        return field_value

    def static_media(self, where: str, field_value: str, bundle: Path) -> str | None:
        """Copy an old static file (e.g. 'asso_tn/x.jpg') into a bundle."""
        if not field_value:
            return None
        src = STATIC_SRC / field_value
        if not src.is_file():
            self.missing.append(f"{where}: {field_value}")
            self.report.add("Missing media", where, field_value)
            return None
        name = Path(field_value).name
        self.writer.copy(src, bundle / name)
        return name

    def asset(
        self, where: str, field_value: str, dest_dir: str, static: bool = False
    ) -> str | None:
        """Copy an asset (or old static file) into assets/<dest_dir>/."""
        if not field_value:
            return None
        src = (STATIC_SRC if static else ASSETS_SRC) / field_value
        if not src.is_file():
            self.missing.append(f"{where}: {field_value}")
            self.report.add("Missing media", where, field_value)
            return None
        rel = f"{dest_dir}/{Path(field_value).name}"
        self.writer.copy(src, ROOT / "assets" / rel)
        return rel

    # -- links --------------------------------------------------------

    def rewrite_url(self, where: str, url: str) -> str:
        """Make links to the old site's hosts site-relative or local."""
        url = url.strip()
        parts = urlsplit(url)
        host = parts.hostname or ""
        if host in SITE_HOSTS:
            path = parts.path or "/"
            new = self.url_map.get(path)
            if new is None and not path.endswith("/"):
                new = self.url_map.get(path + "/")
            dropped = None
            if new is None:
                dropped = (
                    self.dropped_map.get(path)
                    or self.dropped_map.get(path + "/")
                    or fixed_redirect(path)
                )
            if dropped is not None:
                new = dropped
                self.report.add(
                    "Links to dropped old pages (pointed at their redirect)",
                    where,
                    f"{url} → {new}",
                )
            elif new is None:
                self.report.add(
                    "Absolute links to unmapped old URLs (left to _redirects)",
                    where,
                    url,
                )
                new = path
            else:
                self.report.add("Absolute links rewritten", where, f"{url} → {new}")
            if parts.query:
                new += "?" + parts.query
            if parts.fragment:
                new += "#" + parts.fragment
            return new
        if host == "static.mobilitains.fr":
            path = unquote(parts.path)
            if path.startswith("/download/"):
                src = STATIC_SRC / path.lstrip("/")
                if src.is_file():
                    self.writer.copy(src, ROOT / "static" / path.lstrip("/"))
                    self.report.add(
                        "Absolute links rewritten", where, f"{url} → {path}"
                    )
                    return path
            self.missing.append(f"{where}: {url}")
            self.report.add("Missing media", where, url)
            return url
        if host == "assets.mobilitains.fr":
            self.report.add("Links to assets.mobilitains.fr kept", where, url)
        if "transport-nantes" in host:
            self.report.add("Links to transport-nantes.com", where, url)
        return url

    def is_dropped(self, where: str, slug: str, original: str) -> bool:
        """Report a slug link or CTA to a DROPPED article, if it is one."""
        if slug.strip().lower() not in DROPPED:
            return False
        self.report.add(
            "Links to dropped articles (link or CTA removed, text kept)",
            where,
            original,
        )
        return True

    def link_handler(self, where: str):
        def handle(cls: str, label: str, arg: str) -> str:
            original = f"[[{cls}:{label}]](({arg}))"
            if cls == "slug":
                path = self.item_path.get(arg.strip().lower())
                if self.is_dropped(where, arg, original):
                    return label
                if path is None:
                    self.report.add(
                        "Dangling slugs (link removed, text kept)", where, original
                    )
                    return label
                return f"[{label}]({path}/)"
            if cls in ("cta", "action"):
                path = self.item_path.get(arg.strip().lower())
                if self.is_dropped(where, arg, original):
                    return ""
                if path is None:
                    self.report.add(
                        "Broken CTAs stripped (already broken on the old site)",
                        where,
                        original,
                    )
                    return ""
                return (
                    "{{< cta href="
                    + shortcode_arg(path)
                    + " label="
                    + shortcode_arg(label)
                    + " >}}"
                )
            if cls == "externe":
                url = self.rewrite_url(where, arg)
                return f"[{label}](<{url}>)" if " " in url else f"[{label}]({url})"
            if cls == "EXTERNE":
                url = self.rewrite_url(where, arg)
                return (
                    "{{< button-externe href="
                    + shortcode_arg(url)
                    + " label="
                    + shortcode_arg(label)
                    + " >}}"
                )
            if cls == "news":
                self.report.add(
                    "Newsletter forms (wire to Brevo)", where, f"list {label}"
                )
                return (
                    "{{< newsletter list="
                    + shortcode_arg(label)
                    + " title="
                    + shortcode_arg(arg.strip())
                    + " >}}"
                )
            if cls == "panel":
                return "{{< panel " + shortcode_arg(arg.strip()) + " >}}"
            if cls == "petition":
                low = arg.strip().lower()
                if low not in self.petitions:
                    self.report.add("Unknown petitions (text kept)", where, original)
                    return label
                return f"[{label}](/petitions/{low}/)"
            if cls == "don":
                self.report.add("Donation markup stripped", where, original)
                return ""
            if cls == "contact":
                self.report.add("Contact buttons stripped", where, original)
                return ""
            self.report.add("Unknown link classes (kept as text)", where, original)
            return original

        return handle

    def convert(self, where: str, text: str | None) -> str:
        body = transform(clean(text), self.link_handler(where)).strip()
        for m in sorted(set(EMAIL_RE.findall(body))):
            self.report.add("Email addresses in published content", where, m)
        # Plain markdown links to the old site's hosts.
        body = MD_LINK_RE.sub(
            lambda m: "](" + self.rewrite_url(where, m.group(1)) + ")", body
        )
        for m in sorted(set(PLAIN_SITE_URL_RE.findall(body))):
            self.report.add(
                "Absolute site URLs in plain text (not rewritten)", where, m
            )
        # markdown2 accepted "##Title" as a heading; CommonMark needs a space.
        fixed = HEADING_RE.sub(r"\1 \2", body)
        if fixed != body:
            self.report.add("Headings given a space after #", where, "fixed")
        return fixed

    def cta_block(self, where: str, slug: str, label: str) -> str:
        if not slug:
            return ""
        path = self.item_path.get(slug.strip().lower())
        if self.is_dropped(where, slug, f"cta to {slug}"):
            return ""
        if path is None:
            self.report.add(
                "Broken CTAs stripped (already broken on the old site)",
                where,
                f"cta to {slug}",
            )
            return ""
        return (
            "{{< cta href="
            + shortcode_arg(path)
            + " label="
            + shortcode_arg(label.strip())
            + ' style="block" >}}'
        )

    @staticmethod
    def body_image(src: str | None, alt: str) -> str:
        if not src:
            return ""
        return (
            "{{< body-image src="
            + shortcode_arg(src)
            + " alt="
            + shortcode_arg(alt.strip())
            + " >}}"
        )

    @staticmethod
    def join(parts: list[str]) -> str:
        return "\n\n".join(p for p in parts if p) + "\n"

    # -- objects ------------------------------------------------------

    def common_front(self, r: dict, where: str, bundle: Path, legacy_url: str) -> dict:
        if r.get("author_notes") and r["author_notes"].strip():
            self.private_notes[where] = clean(r["author_notes"])
        return {
            "title": r["title"].strip(),
            "date": iso(r["first_publication_date"] or r["publication_date"]),
            "lastmod": iso(r["publication_date"]),
            "header": {
                "image": self.media(where, r["header_image"], bundle),
                "title": r["header_title"].strip(),
                "description": r["header_description"].strip(),
            },
            "social_description": clean(r["social_description"]),
            "og": {
                "title": r["og_title"].strip(),
                "description": clean(r["og_description"]),
                "image": self.media(where, r["og_image"], bundle),
            },
            "twitter": {
                "title": r["twitter_title"].strip(),
                "description": clean(r["twitter_description"]),
                "image": self.media(where, r["twitter_image"], bundle),
            },
            "legacy_url": legacy_url,
        }

    def export_items(self) -> None:
        for r in sorted(self.items, key=lambda r: r["slug"].lower()):
            slug = r["slug"]
            where = f"item/{slug}"
            path = self.item_path[slug.lower()]
            bundle = ROOT / "content" / path.lstrip("/")
            fm = self.common_front(r, where, bundle, f"/tb/t/{slug}/")
            if r["template_name"] == "topicblog/communique_presse_1.html":
                fm["layout"] = "communique-article"
            body_img = self.media(where, r["body_image"], bundle)
            body = self.join(
                [
                    self.convert(where, r["body_text_1_md"]),
                    self.cta_block(where, r["cta_1_slug"], r["cta_1_label"]),
                    self.convert(where, r["body_text_2_md"]),
                    self.cta_block(where, r["cta_2_slug"], r["cta_2_label"]),
                    self.body_image(body_img, r["body_image_alt_text"]),
                    self.convert(where, r["body_text_3_md"]),
                    self.cta_block(where, r["cta_3_slug"], r["cta_3_label"]),
                ]
            )
            body = self.edit(where, slug.lower(), body)
            self.writer.text(bundle / "index.md", front_matter(fm) + "\n" + body)
        self.counts["Articles"] = len(self.items)

    def edit(self, where: str, low: str, body: str) -> str:
        for old, new in ITEM_EDITS.get(low, []):
            if body.count(old) != 1:
                raise RuntimeError(
                    f"{where}: ITEM_EDITS anchor not found once: {old!r}"
                )
            body = body.replace(old, new)
            self.report.add("Edited after export (ITEM_EDITS)", where, repr(old[:60]))
        return body

    def export_press(self) -> None:
        for r in sorted(self.press, key=lambda r: r["slug"].lower()):
            slug = r["slug"]
            where = f"press/{slug}"
            bundle = ROOT / "content" / self.press_path[slug.lower()].lstrip("/")
            fm = self.common_front(r, where, bundle, f"/tb/p/{slug}/")
            fm["subject"] = r["subject"].strip()
            img = self.media(where, r["body_image_1"], bundle)
            body = self.join(
                [
                    self.convert(where, r["body_text_1_md"]),
                    self.body_image(img, r["body_image_1_alt_text"]),
                ]
            )
            self.writer.text(bundle / "index.md", front_matter(fm) + "\n" + body)
        self.counts["Press releases"] = len(self.press)

    def export_emails(self) -> None:
        for r in sorted(self.emails, key=lambda r: r["slug"].lower()):
            slug = r["slug"]
            where = f"email/{slug}"
            bundle = ROOT / "content" / self.email_path[slug.lower()].lstrip("/")
            fm = self.common_front(r, where, bundle, f"/tb/e/{slug}/")
            fm["subject"] = r["subject"].strip()
            img1 = self.media(where, r["body_image_1"], bundle)
            img2 = self.media(where, r["body_image_2"], bundle)
            body = self.join(
                [
                    self.convert(where, r["body_text_1_md"]),
                    self.cta_block(where, r["cta_1_slug"], r["cta_1_label"]),
                    self.body_image(img1, r["body_image_1_alt_text"]),
                    self.convert(where, r["body_text_2_md"]),
                    self.cta_block(where, r["cta_2_slug"], r["cta_2_label"]),
                    self.body_image(img2, r["body_image_2_alt_text"]),
                ]
            )
            self.writer.text(bundle / "index.md", front_matter(fm) + "\n" + body)
        self.counts["Newsletters"] = len(self.emails)

    def export_launchers(self) -> None:
        data = {}
        for r in sorted(self.launchers, key=lambda r: r["slug"].lower()):
            where = f"launcher/{r['slug']}"
            if r["article_slug"].strip().lower() in DROPPED:
                self.report.add("Dropped", where, f"its article {r['article_slug']}")
                continue
            article = self.item_path.get(r["article_slug"].strip().lower())
            if article is None:
                self.report.add(
                    "Launchers with a missing article (skipped)",
                    where,
                    r["article_slug"],
                )
                continue
            data[r["slug"]] = {
                "headline": r["headline"].strip(),
                "text": clean(r["launcher_text_md"]),
                "image": self.asset(where, r["launcher_image"], "launchers"),
                "image_alt": r["launcher_image_alt_text"].strip(),
                "article": article,
                "teaser_chars": r["teaser_chars"],
            }
        out = "# Generated by tools/export/export.py.\n" + yaml.safe_dump(
            data, allow_unicode=True, sort_keys=False, width=1000
        )
        self.writer.text(ROOT / "data" / "launchers.yaml", out)
        self.counts["Launchers"] = len(data)

    def export_panels(self) -> None:
        for r in sorted(self.panels, key=lambda r: r["slug"].lower()):
            where = f"panel/{r['slug']}"
            data = {
                "title": r["title"].strip(),
                "body": self.convert(where, r["body_text_1_md"]),
                "image": self.asset(where, r["body_image_1"], "panels"),
                "image_alt": r["body_image_1_alt_text"].strip(),
            }
            out = "# Generated by tools/export/export.py.\n" + yaml.safe_dump(
                data, allow_unicode=True, sort_keys=False, width=1000
            )
            self.writer.text(ROOT / "data" / "panels" / f"{r['slug']}.yaml", out)
        self.counts["Panels"] = len(self.panels)

    def export_petitions(self) -> None:
        for r in self.petition_rows:
            slug = r["slug"]
            where = f"petition/{slug}"
            bundle = ROOT / "content" / "petitions" / slug.lower()
            # The old view hard-coded the hero for every petition.
            fm = {
                "title": r["og_title"].strip() or r["twitter_title"].strip() or slug,
                "date": iso(r["list_created"]),
                "header": {
                    "image": self.static_media(where, PETITION_HERO, bundle),
                    "title": "C'est l'heure de changer",
                },
                "social_description": clean(r["meta_description"]),
                "og": {
                    "title": r["og_title"].strip(),
                    "description": clean(r["og_description"]),
                    "image": self.static_media(where, r["og_image"], bundle),
                },
                "twitter": {
                    "title": r["twitter_title"].strip(),
                    "description": clean(r["twitter_description"]),
                    "image": self.static_media(where, r["twitter_image"], bundle),
                },
                "legacy_url": f"/ml/petition/{slug}/",
            }

            def boxed(colour: str, md: str) -> str:
                if not md:
                    return ""
                return f'{{{{< box colour="{colour}" >}}}}\n{md}\n{{{{< /box >}}}}'

            body = self.join(
                [
                    self.convert(where, r["petition1_md"]),
                    boxed("blue", self.convert(where, r["petition2_md"])),
                    self.convert(where, r["petition3_md"]),
                    boxed("orange", self.convert(where, r["petition4_md"])),
                ]
            )
            self.writer.text(bundle / "index.md", front_matter(fm) + "\n" + body)
        self.counts["Petitions"] = len(self.petition_rows)

    def export_press_mentions(self) -> None:
        data = []
        for r in self.press_mentions:
            where = f"press_mention/{r['id']}"
            data.append(
                {
                    "newspaper": r["newspaper_name"].strip(),
                    "url": r["article_link"].strip(),
                    "title": r["article_title"].strip(),
                    "summary": clean(r["article_summary"]),
                    "date": r["article_publication_date"].isoformat(),
                    "image": self.asset(where, r["og_image"], "press"),
                }
            )
        data = [{k: v for k, v in d.items() if v} for d in data]
        out = "# Generated by tools/export/export.py.\n" + yaml.safe_dump(
            data, allow_unicode=True, sort_keys=False, width=1000
        )
        self.writer.text(ROOT / "data" / "press_mentions.yaml", out)
        self.counts["Press mentions"] = len(data)

    def redirects(self) -> str:
        """The _redirects file: exact old URLs first, then the splat rules."""
        exact: dict[str, str] = {}
        for old, new in [
            *self.url_map.items(),
            *self.dropped_map.items(),
            *EXACT_REDIRECTS,
        ]:
            # It is not documented whether Cloudflare treats /a and /a/
            # as the same.  Django's APPEND_SLASH answered /a for routes
            # ending in a slash, so list both forms of those.
            for variant in {old, old.rstrip("/") or "/"}:
                if exact.setdefault(variant, new) != new:
                    raise RuntimeError(f"conflicting redirects for {variant}")
        lines = [
            "# Generated by tools/export/export.py.  Do not edit by hand:",
            "# change the exporter (or, after cutover, this file) instead.",
            "",
        ]
        lines += [f"{old} {exact[old]} 301" for old in sorted(exact)]
        lines += [""]
        lines += [f"{old} {new} 301" for old, new in SPLAT_REDIRECTS]
        for line in lines:
            if len(line) > 1000:
                raise RuntimeError(f"redirect rule too long: {line[:80]}...")
        return "\n".join(lines) + "\n"

    # -- run ----------------------------------------------------------

    def run(self) -> int:
        self.load()
        self.writer.remove_previous()
        try:
            self.export_all()
        except BaseException:
            self.writer.save_manifest(failed=True)
            raise
        self.writer.save_manifest()

        private = EXPORT_DIR / "private"
        private.mkdir(exist_ok=True)
        (private / "author_notes.yaml").write_text(
            yaml.safe_dump(self.private_notes, allow_unicode=True, width=1000)
        )

        if self.missing and not self.allow_missing:
            print(
                "Missing media (rerun with --allow-missing to continue):",
                file=sys.stderr,
            )
            for m in sorted(set(self.missing)):
                print(f"  {m}", file=sys.stderr)
            return 1
        print(f"Exported: {self.counts}")
        return 0

    def export_all(self) -> None:
        self.export_items()
        self.export_press()
        self.export_emails()
        self.export_launchers()
        self.export_panels()
        self.export_petitions()
        self.export_press_mentions()
        surveys.export(self)
        self.writer.text(ROOT / "static" / "_redirects", self.redirects())

        buf = io.StringIO()
        w = csv.writer(buf, lineterminator="\n")
        w.writerow(["old", "new"])
        for old, new in sorted({**self.url_map, **self.dropped_map}.items()):
            w.writerow([old, new])
        self.writer.text(EXPORT_DIR / "url-map.csv", buf.getvalue())
        self.writer.text(EXPORT_DIR / "report.md", self.report.render(self.counts))


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--dsn", default=os.environ.get("TN_DSN", DEFAULT_DSN))
    ap.add_argument("--allow-missing", action="store_true")
    args = ap.parse_args()
    with psycopg.connect(args.dsn) as conn:
        return Exporter(conn, args.allow_missing).run()


if __name__ == "__main__":
    sys.exit(main())
