// @vitest-environment jsdom
// Task #653 (the team, 11 Dec 2026: "i need pie chart for each sector and over diverwsification pie chart too in this and give a drop down for each sector"):
// "What your funds own: sector and size" gets a diversification pie (the shares by sector) and a pie for each sector (by company size), the sector picked
// in a drop-down; both follow the Macro sector | Sector switch and show their source and date.
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { cleanup, fireEvent, render, screen, within } from "@testing-library/react";
import { MemoryRouter } from "react-router";
import { afterEach, describe, expect, it, vi } from "vitest";
vi.mock("../../lib/auth", () => ({ useAuth: () => ({ user: null }) }));
import { OwnSection, filesMonth, gridRows } from "./MfMix";
import { sectorSlices, sizeSlices, topCompanies } from "./SectorPies";
import type { MfSpread } from "../../lib/mfPortfolio";

afterEach(() => { cleanup(); localStorage.clear(); });
const st = (sym: string, w: number) => ({ name: `${sym} Ltd`, symbol: sym, w });
const macro: Record<string, { w: number; n: number; stocks: { name: string; symbol: string | null; w: number }[] }> = {
  "Financial Services|Large": { w: 0.2, n: 2, stocks: [st("HDFCBANK", 0.12), st("ICICIBANK", 0.08)] },
  "Financial Services|Small": { w: 0.05, n: 1, stocks: [st("CGCL", 0.05)] },
  "Healthcare|Mid": { w: 0.06, n: 1, stocks: [st("PFIZER", 0.06)] },
  "Information Technology|Large": { w: 0.05, n: 1, stocks: [st("TCS", 0.05)] },
  "Energy|Large": { w: 0.04, n: 1, stocks: [st("RELIANCE", 0.04)] },
  "Consumer Discretionary|Micro": { w: 0.04, n: 1, stocks: [st("CELLO", 0.04)] },
  "Industrials|Mid": { w: 0.03, n: 1, stocks: [st("KEC", 0.03)] },
  "Listed abroad|Unsized": { w: 0.03, n: 1, stocks: [{ name: "Alphabet", symbol: null, w: 0.03 }] },
};
const SP = {
  count: 2, basis: "value", knownShares: 0.5, coverage: { funds: 2, disclosed: 2, missing: [] }, readings: {}, mix: {}, size: {}, topStocks: [], industries: [], overall: "", disclaimer: "",
  lookThrough: { macro, sector: { "Banks|Large": { w: 0.3, n: 2, stocks: [st("HDFCBANK", 0.2), st("ICICIBANK", 0.1)] }, "Pharma|Mid": { w: 0.2, n: 1, stocks: [st("PFIZER", 0.2)] } } },
  funds: [{ code: 1, name: "A Flexi Cap Fund", amc: "A", category: "Flexi Cap", weight: 60, holdingsAsOf: "2026-10-31", why: null }, { code: 2, name: "B Small Cap Fund", amc: "B", category: "Small Cap", weight: 40, holdingsAsOf: "2026-11-30", why: null }],
} as unknown as MfSpread;
const own = (level: "macro" | "sector" = "macro", onLevel = () => undefined) => render(<MemoryRouter><OwnSection sp={SP} level={level} onLevel={onLevel} readingOf={() => null} gold={false} /></MemoryRouter>);

describe("task #653: the diversification pie and a pie for each sector", () => {
  it("the section shows both pies above the grid (the bug: it had the grid only)", () => {
    own();
    const pies = screen.getByTestId("mf-sector-pies");
    expect(pies.querySelectorAll("svg[role=img]").length).toBe(2);
    expect(pies.compareDocumentPosition(document.querySelector("table.mfm-g")!) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();
    expect(pies.textContent).toContain("Diversification across macro sectors");
  });
  it("diversification: the five biggest sectors, then the rest in one named slice, adding up to 100% of the shares", () => {
    const sl = sectorSlices(gridRows(SP, "macro"), SP.knownShares, "macro");
    expect(sl.map((s) => s.label)).toEqual(["Financial Services", "Healthcare", "Information Technology", "Energy", "Consumer Discretionary", "Other 2 macro sectors"]);
    expect(sl[0].v).toBeCloseTo(0.5);
    expect(sl.reduce((a, s) => a + s.v, 0)).toBeCloseTo(1);
    expect(sl[5].note).toBe("Industrials, Listed abroad");
    const fig = screen.queryByTestId("mf-sector-pies") ?? (own(), screen.getByTestId("mf-sector-pies"));
    expect(within(fig).getAllByRole("img")[0].getAttribute("aria-label")).toContain("Financial Services 50.0%");
    expect(fig.querySelectorAll("figure")[0].querySelector(".mfpie-c")!.textContent).toBe("6");   // six sectors; shares listed abroad are not a sector
  });
  it("a drop-down lists every sector; picking one redraws its pie by company size, with its biggest companies", () => {
    own();
    const sel = screen.getByRole("combobox", { name: /Inside one macro sector/ }) as HTMLSelectElement;
    expect([...sel.options].map((o) => o.value)).toEqual(gridRows(SP, "macro").map((r) => r.name));
    const card = sel.closest("figure")!;
    expect(card.textContent).toContain("Financial Services: 50.0% of your shares, through 3 companies");
    expect(within(card).getByRole("img").getAttribute("aria-label")).toBe("Financial Services by company size: Large 80.0%, Small 20.0%");
    expect(card.textContent).toContain("HDFCBANK Ltd 48.0%");
    fireEvent.change(sel, { target: { value: "Listed abroad" } });
    expect(within(card).getByRole("img").getAttribute("aria-label")).toBe("Listed abroad by company size: Not sized 100.0%");
    expect(card.textContent).toContain("Alphabet 100.0%");
  });
  it("follows the Macro sector | Sector switch", () => {
    own("sector");
    const sel = screen.getByRole("combobox", { name: /Inside one sector/ }) as HTMLSelectElement;
    expect([...sel.options].map((o) => o.value)).toEqual(["Banks", "Pharma"]);
    expect(screen.getByTestId("mf-sector-pies").textContent).toContain("Diversification across sectors");
  });
  it("shows its source and the files' latest month, and describes only", () => {
    expect(filesMonth(SP)).toBe("Nov 2026");
    expect(filesMonth({ funds: [] } as unknown as MfSpread)).toBeNull();
    own();
    const t = screen.getByTestId("mf-sector-pies").textContent!;
    expect(t).toContain("Source: each fund house's latest monthly portfolio file, to Nov 2026");
    expect(t).toContain("not a recommendation");
    expect(t).not.toMatch(/\b(buy|sell|hold|target|best)\b/i);
  });
  it("helpers: a sector's sizes add to 100% and its companies are merged across sizes", () => {
    const fs = gridRows(SP, "macro")[0];
    expect(sizeSlices(fs).reduce((a, s) => a + s.v, 0)).toBeCloseTo(1);
    expect(topCompanies(fs).map((c) => c.symbol)).toEqual(["HDFCBANK", "ICICIBANK", "CGCL"]);
  });
  it("phone and theme: one column under 900px, 44px drop-down, colours from the chart tokens", () => {
    const css = readFileSync(join(__dirname, "sectorPies.css"), "utf8");
    expect(css).toMatch(/@media \(max-width: 900px\) \{ \.mfpie \{ grid-template-columns: minmax\(0, 1fr\); \} \}/);
    expect(css).toMatch(/\.mfpie-sel \{ min-height: 44px/);
    for (let i = 1; i <= 6; i++) expect(css).toContain(`var(--chart-${i})`);
    expect(css).not.toMatch(/:\s*#[0-9a-f]{3,6}\b/i);   // no fixed colours
  });
});
