from deployed import Rule, pattern_matches, proxied_prefixes, worker_first


def test_worker_and_wrangler_agree_on_proxied_paths():
    # worker/index.js proxies a prefix and everything under it; wrangler
    # must send exactly those requests to the Worker.
    patterns = set(worker_first())
    expected = {p for prefix in proxied_prefixes() for p in (prefix, prefix + "/*")}
    assert patterns == expected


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
