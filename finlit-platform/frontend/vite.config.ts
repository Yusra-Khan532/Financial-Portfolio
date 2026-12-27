import { defineConfig, type Plugin, type ProxyOptions } from "vite";
import react from "@vitejs/plugin-react";
import { execSync } from "node:child_process";
import { createHash } from "node:crypto";
import { readFileSync } from "node:fs";
import { SHARDS, shardOf } from "./src/lib/glossaryShard";
import { counts } from "./src/lib/glossaryPack";
import type { Term } from "./src/lib/glossary";
import { landingFiles, pageFiles, type BuiltFile } from "./src/landing/r926/files";
import { PAGE_KINDS } from "./src/lib/pageKinds";
import { logoBackground, logoFirst } from "./src/lib/logoFirst";

// Build identity: APP_VERSION / GIT_COMMIT (set by the Docker build, which has no .git) -> git short sha -> timestamp.
// It is compiled into the bundle (__APP_VERSION__) and written to dist/version.json, which the server sends with no-cache.
// The running page compares the two (src/lib/version.ts) and offers a refresh when they differ.
const builtAt = new Date().toISOString();
const gitSha = () => { try { return execSync("git rev-parse --short=7 HEAD", { stdio: ["ignore", "pipe", "ignore"] }).toString().trim(); } catch { return ""; } };
const fromEnv = (process.env.APP_VERSION || process.env.GIT_COMMIT || "").trim().slice(0, 12);
const version = fromEnv && fromEnv !== "unknown" ? fromEnv : gitSha() || builtAt.replace(/\D/g, "").slice(0, 14);
const versionFile = (): Plugin => ({
  name: "finlit-version-json",
  generateBundle() { this.emitFile({ type: "asset", fileName: "version.json", source: JSON.stringify({ version, builtAt }) + "\n" }); },
});

// The theme script runs before the first paint, so the page waits for it. As /theme-init.js it was cached at Cloudflare for only four hours and
// then fetched again from the origin, which took up to 16 s while the server was busy (27 Nov 2026). The build also ships it under a hashed name
// in assets/ (cached for a year, like the bundles) and the page asks for that one; /theme-init.js stays for pages cached before.
// Task #926: the landing page is a file of its own (src/landing/r926/Landing926.tsx, loaded by pages/Home.tsx). Its script and style addresses are
// written into the hashed copy, which asks for them on "/" only, so the landing page does not wait one more round trip for them.
const themeInit = (): Plugin => {
  const plain = readFileSync(new URL("./public/theme-init.js", import.meta.url), "utf8"), MARK = "/*landing-files*/";
  let building = false, base = "/", source = "", fileName = "";
  type Out = Record<string, BuiltFile>;
  const write = (bundle: Out) => {
    if (fileName) return;
    if (!plain.includes(MARK)) throw new Error("public/theme-init.js lost its landing-files mark");
    source = plain.replace(MARK, landingFiles(bundle).map((f) => JSON.stringify(base + f)).join(", "))
      .replace(/^[ \t]*\/\/.*\n/gm, "").replace(/^[ \t]+/gm, "");   // the logo waits for this file: its comments and margins stay at home
    fileName = `assets/theme-init-${createHash("sha256").update(source).digest("hex").slice(0, 10)}.js`;
  };
  return {
    name: "finlit-theme-init",
    configResolved(c) { building = c.command === "build"; base = c.base; },
    transformIndexHtml: {
      order: "post",
      handler(html, ctx) {
        if (!building) return html;
        write(ctx.bundle as unknown as Out);
        // each kind of page's own files, for theme-init.js to ask for (src/lib/pageKinds.ts): in the page, as a longer theme-init.js made the logo wait
        const kinds = PAGE_KINDS.map(([address, file, when]) => [address, pageFiles(ctx.bundle as unknown as Out, file).map((f) => base + f), ...(when ? [1] : [])]);
        const list = `<meta name="page-files" content="${JSON.stringify(kinds).replace(/&/g, "&amp;").replace(/"/g, "&quot;")}">\n`;
        const page = html.replace(/(<script src=")([^"]*?)theme-init\.js(")/, (_m, a, at, b) => `${list}${a}${at}${fileName}${b}`);
        const sheet = (name: string) => readFileSync(new URL(`./src/styles/${name}.css`, import.meta.url), "utf8");
        return logoFirst(page, sheet("logo-loader"), logoBackground(sheet("luxe"), sheet("site-green")));   // task #666: the logo does not wait for the style sheet
      },
    },
    generateBundle: {
      order: "post",
      handler(_o, bundle) { if (building) { write(bundle as unknown as Out); this.emitFile({ type: "asset", fileName, source }); } },
    },
  };
};

// One API for the browser, two backends behind it (matches the AWS application routing):
//   research service  -> /api/stocks/*, /api/screener/*, /api/results/*, /api/health, /api/auth/*, /api/me/*, /api/admin/*   (finlit-platform/backend)
//   site backend      -> everything else under /api, plus /api/stocks/admin/*   (site-api/backend)
const RESEARCH = process.env.RESEARCH_API || "http://127.0.0.1:8000";
const SITE = process.env.SITE_API || "http://127.0.0.1:8001";
const proxy: Record<string, ProxyOptions> = {
  "^/api/stocks/admin": { target: SITE, changeOrigin: true },
  "^/api/(stocks|screener|results|health|ping|auth|me|admin|ipos|deals|feed|alerts|notifications|premium|notify|feedback|indices|compare|forum|graphs|advanced|etf|mf|dcf|search|logos|client-errors|macro|markets|flows|options|commodity-prices|prism|earnings-calls|sectors|technicals|isin|ask|discovery|mail|news-journal|world|features|learn|kpis|kpi-registry|visits|vitals)": { target: RESEARCH, changeOrigin: true },
  "^/mcp$": { target: RESEARCH, changeOrigin: true, bypass: (req) => (req.method === "GET" && (req.headers.accept || "").includes("text/html") ? "/index.html" : undefined) },   // MCP endpoint for AI assistants; a browser opening /mcp gets the page
  "^/.well-known/mcp.json": { target: RESEARCH, changeOrigin: true },
  "/api": { target: SITE, changeOrigin: true },
};

// S6 (task #666): the Glossary cut into small parts, so a term's own page (1,273 of them) loads its term and not the whole 890 KB file
// (src/lib/glossaryStore.ts), and the page's counts and topics. Made from content/glossary.json at each build, so they always match it.
const glossaryParts = (): Plugin => {
  const read = () => JSON.parse(readFileSync(new URL("./src/content/glossary.json", import.meta.url), "utf8")) as { terms: Term[]; topics: string[] };
  const PRE = "virtual:glossary-", part = PRE + "part-";
  return {
    name: "finlit-glossary-parts",
    resolveId(id) { return id.startsWith(PRE) ? "\0" + id : undefined; },
    load(rid) {
      const id = rid.startsWith("\0" + PRE) ? rid.slice(1) : "";
      if (id === PRE + "shards") return `export const parts = [${Array.from({ length: SHARDS }, (_, i) => `() => import("${part}${i}")`).join(", ")}];`;
      if (id === PRE + "summary") {
        const g = read(), topics = g.topics.map((name) => ({ name, count: g.terms.filter((t) => t.topic === name).length }));
        return `export const COUNTS = ${JSON.stringify(counts(g.terms, g.topics))};\nexport const TOPICS = ${JSON.stringify(topics)};`;
      }
      return id.startsWith(part) ? `export default ${JSON.stringify(read().terms.filter((t) => shardOf(t.id) === Number(id.slice(part.length))))};` : undefined;
    },
  };
};

// Shared code pieces smaller than this (bytes before minifying) are built into the page files that use them (task #745; see build below).
const INLINE_SHARED_BYTES = 32 * 1024;

export default defineConfig({
  base: process.env.VITE_BASE || "/",
  plugins: [react(), versionFile(), themeInit(), glossaryParts()],
  define: { __APP_VERSION__: JSON.stringify(version), __BUILT_AT__: JSON.stringify(builtAt) },
  server: { port: 5173, proxy },
  preview: { port: 4173, proxy },
  build: {
    target: "es2022",
    // a font is always a file, however small (S6, the rupee sign's 1.4 KB one): the site's CSP is font-src 'self', which refuses a font inside a sheet
    assetsInlineLimit: (file) => (/\.woff2?$/.test(file) ? false : undefined),
    sourcemap: "hidden", chunkSizeWarningLimit: 300,
    // Fewer page files (task #745). Every release renames every file, so right after a deploy no Cloudflare location has them and each one is
    // fetched from the server in Sydney: measured live on 15 Dec 2026 with Cloudflare's copy empty, the company report needed 160 files and showed
    // its content after 20.4 s, the dashboard (132 files) after 15.6 s. Most of those files were tiny shared pieces (72 of the report's 157 under
    // 3 KB). A shared piece under INLINE_SHARED_BYTES is now built into each page file that uses it instead of being a file of its own: the same
    // code, a little of it repeated across page files, about the same bytes per page, and far fewer requests (docs/AWS-DEPLOY.md section 13, task #745).
    // The rolldown option needs strict execution order (switched on with it) and no kept entry signatures (an app, not a library).
    rolldownOptions: {
      preserveEntrySignatures: false,
      output: { codeSplitting: { experimentalInlineCommonChunks: { maxSize: INLINE_SHARED_BYTES } } },
    },
  },
});
