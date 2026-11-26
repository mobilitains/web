"""Check the built site (public/) for broken internal links.

Every href, src and srcset that points into the site must resolve, after
_redirects, to a page or file (proxied Mobilito paths excepted), and no
link may point at the old hosts the plan retires.  Run by tools/check.sh
after the Hugo build.

Usage: python tools/verify/check_links.py [public-dir]
"""

import re
import sys
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urljoin, urlsplit

from deployed import PUBLIC, Site

OWN_HOSTS = {"www.mobilitains.fr", "mobilitains.fr"}
RETIRED = re.compile(
    r"https?://(?:static\.mobilitains\.fr|assets\.mobilitains\.fr|"
    r"(?:www\.)?transport-nantes\.com)",
    re.IGNORECASE,
)


class Links(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.links: list[str] = []

    def handle_starttag(self, tag, attrs):
        for name, value in attrs:
            if not value:
                continue
            if name in ("href", "src"):
                self.links.append(value)
            elif name == "srcset":
                self.links += [c.split()[0] for c in value.split(",") if c.strip()]
            elif name == "content" and value.startswith("http"):
                self.links.append(value)  # og:image, og:url and friends


def main(public: Path) -> int:
    site = Site(public)
    errors: dict[str, set[str]] = {}
    pages = sorted(public.rglob("*.html"))
    for page in pages:
        rel = "/" + str(page.relative_to(public))
        base = rel[: -len("index.html")] if rel.endswith("/index.html") else rel
        parser = Links()
        parser.feed(page.read_text())
        for link in parser.links:
            if RETIRED.match(link):
                errors.setdefault(f"link to a retired host: {link}", set()).add(rel)
                continue
            if link.startswith(("mailto:", "tel:", "data:", "#", "javascript:")):
                continue
            if link.startswith("/livereload.js"):
                continue  # public/ last written by a running `hugo server`
            url = urlsplit(urljoin("https://www.mobilitains.fr" + base, link))
            if url.hostname not in OWN_HOSTS:
                continue
            if url.path.startswith("/tb/"):
                errors.setdefault(f"link to an old /tb/ URL: {link}", set()).add(rel)
            status, final, _ = site.resolve(url.path)
            if status not in (0, 200):
                errors.setdefault(f"{status}: {link}", set()).add(rel)
    for problem in sorted(errors):
        where = sorted(errors[problem])
        more = f" (and {len(where) - 3} more)" if len(where) > 3 else ""
        print(f"{problem}\n    on {', '.join(where[:3])}{more}")
    print(f"check_links: {len(pages)} pages, {len(errors)} problems", file=sys.stderr)
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main(Path(sys.argv[1]) if len(sys.argv) > 1 else PUBLIC))
