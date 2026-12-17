// @vitest-environment jsdom
// Task #710 part B (pack 13 Dec 2026, 01 §10 to §13): the Industries and Calendar views' rules and their first render.
import { cleanup, fireEvent, render, renderHook, screen, waitFor, within } from "@testing-library/react";
import { MemoryRouter } from "react-router";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import type { ReactNode } from "react";
import { afterEach, describe, expect, it, vi } from "vitest";
import {
  FIRST_N, ISORT_DEFAULT, dayCounts, dayLine, dayListTitle, dayState, dueNextLine, gapOf, insightsOf, monthCells, nextISort, perfRows, showAllLabel, signedPts,
  sortGroups, visibleGroups, type GroupRow,
} from "./logic710b";

const api = vi.hoisted(() => ({ send: vi.fn(async () => ({ today: "2026-12-14", from: "", to: "", days: [] })), get: vi.fn(async () => ({})) }));
vi.mock("../../../lib/api", async (orig) => ({ ...(await orig<typeof import("../../../lib/api")>()), apiSend: api.send, apiGet: api.get }));
vi.mock("../../../lib/portfolio", () => ({ usePortfolio: () => ({ holdings: [] }) }));
vi.mock("../../../lib/taxonomy", async (orig) => ({ ...(await orig<typeof import("../../../lib/taxonomy")>()), useNseName: () => (s: string) => s }));
vi.mock("../../../lib/rotation", async (orig) => ({ ...(await orig<typeof import("../../../lib/rotation")>()), useRotationMap: () => ({ data: undefined }) }));
vi.mock("../../../lib/sectors", async (orig) => ({ ...(await orig<typeof import("../../../lib/sectors")>()), useSectorBoard: () => ({ data: undefined }) }));
vi.mock("../../../lib/qresults", async (orig) => ({ ...(await orig<typeof import("../../../lib/qresults")>()), useQuarterResults: () => ({ data: { rows: [] }, isLoading: false }) }));

import { IndustriesView710 } from "./IndustriesView710";
import { calendarBody, useResultsCalendarMine } from "../../../lib/resultsCalendar";

afterEach(cleanup);

const g = (name: string, o: Partial<GroupRow> = {}): GroupRow => ({ name, label: name, companies: 10, declared: 10, vs: null, revY: null, prY: null, beat: null, rot: null, pulse: null, rp: null, yours: false, ...o });

describe("Industries: sorting (01 §10, the ranks)", () => {
  const rows = [
    g("A", { companies: 5, vs: "Behind", rot: "↘ Behind and slowing", pulse: "Below trend", rp: "Prices run ahead", revY: 2 }),
    g("B", { companies: 50, vs: "Ahead", rot: "↗ Ahead and gaining", pulse: "Rising together", rp: "Agree", revY: 20 }),
    g("C", { companies: 20, vs: "In line", rot: "↑ Behind but gaining", pulse: "Bouncing back", rp: "Prices lag", revY: null }),
    g("D", { companies: 30, vs: null }),
  ];
  const names = (k: Parameters<typeof nextISort>[1], dir: 1 | -1) => sortGroups(rows, { k, dir }).map((x) => x.name);
  it("default is by companies, most first; a heading starts high to low, Group starts A–Z, a second click flips", () => {
    expect(ISORT_DEFAULT).toEqual({ k: "companies", dir: -1 });
    expect(names("companies", -1)).toEqual(["B", "D", "C", "A"]);
    expect(nextISort(ISORT_DEFAULT, "vs")).toEqual({ k: "vs", dir: -1 });
    expect(nextISort(ISORT_DEFAULT, "name")).toEqual({ k: "name", dir: 1 });
    expect(nextISort({ k: "vs", dir: -1 }, "vs")).toEqual({ k: "vs", dir: 1 });
  });
  it("Vs market, Rotation, Pulse and Results and prices sort by their ranks; blanks stay last both ways", () => {
    expect(names("vs", -1)).toEqual(["B", "C", "A", "D"]);
    expect(names("vs", 1)).toEqual(["A", "C", "B", "D"]);
    expect(names("rot", -1)).toEqual(["B", "C", "A", "D"]);
    expect(names("pulse", -1)[0]).toBe("B");
    expect(names("pulse", -1).at(-1)).toBe("D");
    expect(names("rp", -1)[0]).toBe("B");
    expect(names("revY", -1)).toEqual(["B", "A", "D", "C"]);
    expect(names("revY", 1)).toEqual(["A", "B", "D", "C"]);
  });
  it("ties go to more companies", () => {
    expect(sortGroups([g("X", { companies: 3, vs: "Ahead" }), g("Y", { companies: 9, vs: "Ahead" })], { k: "vs", dir: -1 }).map((x) => x.name)).toEqual(["Y", "X"]);
  });
});

describe("Industries: 4 things to know (01 §10)", () => {
  it("counts come from the data, with the pack's wording", () => {
    const ins = insightsOf([g("A", { vs: "Ahead", rp: "Prices lag" }), g("B", { vs: "Ahead" }), g("C", { vs: "Behind", rp: "Prices run ahead" })]);
    expect(ins.map((x) => x.kind)).toEqual(["Good sign", "Insight", "Watch out", "Warning"]);
    expect(ins.map((x) => x.title)).toEqual(["2 groups are ahead of the market", "Results beat, prices lag: 1", "Prices ahead of results: 1", "1 group is behind the market"]);
    expect(ins[0].groups.map((x) => x.name)).toEqual(["A", "B"]);
  });
});

describe("Industries: first 20, then Show all (01 §10)", () => {
  it("shows 20, then all, with the button's words", () => {
    const rows = Array.from({ length: 47 }, (_, i) => i);
    expect(visibleGroups(rows, false).length).toBe(FIRST_N);
    expect(visibleGroups(rows, true).length).toBe(47);
    expect(showAllLabel(47, false)).toBe("Show all 47 groups ▾");
    expect(showAllLabel(47, true)).toBe("Show the first 20 ▴");
    expect(showAllLabel(20, false)).toBeNull();
  });
});

describe("Industries: the open panel's figures (01 §11, C14)", () => {
  it("margin change and its gap are in pts with a true minus; growth in %", () => {
    const r = perfRows({ medianRevenueYoY: 12.3, medianProfitYoY: -4.5, medianNpmChange: -0.8, market: { medianRevenueYoY: 10, medianProfitYoY: 8, medianNpmChange: 0.4 } });
    expect(r.map((x) => x.typical)).toEqual(["+12.3%", "−4.5%", "−0.8 pts"]);
    expect(r[2].market).toBe("+0.4 pts");
    expect(r[2].gap).toEqual({ t: "1.2 pts behind", c: "dn" });
    expect(r[0].gap).toEqual({ t: "2.3 pts ahead", c: "up" });
    expect(gapOf(5, 5.01).t).toBe("Level");
    expect(signedPts(null)).toBe("–");
  });
});

describe("Calendar: day states and titles (01 §12, 04 §6)", () => {
  it("reads the new fields, and falls back on n and due without them", () => {
    expect(dayCounts({ n: 5, due: false, declared: 3, awaiting: 2, dueN: 0 })).toEqual({ n: 5, declared: 3, awaiting: 2, due: 0 });
    expect(dayCounts({ n: 4, due: false })).toEqual({ n: 4, declared: 4, awaiting: 0, due: 0 });
    expect(dayCounts({ n: 4, due: true })).toEqual({ n: 4, declared: 0, awaiting: 0, due: 4 });
    expect(dayState({ n: 3, declared: 1, awaiting: 2, due: 0 })).toBe("done");
    expect(dayState({ n: 2, declared: 0, awaiting: 2, due: 0 })).toBe("await");
    expect(dayState({ n: 2, declared: 0, awaiting: 0, due: 2 })).toBe("due");
    expect(dayState({ n: 0, declared: 0, awaiting: 0, due: 0 })).toBe("");
    expect(dayLine({ n: 3, declared: 1, awaiting: 2, due: 0 })).toBe("1 declared · 2 awaiting");
  });
  it("the selected day's title follows 04 §6", () => {
    expect(dayListTitle("2026-12-10", { n: 1, declared: 0, awaiting: 1, due: 0 })).toBe("Thu 10 Dec · 1 company, figures awaited");
    expect(dayListTitle("2026-12-05", { n: 3, declared: 1, awaiting: 2, due: 0 })).toBe("Sat 5 Dec · 3 companies: 1 declared, 2 awaiting figures");
    expect(dayListTitle("2026-12-07", { n: 2, declared: 2, awaiting: 0, due: 0 })).toBe("Mon 7 Dec · 2 companies declared");
    expect(dayListTitle("2026-12-13", { n: 0, declared: 0, awaiting: 0, due: 0 })).toBe("Sun 13 Dec · no company declared");
  });
  it("the due line names the next day after a quiet week", () => {
    const add = (d: string, n: number) => new Date(Date.parse(d + "T00:00:00Z") + n * 864e5).toISOString().slice(0, 10);
    expect(dueNextLine([{ date: "2027-01-16", n: 1, names: ["INDIACEM"], due: true, quarter: "2026-12" }], "2026-12-14", add)).toBe("Due in the next 7 days: none · next: Sat 16 Jan, INDIACEM");
  });
  it("the month grid starts on Monday", () => {
    const c = monthCells(2026, 11);   // December 2026 starts on a Tuesday
    expect(c[0]).toBeNull();
    expect(c[1]).toBe("2026-12-01");
    expect(c.length % 7).toBe(0);
  });
});

describe("Calendar: Only my watchlist never puts symbols in a link", () => {
  const wrap = ({ children }: { children: ReactNode }) => <QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}>{children}</QueryClientProvider>;
  it("sends the scope (signed in) or the symbols (visitor) in a POST body", async () => {
    expect(calendarBody("2026-12-01", "2026-12-31", { symbols: ["TCS", "INFY", "TCS"] })).toEqual({ from: "2026-12-01", to: "2026-12-31", symbols: ["INFY", "TCS"] });
    renderHook(() => useResultsCalendarMine("2026-12-01", "2026-12-31", { scope: "watchlist" }), { wrapper: wrap });
    await waitFor(() => expect(api.send).toHaveBeenCalled());
    const [method, url, body] = api.send.mock.calls[0] as unknown as [string, string, unknown];
    expect(method).toBe("POST");
    expect(url).toBe("/api/results/calendar");
    expect(body).toEqual({ from: "2026-12-01", to: "2026-12-31", scope: "watchlist" });
  });
});

describe("Industries: the first render", () => {
  const inds = Array.from({ length: 47 }, (_, i) => ({ name: `Group ${String(i + 1).padStart(2, "0")}`, companies: 100 - i, declared: 60, withNumbers: 50, medianRevenueYoY: 10 - i / 2, medianProfitYoY: 5, medianNpmChange: 0.2,
    revenueUpShare: 60, profitUpShare: 55, marginUpShare: 50, beat: 10, judged: 20, beatShare: 50, vsMarket: i % 3 === 0 ? "Ahead" : i % 3 === 1 ? "In line" : "Behind",
    market: { medianRevenueYoY: 8, medianProfitYoY: 6, medianNpmChange: 0.1 } }));
  const show = () => render(<QueryClientProvider client={new QueryClient()}><MemoryRouter><IndustriesView710 inds={inds as never} /></MemoryRouter></QueryClientProvider>);
  it("titles the count, opens no row by itself, shows 20 and then all", () => {
    show();
    expect(screen.getByRole("heading", { level: 2 }).textContent).toContain("47 groups with enough results to compare");
    expect(document.querySelectorAll(".b7-row").length).toBe(20);
    expect(document.querySelectorAll(".b7-row.open, .b7-drow").length).toBe(0);
    fireEvent.click(screen.getByRole("button", { name: "Show all 47 groups ▾" }));
    expect(document.querySelectorAll(".b7-row").length).toBe(47);
    fireEvent.click(screen.getByRole("button", { name: "Show the first 20 ▴" }));
    expect(document.querySelectorAll(".b7-row").length).toBe(20);
  });
  it("a row opens on its button and closes again; one i is open at a time and Esc closes it", () => {
    show();
    fireEvent.click(screen.getByRole("button", { name: "Open Group 01" }));
    expect(document.querySelectorAll(".b7-row.open").length).toBe(1);
    expect(within(document.querySelector(".b7-drow") as HTMLElement).getByText(/Biggest companies/)).toBeTruthy();
    fireEvent.click(screen.getByRole("button", { name: "Close Group 01" }));
    expect(document.querySelectorAll(".b7-drow").length).toBe(0);
    const is = [...document.querySelectorAll<HTMLButtonElement>("button.info.b7-ib")];
    expect(is.length).toBeGreaterThan(5);
    fireEvent.click(is[1]);
    expect(document.querySelectorAll(".b7-tip").length).toBe(1);
    fireEvent.click(is[2]);
    expect(document.querySelectorAll(".b7-tip").length).toBe(1);
    expect(is[2].getAttribute("aria-expanded")).toBe("true");
    fireEvent.keyDown(document, { key: "Escape" });
    expect(document.querySelectorAll(".b7-tip").length).toBe(0);
  });
});
