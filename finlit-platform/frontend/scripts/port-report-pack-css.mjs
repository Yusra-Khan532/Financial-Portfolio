#!/usr/bin/env node
// Task #957 (My investments report, the team's developer pack of 29 Dec 2026): takes the pack's stylesheet over as it is.
//
//   node scripts/port-report-pack-css.mjs            writes src/myReport/report.css from the pack's styles.css
//   node scripts/port-report-pack-css.mjs --check    fails when the committed file differs from what the pack gives (myReportCss957.test.ts)
//
// The method is the portfolio pages' (port-portfolio-pack-css.mjs, task #929): every rule is scoped under ROOT, the element that holds the report
// (#content.rpt) and its layer for menus and tips (#rpt-layer); the preview's own header, menus and samples are left out; the values the site's UI check
// reads go through variables with the pack's exact value; the site's rules for the same tags and class names are put out of reach. New here: the classes
// the report sets on <html> while its A4 pages are on screen (paged, tp, md-fd) stay in front of ROOT, and @page is left to MyReport.tsx, which adds it
// only while the report is open, so no other page of the site prints on the report's paper.
import { readFileSync, writeFileSync } from "node:fs";
import { dirname, join, resolve } from "node:path";
import { fileURLToPath } from "node:url";
import postcss from "postcss";

const HERE = dirname(fileURLToPath(import.meta.url));
const FRONTEND = resolve(HERE, "..");
export const SRC = resolve(FRONTEND, "../docs/design/my-investments-report-957/source/styles.css");
export const OUT = join(FRONTEND, "src/myReport/report.css");
const ROOT = ":is(#content.rpt,#rpt-layer)";
const PAGE = "#content.rpt";
const DARK = ':root[data-theme="dark"]';
const LIGHT = ':root:not([data-theme="dark"])';

/** the preview's copy of the site's header and bottom bar */
const CHROME = /(^|[\s>+~(,])\.(top|logo|mnu|mbn|mtabs|gs|pvb|ava|hs|nvp|nvr|nwt|wy|wp|wt|wm|wn|ws|wu|ix-[\w]+)(?![\w-])|^\.tb\.ai|^\.wd |^#shell$|^#foot$|^html$/;
/** the page's ground and height are the site's */
const FRAME_PROPS = /^(background(-[a-z]+)?|min-height|overflow(-x|-y)?)$/;
export const FIRM = /^(text-align|justify-content|text-transform|letter-spacing|font-size|font-variant-numeric|border-radius|border-(top|bottom)-(left|right)-radius|padding(-(top|right|bottom|left|block|inline)(-(start|end))?)?|line-height)$/;
const FIRM_RESET = ["text-align", "justify-content", "text-transform", "letter-spacing", "font-size", "font-variant-numeric", "border-radius", "padding", "line-height"];
const FS_OK = /^(var\(--(ui-)?fs-[\w-]+\)|inherit|1em|100%)$/;
const R_OK = /^(50%|0(px)?|inherit)$/;
const COLOUR = /#[0-9a-fA-F]{3,8}\b|\b(?:rgb|hsl)a?\(/;
const slug = (v) => v.replace(/px$/, "").replace(/[^\w]+/g, "-").replace(/^-|-$/g, "");

/** what the report puts on <html> while its A4 pages are shown, and the rules that hold only while they are not */
const LEAD = /^((?:\.tp|\.md-fd)?\.paged|:where\(html:not\(\.paged\)\))(?=\s|$)/;
function scope(sel) {
  let s = sel.trim().replace(/\[data-theme=dark\]/g, '[data-theme="dark"]'), lead = "";
  if (s === DARK || s.startsWith(DARK + " ")) { lead = DARK; s = s.slice(DARK.length).trim(); }
  const m = LEAD.exec(s);
  if (m) { lead = m[1][0] === "." ? (lead || ":root") + m[1] : `${m[1]}${lead ? " " + lead : ""}`; s = s.slice(m[1].length).trim(); }
  if (lead) lead += " ";
  if (s === "" || s === ":root" || s === "body") return `${lead}${ROOT}`;
  if (s === "main") return `${lead}${PAGE}`;
  return `${lead}${ROOT} ${s}`;
}

export function port(css) {
  const root = postcss.parse(css);
  const vars = new Map(), colours = new Map();
  const defVar = (name, value) => { vars.set(name, value); return `var(${name})`; };

  root.walkComments((c) => { c.remove(); });
  root.walkAtRules("page", (a) => { a.remove(); });
  root.walkDecls(/^--fi-/, (d) => { const r = d.parent; d.remove(); if (!r.nodes.length) r.remove(); });
  root.walkRules((r) => {
    const bodyRule = r.selectors.every((s) => /^(body|html)$/.test(s.trim()));
    const keep = r.selectors.filter((s) => !CHROME.test(s.trim()));
    if (!keep.length) { r.remove(); return; }
    if (bodyRule) r.walkDecls((d) => { if (FRAME_PROPS.test(d.prop)) d.remove(); });
    r.selectors = keep.map(scope);
    if (!r.nodes.length) r.remove();
  });
  for (let again = true; again;) { again = false; root.walkAtRules(/^(media|container)$/, (a) => { if (!a.nodes?.length) { a.remove(); again = true; } }); }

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
    if (d.prop === "--heat") d.value = `rgb(${d.value.trim()})`;   // a whole colour, so report-site.css can mix it with the strength on the cell
    if (d.prop.startsWith("--")) return;
    const v = d.value.trim();
    if (d.prop === "font-size" && !FS_OK.test(v)) d.value = defVar(`--ui-fs-rp-${slug(v)}`, v);
    else if (d.prop === "border-radius" && !R_OK.test(v)) { d.cloneBefore({ prop: "--r-ctl", value: v, important: d.important }); d.value = "var(--r-ctl)"; }
    if (COLOUR.test(d.value)) {
      if (d.value.includes("var(--a")) { d.value = "var(--rp-heat)"; return; }          // a heat cell's strength stands on the cell: the colour is worked out there (report-site.css)
      if (!colours.has(d.value)) colours.set(d.value, `--rp-c${colours.size + 1}`);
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
    const up = r.clone({ selectors: r.selectors.map((s) => s.replace(/(#content\.rpt(?:,#rpt-layer\))?)/, "$1:not(#rp-0):not(#rp-0)")) });
    up.removeAll();
    for (const d of strong) { const q = d.prev(); if (q?.type === "decl" && q.prop === "--r-ctl") up.append(q.clone()); up.append(d.clone()); }
    for (const d of strong) { const q = d.prev(); if (q?.type === "decl" && q.prop === "--r-ctl") q.remove(); d.remove(); }
    r.after(up);
    if (!r.nodes.length) r.remove();
  }
  root.walkDecls((d) => { if (FIRM.test(d.prop)) d.important = true; });

  // the site keeps every page bar under its header and the header's menus (layer 40, task #715): the pack's two sticky bars (40 and 45) take 30 and 31, in the same order
  root.walkRules((r) => { if (r.nodes.some((d) => d.prop === "position" && d.value === "sticky")) r.walkDecls("z-index", (d) => { if (+d.value >= 40) d.value = +d.value > 40 ? "31" : "30"; }); });

  // what sticks sits under the site's own header, whose height is measured (--pf-hb, MyReport.tsx): the preview's 64 and 56 px were its own header; a table's heading sits under the section bar too
  root.walkDecls("top", (d) => { const q = d.parent.selector; if (/\.sbar$/.test(q)) d.value = "calc(var(--pf-hb, 65px) - 1px)"; else if (/\.tw\.stk thead th$/.test(q) && /^\d+px$/.test(d.value)) d.value = "calc(var(--pf-hb, 65px) + 55px)"; });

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

const HEAD = `/* GENERATED by scripts/port-report-pack-css.mjs from docs/design/my-investments-report-957/source/styles.css: do not edit by hand.
   Task #957: My investments report, the developer pack of 29 Dec 2026. The pack's stylesheet, taken over as it is. */
`;
export const build = () => HEAD + port(readFileSync(SRC, "utf8")) + "\n";

if (process.argv[1] && resolve(process.argv[1]) === fileURLToPath(import.meta.url)) {
  const out = build();
  if (process.argv.includes("--check")) {
    if (readFileSync(OUT, "utf8") !== out) { console.error("src/myReport/report.css differs from the pack: run node scripts/port-report-pack-css.mjs"); process.exit(1); }
    console.log("report.css matches the pack.");
  } else { writeFileSync(OUT, out); console.log(`wrote ${OUT} (${out.length} bytes)`); }
}
