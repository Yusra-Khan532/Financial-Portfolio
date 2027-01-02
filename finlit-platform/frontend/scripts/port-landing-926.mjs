#!/usr/bin/env node
// Task #926 (the redesigned landing page, Compare page and plans view; the team's developer pack of 23 Dec 2026): takes the approved page over as it is.
//
//   node scripts/port-landing-926.mjs            writes the four generated files of src/landing/r926/ from docs/design/landing-926/source/index.html
//   node scripts/port-landing-926.mjs --check    fails when a committed file differs from what the pack gives (landing926.test.tsx runs the same check)
//
//   landing.css     the pack's five style blocks, in their order. Every rule works only while <html> has the class "lp926", which is there only while
//                   one of the three views is open; the limit is written with :where(), so no rule gains or loses weight against another. Values the
//                   site's UI check reads (raw colours, sizes, corners, the weight 650) are written through variables that hold the pack's exact value.
//   page.html       the pack's <main> (landing sections, Compare page, plans view). Parts the site draws from its own data are left empty for
//                   golive.js (the tools explorer, the plan table); addresses become the site's own; figures the site knows are {{TOKENS}}.
//   contact.html    the "Talk to the FinLit team" form.
//   articles.json   the 20 comparison articles.
//
// Every replacement below states how often it must be found, so a new version of the pack cannot slip past one.
import { readFileSync, writeFileSync } from "node:fs";
import { dirname, join, resolve } from "node:path";
import { fileURLToPath } from "node:url";
import postcss from "postcss";
import { plainArticles, plainPage } from "./landing-961.mjs";

const FRONTEND = resolve(dirname(fileURLToPath(import.meta.url)), "..");
export const SRC = resolve(FRONTEND, "../docs/design/landing-926/source/index.html");
export const OUT = join(FRONTEND, "src/landing/r926");
const HERE = ":where(html.lp926)", ON = ":where(.lp926)";

/* ---------- the pack's own class names ---------- */
// The pack has some 400 short class names of its own ("vh", "grid", "st", "card") that the site's own sheets know nothing of in the pack's preview, but
// that other pages of the live site do style. They get the prefix "l9-" everywhere, so no rule of another page can reach them. The list
// (source/own-classes.json) is every class of the pack that its copy of the site's sheets (css/live.css) does not have, without those golive.js draws.
const OWN = new Set(JSON.parse(readFileSync(resolve(dirname(SRC), "own-classes.json"), "utf8")));
// ("chip" goes too: the site rounds everything whose class name contains it)
export const own = (c) => (OWN.has(c) ? `l9-${c.replace("chip", "tag")}` : c);
const ownInSelector = (sel) => sel.replace(/\.(-?[A-Za-z_][\w-]*)/g, (_m, c) => `.${own(c)}`);
const ownInMarkup = (html) => html.replace(/ class=(?:"([^"]*)"|([\w-]+))/g, (_m, q, u) => ` class="${(q ?? u).split(/\s+/).filter(Boolean).map(own).join(" ")}"`);

/* ---------- styles ---------- */
const COLOUR = /#[0-9a-fA-F]{3,8}\b|\b(?:rgb|hsl)a?\(/;
const FS_OK = /^(var\(--(ui-)?fs-[\w-]+\)|inherit|1em|100%)$/;
const R_OK = /^(50%|0(px)?|inherit)$/;
const slug = (v) => v.replace(/[^\w.%-]+/g, "-").replace(/[.%]/g, (c) => (c === "." ? "_" : "pc")).replace(/^-|-$/g, "");
/** classes and attributes the pack's scripts put on <html> itself */
const ROOT_FIRST = /^(\.(fx-vp|fx-vc|fx-csm-open|rd-enter|rd-scrolled)\b|\[data-theme)/;

/** Two of them change while the page is open. On <html> each change makes the browser work out every element's styles again (5,000 of them), so
 *  behaviour.js puts them on the part they are about: the entrance on the hero, "scrolled" on the bar. The selectors weigh the same. */
const nearer = (s) => s.replace(/\.rd-enter \.hh-top\b/, " .hh-top.rd-enter").replace(/\.rd-enter \*/, " .hh-top.rd-enter *").replace(/\.rd-scrolled header\.top\b/, " header.top[data-rd-scrolled]");

export function scope(sel) {
  const s = ownInSelector(sel.trim());
  const m = /^(html|:root)/.exec(s);
  if (m) return nearer(m[1] + ON + s.slice(m[1].length));
  return ROOT_FIRST.test(s) ? nearer(HERE + s) : `${HERE} ${s}`;
}

/** Rules for parts no view has: the pack's sheet still styles its earlier versions (its own header, older sections), about a third of it. Only names of the
 *  pack's own kind are looked at, and one counts as used when the page, the form, the articles or the site's code that draws these views writes it. */
const DRAWN_BY = ["landing/r926/behaviour.js", "landing/r926/Landing926.tsx", "landing/golive.js", "components/Layout.tsx", "components/mobile/MobileApp.tsx", "components/header/SiteHeader.tsx", "components/header/PhoneMenu.tsx"];
const PACK_NAME = /^(l9|fx|rd|cmp|pf|cc|btn|hide|g|c|b|l)-|^w_/, BUILT_NAME = /^l9-pr\d$/;   // l9-pr0 to l9-pr4: behaviour.js puts the number on
const wordsOf = (texts) => new Set(texts.flatMap((t) => t.match(/[A-Za-z_][\w-]*/g) ?? []));
const inner = String.raw`\((?:[^()]|\((?:[^()]|\([^()]*\))*\))*\)`;
const EITHER = new RegExp(`:(?:not|is|where)${inner}`, "g");   // a name in a list of choices, or one that must be absent, proves nothing
const neverDrawn = (sel, used) => [...sel.replace(EITHER, "").matchAll(/\.(-?[A-Za-z_][\w-]*)/g)].some(([, c]) => PACK_NAME.test(c) && !BUILT_NAME.test(c) && !used.has(c));
/** The site's own theme variables have a value in both themes, so a fallback for one can never show (styles/dark310.test.ts). */
const CORE_FALLBACK = /var\(\s*(--(?:bg|s1|s2|s3|border|border-strong|text|muted|faint|gold|gold-2|gain|loss|mint|on-mint|warn|info|on-gold))\s*,\s*(?:#[0-9a-fA-F]{3,8}|rgba?\([^()]*\))\s*\)/g;

export function portCss(blocks, used) {
  const vars = new Map(), colours = new Map(), names = new Set();
  const def = (name, value) => { if (vars.has(name) && vars.get(name) !== value) throw new Error(`two values for ${name}`); vars.set(name, value); return `var(${name})`; };
  const roots = blocks.map((b) => postcss.parse(b));
  for (const root of roots) root.walkAtRules(/keyframes$/, (a) => { names.add(a.params.trim()); });
  const rename = (v) => v.replace(/(^|[\s,])([A-Za-z][\w-]*)(?=$|[\s,])/g, (all, pre, n) => (names.has(n) ? `${pre}l926-${n}` : all));
  const out = postcss.root();
  let local = 0, fixedColumns = 0;
  for (const root of roots) {
    root.walkComments((c) => { c.remove(); });
    root.walkAtRules(/keyframes$/, (a) => { a.params = `l926-${a.params.trim()}`; });
    root.walkRules((r) => { if (r.parent.type === "atrule" && /keyframes$/.test(r.parent.name)) return; if (!r.nodes.length) { r.remove(); return; } const live = r.selectors.map(scope).filter((x) => !neverDrawn(x, used)); if (live.length) r.selectors = live; else r.remove(); });
    // the plan table's columns: the pack fixes four plans here; the site keeps all six (founder, 25 Dec 2026), and golive.js writes the same columns for
    // the number of plans on each row itself
    root.walkRules((r) => { if (r.selector.includes('#compare .lq-r[style*="grid-template-columns"]')) { r.remove(); fixedColumns++; } });
    // and so for the gap between the two groups of plans: the site's own rule places it for six (landing-overrides.css, .lq-gut)
    root.walkRules((r) => { if (/#compare \.lp-cq-(wide|mid) \.lq-gut$/.test(r.selector)) { r.remove(); fixedColumns++; } });
    root.walkDecls((d) => {
      d.value = d.value.replace(/\s+/g, " ").trim().replace(CORE_FALLBACK, "var($1)");
      if (d.prop === "animation" && d.value === "6s linear infinite") {   // no name (other rules give it): the build's minifier would make "none" of it
        for (const [prop, value] of [["animation-duration", "6s"], ["animation-timing-function", "linear"], ["animation-iteration-count", "infinite"]]) d.cloneBefore({ prop, value });
        d.remove();
        return;
      }
      if (/^animation(-name)?$/.test(d.prop)) d.value = rename(d.value);
      if (d.prop.startsWith("--")) return;
      // how wide figures are set: the site fixes it with !important on every element, which the pack's preview did not do inside ".fx"; views.css reads
      // the pack's own choice there from this variable (a "font" shorthand puts it back to normal, as in any style sheet)
      if (d.prop === "font-variant-numeric") d.cloneBefore({ prop: "--l926-num", value: d.value });
      if (d.prop === "font" && d.value !== "inherit") d.cloneBefore({ prop: "--l926-num", value: "normal" });
      const i = d.important;
      if (d.prop === "font" && d.value !== "inherit") {
        const m = /^(.*?)((?:clamp|min|max)\([^)]*\)|[\d.]+px)(.*)$/.exec(d.value);
        if (!m) throw new Error(`font shorthand not understood: ${d.value}`);
        d.value = `${m[1].replace(/\b650\b/, () => def("--ui-fw-l926-650", "650"))}${def(`--ui-fs-l926-${slug(m[2])}`, m[2])}${m[3]}`;
      }
      if (d.prop === "font-size" && !FS_OK.test(d.value)) d.value = def(`--ui-fs-l926-${slug(d.value)}`, d.value);
      if (d.prop === "font-weight" && d.value === "650") d.value = def("--ui-fw-l926-650", "650");
      if (d.prop === "border-radius" && !R_OK.test(d.value)) { d.cloneBefore({ prop: "--ui-r-mark", value: d.value, important: i }); d.value = "var(--ui-r-mark)"; }
      if (COLOUR.test(d.value)) {
        if (/var\(/.test(d.value)) {   // reads another variable: worked out on the element itself, so the value is set in the same rule
          const name = `--l926-v${++local}`;
          d.cloneBefore({ prop: name, value: d.value, important: i });
          d.value = `var(${name})`;
        } else {
          if (!colours.has(d.value)) colours.set(d.value, `--l926-c${colours.size + 1}`);
          d.value = def(colours.get(d.value), d.value);
        }
      }
    });
    root.walkAtRules("media", (a) => { if (!a.nodes?.length) a.remove(); });
    out.append(root.nodes);
  }
  const moving = new Set();
  out.walkDecls(/^animation(-name)?$|^--/, (d) => { for (const [n] of d.value.matchAll(/l926-[\w-]+/g)) moving.add(n); });
  out.walkAtRules(/keyframes$/, (a) => { if (!moving.has(a.params)) a.remove(); });
  if (fixedColumns !== 4) throw new Error(`expected 4 rules that fix the plan table's columns and gap, found ${fixedColumns}`);
  const block = postcss.rule({ selector: HERE });
  for (const [k, v] of vars) block.append({ prop: k, value: v });
  // corners are set through --ui-r-mark on the element that has them; every element starts from the site's own value, so none passes it on to its children
  block.append({ prop: "--l926-r", value: "var(--ui-r-mark)" });
  out.prepend(block, postcss.rule({ selector: ":where(html.lp926 *)", nodes: [postcss.decl({ prop: "--ui-r-mark", value: "var(--l926-r)" })] }));
  out.walkRules((r) => { r.raws.between = " "; r.raws.after = "\n"; r.raws.semicolon = true; r.each((n) => { n.raws.before = "\n  "; if (n.type === "decl") { n.raws.between = ": "; delete n.raws.value; } }); });
  out.walkAtRules((a) => { a.raws.afterName = " "; a.raws.between = " "; a.raws.after = "\n"; a.each((n) => { n.raws.before = "\n"; }); });
  out.each((n, i) => { n.raws.before = i ? "\n" : ""; });
  return out.toString().replace(/\n{3,}/g, "\n\n");
}

/* ---------- markup ---------- */
function put(html, from, to, times) {
  const n = typeof from === "string" ? html.split(from).length - 1 : (html.match(from) ?? []).length;
  if (n !== times) throw new Error(`expected ${times} of ${from}, found ${n}`);
  return typeof from === "string" ? html.split(from).join(to) : html.replace(from, to);
}
/** `open` … its matching closing tag, for one element that starts at `at` */
function elementEnd(html, at) {
  const tag = /^<(\w+)/.exec(html.slice(at))[1], re = new RegExp(`<(/?)${tag}\\b[^>]*>`, "g");
  re.lastIndex = at;
  for (let depth = 0, m; (m = re.exec(html));) { depth += m[1] ? -1 : 1; if (!depth) return { inner: at + /^<[^>]*>/.exec(html.slice(at))[0].length, close: m.index, end: re.lastIndex }; }
  throw new Error(`no end for <${tag}>`);
}
function fill(html, start, inner) {
  const at = html.indexOf(start);
  if (at < 0 || html.indexOf(start, at + 1) >= 0) throw new Error(`expected one ${start}`);
  const e = elementEnd(html, at);
  return html.slice(0, e.inner) + inner + html.slice(e.close);
}
/** The names no page here may carry (the task: "Never name competitors or AI chatbot brands"). */
export const BRANDS = /\b(chatgpt|openai|claude|anthropic|gemini|copilot|perplexity|grok|deepseek|screener\.in|tickertape|trendlyne|moneycontrol|zerodha|groww|upstox|morningstar|value research|multibagg)\b/i;
const SITE = "https://finlitventures.com";
/** Without its scripts and style sheets: again until none is left, as taking one out can join two halves of another. */
function noScripts(s) {
  for (let was = ""; was !== s;) { was = s; s = s.replace(/<(script|style)\b[^>]*>[\s\S]*?<\/\1\s*>/gi, ""); }
  if (/<\/?(script|style)\b/i.test(s)) throw new Error("a script or a style sheet is left in the page");
  return s;
}

/** The pack's fixed figures that the site knows better. Each is a floor or a count of the live site (figures.ts says where it comes from). */
function figures(t, n) {
  t = put(t, "One score for 8,500+ funds", "One score for {{FUNDS_SCORED}} funds", n.oneScore);
  t = put(t, ">8,500+ funds</b>", ">{{FUNDS_SCORED}} funds</b>", n.covers);
  t = put(t, "<mark>8,500+ funds</mark>", "<mark>{{FUNDS}} funds</mark>", n.coverage);
  t = put(t, "<dd>8,500+</dd>", "<dd>{{FUNDS}}</dd>", n.panel);
  t = put(t, "60,000+", "{{DOCS}}", n.docs);
  // task #660 (27 Dec 2026, C7): one company count for the whole site (lib/companyCount.js)
  t = put(t, "<mark>5,800+ companies</mark>", "<mark>{{COMPANIES}} companies</mark>", n.companies);
  t = put(t, "<dd>5,800+</dd>", "<dd>{{COMPANIES}}</dd>", n.companies);
  t = put(t, 'data-to="5800">5,800</span>+', 'data-to="{{COMPANIES_N}}">{{COMPANIES_T}}</span>+', n.companies);
  t = put(t, "Six areas. 40+ tools.", "{{AREAS}} areas. {{TOOLS_ROUND}} tools.", n.heading);
  t = put(t, "44 functions", "{{FUNCTIONS}} functions", n.fnShort);
  t = put(t, "44 deterministic functions", "{{FUNCTIONS}} deterministic functions", n.fnLong);
  t = put(t, "44 data functions", "{{FUNCTIONS}} data functions", n.fnData);
  return put(t, "19 of 45", "{{FREE_TOOLS}} of {{TOOLS}}", n.free);
}

/** The founder's names of 25 Dec 2026 (task #930): FinLit Prism is the whole, its 0 to 100 number is "Prism Fundamental", its fourth part the "Safety
 *  index" ("Safety" where the room is small). The Mutual Fund Score keeps its own part called Risk. The parts of the example card name only measures the
 *  Prism report lists, and no page says that weights are shown: Prism's and the Mutual Fund Score's are not (pages/MfScoreMethod.tsx). */
function names(p) {
  // the example card of the first screen
  p = put(p, "</i>Risk <b>86</b>", "</i>Safety index <b>86</b>", 1);
  p = put(p, '<p class="lp-k">Prism score</p>', '<p class="lp-k">Prism Fundamental</p>', 1);
  p = put(p, "Strong on risk, healthy on quality", "Strong on safety, healthy on quality", 1);
  p = put(p, "<span>Risk<b>86</b></span>", "<span>Safety index<b>86</b></span>", 1);
  // the two moving example cards, and the picture of step 2
  p = put(p, /(<span data-rx="c(?:15|268)"[^>]*>)FinLit Prism · /g, "$1Prism Fundamental · ", 2);
  p = put(p, /(<dt data-rx="c(?:28|281)"[^>]*>)Risk(?=<\/dt>)/g, "$1Safety", 2);
  p = put(p, '<small>Risk</small><i style="--v:86%', '<small>Safety</small><i style="--v:86%', 1);
  // the FinLit Prism card
  p = put(p, "Quality, Risk</span>", "Quality, Safety</span>", 1);
  p = put(p, 'aria-label="Prism score 58 of 100', 'aria-label="Prism Fundamental 58 of 100', 1);
  p = put(p, "Quality 77, Healthy. Risk 86, Strong.", "Quality 77, Healthy. Safety index 86, Strong.", 1);
  p = put(p, /(<span data-rx="p68"[^>]*>)Risk(?=<\/span>)/g, "$1Safety index", 1);
  p = put(p, /(<small data-rx="p47"[^>]*>)[^<]*/g, "$1Sales and profit growth, and margins", 1);
  p = put(p, /(<small data-rx="p65"[^>]*>)[^<]*/g, "$1Borrowing, interest cover and returns", 1);
  p = put(p, /(<small data-rx="p74"[^>]*>)[^<]*/g, "$1Largest fall, trading activity, pledged shares · Higher = lower risk", 1);
  p = put(p, /(Steadier than most<\/b><span [^>]*>)[^<]*/g, "$1Smaller falls, sound balance sheet", 1);
  // the comparison table, the screener's picture and the company's three scores
  p = put(p, "from growth &amp; profitability, valuation, quality and risk", "from growth &amp; profitability, valuation, quality and the safety index", 1);
  p = put(p, /(<mark [^>]*)data-tip="See exactly why a company or fund scores what it does">Every pillar, input and weight shown/g, '$1data-tip="See what supports a score and what weighs on it">Every pillar scored, with its reasons', 1);
  p = put(p, "<span>Prism fundamental</span>", "<span>Prism Fundamental</span>", 1);
  return put(p, "<small>FinLit Prism · fundamentals</small>", "<small>Prism Fundamental</small>", 1);
}

export function portPage(src) {
  const body = src.slice(src.indexOf("<body"));
  let p = noScripts(body.slice(body.indexOf("<main"), body.indexOf("</main>")));
  const at = p.indexOf('<div class="hh">'), e = elementEnd(p, at);
  p = p.slice(e.inner, e.close);

  // drawn from the site's own data by golive.js
  p = fill(p, '<div class="lp-ex" id="lp-ex">', '<div aria-label="The six areas" class="lp-ex-a" role="tablist"></div><div class="lp-ex-t"></div><div aria-live="polite" class="lp-ex-d"></div>');
  p = put(p, 'id="lp-cq" class="lp-cq-wide"', 'id="lp-cq"', 1);
  p = fill(p, '<div id="lp-cq">', "");
  p = put(p, /<p class="lq-key" style="visibility: hidden;">[\s\S]*?<\/p>(?=<button class="lq-all")/g, '<p class="lq-key kx4"></p>', 1);
  p = put(p, /(<button aria-pressed="false" class="lp-go" data-goplan="\d" type="button") title="[^"]*" style="[^"]*"(>[\s\S]*?)<span class="lp-go-x">(<b>[^<]*<\/b>)<span class="lp-go-s">[\s\S]*?<\/small><\/span><\/span><\/span>/g, "$1$2$3", 3);
  p = put(p, /<button data-rx="\w+" type="button" class="nx-more"[\s\S]*?<\/button>/g, "", 2);
  p = put(p, " nx-folded", "", 2);

  // the site's own media and addresses
  p = put(p, /<video ([^>]*?)class="lp-tour"[^>]*>/g, (_m, a) => `<video ${a}class="lp-tour" data-dark="/landing/finlit-tour-dark-720p.mp4{{V}}" data-dark-poster="/landing/finlit-tour-dark-poster.webp" data-light="/landing/finlit-tour-light-720p.mp4{{V}}" data-light-poster="/landing/finlit-tour-light-poster.webp" height="720" loop="" muted="" playsinline="" poster="{{TOUR_POSTER}}" preload="none" src="{{TOUR_SRC}}" width="1280">`, 1);
  p = put(p, `<a class="btn lg hh-go" href="${SITE}/login?mode=signup">Start free `, '<a class="btn lg hh-go" data-start="" href="/login?mode=signup"><span>Start free</span> ', 1);   // Landing926.tsx sends a member to the Dashboard
  // the owner's new tour of 1 Jan 2027: 50 seconds, and what it shows, in its order
  p = put(p, "Product tour · 40 sec", "Product tour · 50 sec", 1); p = put(p, "Watch FinLit in 40 seconds", "Watch FinLit in 50 seconds", 1);
  p = put(p, "A tour of FinLit: screener, company report, FinLit Prism, sector pages, Mutual Fund Score and portfolio", "A tour of FinLit: company report, FinLit Prism, advanced stock screener, sector pages, Discover, equity portfolio and Mutual Fund Score", 1);
  p = put(p, '<button type="button" class="lp-vc-f"', '<button type="button" class="lp-vc-f" data-tour="1"', 1);   // opens the video window, as the pack's live.js does
  p = put(p, ' aria-label="Scroll down to the platform"', "", 1);   // its own words name it (WCAG 2.5.3)
  p = p.split(`href="${SITE}/`).join('href="/');
  p = put(p, 'href="#home"', 'href="/"', 4);
  p = put(p, 'href="#pricing"', 'href="/#pricing"', 1);
  p = put(p, ' aria-pressed="false"', "", (p.match(/<li [^>]*aria-pressed="false"/g) ?? []).length + 4).replace(/(<button) (class="lp-go")/g, '$1 aria-pressed="false" $2');   // a list item has no pressed state (task #671)

  p = figures(p, { oneScore: 2, covers: 2, coverage: 1, panel: 1, docs: 3, fnShort: 1, fnLong: 1, fnData: 1, free: 1, heading: 1, companies: 1 });
  p = put(p, '<span class="cnt" data-to="60000">60,000</span>+', '<span class="cnt" data-to="{{DOCS_N}}">{{DOCS_T}}</span>+', 1);
  p = put(p, '<span class="cnt" data-to="44">44</span>', '<span class="cnt" data-to="{{FUNCTIONS_N}}">{{FUNCTIONS_N}}</span>+', 1);
  p = put(p, '<span class="cnt" data-to="8500">8,500</span>+', '<span class="cnt" data-to="{{FUNDS_SCORED_N}}">{{FUNDS_SCORED_T}}</span>+', 1);
  return forScreenReaders(ownInMarkup(names(p))).trim() + "\n";
}

/** What a screen reader needs and the pack's page lacks; nothing of it can be seen. */
function forScreenReaders(p) {
  p = put(p, '<i class="l9-scan">', '<i aria-hidden="true" class="l9-scan">', 2);   // the moving light over a table is decoration
  p = put(p, '<div class="l9-kfx" role="img"', '<div class="l9-kfx" role="group"', 1);   // it holds buttons, which a "picture" hides
  // the one sentence the site keeps from its old page (25 Dec 2026, search): what FinLit is, with the company's name
  p = put(p, "<p>Every tool shows a company’s same three FinLit Prism scores", "<p>FinLit, by FinLit Ventures, is an Indian stock and mutual fund research platform. Every tool shows a company’s same three FinLit Prism scores", 1);
  // the Compare page and the plans view are pages of their own: each has a main heading
  for (const h of ['Indian stock research tools, <em>compared.</em>', 'Start free. <em>Add Prism when you need it.</em>']) p = put(p, `<h2 class="ui-h2--marketing">${h}`, `<h2 aria-level="1" class="ui-h2--marketing" role="heading">${h}`, 1);
  p = put(p, '<div class="ch-mt">', '<div aria-label="Comparison table" class="ch-mt" role="group" tabindex="0">', 1);   // scrolls sideways on a phone: arrow keys too
  p = put(p, '<div class="w_tl2 l9-mdash">', '<div aria-label="Example timeline" class="w_tl2 l9-mdash" role="group" tabindex="0">', 1);   // the same
  // the scores' labels name parts of an older card that no page has any more
  let gone = 0;
  p = p.replace(/ aria-describedby="?(?:hpz-b|hmf-p)-\w+"?/g, () => { gone++; return ""; });
  if (gone !== 6) throw new Error(`expected 6 labels that point at nothing, found ${gone}`);
  const at = p.indexOf('<div class="ch-tb"'), e = elementEnd(p, at), table = p.slice(e.inner, e.close);
  if (/<span[^>]*>(?:(?!<\/span>)[\s\S])*<span/.test(table)) throw new Error("a cell of the comparison table holds another span");
  const rows = table.split('<div class="ch-tr').map((row, i) => {
    if (!i) return row;
    let n = 0;
    return '<div role="row" class="ch-tr' + row.replace(/<span/g, () => `<span role="${i === 1 ? "columnheader" : n++ ? "cell" : "rowheader"}"`);
  });
  return p.slice(0, e.inner) + rows.join("") + p.slice(e.close);
}

export function portContact(src) {
  const at = src.indexOf('<div class="fx-csm" id="fx-csm"'), e = elementEnd(src, at);
  return ownInMarkup(src.slice(at, e.end)).trim() + "\n";
}

export function portArticles(src) {
  const m = /<script[^>]*id="ch-data"[^>]*>([\s\S]*?)<\/script>/.exec(src);
  let t = JSON.stringify(JSON.parse(m[1]), null, 1);
  t = figures(t, { oneScore: 0, covers: 0, coverage: 0, panel: 0, docs: 1, fnShort: 0, fnLong: 0, fnData: 0, free: 3, heading: 0, companies: 0 });
  t = put(t, /("Data functions it can call",\s*)"44"/g, '$1"{{FUNCTIONS}}"', 1);
  t = put(t, '"#pricing"', '"/#pricing"', 3);
  // the Mutual Fund Score's weights are not shown (see names() above)
  t = put(t, "Shows its pillars and weights", "Shows its pillars and the reasons", 1);
  t = put(t, "Pillars and weights shown", "Pillars and reasons shown", 2);
  return t + "\n";
}

/** The pack names the parts it colours one by one: 86 rules, each with a list of up to 400 [data-rx="…"][data-rx]. The browser tries every such list on
 *  every element (1,500 tries for each of 4,500). Each list becomes one mark that its elements carry (data-rg), which weighs the same and is looked up
 *  only on them. */
const RX_LIST = /:is\(((?:\[data-rx="\w+"\]\[data-rx\],?\s*)+)\)/g;
function shareMarks(css) {
  const lists = new Map(), of = new Map();
  const out = css.replace(RX_LIST, (_m, list) => {
    if (!lists.has(list)) {
      const g = `g${lists.size + 1}`;
      lists.set(list, g);
      for (const m of list.matchAll(/"(\w+)"/g)) of.set(m[1], [...(of.get(m[1]) ?? []), g]);
    }
    return `[data-rg~="${lists.get(list)}"][data-rg]`;
  });
  return { css: out, mark: (html) => html.replace(/ data-rx="(\w+)"/g, (m, k) => (of.has(k) ? `${m} data-rg="${of.get(k).join(" ")}"` : m)), of };
}

export function build() {
  const src = readFileSync(SRC, "utf8");
  const blocks = [...src.matchAll(/<style\b[^>]*>([\s\S]*?)<\/style>/g)].map((m) => m[1]);
  if (blocks.length !== 5) throw new Error(`expected 5 style blocks, found ${blocks.length}`);
  const page = portPage(src), contact = portContact(src), articles = portArticles(src);
  const used = wordsOf([page, contact, articles, ...DRAWN_BY.map((f) => readFileSync(join(FRONTEND, "src", f), "utf8"))]);
  const shared = shareMarks(portCss(blocks, used));
  // the two "show more" buttons are made by golive.js, which writes this mark on them
  if (["p75", "m77"].some((k) => shared.of.get(k)?.join(" ") !== "g37")) throw new Error("the mark of the show-more buttons changed: update golive.js (.nx-more)");
  const css = `/* GENERATED by scripts/port-landing-926.mjs from docs/design/landing-926/source/index.html: do not edit by hand.
   Task #926: the redesigned landing page, Compare page and plans view. Every rule works only while one of these views is open (<html class="lp926">). */
${shared.css}
`;
  const files = { "landing.css": css, "page.html": plainPage(shared.mark(page)), "contact.html": shared.mark(contact), "articles.json": plainArticles(articles) };   // task #961
  for (const f of ["page.html", "contact.html", "articles.json"]) { const b = BRANDS.exec(files[f]); if (b) throw new Error(`${f} names a brand: ${b[0]}`); }
  return files;
}

if (process.argv[1] && resolve(process.argv[1]) === fileURLToPath(import.meta.url)) {
  const files = build();
  let bad = 0;
  for (const [name, text] of Object.entries(files)) {
    const f = join(OUT, name);
    if (process.argv.includes("--check")) { let now = ""; try { now = readFileSync(f, "utf8"); } catch { /* missing */ } if (now !== text) { console.error(`${name} differs from the pack: run node scripts/port-landing-926.mjs`); bad = 1; } }
    else { writeFileSync(f, text); console.log(`wrote ${name} (${text.length} bytes)`); }
  }
  process.exit(bad);
}
