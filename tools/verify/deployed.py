"""What the deployed site would answer for a path, worked out offline.

Mirrors Cloudflare Workers static assets as configured in wrangler.jsonc:
paths that run the Worker first (assets.run_worker_first: survey share
links, worker/surveys.js, are resolved against the survey's
answers.json; the rest is proxied), then _redirects (top-most rule wins;
one splat), then assets with auto-trailing-slash HTML handling.
Matching is case-sensitive, as `wrangler dev` showed.
"""

import json
import re
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import unquote, urlsplit

ROOT = Path(__file__).resolve().parents[2]
PUBLIC = ROOT / "public"
WORKER = ROOT / "worker" / "index.js"
WRANGLER = ROOT / "wrangler.jsonc"


def proxied_prefixes() -> list[str]:
    """The PROXIED list from worker/index.js."""
    src = WORKER.read_text()
    start = src.index("export const PROXIED")
    block = src[start : src.index("];", start)]
    return re.findall(r'"(/[^"]*)"', block)


def worker_first() -> list[str]:
    """assets.run_worker_first from wrangler.jsonc: what reaches the Worker."""
    src = WRANGLER.read_text()
    block = src[src.index('"run_worker_first"') :]
    block = block[block.index("[") : block.index("]")]
    return re.findall(r'"(/[^"]*)"', block)


# worker/surveys.js SHARE_PREFIX, ID and SHARE (test_deployed.py checks).
SHARE_PREFIX = "/questionnaires/r/"
SHARE_ID = "[a-z0-9][a-z0-9-]*"
SHARE = re.compile(
    rf"^/questionnaires/r/({SHARE_ID})/({SHARE_ID})/({SHARE_ID})/({SHARE_ID})(/?)$"
)


def pattern_matches(pattern: str, path: str) -> bool:
    if pattern.endswith("/*"):
        return path.startswith(pattern[:-1])
    return path == pattern


@dataclass
class Rule:
    source: str
    dest: str
    status: int

    def match(self, path: str) -> str | None:
        if "*" not in self.source:
            return self.dest if path == self.source else None
        prefix, suffix = self.source.split("*", 1)
        if path.startswith(prefix) and path.endswith(suffix):
            splat = path[len(prefix) : len(path) - len(suffix) or None]
            return self.dest.replace(":splat", splat)
        return None


def load_redirects(public: Path = PUBLIC) -> list[Rule]:
    rules = []
    for line in (public / "_redirects").read_text().splitlines():
        parts = line.split()
        if not parts or parts[0].startswith("#"):
            continue
        status = int(parts[2]) if len(parts) > 2 else 302
        rules.append(Rule(parts[0], parts[1], status))
    return rules


class Site:
    def __init__(self, public: Path = PUBLIC) -> None:
        self.public = public
        self.rules = load_redirects(public)
        self.worker_first = worker_first()

    def is_proxied(self, path: str) -> bool:
        return any(pattern_matches(p, path) for p in self.worker_first)

    def share(self, path: str) -> tuple[int, str | None]:
        """(status, redirect target) for a survey share link."""
        m = SHARE.match(path)
        if not m:
            return 404, None
        if not m[5]:
            return 301, path + "/"
        answers = self.public / "questionnaires" / m[1] / "answers.json"
        if not answers.is_file():
            return 404, None
        key = f"{m[2]}/{m[3]}/{m[4]}"
        return (200, None) if key in json.loads(answers.read_text()) else (404, None)

    def asset(self, path: str) -> tuple[int, str | None]:
        """(status, redirect target) for a request served from the assets."""
        rel = unquote(path).lstrip("/")
        f = self.public / rel
        if path.endswith("/"):
            return (200, None) if (f / "index.html").is_file() else (404, None)
        if f.is_file():
            return 200, None
        if (f / "index.html").is_file():
            return 307, path + "/"
        if f.with_name(f.name + ".html").is_file():
            return 200, None
        return 404, None

    def resolve(self, url: str, hops: int = 5) -> tuple[int, str, list[str]]:
        """Final status and path after following redirects; plus the chain."""
        chain = []
        path = urlsplit(url).path or "/"
        for _ in range(hops):
            if path.startswith(SHARE_PREFIX):
                status, target = self.share(path)
                if target is None:
                    return status, path, chain
                chain.append(f"{status} {target}")
                path = target
                continue
            if self.is_proxied(path):
                return 0, path, chain  # 0: proxied to Django, not checked here
            for rule in self.rules:
                dest = rule.match(path)
                if dest is not None:
                    chain.append(f"{rule.status} {dest}")
                    if urlsplit(dest).netloc:
                        return 0, dest, chain  # another host: not checked here
                    path = urlsplit(dest).path
                    break
            else:
                status, target = self.asset(path)
                if target is None:
                    return status, path, chain
                chain.append(f"{status} {target}")
                path = target
        return 508, path, chain  # too many redirects
