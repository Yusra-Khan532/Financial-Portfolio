// @vitest-environment jsdom
// Task #537 (dev pack 47 v4.4): Inside a sector on Sector Pulse and Sector Rotation, and the ticker rule.
//  J2  Strongest stocks | Sub-industries (arrow keys switch them; the last tab stays when another sector is picked)
//  H6, K3  the sub-industry panel of the sector picked: four figures, a row per sub-industry with a reading that opens to its stocks, the small ones together,
//          the unclassified on one line; one sub-industry that is the whole sector: one line, no tab
//  J7  the 6-month bar beside the number; K8 sorting on stock, 6-month return, against its peers, FinLit Prism and both technical scores
//  K1, G3  a ticker only, a link to /stocks/{TICKER} in a new tab, the card on hover or focus, a 20 px logo or the first letter on a neutral tile
//  Standout stocks: tickers only, linked, with the card; the sector name opens the sector page
import { act, cleanup, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { MemoryRouter } from "react-router";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import type { Board, GroupRow, LeaderFlag, RankedStock } from "../../../lib/sectors";
import type { RotationMap, RotationRow } from "../../../lib/rotation";

type Cls = Record<string, string | null>;
const st = vi.hoisted(() => ({ pages: {} as Record<string, unknown>, cls: {} as Record<string, string | null>, sector: "Realty", logos: new Map<string, string>(), calls: [] as string[] }));
vi.mock("../../../lib/api", async (orig) => ({
  ...(await orig<typeof import("../../../lib/api")>()),
  apiGet: vi.fn((url: string) => {
    st.calls.push(url);
    if (url.startsWith("/api/taxonomy/companies")) {
      const syms = decodeURIComponent(url.split("symbols=")[1]).split(",");
      return Promise.resolve({ companies: Object.fromEntries(syms.filter((s) => s in st.cls && st.cls[s]).map((s) => [s, { symbol: s, isin: null, macro_sector: null, sector: st.sector, industry: null, basic_industry: st.cls[s], source: "basic_industry", note: null }])) });
    }
    if (url.startsWith("/api/taxonomy/company/")) { const s = decodeURIComponent(url.split("/").pop()!); return Promise.resolve({ symbol: s, isin: null, macro_sector: null, sector: st.sector, industry: null, basic_industry: st.cls[s] ?? null, source: null, note: null }); }
    if (url.startsWith("/api/sectors/membership")) return Promise.resolve({ groups: {} });
    const m = url.match(/^\/api\/sectors\/([a-z0-9-]+)/);
    if (m && st.pages[m[1]]) return Promise.resolve(st.pages[m[1]]);
    return new Promise(() => {});
  }),
}));
vi.mock("../../CoLogo", async (orig) => ({ ...(await orig<typeof import("../../CoLogo")>()), useLogoMap: () => st.logos }));
vi.mock("../../../lib/prismScores", async (orig) => ({ ...(await orig<typeof import("../../../lib/prismScores")>()),
  // S0 to S11 by 6-month return; Prism and the technical scores in another order, so each column's sort differs from the list's own; S5 is not rated
  usePrismScores: (syms: string[]) => Object.fromEntries(syms.map((s) => { const i = Number(s.slice(1)); return [s, i === 5 ? { rated: false, final: null, label: null, status: "NOT_RATED", parts: null, shortTerm: { score: null, word: "" }, longTerm: { score: null, word: "" } }
    : { rated: true, final: 40 + ((i * 7) % 12) * 4, label: "Healthy", status: "RATED", parts: null, shortTerm: { score: -60 + ((i * 5) % 12) * 10, word: "" }, longTerm: { score: 90 - ((i * 3) % 12) * 15, word: "" } }]; })) }));
vi.mock("../../../lib/ui", () => ({ useUI: () => ({ plan: "gold", has: () => true, toast: vi.fn(), upgrade: vi.fn() }),
  TIER: { basic: { n: "Basic", ic: "sprout", tc: "--t-basic" }, silver: { n: "Silver", ic: "medal", tc: "--t-silver" }, gold: { n: "Gold", ic: "crown", tc: "--t-gold" } } }));
vi.mock("../../../lib/auth", () => ({ useAuth: () => ({ user: { id: "u" }, seesAll: false }) }));
vi.mock("../../../lib/watchlist", () => ({ useWatchlist: () => ({ lists: [], meta: {} }) }));
import { InsideSector } from "./PulseChecks";
import { Inside } from "../../rotation/pack/Rotation332";
import { StandoutTable } from "./StandoutTable";
import { StockLogo, Ticker } from "./Stock537";
import { useShowWords } from "../../../lib/groupWords";
function Sectors({ children }: { children: React.ReactNode }) { useShowWords("sectors"); return <>{children}</>; }

const PEERS = ["Leader", "In line", "Laggard", null];
/** 15 counted stocks, S0 the strongest; names end in "Limited"; S3 has no peer label */
const stocksOf = (n = 15): RankedStock[] => Array.from({ length: n }, (_, i) => ({ symbol: "S" + i, name: `Stock ${i} Limited`, industry: "x", close: 100, traded_today: true, rank_6m: i + 1, return_6m_pct: 60 - i * 7.5,
  quarter: Math.min(4, Math.floor(i / 4) + 1), quarter_name: ["Top quarter", "2nd quarter", "3rd quarter", "Bottom quarter"][Math.min(3, Math.floor(i / 4))], leader_flag: null, amfi_category: null, peer_label: i === 3 ? null : PEERS[i % 3] }));
/** sub-industries: Alpha 6 stocks, Beta 5, Gamma 2, two not classified */
const MIXED: Cls = { S0: "Alpha", S1: "Beta", S2: "Alpha", S3: "Alpha", S4: "Beta", S5: "Gamma", S6: "Alpha", S7: "Beta", S8: "Alpha", S9: "Beta", S10: "Alpha", S11: "Beta", S12: "Gamma", S13: null, S14: null };
/** one sub-industry is the whole sector: 13 of 15, two not classified */
const ONE: Cls = Object.fromEntries(Array.from({ length: 15 }, (_, i) => ["S" + i, i < 13 ? "Residential, Commercial Projects" : null]));

const grow = (o: Partial<GroupRow>) => ({ name: "Realty", slug: "realty", kind: "sector", industries: [], state_code: "washout", breadth: { above_9: 50, above_20: 60, above_50: 40 }, stocks_counted: 15, ...o } as GroupRow);
const board = { rows: [grow({ name: "Realty", slug: "realty" }), grow({ name: "Financial Services", slug: "financial-services" })] } as unknown as Board;
const page = (stocks: RankedStock[] | null) => ({ ...grow({}), stocks, locked: null });
const wrap = (el: React.ReactNode) => render(<QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}><MemoryRouter>{el}</MemoryRouter></QueryClientProvider>);

beforeEach(() => { st.pages = { realty: page(stocksOf()), "financial-services": page(stocksOf()) }; st.cls = MIXED; st.sector = "Realty"; st.logos = new Map(); st.calls = []; });
afterEach(cleanup);

const rows = () => [...document.querySelectorAll("table.spx-intb > tbody > tr")];
const syms = () => rows().map((r) => r.querySelector("a[data-sym]")!.getAttribute("data-sym")!);
const head = (name: RegExp) => screen.getByRole("button", { name });
const pulse = async () => { wrap(<InsideSector b={board} mine={new Set()} symbols={[]} />); await screen.findByRole("table"); };
const showAll = () => fireEvent.click(screen.getByRole("button", { name: /^Show all 12/ }));

describe("Inside a sector, Pulse: Strongest stocks | Sub-industries (J2) and the sub-industry panel (H6, K3)", () => {
  it("two tabs, the stocks first; arrow keys switch; the panel has four figures, a row per sub-industry with 5 or more stocks that opens to its stocks, the small ones together, the unclassified on one line", async () => {
    await pulse();
    const tl = await screen.findByRole("tablist", { name: "Inside this industry" });
    const tabs = within(tl).getAllByRole("tab");
    expect(tabs.map((t) => t.textContent)).toEqual(["Strongest stocks", "Sub-industries 3"]);
    expect(tabs[0].getAttribute("aria-selected")).toBe("true");
    fireEvent.keyDown(tl, { key: "ArrowRight" });
    expect(within(tl).getByRole("tab", { name: /Sub-industries/ }).getAttribute("aria-selected")).toBe("true");
    const panel = screen.getByRole("tabpanel");
    expect(panel.id).toMatch(/-p-sub$/);
    expect(document.querySelector("table.spx-intb")!.closest("[hidden]")).toBeTruthy();         // the stocks are behind their tab
    const kpi = [...panel.querySelectorAll(".spx-sb-kpi > div")].map((d) => d.textContent);
    expect(kpi).toHaveLength(4);
    expect(kpi[0]).toBe("3NSE sub-industries");
    expect(kpi[1]).toBe("2with 5 or more stocks, enough for a reading");
    expect(kpi[2]).toMatch(/^\+7\.5%middle stock of Realty, 6 months$/);                       // the middle of 15: S7, +7.5%
    expect(kpi[3]).toBe("Alphastrongest: middle stock +26.3%; weakest Beta +7.5%");
    const subRows = [...panel.querySelectorAll("tr.spx-sb-r:not(.spx-sb-sm)")];
    expect(subRows.map((r) => r.querySelector("th")!.textContent)).toEqual(["Alpha", "Beta"]);  // strongest middle stock first
    const alpha = within(subRows[0] as HTMLElement).getByRole("button", { name: "Alpha" });
    expect(alpha.getAttribute("aria-expanded")).toBe("false");
    fireEvent.click(alpha);
    const opened = document.getElementById(alpha.getAttribute("aria-controls")!)!;
    expect(opened.hidden).toBe(false);
    expect([...opened.querySelectorAll("a[data-sym]")].map((a) => a.textContent)).toEqual(["S0", "S2", "S3", "S6", "S8", "S10"]);
    for (const a of opened.querySelectorAll("a[data-sym]")) { expect(a.getAttribute("href")).toBe(`/stocks/${a.textContent}`); expect(a.getAttribute("target")).toBe("_blank"); }
    const small = screen.getByRole("button", { name: /1 smaller sub-industry/ });
    expect(small.textContent).toContain("2 stocks, fewer than 5: too few for a reading");
    fireEvent.click(small);
    expect(document.getElementById(small.getAttribute("aria-controls")!)!.textContent).toContain("Gamma");
    const nc = panel.querySelector(".spx-sb-nc")!;
    expect(nc.textContent).toMatch(/^No NSE sub-industry yet/);
    expect([...nc.querySelectorAll("a[data-sym] > b")].map((a) => a.textContent)).toEqual(["S13", "S14"]);
  });
  it("the tab stays when another sector is picked", async () => {
    await pulse();
    fireEvent.click(await screen.findByRole("tab", { name: /Sub-industries/ }));
    fireEvent.click(screen.getByRole("button", { name: /^Industry Realty/ }));
    fireEvent.click(within(screen.getByRole("listbox")).getByRole("option", { name: /Financial Services/ }));
    expect((await screen.findByRole("tab", { name: /Sub-industries/ })).getAttribute("aria-selected")).toBe("true");
  });
  it("one sub-industry that is the whole sector (Realty, Construction, Construction Materials): one line above the stocks, no tab, the unclassified on hover", async () => {
    st.cls = ONE;
    await pulse();
    const line = await waitFor(() => { const l = document.querySelector(".spx-inside .spx-onesub"); expect(l).toBeTruthy(); return l!; });
    expect(line.textContent).toBe("Sub-industryResidential, Commercial Projects13 of 15 counted stocks: the industry's reading is this sub-industry's reading2 not classified yet");
    expect(line.querySelector(".spx-onesub-nc")!.getAttribute("title")).toBe("S13, S14");
    expect(screen.queryByRole("tablist")).toBeNull();
    expect(rows()).toHaveLength(5);                                            // the stocks show, no tab in the way
  });
  it("the sector's page is one link away; the Platinum lock on the stock list stays as it was", async () => {
    await pulse();
    expect(screen.getByRole("link", { name: "Open the Realty page →" }).getAttribute("href")).toBe("/sectors/realty");
    cleanup();
    st.pages = { realty: page(null) };
    wrap(<InsideSector b={board} mine={new Set()} symbols={[]} />);
    expect(await screen.findByText("The stocks of each industry are part of the Platinum plan")).toBeTruthy();
    expect(screen.queryByRole("tablist")).toBeNull();
  });
});

describe("Inside a sector: the 6-month bar (J7) and sorting (K8)", () => {
  it("a bar from zero beside every 6-month return, scaled to the column's largest move", async () => {
    await pulse();
    const bars = rows().map((r) => r.querySelector("td.spx-rbc .spx-rb > i") as HTMLElement);
    expect(bars.every(Boolean)).toBe(true);
    expect(bars[0].className).toBe("up"); expect(bars[0].style.width).toBe("50%");         // +60.0%: the column's largest move
    expect(rows()[0].querySelector("td.spx-rbc")!.textContent).toBe("+60.0%");                 // the number stays beside the bar
  });
  it("each added column: the first press puts the best first, the second reverses, the third goes back; rows with no value go last both ways", async () => {
    await pulse();
    showAll();
    const own = syms();
    expect(own).toEqual(Array.from({ length: 12 }, (_, i) => "S" + i));
    const th = (n: RegExp) => head(n).closest("th")!;
    // stock: A to Z, then Z to A
    fireEvent.click(head(/^Sort by Stock$/));
    expect(th(/^Sort by Stock$/).getAttribute("aria-sort")).toBe("ascending");
    expect(syms()).toEqual([...own].sort((a, b) => a.localeCompare(b, "en-IN", { sensitivity: "base" })));
    fireEvent.click(head(/^Sort by Stock$/));
    expect(syms()).toEqual([...own].sort((a, b) => b.localeCompare(a, "en-IN", { sensitivity: "base" })));
    fireEvent.click(head(/^Sort by Stock$/));
    expect(syms()).toEqual(own); expect(th(/^Sort by Stock$/).getAttribute("aria-sort")).toBe("none");
    // 6-month return: the largest first (its own order), then the smallest
    fireEvent.click(head(/^Sort by 6.month return$/));
    expect(th(/^Sort by 6.month return$/).getAttribute("aria-sort")).toBe("descending");
    expect(syms()).toEqual(own);
    fireEvent.click(head(/^Sort by 6.month return$/));
    expect(syms()).toEqual([...own].reverse());
    fireEvent.click(head(/^Sort by 6.month return$/));
    // against its peers: Leader, In line, Laggard; S3 has none and goes last both ways
    fireEvent.click(head(/^Sort by Against its peers$/));
    const peers = () => rows().map((r) => r.querySelector("td:nth-child(3)")!.textContent);
    expect(peers()).toEqual(["Leader", "Leader", "Leader", "In line", "In line", "In line", "In line", "Laggard", "Laggard", "Laggard", "Laggard", "–"]);
    fireEvent.click(head(/^Sort by Against its peers$/));
    expect(peers()).toEqual(["Laggard", "Laggard", "Laggard", "Laggard", "In line", "In line", "In line", "In line", "Leader", "Leader", "Leader", "–"]);
    expect(syms().at(-1)).toBe("S3");
    fireEvent.click(head(/^Sort by Against its peers$/));
    expect(syms()).toEqual(own);
    // FinLit Prism and both technical scores: the highest first; S5 has no score and goes last both ways
    for (const [n, col] of [[/^Sort by Prism Fundamental$/, 4], [/^Sort by Short.term technical$/, 5], [/^Sort by Long.term technical$/, 6]] as [RegExp, number][]) {
      const val = () => rows().map((r) => { const m = r.querySelector(`td:nth-child(${col})`)!.textContent!.match(/[+−-]?\d+/); return m ? Number(m[0].replace("−", "-")) : null; });
      fireEvent.click(head(n));
      const down = val();
      expect(down.at(-1)).toBeNull(); expect(syms().at(-1)).toBe("S5");
      expect(down.slice(0, -1)).toEqual([...down.slice(0, -1)].sort((a, b) => b! - a!));
      fireEvent.click(head(n));
      const up = val();
      expect(up.at(-1)).toBeNull(); expect(syms().at(-1)).toBe("S5");
      expect(up.slice(0, -1)).toEqual([...up.slice(0, -1)].sort((a, b) => a! - b!));
      fireEvent.click(head(n));
      expect(syms()).toEqual(own);
    }
  });
  it("on a phone a Sort by select gives the same orders (the header row is hidden there)", async () => {
    await pulse();
    showAll();
    const sel = screen.getByRole("combobox", { name: "Sort by" }) as HTMLSelectElement;
    expect([...sel.options].map((o) => o.textContent)).toContain("6-month return: lowest first");
    fireEvent.change(sel, { target: { value: "r6:1" } });
    expect(syms()[0]).toBe("S11");
    expect(head(/^Sort by 6.month return$/).closest("th")!.getAttribute("aria-sort")).toBe("ascending");
    fireEvent.change(sel, { target: { value: "" } });
    expect(syms()[0]).toBe("S0");
  });
});

describe("Stocks: the ticker rule (K1) and one stock cell (G3)", () => {
  it("every cell shows the ticker only, a link to /stocks/{TICKER} in a new tab; no company name in the cell", async () => {
    await pulse();
    const a = rows()[0].querySelector("a[data-sym]")!;
    expect(a.textContent).toBe("SS0");                                         // the letter tile, then the ticker
    expect(a.querySelector("b")!.textContent).toBe("S0");
    expect(a.getAttribute("href")).toBe("/stocks/S0");
    expect(a.getAttribute("target")).toBe("_blank");
    expect(a.getAttribute("rel")).toBe("noopener");
    expect(document.querySelector("table.spx-intb")!.textContent).not.toContain("Stock 0");
  });
  it("hover or keyboard focus shows the card: short name, sector and sub-industry, 6-month return, quarter, peer label, where it goes; a tap does not", async () => {
    await pulse();
    await screen.findByRole("tablist");                                       // the sub-industries are in
    const a = rows()[0].querySelector("a[data-sym]") as HTMLElement;
    fireEvent.mouseEnter(a);
    const card = document.getElementById(a.getAttribute("aria-describedby")!)!;
    expect(card.getAttribute("role")).toBe("tooltip");
    expect([...card.children].map((c) => c.textContent)).toEqual(["S0", "Stock 0", "Realty · Alpha", "+60.0% in 6 months · Top quarter · Leader", "Opens the company report "]);
    fireEvent.mouseLeave(a);
    expect(document.querySelector(".spx-hc")).toBeNull();
    act(() => a.focus());
    expect(document.querySelector(".spx-hc")!.textContent).toContain("Stock 0");
    fireEvent.keyDown(window, { key: "Escape" });
    expect(document.querySelector(".spx-hc")).toBeNull();
    act(() => a.blur());
    const b = rows()[1].querySelector("a[data-sym]") as HTMLElement;
    fireEvent.touchStart(b); fireEvent.mouseEnter(b);                          // a phone: the tap opens the report, no card
    expect(document.querySelector(".spx-hc")).toBeNull();
  });
  it("a stock with no sub-industry and no peer label says so in its card", async () => {
    await pulse();
    showAll();
    await screen.findByRole("tablist");
    const s3 = rows().find((r) => r.querySelector("a[data-sym]")!.getAttribute("data-sym") === "S3")!.querySelector("a[data-sym]") as HTMLElement;
    fireEvent.mouseEnter(s3);
    expect(document.querySelector(".spx-hc-f")!.textContent).toBe("+37.5% in 6 months · Top quarter");
    cleanup();
    st.cls = { ...MIXED, S0: null };
    await pulse();
    await screen.findByRole("tablist");
    fireEvent.mouseEnter(rows()[0].querySelector("a[data-sym]")!);
    expect(document.querySelector(".spx-hc-r")!.textContent).toBe("Realty · No NSE sub-industry yet");
  });
  it("G3: the logo at 20 px; with none, or one that fails to load, the ticker's first letter on a neutral tile", () => {
    st.logos = new Map([["AAA", "/logos/aaa.png"]]);
    wrap(<><StockLogo symbol="AAA" /><StockLogo symbol="bbb" /></>);
    const [a, b] = [...document.querySelectorAll(".gs-logo.spx-lg")] as HTMLElement[];
    const img = a.querySelector("img")!;
    expect(img.getAttribute("width")).toBe("20"); expect(img.getAttribute("alt")).toBe("");
    expect(b.className).toContain("spx-mono"); expect(b.textContent).toBe("B");
    fireEvent.error(img);
    expect(a.className).toContain("spx-mono"); expect(a.textContent).toBe("A"); expect(a.querySelector("img")).toBeNull();
    expect(a.getAttribute("aria-hidden")).toBe("true");
  });
  it("the card fetches what the cell lacks once (the sector's list), and says why when the plan does not list the stocks", async () => {
    wrap(<Ticker s={{ symbol: "S2", name: "Stock 2 Limited" }} slug="realty" sector="Realty" />);
    const a = screen.getByRole("link", { name: "S2" });
    fireEvent.mouseEnter(a);
    await waitFor(() => expect(document.querySelector(".spx-hc-f")!.textContent).toBe("+45.0% in 6 months · Top quarter · Laggard"));
    expect(document.querySelector(".spx-hc-r")!.textContent).toBe("Realty · Alpha");
    cleanup();
    st.pages = { realty: page(null) };
    wrap(<Ticker s={{ symbol: "S2", name: "Stock 2 Limited" }} slug="realty" sector="Realty" />);
    fireEvent.mouseEnter(screen.getByRole("link", { name: "S2" }));
    await waitFor(() => expect(document.querySelector(".spx-hc-f")!.textContent).toBe("Its 6-month figures come with the plans that list each sector's stocks."));
  });
});

describe("Standout stocks: tickers only (the 4.3 note), linked, with the card; the sector opens its page", () => {
  const flags: LeaderFlag[] = [
    { symbol: "S1", name: "Stock 1 Limited", group: "Realty", group_slug: "realty", tier: "Full", tier_code: 2, sessions_ago: 0, new_today: true, quarter: 1, state: "Washout" } as LeaderFlag,
    { symbol: "S4", name: "Stock 4 Limited", group: "Financial Services", group_slug: "financial-services", tier: "Early", tier_code: 1, sessions_ago: 3, new_today: false, quarter: 2, state: "Washout" } as LeaderFlag,
  ];
  it("one stock cell per row: logo tile and ticker, no name; a new-tab link to the report; the sector a link to its page", async () => {
    wrap(<StandoutTable b={{ ...board, leader_flags: flags }} first={5} />);
    const t = document.querySelector("table.sp-stand")!;
    const links = [...t.querySelectorAll("tbody a[data-sym]")];
    expect(links.map((a) => a.querySelector("b")!.textContent)).toEqual(["S1", "S4"]);
    for (const a of links) { expect(a.getAttribute("href")).toBe(`/stocks/${a.getAttribute("data-sym")}`); expect(a.getAttribute("target")).toBe("_blank"); expect(a.querySelector(".gs-logo.spx-lg")).toBeTruthy(); }
    expect(t.querySelector("tbody")!.textContent).not.toMatch(/Stock [14]/);
    expect(t.querySelector(".big")).toBeNull();
    expect(within(t as HTMLElement).getByRole("link", { name: "Financial Services" }).getAttribute("href")).toBe("/sectors/financial-services");
    fireEvent.mouseEnter(links[0]);
    const card = document.querySelector(".spx-hc")!;
    expect(card.querySelector(".spx-hc-n")!.textContent).toBe("Stock 1");
    await waitFor(() => expect(card.querySelector(".spx-hc-f")!.textContent).toBe("+52.5% in 6 months · Top quarter · In line"));
    await waitFor(() => expect(card.querySelector(".spx-hc-r")!.textContent).toBe("Realty · Beta"));
  });
});

describe("Inside a sector, Rotation: the same tabs, panel, bar, sorting and tickers", () => {
  const rrow = (slug: string, name: string) => ({ slug, name, corner: "ahead_gaining", rank: 1 } as unknown as RotationRow);
  const m = { rows: [rrow("realty", "Realty"), rrow("financial-services", "Financial Services")] } as unknown as RotationMap;
  it("tabs, the sub-industry panel, the one line, the bar, a sorting header and the ticker link", async () => {
    wrap(<Sectors><Inside m={m} held={[]} watched={[]} pulse={new Map()} sectors syms={new Set()} /></Sectors>);
    const tl = await screen.findByRole("tablist", { name: "Inside this sector" });
    expect(within(tl).getAllByRole("tab").map((t) => t.textContent)).toEqual(["Strongest stocks", "Sub-industries 3"]);
    expect(rows()[0].querySelector(".spx-rb > i")).toBeTruthy();
    const a = rows()[0].querySelector("a[data-sym]")!;
    expect(a.getAttribute("href")).toBe("/stocks/S0"); expect(a.getAttribute("target")).toBe("_blank");
    fireEvent.click(head(/^Sort by 6.month return$/)); fireEvent.click(head(/^Sort by 6.month return$/));
    expect(syms()[0]).toBe("S11");                                             // the fold keeps 5 rows, the weakest of the 12 first
    expect(rows()).toHaveLength(5);
    fireEvent.click(within(tl).getByRole("tab", { name: /Sub-industries/ }));
    expect(screen.getByRole("tabpanel").querySelectorAll(".spx-sb-kpi > div")).toHaveLength(4);
    cleanup();
    st.cls = ONE;
    wrap(<Sectors><Inside m={m} held={[]} watched={[]} pulse={new Map()} sectors syms={new Set()} /></Sectors>);
    await waitFor(() => expect(document.querySelector(".spx-inside .spx-onesub")!.textContent).toContain("13 of 15 counted stocks: the sector's reading is this sub-industry's reading"));
    expect(screen.queryByRole("tablist")).toBeNull();
  });
});
