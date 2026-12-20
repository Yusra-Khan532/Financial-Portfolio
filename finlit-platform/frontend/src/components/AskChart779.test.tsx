// @vitest-environment jsdom
// Task #779 (FinLit AI plan D17): charts in answers, drawn from the figures the answer's own tools returned (the server's `charts` event), with
// their source and date. Checked here: a broken event draws nothing; the chart shows exactly the figures sent (the table view lists them, a gap
// says "not available"); a legend for two or more series; the source, date and company page under it; a tooltip on hover; in the panel, the
// chart sits under its answer.
import { act, cleanup, fireEvent, render, screen, within } from "@testing-library/react";
import { MemoryRouter } from "react-router";
import { afterEach, beforeAll, describe, expect, it, vi } from "vitest";
import { axis, fmtValue, safeCharts } from "../lib/askCharts";
import { AskChart } from "./AskChart";
import { Assistant, OPEN_AI } from "./Assistant";

const ai = vi.hoisted(() => ({ runs: [] as unknown[][] }));
vi.mock("../lib/api", async (orig) => ({ ...(await orig<typeof import("../lib/api")>()), apiGet: async () => ({ fields: [], rows: [["TCS", "Tata Consultancy Services Ltd", null, 1]] }) }));
vi.mock("../lib/auth", async (orig) => ({ ...(await orig<typeof import("../lib/auth")>()), useAuth: () => ({ user: { id: "u1" }, plan: "gold", planKey: "gold", seesAll: false }) }));
vi.mock("../lib/askAi", async (orig) => ({ ...(await orig<typeof import("../lib/askAi")>()),
  useAskQuota: () => ({ data: { enabled: true, signedIn: true, limit: 100, used: 1, left: 99, resets: "2027-01-01" } }),
  askAi: async (_q: string, _h: unknown, _s: unknown, on: (e: unknown) => void) => { (ai.runs.shift() ?? []).forEach(on); } }));
vi.mock("@tanstack/react-query", async (orig) => ({ ...(await orig<typeof import("@tanstack/react-query")>()), useQueryClient: () => ({ invalidateQueries: async () => {} }) }));
beforeAll(() => { Element.prototype.scrollIntoView = () => {}; });
afterEach(() => { cleanup(); ai.runs = []; });

const FIN = { id: "fin-TCS-quarterly", kind: "bar", title: "TCS: Revenue and net profit, quarterly", unit: "₹ Cr", x: ["Sep 2025", "Dec 2025", "Mar 2026", "Jun 2026", "Sep 2026"],
  series: [{ name: "Revenue", values: [64259, 65361, 64479, 63437, 65799] }, { name: "Net profit", values: [12075, 10657, 12224, 12760, null] }],
  source: "FinLit's company page, financials (consolidated)", asOf: "2026-09-30", link: "/stocks/TCS" };
const PX = { id: "px-TCS", kind: "line", title: "TCS: share price, daily close", unit: "₹", x: ["2026-12-15", "2026-12-16", "2026-12-17"],
  series: [{ name: "Close", values: [3120.5, 3098, 3139] }], source: "FinLit's company page, price history", asOf: "2026-12-17", link: "/stocks/TCS" };

describe("the charts event is checked before anything is drawn", () => {
  it("keeps good charts, at most two", () => {
    expect(safeCharts({ charts: [FIN, PX, PX] }).map((c) => c.id)).toEqual(["fin-TCS-quarterly", "px-TCS"]);
  });
  it("draws nothing from a broken chart", () => {
    expect(safeCharts({ charts: [{ ...FIN, kind: "pie" }] })).toEqual([]);
    expect(safeCharts({ charts: [{ ...FIN, x: ["a", "b"] }] })).toEqual([]);
    expect(safeCharts({ charts: [{ ...FIN, series: [{ name: "Revenue", values: [1, 2] }] }] })).toEqual([]);             // not as long as the periods
    expect(safeCharts({ charts: [{ ...FIN, series: [{ name: "Revenue", values: [1, "2", null, null, true] }] }] })).toEqual([]);   // fewer than three figures
    expect(safeCharts({ charts: [{ ...FIN, source: "" }] })).toEqual([]);                                                // no source, no chart
    expect(safeCharts({ charts: [{ ...FIN, link: "https://elsewhere.example/x" }] })[0].link).toBeNull();               // only this site's pages
    expect(safeCharts(null)).toEqual([]);
  });
  it("writes each figure in the unit it came with, and the axis covers every figure", () => {
    expect(fmtValue(65799, "₹ Cr")).toBe("₹65,799 Cr");
    expect(fmtValue(3120.5, "₹")).toBe("₹3,120.5");
    expect(fmtValue(-4.25, "%")).toBe("−4.25%");
    expect(fmtValue(null, "%")).toBe("not available");
    const a = axis([10657, 65799], true);
    expect(a.min).toBe(0);
    expect(a.max).toBeGreaterThanOrEqual(65799);
    expect(a.ticks.length).toBeGreaterThanOrEqual(3);
  });
});

describe("the chart", () => {
  it("shows the figures sent, a legend, the source and date, and the company page", () => {
    render(<MemoryRouter><AskChart chart={safeCharts({ charts: [FIN] })[0]} /></MemoryRouter>);
    const fig = screen.getByRole("figure", { name: FIN.title });
    expect(within(fig).getByRole("list", { name: "Series" }).textContent).toBe("RevenueNet profit");
    expect(fig.querySelectorAll(".achart-bar").length).toBe(9);                                 // 5 + 4: the gap is a gap
    const rows = within(fig).getAllByRole("row").map((r) => r.textContent);
    expect(rows[0]).toBe("PeriodRevenueNet profit");
    expect(rows[5]).toBe("Sep 2026₹65,799 Crnot available");
    const src = fig.querySelector(".achart-src")!.textContent!;
    expect(src).toContain("Source: FinLit's company page, financials (consolidated), as of 30 Sep 2026.");
    expect(src).toContain("Drawn from the figures FinLit read for this answer.");
    expect(within(fig).getByRole("link", { name: "Open the company page" }).getAttribute("href")).toBe("/stocks/TCS");
  });
  it("one series needs no legend; a hover shows the period and its figure", () => {
    render(<MemoryRouter><AskChart chart={safeCharts({ charts: [PX] })[0]} /></MemoryRouter>);
    const fig = screen.getByRole("figure", { name: PX.title });
    expect(within(fig).queryByRole("list", { name: "Series" })).toBeNull();
    const hit = fig.querySelector(".achart-hit") as SVGRectElement;
    hit.getBoundingClientRect = () => ({ left: 0, width: 300, top: 0, height: 100, right: 300, bottom: 100, x: 0, y: 0, toJSON: () => ({}) });
    fireEvent.mouseMove(hit, { clientX: 299 });
    expect(within(fig).getByRole("status").textContent).toBe("17 Dec 2026₹3,139");
    fireEvent.mouseLeave(hit);
    expect(within(fig).queryByRole("status")).toBeNull();
  });
});

describe("in the panel", () => {
  it("draws the answer's charts under it", async () => {
    ai.runs = [[{ type: "meta", limit: 100, used: 2, left: 98, resets: "2027-01-01", cached: false }, { type: "text", text: "TCS's revenue was ₹65,799 Cr." },
      { type: "charts", charts: [FIN] }, { type: "done", disclaimer: "Information only, not investment advice.", sources: ["get_financials"] }]];
    render(<MemoryRouter initialEntries={["/"]}><Assistant /></MemoryRouter>);
    act(() => { dispatchEvent(new Event(OPEN_AI)); });
    const box = screen.getByLabelText("Your question for FinLit AI");
    fireEvent.change(box, { target: { value: "How have TCS's revenue and profit moved?" } });
    await act(async () => { fireEvent.submit(box.closest("form")!); });
    const fig = screen.getByRole("figure", { name: FIN.title });
    expect(fig.closest(".bub")?.textContent).toContain("TCS's revenue was ₹65,799 Cr.");
  });
});
