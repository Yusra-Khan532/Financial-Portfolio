// @vitest-environment jsdom
// Task #753: Sector Pulse (/sectors) and Sector Rotation (/sectors/rotation) are the approved preview of 17 Dec 2026, ported by two generators.
// These tests keep the generated files equal to what the generators make from the pack, and draw both pages from the preview's own data:
// with the preview's sample member, and with a member who has nothing yet (the empty state, a task #753 decision: the pack has none).
import { execFileSync } from "node:child_process";
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { afterEach, beforeAll, describe, expect, it } from "vitest";
import { createSectorPages } from "./engine.js";
import type { Engine, Host, PageKey, SectorPagesData } from "./engine";
// @ts-expect-error: a plain .mjs helper shared with the browser comparison (e2e/sector_pages_753)
import { liveLikeModel, previewModel } from "../../e2e/sector_pages_753/fixture.mjs";

const FRONTEND = join(__dirname, "../..");
const LAYER = '<div id="sp-layer" class="sector-pages sector-pages-layer"><div id="fhead" hidden></div><div id="ttkPop" hidden></div><div id="tipbox" hidden></div><div id="toast"></div><div id="modal" hidden><div id="modalCard"></div></div><div id="drawer" hidden><div id="drawerCard"></div></div></div>';

beforeAll(() => {
  window.matchMedia = ((q: string) => ({ matches: false, media: q, addEventListener() {}, removeEventListener() {}, addListener() {}, removeListener() {}, onchange: null, dispatchEvent: () => false })) as unknown as typeof window.matchMedia;
  window.scrollTo = (() => {}) as typeof window.scrollTo;
  const w = window as unknown as { CSS?: { escape?: (s: string) => string } };   // jsdom has no CSS.escape; render() uses it to keep the focus
  if (!w.CSS) w.CSS = {};
  if (!w.CSS.escape) w.CSS.escape = (v: string) => v.replace(/[^\w-]/g, (c) => "\\" + c);
  if (!("ResizeObserver" in window)) (window as unknown as Record<string, unknown>).ResizeObserver = class { observe() {} unobserve() {} disconnect() {} };
  if (!("IntersectionObserver" in window)) (window as unknown as Record<string, unknown>).IntersectionObserver = class { observe() {} unobserve() {} disconnect() {} takeRecords() { return []; } };
});

let eng: Engine | null = null;
afterEach(() => { eng?.destroy(); eng = null; document.body.innerHTML = ""; });

type Withheld = { pf?: boolean; noBreadth?: boolean; live?: boolean; prismNotRead?: boolean; seven?: boolean };
function draw(page: PageKey, search: string, o: Withheld = {}) {
  const { model, who } = (o.live ? liveLikeModel() : previewModel()) as { model: SectorPagesData; who: Record<string, [string, number, string]> };
  if (o.seven) for (const rows of Object.values(model.D2.top) as unknown[][][]) rows.splice(7);   // every sector lists 7 stocks: one more than the 6 shown
  if (o.prismNotRead) {   // the server could not read the Prism Fundamental scores (send-back of 18 Dec 2026, point 2): every score null and META.notRead names it
    for (const rows of Object.values(model.D2.top) as unknown[][][]) for (const r of rows) r[5] = null;
    model.META.notRead = ["prism"];
  }
  if (o.noBreadth) {   // the server's answer when the breadth record cannot be read: one day from the release, no 200-day figures, no month-ago figure
    const last = model.D3.breadth.days[model.D3.breadth.days.length - 1] as (string | number | null)[];
    model.D3.breadth = { ...model.D3.breadth, days: [[last[0], last[1], last[2], last[3], null, null, null, null, null, null]], sizes: [], month_ago: null };
    model.META.market.monthAgoPct = null;
  }
  if (o.pf) {   // the preview's sample member: its portfolio back in place (the endpoint sends pf and wl empty; the browser adds them)
    const pf = Object.entries(who).filter(([s]) => s.startsWith("P"));
    model.D2.pf = pf.map(([, w]) => [w[0], w[1], 1000, w[2], 0]);
    model.D4.pfPeer = pf.map(([, w]) => w[2]);
  }
  eng?.destroy(); eng = null;   // one page at a time: a second draw in one test takes the first page's listeners off
  window.history.replaceState(null, "", (page === "pulse" ? "/sectors" : "/sectors/rotation") + search);
  document.body.innerHTML = '<header class="top"></header><div class="sector-pages" id="content"></div>' + LAYER;
  const went: string[] = [];
  const host: Host = {
    page, data: model, handoff: null,
    go: (p: PageKey, q: string) => { went.push(p + "?" + q); },
    openCompany: () => {}, openGroup: () => {}, nav: (p: string) => { went.push(p); },
    alerts: { save: async () => true, bell: async () => true },
  } as unknown as Host;
  eng = createSectorPages(host);
  return { root: document.getElementById("content")!, went };
}

describe("the generated files match the pack (task #753)", () => {
  it("engine.js and sector-pages.css are what the generators make", () => {
    for (const s of ["scripts/port-sector-pack-js.mjs", "scripts/port-sector-pack-css.mjs"])
      execFileSync(process.execPath, [s, "--check"], { cwd: FRONTEND, stdio: "pipe" });
  });
  it("the stylesheet is scoped to the two pages and puts the site's own rules back to the browser's defaults first", () => {
    const css = readFileSync(join(__dirname, "sector-pages.css"), "utf8");
    expect(css).toContain(":is(#content.sector-pages,#sp-layer) *:where(:not(svg, svg *))");
    expect(css).toContain("all: revert;");
    expect(css).toMatch(/\.pnav2 \{/);                   // the in-page selector bar is the pack's, not the dropped preview chrome (.pnav)
    expect(css).not.toMatch(/(^|[\s,])\.pnav \{/m);
  });
});

describe.each([["pulse"], ["rot"]] as [PageKey][])("the %s page", (page) => {
  it("draws every section of the preview with the sample member", () => {
    const { root } = draw(page, "?show=sectors&sec=all", { pf: true });
    expect(root.querySelectorAll("section.card.sec").length).toBe(6);
    expect(root.textContent).not.toContain("Nothing to show for you yet");
    expect(root.textContent).not.toMatch(/\bundefined\b|\bNaN\b/);
  });
  it("draws without NaN when the breadth record is missing", () => {
    const { root } = draw(page, "?show=sectors&sec=all", { pf: true, noBreadth: true });
    const year = root.querySelector<HTMLElement>('[data-more="p1br"]');   // Sector Pulse's "A year of it, and by company size"
    expect(!!year).toBe(page === "pulse");
    year?.click();
    if (page === "pulse") expect(root.textContent).toContain("The year of daily readings is not available just now.");
    expect(document.body.textContent).not.toMatch(/\bNaN\b|\bundefined\b|null%/);
    expect(root.innerHTML).not.toContain("left:null%");
  });
  it("tells a member with no shares and no watchlist what to do, instead of '0 of your 0'", () => {
    const { root, went } = draw(page, "?show=sectors&sec=all");
    const t = root.textContent || "";
    expect(t).toContain("Nothing to show for you yet.");
    expect(t).toContain("No shares in your portfolio yet.");
    expect(t).not.toMatch(/of your 0|None of your 0|sectors that are \./);
    expect(t).not.toContain("you hold shares");   // the wallet legend only when something is held
    (root.querySelector('[data-href="/portfolio"]') as HTMLElement).click();
    expect(went).toContain("/portfolio");
  });
});

// Send-back of 18 Dec 2026 (Pranjal Jain, CHECKLIST section H): each point with the data the live server sends.
const SECTOR_TOP = (page: PageKey) => (page === "pulse" ? "#s-p5" : "#s-r6");
// "Inside a sector" alone: the 5th section of Sector Pulse, the 6th of Sector Rotation. It is the only section that reads the picked sector
// (engine.js: only p5 reads S.pickSec), so stepping through the sectors with it alone checks the same as with every section drawn (sec=all),
// where each pick re-rendered the whole page: about 0.1 s a sector, 2 to 5 s a test, past vitest's 5 s on a busy CI runner (seen 18 Dec 2026).
const INSIDE = (page: PageKey) => `sec=${page === "pulse" ? 5 : 6}`;
function eachSector(page: PageKey, root: HTMLElement, fn: (sec: HTMLElement, name: string) => void) {
  const pick = () => root.querySelector<HTMLSelectElement>(SECTOR_TOP(page) + " #pickSec")!;
  const n = pick().options.length;
  for (let k = 0; k < n; k++) {
    if (!pick()) throw new Error("no picker at " + k + ": " + [...root.querySelectorAll("section")].map((x) => x.id).join(","));
    const sel = pick();
    sel.value = sel.options[k].value;
    sel.dispatchEvent(new Event("change", { bubbles: true }));
    if (!pick()) throw new Error("picker gone after " + k + " (" + sel.options[k].text + "): " + [...root.querySelectorAll("section")].map((x) => x.id).join(",") + " | " + root.innerHTML.length);
    fn(root.querySelector<HTMLElement>(SECTOR_TOP(page))!, pick().options[pick().selectedIndex].text);
  }
}

describe.each([["pulse"], ["rot"]] as [PageKey][])("send-back of 18 Dec on the %s page", (page) => {
  it("H-1: Inside a sector names every size, Micro included, and its Size filter has a Micro chip that filters", () => {
    const { root } = draw(page, `?show=sectors&${INSIDE(page)}`, { pf: true, live: true });
    let micro = 0, sectors = 0;
    eachSector(page, root, (sec, name) => {
      sectors++;
      expect(sec.textContent, name).not.toMatch(/undefined|NaN/);
      const rows = [...sec.querySelectorAll(".t-p5 tbody tr")];
      micro += rows.filter((r) => r.textContent!.includes("Micro cap")).length;
      const chips = [...sec.querySelectorAll<HTMLElement>('[data-chip="p5z"], .chgrp button')].map((b) => b.textContent!.trim());
      const shown = rows.filter((r) => r.textContent!.includes("Micro cap")).length;
      if (shown) expect(chips.some((t) => /^Micro\s*\d+$/.test(t)), name + ": " + chips.join("|")).toBe(true);
    });
    expect(sectors).toBeGreaterThan(10);
    expect(micro).toBeGreaterThan(10);
    // the Micro chip keeps only Micro caps
    const sec = root.querySelector<HTMLElement>(SECTOR_TOP(page))!;
    const chip = [...sec.querySelectorAll<HTMLElement>(".chgrp button")].find((b) => /^Micro/.test(b.textContent!.trim()));
    if (chip) {
      chip.click();
      const rows = [...root.querySelector<HTMLElement>(SECTOR_TOP(page))!.querySelectorAll(".t-p5 tbody tr")];
      expect(rows.length).toBeGreaterThan(0);
      for (const r of rows) expect(r.textContent).toContain("Micro cap");
    }
  });
  it("H-2: when the server could not read the Prism Fundamental scores, a company says 'Prism not loaded', not 'Not rated'", () => {
    const { root } = draw(page, "?show=sectors&sec=all", { pf: true, prismNotRead: true });
    const sec = root.querySelector<HTMLElement>(SECTOR_TOP(page))!;
    expect(sec.textContent).toContain("Prism not loaded");
    expect(sec.textContent).not.toContain("Not rated");
    const ok = draw(page, "?show=sectors&sec=all", { pf: true }).root.querySelector<HTMLElement>(SECTOR_TOP(page))!;
    expect(ok.textContent).not.toContain("Prism not loaded");
  });
  it("H-4: no list hides a single row behind a button: every 'Show all N' / 'Show the other N' leaves two or more rows hidden", () => {
    for (const show of ["sectors", "industries"]) {
      const { root } = draw(page, `?show=${show}&sec=all`, { pf: true, live: true });
      const check = (root: HTMLElement) => {
        for (const b of root.querySelectorAll<HTMLElement>(".morebtn:not([hidden])")) {
          const t = b.textContent!.trim();
          const m = t.match(/^Show all (\d+)/) || t.match(/^Show the other (\d+)/) || t.match(/^Show every/);
          if (!m) continue;
          const other = /^Show the other (\d+)/.exec(t);
          if (other) expect(+other[1], t + " in " + (b.closest("section")?.id || "?") + " / " + b.dataset.more).toBeGreaterThanOrEqual(2);
        }
        expect(root.textContent).not.toMatch(/\b1 more industr(y|ies)\b|Show the other 1 /);
      };
      check(root);
      if (page === "pulse") {        // every sector's own lists: "Inside a sector" alone (the only section a picked sector changes)
        const one = draw(page, `?show=${show}&${INSIDE(page)}`, { pf: true, live: true }).root;
        eachSector(page, one, () => check(one));
      }
    }
  }, 60000);
  it("H-4: a sector with 7 stocks shows all 7 in Inside a sector, with no 'Show all 7' button", () => {
    const { root } = draw(page, "?show=sectors&sec=all", { pf: true, seven: true });
    const sec = root.querySelector<HTMLElement>(SECTOR_TOP(page))!;
    expect(sec.querySelectorAll(".t-p5 tbody tr").length).toBe(7);
    expect(sec.textContent).not.toContain("Show all 7");
  });
});

describe("task #660 (G4): Sector Pulse's title card", () => {
  it("counts the sectors in each of the three states, and Sector Rotation has no such figures", () => {
    const { model } = liveLikeModel() as { model: SectorPagesData }, st = (model.D1.sectors.rows as unknown[][]).map((r) => r[3] as string);
    const n = (...k: string[]) => `${st.filter((x) => k.includes(x)).length} of ${st.length}`;
    const { root } = draw("pulse", "", { live: true });
    expect([...root.querySelectorAll(".sp-hf660 dt")].map((e) => e.textContent)).toEqual(["Rising together", "Bouncing back", "Below trend"]);
    expect([...root.querySelectorAll(".sp-hf660 dd")].map((e) => e.textContent)).toEqual([n("R"), n("U", "D"), n("B")]);
    expect(draw("rot", "", { live: true }).root.querySelector(".sp-hf660")).toBeNull();
  });
});
