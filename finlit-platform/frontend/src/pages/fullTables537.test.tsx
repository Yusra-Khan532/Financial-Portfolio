// @vitest-environment jsdom
// Task #537 T (dev pack 47, v4.4): the full tables of Sector Pulse and Sector Rotation, and the table-shaped lists. One test per point:
// I2 and L1 the State column (it stays when sorted), J3 state and box as columns (no bands; a darker hairline where the next one starts, Pulse's By state too),
// H4 the 27 weekly squares, H5 Six months of every sector as a grid, G4 the opened row's three cards and heading, G5 the bar on the full table pages,
// J2 Stocks | Sub-industries, J7 the small bars, K4 the floating bar, K7 a sub-industry's stocks, K8 sorting, L3 one level down and up, L4 tables that fit,
// 4.3g the Industries full tables (tickers only). The 6 Nov board and the 6 Nov rotation map; made-up stocks only. Describes, never advises.
import { act, cleanup, fireEvent, render, screen, within } from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { MemoryRouter, useLocation } from "react-router";
import type { ReactNode } from "react";
import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import board from "../lib/__fixtures__/pulse-board-6nov.json";
import rot from "../lib/__fixtures__/rotation-6nov.json";
import history from "../../public/demo/sector-history.json";
import type { Board, GroupRow, LeaderFlag, RankedStock } from "../lib/sectors";
import type { RotationMap, RotationRow } from "../lib/rotation";
import type { SectorHistory } from "../lib/sectorHistory";
import { MEANING, ORDER, byState, keyOf, short } from "../lib/pulsePack";
import { byBox, sixMonths } from "../lib/rotationPack";
import { useShowWords } from "../lib/groupWords";

// ------------------------------------------------------------------------------------------------ the data
const B = board as unknown as Board;
const H = history as unknown as SectorHistory;
const M = rot as unknown as RotationMap;
const FIN = "Financial Services";
// the Sectors view: five sectors, the first one Financial Services; the Industries board says three industries sit in it (L3)
const SB: Board = { ...B, rows: B.rows.slice(0, 5).map((r, i) => (i === 0 ? { ...r, name: FIN, slug: "financial-services", kind: "sector", sector: FIN } : r)) };
const IB: Board = { ...B, rows: B.rows.map((r, i) => (i >= 1 && i <= 3 ? { ...r, sector: FIN } : r)) };
const MS: RotationMap = { ...M, rows: M.rows.slice(0, 6).map((r, i) => (i === 0 ? { ...r, name: FIN, slug: "financial-services", kind: "sector", sector: FIN } : r)) };
const MI: RotationMap = { ...M, rows: M.rows.map((r, i) => (i === 3 || i === 4 ? { ...r, sector: FIN } : r)) };
// an opened row's 20 stocks: 12 in Alpha, 6 in Beta, 2 in Gamma (too few for a reading)
const SUBS = ["Alpha", "Alpha", "Beta", "Alpha", "Beta", "Alpha", "Gamma", "Alpha", "Beta", "Alpha", "Alpha", "Beta", "Alpha", "Alpha", "Gamma", "Alpha", "Beta", "Alpha", "Beta", "Alpha"];
const STOCKS: RankedStock[] = SUBS.map((_, i) => ({ symbol: `S${String(i + 1).padStart(2, "0")}`, name: `Stock ${i + 1} Limited`, industry: "x", close: 100, traded_today: true, rank_6m: i + 1,
  return_6m_pct: 40 - i * 4, quarter: 1 + Math.floor(i / 5), quarter_name: ["Top quarter", "2nd quarter", "3rd quarter", "Bottom quarter"][Math.floor(i / 5)],
  leader_flag: i === 1 ? { tier: "Full", tier_code: 2, sessions_ago: 2, new_today: false } : null, amfi_category: null,
  peer_label: i % 3 === 0 ? "Leader" : i % 3 === 1 ? "In line" : "Laggard" }));
const BASIC: Record<string, string> = Object.fromEntries(STOCKS.map((s, i) => [s.symbol, SUBS[i]]));

const st = vi.hoisted(() => ({ locked: false }));
const q = (d: unknown) => ({ data: d, isLoading: false, isError: false, error: null, refetch: () => {} });
vi.mock("../lib/api", async (orig) => ({
  ...(await orig<typeof import("../lib/api")>()),
  apiGet: vi.fn((url: string) => {
    if (url.startsWith("/api/taxonomy/companies")) {
      const syms = decodeURIComponent(url.split("symbols=")[1] ?? "").split(",");
      return Promise.resolve({ companies: Object.fromEntries(syms.map((s) => [s, { symbol: s, isin: null, macro_sector: null, sector: null, industry: null, basic_industry: BASIC[s] ?? null, source: "basic_industry" }])) });
    }
    if (/^\/api\/sectors\/[a-z0-9-]+(\?|$)/.test(url)) return Promise.resolve({ stocks: st.locked ? null : STOCKS, locked: null });
    return new Promise(() => {});
  }),
  useSearchIndex: () => ({ data: undefined }),
}));
vi.mock("../lib/sectors", async (orig) => ({ ...(await orig<typeof import("../lib/sectors")>()), useSectorBoard: (show: string) => q(show === "sectors" ? SB : IB) }));
vi.mock("../lib/rotation", async (orig) => ({ ...(await orig<typeof import("../lib/rotation")>()), useRotationMap: (show: string) => q(show === "sectors" ? MS : MI) }));
vi.mock("../lib/sectorHistory", async (orig) => ({ ...(await orig<typeof import("../lib/sectorHistory")>()), useSectorHistory: () => ({ data: history }) }));
vi.mock("../lib/sectorExtra", async (orig) => ({ ...(await orig<typeof import("../lib/sectorExtra")>()), useIndustryMap: () => ({ data: undefined }) }));
vi.mock("../lib/auth", () => ({ useAuth: () => ({ user: null }) }));
vi.mock("../lib/ui", () => ({ useUI: () => ({ toast: vi.fn(), plan: "gold", upgrade: vi.fn(), has: () => true }), TIER: { basic: { n: "Basic", ic: "sprout", tc: "--t-basic" }, silver: { n: "Silver", ic: "medal", tc: "--t-silver" }, gold: { n: "Gold", ic: "crown", tc: "--t-gold" } } }));
vi.mock("../lib/title", () => ({ useDocTitle: () => undefined }));
vi.mock("../lib/watchlist", () => ({ useWatchlist: () => ({ lists: [], meta: {} }) }));
vi.mock("../lib/taxonomy", async (orig) => ({ ...(await orig<typeof import("../lib/taxonomy")>()), useTaxonomyIndex: () => ({ data: undefined }) }));

import { PulseTable, SixMonths, sixGroups } from "../components/sectors/pack/PulseTable";
import { ByState } from "../components/sectors/pack/PulseSimple";
import { StandoutTable } from "../components/sectors/pack/StandoutTable";
import { RAMP12, RankingRot, TwelveWeeks } from "../components/rotation/pack/RotationTable";
import { FullBar, IndList, Strip, StockList, XFloat, subReading, weeksIn, weeksOf, stateWord } from "../components/sectors/pack/FullParts";
import { BARS_MOVED, usePinnedHead } from "../lib/pinnedHead";
import { SectorPulsePage } from "./SectorPulse";
import { SectorRotationPage } from "./SectorRotation";
import { useRef } from "react";

beforeEach(() => {
  localStorage.clear(); sessionStorage.clear(); st.locked = false;
  vi.stubGlobal("ResizeObserver", class { observe() {} unobserve() {} disconnect() {} });
  vi.spyOn(window, "scrollTo").mockImplementation(() => {});                                       // jsdom draws no page to scroll
});
afterEach(() => { cleanup(); vi.unstubAllGlobals(); });

function Words({ show, children }: { show: "sectors" | "industries"; children: ReactNode }) { useShowWords(show); return <>{children}</>; }
let where = "";
function Where() { const l = useLocation(); where = l.pathname + l.search; return null; }
const at = (ui: ReactNode, path = "/sectors?view=full", show: "sectors" | "industries" = "industries") =>
  render(<QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}><MemoryRouter initialEntries={[path]}><Words show={show}>{ui}<Where /></Words></MemoryRouter></QueryClientProvider>);
const pulseRows = () => [...document.querySelectorAll<HTMLTableRowElement>("table.sx-ft > tbody > tr.sp-row")];
const rotRows = () => [...document.querySelectorAll<HTMLTableRowElement>("table.rp-full > tbody > tr.rp-row")];
const nameOf = (tr: Element) => tr.querySelector(".sx-ftn-t > b")?.textContent ?? "";

// ------------------------------------------------------------------------------------------------ I2, L1, J3: the State column
describe("I2 and L1: Every industry, every number has a State column, from each row's own state, grouped or sorted", () => {
  it("the column after the name: its heading, and on every row the state's chip with its meaning on hover, in the new words", () => {
    at(<PulseTable b={B} h={H} mine={new Set()} />);
    const heads = [...document.querySelectorAll("table.sx-ft > thead > tr:last-child > th")];
    expect(heads[1].className).toContain("spx-th-state");
    expect(heads[1].textContent).toBe("StateSector Pulse, this week");
    expect(document.querySelector("table.sx-ft")!.className).toContain("spx-statecol");
    for (const tr of pulseRows()) {
      const r = B.rows.find((x) => short(x.name) === nameOf(tr))!, k = keyOf(r), chip = tr.cells[1].querySelector(".sp-chip")!;
      expect(tr.cells[1].className).toBe("spx-td-state");
      expect(chip.className).toBe("sp-chip sp-st-" + k);
      expect(chip.getAttribute("title")).toBe(MEANING[k]);
      expect(chip.textContent).toBe(stateWord(k));
    }
    expect(document.body.textContent).not.toMatch(/Sold off|after a crash/);                           // the new words: Below trend, after a deep fall
  });
  it("L1: sorting hides the groups but every row keeps its State (shot 118); the sorted line says so", () => {
    at(<PulseTable b={B} h={H} mine={new Set()} />);
    fireEvent.click(screen.getByRole("button", { name: "Sort by Stocks rising" }));
    expect(document.querySelector("table.sx-ft")!.className).toContain("spx-statecol-sorted");
    const rows = pulseRows();
    expect(rows).toHaveLength(B.rows.length);
    expect(rows.every((tr) => tr.cells[1].querySelector(".sp-chip"))).toBe(true);
    expect(screen.getByRole("status").textContent).toContain("Groups are hidden while sorted; the State column stays.");
  });
  it("J3: no band rows; a darker hairline (spx-gfirst) on the first row of each later state, none while sorted; the order is the groups' order", () => {
    at(<PulseTable b={B} h={H} mine={new Set()} />);
    const groups = byState(B.rows);
    expect(document.querySelectorAll("table.sx-ft .sp-gh")).toHaveLength(0);
    expect(pulseRows().map(nameOf)).toEqual(groups.flatMap((g) => g.rows.map((r) => short(r.name))));
    expect([...document.querySelectorAll("table.sx-ft > tbody > tr.spx-gfirst")].map(nameOf)).toEqual(groups.slice(1).map((g) => short(g.rows[0].name)));
    fireEvent.click(screen.getByRole("button", { name: "Sort by Stocks rising" }));
    expect(document.querySelectorAll("table.sx-ft > tbody > tr.spx-gfirst")).toHaveLength(0);
    expect(document.querySelector("table.sx-ft > thead > tr > th.spx-th-state")).toBeTruthy();
  });
  it("J3: the filters work as before (Below trend narrows the rows)", () => {
    at(<PulseTable b={B} h={H} mine={new Set()} />);
    const n = B.rows.filter((r) => keyOf(r) === "sold_off").length;
    fireEvent.click(within(screen.getByRole("group", { name: "Show" })).getByRole("button", { name: `Below trend ${n}` }));
    expect(pulseRows()).toHaveLength(n);
  });
});

describe("J3 and H4: Pulse, All industries by state", () => {
  it("a State column and the last 6 months as small squares after the name; one header row for the list", () => {
    at(<ByState b={B} mine={new Set()} h={H} />, "/sectors");
    const grp = document.querySelector(".sp-grp")!;
    expect(grp.className).toContain("spx-gcol");
    const t = grp.querySelector("table")!;
    expect(t.className).toContain("spx-statecol");
    expect([...t.tHead!.rows[0].cells].map((c) => c.className.split(" ").find((x) => x.startsWith("spx-th")) ?? c.textContent!.replace(/i$/, ""))).toEqual(["Industry", "spx-th-state", "spx-th-strip", "Stocks rising", "Below 1‑yr high"]);
    for (const tr of t.tBodies[0].rows) {
      expect(tr.cells[1].className).toBe("spx-td-state");
      const strip = tr.cells[2].querySelector(".spx-strip.spx-strip-s")!;
      expect(strip.querySelectorAll(".spx-strip-c > i")).toHaveLength(H.week_ends!.length);
    }
  });
});

// ------------------------------------------------------------------------------------------------ H4, H5
describe("H4: Last 6 months as 27 squares, one a week", () => {
  it("each row: one square per Friday close coloured by that week's state, the last outlined, then the weeks in this state", () => {
    at(<PulseTable b={B} h={H} mine={new Set()} />);
    expect(document.querySelector(".sp-ckey.spx-ckey7 .spx-strip-key")?.textContent).toMatch(/^Last 6 months/);
    const tr = pulseRows()[0], r = B.rows.find((x) => short(x.name) === nameOf(tr))!;
    const weeks = weeksOf(H, r.slug), sq = [...tr.querySelectorAll("td.spx-td-strip .spx-strip-c > i")];
    expect(sq).toHaveLength(27);
    expect(sq.filter((i) => i.classList.contains("is-now"))).toHaveLength(1);
    expect(sq[26].classList.contains("is-now")).toBe(true);
    expect(tr.querySelector("td.spx-td-strip small")!.textContent).toBe(`${weeksIn(weeks)} wk`);
    expect(sq[26].className).toContain("spx-s-");
    expect(sq[26].getAttribute("title")).toMatch(/^\d{1,2} [A-Z][a-z]{2}: /);
  });
  it("weeksIn counts the weeks at the end in the same state", () => {
    const w = (ks: string[]) => ks.map((k, i) => ({ date: `2026-01-${String(i + 1).padStart(2, "0")}`, k })) as Parameters<typeof weeksIn>[0];
    expect(weeksIn(w(["sold_off", "rising", "rising", "rising"]))).toBe(3);
    expect(weeksIn(w(["rising", "sold_off"]))).toBe(1);
    render(<Strip weeks={w(["rising", "losing"])} />);
    expect(document.querySelector(".spx-strip")!.getAttribute("aria-label")).toBe("Last 6 months, one square a week: Losing steam for the last 1 week");
  });
});

describe("H5: Six months of every industry, as a grid", () => {
  it("grouped by this week's state, the longest stay first; month starts marked; this week outlined and dated; the weeks in this state last; the key under it", () => {
    at(<SixMonths h={H} />);
    const g = sixGroups(H);
    expect(g.map((x) => x.key)).toEqual(ORDER.filter((k) => g.some((x) => x.key === k)));
    for (const x of g) expect(x.rows.map((r) => r.n)).toEqual([...x.rows.map((r) => r.n)].sort((a, c) => c - a));
    const six = document.querySelector(".spx-six") as HTMLElement;
    expect(six.style.getPropertyValue("--weeks")).toBe("27");
    expect([...six.querySelectorAll(".spx-six-gh")].map((e) => e.querySelector(".sp-chip")!.textContent)).toEqual(g.map((x) => stateWord(x.key)));
    const rows = six.querySelectorAll(".spx-six-r:not(.spx-six-mh)");
    expect(rows).toHaveLength(H.groups.length);
    rows.forEach((r) => { expect(r.querySelectorAll("i")).toHaveLength(27); expect(r.querySelectorAll("i.is-now")).toHaveLength(1); expect(r.querySelector("a.spx-six-n")).toBeTruthy(); });
    const mh = six.querySelector(".spx-six-mh")!;
    expect(mh.querySelector(".spx-six-m.is-now b")!.textContent).toMatch(/^\d{1,2} [A-Z][a-z]{2}$/);
    expect(mh.querySelectorAll(".spx-six-m.is-start").length).toBeGreaterThanOrEqual(6);
    expect(mh.querySelector(".spx-six-w")!.textContent).toBe("Weeks inthis state");
    expect(document.querySelectorAll("ul.spx-six-key > li")).toHaveLength(6);
    expect(document.querySelector("svg.sp-fri")).toBeNull();
  });
});

// ------------------------------------------------------------------------------------------------ G4, J2, K7, K8, L3: an opened row
describe("G4, J2, L3: an opened row", () => {
  it("three cards (the third the 6-month line), Stocks | Sub-industries, the heading of its stocks and the link to its page", async () => {
    at(<PulseTable b={B} h={H} mine={new Set()} />, `/sectors?view=full&open=${B.rows[0].slug}`);
    const x = document.querySelector("tr.sp-xrow")!;
    const tabs = await within(x as HTMLElement).findByRole("tablist", { name: "Inside this industry" });
    expect(x.querySelectorAll(".sp-cards > .sp-card")).toHaveLength(3);                              // two insights, then the 6-month line
    expect(x.querySelector(".sp-cards > .sp-card:last-child.spx-xchart figure.spx-xspark")).toBeTruthy();
    expect(within(tabs).getAllByRole("tab").map((t) => t.textContent)).toEqual(["Stocks 20", "Sub-industries 3"]);
    expect(x.querySelector(".spx-xhead h4")!.textContent).toBe("Its 20 counted stocks, by 6-month return the top 10 and the bottom 5");
    expect(within(x as HTMLElement).getByRole("link", { name: `Open the ${short(B.rows[0].name)} page →` })).toBeTruthy();
  });
  it("J2: the tab is kept while rows open and close; arrow keys switch it", async () => {
    at(<PulseTable b={B} h={H} mine={new Set()} />, `/sectors?view=full&open=${B.rows[0].slug}`);
    fireEvent.click(await screen.findByRole("tab", { name: "Sub-industries 3" }));
    expect(screen.getByRole("tab", { name: "Sub-industries 3" }).getAttribute("aria-selected")).toBe("true");
    const other = pulseRows().find((tr) => !tr.classList.contains("on"))!;
    fireEvent.click(other.querySelector("button.sp-exp")!);
    const tab = await screen.findByRole("tab", { name: "Sub-industries 3" });
    expect(tab.getAttribute("aria-selected")).toBe("true");
    fireEvent.keyDown(tab, { key: "ArrowLeft" });
    expect(screen.getByRole("tab", { name: "Stocks 20" }).getAttribute("aria-selected")).toBe("true");
  });
  it("K7: the sub-industries: a row per sub-industry with a reading, the smaller ones together; a sub-industry opens to its stocks, 10 then Show all", async () => {
    at(<PulseTable b={B} h={H} mine={new Set()} />, `/sectors?view=full&open=${B.rows[0].slug}`);
    fireEvent.click(await screen.findByRole("tab", { name: "Sub-industries 3" }));
    const sb = document.querySelector(".spx-sub.spx-tabbed.spx-sub10 .spx-sb")!;
    expect([...sb.querySelectorAll("tr.spx-sb-r:not(.spx-sb-sm) .spx-sb-b")].map((b) => b.textContent)).toEqual(["Alpha", "Beta"]);
    expect(sb.querySelector("tr.spx-sb-sm")!.textContent).toBe("1 smaller sub-industry2 stocks, fewer than 5: too few for a reading");
    fireEvent.click(within(sb as HTMLElement).getByRole("button", { name: "Alpha" }));
    const sbm = sb.querySelector(".spx-sbm")!;
    expect(sbm.querySelector(".spx-sbm-sum")!.textContent).toMatch(/^12 stocks, middle stock /);
    const shown = () => [...sbm.querySelectorAll("table.spx-sbm-t tbody tr")].filter((r) => !(r as HTMLElement).hidden).length;
    expect(shown()).toBe(10);
    fireEvent.click(within(sbm as HTMLElement).getByRole("button", { name: "Show all 12 ▾" }));
    expect(shown()).toBe(12);
  });
  it("L3: an opened sector lists its industries (2 or more), each with its stocks and state, linking to its row on Industries · Full table", async () => {
    at(<PulseTable b={SB} h={H} mine={new Set()} />, "/sectors?view=full&show=sectors&open=financial-services", "sectors");
    const l = document.querySelector("tr.sp-xrow .spx-indl")!;
    const want = IB.rows.filter((r) => r.sector === FIN);
    expect(want.length).toBeGreaterThanOrEqual(3);
    expect(l.querySelector(".spx-indl-k")!.textContent).toMatch(new RegExp(`^${want.length} industries in Financial Services`));
    const links = [...l.querySelectorAll("li > a")] as HTMLAnchorElement[];
    expect(links.map((a) => a.getAttribute("href"))).toEqual(want.map((r) => `/sectors?show=industries&view=full&open=${r.slug}`));
    expect(links[0].querySelector("small")!.textContent).toBe(`${want[0].stocks_counted} stocks`);
    expect([...l.querySelectorAll("li > .sp-chip")].map((c) => c.textContent)).toEqual(want.map((r) => stateWord(keyOf(r))));
    // the opened sector's sub-industry words follow the view
    expect(await screen.findByRole("tablist", { name: "Inside this sector" })).toBeTruthy();
    expect(render(<IndList sector="X" items={[{ slug: "a", name: "A", stocks: 3, chip: null }]} to={(s) => s} />).container.innerHTML).toBe("");
  });
  it("L3: ?open= opens that row and leaves the address once a row is opened or closed", () => {
    at(<PulseTable b={B} h={H} mine={new Set()} />, `/sectors?view=full&open=${B.rows[2].slug}`);
    expect(pulseRows().find((tr) => tr.classList.contains("on")) && nameOf(pulseRows().find((tr) => tr.classList.contains("on"))!)).toBe(short(B.rows[2].name));
    fireEvent.click(pulseRows().find((tr) => tr.classList.contains("on"))!.querySelector("button.sp-exp")!);
    expect(where).not.toContain("open=");
  });
  it("a locked list says which plan lists the stocks (signed out)", async () => {
    st.locked = true;
    at(<PulseTable b={B} h={H} mine={new Set()} />, `/sectors?view=full&open=${B.rows[0].slug}`);
    expect(await screen.findByText(/The stocks of each industry are part of the Platinum plan/)).toBeTruthy();
  });
  it("subReading: 5 or more stocks give a reading, the rest are small, and one sub-industry with 85% or more is the whole group", () => {
    const sr = subReading(STOCKS, (s) => BASIC[s]);
    expect(sr.withReading.map((s) => [s.name, s.stocks.length])).toEqual([["Alpha", 12], ["Beta", 6]]);
    expect(sr.small.map((s) => s.name)).toEqual(["Gamma"]);
    expect(sr.one).toBeNull();
    const one = subReading(STOCKS, (s) => (s === "S01" ? "Other" : s === "S02" ? null : "Alpha"));
    expect(one.one?.name).toBe("Alpha");
  });
});

describe("K8: sorting an opened row's stocks", () => {
  it("each title is a button with ↕ and aria-sort; first press the best first, second the reverse, third the table's own order; the middle line hides while sorted", () => {
    at(<StockList stocks={STOCKS} size={() => null} />);
    const tbody = () => document.querySelector("table.spx-xtb tbody")!;
    const order = () => [...tbody().querySelectorAll("tr:not(.sp-mid-row) td:nth-child(2) b")].map((b) => b.textContent);
    const own = order();
    expect(own).toEqual([...STOCKS.slice(0, 10), ...STOCKS.slice(-5)].map((s) => s.symbol));
    expect(tbody().querySelector(".sp-mid-row")!.textContent).toBe("… 5 more in the middle: open the industry page to see all 20 …");
    expect(document.querySelector("table.spx-xtb th:nth-child(3)")).toBeTruthy();
    expect([...document.querySelectorAll("table.spx-xtb thead th")].map((th) => th.textContent!.replace(/i$/, ""))).toEqual(["Rank↕", "Stock↕", "6 months↕", "In its industry↕", "Vs peers↕", "Standout↕"]);   // no Size column without sizes
    const btn = screen.getByRole("button", { name: "Sort by 6 months" }), th = btn.closest("th")!;
    expect(th.getAttribute("aria-sort")).toBe("none");
    fireEvent.click(btn);
    expect(th.getAttribute("aria-sort")).toBe("descending");
    expect(btn.querySelector(".spx-sa")!.textContent).toBe("↓");
    expect(tbody().querySelector(".sp-mid-row")).toBeNull();
    fireEvent.click(btn);
    expect(th.getAttribute("aria-sort")).toBe("ascending");
    expect(order()[0]).toBe("S20");
    fireEvent.click(btn);
    expect(th.getAttribute("aria-sort")).toBe("none");
    expect(order()).toEqual(own);
    expect(tbody().querySelector(".sp-mid-row")).toBeTruthy();
  });
  it("vs peers puts Leaders first; missing values go last either way", () => {
    at(<StockList stocks={STOCKS.slice(0, 6).map((s, i) => (i === 0 ? { ...s, peer_label: null } : s))} size={() => null} />);
    fireEvent.click(screen.getByRole("button", { name: "Sort by Vs peers" }));
    const peers = () => [...document.querySelectorAll("table.spx-xtb tbody tr td:nth-child(5)")].map((td) => td.textContent);
    expect(peers()[0]).toBe("Leader");
    expect(peers()[5]).toBe("–");
    fireEvent.click(screen.getByRole("button", { name: "Sort by Vs peers" }));
    expect(peers()[0]).toBe("Laggard");
    expect(peers()[5]).toBe("–");
  });
});

// ------------------------------------------------------------------------------------------------ J7: small bars
describe("J7: small charts beside the numbers", () => {
  it("Stocks rising: a bar out of 100; Below 1-yr high: a bar scaled to the column's largest distance", () => {
    at(<PulseTable b={B} h={H} mine={new Set()} />);
    const tr = pulseRows()[0], r = B.rows.find((x) => short(x.name) === nameOf(tr))!;
    const rise = tr.querySelector(".spx-fbc .spx-fb.is-rise > i") as HTMLElement;
    expect(rise.style.width).toBe(`${(r.breadth.above_20 ?? 0).toFixed(1)}%`);
    const max = Math.max(...B.rows.map((x) => Math.abs(x.index_vs_52w_high ?? 0)));
    const below = tr.querySelector(".spx-fbc .spx-fb.is-below > i") as HTMLElement;
    expect(below.style.width).toBe(`${Math.min(100, (Math.abs(r.index_vs_52w_high!) / max) * 100).toFixed(1)}%`);
  });
  it("6 months in an opened row's stocks: a bar from a zero line, right for a rise and left for a fall, scaled to the column's largest move", () => {
    at(<StockList stocks={STOCKS} size={() => null} />);
    const first = document.querySelector("table.spx-xtb tbody tr .spx-rbc .spx-rb > i") as HTMLElement;
    expect(first.className).toBe("up");
    expect(first.style.left).toBe("50%");
    expect(first.style.width).toBe("50%");                                                           // +40% is the largest move
    const last = [...document.querySelectorAll("table.spx-xtb tbody tr .spx-rb > i")].pop() as HTMLElement;
    expect(last.className).toBe("dn");
    expect(last.style.right).toBe("50%");
  });
  it("Standout stocks: Its industry is … below its high has a bar", () => {
    const flags: LeaderFlag[] = B.rows.slice(0, 3).map((r, i) => ({ symbol: `F${i}`, group: r.name, group_slug: r.slug, tier: "Full", tier_code: 2, sessions_ago: i, new_today: false, quarter: 1, state: r.state }));
    at(<StandoutTable b={{ ...B, leader_flags: flags }} first={5} />);
    expect(document.querySelectorAll("td.spx-fbc .spx-fb.is-below")).toHaveLength(flags.filter((f) => B.rows.find((r) => r.slug === f.group_slug)?.index_vs_52w_high != null).length);
  });
  it("Rotation's ranking: 6 months has a bar from a zero line", () => {
    at(<RankingRot m={M} mine={new Set()} pulse={new Map()} />, "/sectors/rotation?view=full");
    const max = Math.max(...M.rows.map((r) => Math.abs(sixMonths(r) ?? 0)));
    const tr = rotRows()[0], r = M.rows.find((x) => tr.querySelector(".rp-name")!.getAttribute("title") === short(x.name))!;
    const bar = tr.querySelector("td.spx-rbc .spx-rb > i") as HTMLElement, v = sixMonths(r)!;
    expect(bar.className).toBe(v >= 0 ? "up" : "dn");
    expect(bar.style.width).toBe(`${Math.min(50, (Math.abs(v) / max) * 50).toFixed(1)}%`);
  });
});

// ------------------------------------------------------------------------------------------------ Rotation: J3, 4.3g, L3, 12 weeks
describe("Sector Rotation's full table", () => {
  it("J3: Box now is already a column, so the band rows go; a darker hairline where the next box starts; none while sorted", () => {
    at(<RankingRot m={M} mine={new Set()} pulse={new Map()} />, "/sectors/rotation?view=full");
    expect(document.querySelectorAll("table.rp-full tr.rp-gh")).toHaveLength(0);
    const groups = byBox(M.rows);
    expect(rotRows()).toHaveLength(M.rows.length);
    expect([...document.querySelectorAll("table.rp-full > tbody > tr.spx-gfirst")].map((tr) => tr.getAttribute("data-box"))).toEqual(groups.slice(1).map((g) => g.box));
    fireEvent.click(screen.getByRole("button", { name: "Sort by 6 months" }));
    expect(document.querySelectorAll("table.rp-full > tbody > tr.spx-gfirst")).toHaveLength(0);
  });
  it("4.3g: an opened row's stocks are tickers only, each a link to its report in a new tab with the short name on hover", async () => {
    at(<RankingRot m={M} mine={new Set()} pulse={new Map()} />, `/sectors/rotation?view=full&open=${M.rows[0].slug}`);
    const open = document.querySelector("tr.rp-xrow")!;
    const a = await within(open as HTMLElement).findByRole("link", { name: "S01" });
    expect(a.getAttribute("href")).toBe("/stocks/S01");
    expect(a.getAttribute("target")).toBe("_blank");
    expect(a.textContent).toBe("S01");
    fireEvent.mouseEnter(a);                                                  // task #537 K1: the short name is in the card on hover
    const card = document.getElementById(a.getAttribute("aria-describedby")!)!;
    expect(card.getAttribute("role")).toBe("tooltip");
    expect(card.querySelector(".spx-hc-n")!.textContent).toBe("Stock 1");
    fireEvent.mouseLeave(a);
    expect(a.getAttribute("aria-describedby")).toBeNull();
    expect(open.textContent).not.toContain("Stock 1 Limited");
  });
  it("L3: an opened sector lists its industries with each one's box and rank on the Industries ranking, linking to its row there", () => {
    at(<RankingRot m={MS} mine={new Set()} pulse={new Map()} />, "/sectors/rotation?view=full&show=sectors&open=financial-services", "sectors");
    const l = document.querySelector("tr.rp-xrow .rp-open + .spx-indl")!;
    const want = MI.rows.filter((r) => r.sector === FIN);
    expect(want.length).toBeGreaterThanOrEqual(2);
    expect(l.querySelector(".spx-indl-k")!.textContent).toMatch(new RegExp(`^${want.length} industries in Financial Services.*box on the Industries ranking`));
    const items = [...l.querySelectorAll("li")];
    expect(items.map((li) => li.querySelector("a")!.getAttribute("href"))).toEqual(want.map((r) => `/sectors/rotation?show=industries&view=full&open=${r.slug}`));
    expect(items[0].querySelector("small")!.textContent).toBe(`${want[0].stocks_counted} stocks · Rank ${want[0].rank}`);
    expect(items[0].querySelector(".sp-chip")).toBeTruthy();
  });
  it("Sector Pulse column in the new words", () => {
    const pulse = new Map<string, GroupRow>(M.rows.slice(0, 3).map((r) => [r.slug, { ...B.rows[0], state_code: "washout", slug: r.slug } as GroupRow]));
    at(<RankingRot m={M} mine={new Set()} pulse={pulse} />, "/sectors/rotation?view=full");
    expect(document.querySelector("table.rp-full .rp-pulse")!.textContent).toBe("Below trend");
  });
  it("12 weeks: the green-to-red scale of Six months of ranks; rank now and the 12-week change sort", () => {
    expect(RAMP12(1, 37).bg).toBe("rgb(46,125,87)");
    expect(RAMP12(37, 37).bg).toBe("rgb(184,58,58)");
    at(<TwelveWeeks m={M} mine={new Set()} />, "/sectors/rotation?view=full");
    expect(document.querySelector(".rp-tkey")!.textContent).toContain("A row turning greener towards the right is climbing; one turning redder is falling back.");
    const first = () => document.querySelector("table.rp-12 tbody tr th")!.textContent;
    expect(first()).toMatch(/^1\. /);
    fireEvent.click(screen.getByRole("button", { name: "Sort by 12 weeks" }));
    const d = (r: RotationRow) => { const w = M.rank_weeks.slice(-12)[0], v = r.rank_history.find((p) => p.date === w)?.rank; return v == null || r.rank == null ? -1e9 : v - r.rank; };
    const top = [...M.rows].filter((r) => r.rank != null).sort((a, c) => d(c) - d(a))[0];
    expect(first()).toBe(`${top.rank}. ${short(top.name)}`);
    expect(screen.getByRole("button", { name: "Sort by 12 weeks" }).closest("th")!.getAttribute("aria-sort")).toBe("descending");
    fireEvent.click(screen.getByRole("button", { name: /^Sort by Industry · Rank now$/ }));
    expect(first()).toMatch(/^1\. /);
  });
});

// ------------------------------------------------------------------------------------------------ G5: the bar
describe("G5: the bar on the full table pages", () => {
  it("Pulse: Every number · Six months, week by week · Standout stocks; the page hides the box's own tabs; a press shows the view", () => {
    at(<SectorPulsePage />, "/sectors?view=full");
    const bar = document.querySelector(".sx-stepbar.spx-fullbar")!;
    expect([...bar.querySelectorAll("button.sx-step")].map((b) => b.textContent)).toEqual(["1Every number", "2Six months, week by week", "3Standout stocks"]);
    expect(document.querySelector('[data-testid="sector-pulse"]')!.className).toContain("spx-fullbar-on");
    expect(bar.querySelector("button.on")!.getAttribute("aria-current")).toBe("step");
    fireEvent.click(within(bar as HTMLElement).getByRole("button", { name: /Six months, week by week/ }));
    expect(bar.querySelector("button.on")!.textContent).toBe("2Six months, week by week");
    expect(document.querySelector(".spx-six")).toBeTruthy();
    expect(screen.getByRole("tab", { name: /Six months, week by week/ }).getAttribute("aria-selected")).toBe("true");
    // the box's own tab still works, and the bar follows it
    fireEvent.click(screen.getByRole("tab", { name: /Every number/ }));
    expect(bar.querySelector("button.on")!.textContent).toBe("1Every number");
  });
  it("Rotation: Ranking · Six months of ranks · 12-week change · May change next week, with its count", () => {
    at(<SectorRotationPage />, "/sectors/rotation?view=full");
    const bar = document.querySelector(".r49-barslot.spx-fullbar")!;
    expect([...bar.querySelectorAll("button.r49-st")].map((b) => b.textContent!.replace(/\d+$/, (n) => `(${n})`))).toEqual(["1Ranking", "2Six months of ranks", "312-week change", expect.stringMatching(/^4May change next week\(\d+\)$/)]);
    expect(document.querySelector('[data-testid="sector-rotation"]')!.className).toContain("spx-fullbar-on");
    fireEvent.click(within(bar as HTMLElement).getByRole("button", { name: /12-week change/ }));
    expect(document.querySelector("table.rp-12")).toBeTruthy();
  });
  it("arrow keys move along the bar", () => {
    const pick = vi.fn();
    render(<FullBar views={[{ key: "a", label: "A" }, { key: "b", label: "B" }]} cur="a" onPick={pick} />);
    fireEvent.keyDown(screen.getByRole("button", { name: /A/ }), { key: "ArrowRight" });
    expect(pick).toHaveBeenCalledWith("b");
  });
});

// ------------------------------------------------------------------------------------------------ K4: the floating bar
describe("K4: the opened row's floating bar", () => {
  it("hidden while the row does not fill the screen; shown with the name, the tabs and Close while it spans the top; Close closes the row", () => {
    const row = document.createElement("tr");
    document.body.appendChild(row);
    let rect = { top: 300, bottom: 600 };
    row.getBoundingClientRect = () => ({ ...rect, left: 0, right: 800, width: 800, height: rect.bottom - rect.top, x: 0, y: rect.top, toJSON: () => null }) as DOMRect;
    const close = vi.fn(), onTab = vi.fn(), moved = vi.fn();
    window.addEventListener(BARS_MOVED, moved);
    const { rerender } = render(<XFloat row={row} name="Banks" tabs={[{ key: "stocks", label: "Stocks" }, { key: "sub", label: "Sub-industries" }]} tab="stocks" onTab={onTab} onClose={close} />);
    const bar = document.querySelector(".spx-xfloat") as HTMLElement;
    expect(bar.hidden).toBe(true);
    expect(bar.hasAttribute("data-stuck")).toBe(true);                                               // pinned headers sit under it
    rect = { top: -400, bottom: 900 };
    act(() => { window.dispatchEvent(new Event("scroll")); });
    rerender(<XFloat row={row} name="Banks" tabs={[{ key: "stocks", label: "Stocks" }, { key: "sub", label: "Sub-industries" }]} tab="stocks" onTab={onTab} onClose={close} />);
    return new Promise<void>((done) => requestAnimationFrame(() => requestAnimationFrame(() => {
      expect(bar.hidden).toBe(false);
      expect(bar.querySelector(".spx-xfloat-n")!.textContent).toBe("Banks");
      expect([...bar.querySelectorAll(".spx-xfloat-t button")].map((b) => b.textContent)).toEqual(["Stocks", "Sub-industries"]);
      expect(moved).toHaveBeenCalled();
      fireEvent.click(within(bar).getByRole("button", { name: "Sub-industries" }));
      expect(onTab).toHaveBeenCalledWith("sub");
      fireEvent.click(within(bar).getByRole("button", { name: "Close Banks" }));
      expect(close).toHaveBeenCalled();
      window.removeEventListener(BARS_MOVED, moved);
      row.remove();
      done();
    })));
  });
  it("the table's own pinned header steps aside over an opened row", () => {
    function T({ open }: { open: boolean }) {
      const ref = useRef<HTMLTableElement>(null);
      usePinnedHead(ref, [open]);
      return <table ref={ref}><thead className="own"><tr><th>Name</th></tr></thead><tbody><tr><td>a</td></tr>{open && <tr className="sp-xrow"><td>panel</td></tr>}</tbody></table>;
    }
    const spy = vi.spyOn(HTMLElement.prototype, "getBoundingClientRect").mockImplementation(function (this: HTMLElement) {
      const r = (top: number, bottom: number) => ({ top, bottom, left: 0, right: 100, width: 100, height: bottom - top, x: 0, y: top, toJSON: () => null }) as DOMRect;
      if (this.tagName === "THEAD") return r(-500, -460);
      if (this.tagName === "TABLE") return r(-500, 2000);
      if (this.classList.contains("sp-xrow")) return r(-300, 1500);
      return r(0, 0);
    });
    const { rerender } = render(<T open={false} />);
    const head = document.querySelector("thead.own") as HTMLElement;
    expect(head.style.visibility).toBe("");
    expect(head.style.transform).toBe("translateY(500px)");
    rerender(<T open />);
    expect(head.style.visibility).toBe("hidden");
    spy.mockRestore();
  });
});

// ------------------------------------------------------------------------------------------------ L4 and the phone bar: the stylesheet
describe("L4 and K4 on a phone: the pack's rules are in the stylesheet the tables now carry the classes for", () => {
  const css = readFileSync(resolve(__dirname, "../styles/sectors-premium.css"), "utf8");
  it("L4: cell padding and the name column's cap with the State column; 4 px squares below 1320", () => {
    expect(css).toMatch(/table\.sx-ft\.spx-statecol/);
    expect(css).toMatch(/spx-statecol td\.spx-td-strip \.spx-strip-c \{ grid-auto-columns: 4px; \}/);
  });
  it("the phone's floating bar: a compact name, compact tabs and Close as ×", () => {
    expect(css).toMatch(/\.spx-xfloat-x::before \{ content: "×"/);
  });
  it("a pinned header is opaque, the opened row's list and Rotation's ranking included", () => {
    expect(css).toContain("html .wrap.sx.sp.sx-new .sp-xrow .spx-xtb > thead.sx-pinned > tr > :is(th, td),");   // task #625: its empty cells too
    expect(css).toMatch(/table\.rp-full\.th-float > thead > tr > :is\(th, td\) \{ background: var\(--bg, var\(--spx-c8\)\) !important; \}/);
  });
});
