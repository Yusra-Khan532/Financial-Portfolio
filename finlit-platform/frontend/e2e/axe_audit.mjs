// ACCESSIBILITY AUDIT (task #671, launch pipeline L5): axe-core on the main public pages (PAGES below), light and dark, 1280 px and 390 px.
//   node e2e/axe_audit.mjs                          builds the demo site (VITE_DEMO=1: no backend, saved sample answers), serves it, audits, and checks
//                                                   the result against e2e/axe-baseline.json (exit 1 on a NEW serious or critical finding)
//   node e2e/axe_audit.mjs http://127.0.0.1:5199 [http://127.0.0.1:5200]
//                                                   the same against a demo build you already serve, and (for the sign-in page, which the demo build
//                                                   skips) a normal build you serve; never the live site: it refuses finlitventures.com
//   AXE_REPORT=1   also writes the dated report docs/launch-readiness/A11Y-AXE-<yyyy-mm-dd>.md (the measured table and every finding)
//   AXE_BASELINE=1 rewrites e2e/axe-baseline.json from this run (only when findings were FIXED, or when a new page is added: say why in the PR)
//   AXE_ONLY=glossary  only the pages whose name contains this text
//   AXE_JSON=/path/out.json  also writes every finding with its elements (up to 4 per rule and view)
// The guard: for each page, the serious and critical rules axe finds must be in that page's baseline list. A page whose list is empty is clean, and
// any serious or critical finding there fails. Moderate and minor findings are reported, not guarded. Every rule of WCAG 2.0, 2.1 and 2.2 A and AA
// runs, plus axe's best practices (landmarks, heading order); no rule is switched off. A page that did not render (no h1) fails too, so a blank
// page can never pass as "clean".
import { chromium } from "playwright";
import { createRequire } from "node:module";
import { execSync, spawn } from "node:child_process";
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

const HERE = path.dirname(fileURLToPath(import.meta.url));
const FRONT = path.resolve(HERE, "..");
const AXE = createRequire(import.meta.url).resolve("axe-core/axe.min.js");
const AXE_VERSION = JSON.parse(fs.readFileSync(path.join(path.dirname(AXE), "package.json"), "utf8")).version;
const BASELINE_FILE = path.join(HERE, "axe-baseline.json");
const TAGS = ["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "wcag22aa", "best-practice"];
const GUARDED = new Set(["serious", "critical"]);

// The 15 main pages (the coordinator's list for L5) and the public pages added since (22 Dec 2026): name, path. Ids are ones the demo build holds (sample data, no member data).
export const PAGES = [
  ["home", "/"],
  ["home-compare", "/#compare-hub"],   // task #926: the landing page's own Compare page and plans view
  ["home-plans", "/#pricing"],
  ["company", "/stocks/RELIANCE"],
  // the same report on a day the price rose and with no alert set: the saved sample's last day is a fall and the demo starts with alerts, so the green
  // chip by the price and the "Set alert" button were never audited (22 Dec 2026)
  ["company-up", "/stocks/RELIANCE", { store: { "finlit-alerts-demo-v1": { alerts: [], notices: [], seq: 1, seeded: true, drift: {} } },
    sample: { file: "RELIANCE/summary.json", change: (s) => { s.quote.change = 14.5; s.quote.changePct = 1.21; s.quote.price = 1213; } } }],
  ["screener", "/screener"],
  ["fund", "/funds/112277"],
  ["etf", "/etfs/GOLDBEES"],
  ["glossary-term", "/glossary/loan-spread"],
  ["learn", "/learn"],
  ["news-journal", "/news/journal"],
  ["global-desk", "/world"],
  ["calculators", "/calculators"],
  ["sip-calculator", "/sip-calculator"],
  ["plans", "/plans"],
  ["about", "/about"],
  ["contact", "/contact"],
  ["editorial-policy", "/editorial-policy"],
  ["corrections", "/corrections"],
  ["data-sources", "/data-sources"],
  ["data-stories", "/research/data"],
  ["data-story", "/research/data/debt-free-listed-companies-india-december-2026"],
  ["learning-paths", "/learn/paths"],
  ["path-basics", "/learn/paths/investing-basics"],
  ["path-statements", "/learn/paths/reading-financial-statements"],
  ["path-ratios", "/learn/paths/financial-ratios"],
  ["path-valuation", "/learn/paths/valuation-basics"],
  ["path-funds", "/learn/paths/mutual-funds-basics"],
  ["login", "/login", { api: true }],   // the demo build has no accounts and sends /login to the dashboard: a normal build, /api mocked as a signed-out visitor
];
const THEMES = ["light", "dark"];
const WIDTHS = [[1280, 900], [390, 844]];

const only = process.env.AXE_ONLY || "";
const pages = PAGES.filter(([n]) => !only || n.includes(only));
const servers = [];
async function serve(demo, port) {   // build (demo or normal) and serve it with vite preview; returns its address
  const dir = demo ? "dist-axe" : "dist-axe-api", url = `http://127.0.0.1:${port}`;
  execSync(`npx vite build --outDir ${dir} --logLevel warn`, { cwd: FRONT, stdio: "inherit", env: { ...process.env, VITE_DEMO: demo ? "1" : "" } });
  const srv = spawn("npx", ["vite", "preview", "--outDir", dir, "--port", String(port), "--host", "127.0.0.1", "--strictPort"], { cwd: FRONT, stdio: "ignore" });
  servers.push(srv);
  let up = false;
  for (let i = 0; i < 80 && !up; i++) { try { up = (await fetch(url + "/")).ok; } catch { await new Promise((r) => setTimeout(r, 250)); } }
  if (!up) { console.error("the preview server did not start"); for (const s of servers) s.kill(); process.exit(2); }
  return url;
}
let base = (process.argv[2] || "").replace(/\/$/, ""), apiBase = (process.argv[3] || "").replace(/\/$/, "");
// Local only: a given address must be this machine (the hostname is parsed, so no live or look-alike host can slip through).
const LOCAL_HOSTS = new Set(["localhost", "127.0.0.1", "[::1]"]);
for (const u of [base, apiBase].filter(Boolean)) {
  let host = "";
  try { host = new URL(u).hostname.toLowerCase(); } catch { /* not a URL: refused below */ }
  if (!LOCAL_HOSTS.has(host)) { console.error(`This audit runs against a local build only, never the live site (got ${u}).`); process.exit(2); }
}
if (!base && pages.some((pg) => !pg[2]?.api)) base = await serve(true, 5197);
if (!apiBase && pages.some((pg) => pg[2]?.api)) apiBase = await serve(false, 5196);
const browser = await chromium.launch({ args: ["--disable-dev-shm-usage"] });
const results = [];   // {page, path, theme, width, rendered, h1, violations: [{id, impact, help, url, nodes, targets}]}

async function audit([name, p, opt], theme, [w, h]) {
  const ctx = await browser.newContext({ viewport: { width: w, height: h }, reducedMotion: "reduce" });
  if (opt?.api) await ctx.route("**/api/**", (route) => {   // a signed-out visitor: no session; anything else the page asks is simply not there
    const u = new URL(route.request().url()).pathname;
    return route.fulfill({ status: u.endsWith("/auth/me") ? 401 : 404, contentType: "application/json", body: JSON.stringify({ detail: "Not signed in." }) });
  });
  if (opt?.sample) await ctx.route(`**/demo/${opt.sample.file}`, async (route) => {   // one saved sample answer in another state
    const res = await route.fetch(), body = await res.json();
    opt.sample.change(body);
    return route.fulfill({ response: res, json: body });
  });
  if (opt?.store) await ctx.addInitScript((o) => { for (const [k, v] of Object.entries(o)) try { localStorage.setItem(k, JSON.stringify(v)); } catch { /* storage blocked */ } }, opt.store);
  await ctx.addInitScript((t) => {
    try { localStorage.setItem("finlit-theme", t); sessionStorage.setItem("finlit-splash", "1"); } catch { /* storage blocked */ }
  }, theme);
  const page = await ctx.newPage();
  const errors = [];
  page.on("pageerror", (e) => errors.push(String(e.message || e).slice(0, 200)));
  try {
    await page.goto((opt?.api ? apiBase : base) + p, { waitUntil: "networkidle", timeout: 45000 });
  } catch { /* a long poll keeps the network busy: audit what is there */ }
  await page.waitForTimeout(1200);
  await page.addScriptTag({ path: AXE });
  const r = await page.evaluate(async (tags) => {
    const out = await window.axe.run(document, { runOnly: { type: "tag", values: tags }, resultTypes: ["violations"] });
    const h1 = [...document.querySelectorAll("h1")].map((e) => (e.textContent || "").trim()).filter(Boolean);
    return {
      theme: document.documentElement.getAttribute("data-theme"), h1,
      violations: out.violations.map((v) => ({ id: v.id, impact: v.impact, help: v.help, url: v.helpUrl, nodes: v.nodes.length,
        targets: v.nodes.slice(0, 4).map((n) => ({ target: n.target.join(" "), summary: (n.failureSummary || "").split("\n").slice(1, 2).join(" ").trim().slice(0, 220) })) })),
    };
  }, TAGS);
  await ctx.close();
  return { page: name, path: p, theme, width: w, appliedTheme: r.theme, rendered: r.h1.length > 0, h1: r.h1[0] || "", errors, violations: r.violations };
}

for (const pg of pages) for (const theme of THEMES) for (const size of WIDTHS) {
  const r = await audit(pg, theme, size);
  results.push(r);
  const n = (imp) => r.violations.filter((v) => v.impact === imp).length;
  console.log(`${r.page.padEnd(15)} ${theme.padEnd(5)} ${String(r.width).padStart(4)}  critical ${n("critical")}  serious ${n("serious")}  moderate ${n("moderate")}  minor ${n("minor")}${r.rendered ? "" : "  NOT RENDERED (no h1)"}`);
}
await browser.close();
for (const s of servers) s.kill();

// ---- the guard
let baseline = { pages: {} };   // read in one step (no exists-then-read race); a missing file = no baseline yet
try { baseline = JSON.parse(fs.readFileSync(BASELINE_FILE, "utf8")); } catch (e) { if (e.code !== "ENOENT") throw e; }
const failures = [], fixed = [];
for (const [name] of pages) {
  const runs = results.filter((r) => r.page === name);
  const allowed = new Set(baseline.pages?.[name] || []);
  const seen = new Set();
  for (const r of runs) {
    if (!r.rendered) failures.push(`${name} (${r.theme}, ${r.width} px): the page did not render (no h1)`);
    if (r.appliedTheme !== r.theme) failures.push(`${name} (${r.theme}, ${r.width} px): the ${r.theme} theme was not applied (got ${r.appliedTheme})`);
    for (const v of r.violations) if (GUARDED.has(v.impact)) {
      seen.add(v.id);
      if (!allowed.has(v.id)) failures.push(`${name} (${r.theme}, ${r.width} px): NEW ${v.impact} finding "${v.id}" (${v.help}) on ${v.nodes} element(s), e.g. ${v.targets[0]?.target}`);
    }
  }
  for (const id of allowed) if (!seen.has(id)) fixed.push(`${name}: "${id}" no longer found (remove it from e2e/axe-baseline.json with AXE_BASELINE=1)`);
}

// ---- the dated report, the raw results and the baseline, when asked
const today = new Date().toISOString().slice(0, 10);
if (process.env.AXE_JSON) fs.writeFileSync(process.env.AXE_JSON, JSON.stringify(results, null, 1));   // every finding with its elements, for working on fixes
if (process.env.AXE_REPORT === "1") {
  const file = path.resolve(FRONT, `../docs/launch-readiness/A11Y-AXE-${today}.md`);
  fs.writeFileSync(file, report(today));
  console.log("report written: " + path.relative(path.resolve(FRONT, ".."), file));
}
if (process.env.AXE_BASELINE === "1") {
  const pagesOut = { ...(baseline.pages || {}) };
  for (const [name] of pages) pagesOut[name] = [...new Set(results.filter((r) => r.page === name).flatMap((r) => r.violations.filter((v) => GUARDED.has(v.impact)).map((v) => v.id)))].sort();
  fs.writeFileSync(BASELINE_FILE, JSON.stringify({ note: "Serious and critical axe findings still open per page (task #671). An empty list = a clean page: any serious or critical finding there fails e2e/axe_audit.mjs. Shrink a list when its finding is fixed; never add to it to make a check pass.", axe: AXE_VERSION, measured: today, pages: pagesOut }, null, 2) + "\n");
  console.log("baseline written: e2e/axe-baseline.json");
}

if (fixed.length) { console.log("\nFixed since the baseline (tighten it):"); for (const f of fixed) console.log("  " + f); }
if (failures.length) { console.log("\nFAIL"); for (const f of failures) console.log("  " + f); process.exit(1); }
console.log(`\nPASS: ${results.length} audits, no new serious or critical finding (axe-core ${AXE_VERSION}).`);

function report(day) {
  const imp = ["critical", "serious", "moderate", "minor"];
  const count = (r, i) => r.violations.filter((v) => v.impact === i).length;
  const lines = [];
  lines.push(`# Accessibility audit (axe-core ${AXE_VERSION}), ${day}`, "");
  lines.push("Task #671 (launch pipeline L5). Made by `frontend/e2e/axe_audit.mjs` with `AXE_REPORT=1`, against a local demo build (`VITE_DEMO=1`: no backend, the saved sample answers in `public/demo/`), never the live site. Rules: WCAG 2.0, 2.1 and 2.2 at A and AA, plus axe's best practices; no rule switched off. Each cell is the number of distinct rules failing (critical / serious / moderate / minor); a rule counts once however many elements fail it.", "");
  lines.push("| Page | Address | Light 1280 | Light 390 | Dark 1280 | Dark 390 |", "|---|---|---|---|---|---|");
  for (const [name, p] of pages) {
    const cell = (t, w) => { const r = results.find((x) => x.page === name && x.theme === t && x.width === w); return r ? (r.rendered ? imp.map((i) => count(r, i)).join(" / ") : "not rendered") : "-"; };
    lines.push(`| ${name} | \`${p}\` | ${cell("light", 1280)} | ${cell("light", 390)} | ${cell("dark", 1280)} | ${cell("dark", 390)} |`);
  }
  const total = (i) => results.reduce((s, r) => s + count(r, i), 0);
  lines.push("", `Totals over ${results.length} audits (rule failures, summed over pages and views): critical ${total("critical")}, serious ${total("serious")}, moderate ${total("moderate")}, minor ${total("minor")}.`, "");
  lines.push("## Findings by rule", "", "Each rule with the pages and views where it fails, the largest number of failing elements in one view, and example elements.", "");
  const byRule = new Map();
  for (const r of results) for (const v of r.violations) {
    const e = byRule.get(v.id) || { v, where: new Map(), max: 0, examples: new Map() };
    const k = r.page; e.where.set(k, [...(e.where.get(k) || []), `${r.theme} ${r.width}`]);
    e.max = Math.max(e.max, v.nodes);
    for (const t of v.targets) if (e.examples.size < 5 && !e.examples.has(t.target)) e.examples.set(t.target, `${r.page}: ${t.summary}`);
    byRule.set(v.id, e);
  }
  const order = (a, b) => imp.indexOf(a.v.impact) - imp.indexOf(b.v.impact) || b.where.size - a.where.size;
  for (const e of [...byRule.values()].sort(order)) {
    lines.push(`### \`${e.v.id}\` (${e.v.impact}): ${e.v.help}`, "", `[axe's explanation](${e.v.url}). Up to ${e.max} element(s) in one view.`, "");
    lines.push("- Where: " + [...e.where].map(([pg, vs]) => `${pg} (${vs.length === 4 ? "all 4 views" : vs.join(", ")})`).join("; "));
    for (const [t, s] of e.examples) lines.push(`- \`${t.replace(/`/g, "'").slice(0, 160)}\`: ${s.replace(/\|/g, "/")}`);
    lines.push("");
  }
  const errs = results.filter((r) => r.errors.length);
  if (errs.length) { lines.push("## Script errors seen while auditing", ""); for (const r of errs) lines.push(`- ${r.page} (${r.theme} ${r.width}): ${r.errors[0]}`); lines.push(""); }
  return lines.join("\n");
}
