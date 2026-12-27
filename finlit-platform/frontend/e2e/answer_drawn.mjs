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
//      failures), AD_SCALE=2 (screenshots at 2x for people; 1 for the check alone), AD_ONLY=results-hdfcbank (some documents, by name).
// Every /api call is answered here (a Gold member; /api/ask streams the document); nothing reaches a server.
import { chromium } from "playwright";
import fs from "node:fs";
import { spawn } from "node:child_process";
import { checkDoc, docText } from "../src/lib/answerDoc.ts";

const OUT = process.env.AD_OUT || ".answer-drawn";
const SHOTS = process.env.AD_SHOTS === "1", SCALE = Number(process.env.AD_SCALE || 1);
// the documents: a folder of answer documents (one per .json file, named by the file), or one JSON file {name: doc}; by default the filled examples
// kept beside the contract (src/lib/__fixtures__/answerDocs, from docs/finlit-ai/answer-doc on claude/answer-format)
const DOCS = process.env.AD_DOCS || new URL("../src/lib/__fixtures__/answerDocs", import.meta.url).pathname;
const docs = fs.statSync(DOCS).isDirectory()
  ? Object.fromEntries(fs.readdirSync(DOCS).filter((f) => f.endsWith(".json") && !f.startsWith("schema") && !f.startsWith("word-")).map((f) => [f.replace(/\.json$/, ""), JSON.parse(fs.readFileSync(`${DOCS}/${f}`, "utf8"))]))
  : JSON.parse(fs.readFileSync(DOCS, "utf8"));
const only = process.env.AD_ONLY ? process.env.AD_ONLY.split(",") : null;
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
try {
  for (const [name, doc] of Object.entries(docs)) {
    if (only && !only.includes(name)) continue;
    const checked = checkDoc(doc);
    if (!checked.doc) { failures.push({ view: name, why: ["the document fails the contract: " + checked.dropped.join("; ")] }); continue; }
    if (checked.dropped.length) failures.push({ view: name, why: checked.dropped.map((d) => "block left out: " + d) });
    const question = `Drawn check: ${name}`;
    for (const width of [390, 1280]) for (const theme of ["light", "dark"]) {
      const tag = `${name}-${width}-${theme}`;
      const ctx = await browser.newContext({ viewport: { width, height: width < 600 ? 844 : 900 }, deviceScaleFactor: SCALE });
      await ctx.addInitScript((t) => { try { localStorage.setItem("finlit-theme", t); localStorage.setItem("finlit-cookies", "declined"); } catch { /* private mode */ } }, theme);
      await ctx.route("**/api/**", async (route) => {
        const u = new URL(route.request().url());
        if (u.pathname === "/api/ask" && route.request().method() === "POST")
          return route.fulfill({ status: 200, headers: { "content-type": "text/event-stream" },
            body: sse("meta", { limit: 500, used: 1, left: 499 }) + sse("text", { text: docText(checked.doc) }) + sse("done", { disclaimer: "", sources: [], doc, engine: "card" }) });
        if (u.pathname === "/api/auth/me") return route.fulfill({ status: 200, contentType: "application/json", body: JSON.stringify(ME) });
        return route.fulfill({ status: 404, contentType: "application/json", body: '{"detail":"not in the drawn check"}' });
      });
      const p = await ctx.newPage();
      const errs = [];
      p.on("pageerror", (e) => errs.push(String(e).slice(0, 160)));
      await p.goto(base + "/", { waitUntil: "domcontentloaded", timeout: 60000 });
      await p.waitForTimeout(2000);
      const gotIt = p.locator('button:has-text("Got it")');
      if (await gotIt.count()) await gotIt.first().click().catch(() => {});
      await p.locator('button:has-text("AI")').first().click();
      const box = p.locator('section[aria-label="FinLit AI assistant"] textarea:visible').first();
      await box.fill(question);
      await box.press("Enter");
      await p.locator(".ans-doc").last().waitFor({ timeout: 15000 }).catch(() => {});
      await p.waitForTimeout(600);
      const why = await p.evaluate(() => {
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
        for (const li of doc.querySelectorAll(".ans-src li")) if (!li.querySelector("a[href]")) out.push(`a source that is not a link: "${li.textContent.trim().slice(0, 60)}"`);
        for (const c of doc.querySelectorAll(".ans-chart")) {
          if (!c.querySelector(".ans-cap .ans-cn")) out.push(`a figure with no source: chart "${c.querySelector("figcaption")?.textContent}"`);
          const box = c.querySelector("svg").getBoundingClientRect();
          const labels = [...c.querySelectorAll("svg text")].map((t) => ({ t: t.textContent, r: t.getBoundingClientRect() }));
          for (const l of labels) if (l.r.left < box.left - 1 || l.r.right > box.right + 1) out.push(`cut word: chart label "${l.t}" runs past the chart`);
          for (let i = 0; i < labels.length; i++) for (let j = i + 1; j < labels.length; j++) {
            const a = labels[i].r, b = labels[j].r;
            if (a.left < b.right - 1 && b.left < a.right - 1 && a.top < b.bottom - 1 && b.top < a.bottom - 1) out.push(`chart labels "${labels[i].t}" and "${labels[j].t}" run into each other`);
          }
        }
        // a figure broken across lines ("₹1,00,696" / "crore")
        // (a figure of words, "loss wider by ₹434 crore", may wrap between its words; a bare figure, "₹11,884 crore" or "+6.2%", never)
        for (const f of doc.querySelectorAll(".ans-fig")) {
          const t = f.textContent.replace(/\s+/g, " ").trim();
          if (/^[−+-]?₹?[\d,.]+ ?(crore|Cr|lakh|%|pp|×)?$/.test(t) && f.getClientRects().length > 1 && !f.querySelector(".ans-dernote")) out.push(`cut word: figure "${t}" wraps`);
        }
        // nothing under 14 px but the small source numbers (the coordinator's point 9) and table headings (12 px semibold everywhere, task #542)
        for (const el of doc.querySelectorAll("*")) {
          if (el.closest(".ans-cn, .ans-n, .ans-sr, thead") || !el.childNodes.length || ![...el.childNodes].some((c) => c.nodeType === 3 && c.textContent.trim())) continue;
          const fs = parseFloat(getComputedStyle(el).fontSize);
          if (fs < 13.9 && getComputedStyle(el).display !== "none" && el.getBoundingClientRect().width) out.push(`text under 14 px (${fs}px): "${el.textContent.trim().slice(0, 30)}"`);
        }
        // the answer takes the panel's whole width (12 px sides); only the question is a bubble (point 2)
        const panel = doc.closest('section[aria-label="FinLit AI assistant"]'), bub = doc.closest(".bub");
        if (panel && bub && !panel.classList.contains("full") && panel.getBoundingClientRect().width < 600 && bub.getBoundingClientRect().width < panel.getBoundingClientRect().width - 30)
          out.push(`the answer uses ${Math.round(bub.getBoundingClientRect().width)} of ${Math.round(panel.getBoundingClientRect().width)} px`);
        // a table of figures stays a table at every width: its figures beside the row's name, never stacked under it
        for (const tr of doc.querySelectorAll(".ans-tbl:not(.txt) tbody tr:not(.ans-mrow)")) {
          const name = tr.querySelector("th")?.getBoundingClientRect();
          for (const td of tr.querySelectorAll("td.n")) { const r = td.getBoundingClientRect(); if (r.width && name && r.top >= name.bottom - 1) out.push(`a table figure dropped under its row name: "${td.textContent.trim()}"`); }
        }
        return out;
      });
      if (errs.length) why.push(...errs.map((e) => "page error: " + e));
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
      await ctx.close();
    }
  }
} finally {
  await browser.close();
  if (server) try { process.kill(-server.pid); } catch { /* already gone */ }
}
fs.writeFileSync(`${OUT}/report.json`, JSON.stringify({ views, failures }, null, 1));
console.log(`${views.filter((v) => v.ok).length} of ${views.length} views pass` + (failures.length ? `; failures:\n${failures.map((f) => `  ${f.view}: ${f.why.join(" | ")}`).join("\n")}` : ""));
process.exit(failures.length ? 1 : 0);
