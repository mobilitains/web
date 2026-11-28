// Survey share links (plan, "Candidate surveys as data"):
// /questionnaires/r/<survey>/<constituency>/<responder>/<question>/ is the
// survey page served with that answer's title and social card, so every
// answer can be shared with a card of its own without a page of its own.
// Social networks run no script and a #fragment never reaches the server,
// hence doing it here.  The page's script opens the answer.

// Keep in step with assets.run_worker_first in wrangler.jsonc.
export const SHARE_PREFIX = "/questionnaires/r/";

// Ids are slugs; the build stops on any other (content/questionnaires/_content.gotmpl).
const ID = "[a-z0-9][a-z0-9-]*";
const SHARE = new RegExp(`^/questionnaires/r/(${ID})/(${ID})/(${ID})/(${ID})(/?)$`);

export function parseShare(pathname) {
  const m = SHARE.exec(pathname);
  if (!m) return null;
  return { survey: m[1], key: `${m[2]}/${m[3]}/${m[4]}`, slash: m[5] === "/" };
}

// The survey page's head, rewritten for one answer.  entry comes from the
// survey's answers.json; HTMLRewriter escapes what it writes.
export function rewrite(page, entry, shareUrl, Rewriter = globalThis.HTMLRewriter) {
  const content = (value) => ({
    element(el) {
      el.setAttribute("content", value);
    },
  });
  return new Rewriter()
    .on("title", {
      element(el) {
        el.setInnerContent(entry.title);
      },
    })
    .on('meta[name="description"]', content(entry.description))
    .on('meta[property="og:title"]', content(entry.og_title))
    .on('meta[property="og:description"]', content(entry.description))
    .on('meta[property="og:url"]', content(shareUrl))
    .on('meta[name="twitter:title"]', content(entry.og_title))
    .on('meta[name="twitter:description"]', content(entry.description))
    .transform(page);
}

export async function share(request, env, Rewriter = globalThis.HTMLRewriter) {
  if (!["GET", "HEAD"].includes(request.method)) {
    return new Response(null, { status: 405, headers: { Allow: "GET, HEAD" } });
  }
  const url = new URL(request.url);
  const s = parseShare(url.pathname);
  // Not an asset either, so this is the site's 404 page, with status 404;
  // its script sends a share link it cannot parse nowhere.
  if (!s) return env.ASSETS.fetch(request);
  if (!s.slash) {
    url.pathname += "/";
    return Response.redirect(url.toString(), 301);
  }

  const base = `${url.origin}/questionnaires/${s.survey}/`;
  const index = await env.ASSETS.fetch(new Request(base + "answers.json"));
  let entry;
  if (index.ok) {
    try {
      const answers = await index.json();
      if (Object.hasOwn(answers, s.key)) entry = answers[s.key];
    } catch {
      // A broken answers.json is a build bug; treat the link as unknown.
    }
  }
  // An unknown survey or answer: the 404 page, whose script sends the
  // reader to the survey page.
  if (!entry) return env.ASSETS.fetch(request);

  // GET without the client's conditional headers: the survey page's ETag
  // is not this response's.
  const page = await env.ASSETS.fetch(new Request(base));
  if (!page.ok) return page;
  const out = new Response(rewrite(page, entry, url.origin + url.pathname, Rewriter).body, page);
  out.headers.delete("etag");
  out.headers.delete("content-length");
  // For search engines: the share link is a view of the survey page.
  out.headers.set("Link", `<${base}>; rel="canonical"`);
  return request.method === "HEAD" ? new Response(null, out) : out;
}
