// @vitest-environment jsdom
// Task #564: every FII/DII flow figure states its source and basis, and every sum over sessions says what it sums and how many sessions. November 2026
// as the server now files it: 18 sessions from NSE's provisional report, 25 and 26 Nov from NSDL (reported the next working day).
import { cleanup, render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import type { FlowDay, Flows } from "../lib/flows";
import { mixOf, mixText, srcText, sumText } from "../lib/flowsMath";
import sample from "../lib/fixtures/flows.sample.json";

const st = vi.hoisted(() => ({ data: null as unknown }));
vi.mock("../lib/flows", async (orig) => ({ ...(await orig<typeof import("../lib/flows")>()), useFlows: () => ({ data: st.data, isLoading: false, isError: false, error: null }) }));
vi.mock("../lib/ui", () => ({ useUI: () => ({ toast: vi.fn(), plan: "basic" }) }));
vi.mock("../lib/title", () => ({ useDocTitle: () => undefined }));
import { FiiDiiPage } from "./FiiDii";

const NSDL = { "2026-11-25": "2026-11-26", "2026-11-26": "2026-11-27" } as Record<string, string>;
function november(): FlowDay[] {
  const out: FlowDay[] = [];
  for (let t = Date.UTC(2026, 10, 2); t <= Date.UTC(2026, 10, 30); t += 864e5) {
    const dt = new Date(t); if (dt.getUTCDay() === 0 || dt.getUTCDay() === 6) continue;
    const d = dt.toISOString().slice(0, 10);
    if (d === "2026-11-10" || d === "2026-11-24") continue;          // exchange holidays
    const src = NSDL[d] ? "nsdl" as const : "nse" as const, rep = NSDL[d];
    out.push({ d, fii: { buy: 100, sell: 50, net: 50, src, ...(rep ? { rep } : {}) }, dii: { buy: 10, sell: 20, net: -10, src, ...(rep ? { rep } : {}) } });
  }
  return out;
}
const days = november(), n = days.length, last = days[n - 1].d;
const BASIS = "Sum of the daily net figures over 19 sessions, 2 Nov 2026 to 30 Nov 2026 (trade dates; cash market, secondary (exchange) trades only; IPO and QIP allotments are not included). FII and DII: 17 from NSE, 2 from NSDL.";
const mix = { fii: { nse: 17, nsdl: 2 }, dii: { nse: 17, nsdl: 2 } };
const payload = (): Flows => ({
  ...(sample as unknown as Flows), today: "2026-12-01", days, index: null, correlation: null,
  periods: [{ key: "month", label: "This month", from: days[0].d, to: last, days: n, fii: 50 * n, diiNet: -10 * n, fiiBuy: null, fiiSell: null, diiDays: n, common: null, mix, basis: BASIS }],
  monthly: [{ m: "2026-11", fii: 50 * n, dii: -10 * n, days: n, from: days[0].d, to: last, mix, basis: BASIS }], yearly: [{ y: "2026", fii: 50 * n, dii: -10 * n, days: n }],
  latest: { d: last, fii: days[n - 1].fii, dii: days[n - 1].dii, combinedNet: 40, fiiShareOfSelling: null, mood: "Balanced" },
  streaks: { fii: null, dii: null }, last30: { fii: null, dii: null, days: n, from: days[0].d, to: last, mix, basis: BASIS },
  coverage: { from: days[0].d, to: last, sessions: n, diiSessions: n, diiFrom: days[0].d, diiPublishedFrom: days[0].d, awaited: ["2026-12-01"], awaitedReason: "NSDL reports a session's trades on the next working day.", gaps: [] },
  bases: { nse: { label: "NSE provisional", name: "NSE", basis: "The exchanges' own report, dated by the trade day." }, nsdl: { label: "NSDL", name: "NSDL", basis: "NSDL's report, the working day after the trades." },
    manual: { label: "Entered by FinLit", name: "FinLit", basis: "Typed in." } },
  method: "Each day is a trade session. Every total is the sum of these daily net figures over the sessions it names.",
  reconcile: [{ m: "2026-11", sessions: n, from: days[0].d, to: last, fii: 50 * n, dii: -10 * n, mix, matchesNse: false, note: "17 of 19 sessions are NSE's own figures. 25 Nov 2026: FII NSDL, DII NSDL; 26 Nov 2026: FII NSDL, DII NSDL.",
    other: [{ d: "2026-11-25", fii: "nsdl", dii: "nsdl", fiiRep: "2026-11-26", diiRep: "2026-11-26", fiiNet: 50, diiNet: -10 }, { d: "2026-11-26", fii: "nsdl", dii: "nsdl", fiiRep: "2026-11-27", diiRep: "2026-11-27", fiiNet: 50, diiNet: -10 }] }],
});
beforeEach(() => { st.data = payload(); vi.stubGlobal("ResizeObserver", class { observe() {} unobserve() {} disconnect() {} }); });
afterEach(cleanup);

describe("source and basis of every flow figure (task #564)", () => {
  it("labels a day's source, and a sum's sessions, dates and sources", () => {
    expect(srcText(days[0].fii)).toBe("NSE provisional");
    expect(srcText(days.find((d) => d.d === "2026-11-25")!.fii)).toBe("NSDL, reported 26 Nov 2026");
    expect(srcText({ buy: null, sell: null, net: null, src: "nse" })).toBe("");             // no figure, no label
    expect(srcText({ buy: 1, sell: 0, net: 1 })).toBe("");                                   // an older payload says nothing: no invented label
    expect(mixText(mixOf(days))).toBe("17 NSE provisional, 2 NSDL");
    expect(mixText({ fii: { nse: 3 }, dii: { nsdl: 3 } })).toBe("FII 3 NSE provisional; DII 3 NSDL");
    expect(sumText(days)).toBe("Sum of 19 sessions, 2 Nov to 30 Nov 2026 · 17 NSE provisional, 2 NSDL");
    expect(sumText([])).toBe("");
  });
  it("on the page: the latest figures, the 30-session card, the day table, the monthly cells, periods and the month check", () => {
    const { container } = render(<MemoryRouter><FiiDiiPage /></MemoryRouter>);
    const text = container.textContent ?? "";
    expect(text).toContain("Source: NSE provisional");                                      // latest session, each side
    expect(text).toContain("Sum of 19 sessions, 2 Nov to 30 Nov 2026 · 17 NSE provisional, 2 NSDL");   // what the 30-session card sums
    expect(text).toContain("Not shown yet: 1 Dec 2026. NSDL reports a session's trades on the next working day.");
    expect(text).toContain("NSDL, reported 27 Nov 2026");                                   // the day table names the NSDL session's report day
    expect(container.querySelector('td[title*="Nov 2026: net buying"]')!.getAttribute("title")).toContain(BASIS);
    expect(screen.getByText("Month check against NSE")).toBeTruthy();
    expect(text).toContain("17 of 19 NSE");
    expect(text).toContain("Each day is a trade session.");
    expect(text).toContain("NSE provisional: The exchanges' own report, dated by the trade day.");
    expect(text).toMatch(/This month.*19 sessions · 17 NSE provisional, 2 NSDL/);
    expect(text).not.toMatch(/\b(buy now|sell now|target price|best)\b/i);
  });
  it("a streak card says what its sum adds up", () => {
    st.data = { ...payload(), streaks: { fii: { side: "buying", days: 3, since: "2026-11-26", sum: 150, velocity: 50, basis: "Sum of the FII daily net figures over 3 sessions" }, dii: null } };
    const { container } = render(<MemoryRouter><FiiDiiPage /></MemoryRouter>);
    const line = [...container.querySelectorAll(".fl-st .fl-srcl")].map((e) => e.textContent);
    expect(line).toContain("Sum of FII net, cash market · 2 NSE provisional, 1 NSDL");       // 26 Nov (NSDL), 27 and 30 Nov (NSE)
    expect(line.filter((t) => t?.startsWith("Sum of DII net"))).toEqual([]);                // no DII streak, no line
    expect([...container.querySelectorAll(".fl-st .fl-srcl")].some((e) => e.getAttribute("title")?.includes("FII daily net figures over 3 sessions"))).toBe(true);
  });
  it("an older payload without sources still renders, with no invented labels", () => {
    const old = payload() as Partial<Flows>;
    delete old.bases; delete old.method; delete old.reconcile;
    old.days = days.map((d) => ({ d: d.d, fii: { buy: d.fii.buy, sell: d.fii.sell, net: d.fii.net }, dii: { buy: 10, sell: 20, net: -10 } }));
    old.latest = { ...old.latest!, fii: old.days[n - 1].fii, dii: old.days[n - 1].dii };
    st.data = old;
    const { container } = render(<MemoryRouter><FiiDiiPage /></MemoryRouter>);
    expect(container.textContent).not.toContain("Source:");
    expect(screen.queryByText("Month check against NSE")).toBeNull();
  });
});
