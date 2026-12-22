// A local stand-in for the live site, for the phone speed check (scripts/phone-speed.mjs; S6, task #666). It serves a production build the way
// the site does: HTTP/2 over TLS (Cloudflare), gzip like Caddy or the build's Brotli copy (precompress.mjs), the server's cache headers (backend/finlit/web.py _cache_control), and each page's crawler
// text in the shell (backend/finlit/seo.py inject). Page HTML and API answers come from HAR files recorded once from the live site
// (HAR=... node scripts/phone-speed.mjs https://finlitventures.com / /stocks/TCS), so the numbers use real data without loading the server.
//
//   node scripts/speed-server.mjs <dist dir> <har file> [har file...]      -> https://127.0.0.1:4180 (self-signed; the check ignores the warning)
//
// An API address the HAR does not have answers 404 and is printed, so a page that asks for something new is visible.
import http2 from "node:http2";
import { readFileSync, existsSync, mkdirSync } from "node:fs";
import { execFileSync } from "node:child_process";
import { tmpdir } from "node:os";
import { join, extname, resolve } from "node:path";
import zlib from "node:zlib";

const [distArg, ...hars] = process.argv.slice(2);
if (!distArg || !hars.length) { console.error("usage: node scripts/speed-server.mjs <dist> <har...>"); process.exit(2); }
const dist = resolve(distArg);
const PORT = Number(process.env.PORT || 4180);

// Answers from the HAR files: API by path + query (also by path alone, for a query with a timestamp), page shells by path.
const api = new Map(), apiByPath = new Map(), pages = new Map();
for (const f of hars) {
  for (const e of JSON.parse(readFileSync(f, "utf8")).log.entries) {
    const u = new URL(e.request.url), c = e.response.content || {};
    if (e.response.status === 0 || c.text === undefined) continue;
    const body = c.encoding === "base64" ? Buffer.from(c.text, "base64") : Buffer.from(c.text, "utf8");
    const rec = { status: e.response.status, type: c.mimeType || "application/json", body };
    if (u.pathname.startsWith("/api/")) { api.set(u.pathname + u.search, rec); apiByPath.set(u.pathname, rec); }
    else if ((c.mimeType || "").startsWith("text/html") && e.request.method === "GET") pages.set(u.pathname, rec);
  }
}

const shell = readFileSync(join(dist, "index.html"), "utf8");
// each page's own first style sheet, as the website sends it (backend/finlit/web.py critical_shell; S6, scripts/critical-css.mjs)
const plan = existsSync(join(dist, "critical-css.json")) ? JSON.parse(readFileSync(join(dist, "critical-css.json"), "utf8")) : null;
function critical(html, path) {
  const r = plan?.routes.find((x) => new RegExp(x.path).test(path));
  const whole = `<link rel="stylesheet" crossorigin href="${plan?.full}">`;
  if (!r || html.split(whole).length !== 2) return html;
  return html.replace(whole, `<link rel="stylesheet" crossorigin href="${r.sheet}"><link rel="stylesheet" crossorigin data-href="${plan.full}" media="print" data-css-later><script src="${plan.later}" async></script>`);
}
// the live page's crawler text (the root's content) and head lines, put into this build's shell
function page(path) {
  const live = pages.get(path);
  if (!live) return shell;
  const html = live.body.toString("utf8");
  const root = html.match(/<div id="root">([\s\S]*?)<\/div>\s*<!-- first-load splash/);
  let out = shell;
  if (root) out = out.replace('<div id="root"></div>', `<div id="root">${root[1]}</div>`);
  const title = html.match(/<title>[\s\S]*?<\/title>/);
  if (title) out = out.replace(/<title>[\s\S]*?<\/title>/, title[0]);
  return out;
}

const TYPES = { ".js": "text/javascript", ".mjs": "text/javascript", ".css": "text/css", ".html": "text/html; charset=utf-8", ".json": "application/json", ".svg": "image/svg+xml",
  ".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".webp": "image/webp", ".avif": "image/avif", ".woff2": "font/woff2", ".ico": "image/x-icon", ".mp4": "video/mp4",
  ".webmanifest": "application/manifest+json", ".txt": "text/plain", ".xml": "application/xml" };
const cacheControl = (rel) => rel.startsWith("assets/") ? "public, max-age=31536000, immutable" : ["index.html", "sw.js", "theme-init.js", "version.json"].includes(rel) ? "no-cache" : "public, max-age=3600";
const squeezable = (type) => /^(text\/|application\/(json|javascript|manifest|xml)|image\/svg)/.test(type);
// Caddy's encode (gzip; the live site's files arrive gzip through Cloudflare, measured 18 Dec 2026)
const gzCache = new Map();
const gz = (key, buf) => { if (!gzCache.has(key)) gzCache.set(key, zlib.gzipSync(buf, { level: 6 })); return gzCache.get(key); };

function send(stream, headers, status, type, body, key, extra = {}) {
  // the site's font rule (backend/finlit/web.py): a font inside a style sheet is refused live, so it is refused here too
  const h = { ":status": status, "content-type": type, ...(type.startsWith("text/html") ? { "content-security-policy": "font-src 'self'" } : {}), ...extra };
  if (squeezable(type) && /\bgzip\b/.test(headers["accept-encoding"] || "") && body.length > 256) { body = gz(key, body); h["content-encoding"] = "gzip"; }
  h["content-length"] = body.length;
  if (status === 204) { stream.respond({ ":status": 204 }); stream.end(); return; }
  if (headers[":method"] === "HEAD") { stream.respond(h); stream.end(); return; }
  stream.respond(h); stream.end(body);
}

// One certificate kept in the temp folder: phone-speed.mjs tells the browser to trust it by its key (so the browser caches as it would live;
// with a certificate warning it caches nothing).
const dir = join(tmpdir(), "finlit-speed-tls");
if (!existsSync(join(dir, "c.pem"))) {
  mkdirSync(dir, { recursive: true });
  execFileSync("openssl", ["req", "-x509", "-newkey", "rsa:2048", "-nodes", "-keyout", join(dir, "k.pem"), "-out", join(dir, "c.pem"), "-days", "30", "-subj", "/CN=127.0.0.1", "-addext", "subjectAltName=IP:127.0.0.1"], { stdio: "ignore" });
}
const server = http2.createSecureServer({ key: readFileSync(join(dir, "k.pem")), cert: readFileSync(join(dir, "c.pem")), allowHTTP1: true });
server.on("stream", (stream, headers) => {
  stream.on("error", () => undefined);
  const u = new URL(headers[":path"], "https://x");
  const path = decodeURIComponent(u.pathname);
  if (path.startsWith("/api/")) {
    if (path === "/api/visits" || path === "/api/client-errors") return send(stream, headers, 204, "text/plain", Buffer.alloc(0), path);
    // the company page's sections in one call (S6 part 2, backend/finlit/section_batch.py), made from each section's recorded answer
    const batch = /^\/api\/batch\/stocks\/([^/]+)\/sections$/.exec(path);
    if (batch) {
      const st = u.searchParams.get("statement"), q = st ? `?statement=${st}` : "";
      const parts = (u.searchParams.get("names") || "").split(",").filter(Boolean).map((n) => {
        const rec = api.get(`/api/stocks/${batch[1]}/${n}${q}`);
        return `"${n}":` + (rec && rec.status === 200 ? `{"status":200,"body":${rec.body.toString("utf8")}}` : `{"status":"missing"}`);
      });
      return send(stream, headers, 200, "application/json", Buffer.from(`{"sections":{${parts.join(",")}}}`), path + u.search, { "cache-control": "no-store" });
    }
    const rec = api.get(path + u.search) || apiByPath.get(path);
    if (!rec) { console.log("no recorded answer:", path + u.search); return send(stream, headers, 404, "application/json", Buffer.from('{"status":"not_found"}'), "404", { "cache-control": "no-store" }); }
    return send(stream, headers, rec.status, rec.type, rec.body, path + u.search, { "cache-control": "no-store" });
  }
  const rel = path.replace(/^\/+/, "");
  const file = join(dist, rel);
  // read, not checked first (a check and a later read can see two different files)
  const read = (f) => { try { return readFileSync(f); } catch { return null; } };   // missing, or a folder
  const plainBody = rel && file.startsWith(dist + "/") ? read(file) : null;
  if (plainBody) {
    const type = TYPES[extname(file)] || "application/octet-stream";
    // the build's Brotli copy, as the site sends it (backend/finlit/web.py precompressed); otherwise compressed here, like Caddy
    const brBody = rel.startsWith("assets/") && /\bbr\b/.test(headers["accept-encoding"] || "") ? read(file + ".br") : null;
    if (brBody) {
      stream.respond({ ":status": 200, "content-type": type, "content-encoding": "br", "content-length": brBody.length, "cache-control": cacheControl(rel), vary: "Accept-Encoding" });
      return stream.end(brBody);
    }
    return send(stream, headers, 200, type, plainBody, file, { "cache-control": cacheControl(rel) });
  }
  if (rel.startsWith("assets/") || /\.[a-z0-9]+$/i.test(rel)) return send(stream, headers, 404, "text/plain", Buffer.from("not found"), "nf", { "cache-control": "no-store" });
  const html = Buffer.from(critical(page(path), path), "utf8");
  return send(stream, headers, 200, "text/html; charset=utf-8", html, "page:" + path + ":" + html.length, { "cache-control": "no-cache" });
});
server.listen(PORT, "127.0.0.1", () => console.log(`speed server on https://127.0.0.1:${PORT} (${api.size} API answers, ${pages.size} pages)`));
