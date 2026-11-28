import assert from "node:assert/strict";
import { test } from "node:test";

import worker from "./index.js";
import { parseShare, share } from "./surveys.js";

const ANSWERS = {
  "44-loire/liste-x/q3": {
    title: "Liste X : Vélo",
    og_title: "Vélo : Liste X",
    description: "Oui, des pistes <partout> & vite.",
  },
};

// Node has no HTMLRewriter: this one records what would be written, per
// selector, and returns the page untouched.  wrangler dev runs the real one.
class FakeRewriter {
  static last;
  constructor() {
    this.handlers = {};
    FakeRewriter.last = this;
  }
  on(selector, handler) {
    this.handlers[selector] = handler;
    return this;
  }
  transform(response) {
    return response;
  }
  written(selector) {
    const seen = {};
    this.handlers[selector].element({
      setAttribute: (name, value) => (seen[name] = value),
      setInnerContent: (value) => (seen.inner = value),
    });
    return seen;
  }
}

function assets(files) {
  const calls = [];
  return {
    calls,
    async fetch(req) {
      const { pathname } = new URL(req.url);
      calls.push({ pathname, headers: req.headers });
      if (pathname in files) {
        return new Response(files[pathname], {
          headers: { "content-type": "text/html", etag: '"page"' },
        });
      }
      return new Response("404 page", { status: 404 });
    },
  };
}

const site = () =>
  assets({
    "/questionnaires/s/": "<html>survey page</html>",
    "/questionnaires/s/answers.json": JSON.stringify(ANSWERS),
  });

const req = (path, init) => new Request("https://www.mobilitains.fr" + path, init);

test("share paths are slugs only, and say whether they end in a slash", () => {
  assert.deepEqual(parseShare("/questionnaires/r/s/44-loire/liste-x/q3/"), {
    survey: "s",
    key: "44-loire/liste-x/q3",
    slash: true,
  });
  assert.equal(parseShare("/questionnaires/r/s/44-loire/liste-x/q3").slash, false);
  assert.equal(parseShare("/questionnaires/r/s/44-loire/liste-x/"), null);
  assert.equal(parseShare("/questionnaires/r/s/../liste-x/q3/"), null);
  assert.equal(parseShare("/questionnaires/r/s/44-loire/Liste-X/q3/"), null);
  assert.equal(parseShare("/questionnaires/r/s/a/b/c/d/"), null);
});

test("a share link is the survey page with the answer's card", async () => {
  const env = { ASSETS: site() };
  const r = await share(
    req("/questionnaires/r/s/44-loire/liste-x/q3/", { headers: { "if-none-match": '"page"' } }),
    env,
    FakeRewriter,
  );
  assert.equal(r.status, 200);
  assert.equal(await r.text(), "<html>survey page</html>");
  assert.equal(r.headers.get("etag"), null);
  assert.equal(r.headers.get("link"), '<https://www.mobilitains.fr/questionnaires/s/>; rel="canonical"');
  // The survey page is fetched without the client's conditional headers.
  const page = env.ASSETS.calls.find((c) => c.pathname === "/questionnaires/s/");
  assert.equal(page.headers.get("if-none-match"), null);

  const rw = FakeRewriter.last;
  assert.equal(rw.written("title").inner, "Liste X : Vélo");
  assert.equal(rw.written('meta[property="og:title"]').content, "Vélo : Liste X");
  assert.equal(rw.written('meta[name="twitter:title"]').content, "Vélo : Liste X");
  for (const sel of [
    'meta[name="description"]',
    'meta[property="og:description"]',
    'meta[name="twitter:description"]',
  ]) {
    assert.equal(rw.written(sel).content, "Oui, des pistes <partout> & vite.");
  }
  assert.equal(
    rw.written('meta[property="og:url"]').content,
    "https://www.mobilitains.fr/questionnaires/r/s/44-loire/liste-x/q3/",
  );
});

test("the query string is not part of og:url", async () => {
  await share(req("/questionnaires/r/s/44-loire/liste-x/q3/?fbclid=x"), { ASSETS: site() }, FakeRewriter);
  assert.equal(
    FakeRewriter.last.written('meta[property="og:url"]').content,
    "https://www.mobilitains.fr/questionnaires/r/s/44-loire/liste-x/q3/",
  );
});

test("HEAD gets the headers and no body", async () => {
  const r = await share(req("/questionnaires/r/s/44-loire/liste-x/q3/", { method: "HEAD" }), { ASSETS: site() }, FakeRewriter);
  assert.equal(r.status, 200);
  assert.equal(r.body, null);
});

test("without the trailing slash, a permanent redirect adds it", async () => {
  const r = await share(req("/questionnaires/r/s/44-loire/liste-x/q3?x=1"), { ASSETS: site() }, FakeRewriter);
  assert.equal(r.status, 301);
  assert.equal(r.headers.get("location"), "https://www.mobilitains.fr/questionnaires/r/s/44-loire/liste-x/q3/?x=1");
});

test("unknown answers, surveys and malformed paths get the 404 page", async () => {
  for (const path of [
    "/questionnaires/r/s/44-loire/liste-x/q9/",
    "/questionnaires/r/s/44-loire/constructor/q3/",
    "/questionnaires/r/nope/44-loire/liste-x/q3/",
    "/questionnaires/r/s/44-loire/",
  ]) {
    const r = await share(req(path), { ASSETS: site() }, FakeRewriter);
    assert.equal(r.status, 404, path);
    assert.equal(await r.text(), "404 page", path);
  }
});

test("a broken answers.json is a 404, not a crash", async () => {
  const env = {
    ASSETS: assets({ "/questionnaires/s/": "page", "/questionnaires/s/answers.json": "{not json" }),
  };
  const r = await share(req("/questionnaires/r/s/44-loire/liste-x/q3/"), env, FakeRewriter);
  assert.equal(r.status, 404);
});

test("only GET and HEAD", async () => {
  const r = await share(req("/questionnaires/r/s/44-loire/liste-x/q3/", { method: "POST" }), { ASSETS: site() }, FakeRewriter);
  assert.equal(r.status, 405);
});

test("the Worker routes share links here, not to Django", async () => {
  // Through the default HTMLRewriter, absent in Node: a 404 path avoids it.
  const r = await worker.fetch(req("/questionnaires/r/s/44-loire/liste-x/q9/"), { ASSETS: site() });
  assert.equal(r.status, 404);
  assert.equal(await r.text(), "404 page");
});
