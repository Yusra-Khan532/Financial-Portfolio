// @vitest-environment jsdom
// Task #621, pack 03 (Seasonality and cycles): the page behind the p1_season switch (off: "page not found" and no link on Markets today), the
// three tabs from the three answers of backend/finlit/seasonality.py, the picker (search, groups, "since <year>"), Compare with (cleared when it
// is the same index), the top and bottom six with Show all, the first 12 cycles with Show all, the top five green and bottom five red, the note.
import { tagShows } from "../../components/NewTag";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { cleanup, fireEvent, render, screen, within, waitFor } from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { MemoryRouter } from "react-router";
import type { CycleAnswer, ListItem, RankAnswer, SeasonAnswer, Series } from "./data";

let flag = { on: true, ready: true };
vi.mock("../../lib/features", () => ({ useFeature: () => flag.on, useFeatureState: () => flag }));
const calls: string[] = [];
vi.mock("../../lib/api", () => ({ apiGet: (url: string) => { calls.push(url); return Promise.resolve(answer(url)); } }));
vi.mock("../../pages/Legal", () => ({ NotFound: () => <h1>Page not found</h1> }));

import { SeasonalityPage } from "./Seasonality";
import { pc, pts } from "./data";
import { SeasonLink } from "./SeasonLink";

const YEARS = [2022, 2023, 2024, 2025];
const AS_OF = "2026-12-09";
const SECTORS = Array.from({ length: 20 }, (_, i) => ({ code: `S${String(i).padStart(2, "0")}`, name: `Nifty Sector ${String.fromCharCode(65 + i)}`, group: "S" as const }));
const LIST: ListItem[] = [
  { code: "NIF50", name: "Nifty 50", group: "B", first_month: "2021-12", full_years: 4 },
  { code: "NIF500", name: "Nifty 500", group: "B", first_month: "2021-12", full_years: 4 },
  { code: "NIFIT", name: "Nifty IT", group: "S", first_month: "2021-12", full_years: 4 },
  { code: "NIFCAPMAR", name: "Nifty Capital Markets", group: "T", first_month: "2024-10", full_years: 1 },
  ...SECTORS.map((s) => ({ ...s, first_month: "2021-12", full_years: 4 })),
];

function series(code: string, name: string, bump = 0): Series {
  const months: Series["months"] = [];
  for (const y of [...YEARS, 2026]) for (let m = 1; m <= (y === 2026 ? 11 : 12); m++) months.push({ y, m, pct: (m === 7 ? 3 : m === 2 ? -2.5 : 1) + bump + (y - 2022) * 0.1 });
  const stats = Array.from({ length: 12 }, (_, i) => { const v = YEARS.map((y) => months.find((x) => x.y === y && x.m === i + 1)!.pct);
    return { m: i + 1, avg: v.reduce((a, b) => a + b, 0) / v.length, up: v.filter((x) => x > 0).length, n: v.length, min: Math.min(...v), max: Math.max(...v) }; });
  return { code, name, group: "B", first_month: "2021-12", months, so_far: { y: 2026, m: 12, pct: -1.65, to: "2026-12-09" }, stats,
    year_moves: { 2022: 12.1, 2023: 13.2, 2024: 14.3, 2025: 15.4, 2026: 9.9 } };
}

function answer(url: string): SeasonAnswer | RankAnswer | CycleAnswer {
  if (url.startsWith("/api/markets/seasonality/rank")) {
    const month = Number(new URL(url, "http://x").searchParams.get("month"));
    const rows = SECTORS.map((s, i) => ({ ...s, avg: 1 + (10 - i) * 0.3, gap_vs_nifty500: Number((7 - i * 0.6).toFixed(2)), years_ahead: Math.max(0, 4 - Math.floor(i / 5)), years: 4 }));
    return { month, years: YEARS, nifty500_avg: -1.36, rows, as_of: AS_OF, source: "NSE and BSE index closing levels",
      calendar: SECTORS.map((s, i) => ({ code: s.code, name: s.name, gaps: Array.from({ length: 12 }, (_, k) => (k === 0 ? i - 10 : 0.5)) })) };
  }
  if (url.startsWith("/api/markets/cycles")) {
    const ys = ["2022", "2023", "2024", "2025", "2026"];
    const rows = SECTORS.map((s, i) => ({ ...s, year_ranks: Object.fromEntries(ys.map((y) => [y, { rank: i + 1, pct: 30 - i * 2, of: 20 }])),
      rel12: Array.from({ length: 24 }, (_, k) => ({ month: `${2025 + Math.floor(k / 12)}-${String((k % 12) + 1).padStart(2, "0")}`, pts: Math.sin(k / 3) * 10 })) }));
    return { years: ys, current: "2026", nifty500: { 2022: 3.03, 2023: 25.77, 2024: 15.16, 2025: 6.7, 2026: 1.81 }, rows, as_of: AS_OF, source: "NSE and BSE index closing levels" };
  }
  const codes = new URL(url, "http://x").searchParams.get("codes")!.split(",");
  return { indices: codes.map((c, i) => series(c, LIST.find((x) => x.code === c)!.name, i)), list: LIST, years: YEARS, as_of: AS_OF,
    source: "NSE and BSE index closing levels", groups: { B: "Broad market", S: "Sectors", T: "Themes" } };
}

const draw = (node: React.ReactNode) => render(<QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}><MemoryRouter>{node}</MemoryRouter></QueryClientProvider>);
const tab = (name: RegExp) => fireEvent.click(screen.getByRole("tab", { name }));

beforeEach(() => { flag = { on: true, ready: true }; calls.length = 0; });
afterEach(cleanup);

describe("figures", () => {
  it("a true minus, a plus on a rise, and no sign on a figure that rounds to zero", () => {
    expect([pc(3.2), pc(-2.5), pc(-0.04), pc(0.04), pc(null), pts(-5.37), pts(7.03)]).toEqual(["+3.2%", "−2.5%", "0.0%", "0.0%", "—", "−5.4 pts", "+7.0 pts"]);
  });
});

describe("the switch", () => {
  it("off: the address is the site's page not found, nothing is asked of the server, and Markets today has no link", () => {
    flag = { on: false, ready: true };
    draw(<><SeasonalityPage /><SeasonLink /></>);
    expect(screen.getByRole("heading", { name: "Page not found" })).toBeTruthy();
    expect(screen.queryByRole("link", { name: /Seasonality and cycles/ })).toBeNull();
    expect(calls).toEqual([]);
  });
  it("not answered yet: nothing drawn (no flash of page not found)", () => {
    flag = { on: false, ready: false };
    const { container } = draw(<SeasonalityPage />);
    expect(container.textContent).toBe("");
  });
  it("on: the one link from Markets today", () => {
    draw(<SeasonLink />);
    const a = screen.getByRole("link", { name: /Seasonality and cycles/ });
    expect(a.getAttribute("href")).toBe("/markets/seasonality");
    if (tagShows("seasonality")) expect(a.textContent).toContain("New"); else expect(a.textContent).not.toContain("New");   // task #660 (27 Dec 2026, C10): the tag goes by itself after 14 days
  });
});

describe("One index, month by month", () => {
  it("the header, summary sentence, this month so far, coming up next month, the caution line, the chart and the year table", async () => {
    draw(<SeasonalityPage />);
    await screen.findByText(/had the best average month/);
    expect(screen.getByRole("heading", { level: 1 }).textContent).toContain("Seasonality and cycles");
    expect(document.querySelector(".p1-root[data-p1='season']")).toBeTruthy();
    expect(screen.getByText(/Full calendar years 2022 to 2025 · 24 indices · history to 9 Dec 2026 · from NSE and BSE index closing levels/)).toBeTruthy();
    const sum = document.querySelector(".p1sn-sum")!.textContent!;
    expect(sum).toContain("Nifty 50, 2022 to 2025:");
    expect(sum).toContain("Jul had the best average month (+3.2%) and Feb the worst (−2.4%)");
    expect(sum).toContain("December so far");
    expect(sum).toContain("−1.6%");
    expect(sum).toContain("Coming up: January");
    expect(screen.getByText(/Four years is a short record/)).toBeTruthy();
    const svg = document.querySelector("svg")!;
    expect(svg.querySelectorAll("circle").length).toBeGreaterThanOrEqual(48);            // a dot for every year of every month
    expect(svg.textContent).toContain("NOW");
    expect(svg.textContent).toContain("NEXT");
    expect(svg.textContent).toContain("4/4");                                          // N of 4 under each month
    const table = document.querySelector("table.p1-heat")!;
    const part = table.querySelector("tr.p1m-part")!;
    expect(part.textContent).toMatch(/^2026 so far/);                                  // the current year, greyed and not in the averages
    expect(table.textContent).toContain("Higher in");
    expect(screen.getByText(/so far is shown, not counted in the averages/)).toBeTruthy();
    expect(screen.getByText(/Information only, not investment advice\./)).toBeTruthy();
    expect(document.body.textContent).not.toMatch(/\bbuy\b|\bsell\b|forecast:/i);
  });

  it("the picker: search, groups and 'since <year>'; a quick chip; Compare with draws a gold bar and clears when it becomes the same index", async () => {
    draw(<SeasonalityPage />);
    await screen.findByText(/had the best average month/);
    fireEvent.click(screen.getByRole("button", { name: "Index: Nifty 50" }));
    const box = screen.getByRole("listbox", { name: "Index" });
    expect(within(box).getByText("Broad market")).toBeTruthy();
    expect(within(box).getByText("Themes")).toBeTruthy();
    expect(within(box).getByRole("option", { name: /Nifty Capital Markets since 2024/ })).toBeTruthy();
    fireEvent.change(screen.getByRole("searchbox", { name: "Search indices" }), { target: { value: "capital" } });
    expect(within(screen.getByRole("listbox", { name: "Index" })).getAllByRole("option")).toHaveLength(1);
    fireEvent.keyDown(document, { key: "Escape" });
    expect(screen.queryByRole("listbox")).toBeNull();

    fireEvent.click(screen.getByRole("button", { name: "Compare with: Nothing" }));
    fireEvent.click(screen.getByRole("option", { name: "Nifty IT" }));
    await waitFor(() => expect(calls.some((u) => u.includes("codes=NIF50,NIFIT"))).toBe(true));
    await screen.findByRole("button", { name: "Compare with: Nifty IT" });
    await waitFor(() => expect(document.querySelectorAll("svg .p1sn-cmp").length).toBe(12));
    fireEvent.click(screen.getByRole("button", { name: "IT" }));                       // the quick chip for the index already compared
    await screen.findByRole("button", { name: "Compare with: Nothing" });
    expect(screen.getByRole("button", { name: "Index: Nifty IT" })).toBeTruthy();
  });
});

describe("Sectors by month", () => {
  it("the month switch (next month marked), the sentence, top and bottom six with Show all, the dots and the whole calendar", async () => {
    draw(<SeasonalityPage />);
    await screen.findByText(/had the best average month/);
    tab(/Sectors by month/);
    await screen.findByText(/did best against the NIFTY 500/);
    expect(calls).toContain("/api/markets/seasonality/rank?month=1");                  // the next month first
    expect(screen.getByRole("button", { name: "Jan · next" }).getAttribute("aria-pressed")).toBe("true");
    expect(document.querySelector(".p1sn-sumln, .p1-sumln")!.textContent).toContain("In January, 2022 to 2025, Nifty Sector A did best against the NIFTY 500 (+7.0 pts a year on average, ahead in 4 of 4 years) and Nifty Sector T did worst (−4.4 pts). The NIFTY 500 itself averaged −1.4%.");
    const rank = document.querySelector("table.p1sn-rank")!;
    expect(rank.querySelectorAll("tbody tr")).toHaveLength(13);                        // six, the gap row, six
    expect(rank.textContent).toContain("… 8 in between");
    expect(rank.querySelector("tbody tr .p1m-dots")!.querySelectorAll("i")).toHaveLength(4);
    fireEvent.click(within(rank as HTMLElement).getByRole("button", { name: "Show all 20" }));
    expect(document.querySelectorAll("table.p1sn-rank tbody tr")).toHaveLength(20);
    fireEvent.click(screen.getByRole("button", { name: /Show top and bottom six only/ }));
    expect(document.querySelectorAll("table.p1sn-rank tbody tr")).toHaveLength(13);
    expect(screen.getByText(/BSE copies of NSE themes are left out/)).toBeTruthy();
    expect(document.querySelectorAll("table.p1sn-cal tbody tr")).toHaveLength(20);
    fireEvent.click(screen.getByRole("button", { name: "Jul" }));
    await waitFor(() => expect(calls).toContain("/api/markets/seasonality/rank?month=7"));
    await screen.findByText(/In July, 2022 to 2025/);
  });
});

describe("Sector cycles", () => {
  // jsdom has no scrollIntoView: a frame that came before the test's cleanup threw outside any test and ended the whole run with an error (22 Dec 2026)
  it("a sector picked in the table scrolls to its cycle on the next frame, and is skipped where the browser cannot", async () => {
    const errors: string[] = [], seen = (e: ErrorEvent) => { errors.push(e.message); e.preventDefault(); };
    window.addEventListener("error", seen);
    try {
      draw(<SeasonalityPage />);
      await screen.findByRole("tab", { name: /Sector cycles/ });
      tab(/Sector cycles/);
      fireEvent.click(await screen.findByRole("button", { name: "Nifty Sector C" }));
      await new Promise((r) => requestAnimationFrame(() => requestAnimationFrame(r)));
      expect(screen.getByRole("heading", { name: "Nifty Sector C: its cycle against the market" })).toBeTruthy();
      expect(errors).toEqual([]);
    } finally { window.removeEventListener("error", seen); }
  });
  it("ranks for 2022 to now, top five green and bottom five red, the first 12 then Show all, a sector's 12-month line, the industries note", async () => {
    draw(<SeasonalityPage />);
    await screen.findByText(/had the best average month/);
    tab(/Sector cycles/);
    await screen.findByText(/Leadership turns/);
    const t = document.querySelector("table.p1sn-cyc")!;
    expect([...t.querySelectorAll("thead th")].map((th) => th.firstChild!.textContent)).toEqual(["Sector or theme", "2022", "2023", "2024", "2025", "2026 so far"]);
    expect(t.querySelector("thead")!.textContent).toContain("NIFTY 500 +25.8%");
    expect(t.querySelectorAll("tbody tr")).toHaveLength(12);
    expect(t.querySelectorAll("tbody tr:first-child .p1m-top")).toHaveLength(5);
    fireEvent.click(screen.getByRole("button", { name: "Show all 20 ▾" }));
    expect(document.querySelectorAll("table.p1sn-cyc tbody tr")).toHaveLength(20);
    expect(document.querySelectorAll("table.p1sn-cyc tbody tr:last-child .p1m-bot")).toHaveLength(5);
    expect(document.querySelectorAll("table.p1sn-cyc tbody tr:nth-child(10) .p1m-top, table.p1sn-cyc tbody tr:nth-child(10) .p1m-bot")).toHaveLength(0);
    fireEvent.click(screen.getByRole("button", { name: "Show the first 12 ▴" }));
    expect(screen.getByRole("heading", { name: "Nifty Sector A: its cycle against the market" })).toBeTruthy();
    fireEvent.click(screen.getByRole("button", { name: "Nifty Sector C" }));
    expect(screen.getByRole("heading", { name: "Nifty Sector C: its cycle against the market" })).toBeTruthy();
    expect(document.body.textContent).toContain("LEADING THE MARKET");
    expect(screen.getByText(/FinLit keeps month-by-month history for indices only/)).toBeTruthy();
  });
});
