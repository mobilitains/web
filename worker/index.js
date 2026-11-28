// Cloudflare Worker in front of the static site (public/, served as
// assets).  It only runs for the paths listed in wrangler.jsonc
// run_worker_first: the Mobilito app and the account pages it needs
// stay on the old Django server until Mobilito has moved, and are
// proxied there; survey share links get their own social card
// (surveys.js).  Everything else is a static asset, with _redirects
// and _headers applied by Cloudflare.

import { SHARE_PREFIX, share } from "./surveys.js";

// Keep in step with assets.run_worker_first in wrangler.jsonc.
export const PROXIED = [
  "/mobilito",
  // Mobilito's recording views require login (email link + captcha).
  "/auth",
  "/captcha",
  // Account pages linked from Mobilito's templates.
  "/l/edit-username",
  "/l/preferences",
];

export function isProxied(pathname) {
  return PROXIED.some((p) => pathname === p || pathname.startsWith(p + "/"));
}

export async function proxy(request, env) {
  const url = new URL(request.url);
  const origin = new URL(env.DJANGO_ORIGIN);
  const target = new URL(url.pathname + url.search, origin);

  const headers = new Headers(request.headers);
  // Django builds absolute URLs (login emails, redirects) from these,
  // with USE_X_FORWARDED_HOST = True.
  headers.delete("host");
  headers.set("X-Forwarded-Host", url.host);
  headers.set("X-Forwarded-Proto", url.protocol.replace(":", ""));
  // The client address as Cloudflare saw it, never as the client claims.
  headers.delete("x-real-ip");
  const ip = request.headers.get("cf-connecting-ip");
  if (ip) headers.set("X-Forwarded-For", ip);
  else headers.delete("x-forwarded-for");
  // Lets the origin refuse anything that did not come through here
  // (docs/deploy.md); a Wrangler secret, not a var.
  headers.delete("x-mobilitains-proxy");
  if (env.PROXY_SECRET) headers.set("X-Mobilitains-Proxy", env.PROXY_SECRET);

  const hasBody = !["GET", "HEAD"].includes(request.method);
  const response = await fetch(target, {
    method: request.method,
    headers,
    body: hasBody ? request.body : undefined,
    redirect: "manual",
  });

  // Keep visitors on the public hostname if Django redirects to its own.
  const location = response.headers.get("Location");
  if (location && /^https?:\/\//i.test(location)) {
    const loc = new URL(location);
    if (loc.host === origin.host) {
      loc.protocol = url.protocol;
      loc.host = url.host;
      const out = new Response(response.body, response);
      out.headers.set("Location", loc.toString());
      return out;
    }
  }
  return response;
}

export default {
  async fetch(request, env) {
    const { pathname } = new URL(request.url);
    if (pathname.startsWith(SHARE_PREFIX)) return share(request, env);
    if (isProxied(pathname)) {
      if (!env.DJANGO_ORIGIN) {
        return new Response("DJANGO_ORIGIN is not configured", { status: 503 });
      }
      return proxy(request, env);
    }
    return env.ASSETS.fetch(request);
  },
};
