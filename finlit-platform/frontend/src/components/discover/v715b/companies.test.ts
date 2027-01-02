// Task #715 part B: All companies' rules (04 §3, §5, §6): sorting (D13, missing last, trend ranks), filters and counts that add up, column widths,
// Gold → Free, the address.
import { describe, expect, it } from "vitest";
import {
  COLS, COMPANY_W, GOLD_COLS, VIEWS, anySet, clearGold, colWidths, defaultCols, facet, filterRows, firstDir, fresh, groupSpans, joinRows, moreCount,
  readAddress, reset, sortOptions, sortRows, viewCounts, visibleCols, type Board, type CRow, type FState, type UniRow,
} from "./companies";

const TH = [
  { name: "AI & GenAI", label: "AI & GenAI", slug: "ai-and-genai", broad: false, n: 3, verify: ["Check AI revenue.", "Check customers.", "Check units.", "x"] },
  { name: "Financial Services & Trading", label: "Financial Services & Trading", slug: "financial-services-and-trading", broad: false, n: 2, verify: [] },
  { name: "Corporate Catalysts & Growth Signals", label: "Corporate developments", slug: "corporate-catalysts-and-growth-signals", broad: true, n: 1, verify: [] },
];
const row = (s: string, n: string, th: string, o: Partial<Board["rows"][0]> = {}): Board["rows"][0] =>
  ({ s, n, th, sec: [], st: "Operating", tone: 0.3, fc: 3, ev: {}, mac: "Industrials", sc: "Capital Goods", ind: "Industrial Products", dd: "2026-11-14", pg: 21, grp: "ind-products", ...o });
const board: Board = { updated: "2026-12-13", companies: 6, themes: TH, rows: [
  row("ABDL", "Allied Blenders & Distillers Ltd", "Financial Services & Trading", { ev: { order: 2 }, mac: "FMCG", sc: "Fast Moving Consumer Goods", ind: "Beverages", grp: "bev" }),
  row("ABFRL", "Aditya Birla Fashion and Retail Ltd", "Financial Services & Trading", { ev: { management: 1, rating: 1, legal: 1 }, mac: "Consumer Discretionary", sc: "Consumer Services", ind: "Retailing", grp: "ret" }),
  row("ZEN", "Zen Technologies Ltd", "AI & GenAI", { ev: { capacity: 1 }, st: "Planned" }),
  row("ACE", "AceVector Ltd", "AI & GenAI", { mac: "Consumer Discretionary", sc: "Consumer Services", ind: "Retailing", grp: "ret" }),
  row("BIG", "Big Co Ltd", "AI & GenAI", { ev: { order: 1, capacity: 1, fundraise: 2 } }),
  row("CORP", "Corp Co Ltd", "Corporate Catalysts & Growth Signals", { mac: "Industrials", sc: "Capital Goods", ind: "Electrical Equipment", grp: "elec" }),
] };
const uni: UniRow[] = [
  { symbol: "ABDL", market_cap: 12000, ret_3m: 5.2, return_1y: 40, pct_from_high: 8, prism_final: 72.4, prism_label: "HEALTHY", prism_lt: "Uptrend", prism_st: "sideways" },
  { symbol: "ABFRL", market_cap: 30000, ret_3m: -3, return_1y: -12, pct_from_high: 30, prism_final: 41, prism_label: "Weak", prism_lt: "Downtrend", prism_st: "Downtrend" },
  { symbol: "ZEN", market_cap: 90000, ret_3m: 12, return_1y: 80, pct_from_high: 0.01, prism_final: 88, prism_label: "Strong", prism_lt: "Strong uptrend", prism_st: "Uptrend" },
  { symbol: "ACE", market_cap: 1022, ret_3m: null, return_1y: null, pct_from_high: 43.6, prism_final: null, prism_label: null, prism_lt: null, prism_st: null },
  { symbol: "BIG", market_cap: 200000, ret_3m: -18.3, return_1y: 13.6, pct_from_high: 23.7, prism_final: 49, prism_label: "Average", prism_lt: "Sideways", prism_st: "Strong downtrend" },
];
const lead = { ABDL: { available: true, label: "leader", rank: 5, ranked: 21 }, ZEN: { available: true, label: "leader", rank: 1, ranked: 9 }, BIG: { available: true, label: "laggard", rank: 9, ranked: 9 },
  ACE: { available: false, text: "Not compared" } };
const rows: CRow[] = joinRows(board, uni, [{ slug: "ret", corner: "ahead_gaining" }, { slug: "ind-products", corner: "behind_slipping" }], [{ slug: "ret", state: "Rising together" }], lead);
const G = { gold: true, mine: new Set(["ZEN", "ACE"]) }, F = { gold: false, mine: new Set<string>() };
const syms = (r: CRow[]) => r.map((x) => x.s);
const st = (p: Partial<FState>): FState => ({ ...fresh(), ...p });

describe("joinRows", () => {
  it("joins the readings and keeps a missing one null", () => {
    const by = new Map(rows.map((r) => [r.s, r]));
    expect(by.get("ABDL")!.n).toBe("Allied Blenders & Distillers");
    expect(by.get("ABDL")!.pl).toBe("Healthy");
    expect(by.get("ABDL")!.strd).toBe("Sideways");
    expect(by.get("ABDL")!.sz).toBe("small");
    expect(by.get("ZEN")!.sz).toBe("large");
    expect(by.get("ACE")!.r3m).toBeNull();
    expect(by.get("ACE")!.sz).toBe("micro");
    expect(by.get("CORP")!.mc).toBeNull();
    expect(by.get("CORP")!.sz).toBeNull();
    expect(by.get("CORP")!.thl).toBe("Corporate developments");
    expect(by.get("ABFRL")!.cc).toBe("ahead_gaining");
    expect(by.get("ABFRL")!.pulse).toBe("Rising together");
    expect(by.get("ABDL")!.lead).toBe("leader");
    expect(by.get("ABDL")!.rank).toBe(5);
    expect(by.get("BIG")!.nev).toBe(4);
  });
});

describe("sorting (04 §5)", () => {
  it("Company A–Z sorts by the name shown, not the symbol (D13)", () => {
    const s = syms(sortRows(rows, "co", 1));
    expect(s.indexOf("ABFRL")).toBeLessThan(s.indexOf("ABDL"));      // Aditya Birla … before Allied Blenders …, though ABDL < ABFRL
    expect(s).toEqual(["ACE", "ABFRL", "ABDL", "BIG", "CORP", "ZEN"]);
    expect(syms(sortRows(rows, "co", -1))[0]).toBe("ZEN");
  });
  it("missing values are always last, in either direction", () => {
    expect(syms(sortRows(rows, "r3m", -1)).slice(-2).sort()).toEqual(["ACE", "CORP"]);
    expect(syms(sortRows(rows, "r3m", 1)).slice(-2).sort()).toEqual(["ACE", "CORP"]);
    expect(syms(sortRows(rows, "r3m", -1)).slice(0, 4)).toEqual(["ZEN", "ABDL", "ABFRL", "BIG"]);
    expect(syms(sortRows(rows, "mc", -1)).slice(0, 2)).toEqual(["BIG", "ZEN"]);
    expect(syms(sortRows(rows, "mc", 1)).at(-1)).toBe("CORP");
  });
  it("trends sort by rank: Strong uptrend 5 … Strong downtrend 1, Not rated last", () => {
    expect(syms(sortRows(rows, "lt", -1))).toEqual(["ZEN", "ABDL", "BIG", "ABFRL", "ACE", "CORP"]);
    expect(syms(sortRows(rows, "st", -1)).slice(0, 4)).toEqual(["ZEN", "ABDL", "ABFRL", "BIG"]);
    expect(syms(sortRows(rows, "lt", 1)).slice(-2)).toEqual(["ACE", "CORP"]);
  });
  it("first clicks: numbers high first, Below 52-wk high low first, names A–Z; nearest the high first", () => {
    expect(firstDir("r3m")).toBe(-1); expect(firstDir("hi")).toBe(1); expect(firstDir("co")).toBe(1); expect(firstDir("th")).toBe(1); expect(firstDir("cls")).toBe(1);
    expect(syms(sortRows(rows, "hi", 1))[0]).toBe("ZEN");
    expect(syms(sortRows(rows, "ev", -1))[0]).toBe("BIG");
  });
  it("the Sort drop-down: live's options, the Gold ones only for Gold, and the current sort always listed", () => {
    const free = sortOptions(false, "co", 1).map((o) => o.l);
    expect(free).toEqual(["Most filings, 90 days", "3-month move", "1-year move", "Nearest its 52-week high", "Largest company", "Company A–Z"]);
    expect(sortOptions(true, "co", 1).map((o) => o.l)).toEqual(["Prism Fundamental", "Most filings, 90 days", "Short-term trend", "Long-term trend", "3-month move", "1-year move",
      "Nearest its 52-week high", "Largest company", "Company A–Z"]);
    const rev = sortOptions(false, "co", -1);
    expect(rev.at(-1)).toEqual({ v: "co:-1", l: "Company Z–A" });
    expect(sortOptions(false, "r3m", 1).at(-1)!.l).toBe("3-month move, lowest first");
  });
});

describe("filters, views and counts (04 §6)", () => {
  it("every filter with AND", () => {
    expect(syms(filterRows(rows, st({ q: "aditya" }), F))).toEqual(["ABFRL"]);
    expect(syms(filterRows(rows, st({ q: "zen" }), F))).toEqual(["ZEN"]);
    expect(syms(filterRows(rows, st({ th: "AI & GenAI", stage: "Operating" }), F)).sort()).toEqual(["ACE", "BIG"]);
    expect(syms(filterRows(rows, st({ mac: "Consumer Discretionary", ind: "Retailing" }), F)).sort()).toEqual(["ABFRL", "ACE"]);
    expect(syms(filterRows(rows, st({ sct: "Capital Goods" }), F)).sort()).toEqual(["BIG", "CORP", "ZEN"]);
    expect(syms(filterRows(rows, st({ size: "large" }), F)).sort()).toEqual(["BIG", "ZEN"]);
    expect(syms(filterRows(rows, st({ ev: "order" }), F)).sort()).toEqual(["ABDL", "BIG"]);
    expect(syms(filterRows(rows, st({ cc: "ahead_gaining" }), F)).sort()).toEqual(["ABFRL", "ACE"]);
    expect(syms(filterRows(rows, st({ mine: true }), G)).sort()).toEqual(["ACE", "ZEN"]);
    expect(syms(filterRows(rows, st({ lt: "Uptrend" }), G))).toEqual(["ABDL"]);
    expect(syms(filterRows(rows, st({ pr: "Strong" }), G))).toEqual(["ZEN"]);
  });
  it("the ready-made views", () => {
    expect(syms(filterRows(rows, st({ views: ["order"] }), F)).sort()).toEqual(["ABDL", "BIG", "ZEN"]);
    expect(syms(filterRows(rows, st({ views: ["lead"] }), F)).sort()).toEqual(["ABDL", "ZEN"]);
    expect(syms(filterRows(rows, st({ views: ["high"] }), F)).sort()).toEqual(["ABDL", "ZEN"]);
    expect(syms(filterRows(rows, st({ views: ["ahead"] }), F)).sort()).toEqual(["ABFRL", "ACE"]);
    expect(syms(filterRows(rows, st({ views: ["up"] }), G)).sort()).toEqual(["ABDL", "ZEN"]);
    expect(syms(filterRows(rows, st({ views: ["prism"] }), G)).sort()).toEqual(["ABDL", "ZEN"]);
    expect(syms(filterRows(rows, st({ views: ["order", "lead"] }), F)).sort()).toEqual(["ABDL", "ZEN"]);
  });
  it("each view's number is the list it would leave, given every other filter and view", () => {
    const f = st({ views: ["lead"] });
    const n = viewCounts(rows, f, G);
    for (const v of VIEWS) {
      const views = f.views.includes(v.k) ? f.views : [...f.views, v.k];
      expect(n[v.k], v.k).toBe(filterRows(rows, { ...f, views }, G).length);
    }
    expect(n.order).toBe(2); expect(n.lead).toBe(2); expect(n.high).toBe(2); expect(n.ahead).toBe(0); expect(n.up).toBe(2);
    const free = viewCounts(rows, fresh(), F);
    expect(free.up).toBeNull(); expect(free.prism).toBeNull(); expect(free.order).toBe(3);
  });
  it("size, industry and Rotation box counts add up to the list (companies with no market value have no size)", () => {
    const f = st({ th: "AI & GenAI" });
    const total = filterRows(rows, f, F).length;
    const sizes = facet(rows, f, F, "size", (r) => r.sz);
    const sum = [...sizes.values()].reduce((a, b) => a + b, 0);
    expect(sum).toBe(total - filterRows(rows, f, F).filter((r) => r.sz == null).length);
    const inds = facet(rows, f, F, "ind", (r) => r.ind);
    expect([...inds.values()].reduce((a, b) => a + b, 0)).toBe(total);
    // a chosen size does not hide the other sizes' counts
    const withSize = facet(rows, { ...f, size: "large" }, F, "size", (r) => r.sz);
    expect(withSize).toEqual(sizes);
    const all = facet(rows, fresh(), F, "size", (r) => r.sz);
    expect(Object.fromEntries(all)).toEqual({ small: 1, mid: 1, large: 2, micro: 1 });
  });
  it("the More filters badge, Reset and anything set", () => {
    expect(moreCount(st({ ev: "order", lt: "Uptrend", pr: "Strong", cc: "ahead_gaining", mine: true }), true)).toBe(5);
    expect(moreCount(st({ ev: "order", lt: "Uptrend" }), false)).toBe(1);
    const f = st({ q: "x", sct: "Capital Goods", views: ["lead"], sort: "r3m", dir: -1, per: 50, page: 3 });
    expect(anySet(f)).toBe(true);
    const r = reset(f);
    expect(anySet(r)).toBe(false);
    expect([r.sort, r.dir, r.per, r.page]).toEqual(["r3m", -1, 50, 0]);
  });
});

describe("Gold → Free (04 §6)", () => {
  it("takes off every Gold-only filter, view and sort", () => {
    const g = st({ lt: "Uptrend", pr: "Strong", views: ["up", "prism", "lead"], sort: "pr", dir: -1, page: 4, th: "AI & GenAI" });
    const f = clearGold(g);
    expect(f.lt).toBe(""); expect(f.pr).toBe(""); expect(f.views).toEqual(["lead"]);
    expect(f.sort).toBe("co"); expect(f.dir).toBe(1); expect(f.page).toBe(0); expect(f.th).toBe("AI & GenAI");
    for (const s of ["st", "lt"] as const) expect(clearGold(st({ sort: s, dir: -1 })).sort).toBe("co");
    expect(clearGold(st({ sort: "r3m", dir: -1 }))).toMatchObject({ sort: "r3m", dir: -1 });
    // and a Free list never filters on a leftover Gold choice
    expect(filterRows(rows, st({ lt: "Uptrend", views: ["up"] }), F).length).toBe(rows.length);
  });
});

describe("columns (04 §3)", () => {
  it("widths are the weights' shares of the visible columns, adding up to 100", () => {
    const all = visibleCols(new Set(COLS.map((c) => c.k)), true);
    const w = colWidths(all);
    const sum = Object.values(w).reduce((a, b) => a + b, 0);
    expect(sum).toBeCloseTo(100, 6);
    const tot = COMPANY_W + COLS.reduce((a, c) => a + c.w, 0);
    expect(w.co).toBeCloseTo((15 * 100) / tot, 6);
    expect(w.st).toBeCloseTo((8.5 * 100) / tot, 6);
  });
  it("Free hides the 3 Gold columns and the widths share out again", () => {
    const vis = visibleCols(defaultCols(false), false);
    expect(vis).toEqual(["cls", "th", "ev", "r3m", "r1y", "hi", "mc"]);
    for (const k of GOLD_COLS) expect(vis).not.toContain(k);
    const w = colWidths(vis), tot = 15 + 11 + 13 + 10 + 6 + 6 + 8 + 8;
    expect(w.co).toBeCloseTo(1500 / tot, 6);
    expect(Object.values(w).reduce((a, b) => a + b, 0)).toBeCloseTo(100, 6);
  });
  it("Rotation · Pulse is off by default while there is no reading; group headings span their columns", () => {
    expect(defaultCols(false).has("cn")).toBe(false);
    expect(defaultCols(true).has("cn")).toBe(true);
    const vis = visibleCols(new Set(["cls", "th", "ev", "pr", "st", "lt", "r1y", "cn"]), true);
    expect(groupSpans(vis).map((g) => [g.g, g.span])).toEqual([["pl", 2], ["fi", 1], ["rd", 3], ["px", 1], ["in", 1]]);
  });
});

describe("the address", () => {
  const names = { themes: TH, macros: ["Industrials", "FMCG"], sectors: ["Capital Goods", "Consumer Services"], industries: ["Retailing", "Beverages"] };
  it("reads ?q= ?open= ?theme= (name, label or slug) and ?sector= (name or slug)", () => {
    const a = readAddress("?q=Zen&open=zen&theme=corporate-catalysts-and-growth-signals&sector=capital-goods", names);
    expect(a.f.q).toBe("Zen"); expect(a.open).toBe("ZEN"); expect(a.f.th).toBe("Corporate Catalysts & Growth Signals"); expect(a.f.sct).toBe("Capital Goods");
    expect(readAddress("?theme=Corporate%20developments", names).f.th).toBe("Corporate Catalysts & Growth Signals");
    expect(readAddress("?theme=AI%20%26%20GenAI&sector=Consumer%20Services", names).f).toMatchObject({ th: "AI & GenAI", sct: "Consumer Services" });
    expect(readAddress("?theme=nothing&sector=nowhere", names).f).toMatchObject({ th: "", sct: "" });
    expect(readAddress("?macro=industrials&size=mid&event=order&mine=1", names).f).toMatchObject({ mac: "Industrials", size: "mid", ev: "order", mine: true });
  });
});

describe("column widths on a narrow table", () => {
  it("raises a figure's column to its floor and still adds up to 100%", async () => {
    const { MIN_PX } = await import("./companies");
    const all = [...defaultCols(true)];
    const w = colWidths(all, 850);
    const sum = Object.values(w).reduce((a, b) => a + b, 0);
    expect(Math.abs(sum - 100)).toBeLessThan(1e-6);
    for (const k of ["r3m", "r1y", "pr"] as const) expect((w[k] * 850) / 100).toBeGreaterThanOrEqual(MIN_PX[k]! - 1e-6);
    // a wide table keeps the pack's weights
    expect(colWidths(all, 1400)).toEqual(colWidths(all));
  });
});
