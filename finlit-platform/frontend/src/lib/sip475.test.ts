// Task #475: the SIP calculator offers a Normal SIP and a Step-up SIP. Every figure below is copied from the team's note
// "Step-up SIP Calculator: How It Works and How to Implement It" (28 Nov 2026), and each of the note's own tests is repeated here.
// The page works month by month (project()); the note's closed forms (stepUpClosedForm, stepUpInvested) are the independent check.
import { describe, expect, it } from "vitest";
import { monthlyRate, project, stepUpClosedForm, stepUpInvested, type Compounding, type Timing } from "./sip";

// the note's example: ₹10,000 a month, 10% step-up, 12% a year, 10 years
const EX = { monthly: 10_000, years: 10, annualReturn: 12, stepUp: { kind: "pct" as const, value: 10 } };
const run = (compounding: Compounding, timing: Timing, step = 10) => project({ ...EX, compounding, timing, stepUp: { kind: "pct", value: step } });

describe("task #475: monthly rate, the note's two conventions", () => {
  it("12% a year is 0.9489% a month effective and 1% a month nominal", () => {
    expect(monthlyRate(12, "effective") * 100).toBeCloseTo(0.9489, 4);
    expect(monthlyRate(12, "monthly") * 100).toBe(1);
    expect(Math.pow(1 + monthlyRate(12, "effective"), 12) - 1).toBeCloseTo(0.12, 12);   // effective: 12 months of growth equal exactly R
  });
});

describe("task #475: the note's worked example", () => {
  it("effective, start of month: 32,68,898.48 on 19,12,490.95 put in, gain 13,56,407.53", () => {
    const r = run("effective", "start");
    expect(r.value).toBeCloseTo(3_268_898.48, 2);
    expect(r.invested).toBeCloseTo(1_912_490.95, 2);
    expect(r.gain).toBeCloseTo(1_356_407.53, 2);
  });
  it("the four convention and timing settings give the note's table (to the rupee); invested is 19,12,491 in every row", () => {
    const table: [Compounding, Timing, number][] = [["effective", "start", 3_268_898], ["effective", "end", 3_238_172], ["monthly", "start", 3_374_326], ["monthly", "end", 3_340_917]];
    for (const [c, t, v] of table) {
      const r = run(c, t);
      expect(Math.round(r.value)).toBe(v);
      expect(Math.round(r.invested)).toBe(1_912_491);
    }
  });
  it("the step-up matters more than either setting: nominal, start of month, 0% / 5% / 10%", () => {
    const r0 = run("monthly", "start", 0), r5 = run("monthly", "start", 5), r10 = run("monthly", "start", 10);
    expect(Math.round(r0.value)).toBe(2_323_391); expect(r0.invested).toBe(1_200_000);
    expect(Math.round(r5.value)).toBe(2_786_942);
    expect(Math.round(r10.value)).toBe(3_374_326);
  });
  it("the schedule starts at a ₹10,000 payment and 1,27,665 in year 1, and ends at 23,579 a month and 32,68,898 in year 10", () => {
    const y = run("effective", "start").years;
    expect(y).toHaveLength(10);
    expect(y[0].sip).toBe(10_000); expect(Math.round(y[0].value)).toBe(127_665); expect(y[0].investedInYear).toBe(120_000);
    expect(Math.round(y[9].sip)).toBe(23_579); expect(Math.round(y[9].value)).toBe(3_268_898);
    // the step-up applies from the first month of each new year: month 12 still pays the year-1 amount, month 13 the raised one
    const m = run("effective", "start").monthly;
    expect(m[12].invested - m[11].invested).toBe(10_000);
    expect(m[13].invested - m[12].invested).toBeCloseTo(11_000, 9);
  });
  it("a flat SIP is the special case where the step-up is 0%", () => {
    const flat = project({ monthly: 10_000, years: 10, annualReturn: 12, timing: "start" });
    expect(run("monthly", "start", 0).value).toBeCloseTo(flat.value, 9);
  });
});

describe("task #475: the note's tests", () => {
  it("simulation vs closed form, all four convention and timing combinations: match to the paisa", () => {
    for (const c of ["effective", "monthly"] as const) for (const t of ["start", "end"] as const) {
      expect(stepUpClosedForm(10_000, 10, 12, 10, c, t)).toBeCloseTo(run(c, t).value, 2);
    }
    // and across other inputs, including a step-up equal to a year's growth (q = 1) and a zero return
    for (const [p, g, r, n] of [[5_000, 7, 9.5, 23], [2_500, 0, 12, 10], [123_456, 25, 3, 40], [1_000, 12.682503013196972, 12, 15], [800, 15, 0, 6]]) {
      for (const t of ["start", "end"] as const) {
        const sim = project({ monthly: p, years: n, annualReturn: r, timing: t, stepUp: { kind: "pct", value: g } });
        expect(stepUpClosedForm(p, g, r, n, "monthly", t)).toBeCloseTo(sim.value, 2);
        expect(stepUpInvested(p, g, n)).toBeCloseTo(sim.invested, 2);
      }
    }
  });
  it("closed form via the geometric series vs simulation (effective, start of month): 32,68,898.4819 both", () => {
    expect(stepUpClosedForm(10_000, 10, 12, 10, "effective", "start").toFixed(4)).toBe("3268898.4819");
    expect(run("effective", "start").value.toFixed(4)).toBe("3268898.4819");
  });
  it("total invested has its own closed form: 12 × C0 × ((1+g)^N − 1) / g, or 12 × C0 × N when g = 0", () => {
    expect(stepUpInvested(10_000, 10, 10)).toBeCloseTo(1_912_490.95, 2);
    expect(stepUpInvested(10_000, 0, 10)).toBe(1_200_000);
  });
  it("0% return, 0% step-up, 5,000 a month for 5 years: final value equals invested, 3,00,000", () => {
    const r = project({ monthly: 5_000, years: 5, annualReturn: 0, stepUp: { kind: "pct", value: 0 } });
    expect(r.value).toBe(300_000); expect(r.invested).toBe(300_000);
    expect(stepUpClosedForm(5_000, 0, 0, 5)).toBe(300_000);
  });
  it("zero or negative monthly amount is refused", () => {
    expect(() => stepUpClosedForm(0, 10, 12, 10)).toThrow(RangeError);
    expect(() => stepUpClosedForm(-5_000, 10, 12, 10)).toThrow(RangeError);
    expect(() => stepUpClosedForm(10_000, 10, 12, 0)).toThrow(RangeError);
    expect(() => stepUpClosedForm(10_000, 10, -100, 10)).toThrow(RangeError);
  });
  it("XIRR of the generated flows: 11.99% for a 12% input (start-of-month payments from 1 Jan 2024, value on 1 Jan 2034)", () => {
    const fv = run("effective", "start").value;
    const flows: [number, number][] = [];
    for (let m = 0; m < 120; m++) flows.push([Date.UTC(2024 + Math.floor(m / 12), m % 12, 1), -10_000 * Math.pow(1.1, Math.floor(m / 12))]);
    flows.push([Date.UTC(2034, 0, 1), fv]);
    // XIRR as Excel counts it: calendar days over a 365-day year, solved by bisection (the NPV falls as the rate rises here)
    const t0 = flows[0][0], npv = (r: number) => flows.reduce((s, [d, a]) => s + a / Math.pow(1 + r, (d - t0) / 86_400_000 / 365), 0);
    let lo = 0, hi = 1;
    for (let k = 0; k < 200; k++) { const mid = (lo + hi) / 2; if (npv(mid) > 0) lo = mid; else hi = mid; }
    expect(lo).toBeCloseTo(0.11986, 5);
    expect((lo * 100).toFixed(2)).toBe("11.99");
  });
});
