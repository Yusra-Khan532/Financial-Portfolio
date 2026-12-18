// @vitest-environment jsdom
// Task #748 P4 (the Dashboard developer pack of 16 Dec 2026, 01 spec §05): 05 Market brief. The moment it opens on, the sentences for each moment,
// what the day means for the member's money (Dragging, Lifting, Watch, Today), the tiles, the steady height and the full brief in the side panel.
import { cleanup, fireEvent, render, screen, within } from "@testing-library/react";
import { MemoryRouter } from "react-router";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { contribs, dayLead, flowWords, hhmm, istDay, istMinutes, openLead, preLead, sizeLine, stageAt, stale, vsNifty } from "../../../lib/fdBrief";
import { FD_OWN, FD_TOUR } from "../../../lib/fdLayout";
import type { IndexRow } from "../../../lib/indices";
import type { WorldRow } from "../../../lib/worldRows";
import type { Row } from "../../../lib/screener";
import { FdDrawerProvider } from "./Kit";
import type { MoneyData } from "./Money";
import type { WeekData } from "./Week";

const read = (f: string) => readFileSync(join(__dirname, "..", "..", "..", f), "utf8");
const IX = (code: string, close: number, changePct: number, points: number, o: Partial<IndexRow> = {}): IndexRow =>
  ({ code, name: code, group: "Broad market", exchange: "NSE", close, changePct, points, open: null, high: null, low: null, pe: null, pb: null, divYield: null, date: "2026-12-16", source: "dhan", time: "2026-12-16T10:25:46+05:30", ...o });
const NIF = IX("NIF50", 25652.2, -0.96, -248.4, { open: 25791.15, high: 25880.4, low: 25637 });
const W = (key: string, d1: number | null, extra: Partial<WorldRow> = {}): WorldRow => ({ key, label: key, group: "", unit: "pts", last: 100, asOf: "2026-12-15", d1, source: "FRED", ...extra });
const WORLD = [W("sp500", -1.3), W("nasdaq", -0.87), W("dow", -1.62), W("nikkei", -0.83), W("hangseng", -0.92), W("shanghai", -0.14), W("usdinr", 0.12, { last: 90.4 }), W("gold", 0.3, { last: 4300 }), W("brent", 0.5, { last: 64.2, asOf: "2026-12-08" })];

describe("05 Market brief · the helpers (task #748 P4)", () => {
  it("opens on the moment of the day: pre-open before 09:15, the open until 09:30, Now until 15:30, then the close; a day with no session opens on the last close", () => {
    expect(stageAt(8 * 60, "2026-12-16", "2026-12-15")).toBe("pre");
    expect(stageAt(9 * 60 + 20, "2026-12-16", "2026-12-16")).toBe("open");
    expect(stageAt(11 * 60, "2026-12-16", "2026-12-16")).toBe("now");
    expect(stageAt(16 * 60, "2026-12-16", "2026-12-16")).toBe("close");
    expect(stageAt(11 * 60, "2026-12-19", "2026-12-18")).toBe("close");   // a Saturday
    expect(istMinutes(new Date("2026-12-16T04:55:00Z"))).toBe(10 * 60 + 25);
    expect(istDay(new Date("2026-12-15T19:00:00Z"))).toBe("2026-12-16");
    expect(hhmm("2026-12-16T10:25:46+05:30")).toBe("10:25"); expect(hhmm(null)).toBeNull();
  });
  it("Now and After close: the Nifty's move in words, how many fell and rose, the typical stock, and the mid and small indices", () => {
    const b = { up: 2132, down: 3096, flat: 495, average: -0.24, n: 5723 };
    expect(dayLead(NIF, b, false)).toEqual({ lead: "A clear fall so far: the Nifty 50 is at 25,652.20, down 0.96%, and more stocks are falling than rising.",
      line: "3,096 stocks are down and 2,132 up. The typical stock is −0.24%, so most moves are small." });
    expect(dayLead(NIF, b, true).lead).toBe("The Nifty 50 closed at 25,652.20, down 0.96% (−248.40 points), and more stocks fell than rose.");
    expect(dayLead(NIF, b, true).line).toBe("3,096 stocks closed lower and 2,132 higher. The typical stock moved −0.24%, so most moves are small.");
    expect(dayLead(IX("NIF50", 25000, 0.05, 12), { ...b, up: 10, down: 10 }, false).lead).toBe("Little change so far: the Nifty 50 is at 25,000.00 (+0.05%).");
    expect(dayLead(IX("NIF50", 25000, 1.4, 340), b, false).lead).toMatch(/^A sharp rise so far/);
    expect(dayLead(undefined, b, false).lead).toBe("The Nifty 50's move today is not loaded yet.");
    expect(sizeLine(NIF, IX("NIFMID100", 1, -0.8, -1), IX("NIFSMA100", 1, -0.84, -1))).toBe("Mid and small company indices are lower too (Midcap 100 −0.80%, Smallcap 100 −0.84%).");
    expect(sizeLine(NIF, IX("NIFMID100", 1, 0.2, 1), IX("NIFSMA100", 1, -0.3, -1))).toMatch(/^Mid and small company indices are split/);
  });
  it("At the open: the gap to the previous close and what came after; Before the open: the overseas closes (GIFT Nifty is not on FinLit yet)", () => {
    const o = openLead(NIF, true);
    expect(o.prev).toBeCloseTo(25900.6, 2);
    expect(o.lead).toBe("The Nifty 50 opened lower at 25,791.15, and stayed below it.");
    expect(o.line).toBe("It opened 109.45 points (0.42%) below the previous close of 25,900.60. The day's high was 25,880.40 and the low 25,637.00.");
    expect(openLead(IX("NIF50", 25950, 0.2, 50, { open: 26000, high: 26050, low: 25940 }), false).lead).toBe("The Nifty 50 opened higher at 26,000.00, then gave up part of the gain.");
    expect(preLead(WORLD)).toEqual({ lead: "Before the open: US markets fell about 1.3% at their last close, and Asia was lower.",
      line: "GIFT Nifty, the usual pre-open hint, is not on FinLit yet, so this starts from the last overseas closes." });
    expect(preLead([W("sp500", 0.6), W("nikkei", 1), W("hangseng", -1)]).lead).toBe("Before the open: US markets rose about 0.6% at their last close, and Asia was mixed.");
  });
  it("what it means for you: the three biggest falls and two biggest gains in rupees, the day beside the Nifty, FII · DII in words, stale figures", () => {
    expect(contribs([{ sym: "A", rs: -500 }, { sym: "B", rs: -100 }, { sym: "C", rs: 300 }, { sym: "D", rs: -900 }, { sym: "E", rs: 50 }, { sym: "F", rs: 10 }, { sym: "G", rs: -20 }, { sym: "H", rs: null }]))
      .toEqual({ drag: [{ sym: "D", rs: -900 }, { sym: "A", rs: -500 }, { sym: "B", rs: -100 }], lift: [{ sym: "C", rs: 300 }, { sym: "E", rs: 50 }] });
    expect([vsNifty(-0.61, -0.28), vsNifty(-0.92, -0.96), vsNifty(1.2, 0.2), vsNifty(null, 1)]).toEqual(["slightly weaker", "in line", "stronger", null]);
    expect([flowWords(1742, 812), flowWords(1068, -2476), flowWords(-10, null)]).toEqual(["Both bought", "FII bought, DII sold", "FII sold"]);
    expect([stale("2026-12-08", "2026-12-16"), stale("2026-12-15", "2026-12-16"), stale(null, "2026-12-16")]).toEqual([true, false, true]);
  });
});

// ------------------------------------------------------------------------------------------------ the section
let IDX: { items: IndexRow[]; asOf: string; marketOpen: boolean; key: string[] } = { items: [NIF], asOf: "2026-12-16", marketOpen: false, key: [] };
const FLOWS = { latest: { d: "2026-12-15", fii: { buy: 1, sell: 1, net: 1068 }, dii: { buy: 1, sell: 1, net: -2476 }, combinedNet: null, fiiShareOfSelling: null, mood: null } };
vi.mock("../../../lib/api", async (orig) => {
  const real = await orig<typeof import("../../../lib/api")>();
  return { ...real, apiGet: async (url: string) => {
    if (url === "/api/indices") return IDX;
    if (url === "/api/global-markets") return { rows: WORLD };
    if (url.startsWith("/api/fii-dii") || url.startsWith("/api/flows")) return FLOWS;
    if (url.startsWith("/api/ipos")) return { ipos: [{ id: 1, name: "Atomberg", symbol: null, kind: "mainboard", sector: null, status: "open", openDate: "2026-12-12", closeDate: "2026-12-16", listingDate: null, priceLow: 1, priceHigh: 2, lotSize: 1, issueSizeCr: 1, listingPrice: null, note: null, link: null, details: { subscription: { overall: 11.19 } } }] };
    throw new Error("unexpected " + url);
  } };
});
vi.mock("../../../lib/flows", async (orig) => ({ ...(await orig<typeof import("../../../lib/flows")>()), useFlows: () => ({ data: FLOWS }) }));
vi.stubGlobal("ResizeObserver", class { observe() {} unobserve() {} disconnect() {} });
const { BriefBody, BriefTools } = await import("./Brief");
const eq = (sym: string, today: number, todayRs: number, name: string | null = null) => ({ sym, name, today, todayRs });
const MONEY = { classes: { total: { value: 2_03_16_326, today: -1_87_491, todayPct: -0.92 } }, eq: [eq("BANKINDIA", -6.48, -15841), eq("DYCL", 2.1, 10420), eq("526443", 0.4, 120, "Ador Fontech")],
  etfRows: [{ sym: "SILVERBEES", name: "Silver ETF", held: true, rs: -59081 }, { sym: "GOLDBEES", name: "Gold ETF", held: true, rs: -29646 }, { sym: "NIFTYBEES", name: "Nifty ETF", held: false, rs: 999 }], loading: false } as unknown as MoneyData;
const WEEK = { mineN: 0, loading: false } as unknown as WeekData;
const ROWS = [{ symbol: "A", price: 10, change_pct: -1, market_cap: 1000 }, { symbol: "B", price: 10, change_pct: 1, market_cap: 1000 }, { symbol: "C", price: 10, change_pct: -0.5, market_cap: 1000 }] as unknown as Row[];
const onMoney = vi.fn();
const show = () => render(<QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}><MemoryRouter><FdDrawerProvider>
  <section id="fd-brief"><BriefTools money={MONEY} week={WEEK} rows={ROWS} onMoney={onMoney} menu={<a role="menuitem" href="/markets">Open Markets today</a>} />
    <BriefBody money={MONEY} week={WEEK} rows={ROWS} onMoney={onMoney} /></section></FdDrawerProvider></MemoryRouter></QueryClientProvider>);

describe("05 Market brief · the section (task #748 P4)", () => {
  beforeEach(() => { vi.useFakeTimers({ toFake: ["Date"] }); vi.setSystemTime(new Date("2026-12-16T11:00:00Z")); IDX = { items: [NIF], asOf: "2026-12-16", marketOpen: false, key: [] }; });   // 16:30 IST, after the close
  afterEach(() => { vi.useRealTimers(); cleanup(); });

  it("the header: Updated HH:MM IST, expand and the menu; the timeline opens on After close once the market has closed", async () => {
    show();
    expect(await screen.findByText("Updated 10:25 IST")).toBeTruthy();
    expect(screen.getByRole("button", { name: "Expand Market brief" })).toBeTruthy();
    const tabs = screen.getAllByRole("tab").map((t) => t.textContent);
    expect(tabs).toEqual(["Before openuntil 09:15", "At the open09:15", "Nowclosed", "After closefrom 15:30"]);
    expect(screen.getByRole("tab", { name: /After close/ }).getAttribute("aria-selected")).toBe("true");
    expect(await screen.findByText(/^The Nifty 50 closed at 25,652.20, down 0.96%/)).toBeTruthy();
  });
  it("What it means for you: your money today beside the Nifty (click → Your money), Dragging, Lifting, Watch and Today; chips open the company, a BSE code reads as its name", async () => {
    show();
    const fy = (await screen.findByText("What it means for you")).closest(".fd-fy") as HTMLElement;
    const me = within(fy).getByRole("button", { name: /Your money today/ });
    expect(me.textContent).toBe("Your money today−0.92%−₹1,87,491Nifty 50 −0.96% · in line");
    fireEvent.click(me); expect(onMoney).toHaveBeenCalled();
    const row = (k: string) => (within(fy).getByText(k).closest(".fd-fy-r") as HTMLElement).textContent;
    expect(row("▼ Dragging")).toBe("▼ DraggingSilver ETF−₹59,081Gold ETF−₹29,646BANKINDIA−₹15,841");   // task #748 (18 Dec, point 3): named, no Ltd; a share with no name keeps its code
    expect(row("▲ Lifting")).toBe("▲ LiftingDYCL+₹10,420Ador Fontech+₹120");
    expect(row("Watch")).toBe("WatchBANKINDIA−6.48%The biggest move among your shares today");
    expect(await within(fy).findByText(/1 IPO closes/)).toBeTruthy();
    expect(row("Today")).toBe("Today1 IPO closes · Atomberg 11.19× subscribedNo results from your companies this week");
    expect(within(fy).getByRole("link", { name: /Silver ETF/ }).getAttribute("href")).toBe("/stocks/SILVERBEES");
    expect(within(fy).getByRole("link", { name: /Silver ETF/ }).getAttribute("title")).toMatch(/· SILVERBEES$/);   // the code and the full name on hover
    expect(within(fy).getByRole("link", { name: /Ador Fontech/ }).getAttribute("href")).toBe("/stocks/526443");
  });
  it("the four tiles: Nifty 50, Asia (its close date), US last night, FII · DII on the day with words; each has an (i)", async () => {
    show();
    await screen.findByText("What it means for you");
    const tiles = [...document.querySelectorAll(".fd-bbody .fd-btiles .fd-btile")].map((t) => t.textContent);
    expect(tiles).toEqual(["Nifty 50 at the closei25,652.20−0.96% · −248.40 pts", "Asia · close of 15 DeciNikkei −0.83%Hang Seng −0.92% · Shanghai −0.14%",
      "US last nightiS&P 500 −1.30%Nasdaq −0.87% · Dow −1.62%", "FII · DII on Tuesdayi+₹1,068 · −₹2,476 CrFII bought, DII sold"]);
  });
  it("each moment: Before open, At the open; Now while live says 'so far'; After close before 15:30 waits", async () => {
    show();
    await screen.findByText("What it means for you");
    fireEvent.click(screen.getByRole("tab", { name: /Before open/ }));
    expect(screen.getByText("Before the open: US markets fell about 1.3% at their last close, and Asia was lower.")).toBeTruthy();
    expect(document.querySelector(".fd-btile-off")?.textContent).toBe("GIFT Niftyi–Not on FinLit yet");
    fireEvent.click(screen.getByRole("tab", { name: /At the open/ }));
    expect(screen.getByText("The Nifty 50 opened lower at 25,791.15, and stayed below it.")).toBeTruthy();
    cleanup(); vi.setSystemTime(new Date("2026-12-16T05:00:00Z")); IDX = { ...IDX, marketOpen: true };   // 10:30 IST, live
    show();
    expect(await screen.findByText(/^A clear fall so far/)).toBeTruthy();
    expect(screen.getByRole("tab", { name: /Now/ }).getAttribute("aria-selected")).toBe("true");
    fireEvent.click(screen.getByRole("tab", { name: /After close/ }));
    expect(screen.getByText("The closing brief comes after 15:30 IST")).toBeTruthy();
  });
  it("Read the full brief → and expand open every moment in the side panel, with Rupee, Gold, Brent (greyed when stale, D-03) and India VIX", async () => {
    show();
    await screen.findByText("What it means for you");
    fireEvent.click(screen.getByRole("button", { name: "Read the full brief" }));
    const d = await screen.findByRole("dialog", { name: "Market brief · Wed 16 Dec" });
    expect([...d.querySelectorAll(".fd-bsec > h3")].map((h) => h.textContent)).toEqual(["After the close · 16 Dec", "At the open · 09:15", "Before the open"]);
    expect(within(d).getAllByText("Rupee").length).toBe(3);
    const brent = within(d).getAllByText("Brent crude")[0].closest(".fd-btile") as HTMLElement;
    expect(brent.className).toContain("fd-btile-off"); expect(brent.textContent).toContain("Last update 8 Dec, so today's move is not known");
    expect(d.textContent).toContain("Information only, not investment advice.");
  });
  it("wiring: the brief section draws this body (the Global Desk's edition is linked from its menu), the tour points at it, and its rules sit under .fd", () => {
    expect(FD_OWN.brief?.has("worldbrief")).toBe(true);
    expect(FD_TOUR.map((s) => s.at)).toEqual(["#fd-five", "#fd-money", "#fd-brief", "#fd-sbar"]);
    const dash = read("pages/Dashboard.tsx");
    expect(dash).toContain('{r.id === "brief" && <BriefBody money={moneyAll} week={week} rows={rows} onMoney={() => jump("money")} />}');   // all portfolios (18 Dec, point 1)
    expect(dash).toContain('{deskOpen && <a role="menuitem" href="/world/brief">Open the India pre-open brief</a>}');
    const css = read("components/dashboard/fd/fd.css"), block = css.slice(css.indexOf("Task #748 P4 (pack 01 §05)"));
    expect(block).toContain(".fd .fd-btiles > .fd-btile { flex: 0 0 74%; scroll-snap-align: start; }");   // phone: a swipe row
    expect(block).toContain(".fd .fd-bbody { min-height: 0 !important; }");   // the steady height is a desktop rule
    const src = read("components/dashboard/fd/Brief.tsx");
    for (const w of ["buy", "sell", "target", "recommend"]) expect(src.toLowerCase().includes(`"${w}`), w).toBe(false);
  });
});
