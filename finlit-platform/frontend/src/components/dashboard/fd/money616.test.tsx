// @vitest-environment jsdom
// Task #616 (dashboard pack 01, Your money): the section's figures and its tables, against the pack's README and qa.md.
import { afterEach, describe, expect, it, vi } from "vitest";
import { cleanup, fireEvent, render, screen, within } from "@testing-library/react";
import { MemoryRouter } from "react-router";
import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import {
  NO_FILTER, USUAL_COLS, bands, classRow, filterRows, fundTypes, middleWord, movedMost, rowsToShow, sortRows, weighted, withShares, yoyValue,
  type EqRow, type Item,
} from "../../../lib/fdMoney";

vi.mock("../../../lib/alerts", () => ({ useAlerts: () => ({ alerts: [{ symbol: "TCS", status: "on", met: false, label: "TCS above ₹4,000" }] }) }));
vi.mock("../../CoLogo", () => ({ CoLogo: ({ symbol }: { symbol: string }) => <span aria-hidden="true">{symbol.slice(0, 2)}</span> }));
import { EqTable, MoneyBody, MoneyTools, type MoneyData } from "./Money";

afterEach(cleanup);

const item = (key: string, value: number | null, chg: number | null, y: number | null = null, w: number | null = null, m: number | null = null): Item => ({ key, value, chg, w, m, y });

describe("All: one row per asset class (README · All)", () => {
  it("adds up value and today's ₹ move from each holding's value and %, and weighs 1 year, this week and this month by value", () => {
    const r = classRow("eq", [item("A", 1100, 10, 20, 1, 2), item("B", 900, -10, -10, -1, -2), item("C", null, 5, 99)], { score: { kind: "prism", value: 60, label: "Average", locked: false, why: null } });
    expect(r.value).toBe(2000);
    expect(r.today).toBeCloseTo(100 - 100, 6);                     // +100 on A (1000 → 1100), −100 on B (1000 → 900)
    expect(r.todayPct).toBeCloseTo(0, 6);
    expect(r.y1).toBeCloseTo((20 * 1100 - 10 * 900) / 2000, 6);    // C has no value: not weighed
    expect(r.week).toBeCloseTo((1 * 1100 - 1 * 900) / 2000, 6);
    expect(r.count).toBe(3); expect(r.noun).toBe("shares"); expect(r.page).toBe("/holdings");
  });
  it("gives each class its share of the total and a total row; a class with nothing valued has no share", () => {
    const s = { kind: "none" as const, value: null, label: null, locked: false, why: "ETFs get no Mutual Fund Score" };
    const { rows, total } = withShares([classRow("eq", [item("A", 700, 0)], { score: s }), classRow("mf", [item("1", 300, 1)], { score: s }), classRow("etf", [], { score: s })]);
    expect(rows.map((r) => Math.round(r.share ?? -1))).toEqual([70, 30, -1]);
    expect(total.value).toBe(1000); expect(total.count).toBe(2);
    expect(total.today).toBeCloseTo(300 - 300 / 1.01, 6);
  });
  it("reads the middle trend word of the holdings, and weighs nothing without weights", () => {
    expect(middleWord(["Uptrend", "Sideways", "Strong downtrend", null, "Uptrend"])).toBe("Sideways");
    expect(middleWord([null, undefined])).toBeNull();
    expect(weighted([{ pct: 5, w: null }, { pct: null, w: 3 }])).toBeNull();
  });
  it("Moved most today: the three biggest rises and the biggest fall", () => {
    const l = [["A", 7.5], ["B", 6.3], ["C", 6.2], ["D", 6.1], ["E", -3.8], ["F", -1], ["G", null]].map(([s, c]) => ({ s, chg: c as number | null }));
    expect(movedMost(l).map((x) => x.s)).toEqual(["A", "B", "C", "E"]);
    expect(movedMost(l.filter((x) => (x.chg ?? 0) > 0)).map((x) => x.s)).toEqual(["A", "B", "C", "D"]);
  });
});

const R = (o: Partial<EqRow> & { sym: string }): EqRow => ({ name: null, ind: null, size: null, price: null, today: null, prism: null, band: null, st: null, lt: null, peer: null, rev: null, prof: null, ...o });
const ROWS: EqRow[] = [
  R({ sym: "APCOTEXIND", ind: "Industrial Products", size: "Micro", price: 522.8, today: 7.51, prism: 82, band: "Strong", peer: { w: "In line", rank: 52, of: 111 }, rev: { pct: 48.2, text: null }, prof: { pct: 37.7, text: null } }),
  R({ sym: "KARURVYSYA", ind: "Banks", size: "Mid", price: 348, today: 6.26, prism: 71, band: "Healthy", peer: { w: "Leader", rank: 1, of: 12 }, rev: { pct: 15.2, text: null }, prof: { pct: null, text: "Turned profit" } }),
  R({ sym: "UTLSOLAR", ind: "Electrical Equipment", size: "Small", price: 72.2, today: -8.1, prism: 38, band: "Weak", peer: { w: "Laggard", rank: 43, of: 51 }, rev: null, prof: { pct: null, text: "Loss widened" } }),
  R({ sym: "TCS", name: "Tata Consultancy", ind: "IT - Software", size: "Large", price: 3400, today: 0.4, prism: 62, band: "Average", peer: null, rev: { pct: 4, text: null }, prof: { pct: 2, text: null } }),
];

describe("Equity: filters, search, sorts (qa: every filter, search, sort option and heading sort gives the right rows and order)", () => {
  it("biggest move = the largest move up or down", () => expect(sortRows(ROWS, { key: "move", dir: -1 }).map((r) => r.sym)).toEqual(["UTLSOLAR", "APCOTEXIND", "KARURVYSYA", "TCS"]));
  it("today high to low and low to high", () => {
    expect(sortRows(ROWS, { key: "today", dir: -1 }).map((r) => r.sym)).toEqual(["APCOTEXIND", "KARURVYSYA", "TCS", "UTLSOLAR"]);
    expect(sortRows(ROWS, { key: "today", dir: 1 }).map((r) => r.sym)).toEqual(["UTLSOLAR", "TCS", "KARURVYSYA", "APCOTEXIND"]);
  });
  it("Prism, peers and name; a row without the figure goes last either way", () => {
    expect(sortRows(ROWS, { key: "prism", dir: 1 }).map((r) => r.sym)).toEqual(["UTLSOLAR", "TCS", "KARURVYSYA", "APCOTEXIND"]);
    expect(sortRows(ROWS, { key: "peer", dir: -1 }).map((r) => r.sym)).toEqual(["KARURVYSYA", "APCOTEXIND", "UTLSOLAR", "TCS"]);
    expect(sortRows(ROWS, { key: "peer", dir: 1 }).map((r) => r.sym).pop()).toBe("TCS");
    expect(sortRows(ROWS, { key: "name", dir: 1 }).map((r) => r.sym)).toEqual(["APCOTEXIND", "KARURVYSYA", "TCS", "UTLSOLAR"]);
  });
  it("Revenue/Profit YoY can be words: Turned profit above every growth, Loss widened below every fall", () => {
    expect(yoyValue({ pct: null, text: "Turned profit" })).toBeGreaterThan(1e5);
    expect(sortRows(ROWS, { key: "prof", dir: -1 }).map((r) => r.sym)).toEqual(["KARURVYSYA", "APCOTEXIND", "TCS", "UTLSOLAR"]);
    expect(sortRows(ROWS, { key: "rev", dir: -1 }).map((r) => r.sym).pop()).toBe("UTLSOLAR");     // no results: last
  });
  it("searches symbol, name and industry; filters by size, band and peer standing", () => {
    expect(filterRows(ROWS, { ...NO_FILTER, q: "bank" }).map((r) => r.sym)).toEqual(["KARURVYSYA"]);
    expect(filterRows(ROWS, { ...NO_FILTER, q: "tata" }).map((r) => r.sym)).toEqual(["TCS"]);
    expect(filterRows(ROWS, { ...NO_FILTER, size: "Micro" }).map((r) => r.sym)).toEqual(["APCOTEXIND"]);
    expect(filterRows(ROWS, { ...NO_FILTER, band: "Weak" }).map((r) => r.sym)).toEqual(["UTLSOLAR"]);
    expect(filterRows(ROWS, { ...NO_FILTER, peer: "Leader" }).map((r) => r.sym)).toEqual(["KARURVYSYA"]);
  });
  it("10 rows (6 in Compact); a filtered list of 25 or fewer shows in full", () => {
    expect(rowsToShow(114, false, false, false)).toBe(10);
    expect(rowsToShow(114, false, true, false)).toBe(6);
    expect(rowsToShow(25, true, true, false)).toBe(25);
    expect(rowsToShow(26, true, false, false)).toBe(10);
    expect(rowsToShow(114, false, false, true)).toBe(114);
  });
  it("group bands sit over their columns: Company | Size & price | FinLit reading | Latest quarter | Alert", () => {
    expect(bands(USUAL_COLS, "Sep 2026").map((b) => [b.title, b.span])).toEqual([["Company", 1], ["Size & price", 3], ["FinLit reading", 2], ["Latest quarter · Sep 2026", 2], ["", 1]]);
    expect(bands({ ...USUAL_COLS, ind: true, st: true, rev: false, prof: false }, null).map((b) => [b.title, b.span])).toEqual([["Company", 1], ["Industry, size & price", 4], ["FinLit reading", 3], ["", 1]]);
  });
});

describe("Mutual funds: a row per fund type", () => {
  it("groups by type, adds value, weighs the 1 year and the score by value", () => {
    const t = fundTypes([
      { category: "Equity Scheme - Flexi Cap Fund", value: 300, r1y: 10, score: 70, locked: false },
      { category: "Equity Scheme - Large Cap Fund", value: 100, r1y: 20, score: 60, locked: false },
      { category: "Debt Scheme - Liquid Fund", value: 100, r1y: 7, score: null, locked: false },
      { category: "Other Scheme - Index Funds", value: 50, r1y: 9, score: 64, locked: false },
    ]);
    expect(t.map((x) => [x.label, x.n, x.value])).toEqual([["Equity funds", 2, 400], ["Index funds", 1, 50], ["Debt funds", 1, 100]]);
    expect(t[0].r1y).toBeCloseTo(12.5, 6); expect(t[0].score).toBe(68); expect(t[2].score).toBeNull();
  });
});

describe("the Equity table on the page", () => {
  const draw = (rows = ROWS, compact = false) => render(<MemoryRouter><EqTable rows={rows} kind="eq" compact={compact} quarter="Sep 2026" prismOn /></MemoryRouter>);
  it("shows the toolbar, the count line and the group bands; heading sort flips with aria-sort", () => {
    draw();
    expect(screen.getByPlaceholderText("Search your 4 stocks or an industry")).toBeTruthy();
    for (const l of ["Any size", "Any FinLit Prism", "Any peer standing"]) expect(screen.getByText(l)).toBeTruthy();
    expect(screen.getByText(/4 stocks · biggest move first/)).toBeTruthy();
    expect(screen.getByRole("columnheader", { name: "Latest quarter · Sep 2026" })).toBeTruthy();
    const body = () => screen.getAllByRole("row").slice(2).map((r) => within(r).getAllByRole("link")[0].textContent);
    expect(body()).toEqual(["UTLSOLAR", "APCOTEXIND", "KARURVYSYA", "TCS"]);
    const today = screen.getByRole("button", { name: /^Today/ });
    fireEvent.click(today);
    expect(today.closest("th")!.getAttribute("aria-sort")).toBe("descending");
    expect(body()[0]).toBe("APCOTEXIND");
    fireEvent.click(today);
    expect(today.closest("th")!.getAttribute("aria-sort")).toBe("ascending");
    expect(body()[0]).toBe("UTLSOLAR");
    expect(screen.getByText("Turned profit").className).toContain("fd-up");
    expect(screen.getByText("Alert set")).toBeTruthy();
  });
  it("search narrows the rows, says how many match and Clear filters brings them back", () => {
    draw();
    fireEvent.change(screen.getByPlaceholderText(/Search your/), { target: { value: "bank" } });
    expect(screen.getByText(/1 of 4 stocks match/)).toBeTruthy();
    fireEvent.click(screen.getByRole("button", { name: "Clear filters" }));
    expect(screen.getByText(/^4 stocks/)).toBeTruthy();
  });
  it("Columns: a column off takes its band's span with it; Back to the usual columns", () => {
    draw();
    fireEvent.click(screen.getByRole("button", { name: /Columns/ }));
    fireEvent.click(screen.getByRole("checkbox", { name: "Revenue YoY" }));
    fireEvent.click(screen.getByRole("checkbox", { name: "Profit YoY" }));
    expect(screen.queryByRole("columnheader", { name: /Latest quarter/ })).toBeNull();
    fireEvent.click(screen.getByRole("checkbox", { name: "Industry" }));
    expect(screen.getByRole("columnheader", { name: "Industry, size & price" })).toBeTruthy();
    fireEvent.click(screen.getByRole("button", { name: "Back to the usual columns" }));
    expect(screen.getByRole("columnheader", { name: "Latest quarter · Sep 2026" })).toBeTruthy();
  });
  it("Show all N stocks and Show fewer; Compact shows 6", () => {
    const many = Array.from({ length: 14 }, (_, i) => R({ sym: "S" + String(i).padStart(2, "0"), today: i }));
    draw(many, true);
    expect(screen.getAllByRole("row")).toHaveLength(2 + 6);
    fireEvent.click(screen.getByRole("button", { name: "Show all 14 stocks ▾" }));
    expect(screen.getAllByRole("row")).toHaveLength(2 + 14);
    fireEvent.click(screen.getByRole("button", { name: "Show fewer ▴" }));
    expect(screen.getAllByRole("row")).toHaveLength(2 + 6);
  });
});

const sc = { kind: "prism" as const, value: 60, label: "Average", locked: false, why: null };
const D = (): MoneyData => {
  const classes = withShares([
    classRow("eq", [item("A", 1296880, 0.4, 17.3, 1.6, -1.1)], { score: sc, st: "Sideways", lt: "Sideways" }),
    classRow("mf", [item("1", 471950, -0.17, 9.4)], { score: { kind: "mfs", value: 71, label: "Healthy", locked: false, why: null } }),
    classRow("etf", [item("X", 73480, 0.24, 11)], { score: { kind: "none", value: null, label: null, locked: false, why: "ETFs get no Mutual Fund Score" } }),
  ]);
  return { model: "prism", eq: ROWS, wl: [], classes, mfHold: [], etfItems: [], periods: undefined, priced: "2026-12-10", navOn: "2026-12-10", quarter: "Sep 2026", loading: false, fundsLoading: false, failed: { eq: false, mf: false, etf: false }, missing: null,
    counts: { all: 6, eq: 4, mf: 1, etf: 1, watch: 0 } } as unknown as MoneyData;
};

describe("the All tab and the tabs (qa: tabs switch with counts; All rows open and close; the eye masks the member's rupee amounts)", () => {
  it("tabs carry their counts, and the arrow keys move between them", () => {
    const on = vi.fn();
    render(<MemoryRouter><MoneyTools tab="all" onTab={on} counts={{ all: 150, eq: 114, mf: 29, etf: 5, watch: 4 }} onExpand={() => {}} menu={null} /></MemoryRouter>);
    expect(screen.getAllByRole("tab").map((t) => t.textContent)).toEqual(["All150", "Equity114", "Mutual funds29", "ETFs5", "Watchlist4"]);
    fireEvent.keyDown(screen.getByRole("tablist"), { key: "ArrowRight" });
    expect(on).toHaveBeenCalledWith("eq");
  });
  it("draws Equity, Mutual funds, ETFs and Total; a row opens to its detail and closes; amounts sit inside the masked part", () => {
    const { container } = render(<MemoryRouter><MoneyBody d={D()} tab="all" compact={false} /></MemoryRouter>);
    const table = screen.getByRole("table");
    expect(within(table).getAllByRole("row").map((r) => r.querySelector("b")?.textContent)).toEqual([undefined, "Equity", "Mutual funds", "ETFs", "Total"]);
    expect(screen.getByText("₹12,96,880").closest("[data-p1-hide]")).toBeTruthy();
    expect(screen.getByText("₹18,42,310")).toBeTruthy();
    expect(screen.getByText("Not scored")).toBeTruthy();
    expect(screen.getByText("ETFs get no Mutual Fund Score")).toBeTruthy();
    const eq = within(table).getAllByRole("row")[1];
    fireEvent.click(eq);
    expect(eq.getAttribute("aria-expanded")).toBe("true");
    expect(screen.getByText("This week")).toBeTruthy();
    fireEvent.click(eq);
    expect(eq.getAttribute("aria-expanded")).toBe("false");
    expect(screen.getByText("Moved most today")).toBeTruthy();
    expect(screen.getByRole("button", { name: "Show 2 more ▾" })).toBeTruthy();       // the phone shows 2 until this
    expect([...container.querySelectorAll(".fd-ft a")].map((a) => a.getAttribute("href"))).toEqual(["/my-investments", "/holdings", "/mf-portfolio", "/etf-portfolio"]);
  });
  it("Compact leaves out Moved most today", () => {
    render(<MemoryRouter><MoneyBody d={D()} tab="all" compact /></MemoryRouter>);
    expect(screen.queryByText("Moved most today")).toBeNull();
  });
  it("Equity shows the KPI strip: Value, Today, This week, This month, 1 year", () => {
    render(<MemoryRouter><MoneyBody d={D()} tab="eq" compact={false} /></MemoryRouter>);
    for (const l of ["Value", "This week", "This month", "1 year"]) expect(screen.getAllByText(l).length).toBeGreaterThan(0);
    expect(screen.getByText("+1.6%")).toBeTruthy(); expect(screen.getByText("−1.1%")).toBeTruthy();
  });
});

describe("rules", () => {
  const css = readFileSync(resolve(__dirname, "fd.css"), "utf8"), tsx = readFileSync(resolve(__dirname, "Money.tsx"), "utf8");
  it("the styles write no colour outside the pack's token blocks (task #748: .fd-tok, light and dark)", () => {
    const body = css.replace(/\/\*[\s\S]*?\*\//g, "").replace(/(^|\n)(:root\[data-theme="dark"\] )?\.fd-tok \{[\s\S]*?\n\}/g, "");
    expect(body.match(/#[0-9a-f]{3,8}\b/gi) ?? []).toEqual([]);
  });
  it("describes, never advises", () => {
    expect(tsx.replace(/\.target\b/g, "")).not.toMatch(/\b(buy|sell|targets?|best)\b/i);
  });
});
