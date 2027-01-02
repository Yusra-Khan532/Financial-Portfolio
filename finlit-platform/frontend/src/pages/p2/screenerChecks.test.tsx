// @vitest-environment jsdom
// Phase 2 pack 05 (switch p2_checks): the accounting checks in the Stock screener. Three chips that AND with the other filters, the "N of M" count,
// the three columns on only while a chip is on (otherwise in Columns), NEW and ⓘ beside the sortable headers, n/a for banks and finance companies with
// the footnote, saved screens and the address unchanged, and with the switch off (no `p2Checks` in the catalogue) today's screener.
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { cleanup, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { MemoryRouter, Route, Routes, useLocation } from "react-router";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import type { Catalog, MetricInfo } from "../../lib/proscreen";
import { CHIPS, withChecks } from "./ScreenerChecks";
import { InfoProvider } from "../../components/Info";
import { TIP } from "../../stock/p2/AccountingChecks";

const ui = vi.hoisted(() => ({ upgrade: vi.fn(), toast: vi.fn() }));
vi.mock("../../lib/ui", () => ({ useUI: () => ({ upgrade: ui.upgrade, toast: ui.toast, plan: "silver" }), TIER: { gold: { n: "Gold" }, silver: { n: "Silver" }, basic: { n: "Basic" } } }));
vi.mock("../../lib/auth", () => ({ limitsFor: () => ({ screens: 5 }), useAuth: () => ({ isAdmin: false, user: null }) }));
vi.mock("../../three/support", () => ({ supports3d: () => false, whenIdle: () => () => {} }));
vi.mock("../../components/screener/ChartPanel", () => ({ ChartPanel: () => null }));
import { ScreenerPro } from "../ScreenerPro";

const STATS = { min: 0, p10: 5, p25: 10, p50: 20, p75: 40, p90: 60, max: 100, n: 4000, hist: [1, 2, 3], p5: 2, p95: 80, scale: "linear" as const, hist30: Array(30).fill(1) };
const M = (key: string, label: string, o: Partial<MetricInfo> = {}): MetricInfo => ({ key, label, unit: "x", better: "lower", tier: "basic", say: `${label} explained`, digits: 1, locked: false, hidden: false, variants: null, stats: STATS, ...o });
const CHECKS = (locked = false) => ({ id: "checks", label: "Accounting checks", tier: "silver" as const, metrics: [
  M("piotroski_f", "Piotroski F", { unit: "n", better: "none", tier: "silver", digits: 0, hidden: true, p2: true, locked }),
  M("beneish_m", "Beneish M", { unit: "n", better: "none", tier: "silver", digits: 2, hidden: true, p2: true, locked }),
  M("altman_z", "Altman Z", { unit: "n", better: "none", tier: "silver", digits: 2, hidden: true, p2: true, locked })] });
const catalog = (on: boolean, locked = false): Catalog => ({
  plan: locked ? "basic" : "silver", total: 5813, withReport: 5000, updatedAt: "2026-12-09T00:00:00Z", sectors: [], industries: [], indices: [], caps: [{ name: "Large", n: 204 }],
  bands: [], limits: { rows: null, export: false }, defaultColumns: ["market_cap", "price"], standardColumns: ["market_cap"],
  groups: [
    { id: "valuation", label: "Valuation", tier: "basic", metrics: [M("pe", "P/E")] },
    { id: "size", label: "Size & price", tier: "basic", metrics: [M("market_cap", "Market cap", { unit: "Cr", better: "none" }), M("price", "Share price", { unit: "Rs", better: "none" })] },
    { id: "banks", label: "Banks & lenders", tier: "silver", metrics: [M("is_bank", "Bank or lender", { unit: "flag", tier: "silver" })] },
    ...(on ? [CHECKS(locked)] : []),
  ],
  ...(on ? { p2Checks: true } : {}),
});
type Body = { columns: string[]; filters: Record<string, { min?: number; max?: number }>; sort: { key: string; dir: string }; q?: string };
const st = vi.hoisted(() => ({ cat: null as unknown, bodies: [] as Body[] }));
const ROWS = [
  { symbol: "TCS", name: "Tata Consultancy Services", sector: "Information Technology", cap: "Large", band: null, full: true, v: { market_cap: 966065, piotroski_f: 6, beneish_m: -2.36, altman_z: 11.86, is_bank: 0 } },
  { symbol: "HDFCBANK", name: "HDFC Bank", sector: "Financial Services", cap: "Large", band: null, full: true, v: { market_cap: 1500000, piotroski_f: 5, beneish_m: null, altman_z: null, is_bank: 1 } },
  { symbol: "MEESHO", name: "Meesho", sector: "Consumer Services", cap: "Large", band: null, full: true, v: { market_cap: 80000, piotroski_f: null, beneish_m: null, altman_z: 22.97, is_bank: 0 } },
];

const Where = () => { const l = useLocation(); return <output data-testid="loc">{l.pathname + l.search}</output>; };
const mount = () => render(<QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}>
  <MemoryRouter initialEntries={["/screener"]}><Routes><Route path="/screener" element={<><ScreenerPro /><Where /></>} /></Routes></MemoryRouter></QueryClientProvider>);
const table = () => document.querySelector(".ssw-t") as HTMLElement;
const ready = () => waitFor(() => expect(table()).toBeTruthy());
const heads = () => [...table().querySelectorAll("thead tr.ssw-hd th > button[aria-label]")].map((b) => b.getAttribute("aria-label") || "");
const last = () => st.bodies.at(-1)!;
const chip = (name: string) => screen.getByRole("button", { name });

beforeEach(() => {
  st.cat = catalog(true); st.bodies = []; localStorage.clear(); ui.upgrade.mockClear(); ui.toast.mockClear();
  vi.stubGlobal("ResizeObserver", class { observe() {} unobserve() {} disconnect() {} });
  window.matchMedia = ((q: string) => ({ matches: false, media: q, addEventListener() {}, removeEventListener() {}, addListener() {}, removeListener() {}, onchange: null, dispatchEvent: () => false })) as never;
  vi.stubGlobal("fetch", vi.fn(async (url: string, init?: RequestInit) => {
    if (String(url).includes("/api/screener/catalog")) return new Response(JSON.stringify(st.cat), { status: 200 });
    if (String(url).includes("/api/screener/ready")) return new Response(JSON.stringify({ asOf: "2026-12-09T00:00:00Z", total: 5813, screens: [] }), { status: 200 });
    if (String(url).includes("/api/screener/dates")) return new Response(JSON.stringify({ prismAsOf: "2026-12-05", pricesAt: "2026-12-09T10:00:00+00:00" }), { status: 200 });
    if (!String(url).includes("/api/screener/query")) return new Response("{}", { status: 404 });
    const body = JSON.parse(String(init?.body || "{}")) as Body; st.bodies.push(body);
    const f = body.filters || {};
    const rows = ROWS.filter((r) => Object.entries(f).every(([k, rg]) => { const v = (r.v as Record<string, number | null>)[k]; return v != null && (rg.min == null || v >= rg.min) && (rg.max == null || v <= rg.max); }));
    return new Response(JSON.stringify({ total: rows.length, offset: 0, limit: 25, capped: false, columns: body.columns, took: 2,
      rows: rows.map((r) => ({ ...r, v: Object.fromEntries(body.columns.map((c) => [c, (r.v as Record<string, number | null>)[c] ?? null])) })) }), { status: 200 });
  }));
});
afterEach(cleanup);

describe("the chips (README (b))", () => {
  it("three chips, each toggles; they AND with the other filters; the count says N of M", async () => {
    mount(); await ready();
    const bar = document.getElementById("p2-fsc")!;
    expect(within(bar).getAllByRole("button").map((b) => b.textContent)).toEqual(["F-score 7 or more", "M-score below −1.78", "Z-score above 2.99"]);
    expect(bar.textContent).not.toMatch(/ of /);
    fireEvent.click(chip("Z-score above 2.99"));
    expect(chip("Z-score above 2.99").getAttribute("aria-pressed")).toBe("true");
    await waitFor(() => expect(last().filters).toEqual({ altman_z: { min: 2.991 } }));
    await waitFor(() => expect(bar.textContent).toContain("2 of 5,813"));
    fireEvent.click(chip("M-score below −1.78"));
    await waitFor(() => expect(last().filters).toEqual({ altman_z: { min: 2.991 }, beneish_m: { max: -1.781 } }));
    await waitFor(() => expect(bar.textContent).toContain("1 of 5,813"));
    fireEvent.click(chip("M-score below −1.78")); fireEvent.click(chip("Z-score above 2.99"));
    await waitFor(() => expect(bar.textContent).not.toMatch(/ of /));    // back to the first answer (the same query, from the cache)
    expect(within(bar).getAllByRole("button").every((b) => b.getAttribute("aria-pressed") === "false")).toBe(true);
  });
  it("the three columns come on with a chip, after the live columns, sortable, with NEW and ⓘ; off again with the chips", async () => {
    mount(); await ready();
    expect(heads()).toEqual(["Sort by Market cap"]);
    fireEvent.click(chip("F-score 7 or more"));
    await waitFor(() => expect(heads()).toEqual(["Sort by Market cap", "Sort by Piotroski F", "Sort by Beneish M", "Sort by Altman Z"]));
    expect(last().columns).toContain("is_bank");      // asked for, for the n/a, never shown
    const th = [...table().querySelectorAll("thead tr.ssw-hd th")].filter((h) => h.querySelector(".p2-root"));
    expect(th).toHaveLength(3);
    for (const h of th) {
      expect(h.querySelector(".p2-new")).toBeNull();   // task #660 (C10): its 14 days are over
      expect(h.querySelector(".p2-root button.info")!.getAttribute("aria-label")).toMatch(/^What is (Piotroski F|Beneish M|Altman Z)-score\?$/);   // task #660 T (08-d2): the shared (i)
    }
    fireEvent.click(th[2].querySelector("button")!);
    await waitFor(() => expect(last().sort).toEqual({ key: "altman_z", dir: "desc" }));
    fireEvent.click(chip("F-score 7 or more"));
    await waitFor(() => expect(heads()).toEqual(["Sort by Market cap"]));
  });
  it("cells: F as a badge, n/a for a bank with the footnote, – where the figures are missing", async () => {
    mount(); await ready();
    fireEvent.click(chip("F-score 7 or more")); fireEvent.click(chip("F-score 7 or more"));   // columns from the Columns menu instead
    fireEvent.click(screen.getByRole("button", { name: /^Columns/ }));
    const menu = screen.getByRole("menu");
    expect(within(menu).getByText("Accounting checks")).toBeTruthy();
    for (const n of ["Piotroski F", "Beneish M", "Altman Z"]) fireEvent.click(within(menu).getByRole("checkbox", { name: n }));
    await waitFor(() => expect(heads()).toEqual(["Sort by Market cap", "Sort by Piotroski F", "Sort by Beneish M", "Sort by Altman Z"]));
    await waitFor(() => expect(table().querySelectorAll("tbody tr[data-sym]")).toHaveLength(3));
    const cells = (sym: string) => [...table().querySelectorAll(`tbody tr[data-sym="${sym}"] td`)].slice(1, 5).map((td) => td.textContent);
    expect(cells("TCS")).toEqual([expect.any(String), "6", "−2.36", "11.86"]);
    expect(table().querySelector('tr[data-sym="TCS"] .p2-fs')!.textContent).toBe("6");
    expect(cells("HDFCBANK").slice(1)).toEqual(["5", "n/a", "n/a"]);
    expect(cells("MEESHO").slice(1)).toEqual(["–", "–", "22.97"]);
    expect(document.body.textContent).toContain("n/a: M and Z are not used for banks and finance companies.");
  });
  it("a plan without the figures: a chip asks for the plan instead", async () => {
    st.cat = catalog(true, true);
    mount(); await ready();
    fireEvent.click(chip("F-score 7 or more"));
    expect(ui.upgrade).toHaveBeenCalledWith("silver", "The accounting checks are part of every paid plan.");
    expect(chip("F-score 7 or more").getAttribute("aria-pressed")).toBe("false");
  });
  // task #660 T (08-ab2) changed one part of this: a screen saved while a chip is on keeps the chip's filter (as a number rule); links are unchanged
  it("the chips never go into the address (links are unchanged)", async () => {
    mount(); await ready();
    fireEvent.click(chip("F-score 7 or more"));
    await waitFor(() => expect(last().filters).toEqual({ piotroski_f: { min: 7 } }));
    expect(screen.getByTestId("loc").textContent).toBe("/screener");
  });
});

describe("switch off: today's screener", () => {
  it("no chips, no NEW tag, no accounting-check columns or menu group, no p2 element; the query has no check", async () => {
    st.cat = catalog(false);
    mount(); await ready();
    await new Promise((r) => setTimeout(r, 30));
    expect(document.querySelector(".p2-root, #p2-fsc, [class*='p2-']")).toBeNull();
    expect(screen.queryByRole("button", { name: "F-score 7 or more" })).toBeNull();
    fireEvent.click(screen.getByRole("button", { name: /^Columns/ }));
    expect(within(screen.getByRole("menu")).queryByText("Accounting checks")).toBeNull();
    expect(st.bodies.every((b) => !Object.keys(b.filters).some((k) => /piotroski|beneish|altman/.test(k)) && !b.columns.some((c) => /piotroski|beneish|altman|is_bank/.test(c)))).toBe(true);
  });
});

describe("withChecks", () => {
  it("adds only the chips that are on, and leaves a body without chips as it was", () => {
    const b = { filters: { pe: { max: 20 } }, columns: ["market_cap"] };
    expect(withChecks(b, [])).toBe(b);
    expect(withChecks(b, ["f7", "z"]).filters).toEqual({ pe: { max: 20 }, piotroski_f: { min: 7 }, altman_z: { min: 2.991 } });
    expect(CHIPS.map((c) => c.label)).toEqual(["F-score 7 or more", "M-score below −1.78", "Z-score above 2.99"]);
  });
});

describe("task #660 T: the accounting checks count as rules, and their (i) opens", () => {
  const mountI = () => render(<QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}><InfoProvider>
    <MemoryRouter initialEntries={["/screener"]}><Routes><Route path="/screener" element={<><ScreenerPro /><Where /></>} /></Routes></MemoryRouter></InfoProvider></QueryClientProvider>);
  const btn = (name: string) => screen.getByRole("button", { name }) as HTMLButtonElement;
  it("08-ab2 / 08-g3: with no rule the two buttons wait and say why in view; a chip alone is a rule, so Save works and keeps it", async () => {
    mount(); await ready();
    expect(btn("Save screen").disabled).toBe(true);
    expect(btn("Tell me when a company joins").disabled).toBe(true);
    const why = screen.getByTestId("ssw-saveh");
    expect(why.textContent).toBe("Add a rule first to save this screen or get messages.");
    expect(btn("Save screen").getAttribute("aria-describedby")).toBe(why.id);
    expect(btn("Save screen").getAttribute("title")).toBeNull();          // the reason was only this hover title
    fireEvent.click(chip("F-score 7 or more"));
    await waitFor(() => expect(btn("Save screen").disabled).toBe(false));
    expect(screen.queryByTestId("ssw-saveh")).toBeNull();
    fireEvent.click(btn("Save screen"));
    fireEvent.change(screen.getByLabelText("Screen name"), { target: { value: "Clean books" } });
    fireEvent.click(btn("Save"));
    const saved = JSON.parse(localStorage.getItem("finlit-saved-screens") || "[]");
    expect(saved[0].name).toBe("Clean books");
    expect(saved[0].state.ranges).toEqual({ piotroski_f: { min: 7 } });   // the chip's own filter, which the saved-screen messages read too
  });
  it("08-d2: a check column's (i) opens its explanation on a click (it had the text only in a title)", async () => {
    mountI(); await ready();
    fireEvent.click(chip("F-score 7 or more"));
    await waitFor(() => expect(heads()).toContain("Sort by Piotroski F"));
    const i = screen.getByRole("button", { name: "What is Piotroski F-score?" });
    fireEvent.click(i);
    await waitFor(() => expect(document.querySelector(".pop:not([hidden])")?.textContent).toContain(TIP.f));
    expect(last().sort.key).not.toBe("piotroski_f");                       // the click did not sort the column
  });
  it("08-ab4: Saved screens opens My screens itself (one tap), and a delete can be undone", async () => {
    mount(); await ready();
    fireEvent.click(chip("Z-score above 2.99"));
    await waitFor(() => expect(btn("Save screen").disabled).toBe(false));
    fireEvent.click(btn("Save screen"));
    fireEvent.change(screen.getByLabelText("Screen name"), { target: { value: "Strong books" } });
    fireEvent.click(btn("Save"));
    fireEvent.click(screen.getByRole("button", { name: /Saved screens/ }));
    const mine = await screen.findByRole("tab", { name: /My screens/ });
    expect(mine.getAttribute("aria-selected")).toBe("true");                // it opened on Everyday
    const before = JSON.parse(localStorage.getItem("finlit-saved-screens") || "[]").map((x: { name: string }) => x.name);
    expect(before).toContain("Strong books");
    fireEvent.click(screen.getByRole("button", { name: "Delete Strong books" }));
    expect(JSON.parse(localStorage.getItem("finlit-saved-screens") || "[]").map((x: { name: string }) => x.name)).not.toContain("Strong books");
    const undo = screen.getByTestId("xsp-undo");
    expect(undo.textContent).toContain("Deleted “Strong books”.");
    expect(ui.toast).toHaveBeenLastCalledWith("Deleted “Strong books”. Undo is under My screens.");
    fireEvent.click(within(undo).getByRole("button", { name: "Undo" }));
    expect(JSON.parse(localStorage.getItem("finlit-saved-screens") || "[]").map((x: { name: string }) => x.name)).toEqual(before);   // back in its place
    expect(screen.queryByTestId("xsp-undo")).toBeNull();
    expect(screen.getByRole("button", { name: "Delete Strong books" })).toBeTruthy();
  });
});
