// DRAWN-ANSWER CHECK (docs/finlit-ai/ANSWER-PRESENTATION.md section 7.1): each answer document is drawn in the real FinLit AI panel at 390 px
// and 1280 px, light and dark, and measured, not read. It fails on:
//   a sideways scroll (any part of the answer wider than the answer), a cut word (an ellipsis, or text clipped by its box),
//   an empty block, a missing verdict (the first block is not the verdict, or no document was drawn), and a figure with no period or source
//   (the document's own check refuses a cell without them; drawn, an answer with figures must show its sources, each a working link, and a chart
//   its source number), chart labels that run into each other, and a web address in the text.
//
//   node --experimental-strip-types e2e/answer_drawn.mjs              start vite here, draw the filled example documents (src/lib/__fixtures__/answerDocs)
//   AD_DOCS=path/to/folder-or-docs.json node --experimental-strip-types e2e/answer_drawn.mjs     draw these documents instead
// Env: AD_BASE=http://127.0.0.1:5183 (a running dev server), AD_OUT=.answer-drawn (report + screenshots), AD_SHOTS=1 (every view, not only
//      failures), AD_SCALE=2 (screenshots at 2x for people; 1 for the check alone), AD_ONLY=results-hdfcbank (some documents, by name),
//      AD_WIDTHS=360,390,1280 (the widths drawn; 390 and 1280 by default).
// Every /api call is answered here (a Gold member; /api/ask streams the document); nothing reaches a server.
import { chromium } from "playwright";
import fs from "node:fs";
import { spawn } from "node:child_process";
import { pathToFileURL } from "node:url";
import { checkDoc, docText, lineText, periodLabel, periodRows } from "../src/lib/answerDoc.ts";

const OUT = process.env.AD_OUT || ".answer-drawn";
const SHOTS = process.env.AD_SHOTS === "1", SCALE = Number(process.env.AD_SCALE || 1);
// the documents: a folder of answer documents (one per .json file, named by the file), or one JSON file {name: doc}; by default the filled examples
// kept beside the contract (src/lib/__fixtures__/answerDocs, from docs/finlit-ai/answer-doc on claude/answer-format)
const DOCS = process.env.AD_DOCS || new URL("../src/lib/__fixtures__/answerDocs", import.meta.url).pathname;
// loaded as JSON modules, never read as file data, and with no check of the path before it is used (a folder is listed; a path that is no folder
// is one JSON file)
const asJson = async (path) => (await import(pathToFileURL(path).href, { with: { type: "json" } })).default;
async function loadDocs(path) {
  let names;
  try { names = fs.readdirSync(path); } catch (e) { if (e && e.code === "ENOTDIR") return asJson(path); throw e; }
  const keep = names.filter((f) => f.endsWith(".json") && !f.startsWith("schema") && !f.startsWith("word-"));
  return Object.fromEntries(await Promise.all(keep.map(async (f) => [f.replace(/\.json$/, ""), await asJson(`${path}/${f}`)])));
}
const docs = await loadDocs(DOCS);
const only = process.env.AD_ONLY ? process.env.AD_ONLY.split(",") : null;
// the widths drawn: a phone and a laptop by default; AD_WIDTHS=360,390,1280 for others
const WIDTHS = (process.env.AD_WIDTHS || "390,1280").split(",").map(Number).filter((w) => w >= 320);
let base = (process.env.AD_BASE || "").replace(/\/$/, ""), server = null;
if (!base) {
  base = "http://127.0.0.1:5183";
  server = spawn("npx", ["vite", "--port", "5183", "--host", "127.0.0.1", "--strictPort"], { stdio: "ignore", detached: true });
  for (let i = 0; i < 120; i++) { try { await fetch(base + "/"); break; } catch { await new Promise((r) => setTimeout(r, 500)); } }
}
const ME = { user: { id: "u1", email: "drawn@example.com", name: "Drawn", role: "investor", plan: "gold", verified: true, mfa: false, mfaOk: false },
  plan: "gold", tier: "gold", csrf: "x", features: [] };
const sse = (ev, data) => `event: ${ev}\ndata: ${JSON.stringify(data)}\n\n`;

fs.mkdirSync(OUT, { recursive: true });
const failures = [], views = [];
const browser = await chromium.launch();
// one browser, one context per width and theme for the whole run (each serves the document being drawn), a fresh page per view: every check kept
const ctxs = new Map();
let current = null;
async function contextFor(width, theme) {
  const key = `${width}-${theme}`;
  if (ctxs.has(key)) return ctxs.get(key);
  const ctx = await browser.newContext({ viewport: { width, height: width < 600 ? 844 : 900 }, deviceScaleFactor: SCALE });
  await ctx.addInitScript((t) => { try { localStorage.setItem("finlit-theme", t); localStorage.setItem("finlit-cookies", "declined"); } catch { /* private mode */ } }, theme);
  await ctx.route("**/api/**", async (route) => {
    const u = new URL(route.request().url());
    if (u.pathname === "/api/ask" && route.request().method() === "POST")
      return route.fulfill({ status: 200, headers: { "content-type": "text/event-stream" },
        body: sse("meta", { limit: 500, used: 1, left: 499 }) + sse("text", { text: docText(current.checked) }) + sse("done", { disclaimer: "", sources: [], doc: current.doc, engine: "card" }) });
    if (u.pathname === "/api/auth/me") return route.fulfill({ status: 200, contentType: "application/json", body: JSON.stringify(ME) });
    return route.fulfill({ status: 404, contentType: "application/json", body: '{"detail":"not in the drawn check"}' });
  });
  ctxs.set(key, ctx);
  return ctx;
}
try {
  for (const [name, entry] of Object.entries(docs)) {
    if (only && !only.includes(name)) continue;
    // an entry is a document, or {question, doc}; a document may also carry the member's question as "question" (shown in the bubble)
    const doc = entry && entry.doc && typeof entry.question === "string" ? entry.doc : entry;
    const asked = entry && typeof entry.question === "string" ? entry.question : null;
    const checked = checkDoc(doc);
    if (!checked.doc) { failures.push({ view: name, why: ["the document fails the contract: " + checked.dropped.join("; ")] }); continue; }
    // a block left out is a failure of every view of the document: the member doesn't see what was asked
    const lost = checked.dropped.map((d) => "left out or cut: " + d);
    // "Auto" draws at most six rows of a table, or eight of a table over time (its rows all periods: the newest eight, the rest under
    // "n earlier years in Detailed"; the coordinator, 27 Dec 2026): a table with more rows not marked `detail` fails by name
    const nameOf = (t, r) => { const x = r.cells[t.columns[0].key]; return !x ? "" : x.cell ? checked.doc.cells[x.cell].display : x.text ? lineText(x.text, checked.doc.cells) : x.blank; };
    // (in the order the tables are drawn on Auto: a table whose every row waits for Detailed isn't)
    const caps = checked.doc.blocks.filter((b) => b.kind === "table" && b.rows.some((r) => !r.detail)).map((t) => periodRows(t.rows.map((r) => nameOf(t, r))).cap);
    checked.doc.blocks.filter((b) => b.kind === "table").forEach((t, k) => { const n = t.rows.filter((r) => !r.detail).length;
      if (n > 6 && caps[k] === 6) lost.push(`a table with ${n} rows not marked detail: "${t.title || ""}"`); });
    // a chart of names (not periods): each name and each value must be drawn (the coordinator's point 6, ranking-made-up)
    const named = checked.doc.blocks.filter((b) => b.kind === "chart" && b.form === "bar" && !b.stacked && !b.x.every(periodLabel)).map((b) => ({ title: b.title, x: b.x }));
    // charts: the true places (`at`), five bars or fewer each with its figure, a line's point count
    const charts = checked.doc.blocks.filter((b) => b.kind === "chart").map((b) => ({ title: b.title, n: b.x.length, at: b.at ?? null, line: b.form === "line", stacked: !!b.stacked,
      years: /(?:19|20)\d\d/.test(b.x[0]) && /(?:19|20)\d\d/.test(b.x[b.x.length - 1]),
      series: b.series.map((s) => ({ name: s.name, held: s.values.filter((v) => v != null).length })) }));
    const links = [...checked.doc.links.keys()];
    // a points block whose points all wait for Detailed is not drawn on Auto: its title must not stand alone
    const laterPoints = checked.doc.blocks.filter((b) => b.kind === "points" && b.items.every((i) => i.detail)).map((b) => b.title);
    current = { doc, checked: checked.doc };
    const question = asked || `Drawn check: ${name}`;
    for (const width of WIDTHS) for (const theme of ["light", "dark"]) {
      const tag = `${name}-${width}-${theme}`;
      const ctx = await contextFor(width, theme);
      const p = await ctx.newPage();
      const errs = [];
      p.on("pageerror", (e) => errs.push(String(e).slice(0, 160)));
      await p.goto(base + "/", { waitUntil: "domcontentloaded", timeout: 60000 });
      await p.locator('button:has-text("AI")').first().waitFor({ timeout: 20000 });
      const gotIt = p.locator('button:has-text("Got it")');
      if (await gotIt.count()) await gotIt.first().click().catch(() => {});
      await p.locator('button:has-text("AI")').first().click();
      const box = p.locator('section[aria-label="FinLit AI assistant"] textarea:visible').first();
      await box.fill(question);
      await box.press("Enter");
      await p.locator(".ans-doc").last().waitFor({ timeout: 15000 }).catch(() => {});
      await p.waitForTimeout(250);
      // every figure of the document's tables (rows Auto shows) must be visible somewhere in the drawn answer
      const figs = [];
      // (a narrow results answer leaves out on Auto the rows its cards already give: those wait in Detailed)
      const carded = new Set(width < 600 && current.checked.type === "results" ? current.checked.blocks.flatMap((b) => (b.kind === "keyfigures" ? b.items.map((i) => i.cell) : [])) : []);
      const inCards = (t, r) => t.columns.slice(1).some((c) => r.cells[c.key]?.cell && carded.has(r.cells[c.key].cell));
      // (and a sector's companies on a phone on Auto: the five largest)
      const capRows = (t, rs) => (width < 600 && current.checked.type === "sector" && periodRows(t.rows.map((r) => nameOf(t, r))).cap === 6 ? rs.slice(0, 5) : rs);
      // (a table whose every row waits for Detailed is not drawn on Auto)
      for (const t of (current.checked.blocks || []).filter((b) => b.kind === "table")) for (const r of capRows(t, t.rows.filter((r) => !r.detail && !inCards(t, r))))
        for (const c of t.columns.slice(1)) { const x = r.cells[c.key]; if (x && x.cell) { const cl = current.checked.cells[x.cell]; figs.push(cl.short || cl.display, cl.display); } }
      const why = await p.evaluate(({ figs, caps, named, charts, links, type, narrowW, laterPoints }) => {
        const out = [];
        const doc = [...document.querySelectorAll(".ans-doc")].pop();
        if (!doc) return ["no document drawn (missing verdict)"];
        const first = doc.querySelector(":scope > .ans-b");
        if (!first || !first.classList.contains("ans-b-verdict") || !first.textContent.trim()) out.push("missing verdict: the first block is not the verdict");
        const dw = doc.getBoundingClientRect();
        if (doc.scrollWidth > doc.clientWidth + 1) out.push(`sideways scroll: the answer is ${doc.scrollWidth}px in ${doc.clientWidth}px`);
        for (const el of doc.querySelectorAll("*")) {
          const r = el.getBoundingClientRect(), cs = getComputedStyle(el);
          if (!r.width || cs.position === "absolute" && r.width <= 1) continue;
          if (r.right > dw.right + 1 || r.left < dw.left - 1) out.push(`sideways scroll: <${el.tagName.toLowerCase()} class="${el.className}"> runs ${Math.round(Math.max(r.right - dw.right, dw.left - r.left))}px past the answer`);
          if (["auto", "scroll"].includes(cs.overflowX) && el.scrollWidth > el.clientWidth + 1) out.push(`sideways scroll inside <${el.tagName.toLowerCase()} class="${el.className}">`);
          if (cs.textOverflow === "ellipsis" && el.scrollWidth > el.clientWidth + 1) out.push(`cut word: "${el.textContent.trim().slice(0, 40)}" is cut by an ellipsis`);
          if (["hidden", "clip"].includes(cs.overflowX) && el.scrollWidth > el.clientWidth + 1 && el.textContent.trim() && !el.closest("svg")) out.push(`cut word: "${el.textContent.trim().slice(0, 40)}" is clipped`);
        }
        if (/\w…|\.\.\.(?!\w)/.test(doc.innerText)) out.push("cut word: an ellipsis in the answer's text");
        if (/https?:\/\/|www\.|finlitventures\.com/i.test(doc.innerText)) out.push("a web address in the answer's text");
        const raw = /.{0,20}[{}].{0,20}/.exec(doc.innerText);                    // any brace at all: a placeholder left unfilled
        if (raw) out.push(`a brace in the drawn text (an unfilled placeholder?): "${raw[0]}"`);
        for (const b of doc.querySelectorAll(":scope > .ans-b")) if (!b.textContent.trim() && !b.querySelector("svg")) out.push(`empty block: ${b.className}`);
        const figures = doc.querySelectorAll(".ans-fig").length;
        const foot = doc.querySelector(".ans-src");
        if (figures && !foot) out.push("a figure with no source: the answer shows no sources");
        for (const li of doc.querySelectorAll(".ans-src li:not(.ans-more)")) if (!li.querySelector("a[href]")) out.push(`a source that is not a link: "${li.textContent.trim().slice(0, 60)}"`);
        for (const c of doc.querySelectorAll(".ans-chart")) {
          if (!c.querySelector("figcaption .ans-cn")) out.push(`a figure with no source: chart "${c.querySelector("figcaption")?.textContent}"`);
          const svg = c.querySelector(".ans-chart-box > svg");
          if (!svg) continue;                                                        // a chart of names lying on its side: HTML, measured with the text
          const box = svg.getBoundingClientRect();
          const labels = [...c.querySelectorAll("svg text")].map((t) => ({ t: t.textContent, r: t.getBoundingClientRect() }));
          for (const l of labels) if (l.r.left < box.left - 1 || l.r.right > box.right + 1) out.push(`cut word: chart label "${l.t}" runs past the chart`);
          for (let i = 0; i < labels.length; i++) for (let j = i + 1; j < labels.length; j++) {
            const a = labels[i].r, b = labels[j].r;
            if (a.left < b.right - 1 && b.left < a.right - 1 && a.top < b.bottom - 1 && b.top < a.bottom - 1) out.push(`chart labels "${labels[i].t}" and "${labels[j].t}" run into each other`);
          }
        }
        // a figure broken across lines ("₹1,00,696" / "crore")
        // no two pieces of visible text overlap: every text node's line boxes and every chart label, pairwise; more than 1 px both ways fails,
        // naming both texts (the coordinator's point 19: four figures drawn on top of each other must go red)
        const pieces = [];
        const tw = document.createTreeWalker(doc, NodeFilter.SHOW_TEXT);
        for (let n = tw.nextNode(); n; n = tw.nextNode()) {
          const el = n.parentElement;
          if (!el || !n.textContent.trim() || el.closest(".ans-sr, svg")) continue;
          const cs = getComputedStyle(el);
          if (cs.visibility === "hidden" || cs.display === "none") continue;
          const r = document.createRange(); r.selectNodeContents(n);
          for (const x of r.getClientRects()) if (x.width > 1 && x.height > 1) pieces.push({ t: n.textContent.trim().slice(0, 30), x, n });
        }
        for (const t of doc.querySelectorAll("svg text")) { const x = t.getBoundingClientRect(); if (x.width > 1 && t.textContent.trim()) pieces.push({ t: t.textContent.trim().slice(0, 30), x, n: t }); }
        for (let i = 0; i < pieces.length; i++) for (let j = i + 1; j < pieces.length; j++) {
          const a = pieces[i], c = pieces[j];
          if (a.n === c.n || a.n.contains?.(c.n) || c.n.contains?.(a.n)) continue;
          const ox = Math.min(a.x.right, c.x.right) - Math.max(a.x.left, c.x.left), oy = Math.min(a.x.bottom, c.x.bottom) - Math.max(a.x.top, c.x.top);
          if (ox > 1 && oy > 1) out.push(`texts overlap: "${a.t}" and "${c.t}"`);
        }
        // a chart's value never runs into a bar other than its own ("4,86,326" over FY22's bar)
        for (const v of doc.querySelectorAll("svg text.ans-v")) {
          const vx = v.getBoundingClientRect(), own = v.closest("g")?.querySelector("rect");
          for (const bar of v.closest("svg").querySelectorAll("rect")) {
            if (bar === own) continue;
            const bx = bar.getBoundingClientRect();
            const ox = Math.min(vx.right, bx.right) - Math.max(vx.left, bx.left), oy = Math.min(vx.bottom, bx.bottom) - Math.max(vx.top, bx.top);
            if (ox > 1 && oy > 1) { out.push(`a chart value runs into another bar: "${v.textContent}"`); break; }
          }
        }
        // no single word split across two lines anywhere in the answer ("percenta" / "ge points")
        const walker = document.createTreeWalker(doc, NodeFilter.SHOW_TEXT);
        for (let n = walker.nextNode(); n; n = walker.nextNode()) {
          const el = n.parentElement;
          if (!el || el.closest("svg, .ans-sr") || getComputedStyle(el).display === "none") continue;
          for (const m of n.textContent.matchAll(/[^\s\u00a0]+/g)) {
            if (m[0].length < 2) continue;
            const r = document.createRange(); r.setStart(n, m.index); r.setEnd(n, m.index + m[0].length);
            const rects = [...r.getClientRects()].filter((x) => x.width > 0);
            if (rects.length > 1 && Math.abs(rects[0].top - rects[rects.length - 1].top) > 4 && !/[-\u2011–—/]/.test(m[0])) out.push(`cut word: "${m[0]}" splits across two lines`);
          }
        }
        // (a figure of words, "loss wider by ₹434 crore", may wrap between its words; a bare figure, "₹11,884 crore" or "+6.2%", never)
        for (const f of doc.querySelectorAll(".ans-fig")) {
          const t = f.textContent.replace(/\s+/g, " ").trim();
          if (/^[−+-]?₹?[\d,.]+ ?(crore|Cr|lakh|%|pp|×)?$/.test(t) && f.getClientRects().length > 1 && !f.querySelector(".ans-dernote")) out.push(`cut word: figure "${t}" wraps`);
        }
        // nothing under 14 px but the small source numbers (the coordinator's point 9) and table headings (12 px semibold everywhere, task #542)
        for (const el of doc.querySelectorAll("*")) {
          if (el.closest(".ans-cn, .ans-n, .ans-sr, thead, .ans-lab") || !el.childNodes.length || ![...el.childNodes].some((c) => c.nodeType === 3 && c.textContent.trim())) continue;
          const fs = parseFloat(getComputedStyle(el).fontSize);
          if (fs < 13.9 && getComputedStyle(el).display !== "none" && el.getBoundingClientRect().width) out.push(`text under 14 px (${fs}px): "${el.textContent.trim().slice(0, 30)}"`);
        }
        // the answer takes the panel's whole width (12 px sides); only the question is a bubble (point 2)
        const panel = doc.closest('section[aria-label="FinLit AI assistant"]'), bub = doc.closest(".bub");
        if (panel && bub && !panel.classList.contains("full") && panel.getBoundingClientRect().width < 600 && bub.getBoundingClientRect().width < panel.getBoundingClientRect().width - 30)
          out.push(`the answer uses ${Math.round(bub.getBoundingClientRect().width)} of ${Math.round(panel.getBoundingClientRect().width)} px`);
        // on Auto no table shows more than six rows (eight periods of a table over time)
        [...doc.querySelectorAll(".ans-tblw")].forEach((w, k) => { for (const t of w.querySelectorAll(":scope > table")) {
          if (getComputedStyle(t).display === "none") continue;
          const trs = [...t.querySelectorAll("tbody > tr")];
          const n = trs.some((r) => r.matches(".ans-nrow")) ? trs.filter((r) => r.matches(".ans-nrow")).length : trs.filter((r) => !r.matches(".ans-grp, .ans-mrow, .ans-mrow2")).length;
          if (n > (caps[k] ?? 6)) out.push(`a table shows ${n} rows on Auto: "${w.querySelector("figcaption")?.textContent || ""}"`);
        } });
        // every value of a table has a visible label for its column: a head standing directly above it, its own small label, or the row's line
        // naming it ("Sep 2025: 42,344"); in a pair line the line's head names the figure (the coordinator's point (b), 27 Dec 2026)
        const shown = (e) => { const r = e.getBoundingClientRect(), cs = getComputedStyle(e); return r.width > 0 && r.height > 0 && cs.visibility !== "hidden" && !e.closest(".ans-sr"); };
        for (const w of doc.querySelectorAll(".ans-tblw")) for (const t of w.querySelectorAll(":scope > table")) {
          if (getComputedStyle(t).display === "none") continue;
          // the head of the value's own column: shown, above it, and as wide as its column (a short head floating over a stacked, full-width
          // value is no head of it: "ROE ROCE" once over a list of paragraphs says nothing about which is which)
          const headRow = [...(t.querySelector("thead tr")?.children ?? [])];
          const cap = w.querySelector("figcaption")?.textContent || "";
          for (const td of t.querySelectorAll("tbody td")) {
            if (!shown(td) || !td.textContent.trim() || td.closest(".ans-mrow, .ans-mrow2")) continue;
            const r = td.getBoundingClientRect(), lab = td.querySelector(".ans-lab");
            if (lab && shown(lab)) continue;
            if (td.closest("tr.ans-pair") && td === td.parentElement.querySelector("td")) continue;
            const h = headRow[td.cellIndex], hr = h && shown(h) ? h.getBoundingClientRect() : null;
            if (hr && hr.bottom <= r.top + 1 && Math.min(hr.right, r.right) - Math.max(hr.left, r.left) >= r.width * 0.5) continue;
            out.push(`a table value with no label for its column: "${td.textContent.trim().slice(0, 40)}" in "${cap.slice(0, 40)}"`);
          }
          for (const u of t.querySelectorAll(".ans-mrow .ans-under, .ans-mrow2 .ans-under")) {
            if (!shown(u) || u.matches(".ans-opt, .ans-drop") && /^[^:]{2,90}: /.test(u.textContent)) continue;
            // an explanation under its row needs no label: its quieter colour says what it is (the coordinator's point 2, 27 Dec 2026)
            if (u.matches(".ans-expl")) { const l = u.querySelector(".ans-lab"); if (l && shown(l)) out.push(`an explanation under a row is labelled: "${u.textContent.trim().slice(0, 40)}"`); continue; }
            const lab = u.querySelector(".ans-lab");
            if (!lab || !shown(lab)) out.push(`a table value with no label for its column: "${u.textContent.trim().slice(0, 40)}" in "${cap.slice(0, 40)}"`);
          }
          // a figure and its own change on one line (point 1): "Foreign investors  39.40%  −8.99"
          for (const tr of t.querySelectorAll("tr.ans-pair")) {
            const f = [...tr.querySelectorAll("td .ans-fig")].filter(shown).map((x) => x.getBoundingClientRect());
            if (f.length === 2 && Math.abs(f[0].top - f[1].top) > 4) out.push(`a figure and its change on different lines: "${tr.textContent.trim().slice(0, 40)}"`);
          }
          // a row's name one word to a line ("Net / interest / income") while its figures are short (point 4)
          if (!t.matches(".ans-measures, .ans-pairs")) for (const th of t.querySelectorAll("tbody th[scope=row]")) {
            if (!shown(th)) continue;
            const g = document.createRange(); g.selectNodeContents(th);
            const tops = new Set([...g.getClientRects()].filter((x) => x.width > 1).map((x) => Math.round(x.top)));
            const words = th.textContent.trim().split(/\s+/).length;
            if (tops.size >= 3 && tops.size >= words) out.push(`a row name one word to a line: "${th.textContent.trim()}"`);
          }
          // the first column's head stands over its rows: its text starts where theirs does (the coordinator's point (c))
          const h0 = t.querySelector("thead th:first-child"), r0 = t.querySelector("tbody tr:not(.ans-grp):not(.ans-mrow) > th");
          if (!t.matches(".ans-measures, .ans-pairs") && h0 && r0 && shown(h0) && shown(r0) && h0.textContent.trim()) {
            const left = (e) => { const g = document.createRange(); g.selectNodeContents(e); return g.getClientRects()[0]?.left ?? e.getBoundingClientRect().left; };
            if (Math.abs(left(h0) - left(r0)) > 2) out.push(`the first column's head is not over its rows: "${h0.textContent.trim()}" starts ${Math.round(left(h0) - left(r0))}px from them`);
          }
        }
        // a source badge never wraps to a line of its own: the first stays joined to the last word before it (point 3)
        for (const c of doc.querySelectorAll(".ans-cite")) {
          const b0 = c.querySelector(".ans-cn"); if (!b0 || !shown(b0)) continue;
          const host = c.parentElement, g = document.createRange();
          g.setStart(host, 0); g.setEndBefore(c);
          const rs = [...g.getClientRects()].filter((x) => x.width > 1 && x.height > 4);
          if (!rs.length) continue;
          const last = rs.reduce((a, x) => (x.bottom > a.bottom || (x.bottom === a.bottom && x.right > a.right) ? x : a));
          const br = b0.getBoundingClientRect();
          if (br.top >= last.bottom - 2) out.push(`a source badge on a line of its own: after "${host.textContent.replace(/\s+/g, " ").trim().slice(0, 40)}"`);
        }
        for (const t of laterPoints) if ([...doc.querySelectorAll(".ans-points .ans-h")].some((h) => h.textContent.startsWith(t))) out.push(`a points block of Detailed-only points drawn on Auto: "${t}"`);
        // the coordinator's points of 27 Dec 2026 (07:09), each a rule:
        // results on a phone: why comes first, the table after what went well and what didn't (or after the bars, or the cards)
        if (narrowW && type === "results") {
          const kinds = [...doc.querySelectorAll(":scope > .ans-b")].map((b) => b.className.replace(/^ans-b ans-b-/, ""));
          const t = kinds.indexOf("table"), why2 = Math.max(kinds.indexOf("twosides"), kinds.indexOf("bridge"), kinds.indexOf("keyfigures"));
          if (t >= 0 && why2 > t) out.push("results on a phone: the table stands before the reasons");
        }
        // one box, one form: every point of a two-sided block opens bold, or none does
        for (const w of doc.querySelectorAll(".ans-twow")) {
          const lis = [...w.querySelectorAll(".ans-side li")].filter(shown), bold = lis.filter((li) => li.firstElementChild?.tagName === "B" && li.textContent.trim().startsWith(li.firstElementChild.textContent.trim()));
          if (bold.length && bold.length < lis.length) out.push(`a two-sided box mixes forms: ${bold.length} of ${lis.length} points open bold`);
        }
        doc.querySelectorAll(".ans-chart").forEach((c) => {
          const cap = c.querySelector("figcaption")?.textContent || "", ch = charts.find((x) => cap.startsWith(x.title));
          if (!ch) return;
          // every series and every value the document holds is drawn: a bar, a point or a lying bar for each, and each series named where there
          // are two or more (the coordinator, 27 Dec 2026: a second series drawn nowhere)
          {
            const box0 = c.querySelector(".ans-chart-box");
            const marks = ch.series.map((s, si) => ch.line ? box0.querySelectorAll(`svg g.ans-line.s${si} circle`).length
              : ch.stacked ? box0.querySelectorAll(`svg g.ans-stack g.ans-bar.s${si} rect`).length
              : box0.querySelectorAll(`svg g.ans-bar.s${si} rect, .ans-hb.s${si}`).length
                + (si === 0 ? box0.querySelectorAll(`svg g.ans-bar:not(.s0):not(.s1):not(.s2) rect, .ans-hb:not(.s0):not(.s1):not(.s2)`).length : 0));
            ch.series.forEach((s, si) => { if (marks[si] < s.held) out.push(`a chart draws ${marks[si]} of ${s.held} values of "${s.name}": "${ch.title}"`); });
            // (named in the drawing itself: a legend, a line's end, a bar's label; the title doesn't count)
            if (ch.series.length > 1) { const txt = [...c.querySelectorAll(".ans-chart-box, .ans-legend, .ans-ends")].map((e) => e.textContent).join(" ").replace(/\s+/g, " ");
              for (const s of ch.series) if (!txt.includes(s.name)) out.push(`a chart's series not named: "${s.name}" in "${ch.title}"`); }
          }
          // "60.4 times", never "×"
          if (/×/.test(c.innerText)) out.push(`a chart writes "×": "${ch.title}"`);
          const svg = c.querySelector(".ans-chart-box > svg");
          if (!svg) return;
          // a time axis keeps its year at both ends ("24 Dec 2021" … "24 Dec 2026", never "24 Dec" … "24 Dec")
          if (ch.years) { const xs = [...svg.querySelectorAll("text.ans-x")].map((t) => t.textContent);
            if (xs.length && (!/(?:19|20)\d\d/.test(xs[0]) || !/(?:19|20)\d\d/.test(xs[xs.length - 1]))) out.push(`a time axis without its year at an end: "${xs[0]}" … "${xs[xs.length - 1]}"`);
            // one form on the axis: every mark with its year, or none ("Sep 25" between "Dec 2024" and "Sep 2026" is two forms)
            if (xs.some((x) => /(?:19|20)\d\d/.test(x)) && xs.some((x) => !/(?:19|20)\d\d/.test(x))) out.push(`a time axis in two forms: ${xs.map((x) => `"${x}"`).join(", ")}`); }
          const box = svg.getBoundingClientRect();
          if (ch.line) {
            // a phone's line takes the width: no values standing in the plot's left or right margin
            if (narrowW && [...svg.querySelectorAll("text.ans-end")].some((t) => { const r = t.getBoundingClientRect(); return r.right > box.right - 40 || r.left < box.left + 40; }))
              out.push(`a phone line chart keeps its end values beside the plot: "${ch.title}"`);
            // no dots on a line of more than 24 points but its last
            if (ch.n > 24) { const dots = [...svg.querySelectorAll("circle")].filter((d) => getComputedStyle(d).fillOpacity !== "0" && getComputedStyle(d).fill !== "transparent" && getComputedStyle(d).fill !== "rgba(0, 0, 0, 0)");
              if (dots.length > (svg.querySelectorAll(".ans-line").length || 1)) out.push(`a line of ${ch.n} points draws ${dots.length} dots: "${ch.title}"`); }
            return;
          }
          const bars = [...svg.querySelectorAll("g.ans-bar rect, g.ans-stack > g:first-child rect")].map((r) => { const x = r.getBoundingClientRect(); return x.left + x.width / 2; });
          // bars at their true places on the time axis
          if (ch.at && bars.length === ch.n) {
            const span = bars[bars.length - 1] - bars[0], tot = ch.at[ch.at.length - 1] - ch.at[0];
            if (ch.at.some((a, i) => Math.abs(bars[0] + ((a - ch.at[0]) / tot) * span - bars[i]) > 3)) out.push(`bars not at their true places: "${ch.title}"`);
          }
          // five bars or fewer: each with its figure
          if (ch.n <= 5 && !ch.stacked && svg.querySelectorAll("text.ans-v").length < bars.length) out.push(`a bar with no figure (five bars or fewer): "${ch.title}"`);
        });
        // a short figure is never broken: not after its sign, not inside "loss of 1,851"
        for (const f of doc.querySelectorAll(".ans-fig")) {
          const t = (f.querySelector(".pp-long") && getComputedStyle(f.querySelector(".pp-long")).display === "none" ? f.querySelector(".pp-short").textContent : f.textContent).replace(/\s+/g, " ").trim();
          if (!shown(f) || f.querySelector(".ans-dernote") || t.length > 18) continue;
          const g = document.createRange(); g.selectNodeContents(f);
          const tops = new Set([...g.getClientRects()].filter((x) => x.width > 1).map((x) => Math.round(x.top)));
          if (tops.size > 1) out.push(`a figure broken across lines: "${t}"`);
        }
        // a group heading over a single shown row
        for (const t of doc.querySelectorAll(".ans-tblw > table")) {
          if (getComputedStyle(t).display === "none") continue;
          const trs = [...t.querySelectorAll("tbody > tr")];
          const nrows = trs.some((r) => r.matches(".ans-nrow"));
          trs.forEach((tr, k) => { if (!tr.matches(".ans-grp")) return; let n = 0; for (let j = k + 1; j < trs.length && !trs[j].matches(".ans-grp"); j++) if (nrows ? trs[j].matches(".ans-nrow") : !trs[j].matches(".ans-mrow, .ans-mrow2")) n++;
            if (n < 2) out.push(`a group heading over a single row: "${tr.textContent.trim()}"`); });
        }
        // a company the document links is a link where its name is drawn in a table ("Data Patterns (India)" too)
        for (const name of links) for (const cell of doc.querySelectorAll(".ans-tbl tbody :is(th, td)")) {
          if (!shown(cell) || !cell.textContent.includes(name) || [...cell.querySelectorAll("a")].some((a) => a.textContent.trim() === name)) continue;
          out.push(`a linked company drawn without its link: "${name}"`); break;
        }
        // a date in a table never breaks ("24 Dec" / "2026")
        for (const cell of doc.querySelectorAll(".ans-tbl tbody :is(th, td)")) {
          if (!shown(cell)) continue;
          const tw3 = document.createTreeWalker(cell, NodeFilter.SHOW_TEXT);
          for (let nd = tw3.nextNode(); nd; nd = tw3.nextNode()) for (const m of nd.textContent.matchAll(/\b\d{1,2}[ \u00a0][A-Z][a-z]{2}[ \u00a0](?:19|20)\d{2}\b/g)) {
            const g = document.createRange(); g.setStart(nd, m.index); g.setEnd(nd, m.index + m[0].length);
            if (new Set([...g.getClientRects()].filter((x) => x.width > 1).map((x) => Math.round(x.top))).size > 1) out.push(`a date broken across lines: "${m[0]}"`);
          }
        }
        // a words table on a phone: each value's column name run in, on the value's own line, not a line of its own above it
        if (narrowW) for (const td of doc.querySelectorAll(".ans-tbl.txt td")) {
          const lab = td.querySelector(":scope > .ans-lab"); if (!lab || !shown(lab)) continue;
          const after = [...td.childNodes].find((n) => n !== lab && n.textContent.trim());
          if (!after) continue;
          const g = document.createRange(); g.selectNodeContents(after);
          const first = [...g.getClientRects()].find((x) => x.width > 1);
          if (first && first.top >= lab.getBoundingClientRect().bottom - 2) out.push(`a words table's column name on a line of its own: "${lab.textContent}"`);
        }
        // the coordinator's points of 27 Dec 2026 (08:46):
        // "pts" is no word a beginner knows: never drawn
        for (const f of doc.querySelectorAll(".ans-fig")) if (shown(f) && /\bpts\b/.test(f.innerText)) out.push(`"pts" drawn: "${f.innerText.trim()}"`);
        // a period every card shares is said once above them, not in every card's name
        for (const ul of doc.querySelectorAll(".ans-tiles")) {
          const ends = [...ul.querySelectorAll(".ans-tile-name")].map((n) => /,\s*([^,]{3,40})$/.exec(n.textContent.trim())?.[1]);
          if (ends.length >= 2 && ends.every((e) => e && e === ends[0])) out.push(`every card repeats its period: "${ends[0]}"`);
        }
        // a chart of names with values either side of zero: a gain carries its "+"
        for (const v of doc.querySelectorAll(".ans-hbars")) { const vs = [...v.querySelectorAll(".ans-hb-v")].map((x) => x.textContent.trim());
          if (vs.some((t) => /^[−-]/.test(t)) && vs.some((t) => /^₹?\d/.test(t))) out.push(`a gain without its "+" beside falls: "${vs.find((t) => /^₹?\d/.test(t))}"`); }
        // a phone: line one, then the cards, then the rest (an overview's points after its cards too)
        if (narrowW) { const kinds = [...doc.querySelectorAll(":scope > .ans-b")].map((b) => b.className.replace(/^ans-b ans-b-/, ""));
          const k = kinds.indexOf("keyfigures"); if (k > 0 && kinds.slice(0, k).some((x) => !["verdict", "scope", "nothold"].includes(x))) out.push(`a phone draws ${kinds.slice(0, k).filter((x) => !["verdict", "scope", "nothold"].includes(x)).join(", ")} before the cards`); }
        // two boxes side by side: each as tall as its own text (no blank half under one point beside three)
        if (!narrowW) for (const two of doc.querySelectorAll(".ans-two")) for (const side of two.querySelectorAll(":scope > .ans-side")) {
          const last = [...side.children].pop(); if (!last) continue;
          const gap = side.getBoundingClientRect().bottom - last.getBoundingClientRect().bottom;
          if (gap > 40) out.push(`a two-sided box padded ${Math.round(gap)}px under its text`);
        }
        // a chart of names: every name and its value drawn
        doc.querySelectorAll(".ans-chart").forEach((c) => {
          const want = named.find((x) => (c.querySelector("figcaption")?.textContent || "").startsWith(x.title));
          if (!want) return;
          const texts = [...c.querySelectorAll(".ans-chart-box svg text, .ans-hb-name, .ans-hbg-name, .ans-hb-v")].filter(shown).map((e) => e.textContent.replace(/\s+/g, " ").trim());
          for (const x of want.x) if (!texts.includes(x)) out.push(`a bar with no name: "${x}" in "${want.title}"`);
          const values = c.querySelectorAll(".ans-chart-box svg text.ans-v, .ans-hb-v");
          if ([...values].filter(shown).length < want.x.length) out.push(`a bar with no value in "${want.title}"`);
        });
        // one table block, one table: the phone's label-above drawing replaces the table, never stands beside it
        for (const w of doc.querySelectorAll(".ans-tblw")) { const shown = [...w.querySelectorAll(":scope > table")].filter((t) => getComputedStyle(t).display !== "none"); if (shown.length !== 1) out.push(`a table block shows ${shown.length} tables: "${w.querySelector("figcaption")?.textContent || ""}"`); }
        // two cells' words never run together ("last 12 monthsThe share price…"): words columns under a row each on a line of their own
        for (const td of doc.querySelectorAll(".ans-mrow td, .ans-mrow2 td")) {
          const parts = [...td.querySelectorAll(":scope > .ans-under")].filter((x) => getComputedStyle(x).display !== "none" && x.getBoundingClientRect().height);
          for (let k = 1; k < parts.length; k++) if (parts[k].getBoundingClientRect().top < parts[k - 1].getBoundingClientRect().bottom - 1) out.push(`two cells' words run together: "${td.textContent.trim().slice(0, 50)}"`);
        }
        // a table of figures stays a table at every width: its figures beside the row's name, never stacked under it
        for (const tr of doc.querySelectorAll(".ans-tbl:not(.txt) tbody tr:not(.ans-mrow)")) {
          const name = tr.querySelector("th")?.getBoundingClientRect();
          for (const td of tr.querySelectorAll("td.n")) { const r = td.getBoundingClientRect(); if (r.width && name && r.top >= name.bottom - 1) out.push(`a table figure dropped under its row name: "${td.textContent.trim()}"`); }
        }
        // a figure of the document's tables that no visible element shows
        const seen = [...doc.querySelectorAll(".ans-fig")].filter((f) => { const r = f.getBoundingClientRect(); return r.width > 0 && r.height > 0; })
          .map((f) => (f.querySelector(".pp-long")?.textContent ?? f.textContent).replace(/\s+/g, " ").trim());   // "pts" on a phone is the same figure
        const norm = (t) => t.replace(/\s+/g, " ").trim();
        for (let k = 0; k < figs.length; k += 2) if (!seen.some((v) => v === norm(figs[k]) || v === norm(figs[k + 1]))) out.push(`a table figure not drawn: "${figs[k + 1]}"`);
        return [...new Set(out)];
      }, { figs, caps, named, charts, links, type: current.checked.type, narrowW: width < 600, laterPoints });
      // the question bubble's save star stands beside the question's last word, never alone on a line
      const starAlone = await p.evaluate(() => { const bub = [...document.querySelectorAll(".bub.me")].pop(), star = bub?.querySelector(".aif-save"); if (!bub || !star) return false;
        const tw = document.createTreeWalker(bub, NodeFilter.SHOW_TEXT); let last = null; for (let n = tw.nextNode(); n; n = tw.nextNode()) if (n.textContent.trim() && !star.contains(n)) last = n;
        if (!last) return false; const g = document.createRange(); g.selectNodeContents(last); const rs = [...g.getClientRects()].filter((x) => x.width > 1); if (!rs.length) return false;
        return star.getBoundingClientRect().top >= rs[rs.length - 1].bottom - 2; });
      if (starAlone) why.push("the question's save star on a line of its own");
      if (errs.length) why.push(...errs.map((e) => "page error: " + e));
      why.push(...lost);
      // every follow-up of the document is drawn as a chip (a request, "Explain … as a beginner.", as much as a question)
      const want = (doc.blocks || []).filter((b) => b.kind === "followups").flatMap((b) => (b.items || []).map((i) => String(i.text || "").replace(/\s+/g, " ").trim()));
      if (want.length) {
        const chips = await p.evaluate(() => [...document.querySelectorAll('section[aria-label="FinLit AI assistant"] button')].map((x) => x.textContent.replace(/\s+/g, " ").trim()));
        for (const q of want.slice(0, 3)) if (!chips.some((c) => c.includes(q.replace(/\{[^}]+\}/g, "").slice(0, 40)))) why.push(`a follow-up left out: "${q.slice(0, 60)}"`);
      }
      // the whole answer, tall: free the panel's height and shoot the answer bubble (the launch note, which comes up late, put away first)
      if (why.length || SHOTS) {
        const later = p.locator('button:has-text("Got it")');
        if (await later.count()) await later.first().click().catch(() => {});
        await p.evaluate(() => { const s = document.querySelector('section[aria-label="FinLit AI assistant"]'); if (!s) return;
          const free = (e) => { e.style.maxHeight = "none"; e.style.height = "auto"; e.style.overflowY = "visible"; };
          free(s); s.style.position = "absolute"; s.style.top = "0"; s.style.bottom = "auto";
          s.querySelectorAll("*").forEach((e) => { if (e.scrollHeight > e.clientHeight + 4 && getComputedStyle(e).overflowY !== "visible") free(e); }); });
        await p.waitForTimeout(200);
        await p.evaluate(() => { const s = document.querySelector('section[aria-label="FinLit AI assistant"]'); s?.querySelectorAll("*").forEach((e) => { if (e.scrollHeight > e.clientHeight + 4 && getComputedStyle(e).overflowY !== "visible") { e.style.maxHeight = "none"; e.style.height = "auto"; e.style.overflowY = "visible"; } }); });
        await p.mouse.move(0, 0);
        const tall = await p.evaluate(() => document.querySelector('section[aria-label="FinLit AI assistant"]')?.scrollHeight || 900);
        await p.setViewportSize({ width, height: Math.min(9000, Math.max(width < 600 ? 844 : 900, tall + 40)) });
        await p.waitForTimeout(400);
        await p.locator('section[aria-label="FinLit AI assistant"]').first().screenshot({ path: `${OUT}/${tag}.png` });
      }
      views.push({ view: tag, ok: !why.length });
      if (why.length) failures.push({ view: tag, why: [...new Set(why)].slice(0, 12) });
      await p.close();
    }
  }
} finally {
  await browser.close();
  if (server) try { process.kill(-server.pid); } catch { /* already gone */ }
}
fs.writeFileSync(`${OUT}/report.json`, JSON.stringify({ views, failures }, null, 1));
console.log(`${views.filter((v) => v.ok).length} of ${views.length} views pass` + (failures.length ? `; failures:\n${failures.map((f) => `  ${f.view}: ${f.why.join(" | ")}`).join("\n")}` : ""));
process.exit(failures.length ? 1 : 0);
