// @vitest-environment jsdom
// Task #504 (developer file 45): the Advanced screener's main table and page top. One test per point of part A.
import { cleanup, render, screen, within } from "@testing-library/react";
import { MemoryRouter, Route, Routes } from "react-router";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { readFileSync } from "node:fs";
import { join } from "node:path";
import type { Row } from "../../lib/screener";
import { formatSigned, trendTone } from "../../lib/trendTone";
import { scoreBand } from "../../lib/prismTechnical";

const st = vi.hoisted(() => ({ rows: [] as unknown[] }));
vi.mock("../../lib/screener", async (orig) => ({ ...(await orig<typeof import("../../lib/screener")>()), useUniverse: () => ({ data: { rows: st.rows, sample: true, asOf: "2026-12-02", prism: { rated: 3, provisional: 0, not_rated: 0, stored: 3, total: 3, as_of: "2026-12-01", per_night: 30 } }, isLoading: false, isError: false }) }));
vi.mock("../../lib/auth", async (orig) => ({ ...(await orig<typeof import("../../lib/auth")>()), useAuth: () => ({ isAdmin: false }) }));
vi.mock("../../lib/ui", () => ({ useUI: () => ({ has: () => true, upgrade: vi.fn(), toast: vi.fn() }), TIER: { basic: { n: "Basic", ic: "sprout", tc: "--t-basic" }, gold: { n: "Gold", ic: "crown", tc: "--t-gold" }, silver: { n: "Silver", ic: "medal", tc: "--t-silver" } } }));
import { AdvancedScoreScreener, headerDateLine } from "../../pages/AdvancedScoreScreener";
import { GroupRow } from "./ScreenerFrame";

const mk = (symbol: string, st_: number, lt: number): Row => ({
  symbol, name: symbol + " Limited", sector: "Banks", nse_sector: "Financial Services", nse_industry: "Banks", overall: 80, band: null, pillar_quality: 80, pillar_growth: 80, pillar_profitability: 80, pillar_balance: 80, pillar_technical: 80,
  price: 100, market_cap: 9000, pe: null, pb: null, roe: null, roce: null, dividend_yield: null, debt_to_equity: null, sales_cagr: null, profit_cagr: null, operating_margin: null, change_pct: null, return_1m: null, return_1y: null, scored: true,
  prism_state: "stored", prism_final: 70, prism_label: "HEALTHY", prism_status: "RATED", prism_at: "2026-12-01", prism_fundamental: 70, prism_valuation: 50, prism_quality: 70, prism_risk: 60,
  prism_st: "x", prism_lt: "x", prism_st_score: st_, prism_lt_score: lt,
} as Row);
vi.stubGlobal("ResizeObserver", class { observe() {} unobserve() {} disconnect() {} });
// task #659 (fault 15): the bare address opens the first ready-made list at once; the whole-market table is ?all=1
const open = () => render(<QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}><MemoryRouter initialEntries={["/advanced-score-screener?all=1"]}><Routes><Route path="/advanced-score-screener" element={<AdvancedScoreScreener />} /></Routes></MemoryRouter></QueryClientProvider>);
const table = () => document.querySelector<HTMLTableElement>(".scr-main table.sx-t:not(.sxp-head-t)")!;
beforeEach(() => { st.rows = [mk("AAA", 44, 1), mk("BBB", -0.3, -60), mk("CCC", 19.6, -21)]; localStorage.clear(); });
afterEach(cleanup);

describe("#504 S2: a trend's colour follows its own word on the -100..+100 scale", () => {
  it("Uptrend is green, Sideways neutral, Downtrend red, at every band edge", () => {
    expect(trendTone(44)).toBe("hi");      // was red (0-100 bands: 44 < 50)
    expect(trendTone(1)).toBe("flat");     // "Sideways" was red
    expect(trendTone(-19)).toBe("flat");
    expect(trendTone(-21)).toBe("lo");
    expect(trendTone(-60)).toBe("lo");
    expect(trendTone(75)).toBe("hi");
    expect(trendTone(null)).toBeNull();
    for (const v of [-100, -50, -20, -1, 0, 1, 19.9, 20, 50, 100]) {
      const b = scoreBand(v), t = trendTone(v);
      expect(t).toBe(b === "strongpos" || b === "pos" ? "hi" : b === "neutral" ? "flat" : "lo");
    }
  });
  it("the table's trend pills carry those tones", () => {
    open();
    const row = screen.getByRole("checkbox", { name: "Select AAA" }).closest("tr")!;
    // task #555 (A6): the trend is a chip with its label only (TrendChip); the tone classes are the same
    const pills = [...row.querySelectorAll(".fl-tl")];
    expect(pills.map((p) => p.className)).toEqual(["fl-tl hi", "fl-tl flat"]);
  });
});

describe("#504 S4: round first, then sign; zero has no sign", () => {
  it("formats signed values", () => {
    expect(formatSigned(-0.3)).toBe("0");
    expect(formatSigned(0.4)).toBe("0");
    expect(formatSigned(19.6)).toBe("+20");
    expect(formatSigned(-21)).toBe("−21");
    expect(formatSigned(44)).toBe("+44");
  });
  it("no −0 in the table", () => {
    open();
    expect(table().textContent).not.toMatch(/−0(?!\d)|-0(?![\d.])/);
    const row = screen.getByRole("checkbox", { name: "Select BBB" }).closest("tr")!;
    // task #555 (A6): the reading is in the tooltip, still rounded first and then signed
    expect(row.querySelector(".pzs-tv")!.getAttribute("title")).toMatch(/^Short term: Sideways \(reading 0 on a scale of −100 to \+100\)/);
  });
});

describe("#504 S3/S7: rank in the tick-box column, icon actions, one-line headings", () => {
  it("the first column holds the rank and the tick box; there is no separate # column", () => {
    open();
    const t = table();
    expect(t.querySelector(".sx-n")).toBeNull();
    const first = t.tBodies[0].rows[0].cells[0];
    expect(first.classList.contains("fz1")).toBe(true);
    expect(first.querySelector(".sxp-n")!.textContent).toBe("Rank 1");
    expect(within(first).getByRole("checkbox")).toBeTruthy();
    // the heading row has a cell over each body cell
    const last = t.tHead!.rows[t.tHead!.rows.length - 1];
    const span = (r: HTMLTableRowElement) => [...r.cells].reduce((n, c) => n + c.colSpan, 0);
    expect(span(last)).toBe(t.tBodies[0].rows[0].cells.length);
  });
  it("actions are three icon buttons in an ordinary cell, named for screen readers and on hover", () => {
    open();
    const cell = screen.getByRole("checkbox", { name: "Select AAA" }).closest("tr")!.querySelector("td.ss-act")!;
    const acts = cell.querySelector(".sxp-act")!;
    const named = [...acts.querySelectorAll<HTMLElement>(".btn")].map((b) => [b.getAttribute("aria-label"), b.getAttribute("title"), !!b.querySelector("svg"), (b.textContent || "").trim()]);
    expect(named).toEqual([["Open AAA chart", "Chart", true, ""], ["Open AAA report", "Report", true, ""], ["Add AAA to watchlist", "Add to watchlist", true, ""]]);
  });
  it("headings keep their full name for sorting but show one short word", () => {
    open();
    const b = screen.getByRole("button", { name: /^Sort by Growth & Profitability/ });
    expect(b.textContent).toMatch(/^Growth\b/);
    expect(b.textContent).not.toMatch(/Profitability/);
  });
});

// task #555 (A3) replaces S17's second row: one row of groups over the column names, FinLit Prism without a date and with an (i)
describe("#504 S17 / #555 A3: FinLit Prism is one group over 7 columns, in one group row", () => {
  it("GroupRow draws one row; a group's (i) follows its name", () => {
    render(<table><thead><GroupRow groups={[{ g: "prism", n: 7, label: "FinLit Prism", info: <button type="button" aria-label="About FinLit Prism">i</button> }]} /></thead></table>);
    const rows = document.querySelectorAll("thead tr");
    expect(rows).toHaveLength(1);
    expect(document.querySelector('th[data-g="prism"] button[aria-label="About FinLit Prism"]')).not.toBeNull();
  });
  it("the page's group row says FinLit Prism once, over 7 columns, with no date and no second row", () => {
    open();
    const g = table().tHead!.rows[0];
    const prism = g.querySelector<HTMLTableCellElement>('th[data-g="prism"]')!;
    expect(prism.colSpan).toBe(7);
    expect(prism.textContent).toBe("FinLit Prismi");
    expect(table().querySelector(".gh.tg-sub")).toBeNull();
    expect(table().tHead!.rows).toHaveLength(2);
  });
});

describe("#504 S9/S10: one status line; the count line says when no filter is applied", () => {
  it("each date once, with what it is", () => {
    // task #542 (item 18): the family's line first; a close is named only when it differs from the prices' close
    const fam = "Prism scores 1 Dec 2026 · Prices of the 1 Dec close", px = "2026-12-01T10:30:00Z";
    expect(headerDateLine(fam, px, "2026-12-02", "2026-12-02")).toBe(fam + " · Trend views and ready-made lists from the 2 Dec close");
    expect(headerDateLine(fam, px, "2026-12-02", "2026-12-01")).toBe(fam + " · Trend views from the 2 Dec close");
    expect(headerDateLine(fam, px, "2026-12-01", "2026-12-01")).toBe(fam);
    expect(headerDateLine(null, null, null, null)).toBeNull();
  });
  it("count line", () => {
    open();
    expect(document.querySelector(".hf-count")!.textContent).toBe("3 companies · No filters applied");
    expect(document.querySelector(".hf-empty")).toBeNull();
  });
});

describe("#504 S1: the column names come down with the page and the enlarged view", () => {
  it("the old transform pin is gone and the strip sits before the table box, with no focusable copies", () => {
    open();
    const strip = document.querySelector(".sxp-head")!;
    expect(strip.getAttribute("aria-hidden")).toBe("true");
    const copy = strip.querySelector("table")!;
    expect(copy.tHead).not.toBeNull();
    expect([...copy.querySelectorAll("button, input")].every((e) => e.getAttribute("tabindex") === "-1")).toBe(true);
    expect(copy.querySelectorAll("[id]")).toHaveLength(0);
    expect(table().tHead!.style.transform || "").toBe("");
  });
  it("every new style is scoped to this page's table or page top (no reach into /screener or other pages)", () => {
    const css = readFileSync(join(__dirname, "../../styles/sx45.css"), "utf8").replace(/\/\*[\s\S]*?\*\//g, "");
    const sels = [...css.matchAll(/([^{}@]+)\{[^{}]*\}/g)].map((m) => m[1].trim()).filter((s) => s && !/^(from|to|\d+%)$/.test(s));
    expect(sels.length).toBeGreaterThan(40);
    // split each selector list at its top-level commas only (":is(a, b)" stays whole)
    const top = (x: string) => { const out: string[] = []; let d = 0, cur = ""; for (const ch of x) { if (ch === "(") d++; if (ch === ")") d--; if (ch === "," && !d) { out.push(cur); cur = ""; } else cur += ch; } return [...out, cur]; };
    for (const s of sels) for (const part of top(s)) expect(part).toMatch(/\.sx-root|\.cz-modal:has\(table\.sx-t\)/);
  });
});
