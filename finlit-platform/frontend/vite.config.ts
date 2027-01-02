import { defineConfig, type Plugin, type ProxyOptions } from "vite";
import react from "@vitejs/plugin-react";
import { execSync } from "node:child_process";
import { createHash } from "node:crypto";
import { readdirSync, readFileSync } from "node:fs";
import { SHARDS, shardOf } from "./src/lib/glossaryShard";
import { counts } from "./src/lib/glossaryPack";
import type { Term } from "./src/lib/glossary";
import { landingFiles, type BuiltFile } from "./src/landing/r926/files";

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

// Task #961, fix 15: the site's style sheet is asked for after the page's outline (index.html #ll-boot), not in the head, where the browser draws nothing
// until all of it has arrived (several seconds on a slow phone). The outline has its own few rules in the head; the app still starts after the sheet.
const sheetsAfterOutline = (html: string): string => {
  const SHEET = /\s*<link rel="stylesheet"[^>]*>/g, sheets = html.match(SHEET) ?? [], END = "</nav><span class=\"po-sr\" role=\"status\">Loading the page</span></div>";
  if (!html.includes(END)) throw new Error("index.html lost the page's outline (#ll-boot)");
  return html.replace(SHEET, "").replace(END, END + sheets.join(""));
};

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
    source = plain.replace(MARK, landingFiles(bundle).map((f) => JSON.stringify(base + f)).join(", "));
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
        const page = html.replace(/(<script src=")([^"]*?)theme-init\.js(")/, (_m, a, at, b) => `${a}${at}${fileName}${b}`);
        return sheetsAfterOutline(page);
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
  "^/api/(stocks|screener|results|health|ping|auth|me|admin|ipos|ipo-docs|deals|feed|alerts|notifications|premium|notify|feedback|indices|compare|forum|graphs|advanced|etf|mf|dcf|search|logos|client-errors|macro|markets|flows|options|commodity-prices|prism|earnings-calls|sectors|technicals|isin|ask|discovery|mail|news-journal|world|features|learn|kpis|kpi-registry|visits|vitals)": { target: RESEARCH, changeOrigin: true },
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

// Task #927: what PDF.js needs beside its code to draw every offer document (character maps for Hindi and other scripts, the standard fonts, and its
// picture decoders in plain JavaScript, as our security policy allows no WebAssembly). Served by us under the installed version's own address.
const pdfjsFiles = (): Plugin => {
  const root = new URL("./node_modules/pdfjs-dist/", import.meta.url);
  const version = (JSON.parse(readFileSync(new URL("package.json", root), "utf8")) as { version: string }).version;
  // PDF.js checks a document's last page before it shows the first. In a 500-page file read in parts that is a walk over every page's entry, one
  // request after another (2 to 3 seconds more before anything shows). The job has already opened each of these files, so the step is left out of our copy.
  const worker = () => {
    const from = readFileSync(new URL("legacy/build/pdf.worker.min.mjs", root), "utf8"), step = /await this\.ensureDoc\("checkLastPage",\[\w+\]\)/g;
    if (from.match(step)?.length !== 1) throw new Error("pdfjsFiles: PDF.js no longer checks the last page where it did; look at vite.config.ts (task #927)");
    // and a document left while parts are on their way says AbortException ("Worker was terminated.") to nobody: an expected end, kept out of the page's error log
    const quiet = 'self.addEventListener?.("unhandledrejection",(e)=>{if(e.reason?.name==="AbortException"||/^Worker was terminated/.test(e.reason?.message))e.preventDefault()});';
    return quiet + from.replace(step, "void 0");
  };
  const list = () => ["cmaps", "standard_fonts", "wasm"].flatMap((d) => readdirSync(new URL(d + "/", root)).filter((f) => d !== "wasm" || /_nowasm_fallback\.js$/.test(f)).map((f) => `${d}/${f}`));
  return {
    name: "finlit-pdfjs-files",
    generateBundle() { for (const f of list()) this.emitFile({ type: "asset", fileName: `assets/pdfjs-${version}/${f}`, source: readFileSync(new URL(f, root)) });
      this.emitFile({ type: "asset", fileName: `assets/pdfjs-${version}/pdf.worker.min.mjs`, source: worker() }); },
    configureServer(s) {
      const files = new Set(list()), at = `/assets/pdfjs-${version}/`;
      s.middlewares.use((req, res, next) => {
        const f = (req.url ?? "").split("?")[0].startsWith(at) ? (req.url ?? "").split("?")[0].slice(at.length) : "";
        if (f === "pdf.worker.min.mjs") { res.setHeader("Content-Type", "text/javascript"); return res.end(worker()); }
        if (!files.has(f)) return next();
        res.setHeader("Content-Type", f.endsWith(".js") ? "text/javascript" : "application/octet-stream"); res.end(readFileSync(new URL(f, root)));
      });
    },
  };
};

// Shared code pieces smaller than this (bytes before minifying) are built into the page files that use them (task #745; see build below).
const INLINE_SHARED_BYTES = 32 * 1024;

export default defineConfig({
  base: process.env.VITE_BASE || "/",
  plugins: [react(), versionFile(), themeInit(), glossaryParts(), pdfjsFiles()],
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
