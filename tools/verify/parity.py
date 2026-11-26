"""Content parity (plan, "Verification"): compare the main text of each
exported page on the old live site with the new build.

Old pages are fetched once from --old (the live Django site) and cached
in --cache; new pages are read from a build directory.  Text between the
navigation bar and the footer is compared word by word; pages below
--threshold similarity are listed with a short diff.  Expected
differences are stripped contact/donation buttons, Cloudflare email
obfuscation and markdown2 vs Goldmark.

Only meaningful before cutover, while --old is still the Django site
(or later against a saved --cache).  Exits non-zero if any old page
could not be fetched or any new page is missing.

Usage: python tools/verify/parity.py [--public DIR] [--cache DIR] [--threshold 0.97]
"""

import argparse
import csv
import difflib
import hashlib
import re
import sys
import time
import urllib.error
import urllib.request
from html import unescape
from pathlib import Path

from deployed import PUBLIC, ROOT, Site

URL_MAP = ROOT / "tools" / "export" / "url-map.csv"
KINDS = ("/tb/t/", "/tb/p/", "/tb/e/", "/ml/petition/")


def main_text(html: str) -> list[str]:
    start = html.find("</nav>")
    end = html.rfind("<footer")
    html = html[start if start >= 0 else 0 : end if end >= 0 else len(html)]
    html = re.sub(r"(?is)<(script|style|form)\b.*?</\1>", " ", html)
    text = unescape(re.sub(r"(?s)<[^>]+>", " ", html))
    text = text.replace(" ", " ").replace(" ", " ")
    return text.split()


def fetch(url: str, cache: Path) -> str | None:
    f = cache / (hashlib.sha1(url.encode()).hexdigest() + ".html")
    if f.exists():
        return f.read_text()
    req = urllib.request.Request(
        url, headers={"User-Agent": "Mozilla/5.0 (compatible; mobilitains-parity)"}
    )
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            html = r.read().decode("utf-8", "replace")
    except urllib.error.HTTPError as e:
        print(f"{url}: HTTP {e.code}", file=sys.stderr)
        return None
    except (urllib.error.URLError, TimeoutError) as e:
        print(f"{url}: {e}", file=sys.stderr)
        return None
    cache.mkdir(parents=True, exist_ok=True)
    f.write_text(html)
    time.sleep(0.5)  # be gentle with the old server
    return html


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--old", default="https://www.mobilitains.fr")
    ap.add_argument("--public", type=Path, default=PUBLIC)
    ap.add_argument("--cache", type=Path, default=ROOT / ".parity-cache")
    ap.add_argument("--threshold", type=float, default=0.97)
    args = ap.parse_args()

    site = Site(args.public)
    rows = list(csv.DictReader(URL_MAP.open()))
    results = []
    unfetched = []
    for row in rows:
        old, new = row["old"], row["new"]
        if not old.startswith(KINDS):
            continue
        status, final, _ = site.resolve(new)
        page = args.public / final.lstrip("/") / "index.html"
        if status != 200 or not page.is_file():
            results.append((0.0, old, new, ["new page missing"]))
            continue
        html = fetch(args.old + old, args.cache)
        if html is None:
            unfetched.append(old)
            continue
        a, b = main_text(html), main_text(page.read_text())
        ratio = difflib.SequenceMatcher(None, a, b, autojunk=False).ratio()
        diff = [
            d for d in difflib.unified_diff(a, b, lineterm="", n=0) if d[:1] in "+-"
        ][2:14]
        results.append((ratio, old, new, diff))

    results.sort()
    low = [r for r in results if r[0] < args.threshold]
    print(f"{len(results)} pages compared, {len(low)} below {args.threshold}")
    if unfetched:
        print(
            f"{len(unfetched)} old pages could not be fetched: {', '.join(unfetched)}"
        )
    for ratio, old, new, diff in low:
        print(f"\n{ratio:.3f}  {old} -> {new}")
        for d in diff:
            print(f"    {d}")
    missing = [r for r in results if r[0] == 0.0]
    return 1 if unfetched or missing else 0


if __name__ == "__main__":
    sys.exit(main())
