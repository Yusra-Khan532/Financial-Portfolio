// Phase 2 pack 02 (task #632): the pure helpers of Company size and My stocks on the Sector Rotation map.
import { describe, expect, it } from "vitest";
import { dotRadius, dotSub, listNotes, pageNote, pickFrom, pickKey, setInsight, setWords, stockAxes, isSet, type SetMap, type SetRow } from "./p2rotation";

const row = (o: Partial<SetRow>): SetRow => ({ slug: "x", name: "X", corner: "ahead_gaining", strength_pts: 0, change_pts: 0, tail: [], ...o } as unknown as SetRow);

describe("p2rotation: the words of each set (pack 02 README)", () => {
  it("Company size: title, sub, key noun, Play noun and page note", () => {
    const w = setWords("size", false);
    expect(w.title).toBe("The map: where each company size stands");
    expect(w.sub).toBe("Each dot is a size group. Choose which boxes to show.");
    expect(`${w.plural} usually go round clockwise`).toBe("size groups usually go round clockwise");
    expect(`where every ${w.noun} stood`).toBe("where every size group stood");
    expect(pageNote(w, "Mon 7 Dec 2026")).toBe("Describes past prices of NSE stocks grouped by company size against the average group; not a forecast and not a recommendation to buy, sell or hold any security. NSE daily data, equal-weighted size groups, the same counted stocks as Sector Pulse. Data as of Mon 7 Dec 2026, after the close.");
  });
  it("My stocks: the portfolio's and a list's titles, subs and page notes; key and Play say stocks", () => {
    const p = setWords("list", true), l = setWords("list", false);
    expect(p.title).toBe("The map: where each stock you hold stands");
    expect(p.sub).toBe("Each dot is a stock you hold; bigger dots are larger holdings. Choose which boxes to show.");
    expect(l.title).toBe("The map: where each stock in your list stands");
    expect(l.sub).toBe("Each dot is a stock. Choose which boxes to show.");
    expect(p.plural).toBe("stocks"); expect(l.noun).toBe("stock");
    expect(pageNote(p, "Mon 7 Dec 2026")).toBe("Describes past prices of the stocks in your portfolio against the average group; not a forecast and not a recommendation to buy, sell or hold any security. NSE daily data. Data as of Mon 7 Dec 2026, after the close.");
    expect(pageNote(l, "Mon 7 Dec 2026")).toContain("Describes past prices of the stocks in your list against the average group;");
  });
  it("never advises (\"each stock you hold\" is the README's own description of a holding, not advice)", () => {
    for (const w of [setWords("size", false), setWords("list", true), setWords("list", false)])
      for (const t of [w.title, w.sub, w.help, w.aria]) expect(t.replace(/\byou hold\b/g, "")).not.toMatch(/\b(buy|sell|hold|setup|entry|breakout|target)\b/i);
  });
});

describe("p2rotation: the dots", () => {
  it("a holding's radius is 3.5 + 0.42 x its share (7% about 6.4 px, 18% about 11 px); no share, 3.5", () => {
    expect(dotRadius(7)).toBeCloseTo(6.44, 2);
    expect(dotRadius(18)).toBeCloseTo(11.06, 2);
    expect(dotRadius(null)).toBe(3.5);
  });
  it("the tooltip line: counted stocks for a size group, the share of the portfolio for a holding, the symbol for a list", () => {
    expect(dotSub(row({ n: 836 }), "size", false)).toBe("836 counted stocks");
    expect(dotSub(row({ symbol: "TCS", weight_pct: 13 }), "list", true)).toBe("TCS · 13% of your portfolio");
    expect(dotSub(row({ symbol: "TCS", weight_pct: 12.34 }), "list", true)).toBe("TCS · 12.3% of your portfolio");
    expect(dotSub(row({ symbol: "TCS", weight_pct: 13 }), "list", false)).toBe("TCS");
  });
});

describe("p2rotation: the stock map's axes (round steps, widened to fit)", () => {
  it("within ±25 / ±7.5: the live ticks ±25, ±15, ±5 and steps of 2.5", () => {
    const a = stockAxes([20, -10], [5, -3]);
    expect(a.xm).toBe(25); expect(a.xTicks).toEqual([-25, -15, -5, 5, 15, 25]);
    expect(a.ym).toBe(7.5); expect(a.yTicks).toEqual([-7.5, -5, -2.5, 0, 2.5, 5, 7.5]);
  });
  it("wider: ±30 or ±40 in steps of 10; ±10, ±15, ±20 in steps of 5; beyond in steps of 10", () => {
    expect(stockAxes([27], [0]).xm).toBe(30);
    expect(stockAxes([36], [0]).xTicks).toEqual([-40, -30, -20, -10, 0, 10, 20, 30, 40]);
    expect(stockAxes([0], [9]).yTicks).toEqual([-10, -5, 0, 5, 10]);
    expect(stockAxes([0], [13]).ym).toBe(15);
    expect(stockAxes([0], [18]).ym).toBe(20);
    const far = stockAxes([55], [30]);
    expect(far.xm).toBe(60); expect(far.ym).toBe(40);
    expect(far.yTicks.every((t) => t % 10 === 0)).toBe(true);
  });
  it("6-8% headroom: a dot at the edge of a step moves to the next one; never an odd tick", () => {
    expect(stockAxes([24], [7]).xm).toBe(30);       // 24 x 1.06 = 25.4
    expect(stockAxes([24], [7]).ym).toBe(10);       // 7 x 1.08 = 7.56
    for (const v of [3.8, 11, 23, 37, 49, 77]) for (const t of [...stockAxes([v], [v / 3]).xTicks, ...stockAxes([v], [v / 3]).yTicks]) expect(Math.round(t * 2) / 2).toBe(t);
  });
});

describe("p2rotation: the insight card", () => {
  it("Company size: \"Large caps are furthest ahead\"; a stock: \"is\"", () => {
    const rows = [row({ slug: "mid", name: "Mid caps", strength_pts: 4.7, change_pts: 2.4 }), row({ slug: "large", name: "Large caps", strength_pts: 5.7, change_pts: 2.2 }),
      row({ slug: "micro", name: "Micro caps", corner: "behind_slipping", strength_pts: -1.5, change_pts: -1.2 })];
    const [c] = setInsight(rows, "size", (r) => r.name);
    expect(c.kind).toBe("good");
    expect(c.title).toBe("Large caps are furthest ahead");
    expect(c.text).toBe("+5.7% against the average group over 6 months, and still gaining. The clearest leader on the map.");
    expect(setInsight([row({ name: "ICICI Bank", corner: "ahead_slowing", strength_pts: 9, change_pts: -1 })], "list", (r) => r.name)[0].title).toBe("ICICI Bank is furthest ahead");
    expect(setInsight([], "list", (r) => r.name)).toEqual([]);
  });
});

describe("p2rotation: the notes under a list's map and the list picks", () => {
  const m = (drawn: number, shown: number, left: { symbol: string; name: string; reason: string }[] = []) =>
    ({ show: "list", rows: [], list: { kind: "watchlist", id: "a", name: "A", companies: drawn + left.length, drawn, shown, left_off: left } } as unknown as SetMap);
  it("\"30 of N shown\" by value held (portfolio) or market value (lists); names left off with the reason", () => {
    expect(listNotes(m(41, 30), true)).toEqual(["30 of 41 shown: the largest by value held."]);
    expect(listNotes(m(41, 30), false)).toEqual(["30 of 41 shown: the largest by market value."]);
    expect(listNotes(m(3, 3, [{ symbol: "NEWCO", name: "Newco", reason: "too little price history" }]), false)).toEqual(["1 left off: too little price history (Newco)."]);
    expect(listNotes(m(3, 3), false)).toEqual([]);
  });
  it("a pick's key goes and comes back; anything else is the portfolio", () => {
    expect(pickFrom(pickKey({ kind: "watchlist", id: "w:1" }))).toEqual({ kind: "watchlist", id: "w:1" });
    expect(pickFrom("basket:9f")).toEqual({ kind: "basket", id: "9f" });
    expect(pickFrom("portfolio:all")).toEqual({ kind: "portfolio", id: "all" });
    expect(pickFrom("nonsense")).toEqual({ kind: "portfolio", id: "all" });
  });
  it("a hidden answer (switch off) is not a set", () => {
    expect(isSet({ available: false, status: "hidden" })).toBe(false);
    expect(isSet(undefined)).toBe(false);
    expect(isSet({ show: "size", rows: [] } as unknown as SetMap)).toBe(true);
  });
});
