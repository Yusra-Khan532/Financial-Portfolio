// @vitest-environment jsdom
// Task #616 (pack 02): Your week ahead. README: three panels of equal height (Results, Analyst and investor meets with 4 rows and "Show all 10" and the
// re-scheduled note, Record dates, AGMs, bonus and splits with "Most recent record dates" until one is announced), the "Filings to <date>" chip, the
// phone switch. qa: equal height; one panel on a phone; Show all opens and closes; dates and "Filings to" match the data.
import { cleanup, fireEvent, render, screen, within } from "@testing-library/react";
import { MemoryRouter } from "react-router";
import { afterEach, describe, expect, it } from "vitest";
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { calCount, calRows, dm, meetsLine, pill, reschedLine, weekLine, weekNote, whatWord, type WeekAnswer } from "../../../lib/fdWeek";
import { FD_OWN } from "../../../lib/fdLayout";
import { WeekBody, WeekTools, type WeekData } from "./Week";

afterEach(cleanup);
const read = (f: string) => readFileSync(join(__dirname, "..", "..", "..", f), "utf8");

const MEETS = [["LT", "Larsen & Toubro", "2026-12-02"], ["HDFCLIFE", "HDFC Life Insurance", "2026-12-04"], ["BHARATFORG", "Bharat Forge", "2026-12-02"],
  ["TDPOWERSYS", "TD Power Systems", "2026-12-02"], ["BANKINDIA", "Bank of India", "2026-12-02"], ["CRAFTSMAN", "Craftsman Automation", "2026-12-02"],
  ["ZYDUSLIFE", "Zydus Lifesciences", "2026-12-01"], ["TRENT", "Trent", "2026-12-01"], ["APLLTD", "Alembic Pharmaceuticals", "2026-12-01"],
  ["LOTUSDEV", "Sri Lotus Developers & Realty", "2026-12-04"]].map(([symbol, company, filed]) => ({ symbol, company, filed, on: null, link: null }));
const ANSWER: WeekAnswer = { today: "2026-12-08", from: "2026-12-07", to: "2026-12-13", filedTo: "2026-12-04", companies: 116, meetDays: 7, ahead: 14,
  meets: MEETS, resched: [{ symbol: "LICI", company: "Life Insurance Corporation", filed: "2026-12-04", on: null, link: null }], records: [],
  recent: [{ symbol: "ASHOKLEY", company: "Ashok Leyland", what: "Record date · dividend", on: "2026-11-20", filed: "2026-11-14", link: null },
    { symbol: "VENUSPIPES", company: "Venus Pipes", what: "Record date · dividend", on: "2026-11-20", filed: "2026-11-12", link: null }] };
const MARKET = calRows([{ date: "2026-12-08", n: 1, names: ["HAMPTON"], due: false, quarter: "2026-09" }, { date: "2026-12-09", n: 1, names: ["Sva India Ltd"], due: true, quarter: "2026-09" },
  { date: "2026-12-10", n: 1, names: ["Ikoma Technologies Ltd"], due: true, quarter: "2026-09" }]);
const DATA: WeekData = { d: ANSWER, loading: false, failed: false, mine: [], mineN: 0, market: MARKET, marketN: 3, mineState: "ok", marketState: "ok", n: 116 };
const draw = (d: WeekData = DATA, watch = new Set(["LOTUSDEV"])) => render(<MemoryRouter><WeekBody w={d} watch={watch} /></MemoryRouter>);

describe("the week's words (lib/fdWeek)", () => {
  it("names the week and the days", () => {
    expect(weekLine("2026-12-07", "2026-12-13")).toBe("7 to 13 Dec");
    expect(weekLine("2026-12-28", "2027-01-03")).toBe("28 Dec to 3 Jan");
    expect(weekNote(ANSWER, 116)).toBe("Results, meetings and record dates for the 116 companies you hold and follow · 7 to 13 Dec");
    expect(pill("2026-12-08", "2026-12-08")).toEqual({ label: "Today", past: false, hot: true });
    expect(pill("2026-12-09", "2026-12-08").label).toBe("Tomorrow");
    expect(pill("2026-12-07", "2026-12-08")).toEqual({ label: "7 Dec", past: true, hot: false });
  });
  it("lists the calendar's companies day by day, with the rest of a busy day in one row", () => {
    const rows = calRows([{ date: "2026-12-10", n: 5, names: ["A", "B", "C"], due: true, quarter: null }, { date: "2026-12-09", n: 1, names: ["Z"], due: true, quarter: null }]);
    expect(rows.map((r) => r.more ? `+${r.more}` : r.name)).toEqual(["Z", "A", "B", "C", "+2"]);
    expect(calCount([{ date: "2026-12-10", n: 5, names: [], due: true, quarter: null }])).toBe(5);
  });
  it("words record dates, AGMs and re-scheduled meets plainly", () => {
    expect(whatWord("Record date · dividend")).toBe("Dividend record date");
    expect(whatWord("Record date · bonus")).toBe("Bonus record date");
    expect(whatWord("Record date")).toBe("Record date");
    expect(whatWord("AGM")).toBe("Annual general meeting");
    expect(reschedLine(ANSWER.resched)).toBe("LICI filed a change to its analyst or investor meet (4 Dec).");
    expect(meetsLine(ANSWER)).toBe("10 of your companies filed a schedule in the last 7 days of filings; the dates are in each filing");
  });
});

describe("Your week ahead (README, qa)", () => {
  it("draws the three panels in one grid, each as tall as its list, with the phone switch", () => {
    draw();
    const grid = document.querySelector(".fd-wk")!;
    expect([...grid.querySelectorAll(":scope > section")].map((s) => s.getAttribute("aria-label"))).toEqual(["Results", "Analyst and investor meets", "Record dates, AGMs, bonus and splits"]);
    expect(screen.getAllByRole("tab").map((t) => t.textContent)).toEqual(["Results", "Analyst meets", "Record dates"]);
    const css = read("components/dashboard/fd/fd.css");
    // task #660 J (SW-n9): the panels end with their own lists (align-items: start), no longer stretched to the tallest
    expect(css).toMatch(/\.fd \.fd-wk \{ display: grid; grid-template-columns: repeat\(3, minmax\(0, 1fr\)\); gap: 16px; align-items: start; \}/);
    expect(css).toMatch(/\.fd \.fd-wk\[data-ph="res"\] > \.fd-wp:not\(\[data-p="res"\]\)/);
  });
  it("the phone switch picks the one panel to show", () => {
    draw();
    expect(document.querySelector(".fd-wk")!.getAttribute("data-ph")).toBe("res");
    fireEvent.click(screen.getByRole("tab", { name: "Analyst meets" }));
    expect(document.querySelector(".fd-wk")!.getAttribute("data-ph")).toBe("meet");
    expect(screen.getByRole("tab", { name: "Analyst meets" }).getAttribute("aria-selected")).toBe("true");
  });
  it("Results: says none of yours, then the whole market with Today and the dates", () => {
    draw();
    const p = screen.getByRole("region", { name: "Results" });
    expect(within(p).getByText("None of your companies has a results date this week.")).toBeTruthy();
    expect(within(p).getByText("The whole market")).toBeTruthy();
    expect([...p.querySelectorAll(".fd-wl li")].map((li) => li.textContent)).toEqual(["HAMPTONBoard meets on resultsToday", "Sva India LtdBoard meets on resultsTomorrow",
      "Ikoma Technologies LtdBoard meets on results10 Dec"]);
    expect(within(p).getByRole("link", { name: /^Results/ }).getAttribute("href")).toBe("/results");
  });
  it("Results: your companies come first when they have a date", () => {
    draw({ ...DATA, mine: calRows([{ date: "2026-12-11", n: 1, names: ["TCS"], due: true, quarter: null }]), mineN: 1 });
    const p = screen.getByRole("region", { name: "Results" });
    expect([...p.querySelectorAll(".fd-wsh")].map((x) => x.textContent)).toEqual(["Your companies", "The whole market"]);
    expect(p.querySelector(".fd-wl li")!.textContent).toBe("TCSBoard meets on results11 Dec");
  });
  it("meets: 4 rows, Show all 10 opens and closes, watchlist marked, re-scheduled note", () => {
    draw();
    const p = screen.getByRole("region", { name: "Analyst and investor meets" });
    expect(p.querySelectorAll(".fd-wl li")).toHaveLength(4);
    expect(p.querySelector(".fd-wl li")!.textContent).toBe("LTLarsen & ToubroFiled 2 Dec");
    expect(p.querySelector(".fd-wl a")!.getAttribute("href")).toBe("/stocks/LT#filings");
    const more = within(p).getByRole("button", { name: "Show all 10 ▾" });
    fireEvent.click(more);
    expect(p.querySelectorAll(".fd-wl li")).toHaveLength(10);
    expect(more.getAttribute("aria-expanded")).toBe("true");
    expect(p.querySelectorAll(".fd-wl li")[9].textContent).toBe("LOTUSDEVSri Lotus Developers & Realty · watchlistFiled 4 Dec");
    fireEvent.click(within(p).getByRole("button", { name: "Show fewer ▴" }));
    expect(p.querySelectorAll(".fd-wl li")).toHaveLength(4);
    expect(within(p).getByText("LICI filed a change to its analyst or investor meet (4 Dec).")).toBeTruthy();
  });
  it("meets: a meet date the filing gives is shown in place of the filing date", () => {
    draw({ ...DATA, d: { ...ANSWER, meets: [{ ...MEETS[0], on: "2026-12-15" }] } });
    expect(screen.getByRole("region", { name: "Analyst and investor meets" }).querySelector(".fd-wl li")!.textContent).toBe("LTLarsen & ToubroMeets 15 Dec");
  });
  it("record dates: none announced yet, then the most recent ones; an announced one is listed with its date", () => {
    draw();
    let p = screen.getByRole("region", { name: "Record dates, AGMs, bonus and splits" });
    expect(within(p).getByText(/None announced for your companies yet\./)).toBeTruthy();
    expect(within(p).getByText("Most recent record dates")).toBeTruthy();
    expect([...p.querySelectorAll(".fd-wl li")].map((li) => li.textContent)).toEqual(["ASHOKLEYDividend record date20 Nov", "VENUSPIPESDividend record date20 Nov"]);
    cleanup();
    draw({ ...DATA, d: { ...ANSWER, records: [{ symbol: "BOSCHLTD", company: "Bosch", what: "Record date · bonus", on: "2026-12-23", filed: "2026-11-27", link: null }] } });
    p = screen.getByRole("region", { name: "Record dates, AGMs, bonus and splits" });
    expect(within(p).queryByText("Most recent record dates")).toBeNull();
    expect(p.querySelector(".fd-wl li")!.textContent).toBe("BOSCHLTDBonus record date23 Dec");
  });
  it("the chip says how fresh the filings are", () => {
    render(<MemoryRouter><WeekTools d={DATA} menu={<a role="menuitem" href="/results">Open the Results calendar</a>} /></MemoryRouter>);
    expect(screen.getByText("Filings to 4 Dec")).toBeTruthy();
    expect(dm(ANSWER.filedTo!)).toBe("4 Dec");
    fireEvent.click(screen.getByRole("button", { name: "More for Your week ahead" }));
    expect(screen.getByRole("menuitem", { name: "Open the Results calendar" })).toBeTruthy();
  });
  it("says which results list is still loading or could not be loaded", () => {
    draw({ ...DATA, mineState: "loading", marketState: "failed" });
    expect(screen.getByText("Loading your companies' results dates…")).toBeTruthy();
    expect(screen.getByText("The results calendar could not be loaded just now. This tries again by itself every 30 seconds.")).toBeTruthy();
  });
  it("says why when nothing loads, and asks a member with no companies to add some", () => {
    draw({ ...DATA, d: undefined, failed: true });
    expect(screen.getAllByText("Your week's filings could not be loaded just now. This tries again by itself every 30 seconds.")).toHaveLength(2);   // the meets and record-date panels
    expect(screen.getByText("Sva India Ltd")).toBeTruthy();                                                  // task #616 rework: the results stay
    cleanup();
    draw({ ...DATA, n: 0, d: { ...ANSWER, companies: 0, meets: [], resched: [], recent: [] } });
    expect(screen.getByText("Add shares or follow companies to see their results dates here.")).toBeTruthy();
    expect(screen.getByText(/None of your companies filed an analyst or investor meet schedule in the last 7 days of filings\./)).toBeTruthy();
  });
  it("is a section of its own on the dashboard (no longer 'being built')", () => {
    expect(FD_OWN.week).toBeTruthy();
    const dash = read("pages/Dashboard.tsx");
    expect(dash).toMatch(/\{r\.id === "week" && <WeekBody w=\{week\} watch=\{watchOnly\} \/>\}/);
    expect(dash).toMatch(/week: weekLine\(week\)/);   // task #748: the line shows on the folded section (sums)
  });
  it("describes dates, never advises", () => {
    draw();
    const text = document.body.textContent!.toLowerCase() + read("components/dashboard/fd/Week.tsx").toLowerCase() + read("lib/fdWeek.ts").toLowerCase();
    expect(text).not.toMatch(/\b(buy|sell|should|recommend|target price|accumulate)\b/);
  });
});
