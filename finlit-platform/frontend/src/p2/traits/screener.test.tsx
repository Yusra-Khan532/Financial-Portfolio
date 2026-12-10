// @vitest-environment jsdom
// Phase 2, pack 03: the Stock screener takes the traits panel's filters from its link (RELEASE.md: "Needs the Stock screener to take filters from its
// link"), as an option: a visit without those names in the address is unchanged.
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { cleanup, render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter, Route, Routes, useLocation } from "react-router";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { decodeState, encodeState, EMPTY, type Catalog, type MetricInfo } from "../../lib/proscreen";
import { keepParams, notHeldBy, rangesFromLink, withTraitsLink } from "./screenerLink";

vi.mock("../../lib/ui", () => ({ useUI: () => ({ upgrade: vi.fn(), toast: vi.fn(), plan: "gold" }), TIER: { gold: { n: "Gold" }, silver: { n: "Silver" }, basic: { n: "Basic" } } }));
vi.mock("../../lib/auth", () => ({ limitsFor: () => ({ screens: 5 }), useAuth: () => ({ isAdmin: false, user: null }) }));
vi.mock("../../three/support", () => ({ supports3d: () => false, whenIdle: () => () => {} }));
import { ScreenerPro } from "../../pages/ScreenerPro";

const STATS = { min: 0, p10: 5, p25: 10, p50: 20, p75: 40, p90: 60, max: 100, n: 4000, hist: [1, 2], p5: 2, p95: 80, scale: "linear" as const, hist30: Array(30).fill(1) };
const M = (key: string, label: string, unit = "x"): MetricInfo => ({ key, label, unit, better: "none", tier: "basic", say: label, digits: 1, locked: false, hidden: false, variants: null, stats: STATS });
const CAT: Catalog = { plan: "gold", total: 5813, withReport: 5000, updatedAt: "2026-12-07T00:00:00Z", sectors: [], industries: [], indices: [], caps: [], bands: [], limits: { rows: null, export: false },
  defaultColumns: ["market_cap", "price"], standardColumns: ["market_cap"],
  groups: [{ id: "all", label: "All", tier: "basic", metrics: [M("market_cap", "Market cap", "Cr"), M("price", "Share price", "Rs"), M("pe", "P/E"), M("roce", "Return on capital employed", "%"),
    M("debt_to_equity", "Debt to equity"), M("sales_cagr_3y", "Sales growth, 3 years a year", "%")] }] };
const LINK = "?mcap_min=4580&mcap_max=31680&pe_min=54.2&pe_max=121&roce_min=13.4&de_max=0.44&sales_cagr3_min=12.7&not_held_by=rekha-jhunjhunwala";
type Body = { filters: Record<string, { min?: number; max?: number }>; not_held_by?: string };
const st = { bodies: [] as Body[], traits: 200 };

const Where = () => { const l = useLocation(); return <output data-testid="loc">{l.pathname + l.search}</output>; };
const mount = (qs = "") => render(<QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}><MemoryRouter initialEntries={["/screener" + qs]}>
  <Routes><Route path="/screener" element={<><ScreenerPro /><Where /></>} /></Routes></MemoryRouter></QueryClientProvider>);
const loc = () => screen.getByTestId("loc").textContent || "";
const last = () => st.bodies.at(-1)!;

beforeEach(() => {
  st.bodies = []; st.traits = 200; localStorage.clear();
  vi.stubGlobal("ResizeObserver", class { observe() {} unobserve() {} disconnect() {} });
  window.matchMedia = ((q: string) => ({ matches: false, media: q, addEventListener() {}, removeEventListener() {}, addListener() {}, removeListener() {}, onchange: null, dispatchEvent: () => false })) as never;
  vi.stubGlobal("fetch", vi.fn(async (url: string, init?: RequestInit) => {
    const u = String(url);
    if (u.includes("/api/screener/catalog")) return new Response(JSON.stringify(CAT), { status: 200 });
    if (u.includes("/api/screener/ready")) return new Response(JSON.stringify({ asOf: "x", total: 5813, screens: [] }), { status: 200 });
    if (u.includes("/api/screener/dates")) return new Response(JSON.stringify({ prismAsOf: null, pricesAt: null }), { status: 200 });
    if (u.includes("/api/superinvestors/rekha-jhunjhunwala/traits")) return st.traits === 200
      ? new Response(JSON.stringify({ investor: { key: "rekha-jhunjhunwala", name: "Rekha Jhunjhunwala", kind: "tracked" }, traits: { mcap_cr: {}, pe: {}, roce_pct: {}, de: {}, sales_cagr3_pct: {} }, rows: [], count: 31 }), { status: 200 })
      : new Response(JSON.stringify({ status: "not_found" }), { status: st.traits });
    if (!u.includes("/api/screener/query")) return new Response("{}", { status: 404 });
    const body = JSON.parse(String(init?.body || "{}")) as Body; st.bodies.push(body);
    return new Response(JSON.stringify({ total: 31, offset: 0, limit: 25, capped: false, columns: ["market_cap"], took: 1, rows: [] }), { status: 200 });
  }));
});
afterEach(cleanup);

describe("reading the link", () => {
  it("turns the names into the five screener ranges", () => {
    expect(rangesFromLink(new URLSearchParams(LINK))).toEqual({ market_cap: { min: 4580, max: 31680 }, pe: { min: 54.2, max: 121 }, roce: { min: 13.4 }, debt_to_equity: { max: 0.44 }, sales_cagr_3y: { min: 12.7 } });
    expect(rangesFromLink(new URLSearchParams("?pe_min=abc&q=1"))).toBeNull();
    expect(rangesFromLink(new URLSearchParams(""))).toBeNull();
    expect(notHeldBy(new URLSearchParams(LINK))).toBe("rekha-jhunjhunwala");
    expect(notHeldBy(new URLSearchParams("?not_held_by=Bad%20Slug"))).toBeNull();
  });
  it("the screener's own s= state wins, and a link without the names is left as it was", () => {
    const s = encodeState({ ...EMPTY, ranges: { pe: { max: 10 } } }, "market_cap", "desc");
    const own = decodeState(s);
    expect(withTraitsLink(new URLSearchParams(`?s=${s}&pe_min=50`), own)).toBe(own);
    const none = decodeState(null);
    expect(withTraitsLink(new URLSearchParams("?tab=x"), none)).toBe(none);
    expect(keepParams(new URLSearchParams("s=abc&cr=1"), null).toString()).toBe("s=abc&cr=1");
    expect(keepParams(new URLSearchParams(LINK.slice(1) + "&s=abc"), "rekha-jhunjhunwala").toString()).toBe("not_held_by=rekha-jhunjhunwala&s=abc");
  });
});

describe("the Stock screener opened from the panel", () => {
  it("opens with the five filters set, leaves the investor's holdings out and says so", async () => {
    mount(LINK);
    await waitFor(() => expect(st.bodies.length).toBeGreaterThan(0));
    await waitFor(() => expect(last().filters).toEqual({ market_cap: { min: 4580, max: 31680 }, pe: { min: 54.2, max: 121 }, roce: { min: 13.4 }, debt_to_equity: { max: 0.44 }, sales_cagr_3y: { min: 12.7 } }));
    expect(last().not_held_by).toBe("rekha-jhunjhunwala");
    await screen.findByText(/^Not held by Rekha Jhunjhunwala \(named holdings left out\)/);
    const note = document.querySelector(".p2-root.p2t-from")!;
    expect(note.getAttribute("data-p2")).toBe("traits");
    expect(note.textContent).toContain("From Stocks with similar traits, Rekha Jhunjhunwala.");
    expect(note.textContent).toContain("not their picks");
    // the address keeps the screen in s= and the investor in not_held_by; the link's own names are read once
    await waitFor(() => expect(loc()).toMatch(/[?&]s=/));
    expect(loc()).toContain("not_held_by=rekha-jhunjhunwala");
    expect(loc()).not.toMatch(/mcap_min|pe_min|sales_cagr3_min/);
  });

  it("without the names the screener is unchanged: no not_held_by, no Phase 2 element", async () => {
    mount("");
    await waitFor(() => expect(st.bodies.length).toBeGreaterThan(0));
    expect(st.bodies.every((b) => !("not_held_by" in b))).toBe(true);
    expect(last().filters).toEqual({});
    expect(document.querySelector(".p2-root")).toBeNull();
    expect(loc()).toBe("/screener");
  });

  it("when the part is switched off the investor is dropped (the server would not leave anything out)", async () => {
    st.traits = 404;
    mount(LINK);
    await waitFor(() => expect(document.querySelector(".p2-root")).toBeNull());
    await waitFor(() => expect(last().not_held_by).toBeUndefined());
    expect(last().filters.pe).toEqual({ min: 54.2, max: 121 });
  });
});
