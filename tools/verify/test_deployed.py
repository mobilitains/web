import json
import re

from deployed import (
    ROOT,
    SHARE_ID,
    SHARE_PREFIX,
    Rule,
    Site,
    pattern_matches,
    proxied_prefixes,
    worker_first,
)


def test_worker_and_wrangler_agree_on_worker_paths():
    # worker/index.js proxies a prefix and everything under it, and
    # serves survey share links; wrangler must send exactly those
    # requests to the Worker.
    patterns = set(worker_first())
    expected = {p for prefix in proxied_prefixes() for p in (prefix, prefix + "/*")}
    assert patterns == expected | {SHARE_PREFIX + "*"}
    src = (ROOT / "worker" / "surveys.js").read_text()
    assert re.search(r'SHARE_PREFIX = "([^"]*)"', src)[1] == SHARE_PREFIX
    # The offline model accepts exactly the share paths the Worker does.
    assert re.search(r'const ID = "([^"]*)"', src)[1] == SHARE_ID
    assert "(${ID})/(${ID})/(${ID})/(${ID})(/?)$" in src


def test_share_links(tmp_path):
    (tmp_path / "_redirects").write_text("/old /questionnaires/r/s/c/r/q1/ 301\n")
    d = tmp_path / "questionnaires" / "s"
    d.mkdir(parents=True)
    (d / "index.html").write_text("survey")
    (d / "answers.json").write_text(json.dumps({"c/r/q1": {}}))
    site = Site(tmp_path)
    assert site.resolve("/questionnaires/r/s/c/r/q1/")[0] == 200
    assert site.resolve("/questionnaires/r/s/c/r/q1")[:2] == (
        200,
        "/questionnaires/r/s/c/r/q1/",
    )
    assert site.resolve("/old")[0] == 200
    assert site.resolve("/questionnaires/r/s/c/r/q2/")[0] == 404
    assert site.resolve("/questionnaires/r/t/c/r/q1/")[0] == 404
    assert site.resolve("/questionnaires/r/s/c/")[0] == 404


def test_pattern_matching():
    assert pattern_matches("/auth/*", "/auth/in")
    assert pattern_matches("/auth/*", "/auth/")
    assert not pattern_matches("/auth/*", "/auth")
    assert pattern_matches("/auth", "/auth")
    assert not pattern_matches("/auth", "/authx")


def test_splat_rule():
    r = Rule("/static/download/*", "/download/:splat", 301)
    assert r.match("/static/download/a.pdf") == "/download/a.pdf"
    assert r.match("/static/x") is None
    assert Rule("/a", "/b", 301).match("/a/") is None
