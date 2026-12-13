// @vitest-environment jsdom
// Forecast v2, part 6: the company report's forecast card (task #215) gains, for signed-in Gold users only, the tested range of its chosen year from
// GET /api/forecast/{symbol} (the statement section 06 shows), and a link to the tested estimates. Everyone gets one sentence of measured accuracy in
// its (i). The card's own arithmetic, layout and chips are unchanged (ForecastCard.test.tsx).
import { cleanup, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { MemoryRouter } from "react-router";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import type { Financials, Table } from "../lib/api";
import { ApiError } from "../lib/api";
import { FC_RELIANCE, FC_UNCALIBRATED } from "../lib/__fixtures__/forecast2Reliance";

const st = vi.hoisted(() => ({ gold: true, user: { id: 1 } as { id: number } | null, answer: null as unknown, calls: [] as string[] }));
vi.mock("../lib/ui", async (orig) => ({ ...(await orig<typeof import("../lib/ui")>()), useUIMaybe: () => ({ has: (t: string) => t === "gold" && st.gold }) }));
vi.mock("../lib/auth", async (orig) => ({ ...(await orig<typeof import("../lib/auth")>()), useAuthMaybe: () => ({ user: st.user }) }));
vi.mock("../lib/demo", async (orig) => ({ ...(await orig<typeof import("../lib/demo")>()), DEMO: false }));
vi.mock("../lib/api", async (orig) => ({ ...(await orig<typeof import("../lib/api")>()),
  apiGet: (path: string) => { st.calls.push(path); return st.answer instanceof Error ? Promise.reject(st.answer) : st.answer === "pending" ? new Promise(() => {}) : Promise.resolve(st.answer); } }));
import { ForecastCard } from "./ForecastCard";
import { InfoProvider } from "../components/Info";
import { ACCURACY, testedFor } from "../lib/forecast";

// Reliance-like yearly figures, FY19 to FY26 (₹ crore): the card opens on 3Y (FY29); 1Y shows FY27 and 5Y FY31
const PL = { periods: ["FY19", "FY20", "FY21", "FY22", "FY23", "FY24", "FY25", "FY26"],
  rows: { revenue: [581000, 612000, 486000, 722000, 893000, 914000, 980000, 1076000], net_profit: [40000, 43000, 53000, 67000, 74000, 79000, 69600, 80775] } } as unknown as Table;
const fin = (pl: Table = PL, statement = "consolidated") => ({ meta: { symbol: "RELIANCE", statement }, yearly: { pl, bs: { periods: [], rows: {} }, cf: { periods: [], rows: {} } }, quarterly: { pl: { periods: [], rows: {} } } }) as unknown as Financials;
const open = (f = fin()) => render(<QueryClientProvider client={new QueryClient()}><MemoryRouter><ForecastCard f={f} /></MemoryRouter></QueryClientProvider>);
const ranges = () => [...document.querySelectorAll(".fcst-r")].map((e) => e.textContent);
const chip = (half: number, span: string) => within(screen.getAllByRole("group")[half]).getByRole("button", { name: new RegExp(`^${span}`) });

afterEach(cleanup);
beforeEach(() => { st.gold = true; st.user = { id: 1 }; st.answer = FC_RELIANCE; st.calls = []; });

describe("Gold: the tested range of the card's year", () => {
  it("asks for the statement section 06 shows, shows the range of the year the card reads, and follows the chips", async () => {
    open();
    await waitFor(() => expect(ranges()).toHaveLength(2));
    expect(st.calls).toEqual(["/api/forecast/RELIANCE?statement=consolidated"]);
    expect(ranges()).toEqual(["Tested range for FY29: ₹9.92 L–34.11 L Cr", "Tested range for FY29: ₹83,451–2.77 L Cr"]);   // opens on 3Y
    fireEvent.click(chip(0, "1Y"));
    expect(ranges()).toEqual(["Tested range for FY27: ₹10.05 L–13.70 L Cr", "Tested range for FY27: ₹75,892–1.08 L Cr"]);
    fireEvent.click(chip(1, "3Y"));
    expect(ranges()).toEqual(["Tested range for FY29: ₹9.92 L–34.11 L Cr", "Tested range for FY29: ₹83,451–2.77 L Cr"]);
    // each range line sits under its own half's figure and years, above the chips
    const rev = screen.getByText("Revenue (Forecast)").parentElement as HTMLElement;
    expect(rev.querySelector(".fcst-y + .fcst-r + .fcst-chips")).not.toBeNull();
    expect(screen.getAllByText(/^FY29 · At the 3-year rate \(FY23 to FY26\)$/)).toHaveLength(2);   // the card's own figures as before
    expect(screen.getByText(/₹12\.97 L Cr/)).toBeTruthy();
  });
  it("links to the tested estimates on the forecasting page, opening on Statistical models (tested)", async () => {
    open();
    const a = screen.getByRole("link", { name: /Tested estimates/ });
    expect(a.getAttribute("href")).toBe("/outlook/RELIANCE?model=stat");
    expect(a.closest(".fcst-n")!.textContent).toContain("If past growth carried on · Not a prediction");
    await waitFor(() => expect(ranges()).toHaveLength(2));
  });
  it("standalone accounts in section 06: asks for standalone", async () => {
    open(fin(PL, "standalone"));
    await waitFor(() => expect(st.calls).toEqual(["/api/forecast/RELIANCE?statement=standalone"]));
  });
});

describe("a year without a range shows no numbers", () => {
  it("a point the API gives no range (5 years: too wide) says why, without any figure", async () => {
    open();
    await waitFor(() => expect(ranges()).toHaveLength(2));
    fireEvent.click(chip(0, "5Y"));
    expect(ranges()).toEqual(["No tested range for FY31: past estimates this far ahead missed by too much for a useful range.",
      "No tested range for FY31: past estimates this far ahead missed by too much for a useful range."]);
    for (const e of document.querySelectorAll(".fcst-r")) { expect(e.textContent).not.toMatch(/₹|\d{2},\d|\bL\b/); expect(e.querySelector("b")).toBeNull(); }
  });
  it("before the first accuracy run: the reason, no range", async () => {
    st.answer = FC_UNCALIBRATED;
    open();
    await waitFor(() => expect(ranges()).toHaveLength(2));
    expect(ranges()[0]).toBe("No tested range for FY29: the range appears after tonight's accuracy test has run.");
    expect(document.querySelector(".fcst-r b")).toBeNull();
  });
  it("the card's year is not among the API's points: nothing, never another year's range", async () => {
    const pl = { ...PL, periods: PL.periods.slice(0, -1), rows: { revenue: PL.rows.revenue.slice(0, -1), net_profit: PL.rows.net_profit.slice(0, -1) } } as unknown as Table;   // latest FY25: 1Y reads FY26
    open(fin(pl));
    await waitFor(() => expect(st.calls).toHaveLength(1));
    fireEvent.click(chip(0, "1Y"));
    await new Promise((r) => setTimeout(r, 0));
    expect(document.querySelector(".fcst-r")).toBeNull();
    expect(testedFor(FC_RELIANCE.kinds.revenue.annual, "FY26")).toBeNull();
    expect(testedFor({ ...FC_RELIANCE.kinds.revenue.annual, available: false }, "FY27")).toBeNull();
    expect(testedFor(FC_RELIANCE.kinds.revenue.annual, undefined)).toBeNull();
  });
});

describe("loading and errors add nothing", () => {
  it("while loading: no range line, the card as for everyone", () => {
    st.answer = "pending";
    open();
    expect(document.querySelector(".fcst-r")).toBeNull();
    expect(screen.getAllByText(/^FY29 · At the 3-year rate/)).toHaveLength(2);
  });
  it("a 403 (or any error): nothing extra", async () => {
    st.answer = new ApiError(403, { status: "plan_required" });
    open();
    await waitFor(() => expect(st.calls).toHaveLength(1));
    await new Promise((r) => setTimeout(r, 0));
    expect(document.querySelector(".fcst-r")).toBeNull();
  });
});

describe("not Gold: nothing asked, nothing shown", () => {
  it("signed in without Gold, or Gold signed out: no /api/forecast request, no range, no link; the same card with Gold does ask", async () => {
    st.gold = false;
    open();
    st.gold = true; st.user = null;
    cleanup(); open();
    await new Promise((r) => setTimeout(r, 0));
    expect(st.calls.filter((c) => c.startsWith("/api/forecast"))).toEqual([]);
    expect(document.querySelector(".fcst-r")).toBeNull();
    expect(screen.queryByRole("link", { name: /Tested estimates/ })).toBeNull();
    expect(screen.getAllByText(/^FY29 · At the 3-year rate/)).toHaveLength(2);
    cleanup(); st.user = { id: 1 }; open();
    await waitFor(() => expect(st.calls).toEqual(["/api/forecast/RELIANCE?statement=consolidated"]));
  });
});

describe("everyone: the (i) says how the card's arithmetic did in past tests", () => {
  it("one factual sentence with the measured misses; describes, never advises; still not a prediction", async () => {
    st.gold = false;
    render(<InfoProvider><ForecastCard f={fin()} /></InfoProvider>);   // not Gold: no router or query client needed, as before
    fireEvent.click(screen.getByRole("button", { name: /Forecast/ }));
    const text = (document.querySelector(".pop") as HTMLElement).textContent ?? "";
    expect(text).toContain(ACCURACY);
    expect(ACCURACY).toContain("carrying past growth on missed profit by more than simply holding the latest year flat");
    for (const n of ["31.8%", "24.8%", "56.5%", "45.6%", "13.3%", "11.7%", "FY22 to FY26"]) expect(ACCURACY).toContain(n);
    expect(text).toContain("it is not a prediction or a recommendation");
    expect(ACCURACY.toLowerCase()).not.toMatch(/\b(buy|sell|hold|target|avoid|accumulate|best|will grow|should)\b/);
  });
});
