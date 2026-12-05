// @vitest-environment jsdom
// Task #537 (dev pack 47 v4.4): the sector page and the industry page, /sectors/{slug} (README K5 and L7, the page's half of L3 "up", K1 and K8 on this page,
// the page's own nav of K6/K9-4.3e, and the calmer words of G7). The server's Finance readings of 6 Nov 2026 (year and Sector Rotation) with a stock list of 20
// made-up tickers, as a Platinum member gets it; NSE's sub-industries, the boards and the member's shares come through the mocked API.
import { act, cleanup, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { MemoryRouter, Route, Routes, useLocation } from "react-router";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import base from "../lib/__fixtures__/industry-6nov/finance.json";
import year from "../lib/__fixtures__/industry-6nov/finance-year.json";
import rot from "../lib/__fixtures__/industry-6nov/finance-rot.json";
import { prefs } from "../lib/prefs";
import { calm, kindOf, pageLink } from "../components/sectors/pack/SectorPage";

// ------------------------------------------------------------------------------------------------ the data
const PEERS = ["Leader", "In line", "Laggard"], Q = ["Top quarter", "2nd quarter", "3rd quarter", "Bottom quarter"];
const SYMS = Array.from({ length: 20 }, (_, i) => `STK${String(i + 1).padStart(2, "0")}`);
/** 20 stocks, strongest first: STK01 +40%, each next 3 points lower; Leader / In line / Laggard in turn (7 leaders, 6 laggards); STK02 and STK07 are standouts. */
const STOCKS = SYMS.map((symbol, i) => ({
  symbol, name: `Stock ${i + 1} Limited`, industry: "Finance", close: 100, traded_today: true, rank_6m: i + 1, return_6m_pct: 40 - 3 * i, quarter: Math.floor(i / 5) + 1, quarter_name: Q[Math.floor(i / 5)],
  leader_flag: symbol === "STK02" ? { tier: "Full flag", tier_code: 2, sessions_ago: 0, new_today: false } : symbol === "STK07" ? { tier: "Early flag", tier_code: 1, sessions_ago: 2, new_today: false } : null,
  amfi_category: null, peer_label: PEERS[i % 3],
}));
const BANK = "Private Sector Bank", NBFC = "Non Banking Financial Company (NBFC)";
const SECTOR = { ...base, name: "Financial Services", slug: "financial-services", kind: "sector", sector: "Financial Services", industries: ["Banks", "Finance", "Capital Markets", "Insurance"],
  stocks: STOCKS, stocks_counted: 20, stocks_listed: 23, locked: {}, plan: "platinum",
  not_counted: { count: 3, text: "", stocks: [{ symbol: "NCA", name: "Nc A Limited" }, { symbol: "NCB", name: "Nc B Limited" }, { symbol: "NCC", name: "Nc C Limited" }] } };
const INDUSTRY = { ...SECTOR, name: "Finance", slug: "finance", kind: "industry", industries: ["Finance", "Housing Finance", "Microfinance", "Other Financial Services"] };
const ind = (name: string, slug: string, sector: string, n: number, code: string, corner: string | null, rank: number | null) => ({ name, slug, sector, kind: "industry", stocks_counted: n, state_code: code, rotation: corner ? { corner, rank } : null });

const st = vi.hoisted(() => ({
  page: null as unknown, rot: null as unknown, year: null as unknown, yearErr: false, user: null as unknown, oneSub: false,
  holdings: [] as { symbol: string; qty: number }[], calls: [] as string[], api: {} as Record<string, unknown>,
}));
const q = (d: unknown, err = false) => (err ? { data: undefined, isLoading: false, isError: true, error: new Error("down"), refetch: () => {} } : { data: d ?? undefined, isLoading: false, isError: false, error: null, refetch: () => {} });
vi.mock("../lib/sectors", async (orig) => ({ ...(await orig<typeof import("../lib/sectors")>()), useSectorPage: () => q(st.page) }));
vi.mock("../lib/sectorExtra", async (orig) => ({ ...(await orig<typeof import("../lib/sectorExtra")>()), useIndustryYear: () => q(st.year, st.yearErr) }));
vi.mock("../lib/rotation", async (orig) => ({ ...(await orig<typeof import("../lib/rotation")>()), useRotationCard: () => q(st.rot) }));
vi.mock("../lib/auth", () => ({ useAuth: () => ({ user: st.user }) }));
vi.mock("../lib/portfolio", async (orig) => ({ ...(await orig<typeof import("../lib/portfolio")>()), usePortfolio: () => ({ holdings: st.holdings }) }));
vi.mock("../lib/myInvest", async (orig) => ({ ...(await orig<typeof import("../lib/myInvest")>()), sharesBody: (hs: { symbol: string; qty: number }[]) => ({ shares: hs.map((h) => ({ symbol: h.symbol, qty: h.qty })) }) }));
vi.mock("../lib/api", async (orig) => ({
  ...(await orig<typeof import("../lib/api")>()),
  apiGet: (u: string) => {
    st.calls.push(u);
    if (u.startsWith("/api/taxonomy/companies")) {
      const syms = decodeURIComponent(u.split("symbols=")[1]).split(",");
      return Promise.resolve({ companies: Object.fromEntries(syms.map((s) => [s, { basic_industry: st.oneSub || +s.slice(3) <= 12 ? "Private Sector Bank" : "Non Banking Financial Company (NBFC)" }])) });
    }
    if (u.startsWith("/api/sectors/membership")) return Promise.resolve({ groups: { STK03: { slug: "financial-services" }, STK05: { slug: "financial-services" }, OUT1: { slug: "it" } } });
    return u in st.api ? Promise.resolve(st.api[u]) : Promise.reject(new Error("not in this test"));
  },
  useSearchIndex: () => ({ data: { rows: Array.from({ length: 20 }, (_, i) => [`STK${String(i + 1).padStart(2, "0")}`]), mc: Array.from({ length: 20 }, (_, i) => (i < 5 ? 100000 : i < 10 ? 30000 : 5000)) } }),
  useSearchQuotes: (on: boolean) => ({ data: on ? { rows: [["STK03", 100], ["STK05", 100], ["OUT1", 100]] } : undefined }),
}));
vi.mock("../lib/ui", () => ({ useUI: () => ({ toast: vi.fn(), plan: "platinum", upgrade: vi.fn(), has: () => true }), TIER: { basic: { n: "Basic", ic: "sprout", tc: "--t-basic" }, silver: { n: "Silver", ic: "medal", tc: "--t-silver" }, gold: { n: "Gold", ic: "crown", tc: "--t-gold" } } }));
vi.mock("../lib/title", () => ({ useDocTitle: () => undefined }));
import { SectorIndustryPage } from "./SectorIndustry";

const scrollTo = vi.fn();
beforeEach(() => {
  localStorage.clear(); prefs.set({ sectorWatch: [] }, true);
  vi.stubGlobal("ResizeObserver", class { observe() {} unobserve() {} disconnect() {} });
  window.scrollTo = scrollTo as never; scrollTo.mockClear();
  Object.assign(st, { page: SECTOR, rot, year, yearErr: false, user: null, oneSub: false, holdings: [], calls: [] });
  st.api = {
    "/api/sectors?show=sectors": { rows: [{ name: "Financial Services", slug: "financial-services", sector: "Financial Services", kind: "sector", stocks_counted: 153, state_code: "washout", rotation: null }, { name: "Information Technology", slug: "information-technology", sector: "Information Technology", kind: "sector", stocks_counted: 50, state_code: "fading", rotation: null }] },
    "/api/sectors": { rows: [ind("Finance", "finance", "Financial Services", 67, "thrust_cap", "behind_slipping", 27), ind("Banks", "banks", "Financial Services", 40, "washout", "ahead_gaining", 3), ind("Capital Markets", "capital-markets", "Financial Services", 30, "confirmed", "ahead_slowing", 9), ind("Insurance", "insurance", "Financial Services", 9, "fading", null, null), ind("IT - Services", "it-services", "Information Technology", 50, "fading", "behind_gaining", 12)] },
  };
});
afterEach(cleanup);
let where = "";
const Where = () => { where = useLocation().pathname + useLocation().search; return null; };
const at = (path: string) => render(<QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}><MemoryRouter initialEntries={[path]}><Routes><Route path="/sectors/:slug" element={<><SectorIndustryPage /><Where /></>} /></Routes></MemoryRouter></QueryClientProvider>);
const sector = () => at("/sectors/financial-services?show=sectors");
const industry = () => { st.page = INDUSTRY; return at("/sectors/finance?show=industries"); };
const $ = (s: string) => document.querySelector(s) as HTMLElement | null;
const $$ = (s: string) => [...document.querySelectorAll<HTMLElement>(s)];
const text = (s: string) => ($(s)?.textContent ?? "").replace(/\s+/g, " ").trim();
const rows = () => $$("table.spx-st tbody tr").filter((r) => r.querySelector("a.spx-sym"));
const syms = () => rows().map((r) => r.querySelector("a.spx-sym")!.getAttribute("data-sym"));
/** the stock list once NSE's sub-industries have come in (the Sub-industry column appears with two of them) */
const stocksReady = () => waitFor(() => expect($$("table.spx-st td.spx-st-b").length).toBeGreaterThan(0));

// ------------------------------------------------------------------------------------------------ the tests
describe("which page an address opens, and the links into it", () => {
  it("?show=sectors and the pack's ?kind=sector are a sector; anything else, a bare address included, is the industry", () => {
    expect(kindOf(new URLSearchParams("show=sectors"))).toBe("sector");
    expect(kindOf(new URLSearchParams("kind=sector"))).toBe("sector");
    expect(kindOf(new URLSearchParams("show=industries"))).toBe("industry");
    expect(kindOf(new URLSearchParams("kind=industry"))).toBe("industry");
    expect(kindOf(new URLSearchParams(""))).toBe("industry");
    expect(pageLink("realty", "sector")).toBe("/sectors/realty?show=sectors");
    expect(pageLink("realty", "industry")).toBe("/sectors/realty?show=industries");
  });
  it("Capital Goods: the old industry address moves to the renamed group, the sector's page stays", () => {
    st.page = { ...SECTOR, name: "Capital Goods", slug: "capital-goods", sector: "Capital Goods" };
    at("/sectors/capital-goods?show=sectors");
    expect(screen.getByRole("heading", { level: 1, name: "Capital Goods" })).toBeTruthy();
    expect(where).toBe("/sectors/capital-goods?show=sectors");
    cleanup();
    st.page = INDUSTRY;
    at("/sectors/capital-goods");
    expect(where).toBe("/sectors/agricultural-commercial-construction-vehicles");
  });
});

describe("the header (K5): facts, chips and the four figures", () => {
  it("names the sector with its facts, its state for how long, its box and rank", () => {
    sector();
    expect(screen.getByRole("heading", { level: 1, name: "Financial Services" })).toBeTruthy();
    expect(text(".spx-sh-k")).toBe("NSE sector · 4 industries · 20 counted stocks · data to Fri 6 Nov 2026");
    const chips = text(".spx-sh-chips");
    expect(chips).toContain("Bouncing back after a deep fall"); expect(chips).toContain("for 1 week, since 5 Nov");
    expect(chips).toContain("Behind and slowing"); expect(chips).toContain("rank 27 of 37");
    expect(text(".spx-sh-lead")).toBe("Financial Services is bouncing back after a deep fall. After a deep fall, most of its stocks turned up together.");
    expect(text(".spx-sh-both")).toBe("Mixed: turning up now, but still behind other sectors over 6 months: early, and less proven.");
  });
  it("has the four figures: stocks rising with three trend bars, below the 1-year high, rank among sectors with its line, against the average sector", () => {
    sector();
    const t = $$(".spx-sk .spx-sk-t");
    expect(t.length).toBe(4);
    expect(t.map((x) => x.querySelector(".spx-sk-k")!.textContent)).toEqual(["Stocks rising now", "Below its 1‑year high", "Rank among sectors", "Against the average sector"]);
    expect(t[0].querySelector(":scope > b")!.textContent).toBe("13 of 20");                     // 67.2% of 20
    expect(t[0].querySelector(".spx-sk-tr")!.getAttribute("aria-label")).toBe("Short trend 17, medium 13, longer 9 of 20");
    expect(t[1].querySelector(":scope > b")!.textContent).toBe("10.1%");
    expect(t[2].querySelector(":scope > b")!.textContent).toBe("27 of 37");
    expect(t[2].textContent).toContain("▲3 on the week · ▲3 in 4 weeks");
    expect(t[2].querySelector("[data-chart=rankspark] svg")).not.toBeNull();
    expect(t[3].querySelector(":scope > b")!.textContent).toBe("−4.1 pts");
    expect(t[3].textContent).toContain("over 6 months · last month +2.1");
  });
  it("a figure it cannot show says why (blanks say why)", () => {
    st.rot = null; st.page = { ...SECTOR, index_vs_52w_high: null }; st.yearErr = true;
    sector();
    expect(text(".spx-sh-chips")).toContain("Not ranked on Sector Rotation yet");
    expect(text(".spx-sk")).toContain("no 1-year index for it yet");
    expect(text(".spx-sk")).toContain("not ranked on Sector Rotation this week");
    expect(text(".spx-sk")).toContain("no Sector Rotation reading this week");
    expect(text("#spx-s-year")).toContain("The year's daily readings could not be read just now");
    expect(text("#spx-s-rotation")).toContain("Financial Services has no Sector Rotation reading this week: a group needs 8 or more counted stocks for one.");
  });
  it("the select switches between the sectors and keeps the kind", async () => {
    sector();
    const sel = screen.getByRole("combobox", { name: "Choose a sector" }) as HTMLSelectElement;
    await waitFor(() => expect(sel.options.length).toBe(2));
    fireEvent.change(sel, { target: { value: "information-technology" } });
    expect(where).toBe("/sectors/information-technology?show=sectors");
  });
});

describe("the page's own nav (K5, 4.3e)", () => {
  it("names the four parts, each a link to its section, inside the band that sticks", () => {
    sector();
    const nav = screen.getByRole("navigation", { name: "On this page" });
    expect(nav.parentElement!.classList.contains("spx-snavw")).toBe(true);
    expect(nav.parentElement!.hasAttribute("data-stuck")).toBe(true);           // the pinned table head stays under it (lib/pinnedHead)
    const a = within(nav).getAllByRole("link");
    expect(a.map((x) => x.textContent)).toEqual(["A year of Financial Services", "Against other sectors", "Its stocks", "Sub-industries"]);
    for (const x of a) expect(document.getElementById(x.getAttribute("href")!.slice(1))).not.toBeNull();
    expect(a[0].getAttribute("aria-current")).toBe("location");
    fireEvent.click(a[2]);
    expect(a[2].getAttribute("aria-current")).toBe("location");
    expect(a[0].getAttribute("aria-current")).toBeNull();
    expect(scrollTo).toHaveBeenCalled();
  });
});

describe("A year of {name} (K5)", () => {
  it("numbers each moment on the chart and in the list, and pointing at one rings both", () => {
    sector();
    const marks = $$("#spx-s-year g.spx-ym"), items = $$("#spx-s-year ol.spx-mom li");
    expect(items.length).toBe(6);
    expect(marks.map((m) => m.getAttribute("data-n"))).toEqual(items.map((li) => li.getAttribute("data-n")));
    fireEvent.mouseEnter(items[1]);
    expect(marks[1].classList.contains("is-hl")).toBe(true); expect(items[1].classList.contains("is-hl")).toBe(true);
    expect($$(".spx-ym.is-hl").length).toBe(1);
    fireEvent.mouseLeave(items[1]);
    expect($$(".is-hl").length).toBe(0);
    fireEvent.mouseEnter(marks[3]);
    expect(items[3].classList.contains("is-hl")).toBe(true);
  });
  it("pointing at the chart, or the arrow keys, shows the day, the count and the state", () => {
    sector();
    const svg = $("#spx-s-year svg")!;
    expect($(".spx-ytip")).toBeNull();
    fireEvent.mouseMove(svg, { clientX: 400 });
    expect(text(".spx-ytip")).toMatch(/^\d{1,2} [A-Z][a-z]{2} 20\d\d(\d+ of every 100 rising|no reading that day)/);
    fireEvent.mouseLeave(svg);
    expect($(".spx-ytip")).toBeNull();
    fireEvent.keyDown(svg, { key: "End" });
    expect(text(".spx-ytip")).toBe("6 Nov 202667 of every 100 risingBouncing back after a deep fall");
  });
  it("has the state strip, the cycle (here, can come next: task #542 item 59b), what to watch and the days in each state", () => {
    sector();
    expect($$("#spx-s-year svg rect[class^=spx-s-]").length).toBeGreaterThan(5);
    const cyc = $$("ol.spx-cyc li");
    expect(cyc.map((li) => li.className)).toEqual(["", "is-here", "is-next", ""].map((c) => c));
    expect(cyc[1].textContent).toBe("Bouncing backFinancial Services is here");
    expect(cyc[2].textContent).toBe("Rising togethercan come next");
    expect(text(".spx-watch")).toContain("What to watch:");
    expect($$(".spx-dis i").length).toBe(6);
    expect(text(".spx-dis-k")).toContain("Below trend146");
  });
});

describe("Against other sectors / industries (K5)", () => {
  it("has the box with how long and before, the points as bars from zero, stocks taking part and the 26-week rank in box colours", () => {
    sector();
    const s = $("#spx-s-rotation")!;
    expect(within(s).getByRole("heading", { level: 2 }).textContent).toBe("Against other sectors");
    expect(text("#spx-s-rotation .spx-rg-box")).toContain("for 14 weeks, since 7 Aug; before that Behind but gaining");
    expect($$("#spx-s-rotation .spx-va-r").map((r) => r.textContent)).toEqual(["Last month+2.1", "3 months−4.0", "6 months−4.1", "12 months−4.9"]);
    expect($$("#spx-s-rotation .spx-va-r i.dn").length).toBe(3);
    expect(text("#spx-s-rotation .spx-rg-tp")).toBe("Stocks taking part: In between, 45% above their longer trend");
    expect($$("#spx-s-rotation h3").pop()!.textContent!.replace(/\s+/g, " ")).toContain("Rank over 26 weeks 1 is the strongest · best 9, worst 32");
    const dots = $$("#spx-s-rotation [data-chart=rank] circle.spx-rk-d");
    expect(dots.length).toBe(26);
    expect(dots[dots.length - 1].getAttribute("style")).toContain("var(--ui-r49-bad)");      // Behind and slowing
    expect(within(s).getByRole("link", { name: "Open Sector Rotation →" }).getAttribute("href")).toBe("/sectors/rotation?show=sectors");
  });
  it("on an industry page it is against other industries, and opens that industry's row of the Industries ranking", () => {
    industry();
    const s = $("#spx-s-rotation")!;
    expect(within(s).getByRole("heading", { level: 2 }).textContent).toBe("Against other industries");
    expect(within(s).getByRole("link", { name: "Open Sector Rotation →" }).getAttribute("href")).toBe("/sectors/rotation?show=industries&view=full&open=finance");
  });
});

describe("Its stocks (K5, K8, K1)", () => {
  it("lists the first 15, strongest first, then Show all, and back", async () => {
    sector();
    await stocksReady();
    expect(text("#spx-h-stocks")).toBe("Its 20 counted stocks");
    expect(syms()).toEqual(SYMS.slice(0, 15));
    const more = screen.getByRole("button", { name: "Show all 20 ▾" });
    fireEvent.click(more);
    expect(rows().length).toBe(20);
    expect(more.getAttribute("aria-expanded")).toBe("true");
    fireEvent.click(screen.getByRole("button", { name: "Show the first 15 ▴" }));
    expect(rows().length).toBe(15);
  });
  it("has every column: rank, ticker, sub-industry, 6 months with a bar, quarter, against its peers, size and standout", async () => {
    sector();
    await stocksReady();
    expect($$("table.spx-st thead th button.spx-sort").map((b) => b.getAttribute("aria-label"))).toEqual(["Sort by #", "Sort by Stock", "Sort by Sub-industry", "Sort by 6 months", "Sort by In its sector", "Sort by Against its peers", "Sort by Size", "Sort by Standout"]);
    const r = rows()[1].querySelectorAll("td");
    expect([...r].map((c, i) => (i === 1 ? c.querySelector("a.spx-sym b")!.textContent : c.textContent))).toEqual(["2", "STK02", BANK, "+37.0%", "Top quarter", "In line", "Large", "Strong"]);
  });
  it("filters: All, Leaders, Laggards, Standouts, each with its count; a filter applies to the whole list", async () => {
    sector();
    await stocksReady();
    expect($$(".spx-sf [data-f]").map((b) => b.textContent)).toEqual(["All 20", "Leaders 7", "Laggards 6", "Standouts 2"]);
    fireEvent.click($(".spx-sf [data-f=Le]")!);
    expect($(".spx-sf [data-f=Le]")!.getAttribute("aria-pressed")).toBe("true");
    expect(rows().length).toBe(7);
    expect(rows().every((r) => r.getAttribute("data-p") === "Le")).toBe(true);
    expect(screen.queryByRole("button", { name: /Show all/ })).toBeNull();
    fireEvent.click($(".spx-sf [data-f=std]")!);
    expect(syms()).toEqual(["STK02", "STK07"]);
  });
  it("the sub-industry select narrows the list to one sub-industry", async () => {
    sector();
    await stocksReady();
    const sel = screen.getByRole("combobox", { name: "Sub-industry" }) as HTMLSelectElement;
    expect([...sel.options].map((o) => o.textContent)).toEqual(["All 2", BANK, NBFC]);
    fireEvent.change(sel, { target: { value: NBFC } });
    expect(rows().length).toBe(8);
    expect(rows().every((r) => r.querySelector("td.spx-st-b")!.textContent === NBFC)).toBe(true);
  });
  it("sorting: best first, then reversed, then the table's own order; it keeps the filter, the sub-industry and the first 15", async () => {
    sector();
    await stocksReady();
    const by = (l: string) => screen.getByRole("button", { name: `Sort by ${l}` });
    const th = (l: string) => by(l).closest("th")!;
    fireEvent.click(by("6 months"));
    expect(th("6 months").getAttribute("aria-sort")).toBe("descending");
    expect(syms()[0]).toBe("STK01");
    fireEvent.click(by("6 months"));
    expect(th("6 months").getAttribute("aria-sort")).toBe("ascending");
    expect(syms()[0]).toBe("STK20");
    expect(rows().length).toBe(15);                                            // still the first 15
    fireEvent.click($(".spx-sf [data-f=La]")!);
    expect(rows().length).toBe(6);
    expect(rows().every((r) => r.getAttribute("data-p") === "La")).toBe(true); // the filter stays while sorted
    expect(syms()[0]).toBe("STK18");
    fireEvent.click(by("6 months"));
    expect(th("6 months").getAttribute("aria-sort")).toBe("none");
    expect(syms()[0]).toBe("STK03");                                           // the table's own order, still Laggards
    fireEvent.click($(".spx-sf [data-f=all]")!);
    fireEvent.change(screen.getByRole("combobox", { name: "Sub-industry" }), { target: { value: NBFC } });
    fireEvent.click(by("Size"));
    expect(rows().every((r) => r.querySelector("td.spx-st-b")!.textContent === NBFC)).toBe(true);
    expect(rows().length).toBe(8);
    expect(th("Size").getAttribute("aria-sort")).toBe("ascending");           // the first press puts Large first
  });
  it("standouts sort first, Strong before Early, and stocks with none go last either way", async () => {
    sector();
    await stocksReady();
    const by = screen.getByRole("button", { name: "Sort by Standout" });
    fireEvent.click(by);
    expect(syms().slice(0, 2)).toEqual(["STK02", "STK07"]);
    fireEvent.click(by);
    expect(syms().slice(0, 2)).toEqual(["STK07", "STK02"]);
    fireEvent.click(screen.getByRole("button", { name: "Show all 20 ▾" }));
    expect(syms().slice(2)).not.toContain("STK02");
  });
  it("one line says how many stocks are not counted, and why; their names open their reports", async () => {
    sector();
    await stocksReady();
    expect(text(".spx-nc")).toBe("3 more financial services stocks are not counted: too small, too thinly traded or too recently listed for a steady reading.");
    expect($$(".spx-ncl a").map((a) => [a.textContent, a.getAttribute("href"), a.getAttribute("target")])).toEqual([["NCA", "/stocks/NCA", "_blank"], ["NCB", "/stocks/NCB", "_blank"], ["NCC", "/stocks/NCC", "_blank"]]);
  });
  it("every ticker shows the ticker only and opens its company report in a new tab (K1)", async () => {
    sector();
    await stocksReady();
    fireEvent.click(screen.getByRole("button", { name: "Show all 20 ▾" }));
    const a = $$("a.spx-sym");
    expect(a.length).toBe(20);
    for (const x of a) {
      const t = x.getAttribute("data-sym")!;
      expect(x.getAttribute("href")).toBe(`/stocks/${t}`);
      expect(x.getAttribute("target")).toBe("_blank");
      expect(x.getAttribute("rel")).toContain("noopener");
      expect(x.querySelector("b")!.textContent).toBe(t);
    }
  });
  it("pointing at a ticker, or focusing it, shows its card: short name, group and sub-industry, 6 months, quarter, peers", async () => {
    sector();
    await stocksReady();
    const card = $("#spx-hc")!;
    expect(card.hidden).toBe(true);
    act(() => { $$("a.spx-sym")[0].dispatchEvent(new FocusEvent("focusin", { bubbles: true })); });
    expect(card.hidden).toBe(false);
    expect(card.textContent).toBe("STK01Stock 1Financial Services · Private Sector Bank+40.0% in 6 months · Top quarter · LeaderOpens the company report ↗");
  });
});

describe("Sub-industries (K5, K3)", () => {
  it("is the sub-industries panel when the stocks fall into several", async () => {
    sector();
    await waitFor(() => expect($("#spx-s-subs .spx-sbw .spx-sb")).not.toBeNull());
    expect(text("#spx-s-subs .spx-sb-kpi > div:first-child")).toBe("2NSE sub-industries");
    expect($("#spx-s-subs .spx-onesub")).toBeNull();
  });
  it("is the one line when they are essentially one, with no sub-industry select or column", async () => {
    st.oneSub = true;
    sector();
    await waitFor(() => expect($("#spx-s-subs .spx-onesub")).not.toBeNull());
    expect($("#spx-s-stocks .spx-onesub")).not.toBeNull();
    expect($("#spx-s-subs .spx-sb")).toBeNull();
    expect(screen.queryByRole("combobox", { name: "Sub-industry" })).toBeNull();
    expect($$("table.spx-st td.spx-st-b").length).toBe(0);
    expect(text("#spx-s-subs .spx-onesub")).toContain(`${BANK}20 of 20 counted stocks`);
  });
});

describe("the sector's industries (L3 up, L7)", () => {
  it("on a sector page: its industries with their state and box and rank, each opening its industry page", async () => {
    sector();
    await waitFor(() => expect($$(".spx-indl-page li").length).toBe(4));
    expect(text(".spx-indl-page .spx-indl-k")).toMatch(/^4 industries in Financial Services/);
    const li = $$(".spx-indl-page li");
    expect(li.map((x) => x.querySelector("a")!.getAttribute("href"))).toEqual(["/sectors/finance?show=industries", "/sectors/banks?show=industries", "/sectors/capital-markets?show=industries", "/sectors/insurance?show=industries"]);
    expect(li[1].textContent).toContain("40 stocks · rank 3");
    expect(li[1].textContent).toContain("Below trend"); expect(li[1].textContent).toContain("Ahead and gaining");
    expect(li[3].textContent).toContain("No box yet");
    expect($(".spx-indl-page li.is-here")).toBeNull();
  });
  it("is not shown for a sector of one industry", async () => {
    st.page = { ...SECTOR, name: "Information Technology", slug: "information-technology", sector: "Information Technology", industries: ["IT - Services"] };
    at("/sectors/information-technology?show=sectors");
    await waitFor(() => expect(st.calls).toContain("/api/sectors"));
    expect($(".spx-indl-page")).toBeNull();
  });
});

describe("the industry page (L7)", () => {
  it("its header names the parent sector as a link, and how many NSE industries it reads together", async () => {
    industry();
    expect(screen.getByRole("heading", { level: 1, name: "Finance" })).toBeTruthy();
    await waitFor(() => expect($(".spx-sh-k a")).not.toBeNull());
    expect(text(".spx-sh-k")).toBe("NSE industry · in Financial Services · 4 NSE industries read together · 20 counted stocks · data to Fri 6 Nov 2026");
    expect($(".spx-sh-k a")!.getAttribute("href")).toBe("/sectors/financial-services?show=sectors");
  });
  it("its breadcrumb: Markets › Sector Pulse · Industries › {sector} › {industry}", async () => {
    industry();
    const crumb = screen.getByRole("navigation", { name: "Breadcrumb" });
    await waitFor(() => expect(within(crumb).getByRole("link", { name: "Financial Services" })).toBeTruthy());
    expect(within(crumb).getAllByRole("link").map((a) => [a.textContent, a.getAttribute("href")])).toEqual([["Markets", "/markets"], ["Sector Pulse · Industries", "/sectors?show=industries"], ["Financial Services", "/sectors/financial-services?show=sectors"]]);
    expect(crumb.querySelector("[aria-current=page]")!.textContent).toBe("Finance");
  });
  it("has the figures and words of an industry, and its sector's industries with this one marked", async () => {
    industry();
    expect($$(".spx-sk-k").map((x) => x.textContent)).toEqual(["Stocks rising now", "Below its 1‑year high", "Rank among industries", "Against the average group"]);
    expect(screen.getByRole("navigation", { name: "On this page" }).textContent).toBe("A year of FinanceAgainst other industriesIts stocksSub-industries");
    await stocksReady();
    expect(screen.getByRole("button", { name: "Sort by In its industry" })).toBeTruthy();
    await waitFor(() => expect($$(".spx-indl-page li").length).toBe(4));
    const here = $(".spx-indl-page li.is-here")!;
    expect(here.getAttribute("aria-current")).toBe("page");
    expect(here.textContent).toContain("this page");
    expect(here.querySelector("a")!.getAttribute("href")).toBe("/sectors/finance?show=industries");
  });
  it("its select switches between the industries", async () => {
    industry();
    const sel = screen.getByRole("combobox", { name: "Choose an industry" }) as HTMLSelectElement;
    await waitFor(() => expect(sel.options.length).toBe(5));
    fireEvent.change(sel, { target: { value: "banks" } });
    expect(where).toBe("/sectors/banks?show=industries");
  });
});

describe("the member's shares (signed in only)", () => {
  it("signed in: the header says the weight and how many shares, and Your shares filters the list", async () => {
    st.user = { id: "u" }; st.holdings = [{ symbol: "STK03", qty: 10 }, { symbol: "STK05", qty: 4 }, { symbol: "OUT1", qty: 6 }];
    sector();
    await waitFor(() => expect(text(".spx-sh-mine")).toBe("70% of your portfolio · 2 shares"));
    await stocksReady();
    const mine = $(".spx-sf [data-f=mine]")!;
    expect(mine.textContent).toBe("Your shares 2");
    fireEvent.click(mine);
    expect(syms()).toEqual(["STK03", "STK05"]);
    expect(rows().every((r) => r.classList.contains("is-mine"))).toBe(true);
  });
  it("signed out: nothing of the member's is shown or asked for", async () => {
    st.holdings = [{ symbol: "STK03", qty: 10 }];
    sector();
    await stocksReady();
    expect($(".spx-sh-mine")).toBeNull();
    expect($(".spx-sf [data-f=mine]")).toBeNull();
    expect($$("tr.is-mine").length).toBe(0);
    expect(st.calls.some((u) => u.startsWith("/api/sectors/membership"))).toBe(false);
  });
});

describe("the calmer words (G7), the server's moments and notes included", () => {
  it("calm() renames the old words without changing what they say", () => {
    expect(calm("Finance was Sold off on 146 of the last 260 trading days.")).toBe("Finance was below trend on 146 of the last 260 trading days.");
    expect(calm("Sold off on 151 of 260 days")).toBe("below trend on 151 of the last 260 trading days");
    expect(calm("Days sold off")).toBe("Days below trend");
    expect(calm("11 Jun 2026. Sold off: 17 in 100 stocks were rising.")).toBe("11 Jun 2026. Below trend: 17 in 100 stocks were rising.");
    expect(calm("A bounce after a crash")).toBe("A bounce after a deep fall");
    expect(calm("Behind and slipping")).toBe("Behind and slowing");
    expect(calm("after a sell-off")).toBe("after a fall");
  });
  it("the page has none of the old words", async () => {
    sector();
    await stocksReady();
    expect(document.body.textContent).not.toMatch(/[Ss]old[ -]off|\bcrash|sell-off|slipping/i);
    expect(text("#spx-s-year .spx-snotes")).toContain("Days below trend");
    expect(text("#spx-s-year .spx-snotes")).toContain("below trend on 146 of the last 260 trading days");
  });
  it("describes, never advises; the disclaimer stays", async () => {
    sector();
    await stocksReady();
    const said = (document.body.textContent ?? "").replace($(".sp-disclaimer")!.textContent!, "");
    expect(said).not.toMatch(/\b(buy|sell|hold|should|careful|avoid|accumulate|target|multibagger|top pick)\b/i);
    expect(text(".sp-disclaimer")).toMatch(/^Describes price data for NSE sectors; not a recommendation to buy, sell or hold any security\./);
  });
});
