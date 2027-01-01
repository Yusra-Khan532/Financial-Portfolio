// @vitest-environment jsdom
// Task #621, pack 01 (Screen track record and Changes, switch p1_track): the two new views on a ready-made list of the Advanced stock screener and the
// one-line group hints. Switch off: the list page and the strip are exactly as before (no new tabs, no p1 part, the market line with its old words).
import { cleanup, fireEvent, render, screen, within } from "@testing-library/react";
import { MemoryRouter } from "react-router";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { readFileSync, readdirSync } from "node:fs";
import { resolve } from "node:path";

vi.mock("../../components/screener/ChartPanel", () => ({ ChartPanel: () => null }));
vi.mock("../../components/CoLogo", () => ({ CoLogo: () => null }));
vi.mock("../../lib/ui", async (o) => ({ ...(await o<object>()), useThemeKey: () => "light", useUI: () => ({ has: () => true, upgrade: vi.fn(), toast: vi.fn() }) }));
vi.mock("../../lib/auth", async (o) => ({ ...(await o<object>()), useAuthMaybe: () => ({ user: { id: "u" } }) }));
vi.stubGlobal("ResizeObserver", class { observe() {} unobserve() {} disconnect() {} });
import { PresetPage } from "../../components/screener/presets/PresetPage";
import { usePresetRoute } from "../../components/screener/presets/usePresetRoute";
import { resetScreenColsCache } from "../../lib/screenCols";
import { carried } from "./TrackViews";
import { cleanQuery, movesOf, pct, pts, reasonsOf, visitPage, weekOf, type RecDay } from "./data";
import { marketWords } from "./GroupLine";
import { perClose } from "./TrackViews";

const P = (id: string, name: string, group: string, o = {}) => ({ id, name, group, cardText: name + " text", count: 20, asOf: "2026-12-07", status: "live", blockedReason: null, chips: [], howItWorks: ["Rule one"], locked: false, ...o });
const LIST = { asOf: "2026-12-07", tab: "advanced", market: { median63: -5.94, line: 5, strong: false }, groups: [
  { id: "top-rated", name: "Top rated", featured: true, presets: [P("hr", "Highest-rated large caps", "top-rated", { top10: true }), P("hm", "Highest-rated mid caps", "top-rated")] },
  { id: "sectors", name: "Sectors", intro: "Lists that read each sector first.", presets: [P("sl", "Leaders in leading sectors", "sectors")] },
] };
const col = (key: string, label: string, format: string, band: string, align = "right") => ({ key, label, format, align, band });
const COLS = [col("rank", "#", "num0", "Company"), col("name", "Company", "text", "Company", "left"), col("price", "Price", "num2", "Price & size"), col("prism_final", "Prism", "score", "FinLit Prism"),
  col("since_added_pct", "Since added", "since", "On this list")];
const ROWS = [{ symbol: "AAA", name: "Aaa Ltd", rank: 1, price: 100, prism_final: 81, since_added_pct: 21 }, { symbol: "DDD", name: "Ddd Ltd", rank: 2, price: 33, prism_final: 60, since_added_pct: 10 }];
const DETAIL = (id: string) => ({ id, name: id === "hr" ? "Highest-rated large caps" : "Highest-rated mid caps", asOf: "2026-12-07", count: 2, shown: 2, cardText: "Card", disclaimer: "A screen narrows a list. It is not a recommendation.",
  howItWorks: ["Rule one"], columns: COLS, rows: ROWS, chips: [], list: null, topCount: id === "hr" ? 10 : undefined });
const DAYS: RecDay[] = [
  { date: "2026-11-11", count: 3, joined: [], left: [], rulesUpdated: false, first: true, saved: true },
  { date: "2026-11-12", count: null, joined: [], left: [], rulesUpdated: false, first: false, saved: false },
  { date: "2026-11-13", count: 3, joined: ["DDD"], left: [{ symbol: "CCC", added_on: "2026-11-11", lists_on: 1, change_pct: 2.1, reason: "its trend weakened" }], rulesUpdated: false, first: false, saved: true },
  { date: "2026-11-16", count: 2, joined: [], left: [{ symbol: "BBB", added_on: "2026-11-11", lists_on: 2, change_pct: -5, reason: "the screen's rules were updated" }], rulesUpdated: true, first: false, saved: true },
  { date: "2026-11-17", count: 2, joined: [], left: [], rulesUpdated: false, first: false, saved: true },
  { date: "2026-12-04", count: 3, joined: ["CCC", "EEE"], left: [], rulesUpdated: false, first: false, saved: true },
  { date: "2026-12-07", count: 2, joined: [], left: [{ symbol: "CCC", added_on: "2026-12-04", lists_on: 1, change_pct: 1.5, reason: "its trend weakened" }], rulesUpdated: false, first: false, saved: true },
];
const pt = (date: string, li: number, bi: number | null, rules: number, count = 3) => ({ date, list_index: li, bench_index: bi, count, rules, held: 3, priced: 3 });
const REC = (scope: "all" | "top10") => ({
  id: "hr", name: "Highest-rated large caps", scope, top10: true, first: "2026-11-11", latest: "2026-12-07", bench_last: "2026-12-04",
  points: [pt("2026-11-11", 100, 100, 1), pt("2026-11-13", 105, 101, 1), pt("2026-11-16", 115.5, 103.03, 2, 2), pt("2026-11-17", 114, 102, 2, 2), pt("2026-12-04", 116, 102.5, 2), pt("2026-12-07", 117, null, 2, 2)]
    .map((p) => (scope === "top10" ? { ...p, list_index: p.list_index + 1, whole_index: p.list_index } : p)),
  segments: [{ from: "2026-11-11", to: "2026-11-16", lists: 2, list_pct: 15.5, bench_pct: 3.03, bench_to: "2026-11-16" }, { from: "2026-11-16", to: "2026-12-07", lists: 3, list_pct: 1.3, bench_pct: null, bench_to: null }],
  summary: { list_pct: scope === "top10" ? 17.1 : 16, bench_pct: 2.5, gap: scope === "top10" ? 14.6 : 13.5, to: "2026-12-04", list_to: "2026-12-07", list_pct_latest: 17, sessions: 5, compared: 4, beat: 3,
    dip_list: -1.3, dip_bench: -1, joins: 3, leaves: 3, per_close: 1.2, rule_changes: 1, ...(scope === "top10" ? { whole_pct: 16 } : {}) },
  changes: DAYS,
  members: [{ symbol: "AAA", name: "Aaa Ltd", position: 1, added_on: "2026-11-11", lists_on: 6, first: true, since_added_pct: 21, bench_since_added_pct: 2.5, bench_to: "2026-12-04", prism_final: 81, prism_label: "Strong", prism_fundamental: 100, prism_valuation: 43, prism_quality: 100, prism_risk: 74, prism_st_score: 60, prism_lt_score: 70 },
    { symbol: "DDD", name: "Ddd Ltd", position: 2, added_on: "2026-11-13", lists_on: 5, first: false, since_added_pct: 10, bench_since_added_pct: 1.5, bench_to: "2026-12-04" }],
  names: { AAA: "Aaa Ltd", BBB: "Bbb Ltd", CCC: "Ccc Ltd", DDD: "Ddd Ltd", EEE: "Eee Ltd" },
});

let flags: Record<string, boolean> = {}, calls: string[] = [], alertOn = false, prev: string | null = "2026-12-05T10:00:00Z";
beforeEach(() => {
  localStorage.clear(); resetScreenColsCache(); calls = []; alertOn = false; flags = { p1_track: true }; prev = "2026-12-05T10:00:00Z";
  vi.stubGlobal("fetch", vi.fn(async (u: string, init?: RequestInit) => {
    calls.push(`${init?.method ?? "GET"} ${u}`);
    const ok = (body: unknown) => ({ ok: true, status: 200, headers: new Headers(), json: async () => body }) as unknown as Response;
    if (/\/api\/features/.test(u)) return ok({ flags });
    if (/\/api\/visits\//.test(u)) return ok({ previous: prev });
    if (/\/history/.test(u)) return ok({ sessions: [] });
    if (/\/left/.test(u)) return ok({ left: [], counts: { on: 0, upto: 0, after: 0 }, first: "2026-11-11" });
    if (/\/prices/.test(u)) return ok({ range: "3M", series: {} });
    if (/\/record/.test(u)) return ok(REC(/scope=top10/.test(u) ? "top10" : "all"));
    if (/\/alert/.test(u)) { if (init?.method === "PUT") alertOn = true; if (init?.method === "DELETE") alertOn = false; return ok({ id: "hr", on: alertOn, used: alertOn ? 3 : 2, limit: 300 }); }
    const m = /\/api\/screener\/presets\/([a-z-]+)\?/.exec(u) ?? /\/api\/screener\/presets\/([a-z-]+)$/.exec(u);
    if (m) return ok(DETAIL(m[1]));
    if (/\/api\/screener\/presets/.test(u)) return ok(LIST);
    return ok({});
  }));
});
afterEach(cleanup);

const Page = () => { const r = usePresetRoute(); return <PresetPage route={r} />; };
const mount = (qs = "?preset=hr") => render(<QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}><MemoryRouter initialEntries={["/advanced-score-screener" + qs]}><Page /></MemoryRouter></QueryClientProvider>);
const views = () => within(document.querySelector<HTMLElement>(".psx-views")!).getAllByRole("button");
const sayP = () => vi.waitFor(() => { const x = document.querySelector<HTMLElement>(".p1tr-say"); if (!x) throw new Error("no verdict"); return x; });
const root = () => document.querySelector<HTMLElement>('.p1-root[data-p1="track"] .p1tr-scope, .p1-root[data-p1="track"] .p1ch-top')?.closest<HTMLElement>(".p1-root")!;

describe("words and figures (task #621, pack 01)", () => {
  it("a true minus, no sign on zero, points for gaps; a missing figure is a dash", () => {
    expect([pct(2.34), pct(-1.2), pct(0.01), pct(null), pts(1), pts(-0.24), pts(null)]).toEqual(["+2.3%", "−1.2%", "0.0%", "—", "+1.0 pts", "−0.2 pts", "—"]);
  });
  it("moves, reasons, weeks, the carried night and the visit page name", () => {
    const m = movesOf(DAYS);
    expect(m.get("CCC")).toMatchObject({ in: 1, out: 2 }); expect(m.get("CCC")!.ev.map((e) => e.kind)).toEqual(["out", "in", "out"]);
    expect(reasonsOf(DAYS)).toEqual([["its trend weakened", 2], ["the screen's rules were updated", 1]]);
    expect(weekOf("2026-12-07")).toBe("2026-12-07"); expect(weekOf("2026-12-04")).toBe("2026-11-30");
    expect(carried(DAYS)).toBe("The night of 12 Nov stored no list, so the 11 Nov list carries to 13 Nov.");
    expect(visitPage("highest-rated-large", ["include-provisional"])).toMatch(/^p1t-[0-9a-f]{8}$/);
    expect(cleanQuery("  mcx ".repeat(20)).length).toBeLessThanOrEqual(40);
  });
  it("the broad market line drops the model's cut-off", () => {
    expect(marketWords({ median63: -5.94, line: 5, strong: false }).text).toBe("Broad market: weak · the typical NSE stock −5.9% over 3 months");
  });
});

describe("switch off: the list and the strip are as before", () => {
  it("three views, no p1 part, the market line keeps its old words", async () => {
    flags = {};
    mount();
    await screen.findByRole("button", { name: "Table" });
    await screen.findAllByText("Aaa");   // task #659 (fault 17): the name without Ltd
    expect(views().map((b) => b.textContent)).toEqual(["Table", "List + chart", "Charts"]);
    // task #659 (A3): the one-line hint (GroupLine, a p1-root) is the page's own now; the switch still keeps the Track record views away
    expect(screen.queryByRole("button", { name: /Track record|Changes/ })).toBeNull();
    expect(document.querySelector('.p1-root:not(:has(.p1-hint))')).toBeNull();
    expect(calls.some((c) => /\/record|\/alert|\/visits/.test(c))).toBe(false);
  });
});

describe("switch on: Track record", () => {
  it("two NEW views after Charts; the record's verdict, meter, tiles, chart, periods and who moved it", async () => {
    mount();
    await screen.findAllByText("Aaa");
    const tr = await screen.findByRole("button", { name: /Track record/ });
    expect(views().map((b) => b.textContent)).toEqual(["Table", "List + chart", "Charts", "Track record ", "Changes "]);
    expect(tr.querySelector(".p1-root .p1-new")).toBeNull();   // task #660 (C10): its 14 days are over
    fireEvent.click(tr);
    const say = await sayP();
    expect(say.textContent).toBe("Since FinLit started saving this list on 11 Nov, holding its companies in equal amounts would have moved +16.0%, against +2.5% for the NIFTY 500: +13.5 pts over 4 sessions to 4 Dec. The rules changed once in that time, so read each period below on its own.");
    const r = root();
    expect(r.querySelector(".psx3-t, .psx3-tools")).toBeNull();      // the table and its toolbar step aside
    expect(within(r).getByText(/5 of about 60 sessions/).textContent).toBe("5 of about 60 sessions (3 months) for a fair read. Early days: one week can swing it.");
    expect([...r.querySelectorAll(".p1-kpi small")].map((x) => x.textContent)).toEqual(["List against NIFTY 500", "Sessions it did better", "Biggest dip from a high", "How much it changes"]);
    expect([...r.querySelectorAll(".p1-kpi b")].map((x) => x.textContent)).toEqual(["+13.5 pts", "3 of 4", "−1.3%", "1"]);      // task #660 (09-s27): a whole number
    expect(r.querySelector("svg[role=img]")!.getAttribute("aria-label")).toBe("Highest-rated large caps against the NIFTY 500 since 11 Nov");
    const rows = [...r.querySelectorAll(".p1-t tbody tr")].map((x) => x.textContent);
    expect(rows[0]).toContain("11 Nov to 16 Nov"); expect(rows[1]).toContain("not in yet"); expect(rows[1]).toContain("today's rules");
    expect(r.querySelector(".p1-t tbody tr:last-child")!.className).toBe("p1m-cur");
    expect(r.querySelector(".p1-how")!.textContent).toContain("The night of 12 Nov stored no list, so the 11 Nov list carries to 13 Nov.");
    expect(r.querySelector(".p1-how")!.textContent).toContain("NIFTY 500 stops at 4 Dec because FinLit does not have its 7 Dec close yet.");
    expect(r.textContent).toMatch(/hypothetical/i); expect(r.textContent).toContain("before costs and taxes"); expect(r.textContent).toContain("not annualised");
    // the gap view
    fireEvent.click(within(r).getByRole("button", { name: "The gap" }));
    expect(within(r).getByRole("button", { name: "The gap" }).getAttribute("aria-pressed")).toBe("true");
  });

  it("Top 10 only re-runs the record with the whole list as a gold line; One company tells its own story", async () => {
    mount();
    fireEvent.click(await screen.findByRole("button", { name: /Track record/ }));
    await sayP();
    fireEvent.click(screen.getByRole("button", { name: "Top 10 only" }));
    await vi.waitFor(() => expect(document.querySelector(".p1tr-say")!.textContent).toContain("holding only its top 10"));
    expect(document.querySelector(".p1tr-say")!.textContent).toContain("The whole list moved +16.0%.");
    expect(calls.some((c) => /\/record\?.*scope=top10/.test(c))).toBe(true);
    expect(document.querySelector(".p1m-lw")).toBeTruthy();
    fireEvent.click(screen.getByRole("button", { name: "One company" }));
    const card = (await screen.findByText(/AAA on this list/)).closest<HTMLElement>(".p1tr-stock")!;
    expect(card.querySelector(".p1tr-say")!.textContent).toBe("AAA (Aaa) has been on the list since the first saved list, 11 Nov, and has moved +21.0% since, against +2.5% for the NIFTY 500 (to 4 Dec): +18.5 pts.");
    expect([...card.querySelectorAll(".p1-kpi b")].map((x) => x.textContent)).toEqual(["+21.0%", "81.0 Strong", "Strong uptrend", "Never left"]);   // task #659 (N7): Prism to one decimal with its band
    expect(within(card).getByRole("link", { name: "Open the AAA report →" }).getAttribute("href")).toBe("/stocks/AAA");
    fireEvent.change(screen.getByRole("combobox", { name: "Company" }), { target: { value: "DDD" } });
    expect((await screen.findByText(/DDD on this list/)).closest(".p1tr-stock")!.querySelector(".p1ch-path")!.textContent).toContain("13 Nov joined");
  });

  it("a list without a top 10 hides that choice", async () => {
    mount("?preset=hm");
    fireEvent.click(await screen.findByRole("button", { name: /Track record/ }));
    await sayP();
    expect(screen.queryByRole("button", { name: "Top 10 only" })).toBeNull();
  });
});

describe("switch on: Changes", () => {
  it("since you last looked, the stats, why companies left (adding up to every leave), in and out, the timeline by week", async () => {
    mount();
    fireEvent.click(await screen.findByRole("button", { name: /Changes/ }));
    const last = (await screen.findByText(/Since you last looked/)).closest<HTMLElement>(".p1ch-last")!;
    expect(last.querySelector(".p1-cap")!.textContent).toBe("Since you last looked (5 Dec)");
    // task #659 (fault 48): the count, then two short lists under their headings (Joined, Left)
    expect(last.querySelector("p")!.textContent).toBe("0 joined, 1 left");
    expect(last.querySelector("section[aria-label='Left']")!.textContent).toBe("LeftCCC (Ccc Ltd), because its trend weakened. It was on the list from 4\u00a0Dec and moved +1.5% while on it.");
    expect(last.querySelector("section[aria-label='Joined']")).toBeNull();
    const r = root();
    expect([...r.querySelectorAll(".p1ch-stats b")].map((x) => x.textContent)).toEqual(["3", "3", "1", "1"]);      // task #660 (09-s27): changes per close as a whole number
    const why = [...r.querySelectorAll(".p1ch-why li b")].map((x) => Number(x.textContent));
    expect(why.reduce((a, b) => a + b, 0)).toBe(3);
    expect(r.querySelector(".p1ch-io")!.textContent).toContain("CCC in 1 · out 2");
    expect([...r.querySelectorAll(".p1ch-wk h4")].map((x) => x.textContent)).toEqual(["This week", "Week of 30 Nov"]);
    fireEvent.click(within(r).getByRole("button", { name: /Show 2 earlier weeks/ }));
    expect(r.textContent).toContain("First saved list"); expect(r.textContent).toContain("not saved");
    expect(r.textContent).toContain("No change after the 17 Nov close.");
    // filter, search, a company's path, a search with no match
    fireEvent.click(within(r).getByRole("button", { name: "Joined" }));
    expect(r.querySelectorAll(".p1ch-day li.p1m-out").length).toBe(0);
    fireEvent.change(within(r).getByRole("searchbox", { name: "Find a company" }), { target: { value: "ccc" } });
    expect(r.querySelector(".p1ch-co")!.textContent).toContain("Joined 1 time, left 2 times since 11 Nov. Not on the list today.");
    fireEvent.change(within(r).getByRole("searchbox", { name: "Find a company" }), { target: { value: "zzz" } });
    expect(within(r).getByRole("status").textContent).toContain("No joins or leaves for “zzz” since 11 Nov.");
  });

  it("?view=changes (the dashboard's followed lists, task #616 pack 12) opens the screen on Changes, with no click", async () => {
    mount("?preset=hr&view=changes");
    expect((await screen.findByText(/Since you last looked/)).textContent).toBe("Since you last looked (5 Dec)");
    expect((await screen.findByRole("button", { name: /Changes/ })).getAttribute("aria-pressed")).toBe("true");
    expect(screen.getByRole("button", { name: /Track record/ }).getAttribute("aria-pressed")).toBe("false");
  });

  it("a first visit shows the latest close; Tell me when this list changes turns on as one alert", async () => {
    prev = null;
    mount();
    fireEvent.click(await screen.findByRole("button", { name: /Changes/ }));
    expect((await screen.findByText(/The latest close/)).textContent).toBe("The latest close (7 Dec)");
    const bell = await screen.findByRole("button", { name: "Tell me when this list changes" });
    await vi.waitFor(() => expect((bell as HTMLButtonElement).disabled).toBe(false));
    fireEvent.click(bell);
    expect((await screen.findByText(/counts as one of your plan's alerts/)).textContent).toContain("(3 of 300 in use)");
    expect(calls.some((c) => /^PUT .*\/presets\/hr\/alert/.test(c))).toBe(true);
  });
});

describe("one line per group in the ready-made screens", () => {
  it("the Sectors intro moves into an (i), the market line joins it with no cut-off", async () => {
    mount("?preset=sl");
    const line = await vi.waitFor(() => { const x = document.querySelector<HTMLElement>('.p1-root[data-p1="track"] .p1-hint'); if (!x) throw new Error("no line"); return x; });
    expect(line.textContent).toContain("Broad market: weak · the typical NSE stock −5.9% over 3 months");
    expect(document.body.textContent).not.toContain("reads strong above");
    expect(document.querySelector(".rms-intro, .fl-mkt")).toBeNull();
    fireEvent.click(within(line).getByRole("button", { name: "About Sectors" }));
    expect(line.textContent).toContain("Lists that read each sector first.");
  });
});

describe("the pack's rules in the code", () => {
  const dir = resolve(__dirname);
  const files = readdirSync(dir).filter((f) => /\.(tsx|ts|css)$/.test(f) && !f.includes(".test."));
  it("only p1 classes, no font under 12px, no advice words in FinLit's voice, no downloads", () => {
    for (const f of files) {
      const src = readFileSync(resolve(dir, f), "utf8");
      for (const m of src.matchAll(/className="([^"]+)"/g)) for (const c of m[1].split(/\s+/)) expect(c, `${f}: ${c}`).toMatch(/^p1/);
      for (const m of src.matchAll(/font-?[sS]ize[=:]\s*\{?\s*(\d+(?:\.\d+)?)/g)) expect(Number(m[1]), f).toBeGreaterThanOrEqual(12);
      const words = src.replace(/\/\/.*$|\/\*[\s\S]*?\*\//gm, "").toLowerCase();
      for (const w of [" buy ", " sell ", " entry ", " breakout", " setup", "download"]) expect(words.includes(w), `${f}: ${w}`).toBe(false);
    }
    expect(readFileSync(resolve(dir, "track.css"), "utf8").split("\n").filter((l) => /^\s*\./.test(l)).every((l) => /^\s*\.p1/.test(l) || /^\s*\.p1-root/.test(l))).toBe(true);
  });
});

describe("task #660 (09-s27): changes per close", () => {
  it("a whole number; a rate under one half reads 'under 1', never 0", () => {
    expect([perClose(179.8), perClose(1.2), perClose(0.3), perClose(0), perClose(null)]).toEqual(["180", "1", "under 1", "0", "—"]);
  });
});
