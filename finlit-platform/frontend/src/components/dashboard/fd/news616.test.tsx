// @vitest-environment jsdom
// Task #616 (pack 04): News, results and IPOs. README: switch Your stocks · Whole market; three equal panels with icon, title, count and link: Just reported
// (profit YoY pill, "profit, YoY"), IPOs open now (board, price band, size; "Closes today/tomorrow" pill; "× subscribed"; no grey-market premium ever),
// Filings (latest; says when none are from your stocks); rows share one minimum height; phone switch Just reported · IPOs · Filings.
// qa: the switch; three equal panels; no GMP anywhere; the phone switch.
import { cleanup, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { MemoryRouter } from "react-router";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { agoWord, closesPill, filingsSub, ipoLine, ipoLists, ipoSub, newsNote, reported, reportedWord, subscribed } from "../../../lib/fdNews";
import { FD_OWN } from "../../../lib/fdLayout";
import { calRows } from "../../../lib/fdWeek";
import type { Ipo } from "../../../lib/ipo";
import type { WeekData } from "./Week";
import { FdDrawerProvider } from "./Kit";

const read = (f: string) => readFileSync(join(__dirname, "..", "..", "..", f), "utf8");
const TODAY = "2026-12-08";

const ipo = (id: number, name: string, kind: Ipo["kind"], status: Ipo["status"], openDate: string, closeDate: string, lo: number, hi: number, size: number, sub?: number, gmp = false): Ipo =>
  ({ id, name, symbol: null, kind, sector: null, status, openDate, closeDate, listingDate: null, priceLow: lo, priceHigh: hi, lotSize: 100, issueSizeCr: size, listingPrice: null, note: null, link: null,
    details: { ...(sub != null ? { subscription: { overall: sub } } : {}), ...(gmp ? { gmp: { rupees: 42, pct: 33, source: "InvestorGain" } } : {}) } });
const IPOS: Ipo[] = [
  ipo(1, "ATOMBERG TECHNOLOGIES LIMITED", "mainboard", "open", "2026-12-04", "2026-12-08", 120, 127, 733.25, 3.42, true),
  ipo(2, "Govindah Nutrition Limited", "sme", "open", "2026-12-05", "2026-12-09", 169, 178, 72.08, 0),
  ipo(3, "Social Worth Technologies Limited", "mainboard", "open", "2026-12-07", "2026-12-12", 170, 179, 1011.79),
  ipo(4, "Dasra Healthcare Limited", "sme", "upcoming", "2026-12-15", "2026-12-17", 184, 194, 72.75),
  ipo(5, "Oravel Stays Limited", "mainboard", "upcoming", "2026-12-16", "2026-12-18", 12, 13, 1996.63),
  ipo(6, "Later Limited", "mainboard", "upcoming", "2026-12-28", "2026-12-30", 50, 55, 300),
  ipo(7, "Closed Limited", "mainboard", "closed", "2026-11-20", "2026-11-24", 50, 55, 300),
];
const R = (id: number, symbol: string, company: string, date: string, title: string, category = "Financial Results") =>
  ({ id, kind: "result", title, symbol, company, source: "NSE", link: null, date, category, period: null, summary: null, auto: true });
const MINE_RES = [R(1, "RELIANCE", "Reliance Industries", "2026-12-06", "Financial results for the quarter ended Q2 FY27"), R(2, "TCS", "Tata Consultancy Services", "2026-12-07", "Financial results Q2 FY27"),
  R(3, "TCS", "Tata Consultancy Services", "2026-12-11", "Board meeting to consider results", "Board Meeting")];
const MKT_RES = [R(10, "INFY", "Infosys", "2026-12-07", "Financial results Q2 FY27")];
const N = (id: number, symbol: string, date: string, title: string) => ({ id, kind: "news", title, symbol, company: symbol, source: "NSE", link: null, date, category: "General", period: null, summary: null, auto: true, sentiment: null });
const MKT_NEWS = [N(21, "SBIN", "2026-12-08", "Allotment of bonds"), N(22, "LT", "2026-12-08", "Order win in the Middle East"), N(23, "ITC", "2026-12-07", "Change in directors"),
  N(24, "HDFCBANK", "2026-12-07", "Credit rating reaffirmed"), N(25, "ONGC", "2026-12-06", "Production update")];
const MINE_NEWS = [N(31, "RELIANCE", "2026-12-04", "Investor presentation")];
const PL = (np: number[]) => ({ quarterly: { pl: { periodEnds: ["2025-09-30", "2025-12-31", "2026-03-31", "2026-06-30", "2026-09-30"], rows: { revenue: [1, 1, 1, 1, 1], net_profit: np } } } });
const FIN: Record<string, unknown> = { RELIANCE: PL([100, 110, 120, 130, 140.6]), TCS: PL([200, 190, 185, 180, 180]), INFY: PL([-10, 5, 6, 7, 8]) };
const calls: string[] = [];

vi.mock("../../../lib/api", async (orig) => {
  const real = await orig<typeof import("../../../lib/api")>();
  return { ...real, apiGet: async (url: string) => {
    calls.push(url);
    if (url.startsWith("/api/ipos")) return { ipos: IPOS };
    // task #748 (18 Dec, point 3): the results calendar names companies by symbol; the universe gives their names (ANSALAPI → Ansal Properties & Infrastructure)
    if (url === "/api/screener/universe") return { rows: [{ symbol: "TCS", name: "Tata Consultancy Services Ltd" }, { symbol: "HAMPTON", name: "Hampton Sky Realty Ltd" }, { symbol: "ANSALAPI", name: "Ansal Properties & Infrastructure Ltd" }] };
    const fin = /^\/api\/stocks\/([^/]+)\/financials/.exec(url);
    if (fin) { if (!FIN[fin[1]]) throw new Error("none"); return FIN[fin[1]]; }
    if (url.startsWith("/api/feed?kind=result")) return { items: url.includes("&symbol=") ? MINE_RES : MKT_RES };
    if (url.startsWith("/api/feed?kind=news")) return { items: url.includes("&symbol=") ? (url.includes("NOFILE") ? [] : MINE_NEWS) : MKT_NEWS };
    throw new Error("unexpected " + url);
  } };
});
const { NewsBody, NewsTools } = await import("./News");

const WEEK: WeekData = { loading: false, failed: false, mine: calRows([{ date: "2026-12-11", n: 1, names: ["TCS"], due: true, quarter: null }]), mineN: 1,
  market: calRows([{ date: "2026-12-08", n: 1, names: ["HAMPTON"], due: true, quarter: null }, { date: "2026-12-09", n: 2, names: ["Sva India Ltd", "Ikoma Technologies Ltd"], due: true, quarter: null }]),
  marketN: 3, mineState: "ok", marketState: "ok", n: 3 };

beforeEach(() => { vi.useFakeTimers({ toFake: ["Date"] }); vi.setSystemTime(new Date("2026-12-08T06:00:00Z")); calls.length = 0; });
afterEach(() => { cleanup(); vi.useRealTimers(); });
const draw = (scope: "mine" | "market", symbols = ["RELIANCE", "TCS"], week: WeekData = WEEK) => render(
  <QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}><MemoryRouter><FdDrawerProvider><NewsBody scope={scope} symbols={symbols} week={week} /></FdDrawerProvider></MemoryRouter></QueryClientProvider>);
const waitForCount = (p: HTMLElement, n: string) => waitFor(() => expect(p.querySelector(".fd-nn")?.textContent).toBe(n));
const panel = (name: string) => screen.getByRole("region", { name });

describe("the section's words (lib/fdNews)", () => {
  it("dates rows plainly and finds what was just reported (results filed, not board-meeting dates)", () => {
    expect(agoWord("2026-12-08", TODAY)).toBe("Today");
    expect(agoWord("2026-12-07", TODAY)).toBe("Yesterday");
    expect(agoWord("2026-12-05", TODAY)).toBe("3 days ago");
    expect(agoWord("2026-11-20", TODAY)).toBe("20 Nov");
    expect(reportedWord("2026-12-06", TODAY)).toBe("Reported 2 days ago");
    const lines = [{ key: "a", symbol: "A", company: null, date: "2026-12-06", text: "Q2 FY27 results filed" }, { key: "b", symbol: "B", company: null, date: "2026-12-10", text: "Board meets on results" },
      { key: "c", symbol: "C", company: null, date: "2026-11-01", text: "Results filed" }, { key: "d", symbol: "D", company: null, date: "2026-12-07", text: "Results and press release" }];
    expect(reported(lines, TODAY).map((l) => l.symbol)).toEqual(["D", "A"]);
  });
  it("IPOs: board, price band and size; Closes today / tomorrow stand out; × subscribed; next week's count", () => {
    expect(ipoLine(IPOS[0])).toBe("Mainboard · ₹120 to ₹127 · ₹733 Cr");
    expect(ipoLine(IPOS[1])).toBe("SME · ₹169 to ₹178 · ₹72 Cr");
    expect(ipoLine({ kind: "mainboard", priceLow: null, priceHigh: null, issueSizeCr: null })).toBe("Mainboard · Price band not out yet");
    expect(closesPill("2026-12-08", TODAY)).toEqual({ label: "Closes today", hot: true });
    expect(closesPill("2026-12-09", TODAY)).toEqual({ label: "Closes tomorrow", hot: true });
    expect(closesPill("2026-12-12", TODAY)).toEqual({ label: "Closes 12 Dec", hot: false });
    expect(subscribed(IPOS[0])).toBe("3.42× subscribed");
    expect(subscribed(IPOS[2])).toBe("Subscription not reported yet");
    const { open, next } = ipoLists(IPOS);
    expect(open.map((i) => i.id)).toEqual([1, 2, 3]);
    expect(ipoSub(next, TODAY)).toBe("2 more open next week");
    expect(ipoSub(next.slice(2), TODAY)).toBe("1 more announced");
    expect(ipoSub([], TODAY)).toBe("No other issue announced yet");
  });
  it("Filings say when none are from the member's stocks, and fall back to the whole market", () => {
    expect(filingsSub("mine", "2026-12-07", TODAY)).toEqual({ line: "From your stocks, newest first", fallBack: false });
    expect(filingsSub("mine", "2026-12-04", TODAY)).toEqual({ line: "None from your stocks since 4 Dec · the whole market", fallBack: true });
    expect(filingsSub("mine", null, TODAY)).toEqual({ line: "None from your stocks yet · the whole market", fallBack: true });
    expect(filingsSub("market", null, TODAY).line).toBe("Exchange filings, newest first");
    expect(newsNote("mine")).toBe("Results and filings from what you hold and follow, and every IPO open now");
    expect(newsNote("market")).toBe("The whole market: results due, every IPO open now and the latest filings");
  });
});

describe("04 News, results and IPOs (task #748 P3: the Dashboard developer pack of 16 Dec, 01 spec §04)", () => {
  const lis = (p: HTMLElement) => [...p.querySelectorAll(":scope > .fd-wl li")];
  const names = (p: HTMLElement) => lis(p).map((li) => li.querySelector("b")!.firstChild!.textContent);
  it("three equal-height columns in one grid: Results this week, IPO open now, Latest filings; each with icon, count and link", async () => {
    expect([...FD_OWN.news!]).toEqual(["resultstoday", "ipos", "filings", "results"]);
    draw("mine");
    const grid = document.querySelector(".fd-nw")!;
    expect([...grid.querySelectorAll(":scope > section")].map((x) => x.getAttribute("aria-label"))).toEqual(["Results this week", "IPO open now", "Latest filings"]);
    expect(read("components/dashboard/fd/fd.css")).toMatch(/\.fd \.fd-nw \{ display: grid; grid-template-columns: repeat\(3, minmax\(0, 1fr\)\); gap: 16px; align-items: stretch; \}/);
    for (const x of grid.querySelectorAll(":scope > section")) { expect(x.querySelector(".fd-wi svg")).not.toBeNull(); expect(x.querySelector(".fd-wgo")).not.toBeNull(); }
    await screen.findAllByText("Reliance Industries");
  });
  it("Your stocks: board meetings due first, then results filed, with the profit pill; 3 rows; the count in the title", async () => {
    draw("mine");
    const p = panel("Results this week");
    await within(p).findByText("+40.6%");
    // task #748 (team, 18 Dec, point 3): the company name first without Ltd, the code on the small line, the full name on hover
    await within(p).findByText("TCS · Board meets on results");
    expect(names(p)).toEqual(["Tata Consultancy Services", "Tata Consultancy Services", "Reliance Industries"]);
    expect(lis(p)[0].textContent).toBe("Tata Consultancy ServicesTCS · Board meets on results11 Dec");
    expect(lis(p)[0].querySelector("b")!.getAttribute("title")).toBe("Tata Consultancy Services Ltd");
    expect(within(p).getByText("−10.0%").className).toMatch(/fd-loss/);
    expect(within(p).getByText("+40.6%").className).toMatch(/fd-gain/);
    expect(p.querySelector(".fd-nn")!.textContent).toBe("3");
    expect(within(p).getByRole("link", { name: /RELIANCE/ }).getAttribute("href")).toBe("/stocks/RELIANCE#quarter");
  });
  it("Whole market: 3 rows, then See all N → opens every row in the side panel, by day", async () => {
    draw("market");
    const p = panel("Results this week");
    await waitForCount(p, "4");
    await within(p).findByText("Hampton Sky Realty");
    expect(names(p)).toEqual(["Hampton Sky Realty", "Sva India", "Ikoma Technologies"]);   // a calendar code is named; a BSE-only name loses its Ltd
    expect(within(p).getByText("Today").className).toMatch(/fd-hot/);
    fireEvent.click(within(p).getByRole("button", { name: "See all 4" }));
    const d = screen.getByRole("dialog", { name: "Results this week" });
    expect(d.querySelectorAll(".fd-wl li")).toHaveLength(4);
    expect([...d.querySelectorAll("h4")].map((h) => h.textContent)).toEqual(["8 Dec 1", "9 Dec 2", "Reported yesterday 1"]);
    await within(d).findByText("Turned profit");
  });
  it("late in the week: meetings still to come first, those held after; a single row gets the quiet note that fills the column", async () => {
    const late: WeekData = { ...WEEK, market: calRows([{ date: "2026-12-07", n: 1, names: ["PASTCO"], due: false, quarter: null }, { date: "2026-12-10", n: 1, names: ["NEXTCO"], due: true, quarter: null }]), marketN: 2 };
    draw("market", ["RELIANCE"], late);
    let p = panel("Results this week");
    await within(p).findByText("Infosys");
    expect(names(p)).toEqual(["NEXTCO", "PASTCO", "Infosys"]);   // a code the universe does not know stays a code
    expect(within(p).getByText("Board met on results · figures not filed yet")).toBeTruthy();
    cleanup();
    const keep = MKT_RES.splice(0);
    draw("market", ["RELIANCE"], { ...WEEK, market: calRows([{ date: "2026-12-10", n: 1, names: ["NEXTCO"], due: true, quarter: null }]), marketN: 1 });
    p = panel("Results this week");
    await waitForCount(p, "1");
    expect(p.querySelector(".fd-nfill")!.textContent).toBe("No other board meetings on results this week. New dates show here as companies file them.");
    MKT_RES.push(...keep);
  });
  it("IPO open now (the site says IPO, never IPOs: task #544): closing today first, then by subscription; band, size, × subscribed; the note; never a grey-market premium", async () => {
    draw("mine");
    const p = panel("IPO open now");
    await within(p).findByText("Atomberg Technologies");
    expect(within(p).getByText("Atomberg Technologies").getAttribute("title")).toBe("Atomberg Technologies Ltd");   // no Ltd; the full name on hover
    expect(within(p).getByText("Mainboard · ₹120 to ₹127 · ₹733 Cr")).toBeTruthy();
    expect(within(p).getByText("Closes today").className).toMatch(/fd-hot/);
    expect(within(p).getByText("3.42× subscribed")).toBeTruthy();
    expect(within(p).getByText("2 more open next week")).toBeTruthy();
    expect(within(p).getByText("The offer document is the final word on every issue.")).toBeTruthy();
    expect(p.querySelector(".fd-nn")!.textContent).toBe("3");
    expect(ipoLists([...IPOS, ipo(8, "Busy Limited", "mainboard", "open", "2026-12-05", "2026-12-12", 10, 11, 50, 11.19)], TODAY).open.map((i) => i.id)).toEqual([1, 8, 2, 3]);
    expect(document.body.textContent).not.toMatch(/GMP|grey[- ]market|gray[- ]market|premium|InvestorGain/i);
    expect(read("components/dashboard/fd/News.tsx")).not.toMatch(/\.gmp\b|GMP_/);
  });
  it("Latest filings: the member's when recent, else the whole market; Yours tag; two lines at most; 3 rows and See all", async () => {
    draw("mine", ["RELIANCE", "SBIN"]);
    const p = panel("Latest filings");
    await within(p).findByText("None from your stocks since 4 Dec · the whole market");
    expect(lis(p)).toHaveLength(3);
    expect(lis(p)[0].querySelector("b")!.textContent).toBe("SBINYours");
    expect(lis(p)[0].querySelector("small")!.className).toBe("fd-n2");
    expect(read("components/dashboard/fd/fd.css")).toContain(".fd .fd-wn small.fd-n2 { display: -webkit-box; -webkit-line-clamp: 2;");
    fireEvent.click(within(p).getByRole("button", { name: "See all 5" }));
    const d = screen.getByRole("dialog", { name: "Latest filings" });
    expect(d.querySelectorAll(".fd-wl li")).toHaveLength(5);
    expect([...d.querySelectorAll("h4")].map((h) => h.textContent)).toEqual(["Today 2", "Yesterday 2", "2 days ago 1"]);
  });
  it("the switch Your stocks · Whole market sets the scope; without stocks only the whole market", () => {
    const set = vi.fn();
    render(<NewsTools scope="mine" onScope={set} hasStocks menu={null} />);
    const g = screen.getByRole("group", { name: "Whose news" });
    expect(within(g).getAllByRole("button").map((x) => [x.textContent, x.getAttribute("aria-pressed")])).toEqual([["Your stocks", "true"], ["Whole market", "false"]]);
    fireEvent.click(within(g).getByText("Whole market"));
    expect(set).toHaveBeenCalledWith("market");
    cleanup();
    render(<NewsTools scope="market" onScope={set} hasStocks={false} menu={null} />);
    expect((screen.getByText("Your stocks") as HTMLButtonElement).disabled).toBe(true);
    const dash = read("pages/Dashboard.tsx");
    expect(dash).toMatch(/const newsScope: "mine" \| "market" = symbols\.length > 0 \? ui\.who : "market";/);
    expect(dash).toMatch(/r\.id === "news" && <NewsBody scope=\{newsScope\} symbols=\{symbols\} week=\{week\} \/>/);
  });
  it("phone: the tabs Results · IPO · Filings show one column", () => {
    draw("mine");
    expect(screen.getAllByRole("tab").map((t) => t.textContent)).toEqual(["Results", "IPO", "Filings"]);
    fireEvent.click(screen.getByRole("tab", { name: "IPO" }));
    expect(document.querySelector(".fd-nw")!.getAttribute("data-ph")).toBe("ipo");
    expect(read("components/dashboard/fd/fd.css")).toMatch(/\.fd \.fd-nw\[data-ph="ipo"\] > \.fd-wp:not\(\[data-p="ipo"\]\)/);
  });
  it("describes, never advises", async () => {
    draw("market");
    await screen.findByText("Hampton Sky Realty");
    expect(document.body.textContent).not.toMatch(/\b(buy|sell|hold|target|best|should|recommend)\b/i);
  });
});

describe("fix to part 00: the five figures never break the page", () => {
  it("an index or flows answer without its lists leaves a blank tile instead of 'Something went wrong'", () => {
    const f = read("components/dashboard/fd/Frame.tsx");
    expect(f).toMatch(/const n50 = idx\.data\?\.items\?\.find\(/);
    expect(f).toMatch(/bars = \(f\?\.days \|\| \[\]\)\.slice\(-12\)\.map\(\(d\) => d\.fii\?\.net \?\? 0\)/);   // task #748: the last 12 sessions of FII (pack 01 §1.4)
    expect(f).not.toMatch(/\.items\.find\(/);
  });
});
