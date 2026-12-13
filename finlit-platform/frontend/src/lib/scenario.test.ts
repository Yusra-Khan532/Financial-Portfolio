// Scenario planner arithmetic, with numbers small enough to check by hand.
import { describe, expect, it } from "vitest";
import type { Table } from "./api";
import { CASES, edited, futureYears, presets, projectCase, reconcileText, scenarioStart, type Start } from "./scenario";

type Rows = Partial<Record<"revenue" | "operating_profit" | "other_income" | "finance_costs" | "depreciation" | "exceptional_items" | "profit_before_tax" | "tax" | "net_profit", (number | null)[]>>;
const T = (periods: string[], rows: Rows): Table => ({ unit: "Cr", period: "annual", periods, periodEnds: periods.map(() => ""), rows: rows as Table["rows"] });
const ok = (s: ReturnType<typeof scenarioStart>): Start => { if (!s.available) throw new Error(s.reason); return s; };

// FY23..FY26; the latest year: revenue 1000, margin 20%, other income 2%, depreciation 4%, finance 30, tax 25%, no minorities.
// PBT = 200 + 20 - 40 - 30 = 150; tax 37.5; net profit 112.5. Revenue three years back 1000/1.1^3 = 751.31 gives exactly 10% a year.
const PLAIN = T(["FY23", "FY24", "FY25", "FY26"], {
  revenue: [1000 / 1.331, 1000 / 1.21, 1000 / 1.1, 1000], operating_profit: [150, 165, 180, 200], other_income: [15, 17, 18, 20], finance_costs: [30, 30, 25, 30],
  depreciation: [30, 33, 36, 40], profit_before_tax: [105, 119, 137, 150], tax: [26.25, 29.75, 34.25, 37.5], net_profit: [78.75, 89.25, 102.75, 112.5],
});

describe("scenarioStart: the starting drivers", () => {
  it("reads the company's own figures from the latest year", () => {
    const s = ok(scenarioStart(PLAIN));
    expect(s.latest).toBe("FY26"); expect(s.future).toEqual(["FY27", "FY28", "FY29", "FY30", "FY31"]);
    expect(s.drivers.growthPct).toBeCloseTo(10, 9); expect(s.growth.span).toBe(3); expect(s.growth.text).toMatch(/^3-year compound growth, FY23 to FY26: 10\.0% a year$/);
    expect(s.drivers.marginPct).toBeCloseTo(20, 9); expect(s.otherIncomePct).toBeCloseTo(2, 9); expect(s.depreciationPct).toBeCloseTo(4, 9);
    expect(s.drivers.taxPct).toBeCloseTo(25, 9); expect(s.minorityPct).toBeCloseTo(0, 9); expect(s.drivers.financeChangePct).toBe(0);
    expect(s.financeChangeLastPct).toBeCloseTo(20, 9);   // 25 -> 30
    expect(s.reconcile).toBeNull(); expect(s.taxNote).toBeNull(); expect(s.notes).toEqual([]);
  });
  it("projects year 1 at 10% growth: revenue 1100, PBT 168, net profit 126", () => {
    const s = ok(scenarioStart(PLAIN));
    const [y1, y2] = projectCase(s, s.drivers);
    expect(y1.period).toBe("FY27"); expect(y1.revenue).toBeCloseTo(1100, 9); expect(y1.operatingProfit).toBeCloseTo(220, 9);
    expect(y1.otherIncome).toBeCloseTo(22, 9); expect(y1.depreciation).toBeCloseTo(44, 9); expect(y1.financeCosts).toBeCloseTo(30, 9);
    expect(y1.pbt).toBeCloseTo(168, 9); expect(y1.tax).toBeCloseTo(42, 9); expect(y1.netProfit).toBeCloseTo(126, 9);
    expect(y2.revenue).toBeCloseTo(1210, 9); expect(y2.pbt).toBeCloseTo(242 + 24.2 - 30 - 48.4, 9);
  });
  it("the three cases move growth, margin and finance costs as documented", () => {
    const s = ok(scenarioStart(PLAIN)), p = presets(s.drivers);
    expect(p.middle).toEqual(s.drivers);
    expect(p.lower.growthPct).toBeCloseTo(5, 9); expect(p.lower.marginPct).toBeCloseTo(18, 9); expect(p.lower.financeChangePct).toBe(10); expect(p.lower.taxPct).toBeCloseTo(25, 9);
    expect(p.higher.growthPct).toBeCloseTo(15, 9); expect(p.higher.marginPct).toBeCloseTo(21, 9); expect(p.higher.financeChangePct).toBe(-5);
    // Lower year 1: revenue 1050, EBITDA 189, other income 21, depreciation 42, finance 33 -> PBT 135, net profit 101.25
    const [l1] = projectCase(s, p.lower);
    expect(l1.revenue).toBeCloseTo(1050, 9); expect(l1.financeCosts).toBeCloseTo(33, 9); expect(l1.pbt).toBeCloseTo(135, 9); expect(l1.netProfit).toBeCloseTo(101.25, 9);
    // Higher year 1: revenue 1150, EBITDA 241.5, other income 23, depreciation 46, finance 28.5 -> PBT 190, net profit 142.5
    const [h1] = projectCase(s, p.higher);
    expect(h1.pbt).toBeCloseTo(190, 9); expect(h1.netProfit).toBeCloseTo(142.5, 9);
    expect(edited(p.middle, s.drivers)).toBe(false); expect(edited({ ...p.middle, taxPct: 30 }, s.drivers)).toBe(true);
    expect(CASES.map((c) => c.label)).toEqual(["Lower case", "Middle case", "Higher case"]);
  });
  it("holds the minorities' share: net profit 90 of profit after tax 112.5 is a 20% share", () => {
    const s = ok(scenarioStart(T(PLAIN.periods, { ...PLAIN.rows, net_profit: [60, 70, 80, 90] } as Rows)));
    expect(s.minorityPct).toBeCloseTo(20, 9); expect(s.reconcile).toBeNull();
    expect(projectCase(s, s.drivers)[0].netProfit).toBeCloseTo(126 * 0.8, 9);
  });
});

describe("caps and blanks", () => {
  it("uses the 1-year change when 3 years are not stored, and caps growth at +/-50%", () => {
    const s = ok(scenarioStart(T(["FY25", "FY26"], { revenue: [400, 1000], operating_profit: [80, 200], other_income: [8, 20], finance_costs: [30, 30], depreciation: [16, 40], profit_before_tax: [42, 150], tax: [10.5, 37.5], net_profit: [31.5, 112.5] })));
    expect(s.growth.span).toBe(1); expect(s.drivers.growthPct).toBe(50); expect(s.growth.capped).toBe(true);
    expect(s.growth.text).toBe("1-year growth, FY25 to FY26 (3 years of figures are not available): 50.0% a year, limited from 150.0%");
    const fall = ok(scenarioStart(T(["FY25", "FY26"], { revenue: [4000, 1000], operating_profit: [800, 200], other_income: [0, 20], finance_costs: [30, 30], depreciation: [0, 40], profit_before_tax: [0, 150], tax: [0, 37.5], net_profit: [0, 112.5] })));
    expect(fall.drivers.growthPct).toBe(-50);
  });
  it("keeps the tax rate within 0% to 35% and says so", () => {
    const s = ok(scenarioStart(T(PLAIN.periods, { ...PLAIN.rows, tax: [0, 0, 0, 75], net_profit: [0, 0, 0, 75] } as Rows)));
    expect(s.drivers.taxPct).toBe(35); expect(s.taxNote).toMatch(/works out to 50\.0%; it is kept within 0% to 35%/);
  });
  it("takes a missing other income as zero and says so", () => {
    const s = ok(scenarioStart(T(PLAIN.periods, { ...PLAIN.rows, other_income: [1, 1, 1, null], profit_before_tax: [1, 1, 1, 130], tax: [0, 0, 0, 32.5], net_profit: [1, 1, 1, 97.5] } as Rows)));
    expect(s.otherIncomePct).toBe(0); expect(s.notes).toEqual(["Other income is not reported for FY26; it is taken as zero."]); expect(s.reconcile).toBeNull();
  });
});

describe("a loss before tax", () => {
  it("uses 25% with a note, charges no tax on a loss, and scales to the reported loss", () => {
    // revenue 1000, margin 2%: 20 + 10 - 30 - 40 = PBT -40; a tax credit of 5 gives a reported net loss of 35.
    const s = ok(scenarioStart(T(["FY25", "FY26"], { revenue: [900, 1000], operating_profit: [30, 20], other_income: [10, 10], finance_costs: [30, 30], depreciation: [40, 40], profit_before_tax: [-30, -40], tax: [-4, -5], net_profit: [-26, -35] })));
    expect(s.drivers.taxPct).toBe(25); expect(s.taxNote).toBe("FY26 had a loss before tax, so no tax rate can be measured; 25% is used, close to the usual Indian company rate.");
    expect(s.minorityPct).toBe(0);
    expect(s.reconcile).not.toBeNull(); expect(s.reconcile!.computed).toBeCloseTo(-40, 9); expect(s.reconcile!.scale).toBeCloseTo(0.875, 9);
    const [y1] = projectCase(s, { ...s.drivers, growthPct: 0 });
    expect(y1.pbt).toBeCloseTo(-40, 9); expect(y1.tax).toBe(0); expect(y1.netProfit).toBeCloseTo(-35, 9);
  });
});

describe("reconcile", () => {
  it("scales when the parts miss the reported net profit by more than 5%, and says so in words", () => {
    // Exceptional gain of 50: reported PBT 200, net profit 150; the parts give PBT 150 at the 25% rate -> 112.5, 25% short.
    const s = ok(scenarioStart(T(PLAIN.periods, { ...PLAIN.rows, exceptional_items: [0, 0, 0, 50], profit_before_tax: [105, 119, 137, 200], tax: [26.25, 29.75, 34.25, 50], net_profit: [78.75, 89.25, 102.75, 150] } as Rows)));
    expect(s.reconcile!.computed).toBeCloseTo(112.5, 9); expect(s.reconcile!.reported).toBe(150); expect(s.reconcile!.diffPct).toBeCloseTo(-25, 9);
    expect(reconcileText(s.reconcile!)).toBe("These components add up to ₹113 Cr; the reported net profit is ₹150 Cr (difference −25.0%), so the starting point is scaled to the reported figure.");
    expect(projectCase(s, s.drivers)[0].netProfit).toBeCloseTo(126 * (150 / 112.5), 9);
  });
  it("does not scale a miss of 5% or less", () => {
    const s = ok(scenarioStart(T(PLAIN.periods, { ...PLAIN.rows, net_profit: [1, 1, 1, 110] } as Rows)));
    expect(s.reconcile).toBeNull();
  });
  it("refuses when the parts give a profit and the company reported a loss", () => {
    const s = scenarioStart(T(PLAIN.periods, { ...PLAIN.rows, exceptional_items: [0, 0, 0, -400], profit_before_tax: [1, 1, 1, -250], tax: [0, 0, 0, 0], net_profit: [1, 1, 1, -250] } as Rows));
    expect(s.available).toBe(false); if (!s.available) expect(s.reason).toMatch(/One is a profit and the other a loss/);
  });
});

describe("refusals, in plain English", () => {
  it("refuses a lender", () => {
    const s = scenarioStart(PLAIN, { lender: true });
    expect(s.available).toBe(false); if (!s.available) expect(s.reason).toMatch(/^This is a bank or lender\./);
  });
  it("refuses an insurer by its name", () => {
    const s = scenarioStart(PLAIN, { name: "HDFC Life Insurance Company Ltd" });
    expect(s.available).toBe(false); if (!s.available) expect(s.reason).toMatch(/^This is an insurer\./);
    expect(scenarioStart(PLAIN, { name: "Reliance Industries Ltd" }).available).toBe(true);
  });
  it("needs two reported years", () => {
    const one = scenarioStart(T(["FY26"], { revenue: [1000], operating_profit: [200], profit_before_tax: [150], tax: [37.5], net_profit: [112.5] }));
    expect(one).toEqual({ available: false, reason: "Only one reported year (FY26) is stored for this company. The planner needs at least two." });
    expect(scenarioStart(T([], {}))).toEqual({ available: false, reason: "No reported yearly results are stored for this company yet." });
    expect(scenarioStart(undefined).available).toBe(false);
  });
  it("says which latest-year figure is missing", () => {
    const s = scenarioStart(T(PLAIN.periods, { ...PLAIN.rows, operating_profit: [1, 1, 1, null] } as Rows));
    expect(s).toEqual({ available: false, reason: "The operating profit for FY26, the latest reported year, is not stored, so the planner has no starting point." });
  });
  it("labels the years after a non-financial-year label plainly", () => {
    expect(futureYears("FY99", 2)).toEqual(["FY00", "FY01"]); expect(futureYears("2026", 2)).toEqual(["Year 1", "Year 2"]);
  });
});
