// @vitest-environment jsdom
// Task #616 (pack 08): Sectors and industries. README: left, "Today's move · 22 sectors · companies above ₹100 crore": up/down bars, 5 up + 5 down then
// "Show all 22 sectors". Right: switch Sectors · Industries; your shares by Sector Pulse state vs the market; your sectors with share and state, opening to their
// industries. Chip "Sector Pulse · week to 4 Dec"; "N things to know". qa: Show all 22 sectors; Sectors/Industries switch; sector rows open.
import { cleanup, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { MemoryRouter } from "react-router";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { barW, edges, leadWords, marketMix, myIndustries, myMix, myTree, share, todayMoves, weekOf } from "../../../lib/fdSectors";
import { FD_OWN } from "../../../lib/fdLayout";
import { SectorAccess } from "../../../lib/sectorAccess";
import { NSE_SECTORS } from "../../../lib/nseTaxonomy";
import type { GroupRow, StateCode } from "../../../lib/sectors";
import type { SectorHistory } from "../../../lib/sectorHistory";
import type { Row } from "../../../lib/screener";
import type { YourGroup } from "../../../lib/yourSectors";

const read = (f: string) => readFileSync(join(__dirname, "..", "..", "..", f), "utf8");
// Today's move: one company in each NSE sector (above ₹100 crore), moves from +2.2% down by 0.2 a sector; one company under ₹100 crore that must not count.
const UNI: Row[] = NSE_SECTORS.map((s, i) => ({ symbol: "S" + i, name: s, cls_sector: s, price: 100, market_cap: 1000, change_pct: +(2.2 - i * 0.2).toFixed(2) } as unknown as Row));
UNI.push({ symbol: "TINY", name: "Tiny", cls_sector: "Power", price: 10, market_cap: 50, change_pct: 30 } as unknown as Row);
const G = (name: string, slug: string, kind: "sector" | "industry", sector: string, code: StateCode): GroupRow => ({ name, slug, kind, sector, industries: [name], date: "2026-12-04", state_code: code } as unknown as GroupRow);
const SB = { date: "2026-12-04", rows: [G("Financial Services", "financial-services", "sector", "Financial Services", "washout"), G("Information Technology", "information-technology", "sector", "Information Technology", "fading"),
  G("Oil Gas & Consumable Fuels", "oil-gas", "sector", "Oil Gas & Consumable Fuels", "washout"), G("Power", "power-s", "sector", "Power", "fading")],
  too_few_stocks: [{ name: "Diversified", slug: "diversified", kind: "sector", stocks_counted: 3 }], groups: 4, industries: 0, counts: {}, universe: {}, locked: false };
const IB = { date: "2026-12-04", rows: [G("Banks", "banks", "industry", "Financial Services", "washout"), G("Finance", "finance", "industry", "Financial Services", "fading"),
  G("IT - Software", "it-software", "industry", "Information Technology", "fading"), G("Petroleum Products", "petroleum-products", "industry", "Oil Gas & Consumable Fuels", "washout"), G("Power", "power", "industry", "Power", "fading")],
  too_few_stocks: [], groups: 5, industries: 5, counts: {}, universe: {}, locked: false };
const H = (slugs: [string, (string | null)[]][]): SectorHistory => {
  const keys = ["sold_off", "crash", "bouncing", "rising", "losing", "no_signal"] as const;
  return { date: "2026-12-04", dates: ["2026-11-27", "2026-12-04"], week_ends: [0, 1], words: {} as never, weeks: [], changed_this_week: [],
    groups: slugs.map(([slug, states]) => ({ name: slug, slug, kind: "x", states: states as never })),
    counts: Object.fromEntries(keys.map((k) => [k, [0, 1].map((i) => slugs.filter(([, s]) => s[i] === k).length)])) as never,
    insights: { mood: [], strip: [{ kind: "good", title: "2 groups turned up", text: "Banks and Power." }, { kind: "watch", title: "IT is losing steam", text: "Fewer of its stocks are rising." }] } };
};
const SH = H([["financial-services", ["losing", "sold_off"]], ["information-technology", ["losing", "losing"]], ["oil-gas", ["sold_off", "sold_off"]], ["power-s", ["sold_off", "losing"]]]);
const IH = H([["banks", ["losing", "sold_off"]], ["finance", ["losing", "losing"]], ["it-software", ["losing", "losing"]], ["petroleum-products", ["sold_off", "sold_off"]], ["power", ["sold_off", "losing"]]]);
// The member: 10 HDFCBANK at ₹1,000, 5 TCS at ₹2,000, 20 RELIANCE at ₹1,500, 10 NTPC at ₹300 (value 10,000 + 10,000 + 30,000 + 3,000 = 53,000), and XYZ with no sector.
const HOLD = [["HDFCBANK", 10], ["TCS", 5], ["RELIANCE", 20], ["NTPC", 10], ["XYZ", 7]] as const;
const PRICE: Record<string, number> = { HDFCBANK: 1000, TCS: 2000, RELIANCE: 1500, NTPC: 300, XYZ: 100 };
const MI: Record<string, string> = { HDFCBANK: "banks", TCS: "it-software", RELIANCE: "petroleum-products", NTPC: "power" };
const MS: Record<string, string> = { HDFCBANK: "financial-services", TCS: "information-technology", RELIANCE: "oil-gas", NTPC: "power-s" };
let holdings: { symbol: string; qty: number; owned?: boolean }[] = [];
const asked: string[] = [];
vi.mock("../../../lib/portfolio", async (orig) => ({ ...(await orig<typeof import("../../../lib/portfolio")>()), usePortfolio: () => ({ holdings }) }));
vi.mock("../../../lib/api", async (orig) => {
  const real = await orig<typeof import("../../../lib/api")>(), rq = await import("@tanstack/react-query");
  const QUOTES = () => ({ fields: [], rows: Object.entries(PRICE).map(([s, p]) => [s, p, 0, "2026-12-04", null, "healthy", null]), amcLogos: {}, level: "x", builtAt: 0 });
  // useSearchQuotes calls apiGet inside lib/api, which this mock does not reach, so it is stood in for too
  return { ...real, useSearchQuotes: (enabled: boolean) => rq.useQuery({ queryKey: ["search-quotes"], queryFn: async () => { asked.push("/api/search/quotes"); return QUOTES(); }, enabled }), apiGet: async (url: string) => {
    asked.push(url);
    const u = new URL(url, "http://x"), sh = u.searchParams.get("show") === "sectors";
    if (u.pathname === "/api/sectors") return sh ? SB : IB;
    if (u.pathname === "/api/sector-history") return sh ? SH : IH;
    if (u.pathname === "/api/sectors/membership") { const m = sh ? MS : MI, groups: Record<string, { slug: string }> = {}; for (const s of (u.searchParams.get("symbols") || "").split(",")) if (m[s]) groups[s] = { slug: m[s] }; return { date: "2026-12-04", groups }; }
    if (u.pathname === "/api/search/quotes") return { fields: [], rows: Object.entries(PRICE).map(([s, p]) => [s, p, 0, "2026-12-04", null, "healthy", null]), amcLogos: {}, level: "x", builtAt: 0 };
    throw new Error("unexpected " + url);
  } };
});
const { SectorsBody, SectorsTools, SECTORS_NOTE } = await import("./Sectors");
const show = (gold = true, compact = false) => render(<QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}><MemoryRouter><SectorAccess.Provider value={gold}>
  <section id="fd-sectors"><SectorsTools menu={<a href="/sectors">Open</a>} /><SectorsBody rows={UNI} asOf="2026-12-04" compact={compact} /></section></SectorAccess.Provider></MemoryRouter></QueryClientProvider>);

beforeEach(() => { holdings = HOLD.map(([symbol, qty]) => ({ symbol, qty, price: 1, date: "2025-01-01", owned: true })); asked.length = 0; try { localStorage.clear(); } catch { /* jsdom */ } });
afterEach(cleanup);

describe("task #616 pack 08 · the helpers", () => {
  it("today's move: every NSE sector, companies above ₹100 crore only, biggest rise first, with the up and down counts", () => {
    const t = todayMoves(UNI);
    expect(t.list).toHaveLength(22);
    expect(t.list[0]).toMatchObject({ sector: NSE_SECTORS[0], move: 2.2 });
    expect(t.list.find((s) => s.sector === "Power")!.move).toBeCloseTo(2.2 - NSE_SECTORS.indexOf("Power") * 0.2, 6);   // the ₹50 crore company's +30% left out
    expect([t.up, t.down]).toEqual([11, 10]);                                                                          // one sector at 0.0%: neither
    expect(t.max).toBeCloseTo(2.2, 6);
  });
  it("5 up and 5 down, or all of them; a bar's half-width scales to the largest move", () => {
    const l = Array.from({ length: 22 }, (_, i) => i);
    expect(edges(l, false)).toEqual({ top: [0, 1, 2, 3, 4], bottom: [17, 18, 19, 20, 21] });
    expect(edges(l, true).top).toHaveLength(22);
    expect(edges(l.slice(0, 9), false)).toEqual({ top: l.slice(0, 9), bottom: [] });
    expect(barW(2.2, 2.2)).toBe(50); expect(barW(-1.1, 2.2)).toBe(25); expect(barW(1, 0)).toBe(0);
  });
  it("the market by state this week and a week ago", () => {
    expect(marketMix(SB.rows, SH)).toEqual([{ key: "losing", now: 2, was: 2 }, { key: "sold_off", now: 2, was: 2 }]);
    expect(marketMix(SB.rows, undefined)).toEqual([{ key: "losing", now: 2, was: null }, { key: "sold_off", now: 2, was: null }]);
  });
  it("your shares by state, by value at the last close; the biggest state against a week ago; shares no group reads are 'Not read'", () => {
    const held = HOLD.map(([symbol, qty]) => ({ symbol, qty, price: PRICE[symbol], slug: MS[symbol] ?? null }));
    const g = (slug: string, code: StateCode, was: string | null, syms: string[]): YourGroup => {
      const s = held.filter((x) => syms.includes(x.symbol));
      return { row: SB.rows.find((r) => r.slug === slug)!, key: ({ washout: "sold_off", fading: "losing" } as const)[code as "washout"], was: was as never, shares: s, value: s.reduce((a, x) => a + x.qty * (x.price ?? 0), 0) };
    };
    const groups = [g("financial-services", "washout", "losing", ["HDFCBANK"]), g("information-technology", "fading", "losing", ["TCS"]), g("oil-gas", "washout", "sold_off", ["RELIANCE"]), g("power-s", "fading", "sold_off", ["NTPC"])];
    const m = myMix(groups, held);
    expect(m.total).toBe(53700);
    expect(m.parts).toEqual([{ key: "losing", p: 24.2 }, { key: "sold_off", p: 74.5 }, { key: "none", p: 1.3 }]);
    expect(m.lead).toEqual({ key: "sold_off", p: 75, was: 61 });   // a week ago: Oil Gas and Power were below trend (33,000 of 53,700)
    expect(leadWords(m.lead)).toBe("75% below trend, up from 61%");
    expect(leadWords({ key: "losing", p: 40, was: 40 })).toBe("40% losing steam, same as a week ago");
    expect(leadWords({ key: "losing", p: 30, was: 41 })).toBe("30% losing steam, down from 41%");
    expect(myMix([], held.map((x) => ({ ...x, price: null })))).toEqual({ parts: [], lead: null, total: 0 });
    const tree = myTree(groups, [], m.total);
    expect(tree.map((b) => [b.name, share(b.p)])).toEqual([["Oil Gas & Consumable Fuels", "56%"], ["Financial Services", "19%"], ["Information Technology", "19%"], ["Power", "5.6%"]]);
    expect(myIndustries(groups, m.total)[0].sector).toBe("Oil Gas & Consumable Fuels");
  });
  it("the week is the history's last weekly close, else the board's day", () => {
    expect(weekOf(SH, "2026-12-05")).toBe("2026-12-04");
    expect(weekOf(undefined, "2026-12-05")).toBe("2026-12-05");
    expect(weekOf(undefined, null)).toBeNull();
  });
});

describe("task #616 pack 08 · the section", () => {
  it("left: 5 up and 5 down with the counts, then Show all 22 sectors and back; rows open the sector's page", async () => {
    show();
    expect(screen.getByText("Today's move · 22 sectors · companies above ₹100 Cr")).toBeTruthy();
    expect(screen.getByRole("img", { name: "11 sectors up, 10 down" })).toBeTruthy();
    const left = () => document.querySelectorAll(".fd-sc-mv li");
    expect(left()).toHaveLength(10);
    fireEvent.click(screen.getByRole("button", { name: "Show all 22 sectors ▾" }));
    expect(left()).toHaveLength(22);
    await waitFor(() => expect(screen.getByRole("link", { name: "Oil Gas & Consumable Fuels" }).getAttribute("href")).toBe("/sectors/oil-gas?show=sectors"));   // the board's slug, once loaded
    fireEvent.click(screen.getByRole("button", { name: "Show top and bottom 5 ▴" }));
    expect(left()).toHaveLength(10);
    expect(screen.queryByRole("link", { name: "Financial Services" })).toBeNull();                          // in the middle: shown with all 22
    expect(screen.getByRole("link", { name: NSE_SECTORS[0] }).getAttribute("href")).toBe("/sectors");                    // a sector the board does not read: the Sector Pulse page
    expect(screen.getByText(/weighted by market cap · NSE's 22 sectors · prices of 4 Dec/)).toBeTruthy();
  });
  it("right, Sectors: your shares by state against the market, the chip and the things to know", async () => {
    show();
    expect(await screen.findByText("Your 5 shares, in 4 sectors · 75% below trend, up from 61%")).toBeTruthy();
    expect(screen.getByText("The market · 5 NSE sectors, 1 too small for a reading")).toBeTruthy();
    expect(screen.getByRole("img", { name: "Losing steam 24.2%, Below trend 74.5%, Not read 1.3%" })).toBeTruthy();
    expect(screen.getByRole("link", { name: "Sector Pulse · week to 4 Dec" }).getAttribute("href")).toBe("/sectors");
    const ttk = screen.getByRole("button", { name: /2 things to know/ });
    expect(screen.queryByText("2 groups turned up")).toBeNull();
    fireEvent.click(ttk);
    expect(screen.getByText("2 groups turned up")).toBeTruthy();
    expect(SECTORS_NOTE).toBe("Today's move by NSE sector, and Sector Pulse for the sectors and industries you hold");
  });
  it("your sectors open to their industries, with share, state and last week's state", async () => {
    show();
    const row = await screen.findByRole("button", { name: /Oil Gas & Consumable Fuels/ });
    expect(row.textContent).toContain("56%"); expect(row.textContent).toContain("Below trend"); expect(row.getAttribute("aria-expanded")).toBe("false");
    fireEvent.click(row);
    expect(row.getAttribute("aria-expanded")).toBe("true");
    const kids = within(row.closest("li")!).getByRole("link", { name: /Petroleum Products/ });
    expect(kids.getAttribute("href")).toBe("/sectors/petroleum-products");
    const fin = screen.getByRole("button", { name: /Financial Services/ });
    expect(fin.textContent).toContain("was losing steam");
  });
  it("the Industries switch shows your industries with their sector, and is remembered", async () => {
    show();
    await screen.findByText(/Your 5 shares, in 4 sectors/);
    fireEvent.click(screen.getByRole("button", { name: "Industries" }));
    expect(await screen.findByText("Your 5 shares, in 4 industries · 75% below trend, up from 61%")).toBeTruthy();
    expect(screen.getByText(/The market · 5 groups/)).toBeTruthy();
    expect(screen.getByRole("link", { name: /Banks Financial Services · was losing steam/ })).toBeTruthy();
    expect(localStorage.getItem("fd-sectors-v1")).toBe("industries");
  });
  it("Silver: today's move shows; Sector Pulse is a line to the plans, and nothing locked is asked for", async () => {
    show(false);
    expect(screen.getAllByRole("listitem").length).toBeGreaterThanOrEqual(10);
    expect(screen.getByText(/Sector Pulse comes with the Gold plan/)).toBeTruthy();
    expect(screen.getByRole("link", { name: "See plans →" }).getAttribute("href")).toBe("/plans");
    expect(screen.queryByText(/Sector Pulse · week to/)).toBeNull();
    await new Promise((r) => setTimeout(r, 50));
    expect(asked.filter((u) => /\/api\/sector/.test(u))).toEqual([]);
  });
  it("no shares added: the market still shows and a link to add them", async () => {
    holdings = [];
    show();
    expect(await screen.findByText(/The market · 5 NSE sectors/)).toBeTruthy();
    expect(screen.getByRole("link", { name: "Add your shares →" }).getAttribute("href")).toBe("/holdings");
  });
});

describe("task #616 pack 08 · wiring and styles", () => {
  it("replaces the old Sectors card; the section draws its own card with the pack's note and menu", () => {
    expect([...FD_OWN.sectors!]).toEqual(["sectors"]);
    const dash = read("pages/Dashboard.tsx");
    expect(dash).toContain('{r.id === "sectors" && <SectorsBody rows={rows}');
    expect(dash).toContain('sectors: SECTORS_NOTE');   // task #748: the line shows on the folded section (sums)
    expect(dash).toContain("Open Sector Rotation");
  });
  it("its rules sit under .fd and its classes are fd-sc- prefixed", () => {
    const css = read("components/dashboard/fd/fd.css"), from = css.indexOf("(pack 08): Sectors and industries"), next = css.indexOf("/* ---------- Task #616 (pack", from), block = css.slice(from, next < 0 ? undefined : next);   // this pack's block only
    const rules = block.split("\n").filter((l) => l.includes("{") && !l.startsWith("@media") && !l.startsWith("/*"));
    expect(rules.length).toBeGreaterThan(30);
    for (const r of rules) for (const sel of r.split("{")[0].split(",")) expect(sel.trim(), sel).toMatch(/^\.fd \.fd-sc-/);
  });
});
