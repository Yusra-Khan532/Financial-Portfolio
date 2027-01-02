// @vitest-environment jsdom
// Forecast v2, part 6: the company report's forecast card (task #215). Everyone gets one sentence of measured accuracy in its (i), and no forecast is
// asked for anyone without forecasting. Task #724 replaced part 6's Gold-only "Tested range for FY29" line under the past-growth figures: a member with
// forecasting (Platinum, the server's gate) now sees the Forecast studio's own estimates, ranges and EPS on the card (reportForecast724.test.tsx), so
// the tests of that line were removed here; the card's own arithmetic, layout and chips for everyone else are unchanged (ForecastCard.test.tsx).
import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter } from "react-router";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import type { Financials, Table } from "../lib/api";
import { ApiError } from "../lib/api";
import { FC_RELIANCE } from "../lib/__fixtures__/forecast2Reliance";

const st = vi.hoisted(() => ({ gold: true, platinum: true, user: { id: 1 } as { id: number } | null, answer: null as unknown, calls: [] as string[] }));
vi.mock("../lib/ui", async (orig) => ({ ...(await orig<typeof import("../lib/ui")>()), useUIMaybe: () => ({ has: (t: string) => (t === "gold" && st.gold) || (t === "platinum" && st.platinum) }) }));
vi.mock("../lib/auth", async (orig) => ({ ...(await orig<typeof import("../lib/auth")>()), useAuthMaybe: () => ({ user: st.user }) }));
vi.mock("../lib/demo", async (orig) => ({ ...(await orig<typeof import("../lib/demo")>()), DEMO: false }));
vi.mock("../lib/api", async (orig) => ({ ...(await orig<typeof import("../lib/api")>()),
  apiGet: (path: string) => { st.calls.push(path); return st.answer instanceof Error ? Promise.reject(st.answer) : st.answer === "pending" ? new Promise(() => {}) : Promise.resolve(st.answer); } }));
import { ForecastCard } from "./ForecastCard";
import { InfoProvider } from "../components/Info";
import { ACCURACY } from "../lib/forecast";

// Reliance-like yearly figures, FY19 to FY26 (₹ crore): the card opens on 3Y (FY29); 1Y shows FY27 and 5Y FY31
const PL = { periods: ["FY19", "FY20", "FY21", "FY22", "FY23", "FY24", "FY25", "FY26"],
  rows: { revenue: [581000, 612000, 486000, 722000, 893000, 914000, 980000, 1076000], net_profit: [40000, 43000, 53000, 67000, 74000, 79000, 69600, 80775] } } as unknown as Table;
const fin = (pl: Table = PL, statement = "consolidated") => ({ meta: { symbol: "RELIANCE", statement }, yearly: { pl, bs: { periods: [], rows: {} }, cf: { periods: [], rows: {} } }, quarterly: { pl: { periods: [], rows: {} } } }) as unknown as Financials;
const open = (f = fin()) => render(<QueryClientProvider client={new QueryClient()}><MemoryRouter><ForecastCard f={f} /></MemoryRouter></QueryClientProvider>);

afterEach(cleanup);
beforeEach(() => { st.gold = true; st.platinum = true; st.user = { id: 1 }; st.answer = FC_RELIANCE; st.calls = []; });

describe("with forecasting (task #724): the studio's model, through the same request", () => {
  it("asks for the statement the section shows; a 403 (the plan has no forecasting) leaves the card as it was, with no range line", async () => {
    open(fin(PL, "standalone"));
    await waitFor(() => expect(st.calls).toEqual(["/api/forecast/RELIANCE?statement=standalone"]));
    cleanup(); st.calls = []; st.answer = new ApiError(403, { status: "plan_required" }); open();
    await waitFor(() => expect(screen.getByText("Arithmetic on past growth, not a forecast and not advice")).toBeTruthy());
    expect(document.querySelector(".fcst-r")).toBeNull();
    expect(screen.getAllByText(/^FY29 · At the 3-year rate/)).toHaveLength(2);
  });
});

describe("without forecasting: nothing asked, nothing shown", () => {
  it("signed in without Gold, Gold without Platinum, or signed out: no /api/forecast request, no range, no link; the same card with Platinum does ask", async () => {
    st.gold = false; st.platinum = false;
    open();
    cleanup(); st.gold = true;
    open();
    st.platinum = true; st.user = null;
    cleanup(); open();
    await new Promise((r) => setTimeout(r, 0));
    expect(st.calls.filter((c) => c.startsWith("/api/forecast"))).toEqual([]);
    expect(document.querySelector(".fcst-r")).toBeNull();
    expect(screen.queryByRole("link", { name: /Tested estimates|Forecast studio/ })).toBeNull();
    expect(screen.getAllByText(/^FY29 · At the 3-year rate/)).toHaveLength(2);
    cleanup(); st.user = { id: 1 }; open();
    await waitFor(() => expect(st.calls).toEqual(["/api/forecast/RELIANCE?statement=consolidated"]));
  });
});

describe("everyone: the (i) says how the card's arithmetic did in past tests", () => {
  it("one factual sentence with the measured misses; describes, never advises; still not a prediction", async () => {
    st.gold = false; st.platinum = false;
    render(<InfoProvider><ForecastCard f={fin()} /></InfoProvider>);   // not Gold: no router or query client needed, as before
    fireEvent.click(screen.getByRole("button", { name: /If past growth carried on/ }));
    const text = (document.querySelector(".pop") as HTMLElement).textContent ?? "";
    expect(text).toContain(ACCURACY);
    expect(ACCURACY).toContain("carrying past growth on missed profit by more than simply holding the latest year flat");
    for (const n of ["31.8%", "24.8%", "56.5%", "45.6%", "13.3%", "11.7%", "FY22 to FY26"]) expect(ACCURACY).toContain(n);
    expect(text).toContain("This is arithmetic, not a forecast: it has no range and no past error of its own.");
    expect(ACCURACY.toLowerCase()).not.toMatch(/\b(buy|sell|hold|target|avoid|accumulate|best|will grow|should)\b/);
  });
});
