// Task #715 (Discover developer pack, 13 Dec 2026): the page's figures and formats (04 §1.2, §2) and the i texts (02), from the pure modules.
import { describe, expect, it } from "vitest";
import type { Board, BoardTheme, DRow } from "../../../discovery/model";
import {
  BEST_MIN, DASH, MINUS, NSE, broadSet, companiesLink, contrastDark, contrastWhite, countBy, crore, dLong, dShort, coName, eventFigures, filterThemes, heat, inGroup,
  indSub, industryFigures, jump, macroFigures, mapCell, pct, sectorFigures, sectorThemeMap, sign, sortLevel, sortThemes, spreadHead, squarify, stageCounts, stripFigures,
  themeFigures, topicSlug, yourNames, type RGB,
} from "./figures";
import { BEFORE_YOU_ACT, FAQ_715, FOOTER, TIP_CTX_DEFAULT, TIP_KEYS, tipText } from "./tips";

let seq = 0;
const row = (p: Partial<DRow>): DRow => ({
  s: "S" + ++seq, n: "Co " + seq + " Ltd", th: "Defence & Aerospace", sec: [], st: "Operating", tone: 0, fc: 0, ev: {}, mac: "Industrials", sc: "Capital Goods", ind: "Aerospace & Defense",
  dd: "2026-11-05", pg: 30, grp: null, pr: null, pl: null, lt: null, st2: null, r1m: null, r3m: null, r1y: null, hi: null, mc: null, pe: null, roce: null, cc: null, cn: null, rk: null,
  of: null, pulse: null, grpName: null, lead: null, ll: null, sz: null, wk: null, pcode: null, sct: "Capital Goods", ...p,
} as DRow);
const theme = (name: string, p: Partial<BoardTheme> = {}): BoardTheme => ({ name, label: name, short: name, broad: false, n: 0, also: 0, news: { filings: 0, positive: 0, negative: 0 },
  verify: [], merged: [], ...p } as BoardTheme);

describe("04 §2 formats", () => {
  it("Indian grouping, U+2212 for a minus, one decimal with its sign, zero without a sign, the dash for a missing value", () => {
    expect(inGroup(135101)).toBe("1,35,101");
    expect(inGroup(1234567)).toBe("12,34,567");
    expect(inGroup(999)).toBe("999");
    expect(inGroup(-4200)).toBe(MINUS + "4,200");
    expect(MINUS).toBe("−");
    expect(pct(12.34)).toBe("+12.3%");
    expect(pct(-3.21)).toBe("−3.2%");
    expect(pct(0)).toBe("0.0%");
    expect(pct(-0.01)).toBe("0.0%");
    expect(pct(1234)).toBe(">+999%");
    expect(pct(null)).toBe(DASH);
    expect(pct(undefined)).toBe("—");
    expect(pct(NaN)).toBe("—");
    expect([sign(2), sign(-1), sign(0), sign(null)]).toEqual(["up", "dn", "mut", "mut"]);
    expect(crore(155954)).toBe("₹1,55,954 Cr");
    expect(crore(null)).toBe("—");
  });
  it("dates, names and slugs", () => {
    expect(dShort("2026-11-13")).toBe("13 Nov");
    expect(dLong("2026-11-14T02:00:00")).toBe("14 Nov 2026");
    expect(dShort(null)).toBe("");
    expect(coName("Bharat Electronics Ltd")).toBe("Bharat Electronics");
    expect(coName("Larsen & Toubro Limited")).toBe("Larsen & Toubro");
    expect(topicSlug("Demand & Outlook")).toBe("demand-and-outlook");
  });
});

describe("theme figures and the strip (01 §2, §6; 04 §4)", () => {
  const big = Array.from({ length: 12 }, (_, i) => row({ th: "Defence & Aerospace", r3m: i - 2, r1y: 10 + i, lt: i < 6 ? "Uptrend" : "Downtrend", st: i < 3 ? "Planned" : "Operating" }));
  const lone = [row({ th: "Space Tech", r1y: 400, r3m: 50 })];   // one company alone: never the best 1-year median
  const broadRows = Array.from({ length: 20 }, () => row({ th: "Capacity Expansion", r1y: 5 }));
  const board = { companies: 33, read: 40, themes: [theme("Defence & Aerospace", { news: { filings: 9, positive: 1, negative: 0 } }), theme("Space Tech", { news: { filings: 2, positive: 0, negative: 0 } }),
    theme("Capacity Expansion", { broad: true, label: "Industrial manufacturing & capex", news: { filings: 99, positive: 0, negative: 0 } }), theme("Empty Theme")] };
  const figs = themeFigures(board, [...big, ...lone, ...broadRows]);
  it("only themes with a company; full names; medians; the uptrend share", () => {
    expect(figs.map((t) => t.name)).toEqual(["Defence & Aerospace", "Space Tech", "Capacity Expansion"]);
    expect(figs[2].label).toBe("Industrial manufacturing & capex");
    const d = figs[0];
    expect(d.n).toBe(12);
    expect(d.m3).toBe(3.5);
    expect(d.m1y).toBe(15.5);
    expect(d.upN).toBe(6);
    expect(d.up).toBe(50);
    expect(d.stages).toEqual([9, 0, 3, 0, 0]);
    expect(figs[1].up).toBeNull();                     // no trend reading (Free): never "0%"
    expect(stageCounts([{ st: "Weird" }])).toEqual([0, 0, 0, 0, 1]);
  });
  it("biggest theme and most filings leave out the broad groups; the best 1-year median needs 10 or more companies", () => {
    const s = stripFigures(board, figs);
    expect(BEST_MIN).toBe(10);
    expect(s.placed).toBe(33);
    expect(s.themes).toBe(3);
    expect(s.specific).toBe(2);
    expect(s.broad).toBe(1);
    expect(s.biggest?.name).toBe("Defence & Aerospace");   // the broad group has 20, but it is a group
    expect(s.most?.name).toBe("Defence & Aerospace");      // the broad group's 99 filings do not count
    expect(s.best?.name).toBe("Defence & Aerospace");      // Space Tech's +400% is one company
    const none = stripFigures(board, figs.filter((t) => t.name !== "Defence & Aerospace"));
    expect(none.best).toBeNull();
  });
  it("sorting: high to low, a missing figure last, ties to more companies; filters", () => {
    expect(sortThemes(figs, "n").map((t) => t.name)).toEqual(["Capacity Expansion", "Defence & Aerospace", "Space Tech"]);
    expect(sortThemes(figs, "m1y").map((t) => t.name)).toEqual(["Space Tech", "Defence & Aerospace", "Capacity Expansion"]);
    expect(sortThemes(figs, "up").map((t) => t.name)).toEqual(["Defence & Aerospace", "Capacity Expansion", "Space Tech"]);  // nulls last, ties by n
    expect(sortThemes(figs, "m3")[2].name).toBe("Capacity Expansion");   // no 3M figure: last
    expect(filterThemes(figs, { per: "m3", move: "up" }).map((t) => t.name)).toEqual(["Defence & Aerospace", "Space Tech"]);
    expect(filterThemes(figs, { per: "m3", move: "dn" })).toEqual([]);
    expect(filterThemes(figs, { per: "m1y", q: "capex" }).map((t) => t.name)).toEqual(["Capacity Expansion"]);
    expect(filterThemes(figs, { per: "m1y", only: new Set([lone[0].s]) }).map((t) => t.name)).toEqual(["Space Tech"]);
  });
});

describe("theme spread and the three sector levels (01 §6.4, §8; 04 §1.2)", () => {
  const rows = [
    row({ th: "A", mac: "Industrials", sct: "Capital Goods", ind: "Aerospace & Defense", r3m: 4, cc: "ahead_gaining", cn: "Ahead and gaining" }),
    row({ th: "A", mac: "Industrials", sct: "Capital Goods", ind: "Electrical Equipment", r3m: -2 }),
    row({ th: "B", mac: "Industrials", sct: "Construction", ind: "Construction", r3m: 6 }),
    row({ th: "G", mac: "Industrials", sct: "Construction", ind: "Construction" }),
    row({ th: "G", mac: "Industrials", sct: "Construction", ind: "Construction" }),
    row({ th: "B", mac: "Power", sct: "Power", ind: "Power", r3m: 1, lt: "Strong uptrend" }),
  ];
  const figs = themeFigures({ themes: [theme("A"), theme("B"), theme("G", { broad: true })] }, rows);
  const broad = broadSet(figs);
  it("count by level, most first, and the head line with NSE's counts", () => {
    expect(countBy(rows, "ind")).toEqual({ n: 4, l: [["Construction", 3], ["Aerospace & Defense", 1], ["Electrical Equipment", 1], ["Power", 1]] });
    expect(countBy(rows, "mac").l[0]).toEqual(["Industrials", 5]);
    expect(spreadHead(37, "ind")).toBe("37 of NSE’s 59 industries");
    expect(spreadHead(9, "mac")).toBe("9 of NSE’s 12 macro sectors");
    expect(NSE).toEqual({ macros: 12, sectors: 22, industries: 59 });
  });
  it("macro, sector and industry figures: the largest specific theme leaves out the broad groups; readings come along", () => {
    const m = macroFigures(rows, broad);
    expect(m.map((x) => [x.name, x.n])).toEqual([["Industrials", 5], ["Power", 1]]);
    expect(m[0].themes[0]).toEqual(["A", 2]);
    expect(m[0].sectors).toEqual([["Construction", 3], ["Capital Goods", 2]]);
    const s = sectorFigures(rows, broad);
    const con = s.find((x) => x.name === "Construction")!;
    expect(con.mac).toBe("Industrials");
    expect(con.themes[0]).toEqual(["G", 2]);
    expect(con.spec).toEqual(["B", 1]);                  // G is a broad group
    const ind = industryFigures(rows, broad);
    expect(ind.find((x) => x.name === "Aerospace & Defense")!.reading).toEqual({ cc: "ahead_gaining", cn: "Ahead and gaining", pulse: null, pcode: null });
    expect(ind.find((x) => x.name === "Power")!.up).toBe(100);
    expect(indSub({ name: "Power", sct: "Power", mac: "Power" })).toBe("Power");
    expect(indSub({ name: "Construction", sct: "Construction", mac: "Industrials" })).toBe("Industrials");
    expect(indSub({ name: "Aerospace & Defense", sct: "Capital Goods", mac: "Industrials" })).toBe("Capital Goods · Industrials");
  });
  it("sorting levels: grouped by macro sector order, or by a figure with missing ones last", () => {
    const s = sectorFigures(rows, broad);
    expect(sortLevel(s, "grp", ["Power", "Industrials"]).map((x) => x.name)).toEqual(["Power", "Construction", "Capital Goods"]);
    expect(sortLevel(s, "m3").map((x) => x.name)).toEqual(["Construction", "Capital Goods", "Power"]);   // a tie at +1.0%: more companies first
    expect(sortLevel(s, "up").map((x) => x.name)).toEqual(["Power", "Construction", "Capital Goods"]);
  });
  it("the sector × theme map: top themes, Other themes, the broad groups; each row adds up to All", () => {
    const m = sectorThemeMap(rows, figs, macroFigures(rows, broad));
    expect(m.cols.map((c) => c.label)).toEqual(["A", "B", "Other themes", "G"]);
    for (const r of m.rows) expect(r.cells.reduce((a, b) => a + b, 0)).toBe(r.all);
    expect(m.rows[0]).toEqual({ mac: "Industrials", all: 5, cells: [2, 1, 0, 2] });
  });
});

describe("What changed, your names, the jump search and the links", () => {
  it("event groups: companies with a filing of the kind, the latest three, three names", () => {
    const rows = [row({ ev: { order: 2 }, r3m: 3 }), row({ ev: { order: 1 }, r3m: 5 }), row({ ev: {} })];
    const f = (i: number) => ({ s: "X", n: `Name ${i} Ltd`, d: "2026-11-1" + i, e: "order", el: "Order", t: "t", l: null });
    const ev = eventFigures({ efil: { order: [1, 2, 3, 4].map(f) } } as Pick<Board, "efil">, rows);
    const o = ev.find((e) => e.k === "order")!;
    expect(o.n).toBe(2);
    expect(o.m3).toBe(4);
    expect(o.latest).toHaveLength(3);
    expect(o.names).toEqual(["Name 1", "Name 2", "Name 3"]);
    expect(ev).toHaveLength(8);
  });
  it("your names: placed, themes, boxes most names first, not placed by name", () => {
    const by = new Map([["A1", { s: "A1", n: "Alpha Ltd", th: "T1" }], ["B1", { s: "B1", n: "Beta Ltd", th: "T1" }], ["C1", { s: "C1", n: "Gamma Ltd", th: "T2" }]]);
    const y = yourNames(["A1", "B1", "C1", "Z9", "A1"], by, (t) => "Label " + t, () => "Zeta Limited");
    expect([y.total, y.placed, y.themes]).toEqual([4, 3, 2]);
    expect(y.boxes[0]).toEqual({ theme: "T1", label: "Label T1", names: [{ s: "A1", n: "Alpha", f: "Alpha Ltd" }, { s: "B1", n: "Beta", f: "Beta Ltd" }] });
    expect(y.notPlaced).toEqual(["Zeta"]);
  });
  it("jump: up to 3 themes and 5 companies, the ones that start with the words first", () => {
    const figs = [{ name: "a", label: "Defence & Aerospace", n: 5 }, { name: "b", label: "Space Tech", n: 2 }];
    const rows = Array.from({ length: 7 }, (_, i) => ({ s: "SP" + i, n: `Spaceco ${i} Ltd`, th: "b" }));
    const j = jump("spa", figs, [{ s: "AEROSPA", n: "Aero Ltd", th: "a" }, ...rows], (t) => t.toUpperCase());
    expect(j.themes.map((t) => t.kind === "theme" && t.label)).toEqual(["Space Tech", "Defence & Aerospace"]);
    expect(j.cos).toHaveLength(5);
    expect(j.cos[0]).toEqual({ kind: "co", s: "SP0", n: "Spaceco 0", full: "Spaceco 0 Ltd", theme: "B" });
    expect(jump("spaceco 0 ltd", figs, rows, String).cos.map((c) => c.kind === "co" && c.s)).toEqual(["SP0"]);   // the search finds the full registered name
    expect(jump("  ", figs, rows, String)).toEqual({ themes: [], cos: [] });
  });
  it("links into All companies", () => {
    expect(companiesLink({ open: "BEL" })).toBe("/discover/companies?q=BEL&open=BEL");
    expect(companiesLink({ sector: "Capital Goods" })).toBe("/discover/companies?sector=Capital+Goods");
    expect(companiesLink({ theme: "Defence & Aerospace" })).toBe("/discover/companies?theme=Defence+%26+Aerospace");
    expect(companiesLink({})).toBe("/discover/companies");
  });
});

describe("map colours (03 §5): text colour by contrast, at least 4.5:1", () => {
  const rgb = (h: string): RGB => [1, 3, 5].map((i) => parseInt(h.slice(i, i + 2), 16)) as RGB;
  it("every theme-map step reads at 4.5:1 with its chosen ink; the missing figure has no colour", () => {
    for (let v = -60; v <= 60; v += 1.5) {
      const h = heat(v)!;
      const c = rgb(h.bg);
      expect(h.white ? contrastWhite(c) : contrastDark(c), `at ${v}`).toBeGreaterThanOrEqual(4.5);
    }
    expect(heat(null)).toBeNull();
    expect(heat(25)!.bg).not.toBe(heat(-25)!.bg);
    expect(heat(0.5)!.white).toBe(false);
  });
  it("every sector-map cell reads at 4.5:1, light and dark", () => {
    for (const dark of [false, true]) for (let a = 0; a <= 1; a += 0.05) {
      const h = mapCell(a, dark), c = rgb(h.bg);
      expect(h.white ? contrastWhite(c) : contrastDark(c)).toBeGreaterThanOrEqual(4.5);
    }
  });
  it("the treemap fills its box with every tile", () => {
    const t = squarify([{ it: "a", v: 6 }, { it: "b", v: 3 }, { it: "c", v: 1 }], 0, 0, 100, 50);
    expect(t).toHaveLength(3);
    expect(Math.round(t.reduce((a, x) => a + x.w * x.h, 0))).toBe(5000);
    for (const x of t) { expect(x.x + x.w).toBeLessThanOrEqual(100.001); expect(x.y + x.h).toBeLessThanOrEqual(50.001); }
  });
});

describe("02: the i texts, word for word", () => {
  it("every key has a heading and a text; no advice words", () => {
    expect(TIP_KEYS).toHaveLength(36);
    for (const k of TIP_KEYS) {
      const [h, t] = tipText(k);
      expect(h.length).toBeGreaterThan(2);
      expect(t.length).toBeGreaterThan(20);
      expect(t).not.toMatch(/\b(buy|sell|accumulate|multibagger|top pick)\b/i);
    }
  });
  it("the counts come from the data, the words around them stay", () => {
    expect(tipText("themes", { ...TIP_CTX_DEFAULT, specific: 31, broad: 2 })[1]).toBe("31 themes from the companies’ own investor presentations, then 2 broad groups. A company sits in the theme its newest presentation talks about most; the other themes it names count as “also mention it”.");
    expect(tipText("nse", { ...TIP_CTX_DEFAULT, industries: 57 })[1]).toContain("Discover’s companies sit in 57 of the 59 industries.");
    expect(tipText("rotc", { ...TIP_CTX_DEFAULT, reading: false })[1]).toContain("This week there is no reading, so it shows “No reading”.");
    expect(tipText("rotc", { ...TIP_CTX_DEFAULT, reading: true })[1]).not.toContain("No reading");
    expect(tipText("best")).toEqual(["Best 1-year median", "The theme with the highest 1-year median among themes with 10 or more companies, so one stock alone cannot top the list."]);
    expect(tipText("most")[1]).toContain("Broad groups are left out.");
    expect(tipText("placed")[0]).toBe("Companies placed");
  });
  it("the 7 questions, the caution box and the footer", () => {
    expect(FAQ_715).toHaveLength(7);
    expect(FAQ_715[6]).toEqual({ q: "Does Discover tell me what to invest in?", a: "No. It shows what companies say about themselves and their financial health from filings and prices. Information only, not investment advice." });
    expect(BEFORE_YOU_ACT).toMatch(/^A keyword mention alone does not prove real business/);
    expect(FOOTER).toBe("Information only, not investment advice.");
  });
});
