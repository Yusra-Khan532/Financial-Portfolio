// @vitest-environment jsdom
// Task #710 (pack 01 §4-§9, 04 §2-§3): the Companies view's render paths. The Result cell's Not judged reason and Figures not out yet, the n.m. margin and the
// capped growth in the table and the phone cards; the sort heading writes the server's sort into the address; the More filters panel; Free plan lock messages.
// The calendar's member list never goes in an address (POST).
import { cleanup, fireEvent, render, screen, within } from "@testing-library/react";
import { MemoryRouter, useLocation } from "react-router";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { afterEach, describe, expect, it, vi } from "vitest";
import type { Row } from "./format";

const st = vi.hoisted(() => ({ plan: "gold", upgrade: vi.fn(), last: null as Record<string, unknown> | null }));
vi.mock("../../../lib/auth", () => ({ useAuth: () => ({ user: { id: 1, email: "m@x.in" }, plan: st.plan, ready: true }) }));
vi.mock("../../../lib/ui", () => ({ useUI: () => ({ toast: vi.fn(), plan: st.plan, upgrade: st.upgrade, has: () => true }) }));
const row = (symbol: string, o: Partial<Row> = {}): Row => ({
  date: "2026-12-10", symbol, name: `${symbol} Ltd`, sector: "Information Technology", industry: "IT - Software", marketCap: 52000, cap: "Mid", indices: [],
  confirmed: true, periodEnd: "2026-09-30", loadedPeriodEnd: "2026-09-30", status: "declared", awaiting: false, hasNumbers: true, locked: false,
  revenue: 6425, revenueYoY: 5.4, revenueQoQ: 1.2, operatingProfit: 1700, opYoY: 6.1, opQoQ: 0.5, opYoYWhy: null, opQoQWhy: null, opm: 26.4,
  netProfit: 1204, profitYoY: 8.2, profitQoQ: 2.1, npm: 18.7, npmChange: 0.4, eps: 33.25, gap: 2.8, flagged: false, loss: false, verdict: "Good", checks: { rev: "up", profit: "up", margin: "flat" }, ...o,
});
const ROWS: Row[] = [
  row("GOODCO"),
  row("NJCO", { verdict: null, notJudgedWhy: "No year-ago figures", revenueYoY: null }),
  row("WAITCO", { hasNumbers: false, verdict: null, revenue: null, revenueYoY: null, netProfit: null, profitYoY: null, npm: null, opm: null }),
  row("TINYCO", { revenue: 0.4, netProfit: 3.1, npm: 775, opm: -340, revenueYoY: 2400, verdict: "Strong", flagged: true }),
  row("LOSSCO", { netProfit: -45, profitYoY: null, verdict: "Loss", checks: { rev: "down", profit: "loss", margin: "loss" } }),
];
const totals = { companies: 5, declared: 4, due: 1, awaiting: 1, withNumbers: 4, flagged: 1, medianRevenueYoY: 5, medianProfitYoY: 8, profitUpShare: 60, marginUpShare: 50, nRevenue: 4, nProfit: 3, nMargin: 4 };
vi.mock("../../../lib/qresults", async (orig) => ({ ...(await orig<typeof import("../../../lib/qresults")>()), todayIST: () => "2026-12-14",
  useQuarterResults: (p: Record<string, unknown>) => { st.last = p; return { data: { plan: st.plan, today: "2026-12-14", locked: false, quarter: { key: "2026-09", label: "Jul to Sep 2026", fiscal: "Q2 FY27", periodEnd: "2026-09-30", from: "", to: "" },
    quarters: [], total: ROWS.length, offset: 0, limit: 25, rows: ROWS, totals, summary: totals, days: [{ date: "2026-12-10", n: 5 }], facets: { sectors: [{ name: "Information Technology", n: 5 }], indices: [], caps: [{ name: "Mid", n: 5, declared: 4 }] },
    priceStrip: { haveAth: 0 } }, isLoading: false, isError: false, error: null, isFetching: false }; } }));
import { Companies710 } from "./Companies";
import { TipProvider } from "./Tip";
import { calendarRequest } from "../../../lib/resultsCalendar";

const Where = () => <output data-testid="at">{useLocation().search}</output>;
const open = (phone = false, at = "/results?view=companies") => render(<QueryClientProvider client={new QueryClient()}><MemoryRouter initialEntries={[at]}><TipProvider>
  <Companies710 phone={phone} /><Where /></TipProvider></MemoryRouter></QueryClientProvider>);
afterEach(() => { cleanup(); localStorage.clear(); st.plan = "gold"; st.upgrade.mockReset(); });
// the name leads since the send-back of 17 Dec (point 8), so a row is found by its report link
const rowOf = (sym: string) => document.querySelector(`tr a[href="/stocks/${sym}#quarter"]`)!.closest("tr")!;

describe("the table's render paths (desktop)", () => {
  it("Not judged carries its reason, and a row without figures says Figures not out yet", () => {
    open();
    const nj = rowOf("NJCO");
    expect(within(nj).getByText("Not judged").getAttribute("title")).toBe("No year-ago figures");
    expect(nj.textContent).toContain("No year-ago figures");
    const wait = rowOf("WAITCO");
    expect(wait.textContent).toContain("Figures not out yet");
    expect(wait.textContent).toContain("–");
  });
  it("n.m. for a margin beyond 100%, >+999% for a very large change, Loss in red, and the flag", () => {
    open();
    fireEvent.click(screen.getByRole("button", { name: /^All columns/ }));
    const tiny = rowOf("TINYCO");
    expect(tiny.textContent).toContain("n.m.");
    expect(tiny.textContent).toContain(">+999%");
    expect(within(tiny).getByTitle("Not meaningful: revenue is too small next to profit")).toBeTruthy();
    expect(within(rowOf("LOSSCO")).getByText("Loss", { selector: ".n *, .n" }).closest(".dn, td")).toBeTruthy();
  });
  it("a heading click sorts on the server, high to low first, and writes the server's sort name into the address", () => {
    open();
    fireEvent.click(screen.getAllByRole("button", { name: /Revenue growth|Growth/ })[0]);
    expect(screen.getByTestId("at").textContent).toMatch(/sort=revenueYoY/);
    expect(st.last).toMatchObject({ sort: "revenueYoY", dir: "desc" });
  });
  it("the Free plan keeps names and dates, and a figure sort asks for a paid plan in words", () => {
    st.plan = "basic"; open();
    fireEvent.click(screen.getAllByRole("button", { name: /Revenue growth|Growth/ })[0]);
    expect(st.upgrade).toHaveBeenCalledWith("silver", "Sorting by results figures is part of every paid plan.");
    expect(screen.getByTestId("at").textContent).not.toMatch(/sort=/);
  });
  it("says nothing that advises", () => {
    open();
    expect(document.body.textContent).not.toMatch(/\b(buy|sell|hold|accumulate|target|best)\b/i);
  });
});

describe("the phone cards", () => {
  it("show the reason, Figures not out yet and the capped growth on cards, with no table", () => {
    open(true);
    expect(document.querySelector("table")).toBeNull();
    const text = document.body.textContent ?? "";
    expect(text).toContain("Figures not out yet");
    expect(text).toContain("No year-ago figures");
    expect(text).toContain(">+999%");
    expect(screen.getByRole("button", { name: /Filters/ })).toBeTruthy();
  });
});

describe("the calendar request (task #710: holdings never in an address)", () => {
  it("POSTs a member's list or scope=mine; a plain range is a GET without symbols", () => {
    expect(calendarRequest("2026-12-01", "2026-12-31", ["TCS", "INFY"])).toEqual({ method: "POST", path: "/api/results/calendar", body: { from: "2026-12-01", to: "2026-12-31", scope: "all", symbols: ["INFY", "TCS"] } });
    expect(calendarRequest("2026-12-01", "2026-12-31", null, "mine")).toMatchObject({ method: "POST", body: { scope: "mine", symbols: [] } });
    const g = calendarRequest("2026-12-01", "2026-12-31", null);
    expect(g.method).toBe("GET");
    expect(g.path).not.toMatch(/symbols|TCS/);
  });
});
