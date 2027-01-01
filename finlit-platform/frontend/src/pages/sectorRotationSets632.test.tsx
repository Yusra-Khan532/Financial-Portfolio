// @vitest-environment jsdom
// Phase 2 pack 02 (task #632, switch p2_rotation_sets): Company size and My stocks on the Sector Rotation map (step 3, Map view), and the chips' tick drawn by CSS
// (FINDINGS 2). With the switch off (or the answer not there) the page is the page of today; with it on, the "On the map" row, the two new sets and their words.
import { tagShows } from "../components/NewTag";
import { act, cleanup, configure, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { MemoryRouter } from "react-router";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import rot from "../lib/__fixtures__/rotation-6nov.json";
import board from "../lib/__fixtures__/pulse-board-6nov.json";
import { ApiError } from "../lib/api";
import type { RotationMap, RotationRow } from "../lib/rotation";

type Any = Record<string, unknown>;
const st = vi.hoisted(() => ({ map: null as unknown, size: null as unknown, list: null as unknown, baskets: [] as Any[], user: null as unknown, held: [] as Any[], wl: [] as Any[], urls: [] as string[] }));
const q = (d: unknown) => ({ data: d, isLoading: false, isError: false, error: null, refetch: () => {} });
const answer = (v: unknown) => (v instanceof Error ? Promise.reject(v) : v === undefined ? new Promise(() => {}) : Promise.resolve(v));
vi.mock("../lib/rotation", async (orig) => ({ ...(await orig<typeof import("../lib/rotation")>()), useRotationMap: () => q(st.map) }));
vi.mock("../lib/sectors", async (orig) => ({ ...(await orig<typeof import("../lib/sectors")>()), useSectorBoard: () => q(board) }));
vi.mock("../lib/auth", () => ({ useAuth: () => ({ user: st.user }) }));
vi.mock("../lib/portfolio", async (orig) => ({ ...(await orig<typeof import("../lib/portfolio")>()), usePortfolio: () => ({ holdings: st.held }) }));
vi.mock("../lib/watchlist", async (orig) => ({ ...(await orig<typeof import("../lib/watchlist")>()), useWatchlist: () => ({ lists: st.wl, meta: {} }) }));
vi.mock("../lib/api", async (orig) => ({ ...(await orig<typeof import("../lib/api")>()), useSearchIndex: () => ({ data: undefined }), apiGet: vi.fn((url: string) => {
  st.urls.push(url);
  if (url === "/api/rotation?show=size") return answer(st.size);
  if (url.startsWith("/api/rotation?show=list&")) return answer(typeof st.list === "function" ? (st.list as (u: string) => unknown)(url) : st.list);
  if (url === "/api/screener/baskets") return answer({ baskets: st.baskets, max: 10, plan: "gold" });
  return new Promise(() => {});
}) }));
vi.mock("../lib/ui", () => ({ useUI: () => ({ toast: vi.fn(), plan: "gold", upgrade: vi.fn(), has: () => true }), TIER: { basic: { n: "Basic", ic: "sprout", tc: "--t-basic" }, silver: { n: "Silver", ic: "medal", tc: "--t-silver" }, gold: { n: "Gold", ic: "crown", tc: "--t-gold" } } }));
vi.mock("../lib/title", () => ({ useDocTitle: () => undefined }));
import { SectorRotationPage } from "./SectorRotation";
const tag = tagShows("mapSets") ? "New" : "";   // task #660 (27 Dec 2026, C10): a "New" tag goes by itself after 14 days

configure({ asyncUtilTimeout: 10_000 });   // a whole page; a loaded machine can take more than the default second to draw it
vi.setConfig({ testTimeout: 60_000 });   // a whole page drawn several times per test

const M = rot as unknown as RotationMap;
const rowAs = (r: RotationRow, o: Any) => ({ ...r, ...o }) as unknown as RotationRow;
// 7 Dec: Large +5.7 / +2.2, Mid +4.7 / +2.4, Small +4.2 / +1.2, Micro −1.5 / −1.2 (the README's figures)
const SIZE = { available: true, show: "size", date: "2026-12-07", date_label: "7 Dec 2026", as_of: "2026-12-07", week_closed: true, groups: 4, counted: 1208, unsized: 0,
  rows: ([["large", "Large caps", 5.7, 2.2, "ahead_gaining", 102], ["mid", "Mid caps", 4.7, 2.4, "ahead_gaining", 148], ["small", "Small caps", 4.2, 1.2, "ahead_gaining", 247], ["micro", "Micro caps", -1.5, -1.2, "behind_slipping", 711]] as const)
    .map(([slug, name, s, c, corner, n], i) => rowAs(M.rows[i], { slug, name, strength_pts: s, change_pts: c, corner, kind: "size", n, stocks_counted: n, rank: null })) };
const stock = (i: number, sym: string, name: string, s: number, c: number, corner: string, w: number | null) =>
  rowAs(M.rows[i], { slug: sym.toLowerCase(), symbol: sym, name, strength_pts: s, change_pts: c, corner, kind: "stock", n: 1, weight_pct: w, rank: null, ranked: 0 });
const LIST = (kind: string, id: string, rows: RotationRow[], drawn = rows.length, left: Any[] = []) => ({ available: true, show: "list", date: "2026-12-07", date_label: "7 Dec 2026", as_of: "2026-12-07",
  week_closed: true, groups: rows.length, rows, list: { kind, id, name: id, companies: drawn + left.length, drawn, shown: rows.length, left_off: left } });
const PORT = LIST("portfolio", "all", [stock(0, "TCS", "Tata Consultancy Services Ltd", 9.5, 1.1, "ahead_gaining", 18), stock(1, "ITC", "ITC Ltd", -6, 0.8, "behind_gaining", 7),
  stock(2, "ADANIENT", "Adani Enterprises Ltd", 36, -3, "ahead_slowing", 75)]);

beforeEach(() => {
  localStorage.clear(); sessionStorage.clear(); sessionStorage.setItem("rp449:all:industries", "1"); sessionStorage.setItem("rp449:all:sectors", "1");
  vi.stubGlobal("ResizeObserver", class { observe() {} unobserve() {} disconnect() {} });
  Object.assign(st, { map: M, size: SIZE, list: PORT, baskets: [], user: null, held: [], wl: [], urls: [] });
});
afterEach(cleanup);
const at = (path = "/sectors/rotation?show=industries&tab=map") => render(<QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}><MemoryRouter initialEntries={[path]}><SectorRotationPage /></MemoryRouter></QueryClientProvider>);
const onMap = () => screen.findByRole("group", { name: "On the map" }, { timeout: 10_000 });
const pressed = (name: string) => within(screen.getByRole("group", { name: "On the map" })).getByRole("button", { name: new RegExp(`^${name}`) }).getAttribute("aria-pressed");
const header = (name: string) => within(screen.getByRole("group", { name: "Show sectors or industries" })).getByRole("button", { name });
const mapSec = () => document.getElementById("rp-map")!.closest("section")!;
const chips = () => [...document.querySelectorAll(".rp-toggles button")];
const dots = () => [...document.querySelectorAll("[data-testid=rot-map] .spx-md")];
const flush = () => act(async () => { await new Promise((r) => setTimeout(r, 0)); });
// COMMON-RULES "Do not disturb the rest of the site": every element of a p2 part carries only p2 classes
const isolated = () => [...document.querySelectorAll(".p2-root, .p2-root *")].every((e) => [...e.classList].every((c) => /^p2m?-/.test(c) || c === "p2-root"));

describe("p2_rotation_sets off: the page of today", () => {
  it("hidden, refused, failed or not yet answered: no On the map, the chips still as today, Ring my groups there", async () => {
    const shots: string[] = [];
    for (const v of [{ available: false, status: "hidden" }, new ApiError(403, { status: "plan_required" }), new ApiError(500, { status: "error" }), undefined]) {
      st.size = v;
      at();
      await flush();
      expect(document.querySelector(".p2-root")).toBeNull();
      expect(screen.queryByRole("group", { name: "On the map" })).toBeNull();
      expect(chips().map((c) => c.textContent)).toContain("✓Show 8-week paths");
      expect(screen.getByRole("button", { name: /^Ring my/ })).toBeTruthy();
      expect(document.querySelector(".sp-disclaimer")?.textContent).toMatch(/^Describes past prices of NSE industry groups against the average group;/);
      shots.push(document.body.innerHTML.replace(/_r_[0-9a-z]+_/g, "id").replace(/ctr[0-9a-z]+-/g, "ctr-"));   // React's generated ids count up from one render to the next
      cleanup();
    }
    expect(new Set(shots).size).toBe(1);                                      // the same page, byte for byte, whatever the reason
  });
});

describe("p2_rotation_sets on: On the map", () => {
  it("sits between the sub-line and the box chips, with Sectors | Industries | Company size NEW | My stocks NEW; only p2 classes", async () => {
    at();
    const g = await onMap();
    expect(within(g).getAllByRole("button").map((b) => b.textContent)).toEqual(["Sectors", "Industries", "Company size" + tag, "My stocks" + tag]);
    const sec = mapSec(), row = sec.querySelector(".p2-root[data-p2=rotation]")!, tg = sec.querySelector(".rp-toggles")!;
    expect(row.compareDocumentPosition(tg) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();
    expect(screen.getByRole("button", { name: "About “On the map”" })).toBeTruthy();
    expect(pressed("Industries")).toBe("true");
    expect(isolated()).toBe(true);
  });
  it("Sectors and Industries here and the header's Show switch are one state, both ways", async () => {
    at();
    await onMap();
    fireEvent.click(within(screen.getByRole("group", { name: "On the map" })).getByRole("button", { name: "Sectors" }));
    expect(header("Sectors").getAttribute("aria-pressed")).toBe("true");
    expect(pressed("Sectors")).toBe("true");
    fireEvent.click(header("Industries"));
    expect(pressed("Industries")).toBe("true");
    expect(pressed("Sectors")).toBe("false");
    // Company size leaves the header as it is; the header then brings the map back to its groups
    fireEvent.click(within(screen.getByRole("group", { name: "On the map" })).getByRole("button", { name: /^Company size/ }));
    expect(header("Industries").getAttribute("aria-pressed")).toBe("true");
    expect(pressed("Company size")).toBe("true");
    fireEvent.click(header("Sectors"));
    expect(pressed("Sectors")).toBe("true");
    expect(pressed("Company size")).toBe("false");
  });
  it("the Industries map stays the live map (37 dots, Ring my groups, paths off, the same title and insight); the chips' tick is drawn by CSS", async () => {
    at();
    await onMap();
    expect(dots().length).toBe(37);
    expect(screen.getByRole("heading", { level: 2, name: /The map: where every industry stands/ })).toBeTruthy();
    expect(screen.getByRole("button", { name: /^Ring my/ }).getAttribute("aria-pressed")).toBe("true");
    const paths = screen.getByRole("button", { name: "Show 8-week paths" });
    expect(paths.getAttribute("aria-pressed")).toBe("false");
    for (const c of chips()) {
      expect(c.textContent).not.toContain("✓");                              // FINDINGS 2: no "✓" in any chip's text
      expect(c.querySelector(".p2-ck[aria-hidden=true]")).toBeTruthy();
      expect(c.getAttribute("aria-pressed")).toMatch(/^(true|false)$/);
    }
    fireEvent.click(paths);
    expect(paths.getAttribute("aria-pressed")).toBe("true");
    expect(document.querySelectorAll("[data-testid=rot-map] .spx-rpath").length).toBeGreaterThan(0);
  });
});

describe("p2_rotation_sets on: Company size", () => {
  it("four dots, the chips count 4, Ring hidden, its title, key, Play words, insight and page note", async () => {
    at();
    await onMap();
    fireEvent.click(within(screen.getByRole("group", { name: "On the map" })).getByRole("button", { name: /^Company size/ }));
    expect(dots().length).toBe(4);
    expect(dots().map((d) => d.getAttribute("data-slug"))).toEqual(["large", "mid", "small", "micro"]);
    const counts = chips().slice(0, 4).map((c) => Number(c.querySelector(".r49-tn")?.textContent));
    expect(counts.reduce((a, b) => a + b, 0)).toBe(4);
    expect(screen.queryByRole("button", { name: /Ring my/ })).toBeNull();
    expect(screen.getByRole("heading", { level: 2, name: /The map: where each company size stands/ })).toBeTruthy();
    expect(mapSec().textContent).toContain("Each dot is a size group. Choose which boxes to show.");
    expect(document.querySelector(".spx-mk-a")?.textContent).toContain("size groups usually go round clockwise");
    expect(document.querySelector(".sx-pn")?.textContent).toContain("where every size group stood");
    expect(mapSec().textContent).toContain("Large caps are furthest ahead");
    expect(document.querySelector(".sp-disclaimer")?.textContent).toBe("Describes past prices of NSE stocks grouped by company size against the average group; not a forecast and not a recommendation to buy, sell or hold any security. NSE daily data, equal-weighted size groups, the same counted stocks as Sector Pulse. Data as of Mon 7 Dec 2026, after the close.");
    // the dot's card: name, the counted stocks, the box and the two figures
    fireEvent.focus(dots()[0]);
    expect(document.querySelector(".spx-map9-tip")?.textContent).toMatch(/Large caps102 counted stocks.*\+5\.7% against the average over 6 months\+2\.2% over the last month/);
    // the slider moves them, the paths draw
    const slider = screen.getByRole("slider") as HTMLInputElement;
    fireEvent.change(slider, { target: { value: "2" } });
    expect(document.querySelector(".sx-pd")?.textContent).not.toBe("6 Nov 2026");
    fireEvent.change(slider, { target: { value: slider.max } });
    fireEvent.click(screen.getByRole("button", { name: "Show 8-week paths" }));
    expect(document.querySelectorAll("[data-testid=rot-map] .spx-rpath").length).toBe(4);
    expect(isolated()).toBe(true);
  });
});

describe("p2_rotation_sets on: My stocks", () => {
  const myStocks = async () => { await onMap(); fireEvent.click(within(screen.getByRole("group", { name: "On the map" })).getByRole("button", { name: /^My stocks/ })); await flush(); };
  it("signed out: one line with the sign-in link, never an empty map", async () => {
    at();
    await myStocks();
    expect(document.querySelector("[data-testid=rot-map]")).toBeNull();
    expect(mapSec().textContent).toContain("Sign in to see your stocks on the map");
    expect(screen.getByRole("link", { name: "Sign in" }).getAttribute("href")).toBe("/login?next=/sectors/rotation");
    expect(st.urls.some((u) => u.startsWith("/api/rotation?show=list"))).toBe(false);
    expect(screen.queryByRole("combobox", { name: "Show" })).toBeNull();
  });
  it("signed in with no holdings and no lists: \"Add holdings or make a watchlist to see them here\"", async () => {
    st.user = { id: "u1" };
    at();
    await myStocks();
    expect(document.querySelector("[data-testid=rot-map]")).toBeNull();
    await waitFor(() => expect(mapSec().textContent).toContain("Add holdings or make a watchlist to see them here"), { timeout: 10_000 });
    expect(st.urls.some((u) => u.startsWith("/api/rotation?show=list"))).toBe(false);
    expect(screen.getByRole("link", { name: "Add holdings" }).getAttribute("href")).toBe("/portfolio");
    expect(screen.getByRole("link", { name: "make a watchlist" }).getAttribute("href")).toBe("/watchlist");
    expect(screen.queryByRole("combobox", { name: "Show" })).toBeNull();
  });
  it("the Show menu: Portfolio · All accounts, then the watchlists, then the baskets; Portfolio first", async () => {
    Object.assign(st, { user: { id: "u1" }, held: [{ id: "1", symbol: "TCS", qty: 10, price: 3000 }], wl: [{ id: "w1", name: "Banks I watch", symbols: ["HDFCBANK"] }, { id: "w2", name: "Empty", symbols: [] }], baskets: [{ id: "b1", name: "Quality" }] });
    at();
    await myStocks();
    const sel = await screen.findByRole("combobox", { name: "Show" }) as HTMLSelectElement;
    await waitFor(() => expect(sel.options.length).toBe(4), { timeout: 10_000 });
    expect([...sel.options].map((o) => o.textContent)).toEqual(["Portfolio · All accounts", "Watchlist · Banks I watch", "Watchlist · Empty", "Basket · Quality"]);
    expect(sel.value).toBe("portfolio:all");
    expect(st.urls).toContain("/api/rotation?show=list&portfolio=all");
    st.list = LIST("watchlist", "w1", [stock(3, "HDFCBANK", "HDFC Bank Ltd", 2, 1, "ahead_gaining", null)]);
    fireEvent.change(sel, { target: { value: "watchlist:w1" } });
    await waitFor(() => expect(dots().length).toBe(1), { timeout: 10_000 });
    expect(st.urls).toContain("/api/rotation?show=list&watchlist=w1");
    expect(screen.getByRole("heading", { level: 2, name: /The map: where each stock in your list stands/ })).toBeTruthy();
    expect(document.querySelector(".sp-disclaimer")?.textContent).toContain("Describes past prices of the stocks in your list against the average group;");
    fireEvent.change(screen.getByRole("combobox", { name: "Show" }), { target: { value: "basket:b1" } });   // the map is drawn afresh for each list
    await flush();
    expect(st.urls).toContain("/api/rotation?show=list&basket=b1");
  });
  it("Portfolio: a dot per company, named by company, sized by its share, the share in its card; axes widen to fit; Ring hidden; its words", async () => {
    Object.assign(st, { user: { id: "u1" }, held: [{ id: "1", symbol: "TCS", qty: 10, price: 3000 }] });
    at();
    await myStocks();
    await waitFor(() => expect(dots().length).toBe(3), { timeout: 10_000 });
    const r = Object.fromEntries(dots().map((d) => [d.getAttribute("data-slug"), d.querySelector(".spx-md-d")?.getAttribute("r")]));
    expect(r).toEqual({ tcs: "11.1", itc: "6.4", adanient: "35.0" });
    expect(dots()[0].tagName.toLowerCase()).toBe("a");
    expect(dots()[0].getAttribute("href")).toBe("/stocks/TCS");
    fireEvent.focus(dots()[0]);
    expect(document.querySelector(".spx-map9-tip")?.textContent).toContain("TCS · 18% of your portfolio");
    expect(document.querySelector(".spx-map9-tip b")?.textContent).not.toMatch(/^TCS$/);    // named by company, not by symbol
    const ticks = [...document.querySelectorAll("[data-testid=rot-map] text")].map((t) => t.textContent ?? "");
    expect(ticks.some((t) => /40/.test(t))).toBe(true);                        // +36 widens the range to ±40
    expect(ticks.some((t) => /\d\.\d%?$/.test(t) && !/\.5%?$/.test(t))).toBe(false);   // never an odd tick like 3.8%
    expect(screen.queryByRole("button", { name: /Ring my/ })).toBeNull();
    expect(screen.getByRole("heading", { level: 2, name: /The map: where each stock you hold stands/ })).toBeTruthy();
    expect(mapSec().textContent).toContain("Each dot is a stock you hold; bigger dots are larger holdings. Choose which boxes to show.");
    expect(document.querySelector(".spx-mk-a")?.textContent).toContain("stocks usually go round clockwise");
    expect(document.querySelector(".sx-pn")?.textContent).toContain("where every stock stood");
    expect(document.querySelector(".sp-disclaimer")?.textContent).toBe("Describes past prices of the stocks in your portfolio against the average group; not a forecast and not a recommendation to buy, sell or hold any security. NSE daily data. Data as of Mon 7 Dec 2026, after the close.");
    expect(isolated()).toBe(true);
  });
  it("over 30 companies: the 30 largest, with \"30 of N shown\" under the map, and the names left off", async () => {
    Object.assign(st, { user: { id: "u1" }, held: [{ id: "1", symbol: "TCS", qty: 10, price: 3000 }] });
    st.list = LIST("portfolio", "all", M.rows.slice(0, 30).map((x, i) => stock(i, `S${i}`, `Company ${i}`, x.strength_pts ?? 0, x.change_pts ?? 0, x.corner, 100 / 41)), 41,
      [{ symbol: "NEWCO", name: "Newco Ltd", reason: "too little price history" }]);
    at();
    await myStocks();
    await waitFor(() => expect(dots().length).toBe(30), { timeout: 10_000 });
    const notes = [...document.querySelectorAll(".p2m-note")].map((n) => n.textContent);
    expect(notes).toEqual(["30 of 41 shown: the largest by value held.", "1 left off: too little price history (Newco Ltd)."]);
  });
});
