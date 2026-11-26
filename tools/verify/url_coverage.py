"""URL coverage (plan, "Verification"): every path with at least --min
human hits in the old site's request log (utm_utm) over the last
--months must answer 200, or redirect to a 200, on the new site.

Offline by default: resolves each path against a build and _redirects
(tools/verify/deployed.py).  With --base, checks a deployed preview over
HTTP instead.  Needs the tnpg database (see prompt.md); read-only.

Usage:
  python tools/verify/url_coverage.py [--public DIR] [--base URL] [--min 5]
"""

import argparse
import os
import re
import sys
import urllib.error
import urllib.request
from pathlib import Path
from urllib.parse import quote

import psycopg
from deployed import PUBLIC, Site

DEFAULT_DSN = "host=172.17.0.2 port=5432 dbname=tn user=postgres password=pg"

# Paths the old Django site routed (transport_nantes/urls.py, plus
# /static/download/ links).  Anything else was a 404 there already: the
# log is full of vulnerability scanners.
OLD_ROUTES = re.compile(
    r"^/($|tb/|l/|ml/|questionnaire/|presse/|donation|photo/|observatoire/|"
    r"mobilito/|auth/|captcha/|d/|index2|static/download/)"
)


# Inside those prefixes but not routes on the old site either (it gave
# 404 too): Cloudflare email-obfuscation links resolved relative to /l/,
# probes, and paths Django never had.
OLD_404 = re.compile(
    r"^/(l/email-protection|l/?$|l/#|l/jobs/|l/\.|l/index\.php|index2\.php)"
)


def paths(dsn: str, months: int, minimum: int) -> list[tuple[str, int]]:
    sql = """
        select regexp_replace(split_part(base_url, '?', 1), '^https?://[^/]+', '') p,
               count(*) c
        from utm_utm
        where not ua_is_bot and timestamp > now() - make_interval(months => %s)
        group by 1 having count(*) >= %s order by 2 desc, 1
    """
    with psycopg.connect(dsn) as conn, conn.cursor() as cur:
        cur.execute(sql, (months, minimum))
        return [(p or "/", c) for p, c in cur.fetchall()]


def http_status(base: str, path: str) -> tuple[int, str]:
    """Follow redirects on the preview; return the final status and URL."""
    url = base.rstrip("/") + quote(path, safe="/%:@!$&'()*+,;=-._~")
    req = urllib.request.Request(
        url, method="GET", headers={"User-Agent": "url-coverage"}
    )
    try:
        with urllib.request.urlopen(req, timeout=20) as r:
            return r.status, r.url
    except urllib.error.HTTPError as e:
        return e.code, url


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--dsn", default=os.environ.get("TN_DSN", DEFAULT_DSN))
    ap.add_argument("--public", type=Path, default=PUBLIC)
    ap.add_argument("--base", help="check a deployed preview over HTTP")
    ap.add_argument("--months", type=int, default=24)
    ap.add_argument("--min", type=int, default=5)
    args = ap.parse_args()

    site = Site(args.public)
    counts = {
        "ok": 0,
        "redirected": 0,
        "proxied": 0,
        "not old routes": 0,
        "404 on the old site too": 0,
    }
    failures = []
    for path, hits in paths(args.dsn, args.months, args.min):
        if not OLD_ROUTES.match(path):
            counts["not old routes"] += 1
            continue
        if OLD_404.match(path):
            counts["404 on the old site too"] += 1
            continue
        if site.is_proxied(path):
            counts["proxied"] += 1
            continue
        if args.base:
            status, final = http_status(args.base, path)
            redirected = final.rstrip("/") != (args.base.rstrip("/") + path).rstrip("/")
        else:
            status, final, chain = site.resolve(path)
            redirected = bool(chain)
        if status == 0:  # redirected off the site, or to a proxied path
            counts["proxied"] += 1
        elif status == 200:
            counts["redirected" if redirected else "ok"] += 1
        else:
            failures.append((hits, path, status, final))

    print(
        ", ".join(f"{k}: {v}" for k, v in counts.items()), f"failing: {len(failures)}"
    )
    for hits, path, status, final in failures:
        print(f"{hits:6d}  {status}  {path}  -> {final}")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
