// @vitest-environment jsdom
// The Mutual Fund Screener page in a DOM: one call for the counts, filters editing the address, the no-data line, honest disabled groups and the wording scan.
import { cleanup, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { MemoryRouter, Route, Routes, useLocation } from "react-router";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

const st = vi.hoisted(() => ({ calls: [] as string[] }));
const hist = (edges: number[]) => ({ edges, bins: edges.slice(1).map((_, i) => i + 1), n: 10, m: 14 });
vi.mock("../../lib/api", async (orig) => ({
  ...(await orig<typeof import("../../lib/api")>()),
  apiGet: vi.fn(async (path: string) => {
    st.calls.push(path);
    if (path.startsWith("/api/mf/filters")) {
      const numeric: Record<string, unknown> = {};
      for (const k of ["aum", "age", "r1y", "r3y", "r5y", "ter", "ter_rel", "vol3", "fall", "sharpe", "eq_pct"]) numeric[k] = hist([0, 1, 2, 5, 10]);
      return { totals: { schemes: 20, active: 18, withHistory: 10 }, amcs: [], categories: [], dataDate: "2026-10-20", screen: {
        total: 14, numeric, type: { equity: 9, debt: 5 }, subs: [{ key: "mid-cap", label: "Mid Cap", tab: "equity", n: 4 }, { key: "liquid", label: "Liquid", tab: "debt", n: 5 }], cap: { mid: 4 }, style: { active: 14, passive: 0 },
        mat: {}, struct: { open: 14 }, amcs: [{ name: "Axis Mutual Fund", n: 3 }], house: {}, plans: { Direct: 14 }, options: { Growth: 14 }, inst: { fund: 14, etf: 0 }, status: { active: 14, stopped: 0 }, fresh: {},
        aumbasis: {}, aumrank: {}, exit: {}, chk: {}, chk_each: {}, tick: { noneg36: 3 }, rk: {}, tags: [{ tag: "defence", kind: "theme", label: "Defence & Aerospace", n: 2 }], sectors: [], portfolio: { none: 4 }, cflow: {}, cstreak: {}, csize: {},
        built: { rows: 20, run: "2026-10-20", portfolioDate: "2026-09-30", flowMonth: "2026-09-01", tagged: 2, indexTagged: 0 },
        scatter: { points: [[1, "A", 10, 12], [2, "B", 12, 15], [3, "C", 8, 9]], eligible: 3, shown: 3 }, flows: [] } };
    }
    return { total: 14, page: 1, size: 50, pages: 1, dataDate: "2026-10-20", items: [{ code: 1, name: "Alpha Mid Cap Fund", amc: "Alpha Mutual Fund", category: "Equity Scheme - Mid Cap Fund", plan: "Direct", option: "Growth", optionClass: "Growth", nav: 10, navDate: "2026-10-20", change: 0.2, active: true, r1y: 5, r3y: 12, r5y: null, noReturns: null, ter: 0.6, aum: 1200, fall3y: -14, x: { risk: { vol3: 15 }, rank: { "3y": { rank: 2, of: 9 } }, ex: {}, category: {} } }] };
  }),
}));
vi.mock("../../lib/ui", () => ({ useUI: () => ({ has: () => true, upgrade: vi.fn(), toast: vi.fn() }), TIER: {} }));
import { MfScreenerPage } from "../../pages/MfScreener";

vi.stubGlobal("ResizeObserver", class { observe() {} unobserve() {} disconnect() {} });
const Where = () => <output data-testid="loc">{useLocation().search}</output>;
const mount = (at = "/funds/screener") => { const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } }); return render(<QueryClientProvider client={qc}><MemoryRouter initialEntries={[at]}><Routes><Route path="*" element={<><MfScreenerPage /><Where /></>} /></Routes></MemoryRouter></QueryClientProvider>); };
beforeEach(() => { st.calls = []; });
afterEach(cleanup);

describe("Mutual Fund Screener page", () => {
  it("asks the server once for the counts and once for the list, with no choice spelled out (every option, both statuses)", async () => {
    mount();
    await screen.findByText("Alpha Mid Cap Fund");
    const f = st.calls.filter((c) => c.startsWith("/api/mf/filters")), l = st.calls.filter((c) => c.startsWith("/api/mf?"));
    expect(f).toHaveLength(1); expect(l).toHaveLength(1);
    expect(f[0]).toContain("screen=true"); expect(f[0]).not.toContain("plans="); expect(f[0]).toContain("option=All"); expect(f[0]).toContain("status=both"); expect(l[0]).toContain("extra=true");   // task #369: nothing preselected
  });
  it("ticking a sub-category edits the address and asks again", async () => {
    mount();
    await screen.findByText("Alpha Mid Cap Fund");
    // task #740: the sub-categories are in the filter bar's "Fund type" drop-down (the table has a "Compare … Mid Cap Fund" tick box too)
    const bar = document.getElementById("fbar-mfscreen")!;
    fireEvent.click(within(bar).getByRole("button", { name: /^Fund type/ }));
    fireEvent.click(await within(bar).findByLabelText(/Mid Cap/, { selector: "input" }));
    await waitFor(() => expect(screen.getByTestId("loc").textContent).toContain("subs=mid-cap"));
    await waitFor(() => expect(st.calls.some((c) => c.includes("subs=mid-cap"))).toBe(true));
    expect(within(bar).getByRole("button", { name: "Remove Mid Cap" })).toBeTruthy();
  });
  it("a preset sets filters and shows as on; the score preset works for Gold (task #350)", async () => {
    mount();
    await screen.findByText("Alpha Mid Cap Fund");
    fireEvent.click(screen.getByRole("button", { name: /^Preset screens/ }));   // task #751 A4: the presets open on request
    const p = screen.getByRole("button", { name: /Defence and aerospace funds/ });
    fireEvent.click(p);
    await waitFor(() => expect(screen.getByTestId("loc").textContent).toContain("tags=defence"));
    expect(screen.getByRole("button", { name: /Defence and aerospace funds/ }).getAttribute("aria-pressed")).toBe("true");
    const sp = screen.getByRole("button", { name: /Mutual Fund Score 65\+/ }) as HTMLButtonElement;
    expect(sp.disabled).toBe(false); fireEvent.click(sp);
    await waitFor(() => expect(screen.getByTestId("loc").textContent).toContain("sc=total%3A65%3A"));
  });
  it("shows the no-data count; the 'Data quality and lists' group and its 'Needs a data source' list are gone (task #368)", async () => {
    mount("/funds/screener?rng=ter:0:1");
    await screen.findByText("Alpha Mid Cap Fund");
    expect(screen.getAllByText(/of/).length).toBeGreaterThan(0);
    expect(document.body.textContent).not.toMatch(/Needs a data source/);
    expect(document.body.textContent).not.toMatch(/Data quality and lists/);
  });
  it("uses no advice wording and keeps the disclaimer", async () => {
    mount();
    await screen.findByText("Alpha Mid Cap Fund");
    const text = document.body.textContent || "";
    expect(text).toMatch(/Not investment advice/);
    expect(text).not.toMatch(/\b(buy|sell|accumulate|avoid|recommended|best)\b/i);
  });
});
