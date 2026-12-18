// @vitest-environment jsdom
// Task #616 (pack 02): Your week ahead. README: three panels of equal height (Results, Analyst and investor meets with 4 rows and "Show all 10" and the
// re-scheduled note, Record dates, AGMs, bonus and splits with "Most recent record dates" until one is announced), the "Filings to <date>" chip, the
// phone switch. qa: equal height; one panel on a phone; Show all opens and closes; dates and "Filings to" match the data.
import { cleanup, fireEvent, render, screen, within } from "@testing-library/react";
import { MemoryRouter } from "react-router";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { afterEach, describe, expect, it } from "vitest";
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { calCount, calRows, meetsLine, pill, reschedLine, weekLine, weekNote, whatWord, type WeekAnswer } from "../../../lib/fdWeek";
import { FD_OWN } from "../../../lib/fdLayout";
import { WeekBody, weekSummary, WeekTools, type WeekData } from "./Week";
import type { Held } from "./Alerts";
import { FdDrawerProvider } from "./Kit";

afterEach(cleanup);
/** Task #748 (18 Dec): the rows name companies from the price universe (the Dashboard's cached answer); here it is given, with no request. */
const qc = () => { const c = new QueryClient({ defaultOptions: { queries: { retry: false } } }); c.setQueryData(["universe"], { rows: [] }); return c; };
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

describe("03 Your week ahead (task #748 P3: the Dashboard developer pack of 16 Dec, 01 spec §03)", () => {
  const H: Held = { value: new Map([["RELIANCE", 450_000], ["TCS", 50_000]]), names: new Map([["RELIANCE", { name: "Reliance Industries", ind: null }], ["TCS", { name: "Tata Consultancy Services", ind: null }]]) };
  const MINE = calRows([{ date: "2026-12-11", n: 2, names: ["Tata Consultancy Services", "Reliance Industries"], due: true, quarter: null }, { date: "2026-12-09", n: 1, names: ["Infosys"], due: true, quarter: null }]);
  const draw2 = (d: WeekData = DATA) => render(<QueryClientProvider client={qc()}><MemoryRouter><FdDrawerProvider><WeekBody w={d} h={H} /></FdDrawerProvider></MemoryRouter></QueryClientProvider>);
  const lis = (name: string) => [...screen.getByRole("region", { name }).querySelectorAll(":scope > .fd-wl li")].map((li) => li.textContent);
  it("C47: three equal-height columns in one grid; phone tabs with counts pick one", () => {
    draw2();
    const grid = document.querySelector(".fd-wk")!;
    expect([...grid.querySelectorAll(":scope > section")].map((x) => x.getAttribute("aria-label"))).toEqual(["Results due", "Analyst and investor meets", "Record dates, AGMs, bonus and splits"]);
    expect(screen.getAllByRole("tab").map((t) => t.textContent)).toEqual(["Results · 0", "Meets · 10", "Record dates · 0"]);
    fireEvent.click(screen.getByRole("tab", { name: "Meets · 10" }));
    expect(grid.getAttribute("data-ph")).toBe("meet");
    const css = read("components/dashboard/fd/fd.css");
    expect(css).toMatch(/\.fd \.fd-wk \{ display: grid; grid-template-columns: repeat\(3, minmax\(0, 1fr\)\); gap: 16px; align-items: stretch; \}/);
    expect(css).toMatch(/\.fd \.fd-wk\[data-ph="res"\] > \.fd-wp:not\(\[data-p="res"\]\)/);
  });
  it("C47: an empty column says so in its middle: icon, title and one line; each column has its count, line and link", () => {
    draw2();
    const p = screen.getByRole("region", { name: "Results due" });
    expect(p.querySelector(".fd-wempty")!.textContent).toBe("No results dates this weekNone of your companies has a board meeting on results from 7 Dec to 13 Dec.");
    expect(p.querySelector(".fd-wt")!.textContent).toBe("Results due0Board meetings on results for your 116 companies");
    expect(within(p).getByRole("link", { name: "Results" }).getAttribute("href")).toBe("/results");
    expect(within(screen.getByRole("region", { name: "Analyst and investor meets" })).getByRole("link", { name: "Filings" }).getAttribute("href")).toBe("/news");
    expect(within(screen.getByRole("region", { name: "Record dates, AGMs, bonus and splits" })).getByRole("link", { name: "Corporate actions" }).getAttribute("href")).toBe("/news");
  });
  it("C46/C47: results due are your companies, soonest first, then the biggest holding; the one-line summary", () => {
    draw2({ ...DATA, mine: MINE, mineN: 3 });
    expect(lis("Results due")).toEqual(["InfosysBoard meets on resultsTomorrow", "Reliance IndustriesBoard meets on results11 Dec", "Tata Consultancy ServicesBoard meets on results11 Dec"]);
    expect(document.querySelector(".fd-wsum")!.textContent).toBe("3 of your companies report results this week · busiest day Fri 11 Dec with 2 · 0 record dates · 10 meets");
    expect(weekSummary({ mine: [], mineN: 0 }, ANSWER)).toBeNull();
  });
  it("C47: 3 rows, then See all N → opens the side panel with every row, by day", () => {
    draw2();
    expect(lis("Analyst and investor meets")).toEqual(["Larsen & ToubroLT · Analyst or investor meet2 Decfiled", "HDFC Life InsuranceHDFCLIFE · Analyst or investor meet4 Decfiled", "Bharat ForgeBHARATFORG · Analyst or investor meet2 Decfiled"]);
    const p = screen.getByRole("region", { name: "Analyst and investor meets" });
    expect(p.querySelector(".fd-wl a")!.getAttribute("href")).toBe("/stocks/LT#filings");
    fireEvent.click(within(p).getByRole("button", { name: "See all 10" }));
    const d = screen.getByRole("dialog", { name: "Analyst and investor meets" });
    expect(d.querySelectorAll(".fd-wl li")).toHaveLength(10);
    expect([...d.querySelectorAll("h4")].map((h) => h.textContent)).toEqual(["Filed Wed 2 Dec 5", "Filed Fri 4 Dec 2", "Filed Tue 1 Dec 3"]);
    expect(within(p).getByText("LICI filed a change to its analyst or investor meet (4 Dec).")).toBeTruthy();
  });
  it("a meet date the filing gives is shown in place of the filing date", () => {
    draw2({ ...DATA, d: { ...ANSWER, meets: [{ ...MEETS[0], on: "2026-12-15" }] } });
    expect(lis("Analyst and investor meets")).toEqual(["Larsen & ToubroLT · Analyst or investor meet15 Dec"]);
  });
  it("record dates: nothing announced yet, with Recently passed · n; an announced one is listed with its date", () => {
    draw2();
    let p = screen.getByRole("region", { name: "Record dates, AGMs, bonus and splits" });
    expect(p.querySelector(".fd-wempty")!.textContent).toBe("Nothing announced yetRecord dates show here with the amount per share.");
    // task 748 P7: "Recently passed" opens the side panel (01 §0 rule 2), the page does not grow
    const rp = p.querySelector<HTMLButtonElement>("button.fd-wrecent")!;
    expect(rp.textContent).toBe("Recently passed · 2 →");
    expect(p.querySelectorAll("li")).toHaveLength(0);
    fireEvent.click(rp);
    const panel = screen.getByRole("dialog", { name: "Recently passed · 2" });
    expect([...panel.querySelectorAll("li")].map((li) => li.textContent)).toEqual(["Ashok LeylandASHOKLEY · Dividend record date20 Nov", "Venus PipesVENUSPIPES · Dividend record date20 Nov"]);
    cleanup();
    draw2({ ...DATA, d: { ...ANSWER, records: [{ symbol: "BOSCHLTD", company: "Bosch", what: "Record date · bonus", on: "2026-12-23", filed: "2026-11-27", link: null }] } });
    expect(lis("Record dates, AGMs, bonus and splits")).toEqual(["BoschBOSCHLTD · Bonus record date23 Dec"]);
  });
  it("C20: the header chip is the week's dates; its tip says how fresh the filings are", () => {
    render(<MemoryRouter><WeekTools d={DATA} menu={<a role="menuitem" href="/results">Open the Results calendar</a>} /></MemoryRouter>);
    const chip = screen.getByText("7 Dec to 13 Dec");
    expect(chip.getAttribute("title")).toBe("Today and the six days after it · exchange filings read up to 4 Dec");   // #748 rework (17 Dec, point 6)
    fireEvent.click(screen.getByRole("button", { name: "More for Your week ahead" }));
    expect(screen.getByRole("menuitem", { name: "Open the Results calendar" })).toBeTruthy();
  });
  it("says which list is still loading or could not be loaded; asks a member with no companies to add some", () => {
    draw2({ ...DATA, mineState: "loading" });
    expect(screen.getByText("Loading your companies' results dates…")).toBeTruthy();
    cleanup();
    draw2({ ...DATA, d: undefined, failed: true, mineState: "failed" });
    expect(screen.getAllByText("Your week's filings could not be loaded just now. This tries again by itself every 30 seconds.")).toHaveLength(2);
    expect(screen.getByText("Your companies' results dates could not be loaded just now. This tries again by itself every 30 seconds.")).toBeTruthy();
    cleanup();
    draw2({ ...DATA, n: 0 });
    expect(screen.getByText("Add shares or follow companies to see their results dates here.")).toBeTruthy();
  });
  it("is wired on the dashboard with Your money's holdings; describes dates, never advises", () => {
    expect(FD_OWN.week).toBeTruthy();
    const dash = read("pages/Dashboard.tsx");
    expect(dash).toContain('{r.id === "week" && <WeekBody w={week} h={alHeld} />}');
    expect(dash).toMatch(/week: weekLine\(week\)/);
    draw2();
    const text = document.body.textContent!.toLowerCase() + read("components/dashboard/fd/Week.tsx").toLowerCase() + read("lib/fdWeek.ts").toLowerCase();
    expect(text).not.toMatch(/\b(buy|sell|should|recommend|target price|accumulate)\b/);
  });
});
