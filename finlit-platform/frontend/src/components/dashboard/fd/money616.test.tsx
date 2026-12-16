// @vitest-environment jsdom
// Task #616 (dashboard pack 01, Your money): the section's totals (one row per asset class, shares of the total, the middle trend word), and its rules.
// Task #748 (pack of 16 Dec 2026) rebuilt the section's view; its tests are money748.test.tsx.
import { describe, expect, it } from "vitest";
import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { classRow, middleWord, weighted, withShares, type Item } from "../../../lib/fdMoney";

const item = (key: string, value: number | null, chg: number | null, y: number | null = null, w: number | null = null, m: number | null = null): Item => ({ key, value, chg, w, m, y });

describe("All: one row per asset class (README · All)", () => {
  it("adds up value and today's ₹ move from each holding's value and %, and weighs 1 year, this week and this month by value", () => {
    const r = classRow("eq", [item("A", 1100, 10, 20, 1, 2), item("B", 900, -10, -10, -1, -2), item("C", null, 5, 99)], { score: { kind: "prism", value: 60, label: "Average", locked: false, why: null } });
    expect(r.value).toBe(2000);
    expect(r.today).toBeCloseTo(100 - 100, 6);                     // +100 on A (1000 → 1100), −100 on B (1000 → 900)
    expect(r.todayPct).toBeCloseTo(0, 6);
    expect(r.y1).toBeCloseTo((20 * 1100 - 10 * 900) / 2000, 6);    // C has no value: not weighed
    expect(r.week).toBeCloseTo((1 * 1100 - 1 * 900) / 2000, 6);
    expect(r.count).toBe(3); expect(r.noun).toBe("shares"); expect(r.page).toBe("/holdings");
  });
  it("gives each class its share of the total and a total row; a class with nothing valued has no share", () => {
    const s = { kind: "none" as const, value: null, label: null, locked: false, why: "ETFs get no Mutual Fund Score" };
    const { rows, total } = withShares([classRow("eq", [item("A", 700, 0)], { score: s }), classRow("mf", [item("1", 300, 1)], { score: s }), classRow("etf", [], { score: s })]);
    expect(rows.map((r) => Math.round(r.share ?? -1))).toEqual([70, 30, -1]);
    expect(total.value).toBe(1000); expect(total.count).toBe(2);
    expect(total.today).toBeCloseTo(300 - 300 / 1.01, 6);
  });
  it("reads the middle trend word of the holdings, and weighs nothing without weights", () => {
    expect(middleWord(["Uptrend", "Sideways", "Strong downtrend", null, "Uptrend"])).toBe("Sideways");
    expect(middleWord([null, undefined])).toBeNull();
    expect(weighted([{ pct: 5, w: null }, { pct: null, w: 3 }])).toBeNull();
  });
});

describe("rules", () => {
  const css = readFileSync(resolve(__dirname, "fd.css"), "utf8"), tsx = readFileSync(resolve(__dirname, "Money.tsx"), "utf8");
  it("the styles write no colour outside the pack's token blocks (task #748: .fd-tok, light and dark)", () => {
    const body = css.replace(/\/\*[\s\S]*?\*\//g, "").replace(/(^|\n)(:root\[data-theme="dark"\] )?\.fd-tok \{[\s\S]*?\n\}/g, "");
    expect(body.match(/#[0-9a-f]{3,8}\b/gi) ?? []).toEqual([]);
  });
  it("describes, never advises", () => {
    expect(tsx.replace(/\.target\b/g, "")).not.toMatch(/\b(buy|sell|targets?|best)\b/i);
  });
});
