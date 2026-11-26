import assert from "node:assert/strict";
import { afterEach, test } from "node:test";

import worker, { isProxied } from "./index.js";

const env = {
  DJANGO_ORIGIN: "https://django.example.org",
  ASSETS: { fetch: async () => new Response("asset") },
};
const realFetch = globalThis.fetch;
afterEach(() => {
  globalThis.fetch = realFetch;
});

test("only the Mobilito and account paths are proxied", () => {
  assert.ok(isProxied("/mobilito"));
  assert.ok(isProxied("/mobilito/ajax/create-event/"));
  assert.ok(isProxied("/auth/in"));
  assert.ok(isProxied("/l/preferences/"));
  assert.ok(!isProxied("/mobilitains"));
  assert.ok(!isProxied("/l/mentions-legales"));
  assert.ok(!isProxied("/"));
});

test("other paths are served from the assets", async () => {
  const r = await worker.fetch(new Request("https://www.mobilitains.fr/velopolitain/"), env);
  assert.equal(await r.text(), "asset");
});

test("proxied requests keep method, body, query and forwarded host", async () => {
  let seen;
  globalThis.fetch = async (url, init) => {
    seen = { url: String(url), init, body: await new Response(init.body).text() };
    return new Response("ok");
  };
  const req = new Request("https://www.mobilitains.fr/mobilito/ajax/create-event/?x=1", {
    method: "POST",
    body: "a=1",
    headers: { cookie: "sessionid=s" },
  });
  const r = await worker.fetch(req, env);
  assert.equal(await r.text(), "ok");
  assert.equal(seen.url, "https://django.example.org/mobilito/ajax/create-event/?x=1");
  assert.equal(seen.init.method, "POST");
  assert.equal(seen.body, "a=1");
  assert.equal(seen.init.redirect, "manual");
  assert.equal(seen.init.headers.get("x-forwarded-host"), "www.mobilitains.fr");
  assert.equal(seen.init.headers.get("x-forwarded-proto"), "https");
  assert.equal(seen.init.headers.get("cookie"), "sessionid=s");
  assert.equal(seen.init.headers.get("host"), null);
});

test("client-supplied addresses are replaced; the origin secret is sent", async () => {
  let headers;
  globalThis.fetch = async (url, init) => {
    headers = init.headers;
    return new Response("ok");
  };
  const req = new Request("https://www.mobilitains.fr/auth/in", {
    headers: {
      "cf-connecting-ip": "192.0.2.7",
      "x-forwarded-for": "203.0.113.9",
      "x-real-ip": "203.0.113.9",
      "x-mobilitains-proxy": "forged",
    },
  });
  await worker.fetch(req, { ...env, PROXY_SECRET: "s3cret" });
  assert.equal(headers.get("x-forwarded-for"), "192.0.2.7");
  assert.equal(headers.get("x-real-ip"), null);
  assert.equal(headers.get("x-mobilitains-proxy"), "s3cret");
});

test("without a secret, no client-sent proxy header reaches the origin", async () => {
  let headers;
  globalThis.fetch = async (url, init) => {
    headers = init.headers;
    return new Response("ok");
  };
  const req = new Request("https://www.mobilitains.fr/auth/in", {
    headers: { "x-mobilitains-proxy": "forged", "x-forwarded-for": "203.0.113.9" },
  });
  await worker.fetch(req, env);
  assert.equal(headers.get("x-mobilitains-proxy"), null);
  assert.equal(headers.get("x-forwarded-for"), null);
});

test("redirects to the origin hostname are rewritten to the public one", async () => {
  globalThis.fetch = async () =>
    new Response(null, {
      status: 302,
      headers: { Location: "https://django.example.org/auth/in?next=/mobilito/" },
    });
  const r = await worker.fetch(new Request("https://www.mobilitains.fr/mobilito/enregistrement/"), env);
  assert.equal(r.status, 302);
  assert.equal(r.headers.get("location"), "https://www.mobilitains.fr/auth/in?next=/mobilito/");
});

test("relative redirects are left alone", async () => {
  globalThis.fetch = async () =>
    new Response(null, { status: 302, headers: { Location: "/mobilito/merci/" } });
  const r = await worker.fetch(new Request("https://www.mobilitains.fr/mobilito/x"), env);
  assert.equal(r.headers.get("location"), "/mobilito/merci/");
});

test("redirects to third-party hosts are left alone", async () => {
  globalThis.fetch = async () =>
    new Response(null, { status: 302, headers: { Location: "https://example.com/a" } });
  const r = await worker.fetch(new Request("https://www.mobilitains.fr/auth/out"), env);
  assert.equal(r.headers.get("location"), "https://example.com/a");
});

test("an unconfigured origin fails clearly", async () => {
  const r = await worker.fetch(new Request("https://www.mobilitains.fr/mobilito/"), {
    ...env,
    DJANGO_ORIGIN: "",
  });
  assert.equal(r.status, 503);
});
