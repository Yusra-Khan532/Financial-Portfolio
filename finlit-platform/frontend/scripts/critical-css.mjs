// S6 (task #666): a page's own first style sheet, cut from the site's one sheet. Every page waited for the whole sheet before it could draw: 823 KB
// (118 KB compressed), of which the home page uses 12% and the company page 10% (Chrome's coverage, 18 Dec 2026). For the pages in ROUTES this writes
// a smaller sheet with the rules that page's own code can need, in the sheet's own order. The website (backend/finlit/web.py critical_shell) sends
// that sheet first, and the whole sheet in the place right after it once the page has loaded (LATER below), so:
//   * the page draws as soon as its own sheet has arrived;
//   * once the whole sheet is in, every rule wins exactly where it won before: the page's sheet holds a copy of some of the whole sheet's rules in
//     the same order, and the whole sheet comes after it, so for every element and property the last rule of the highest weight is the whole sheet's
//     own, as it was with the whole sheet alone.
//
// Which rules a page can need, worked out from the build itself (no browser, so it can never go out of date):
//   * the code the page loads: the entry and everything it imports, the page's own modules and what they import, and index.html;
//   * a rule is kept when, for one of its selectors, every class and id it names appears in that code. Pseudo-classes (:hover, :checked), pseudo-
//     elements, attribute tests ([data-theme=dark]) and :not / :is / :where / :has are taken out first, which only keeps more;
//   * a class put together at run time counts as there: "lq-p k" + i gives k1, k2...; `ll-${size}` gives ll-lg. A piece of code that ends a string
//     just before a join (+ or ${) makes every class that starts with it count;
//   * every at-rule that is not a block of style rules is kept whole (@font-face, @keyframes, @property, @layer, @import, @page).
// Proof (docs/search-growth/PROGRESS.md, S6): with the whole sheet held back, the pages draw pixel for pixel as with it, phone and desktop, light
// and dark.
//
//   node scripts/critical-css.mjs dist        (the Dockerfile runs it after the build, before precompress.mjs)
// Writes dist/assets/critical-<name>-<hash>.css, dist/assets/css-later-<hash>.js (turns the whole sheet on once it is in) and dist/critical-css.json
// (read by the website). It needs the build's manifest (vite.config.ts build.manifest), which it then removes: the website serves every file in dist.
import postcss from "postcss";
import { createHash } from "node:crypto";
import { existsSync, readFileSync, rmSync, writeFileSync } from "node:fs";
import { join } from "node:path";

/** The pages that get their own first sheet: the address pattern the website matches, and the modules the page loads besides the entry. */
export const ROUTES = [
  // the landing page; golive.js (its interactive parts) and the questions box load just after the first view, and the search window and FinLit AI are
  // made ready at the visitor's first touch (lib/idle.ts), and Word of the Day opens over the page: with them in this sheet none needs the whole one
  { name: "home", path: "^/$", modules: ["src/pages/Home.tsx", "src/landing/golive.js", "src/components/PageFaqs.tsx", "src/components/search/SearchOverlay.tsx", "src/components/Assistant.tsx", "src/components/WordOfDayPanel.tsx"] },
];
// Measured and left out (18 Dec 2026): the company page (/stocks/<symbol>). Its own sheet (4,167 of 8,829 rules) drew it pixel for pixel, but gave
// no gain (its main content is the cookie notice, 2.39 s against 2.44 s) and made the web fonts arrive while the server's text still shows, so that
// text moved when they did (layout shift +0.07). A page is added here only after the same before / after check.

/** Modules of ROUTES that the build puts inside the entry's own chunks (the app imports them statically), so they have no chunk of their own. */
export const ENTRY_MODULES = ["src/pages/Home.tsx"];

/** Every word in the code, and every piece of a string that ends just before a join (+ or ${). */
export function codeIndex(code) {
  const words = new Set(code.match(/[A-Za-z_][\w-]*/g) ?? []);
  const pieces = new Set([...code.matchAll(/([A-Za-z_][\w-]*)(?=["'`]\s*\+|\$\{)/g)].map((m) => m[1]));
  return { words, pieces };
}

/** Whether the code can give an element this class or id. */
export function present(token, { words, pieces }) {
  if (words.has(token)) return true;
  for (let i = 1; i < token.length; i++) {
    const p = token.slice(0, i), rest = token.slice(i);
    if (!pieces.has(p)) continue;
    if (/[-_]$/.test(p) ? /^[\w-]+$/.test(rest) : /^\d+$/.test(rest) || (p.length > 1 && /^[\w-]+$/.test(rest))) return true;
  }
  return false;
}

/** The classes and ids a selector needs, after taking out what only narrows it (pseudo-classes and -elements, attribute tests, :not/:is/:has...). */
export function needs(selector) {
  let s = selector.replace(/\[[^\]]*\]/g, "");
  for (let k = 0; k < 4; k++) s = s.replace(/::?[\w-]+\((?:[^()]|\([^()]*\))*\)/g, "");
  s = s.replace(/::?[\w-]+/g, "");
  return [...s.matchAll(/[.#]((?:\\.|[\w-])+)/g)].map((m) => m[1].replace(/\\(.)/g, "$1"));
}

const WHOLE_AT = /^(font-face|keyframes|-webkit-keyframes|property|import|layer|charset|counter-style|font-feature-values|page|namespace)$/i;

/** The sheet cut to the rules the code can need, in its own order. */
export function critical(css, index) {
  const root = postcss.parse(css);
  let kept = 0, dropped = 0;
  root.walkRules((rule) => {
    for (let p = rule.parent; p && p.type !== "root"; p = p.parent) if (p.type === "atrule" && WHOLE_AT.test(p.name)) return;   // inside @keyframes and the like
    if (rule.selectors.some((sel) => needs(sel).every((t) => present(t, index)))) kept++;
    else { rule.remove(); dropped++; }
  });
  for (let again = true; again;) {
    again = false;
    root.walkAtRules((a) => { if (!WHOLE_AT.test(a.name) && a.nodes && a.nodes.length === 0) { a.remove(); again = true; } });
  }
  return { text: root.toString(), kept, dropped };
}

/** css-later.js: brings the whole sheet in without holding the page or freezing it.
 *  1. Once the page has loaded and the browser is idle (at the first touch or click at the latest), the whole sheet is fetched, still switched off
 *     (media="print"). Fetched beside the main script it took the script's share of the line. Waiting 2.5 s more made
 *     a page opened early from here wait for it (0.6 to 1.1 s later), and brought the tour's picture no sooner.
 *  2. Switching it on styles the whole page again, which freezes a slow phone for a moment, so it is never done to this page inside a tap:
 *     * the visitor leaves for another page: the app switches it on in the step that takes this page away (src/lib/wholeSheet.ts, pages/Home.tsx), so
 *       only the new page is styled, as with one sheet; the new page's code waits for the sheet to be in (lib/resilience.ts lazyPage);
 *     * something loaded on demand opens over this page and is not in this page's own sheet (`known`): once the tap has been painted.
 *     This page itself needs none of it: its own sheet draws it pixel for pixel. Tried and worse (22 Dec 2026): right after the load (it hit the first
 *     tap), in pieces (each piece styles the page again), when search and FinLit AI are made ready (a second tap), at the change of address (the tap
 *     that opens a page took 0.7 to 1 s instead of 0.1 s).
 *  An outside file, so the site's CSP needs no inline script. */
export const LATER = (known) => `(function () {
  var known = ${JSON.stringify(known)}, here = location.pathname, over = false;
  var links = [].slice.call(document.querySelectorAll("link[data-css-later]"));
  function ask() {
    links.forEach(function (l) {
      if (l.getAttribute("href")) return;
      l.addEventListener("load", function () { l.ready = true; });
      l.href = l.getAttribute("data-href");
    });
  }
  function open() {
    if (over || location.pathname !== here) return;
    over = true;
    ask();
    requestAnimationFrame(function () { setTimeout(function () {
      links.forEach(function (l) { if (l.ready) l.media = "all"; else l.addEventListener("load", function () { l.media = "all"; }); });
    }, 0); });
  }
  function other(url) { var m = /\\/assets\\/[^?#]+\\.(js|css)/.exec(url || ""); return !!m && known.indexOf(m[0]) < 0; }
  if (window.MutationObserver) new MutationObserver(function (list) {
    list.forEach(function (r) { r.addedNodes.forEach(function (n) { if (n.tagName === "LINK" && links.indexOf(n) < 0 && other(n.href)) open(); }); });
  }).observe(document.head, { childList: true });
  if (window.PerformanceObserver) new PerformanceObserver(function (l) { l.getEntries().forEach(function (e) { if (other(e.name)) open(); }); }).observe({ entryTypes: ["resource"] });
  function soon() { setTimeout(function () { window.requestIdleCallback ? requestIdleCallback(ask, { timeout: 2000 }) : ask(); }, 0); }
  addEventListener("pointerdown", ask, { once: true, passive: true });   // a tap may open a page
  if (document.readyState === "complete") soon();
  else { addEventListener("load", soon); setTimeout(ask, 10000); }
})();
`;

/** Chunks that are only data: loaded with a page's part, but no element gets its classes from them (the Glossary's texts hold every other word). */
const DATA = /^src\/(lib\/glossary\.ts|content\/glossary\.json)$/;

const hash = (s) => createHash("sha256").update(s).digest("hex").slice(0, 10);

function main(dist) {
  const manifestFile = join(dist, ".vite", "manifest.json");
  if (!existsSync(manifestFile)) { console.error("critical-css: no build manifest; nothing written (every page keeps the whole sheet)"); return; }
  const manifest = JSON.parse(readFileSync(manifestFile, "utf8"));
  const html = readFileSync(join(dist, "index.html"), "utf8");
  const entryKey = Object.keys(manifest).find((k) => manifest[k].isEntry);
  // a chunk and everything it imports statically
  const files = (key, seen = new Set()) => {
    const m = manifest[key];
    if (!m || seen.has(key)) return seen;
    seen.add(key);
    for (const k of m.imports ?? []) files(k, seen);
    return seen;
  };
  const entryChunks = files(entryKey);
  // the one sheet index.html links (Vite puts it on the entry's main chunk)
  const linked = [...entryChunks].flatMap((k) => manifest[k].css ?? []).filter((c) => html.includes(`href="/${c}"`));
  if (linked.length !== 1) { console.error(`critical-css: expected one linked sheet in index.html, found ${linked.length}; nothing written`); return; }
  const sheet = linked[0];
  const css = readFileSync(join(dist, sheet), "utf8");
  // a module of ROUTES without a chunk of its own must be one the entry imports statically (ENTRY_MODULES; its code is in the entry's chunks)
  const entryCode = new Set(ENTRY_MODULES);
  const own = new Set();
  const out = { full: `/${sheet}`, later: "", routes: [] };
  for (const r of ROUTES) {
    const keys = new Set(entryChunks);
    for (const mod of r.modules) {
      // its chunk: by source path (a page loaded on its own), or a shared chunk by its name (golive.js -> "_golive-<hash>.js", name "golive")
      const base = mod.split("/").pop().replace(/\.[jt]sx?$/, "");
      const byName = Object.keys(manifest).filter((k) => !manifest[k].src && manifest[k].name === base);
      const key = manifest[mod] ? mod : byName.length === 1 ? byName[0] : null;
      if (key) files(key, keys);
      else if (!entryCode.has(mod)) throw new Error(`critical-css: ${mod} is neither a chunk of this build nor in the entry (${byName.length} chunks named ${base})`);
    }
    for (const k of keys) for (const f of [manifest[k].file, ...(manifest[k].css ?? [])]) own.add(`/${f}`);
    const code = html + "\n" + [...keys].filter((k) => !DATA.test(k)).map((k) => readFileSync(join(dist, manifest[k].file), "utf8")).join("\n");
    const { text, kept, dropped } = critical(css, codeIndex(code));
    const file = `assets/critical-${r.name}-${hash(text)}.css`;
    writeFileSync(join(dist, file), text);
    out.routes.push({ name: r.name, path: r.path, sheet: `/${file}` });
    console.log(`critical-css: ${r.name}: ${kept} of ${kept + dropped} rules, ${Math.round(text.length / 1024)} KB of ${Math.round(css.length / 1024)} KB`);
  }
  // the files the pages with their own sheet load, and the sheets themselves: asking for any other one means something new is about to show
  const later = LATER([...own, `/${sheet}`, ...out.routes.map((r) => r.sheet)]);
  const laterFile = `assets/css-later-${hash(later)}.js`;
  writeFileSync(join(dist, laterFile), later);
  out.later = `/${laterFile}`;
  writeFileSync(join(dist, "critical-css.json"), JSON.stringify(out, null, 1) + "\n");
  rmSync(join(dist, ".vite"), { recursive: true, force: true });   // the manifest is for this step only
}

if (import.meta.url === `file://${process.argv[1]}`) main(process.argv[2] || "dist");
