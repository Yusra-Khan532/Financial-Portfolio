#!/usr/bin/env node
// Task #753 (Sector Pulse and Sector Rotation, the team's developer packs of 17 Dec 2026): takes the pack's one stylesheet over as it is.
//
//   node scripts/port-sector-pack-css.mjs            writes src/sectorPages/sector-pages.css from the pack's style.css
//   node scripts/port-sector-pack-css.mjs --check    fails when the committed file differs from what the pack gives (CI: sectorPagesCss753.test.ts)
//
// The pack says: "Take reference/source/style.css over as it is (scoped to the two pages, rule order kept). Do not re-type values."
// So nothing here is typed by hand. The script only
//   1. scopes every rule under ROOT, the root of the two pages and of their layer in <body> for the drawer, the guide, the tooltips (see ROOT):
//      :root -> ROOT, :root[data-theme="dark"] X -> :root[data-theme="dark"] ROOT X, body and main -> ROOT, body.lock -> body.sector-pages-lock;
//      every other selector gets "ROOT " in front, so each rule keeps its order and its weight relative to the others;
//   2. leaves out the page behind the preview, which the pack marks "preview only": the ticker, the site header and menu, the side rail, the footer,
//      the feedback tab, the + button, the phone bottom bar, the disclaimer strip, the skip link and the html rules (the live site draws its own);
//   3. renames the pack's keyframes (sk, slin) to sp753-sk, sp753-slin, so they never meet another page's;
//   4. writes the values the site's UI check (scripts/check-ui.mjs) reads through variables, the way the News & filings pack did (task #727):
//      a font size through --ui-fs-sp-*, a font weight outside 400-700 through --ui-fw-sp-*, a raw colour through --sp-c*, each defined once on
//      ROOT with the pack's exact value, and a corner as `--r-ctl: <the pack's value>; border-radius: var(--r-ctl)` in the same rule.
//      The computed values are the pack's to the digit (compare_live.py measures them).
//   5. puts the site's own rules for the same class names out of reach (see 5 below).
import { readFileSync, writeFileSync } from "node:fs";
import { dirname, join, resolve } from "node:path";
import { fileURLToPath } from "node:url";
import postcss from "postcss";

const HERE = dirname(fileURLToPath(import.meta.url));
const FRONTEND = resolve(HERE, "..");
export const SRC = resolve(FRONTEND, "../docs/design/sector-pages-753/pack/reference/source/style.css");
export const OUT = join(FRONTEND, "src/sectorPages/sector-pages.css");
// The root: the pages' element (#content.sector-pages) and their layer of windows in <body> (#sp-layer). An id in the scope puts every pack rule above
// the site's own class rules for the same parts (.chip, .pill, .btn, table cells, inputs...), as in the preview, where nothing else styled them; the
// pack's rules keep their order and their weight among themselves (each gets the same id added).
const ROOT = ":is(#content.sector-pages,#sp-layer)";
const DARK = ':root[data-theme="dark"]';

const NOT = "(?![\\w-])";
const CHROME = new RegExp(
  "(^|[\\s>+~(,])(\\.ticker|header\\.top|\\.topin|\\.logo" + NOT + "|nav\\.menu|\\.search" + NOT + "|\\.kbd|\\.askai|\\.iconbtn|\\.themebtn|\\.avatar" + NOT +
  "|\\.pnav" + NOT + "|\\.layout" + NOT + "|\\.side" + NOT + "|\\.sidetop|\\.disc-card|footer\\.site|\\.fbtab|\\.fab" + NOT + "|\\.bnav|\\.skip" + NOT + "|html" + NOT + ")");
const KEYFRAMES = { sk: "sp753-sk", slin: "sp753-slin" };
const FIRM = /^(text-align|justify-content|text-transform|letter-spacing|font-size|font-variant-numeric|border-radius|border-(top|bottom)-(left|right)-radius|padding(-(top|right|bottom|left|block|inline)(-(start|end))?)?|line-height)$/;
const FIRM_RESET = ["text-align", "justify-content", "text-transform", "letter-spacing", "font-size", "font-variant-numeric", "border-radius", "padding", "line-height"];
const FS_OK = /^(var\(--(ui-)?fs-[\w-]+\)|inherit|1em|100%)$/;
const FW_OK = new Set(["400", "500", "600", "700", "normal", "bold", "inherit"]);
const R_OK = /^(50%|0(px)?|inherit)$/;
const COLOUR = /#[0-9a-fA-F]{3,8}\b|\b(?:rgb|hsl)a?\(/;

function scope(sel) {
  const s = sel.trim();
  if (s === ":root") return ROOT;
  if (s === DARK) return `${DARK} ${ROOT}`;
  if (s.startsWith(DARK + " ")) {
    const rest = s.slice(DARK.length + 1).trim();
    return rest === "body" ? `${DARK} ${ROOT}` : `${DARK} ${ROOT} ${rest}`;
  }
  if (s === "body" || s === "main") return ROOT;
  if (s === "body.lock") return "body.sector-pages-lock";
  if (s === "*") return `${ROOT} *`;
  return `${ROOT} ${s}`;
}

const slug = (v) => v.replace(/px$/, "").replace(/[^\w]+/g, "-").replace(/^-|-$/g, "");

export function port(css) {
  const root = postcss.parse(css);
  const vars = new Map();       // name -> value, defined once on ROOT
  const colours = new Map();    // value -> name
  const defVar = (name, value) => { vars.set(name, value); return `var(${name})`; };

  // 1, 2: drop the preview's own page chrome, scope the rest
  root.walkRules((r) => {
    if (r.parent?.type === "atrule" && /keyframes$/.test(r.parent.name)) return;
    const keep = r.selectors.filter((s) => !CHROME.test(s.trim()));
    if (!keep.length) { r.remove(); return; }
    r.selectors = keep.map(scope);
  });
  root.walkAtRules((a) => {
    if (/keyframes$/.test(a.name)) { if (a.params === "tick") a.remove(); else if (KEYFRAMES[a.params]) a.params = KEYFRAMES[a.params]; }
  });
  root.walkAtRules("media", (a) => { if (!a.nodes?.length) a.remove(); });

  // 3, 4: keyframe names and the values the UI check reads
  root.walkDecls((d) => {
    if (d.parent?.parent?.type === "atrule" && /keyframes$/.test(d.parent.parent.name)) return;
    if (d.prop.startsWith("--")) return;
    if (/^animation(-name)?$/.test(d.prop)) d.value = d.value.replace(/\b(sk|slin)\b/g, (m) => KEYFRAMES[m]);
    const v = d.value.trim();
    if (d.prop === "font-size" && !FS_OK.test(v)) d.value = defVar(`--ui-fs-sp-${slug(v)}`, v);
    else if (d.prop === "font-weight" && !FW_OK.has(v)) d.value = defVar(`--ui-fw-sp-${slug(v)}`, v);
    else if (d.prop === "border-radius" && !R_OK.test(v)) {
      d.cloneBefore({ prop: "--r-ctl", value: v, important: d.important });
      d.value = "var(--r-ctl)";
    }
    if (COLOUR.test(d.value)) {
      if (!colours.has(d.value)) colours.set(d.value, `--sp-c${colours.size + 1}`);
      d.value = defVar(colours.get(d.value), d.value);
    }
  });

  // the variables, on the root right after the pack's light tokens (the first rule)
  const first = root.nodes.find((n) => n.type === "rule");
  const block = postcss.rule({ selector: ROOT });
  for (const [k, v] of [...vars].sort(([a], [b]) => a.localeCompare(b, "en", { numeric: true }))) block.append({ prop: k, value: v });
  first.after(block);

  // 5. the preview had nothing but the browser's defaults under its stylesheet; the site has its own rules for the same class names (.chip, .pill, .seg,
  //    .card, table cells, inputs, h2). Before the pack's first rule, every element of the pages is put back to the browser's defaults (all: revert),
  //    with the same weight as the pack's lightest rule (ROOT *), so the pack's rules, later, still win, and nothing of the site's shows through.
  //    SVG drawings are left alone: their fill and stroke attributes count as page styles and would be reverted too.
  //    A few site rules are marked !important (styles/ui660*.css and finlit.css: table cells centred, column names not in capitals, a 16 px input text,
  //    figures in tabular digits, square header cells; on a phone, card and section padding and the h1 line height). For those properties only (FIRM), the pack's own declarations are marked !important as well and
  //    the reset is too, so again the pack's value or the browser's default applies, as in the preview.
  //    The pack's "font: inherit" (buttons, inputs) also sets the size, the digits and the line height, so it gets firm ones ("inherit") beside it.
  //    The root itself inherits from the site's <body> (tabular digits, letter spacing): those inherited properties start again from the defaults.
  root.walkDecls("font", (d) => { if (d.value === "inherit") d.after({ prop: "line-height", value: "inherit" }).after({ prop: "font-variant-numeric", value: "inherit" }).after({ prop: "font-size", value: "inherit" }); });
  //    A pack frame (.tw) whose padding starts at 0 says so to the site's frames too (--tw-pad: 0px, the site's inset of a frozen column; portfolio/pack/tables38).
  root.walkRules((r) => { if (r.selectors.some((x) => /\.tw(?![\w-])[^\s>+~]*$/.test(x)) && r.some((d) => d.type === "decl" && /^padding(-left|-right)?$/.test(d.prop) && /^0(px)?(\s|$)/.test(d.value)) && !r.some((d) => d.prop === "--tw-pad")) r.append({ prop: "--tw-pad", value: "0px" }); });
  root.walkDecls((d) => { if (FIRM.test(d.prop) && !(d.parent?.parent?.type === "atrule" && /keyframes$/.test(d.parent.parent.name))) d.important = true; });
  const sel = `${ROOT} *:where(:not(svg, svg *)), ${ROOT} *:where(:not(svg, svg *))::before, ${ROOT} *:where(:not(svg, svg *))::after`;
  const reset = postcss.parse(`${ROOT} { font-variant-numeric: normal !important; letter-spacing: normal !important; text-transform: none !important; text-align: start !important; font-feature-settings: normal; font-style: normal; font-weight: normal; word-spacing: normal; text-indent: 0; white-space: normal; } ${ROOT} svg { margin: revert; display: revert; flex: revert; vertical-align: revert; } ${ROOT} :is(svg, svg *) { font-variant-numeric: inherit !important; } ${sel} { all: revert; } ${sel} { ${FIRM_RESET.map((p) => `${p}: revert !important;`).join(" ")} }`);
  root.prepend(...reset.nodes);

  // one declaration per line (the UI check reads line by line), comments kept
  root.walkRules((r) => { r.raws.between = " "; r.raws.after = "\n"; r.raws.semicolon = true; r.each((n) => { n.raws.before = "\n  "; if (n.type === "decl") n.raws.between = ": "; }); });
  root.walkAtRules((a) => { a.raws.afterName = " "; a.raws.between = " "; a.raws.after = "\n"; a.each((n) => { n.raws.before = "\n"; }); });
  root.each((n, i) => { n.raws.before = i ? "\n" : ""; });
  return root.toString().replace(/\n{3,}/g, "\n\n");
}

const HEAD = `/* GENERATED by scripts/port-sector-pack-css.mjs from docs/design/sector-pages-753/pack/reference/source/style.css: do not edit by hand.
   Task #753: Sector Pulse (/sectors) and Sector Rotation (/sectors/rotation), the team's developer packs of 17 Dec 2026. The pack's one stylesheet,
   taken over as it is: scoped under the pages' root (#content.sector-pages and #sp-layer), rule order kept, the preview's own page chrome left out, values read through variables (the script
   says how). Page-specific additions the live site needs are in sector-pages-site.css, loaded after this file. */
`;

export function build() { return HEAD + port(readFileSync(SRC, "utf8")) + "\n"; }

if (process.argv[1] && resolve(process.argv[1]) === fileURLToPath(import.meta.url)) {
  const out = build();
  if (process.argv.includes("--check")) {
    const now = readFileSync(OUT, "utf8");
    if (now !== out) { console.error("src/sectorPages/sector-pages.css differs from the pack: run node scripts/port-sector-pack-css.mjs"); process.exit(1); }
    console.log("sector-pages.css matches the pack.");
  } else {
    writeFileSync(OUT, out);
    console.log(`wrote ${OUT} (${out.length} bytes)`);
  }
}
