import { readFileSync } from "node:fs";
import { join } from "node:path";
import { describe, expect, it } from "vitest";
import * as O from "./outlook";
import { HORIZONS, PARAM_LABELS, VALUE_MAX, VALUE_MIN, VALUE_STEP, changedValues, clampValue, companyValues, signedPct, type Outlook, parseRate } from "./outlook";

describe("Build your own growth model: each input's own growth rate (task #146)", () => {
  const model = { rate: { rows: [
    { key: "co_1y", status: "ok", valuePct: 12.34 }, { key: "co_3y", status: "ok", valuePct: -3 }, { key: "sec_1y", status: "unavailable", valuePct: null },
  ] } } as unknown as Outlook;
  it("starts every slider at the company's own figure, and leaves a blank input blank", () => {
    expect(companyValues(model)).toEqual({ co_1y: 12.34, co_3y: -3 }); expect(companyValues(null)).toEqual({});
  });
  it("moves one rate without touching any other: no rebalancing, no total of 100", () => {
    const base = companyValues(model);
    const mine = { co_1y: 20 };
    expect(changedValues(base, mine)).toEqual({ co_1y: 20 });                                   // only the moved input is sent; co_3y keeps -3
    expect(changedValues(base, { co_1y: 20, co_3y: 45 })).toEqual({ co_1y: 20, co_3y: 45 });       // two moved: both kept as set, they need not add up to anything
    expect(changedValues(base, { co_1y: 12.3 })).toEqual({});                                      // back on the company's figure (as shown, one decimal): nothing changed
    expect(changedValues(base, { sec_1y: 8 })).toEqual({ sec_1y: 8 });                             // a blank input the user sets is used
  });
  it("task #166: a typed rate may be anything from -99% to +999% a year, in tenths of a point", () => {
    expect([VALUE_MIN, VALUE_MAX, VALUE_STEP]).toEqual([-99, 999, 0.1]);
    expect([clampValue(73), clampValue(1500), clampValue(-150), clampValue(12.26), clampValue(NaN)]).toEqual([73, VALUE_MAX, VALUE_MIN, 12.3, 0]);
    expect([parseRate("73"), parseRate("120.57"), parseRate("+8"), parseRate("-12%"), parseRate("7,5"), parseRate(" 999 ")]).toEqual([73, 120.6, 8, -12, 7.5, 999]);
    expect([parseRate(""), parseRate("-"), parseRate("abc"), parseRate("1000"), parseRate("-100"), parseRate("1e3")]).toEqual([null, null, null, null, null, null]);
  });
  it("task #660 (O8): the browser's files hold no copy of the weights; the horizons and the names of the inputs stay", () => {
    expect(Object.keys(O)).not.toContain("DEFAULT_WEIGHTS");
    expect(HORIZONS.map((h) => [h.key, h.years])).toEqual([["short", 1], ["mid", 3], ["long", 5]]);
    expect([Object.keys(PARAM_LABELS.revenue).length, Object.keys(PARAM_LABELS.profit).length]).toEqual([6, 7]);
    const src = readFileSync(join(__dirname, "outlook.ts"), "utf8");   // task #961, fix 11: no weight figure in the source either
    expect(src).not.toMatch(/co_1y:\s*\d/); expect(src).not.toMatch(/weight(?:Pct|s)?\s*[:=]\s*[\d{\[]/i);
  });
});

describe("formats", () => {
  it("signs percentages with a true minus", () => {
    expect(signedPct(4.24)).toBe("+4.2%"); expect(signedPct(-6.4)).toBe("−6.4%"); expect(signedPct(0)).toBe("0.0%"); expect(signedPct(12.345, 2)).toBe("+12.35%");
  });
});
