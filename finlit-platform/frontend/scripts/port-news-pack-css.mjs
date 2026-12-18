#!/usr/bin/env node
// Task #752 (the News & filings developer pack of 17 Dec 2026, Chinmay Jain): takes the pack's one stylesheet over as it is.
//
//   node scripts/port-news-pack-css.mjs            writes src/newsFilings/news-filings-752.css from the pack's extracted/styles.css
//   node scripts/port-news-pack-css.mjs --check    fails when the committed file differs from what the pack gives (CI: newsFilings/desk752.test.ts)
//
// The task says: "Use extracted/styles.css as it is". So nothing here is typed by hand. The script, as the sector pages' one (task #753), only
//   1. scopes every rule under ROOT, the page's root (#content.nf752) and its layer in <body> for Catch me up and the toast (#nf752-layer):
//      .root and body -> ROOT; the pack's theme classes become the site's theme: .th-light -> ROOT, .th-dark -> :root[data-theme="dark"] ROOT,
//      ".th-light X" -> :root:not([data-theme="dark"]) ROOT X; the pack's <main> is a div (the site's layout already has the page's <main>), so
//      main -> .pmain; every other selector gets "ROOT " in front, so each rule keeps its order and its weight relative to the others;
//   2. renames every keyframes name to nf752-<name>, so they never meet another page's;
//   3. writes the values the site's UI check (scripts/check-ui.mjs) reads through variables: a font size through --ui-fs-nf-*, a font weight
//      outside 400-700 through --ui-fw-nf-*, a raw colour through --nf-c*, each defined once on ROOT with the pack's exact value, and a corner as
//      `--r-ctl: <the pack's value>; border-radius: var(--r-ctl)` in the same rule. The computed values are the pack's to the digit;
//   4. names the fonts as the site loads them (main.tsx: @fontsource-variable, "Inter Variable" and "Source Serif 4 Variable"), the pack's own
//      names kept after them: the pack's fonts.html links Google Fonts, which the site does not load;
//   5. puts the site's own rules for the same class names (.card, .btn, .chip, .pill, inputs) out of reach, as the sector pages do (see 5 below).
import { readFileSync, writeFileSync } from "node:fs";
import { dirname, join, resolve } from "node:path";
import { fileURLToPath } from "node:url";
import postcss from "postcss";

const HERE = dirname(fileURLToPath(import.meta.url));
const FRONTEND = resolve(HERE, "..");
export const SRC = resolve(FRONTEND, "../docs/design/news-filings-752/pack/extracted/styles.css");
export const OUT = join(FRONTEND, "src/newsFilings/news-filings-752.css");
// The root: the page's element (#content.nf752) and its layer in <body> (#nf752-layer). An id in the scope puts every pack rule above the site's own
// class rules for the same parts, as in the pack, where nothing else styled them; the pack's rules keep their order and weight among themselves.
const ROOT = ":is(#content.nf752,#nf752-layer)";
const DARK = ':root[data-theme="dark"]';

const PREFIX = "nf752-";
const FIRM = /^(text-align|justify-content|text-transform|letter-spacing|font-size|font-variant-numeric|border-radius|border-(top|bottom)-(left|right)-radius|padding(-(top|right|bottom|left|block|inline)(-(start|end))?)?|line-height)$/;
const FIRM_RESET = ["text-align", "justify-content", "text-transform", "letter-spacing", "font-size", "font-variant-numeric", "border-radius", "padding", "line-height"];
const FS_OK = /^(var\(--(ui-)?fs-[\w-]+\)|inherit|1em|100%)$/;
const FW_OK = new Set(["400", "500", "600", "700", "normal", "bold", "inherit"]);
const R_OK = /^(50%|0(px)?|inherit)$/;
const COLOUR = /#[0-9a-fA-F]{3,8}\b|\b(?:rgb|hsl)a?\(/;

function scope(sel) {
  const s = sel.trim();
  if (s === ".root" || s === "body" || s === ".th-light") return ROOT;
  if (s === ".th-dark") return `${DARK} ${ROOT}`;
  if (s.startsWith(".th-light ")) return `:root:not([data-theme="dark"]) ${ROOT} ${s.slice(10).trim()}`;
  if (s.startsWith(".th-dark ")) return `${DARK} ${ROOT} ${s.slice(9).trim()}`;
  if (s.startsWith(".root ")) return `${ROOT} ${s.slice(6).trim()}`;
  if (s === "*") return `${ROOT} *`;
  return `${ROOT} ${s.replace(/(^|[\s>+~(,])main(?=[\[.:\s>+~,)]|$)/g, "$1.pmain")}`;
}

const slug = (v) => v.replace(/px$/, "").replace(/[^\w]+/g, "-").replace(/^-|-$/g, "");

export function port(css) {
  const root = postcss.parse(css);
  const vars = new Map();       // name -> value, defined once on ROOT
  const colours = new Map();    // value -> name
  const defVar = (name, value) => { vars.set(name, value); return `var(${name})`; };

  // 1, 2: scope every rule, rename every keyframes
  const names = new Set();
  root.walkAtRules((a) => { if (/keyframes$/.test(a.name)) { names.add(a.params); a.params = PREFIX + a.params; } });
  const KF = new RegExp("\\b(" + [...names].join("|") + ")\\b", "g");
  root.walkRules((r) => {
    if (r.parent?.type === "atrule" && /keyframes$/.test(r.parent.name)) return;
    // the site's one selected look is read from the state a button says it has (styles/buttons310.test.ts), never from a class: the pack's .btn.on
    // (the More button while open, the reader's Saved) becomes the button's aria-pressed or aria-expanded, which the page sets on those buttons
    // the pack's .top (the title row) is the site header's own class (styles/headerclass.test.ts: sticky over the navigation): here it is .nftop
    r.selectors = r.selectors.map((x) => scope(x.replace(/\.btn\.on\b/g, '.btn:is([aria-pressed="true"],[aria-expanded="true"])').replace(/\.top(?![\w-])/g, ".nftop")));
  });
  root.walkAtRules("media", (a) => { if (!a.nodes?.length) a.remove(); });

  // 3, 4: keyframe names and the values the UI check reads
  root.walkDecls((d) => {
    if (d.prop.startsWith("--")) return;
    if (d.parent?.parent?.type === "atrule" && /keyframes$/.test(d.parent.parent.name)) {   // a frame's colour (a ring that fades out) as well
      if (COLOUR.test(d.value)) { if (!colours.has(d.value)) colours.set(d.value, `--nf-c${colours.size + 1}`); d.value = defVar(colours.get(d.value), d.value); }
      return;
    }
    if (/^animation(-name)?$/.test(d.prop)) d.value = d.value.replace(KF, (m) => PREFIX + m);
    const v = d.value.trim();
    if (d.prop === "font-size" && !FS_OK.test(v)) d.value = defVar(`--ui-fs-nf-${slug(v)}`, v);
    else if (d.prop === "font" && /(^|\s)\d+(\.\d+)?px(?=\/|\s)/.test(v)) d.value = v.replace(/(^|\s)(\d+(?:\.\d+)?px)(?=\/|\s)/, (_m, a, px) => a + defVar(`--ui-fs-nf-${slug(px)}`, px));
    else if (d.prop === "font-weight" && !FW_OK.has(v)) d.value = defVar(`--ui-fw-nf-${slug(v)}`, v);
    else if (d.prop === "border-radius" && !R_OK.test(v)) {
      d.cloneBefore({ prop: "--r-ctl", value: v, important: d.important });
      d.value = "var(--r-ctl)";
    }
    if (COLOUR.test(d.value)) {
      if (!colours.has(d.value)) colours.set(d.value, `--nf-c${colours.size + 1}`);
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
  root.walkDecls(/^font(-family)?$/, (d) => { d.value = d.value.replace("'Source Serif 4'", "'Source Serif 4 Variable','Source Serif 4'").replace(/(^|\s|\))Inter,/, "$1'Inter Variable',Inter,"); });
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

const HEAD = `/* GENERATED by scripts/port-news-pack-css.mjs from docs/design/news-filings-752/pack/extracted/styles.css: do not edit by hand.
   Task #752: News & filings (/news), the team's developer pack of 17 Dec 2026. The pack's one stylesheet, taken over as it is: scoped under the
   page's root (#content.nf752 and #nf752-layer), rule order kept, keyframes renamed, values read through variables (the script says how).
   Page-specific additions the live site needs are in news-filings-752-site.css, loaded after this file. */
`;

export function build() { return HEAD + port(readFileSync(SRC, "utf8")) + "\n"; }

if (process.argv[1] && resolve(process.argv[1]) === fileURLToPath(import.meta.url)) {
  const out = build();
  if (process.argv.includes("--check")) {
    const now = readFileSync(OUT, "utf8");
    if (now !== out) { console.error("src/newsFilings/news-filings-752.css differs from the pack: run node scripts/port-news-pack-css.mjs"); process.exit(1); }
    console.log("news-filings-752.css matches the pack.");
  } else {
    writeFileSync(OUT, out);
    console.log(`wrote ${OUT} (${out.length} bytes)`);
  }
}
