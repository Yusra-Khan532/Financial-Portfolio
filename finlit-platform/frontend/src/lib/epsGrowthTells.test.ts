import { describe, expect, it } from "vitest";
import { growthTells } from "./epsGrowthTells";

const row = (t: ReturnType<typeof growthTells>, k: string) => t.rows.find((r) => r.key === k)!;

describe("growthTells (task #205)", () => {
  it("lists the four results in order, growth-affected ones marked", () => {
    const t = growthTells(10, 20, 15, 10);
    expect(t.rows.map((r) => r.metric)).toEqual(["EPS", "P/E ratio", "PEG ratio", "Implied 5Y EPS"]);
    expect(t.rows.map((r) => r.affected)).toEqual([false, false, true, true]);
  });
  it("raising growth: EPS and P/E unchanged, PEG falls, 5Y EPS rises, with before and change", () => {
    const t = growthTells(10, 20, 15, 10);
    expect(row(t, "eps")).toMatchObject({ dir: "same", change: "No change", now: "₹10.00" });
    expect(row(t, "pe")).toMatchObject({ dir: "same", now: "20.00x" });
    expect(row(t, "peg")).toMatchObject({ dir: "down", before: "2.00", now: "1.33", change: "−0.67" });
    const f = row(t, "eps5");
    expect(f.dir).toBe("up"); expect(f.before).toBe("₹16.11"); expect(f.now).toBe("₹20.11"); expect(f.change).toBe("+4.00 (+24.9%)");
    expect(t.moved).toBe(2); expect(t.headline).toMatch(/raised from 10% to 15%: 2 of 4 results change/);
  });
  it("lowering growth: PEG rises, 5Y EPS falls", () => {
    const t = growthTells(10, 20, 5, 10);
    expect(row(t, "peg").dir).toBe("up"); expect(row(t, "eps5").dir).toBe("down");
    expect(row(t, "peg").why).toMatch(/came down from 10% to 5%/);
  });
  it("no previous rate yet: shows values and invites a change", () => {
    const t = growthTells(10, 20, 12, null);
    expect(row(t, "peg")).toMatchObject({ dir: "na", now: "1.67", change: "Change the growth to compare", before: null });
    expect(t.headline).toMatch(/Your growth assumption is 12%/);
  });
  it("PEG is not meaningful at zero or negative growth or without a P/E", () => {
    expect(row(growthTells(10, 20, 0, 10), "peg")).toMatchObject({ dir: "na", change: "Not meaningful" });
    expect(row(growthTells(-2, null, 10, 5), "peg").change).toBe("Not meaningful");
    expect(row(growthTells(-2, null, 10, 5), "eps5").change).toBe("Not meaningful");
  });
  it("incomplete inputs", () => {
    const t = growthTells(null, null, 10, 5);
    expect(t.rows.every((r) => r.dir === "na")).toBe(true);
    expect(row(t, "eps").change).toBe("Complete the inputs");
  });
  it("never gives advice", () => {
    const words = JSON.stringify([growthTells(10, 20, 15, 10), growthTells(10, 20, 5, 10), growthTells(10, 20, 12, null)]);
    expect(words).not.toMatch(/\b(buy|sell|hold|reduce|avoid|accumulate|target|best|undervalued|overvalued|cheap)\b/i);
  });
  it("task #630 (5): counted from the rows shown: 0% to 12.3% changes PEG (Not meaningful → 2.43) and 5Y EPS, so 2 of 4; it says it compares with 0% growth", () => {
    const t = growthTells(10, 30, 12.3, 0);
    expect(row(t, "peg")).toMatchObject({ before: "Not meaningful", now: "2.44", change: "Now meaningful at 12.3%" });
    expect(row(t, "eps5")).toMatchObject({ before: "₹10.00", now: "₹17.86", dir: "up" });
    expect(t.moved).toBe(2);
    expect(t.headline).toBe("Growth raised from 0% to 12.3%: 2 of 4 results change; EPS and P/E stay the same.");
    expect(t.basis).toMatch(/^The comparison is against 0% growth/);
    expect(growthTells(10, 20, 15, 10).basis).toBe("The comparison is against your previous rate of 10%, with today's company inputs fixed.");
    expect(growthTells(10, 20, 12, null).basis).toBeNull();
    expect(t.rows.filter((r) => r.before != null && r.before !== r.now)).toHaveLength(t.moved);   // the count and the rows agree
  });
  it("task #630 (6): the explainer prints EPS under ₹1 with 4 significant digits, like the cards", () => {
    expect(row(growthTells(100 / 1000.5, 3001.5, 12, 0), "eps").now).toBe("₹0.09995");
  });
});

