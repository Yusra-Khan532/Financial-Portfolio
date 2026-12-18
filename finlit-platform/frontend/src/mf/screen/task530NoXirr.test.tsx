// @vitest-environment jsdom
// Task #530 (team, 5 Dec 2026): "remove xirr from mutual fund screener and it shall only be visibile in mf portfolio".
// The screener showed XIRR in four places: the SIP 3 yrs (XIRR) and SIP 5 yrs (XIRR) columns (task #484), the "SIP return (XIRR)" filter under Returns, the
// two "SIP return" sorts, and the words "sip xirr" that "Find a filter" matched. All four are gone. An old link or a screen saved in this browser that still
// asks for them opens the rest of its filters, with a clean address bar and one short message. The MF portfolio's XIRR is not touched (its own tests).
import { cleanup, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { MemoryRouter, Route, Routes, useLocation } from "react-router";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

const st = vi.hoisted(() => ({ calls: [] as string[], toast: [] as string[] }));
const ROW = (code: number, name: string) => ({ code, name, amc: "Alpha Mutual Fund", category: "Equity Scheme - Mid Cap Fund", plan: "Direct", option: "Growth", optionClass: "Growth", nav: 10,
  navDate: "2026-10-20", change: 0.2, active: true, r1y: 5, r3y: 12, r5y: 13, sip3y: 11.42, sip5y: 14.07, noReturns: null, ter: 0.6, aum: 1200, fall3y: -14, x: { risk: { vol3: 15 }, rank: {}, ex: {}, category: {} } });
const hist = { edges: [0, 5, 10, 15], bins: [1, 1, 1], n: 3, m: 3 };
vi.mock("../../lib/api", async (orig) => ({
  ...(await orig<typeof import("../../lib/api")>()),
  apiGet: vi.fn(async (path: string) => {
    st.calls.push(path);
    if (path.startsWith("/api/mf/scores")) return { locked: true, total: 0, items: [] };
    // the server still sends the SIP histograms (the API is shared with the Mutual funds list); the screener must not show them
    if (path.startsWith("/api/mf/filters")) return { totals: { schemes: 2, active: 2, withHistory: 2 }, amcs: [], categories: [], dataDate: "2026-10-20", screen: {
      total: 2, numeric: { r1y: hist, r3y: hist, r5y: hist, sip3y: hist, sip5y: hist }, type: { equity: 2 }, subs: [], cap: {}, style: {}, mat: {}, struct: {}, amcs: [], house: {}, plans: { Direct: 2 },
      options: {}, inst: {}, status: { active: 2, stopped: 0 }, fresh: {}, aumbasis: {}, aumrank: {}, exit: {}, chk: {}, chk_each: {}, tick: {}, rk: {}, tags: [], sectors: [], portfolio: {}, cflow: {},
      cstreak: {}, csize: {}, built: { rows: 2, run: "2026-10-20", portfolioDate: null, flowMonth: null, tagged: 0, indexTagged: 0 }, scatter: { points: [], eligible: 0, shown: 0 }, flows: [] } };
    return { total: 2, page: 1, size: 50, pages: 1, dataDate: "2026-10-20", items: [ROW(1, "Alpha Mid Cap Fund"), ROW(2, "Beta Fund")] };
  }),
}));
vi.mock("../../lib/ui", () => ({ useUI: () => ({ has: () => true, upgrade: vi.fn(), toast: (m: string) => st.toast.push(m) }), TIER: {} }));
import { MfScreenerPage } from "../../pages/MfScreener";
import { DEFAULTS, XIRR_GONE_NOTE, asksForXirr, parseQuery, queryToParams, storeSaved } from "../../lib/mfScreen";
import { NUM, NUM_BY, SORTS } from "../../lib/mfScreenDefs";
import { GROUPS, findGroup } from "./Panel";
import { BASE_COLS, columnsFor } from "./Results";
// task #660 part S: a heading now holds its i (an "i" button) and, for a phone, an aria-hidden short word; the heading's name is the rest
const headText = (th: Element) => { const c = th.cloneNode(true) as Element; c.querySelectorAll(".info, [aria-hidden=true]").forEach((x) => x.remove()); return c.textContent!; };

vi.stubGlobal("ResizeObserver", class { observe() {} unobserve() {} disconnect() {} });
vi.stubGlobal("matchMedia", (q: string) => ({ matches: false, media: q, addEventListener() {}, removeEventListener() {} }));
const Where = () => <output data-testid="loc">{useLocation().search}</output>;
const mount = (at = "/funds/screener") => { const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  return render(<QueryClientProvider client={qc}><MemoryRouter initialEntries={[at]}><Routes><Route path="/funds/screener" element={<><MfScreenerPage /><Where /></>} /></Routes></MemoryRouter></QueryClientProvider>); };
beforeEach(() => { st.calls = []; st.toast = []; try { localStorage.clear(); } catch { /* none */ } });
afterEach(cleanup);
const OLD = "plans=Direct&rng=sip3y:12:&rng=r1y:5:&nd=sip3y&sort=sip5y&dir=asc";

describe("task #530: no XIRR on the Mutual Fund Screener", { timeout: 20000 }, () => {   // the page tests mount the whole screener: room for a busy test machine
  it("no SIP (XIRR) column, filter or sort is defined for the screener", () => {
    expect(BASE_COLS.map((c) => c.id)).toEqual(["r1y", "r3y", "r5y", "ter", "aum", "vol3", "fall", "rank3"]);
    expect(BASE_COLS.map((c) => `${c.label} ${c.hint}`).join(" ")).not.toMatch(/XIRR|SIP/i);
    expect(NUM_BY.sip3y).toBeUndefined(); expect(NUM_BY.sip5y).toBeUndefined();
    expect(NUM.map((n) => `${n.label} ${n.hint ?? ""}`).join(" ")).not.toMatch(/XIRR|SIP/i);
    expect(SORTS.map((s) => `${s.v} ${s.label}`).join(" ")).not.toMatch(/sip|XIRR/i);
  });
  it("'Find a filter' no longer leads to a SIP or XIRR filter", () => {
    expect(GROUPS.map((g) => g.words).join(" ")).not.toMatch(/\bxirr\b|\bsip\b/i);
    expect(findGroup("xirr")).toBeNull(); expect(findGroup("sip")).toBeNull();
    expect(findGroup("3 years")?.id).toBe("returns");   // the other return words still find Returns
  });
  it("an old link keeps its other filters: the SIP range, its 'no data' tick and the SIP sort are left out, and the sort takes the default direction", () => {
    const q = parseQuery(new URLSearchParams(OLD));
    expect(q.rng).toEqual({ r1y: ["5", ""] });
    expect(q.nd).toEqual([]);
    expect([q.sort, q.dir]).toEqual([DEFAULTS.sort, DEFAULTS.dir]);
    expect(q.plans).toEqual(["Direct"]);
    expect(queryToParams(q).toString()).toBe("plans=Direct&rng=r1y%3A5%3A");
    expect(columnsFor(q).map((c) => c.id)).not.toContain("f:sip3y");
    expect(asksForXirr(new URLSearchParams(OLD))).toBe(true);
    expect(asksForXirr(new URLSearchParams("sort=sip3y"))).toBe(true);
    expect(asksForXirr(new URLSearchParams("nd=r1y,sip5y"))).toBe(true);
    expect(asksForXirr(new URLSearchParams("plans=Direct&rng=r1y:5:&sort=r3y"))).toBe(false);
  });
  it("the page: no XIRR or SIP column, sort or Returns filter, though the rows and the server still carry the SIP figures", async () => {
    mount(); await screen.findAllByText("Alpha Mid Cap Fund");
    const heads = [...document.querySelectorAll(".mfs-table thead th")].map((th) => headText(th).replace(/[▲▼]/g, "").trim());
    expect(heads.slice(1)).toEqual(["Mutual Fund Score", "NAV", "1 year", "3 yrs a year", "5 yrs a year", "Expense", "Size", "Volatility 3 yrs", "Biggest fall", "Rank 3 yrs"]);
    expect(document.querySelector(".mfs-table")!.textContent).not.toMatch(/11\.4%|14\.1%/);
    fireEvent.click(screen.getByRole("button", { name: /^Sort: fund size, largest first/i }));
    const items = within(screen.getByRole("menu", { name: "Sort by" })).getAllByRole("menuitemradio").map((b) => b.textContent!);
    expect(items.join(" ")).not.toMatch(/SIP|XIRR/);
    fireEvent.click(within(document.getElementById("fbar-mfscreen")!).getByRole("button", { name: /^Returns/ }));   // task #740: the filter bar's Returns drop-down
    await waitFor(() => expect(document.body.textContent).toMatch(/Against category median/));
    expect(document.body.textContent).not.toMatch(/XIRR|SIP return/);
    expect(st.calls.filter((c) => /sip[35]y/.test(c))).toEqual([]);   // nothing asks the server for a SIP filter or sort
  });
  it("an old link (or a saved screen) that asks for XIRR: the rest opens, the address bar is cleaned and one message says why", async () => {
    mount("/funds/screener?" + OLD); await screen.findAllByText("Alpha Mid Cap Fund");
    await waitFor(() => expect(screen.getByTestId("loc").textContent).toBe("?plans=Direct&rng=r1y%3A5%3A"));
    expect(st.toast).toEqual([XIRR_GONE_NOTE]);
    expect(XIRR_GONE_NOTE).not.toMatch(/\b(buy|sell|hold|best)\b/i);
    expect(screen.getByRole("button", { name: /^Remove .*1 year/i })).toBeTruthy();   // the 1-year filter is kept as a pill (task #740: the shared bar's)
    expect(st.calls.filter((c) => /sip[35]y/.test(c))).toEqual([]);
  });
  it("a saved screen from before the change opens the same way", async () => {
    storeSaved([{ name: "My SIP screen", query: "rng=sip5y:10:&plans=Direct" }]);
    mount(); await screen.findAllByText("Alpha Mid Cap Fund");
    fireEvent.click(screen.getByRole("button", { name: /^Preset screens/ }));   // task #751 A4: the presets open on request
    fireEvent.click(screen.getByRole("button", { name: "My SIP screen" }));
    await waitFor(() => expect(screen.getByTestId("loc").textContent).toBe("?plans=Direct"));
    expect(st.toast).toEqual([XIRR_GONE_NOTE]);
  });
});
