// @vitest-environment jsdom
// The Results calendar as the final pages pack draws it (docs/design/finlit-final-pages/10): the view switch, the six KPI tiles, the calendar with declared and due
// counts, one day's results with the verdict filter and cards, and the week ahead with each company's industry so far.
import { cleanup, fireEvent, render, screen, within } from "@testing-library/react";
import { MemoryRouter } from "react-router";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { afterEach, describe, expect, it, vi } from "vitest";
import { dayCards, kpiTiles, soFar, weekCards, type VRow } from "../lib/resultsPack";

const st = vi.hoisted(() => ({ locked: false }));
const row = (symbol: string, o: Record<string, unknown> = {}) => ({ symbol, name: `${symbol} Ltd`, date: "2026-11-07", sector: "Healthcare", industry: "Pharmaceuticals & Biotechnology", cap: "Large", marketCap: 50000, status: "declared", hasNumbers: true,
  revenue: 3676, revenueYoY: 35.4, revenueQoQ: 5, netProfit: 1127, profitYoY: 63.6, profitQoQ: 4, npm: 30.7, npmChange: 3, loss: false, verdict: "Strong", checks: { rev: "up", profit: "up", margin: "up" }, ...o });
const totals = { companies: 4682, declared: 3040, due: 1642, awaiting: 0, withNumbers: 2622, flagged: 0, medianRevenueYoY: 18.4, medianProfitYoY: 15.4, profitUpShare: 62, marginUpShare: 47, nRevenue: 2349, nProfit: 1934, nMargin: 2000, beatShare: 32, verdicts: null };
vi.mock("../lib/feed", async (orig) => ({ ...(await orig<typeof import("../lib/feed")>()), useResultsStatus: () => ({ data: undefined }) }));
vi.mock("../lib/jobsStatus", () => ({ useJobsStatus: () => ({ data: undefined }), resultsDelayedNote: () => null }));
vi.mock("../lib/watchlist", () => ({ useWatchlist: () => ({ lists: [] }) }));
vi.mock("../lib/auth", () => ({ useAuth: () => ({ user: null, plan: "basic", ready: true }), useAuthMaybe: () => ({ user: null, plan: "basic", ready: true }) }));   // task #297: the page header's calendar button reads it too
vi.mock("../lib/portfolio", () => ({ usePortfolio: () => ({ holdings: [] }) }));
vi.mock("../lib/ui", () => ({ useUI: () => ({ toast: vi.fn(), plan: "basic", upgrade: vi.fn(), has: () => false }), TIER: { basic: { n: "Basic", ic: "sprout", tc: "--t-basic" }, silver: { n: "Silver", ic: "medal", tc: "--t-silver" }, gold: { n: "Gold", ic: "crown", tc: "--t-gold" } } }));
// One source (task #193): the calendar's days and the day's list are the same rows. The mock gives 2 on Sat 7 Nov and 2 on Fri 6 Nov, as the lists do.
const CAL = [{ date: "2026-11-06", n: 2, names: ["SUNPHARMA", "CIPLA"], due: false, quarter: "2026-09" }, { date: "2026-11-07", n: 2, names: ["DIVISLAB", "TATACHEM"], due: false, quarter: "2026-09" },
  { date: "2026-11-10", n: 2, names: ["KALYANKJIL", "BLSPOLY"], due: true, quarter: "2026-09" }, { date: "2026-11-23", n: 1, names: ["Carver Roboweld Ltd"], due: true, quarter: "2026-09" }];
vi.mock("../lib/resultsCalendar", async (orig) => ({ ...(await orig<typeof import("../lib/resultsCalendar")>()),
  useResultsCalendar: (from: string, to: string) => ({ data: { today: "2026-11-09", from, to, days: CAL.filter((d) => d.date >= from && d.date <= to) }, isError: false }) }));
vi.mock("../lib/qresults", async (orig) => ({ ...(await orig<typeof import("../lib/qresults")>()), todayIST: () => "2026-11-09",
  useQuarterResults: (p: { date?: string; status?: string; scope?: string; cap?: string }) => ({ data: p.cap ? { totals: { ...totals, declared: 100, companies: 120 } } : p.status === "upcoming"
    ? { today: "2026-11-09", total: 2, locked: st.locked, rows: [row("KALYANKJIL", { date: "2026-11-10", status: "due", hasNumbers: false, industry: "Consumer Durables", verdict: null, marketCap: 60932 }),
        row("BLSPOLY", { date: "2026-11-10", status: "declared", hasNumbers: true, industry: "Macro sector: Industrials", verdict: null, marketCap: 1717 })], days: [{ date: "2026-11-10", n: 2 }] }
    : p.date ? { today: "2026-11-09", total: 2, locked: st.locked, summary: { ...totals, withNumbers: 2, verdicts: { Strong: 1, Good: 0, "In line": 0, Weak: 0, Poor: 0, Loss: 1 } }, rows: [row("DIVISLAB", { date: p.date }), row("TATACHEM", { date: p.date, verdict: "Loss", loss: true, netProfit: -10, profitYoY: null, checks: { rev: "down", profit: "loss", margin: "loss" }, marketCap: 20000 })] }
    : { today: "2026-11-09", quarter: { key: "2026-09", label: "Jul to Sep 2026", fiscal: "Q2 FY27", periodEnd: "2026-09-30", from: "2026-10-01", to: "2026-12-31" }, totals, locked: st.locked,
        days: [{ date: "2026-11-07", n: 2 }, { date: "2026-11-06", n: 2 }, { date: "2026-10-20", n: 3036 }], industries: [{ name: "Consumer Durables", companies: 148, declared: 103, medianProfitYoY: 25.4 }] } }) }));
import { ResultsPage } from "./Results";

afterEach(() => { cleanup(); localStorage.clear(); });
const open = (at = "/results") => render(<QueryClientProvider client={new QueryClient()}><MemoryRouter initialEntries={[at]}><ResultsPage /></MemoryRouter></QueryClientProvider>);

describe("Results, the Calendar view (pack 10, 15 Nov changes: task #193; one page, task #330)", () => {
  it("has the summary strip and the tab box (task #710), the calendar, the day and the week ahead", () => {
    open();
    expect(screen.getByRole("heading", { level: 1 }).textContent).toBe("Results · Q2 FY27");
    expect(screen.getByRole("tab", { name: /Calendar/ }).getAttribute("aria-selected")).toBe("true");
    // task #710 (pack 01 §1-§3): the header line, the summary strip's five cells, the tab box
    expect(document.querySelector(".r7-hd-d")?.textContent).toContain("quarter ended 30 Sep 2026");
    const strip = screen.getByRole("region", { name: "Quarter summary" });
    expect([...strip.querySelectorAll(".r7-stk")].map((x) => x.textContent)).toEqual(["Declared so fari", "Your companiesi", "Typical revenue growthi", "Typical profit growthi", "Beat their industryi"]);
    expect(strip.querySelectorAll(".r7-stk button").length).toBe(5);   // an i on each
    expect(strip.querySelector(".r7-st")!.textContent).toContain("3,040of 4,682");
    expect(strip.querySelector(".r7-st")!.textContent).toContain("65% · 2 due in 7 days");
    expect(strip.textContent).toContain("+18.4%vs a year ago");
    expect(strip.textContent).toContain("32%of judged");
    expect([...document.querySelectorAll(".r7-tabbox [role=tab]")].map((t) => t.firstChild && t.textContent)).toEqual(["Calendar2 due this week", "Companies4,682", "Industries1"]);
    // task #710 part B (pack 01 §12): the month grid's days carry their state, the selected day's list has the 04 §6 title and the rows
    expect(screen.getByRole("heading", { level: 2, name: /November 2026/ })).toBeTruthy();
    expect(screen.getByRole("button", { name: "7 November, 2 declared" }).className).toContain("done");
    expect(screen.getByRole("button", { name: "10 November, 2 due" }).className).toContain("due");
    expect(screen.getByRole("button", { name: "9 November" }).className).toContain("today");
    expect(screen.getByRole("heading", { name: "Sat 7 Nov · 2 companies declared" })).toBeTruthy();   // calendar and list counts match
    expect(screen.getByRole("button", { name: "7 November, 2 declared" }).className).toContain("sel");
    const list = screen.getByRole("region", { name: "Selected day" });
    expect([...list.querySelectorAll(".b7-nm")].map((x) => x.textContent)).toEqual(["DIVISLAB", "TATACHEM"]);   // send-back of 17 Dec, point 8: the name first, the code on the small line
    expect([...list.querySelectorAll(".b7-l2")].map((x) => x.textContent?.split(" · ")[0])).toEqual(["DIVISLAB", "TATACHEM"]);
    expect(within(list).getAllByRole("link", { name: "Open the report →" })[0].getAttribute("href")).toBe("/stocks/DIVISLAB#quarter");
    expect(document.querySelectorAll("table.rs-t").length).toBe(0);   // the old day and week tables are gone
    expect((document.body.textContent ?? "").replace(document.querySelector(".sp-disclaimer")?.textContent ?? "", "")).not.toMatch(/\b(buy|sell|hold|best|target)\b/i);
    expect(document.querySelector(".sp-disclaimer")?.textContent).toContain("Not a recommendation");
  });

  it("the day is in the link; a click on a day selects it and lists only that day; ← and → change the month (task #710 B)", () => {
    open("/results?day=2026-11-06");
    expect(screen.getByRole("heading", { name: "Fri 6 Nov · 2 companies declared" })).toBeTruthy();
    expect(screen.getByRole("button", { name: "6 November, 2 declared" }).className).toContain("sel");
    fireEvent.click(screen.getByRole("button", { name: "10 November, 2 due" }));
    expect(screen.getByRole("heading", { name: /^Tue 10 Nov · / })).toBeTruthy();
    fireEvent.click(screen.getByRole("button", { name: "Next month" }));
    expect(screen.getByRole("heading", { level: 2, name: /December 2026/ })).toBeTruthy();
    fireEvent.click(screen.getByRole("button", { name: "Today" }));
    expect(screen.getByRole("heading", { level: 2, name: /November 2026/ })).toBeTruthy();
  });

  it("the key under the grid names the five day marks", () => {
    open();
    expect(document.querySelector(".b7-key")?.textContent).toBe("Declared: results outMeeting held, figures awaitedDue: board meeting aheadTodaySelected day");
  });

  it("for Free and signed-out members the figures and verdicts are locked in words; the counts stay", () => {
    st.locked = true; open();
    expect(screen.getAllByText(/Each company's figures and verdict are part of every paid plan/).length).toBeGreaterThan(0);
    const strip = screen.getByRole("region", { name: "Quarter summary" });
    expect(strip.querySelector(".r7-st")!.textContent).toContain("3,040of 4,682");   // the counts stay
    expect(screen.getAllByRole("button", { name: "Part of every paid plan →" })).toHaveLength(3);
    expect(strip.textContent).not.toContain("18.4");
    expect(screen.getAllByText("Each company's figures and verdict are part of every paid plan.").length).toBeGreaterThan(0);
    st.locked = false;
  });
});

describe("the words", () => {
  it("tiles, a day's cards and the week's cards", () => {
    expect(kpiTiles(totals as never).map((t) => t.v)).toEqual(["3,040", "+18.4%", "+15.4%", "62%", "47%", "32%"]);
    expect(kpiTiles(totals as never, true).map((t) => `${t.v} | ${t.sub}`)).toEqual(["3,040 | of 4,682 · 1,642 still due", ...Array(5).fill("Paid plans | Opens on a paid plan")]);
    const rows = [row("DIVISLAB", { name: "Divi's Laboratories Ltd" }), row("TATASTEEL", { verdict: "Poor", cap: "Large", marketCap: 200000 }), row("A", { verdict: "Loss", cap: "Small", marketCap: 10 })] as unknown as VRow[];
    const c = dayCards(rows, { Strong: 14, Good: 3, "In line": 9, Weak: 6, Poor: 8, Loss: 9 }, 49, "2026-11-07", [{ date: "2026-11-12", n: 428 }, { date: "2026-11-13", n: 604 }]);
    expect(c[0]).toEqual({ kind: "good", title: "17 of 49 beat their industry", text: "Divi's Laboratories was the largest Strong result: revenue +35.4% and profit +63.6% from a year ago." });
    expect(c[1].title).toBe("17 were Poor or made a loss");
    expect(c[2]).toEqual({ kind: "insight", title: "Saturday is a light day", text: "Only 49 companies reported. The big reporting days this week are Thursday and Friday." });
    // task #193 bug 3: "Only 1 companies reported, most of them small"
    const one = dayCards([row("SMT", { cap: "Small", verdict: "Good" })] as unknown as VRow[], { Strong: 0, Good: 1, "In line": 0, Weak: 0, Poor: 0, Loss: 0 }, 1, "2026-11-08", [{ date: "2026-11-12", n: 428 }]);
    expect(one[1]).toEqual({ kind: "insight", title: "Sunday is a light day", text: "Only 1 company reported, a small one. The big reporting days this week are Thursday." });
    const w = weekCards(0, { held: 14, watched: 3 }, [{ date: "2026-11-12", n: 428 }, { date: "2026-11-13", n: 604 }, { date: "2026-11-14", n: 445 }], [{ symbol: "HAL", name: "Hindustan Aeronautics Ltd", date: "2026-11-12" }]);
    expect(w[0]).toEqual({ kind: "insight", title: "Your stocks have all reported", text: "All 14 shares in your portfolio and the 3 you follow have already declared. Nothing of yours is due this week." });
    expect(w[1]).toEqual({ kind: "watch", title: "The heaviest days are Friday and Saturday", text: "428 companies on Thursday, 604 companies on Friday and 445 companies on Saturday, including HAL." });
    expect(soFar(undefined)).toBe("No industry figures to compare");
    expect(soFar({ name: "Power", companies: 35, declared: 23, medianProfitYoY: 38.7 })).toBe("23 of 35 have reported · Typical profit +38.7%");
  });
});
