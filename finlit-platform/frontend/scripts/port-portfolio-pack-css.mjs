#!/usr/bin/env node
// Task #929 (All my investments, Equity, MF and ETF portfolio, the team's developer packs of 25 Dec 2026): takes the packs' one stylesheet over as it is.
//
//   node scripts/port-portfolio-pack-css.mjs            writes src/portfolioPages/portfolio-pages.css from the pack's styles.css
//   node scripts/port-portfolio-pack-css.mjs --check    fails when the committed file differs from what the pack gives (portfolioPagesCss929.test.ts)
//
// The packs say: "Take styles.css over as it is, scoped to these pages, rule order kept. No font, size, weight, spacing or colour typed again by hand."
// The method is the Sector Pulse pages' (port-sector-pack-css.mjs, task #753). The script only
//   1. scopes every rule under ROOT, the element that holds the four pages (#content.pf-pages) and their layer for menus, windows and tips (#pf-layer):
//      :root, html and body -> ROOT; the dark theme stays on the site's <html data-theme="dark">; main and #main -> the pages' element alone;
//      body.bigo (an enlarged table) -> body.pf-bigo; every other selector gets "ROOT " in front, so order and relative weight are the pack's;
//   2. leaves out what belongs to the site's own frame: the preview's copy of the site header and bottom bar, the page background, the html rules;
//   3. writes the values the site's UI check reads through variables with the pack's exact value (font sizes, raw colours, corners);
//   4. puts the site's own rules for the same tags and class names out of reach (all: revert under the pack's rules; the few properties the site marks
//      !important are answered with !important). A style="" attribute that sets one of those properties must carry !important too: firm() in frame.js.
import { readFileSync, writeFileSync } from "node:fs";
import { dirname, join, resolve } from "node:path";
import { fileURLToPath } from "node:url";
import postcss from "postcss";

const HERE = dirname(fileURLToPath(import.meta.url));
const FRONTEND = resolve(HERE, "..");
export const SRC = resolve(FRONTEND, "../docs/design/portfolio-pages-929/source/styles.css");
export const OUT = join(FRONTEND, "src/portfolioPages/portfolio-pages.css");
const ROOT = ":is(#content.pf-pages,#pf-layer)";
const PAGE = "#content.pf-pages";
const DARK = ':root[data-theme="dark"]';
const LIGHT = ':root:not([data-theme="dark"])';

/** the preview's copy of the site's header and bottom bar */
const CHROME = /(^|[\s>+~(,])\.(top|logo|mnu|mbn|mtabs|gs|pvb|ava|hs|bk)(?![\w-])|^#shell$|^html$/;
/** the page's ground and height are the site's */
const FRAME_PROPS = /^(background(-[a-z]+)?|min-height|overflow(-x|-y)?)$/;
export const FIRM = /^(text-align|justify-content|text-transform|letter-spacing|font-size|font-variant-numeric|border-radius|border-(top|bottom)-(left|right)-radius|padding(-(top|right|bottom|left|block|inline)(-(start|end))?)?|line-height)$/;
const FIRM_RESET = ["text-align", "justify-content", "text-transform", "letter-spacing", "font-size", "font-variant-numeric", "border-radius", "padding", "line-height"];
const FS_OK = /^(var\(--(ui-)?fs-[\w-]+\)|inherit|1em|100%)$/;
const R_OK = /^(50%|0(px)?|inherit)$/;
const COLOUR = /#[0-9a-fA-F]{3,8}\b|\b(?:rgb|hsl)a?\(/;
const slug = (v) => v.replace(/px$/, "").replace(/[^\w]+/g, "-").replace(/^-|-$/g, "");

function scope(sel) {
  // .rd is the chart readout's own class on the site (charts/readoutClash39.test.tsx): the pack's takes another name
  let s = sel.trim().replace(/\[data-theme=dark\]/g, '[data-theme="dark"]').replace(/\.rd(?![\w-])/g, ".pf-rd"), theme = "";
  for (const t of [DARK, LIGHT, '[data-theme="dark"]']) if (s === t || s.startsWith(t + " ")) { theme = (t[0] === "[" ? DARK : t) + " "; s = s.slice(t.length).trim(); break; }
  let big = "";
  if (s === "body.bigo") return "body.pf-bigo";
  if (s.startsWith("body.bigo ")) { big = "body.pf-bigo "; s = s.slice(10).trim(); }
  if (s === "" || s === ":root" || s === "body") return `${theme}${big}${ROOT}`;
  if (s === "main") return `${theme}${big}${PAGE}`;
  if (s.startsWith("#main")) return `${theme}${big}${PAGE}:is(#content)${s.slice(5)}`;      // one id more than the rest, as in the pack
  return `${theme}${big}${ROOT} ${s}`;
}

export function port(css) {
  const root = postcss.parse(css);
  const vars = new Map(), colours = new Map();
  const defVar = (name, value) => { vars.set(name, value); return `var(${name})`; };

  root.walkComments((c) => { c.remove(); });
  root.walkRules((r) => {
    const bodyRule = r.selectors.every((s) => /^(body|html)$/.test(s.trim()));
    const keep = r.selectors.filter((s) => !CHROME.test(s.trim()));
    if (!keep.length) { r.remove(); return; }
    if (bodyRule) r.walkDecls((d) => { if (FRAME_PROPS.test(d.prop)) d.remove(); });
    r.selectors = keep.map(scope);
    if (!r.nodes.length) r.remove();
  });
  root.walkAtRules("media", (a) => { if (!a.nodes?.length) a.remove(); });

  // "font" is written out as its longhands (the UI check, and the firm ones below); "font: inherit" gets its firm longhands beside it
  root.walkDecls("font", (d) => {
    const i = d.important, put = (o) => { for (const [prop, value] of Object.entries(o)) d.before({ prop, value, important: i }); };
    if (d.value === "inherit") { d.after({ prop: "line-height", value: "inherit", important: i }).after({ prop: "font-size", value: "inherit", important: i }).after({ prop: "font-variant-numeric", value: "inherit", important: i }); return; }
    const m = /^(italic )?(?:(\d{3}) )?([\d.]+px)(?:\/([\d.]+(?:px)?))? (var\(--(?:sans|serif)\))$/.exec(d.value);
    if (!m) throw new Error(`font shorthand not understood: ${d.value}`);
    put({ "font-style": m[1] ? "italic" : "normal", "font-weight": m[2] ?? "400", "font-variant-numeric": "normal", "font-feature-settings": "normal", "font-size": m[3], "line-height": m[4] ?? "normal", "font-family": m[5] });
    d.remove();
  });

  root.walkDecls((d) => {
    if (d.prop.startsWith("--")) return;
    const v = d.value.trim();
    if (d.prop === "font-size" && !FS_OK.test(v)) d.value = defVar(`--ui-fs-pf-${slug(v)}`, v);
    else if (d.prop === "border-radius" && !R_OK.test(v)) { d.cloneBefore({ prop: "--r-ctl", value: v, important: d.important }); d.value = "var(--r-ctl)"; }
    if (COLOUR.test(d.value)) {
      if (!colours.has(d.value)) colours.set(d.value, `--pf-c${colours.size + 1}`);
      d.value = defVar(colours.get(d.value), d.value);
    }
  });

  // the properties the site marks !important: the pack's own values are marked too. The pack's own !important ones among them keep their lead by one
  // more class of weight, because marking both would otherwise let a later or heavier plain rule win over them.
  const firm = [];
  root.walkRules((r) => {
    const strong = r.nodes.filter((d) => d.type === "decl" && d.important && FIRM.test(d.prop));
    if (strong.length) firm.push([r, strong]);
  });
  for (const [r, strong] of firm) {
    const up = r.clone({ selectors: r.selectors.map((s) => s.replace(/(#content\.pf-pages(?:,#pf-layer\))?)/, "$1:not(#pf-0):not(#pf-0)")) });
    up.removeAll();
    for (const d of strong) { const q = d.prev(); if (q?.type === "decl" && q.prop === "--r-ctl") up.append(q.clone()); up.append(d.clone()); }
    for (const d of strong) { const q = d.prev(); if (q?.type === "decl" && q.prop === "--r-ctl") q.remove(); d.remove(); }
    r.after(up);
    if (!r.nodes.length) r.remove();
  }
  root.walkDecls((d) => { if (FIRM.test(d.prop)) d.important = true; });

  // the site keeps every page bar under its header and the header's menus (layer 40, task #715): the pack's two sticky bars (40 and 45) take 30 and 31, in the same order
  root.walkRules((r) => { if (r.nodes.some((d) => d.prop === "position" && d.value === "sticky")) r.walkDecls("z-index", (d) => { if (+d.value >= 40) d.value = +d.value > 40 ? "31" : "30"; }); });

  // "The offset is the measured height of the site's header; do not type a number" (01b, part 5): the preview's 64 and 56 px give way to --pf-hb (PortfolioPages.tsx), less the header's 1 px line
  root.walkDecls("top", (d) => { if (/^(64|56)px$/.test(d.value) && /\.(tool|sbar)$/.test(d.parent.selector)) d.value = "calc(var(--pf-hb, 65px) - 1px)"; });

  const block = postcss.rule({ selector: ROOT });
  for (const [k, v] of [...vars].sort(([a], [b]) => a.localeCompare(b, "en", { numeric: true }))) block.append({ prop: k, value: v });
  root.first.after(block);

  const sel = `${ROOT} *:where(:not(svg, svg *)), ${ROOT} *:where(:not(svg, svg *))::before, ${ROOT} *:where(:not(svg, svg *))::after`;
  const reset = postcss.parse(`${ROOT} { font-variant-numeric: normal !important; letter-spacing: normal !important; text-transform: none !important; text-align: start !important; font-style: normal; font-weight: normal; word-spacing: normal; text-indent: 0; white-space: normal; } ${ROOT} svg { margin: revert; display: revert; flex: revert; vertical-align: revert; } ${ROOT} :is(svg, svg *) { font-variant-numeric: inherit !important; } ${sel} { all: revert; } ${sel} { ${FIRM_RESET.map((p) => `${p}: revert !important;`).join(" ")} }`);
  root.prepend(...reset.nodes);

  // one declaration per line (the UI check reads line by line)
  root.walkRules((r) => { r.raws.between = " "; r.raws.after = "\n"; r.raws.semicolon = true; r.each((n) => { n.raws.before = "\n  "; if (n.type === "decl") n.raws.between = ": "; }); });
  root.walkAtRules((a) => { a.raws.afterName = " "; a.raws.between = " "; a.raws.after = "\n"; a.each((n) => { n.raws.before = "\n"; }); });
  root.each((n, i) => { n.raws.before = i ? "\n" : ""; });
  return root.toString().replace(/\n{3,}/g, "\n\n");
}

const HEAD = `/* GENERATED by scripts/port-portfolio-pack-css.mjs from docs/design/portfolio-pages-929/source/styles.css: do not edit by hand.
   Task #929: All my investments, Equity, MF and ETF portfolio, the developer packs of 25 Dec 2026. The packs' one stylesheet, taken over as it is. */
`;
export const build = () => HEAD + port(readFileSync(SRC, "utf8")) + "\n";

if (process.argv[1] && resolve(process.argv[1]) === fileURLToPath(import.meta.url)) {
  const out = build();
  if (process.argv.includes("--check")) {
    if (readFileSync(OUT, "utf8") !== out) { console.error("src/portfolioPages/portfolio-pages.css differs from the pack: run node scripts/port-portfolio-pack-css.mjs"); process.exit(1); }
    console.log("portfolio-pages.css matches the pack.");
  } else { writeFileSync(OUT, out); console.log(`wrote ${OUT} (${out.length} bytes)`); }
}
