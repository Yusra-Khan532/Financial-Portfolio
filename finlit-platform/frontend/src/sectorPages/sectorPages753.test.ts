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
import { previewModel } from "../../e2e/sector_pages_753/fixture.mjs";

const FRONTEND = join(__dirname, "../..");
const LAYER = '<div id="sp-layer" class="sector-pages sector-pages-layer"><div id="fhead" hidden></div><div id="ttkPop" hidden></div><div id="tipbox" hidden></div><div id="toast"></div><div id="modal" hidden><div id="modalCard"></div></div><div id="drawer" hidden><div id="drawerCard"></div></div></div>';

beforeAll(() => {
  window.matchMedia = ((q: string) => ({ matches: false, media: q, addEventListener() {}, removeEventListener() {}, addListener() {}, removeListener() {}, onchange: null, dispatchEvent: () => false })) as unknown as typeof window.matchMedia;
  window.scrollTo = (() => {}) as typeof window.scrollTo;
  if (!("ResizeObserver" in window)) (window as unknown as Record<string, unknown>).ResizeObserver = class { observe() {} unobserve() {} disconnect() {} };
  if (!("IntersectionObserver" in window)) (window as unknown as Record<string, unknown>).IntersectionObserver = class { observe() {} unobserve() {} disconnect() {} takeRecords() { return []; } };
});

let eng: Engine | null = null;
afterEach(() => { eng?.destroy(); eng = null; document.body.innerHTML = ""; });

type Withheld = { pf?: boolean; noBreadth?: boolean };
function draw(page: PageKey, search: string, o: Withheld = {}) {
  const { model, who } = previewModel() as { model: SectorPagesData; who: Record<string, [string, number, string]> };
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
