// Task #439: the XIRR calculator's maths. Every expected rate below is a spreadsheet's own XIRR: Excel's documentation example (0.373362535, the
// figure in the team's document), and the rest worked out by =XIRR() in LibreOffice Calc (Excel-compatible), recalculated headless on 28 Nov 2026
// from the same dates and amounts. The page shows the rate to 2 decimals of a per cent; these match to 6 decimals of the rate or better.
import { describe, expect, it } from "vitest";
import { allRates, checkRows, dayNumber, monthlyDates, npv, parsePasted, prepare, summarise, toIso, twoFlowRate, xirr, type Flow } from "./xirr";

const F = (rows: [string, number][]): Flow[] => rows.map(([date, amount]) => ({ date, amount }));
const sip = (first: string, last: string, amount: number) => monthlyDates(first, last).map((date) => ({ date, amount: -amount }));
const rate = (fl: Flow[], guess?: number) => { const r = xirr(fl, guess); if (!r.ok) throw new Error(r.message); return r; };

const EXCEL_DOC = F([["2008-01-01", -10000], ["2008-03-01", 2750], ["2008-10-30", 4250], ["2009-02-15", 3250], ["2009-04-01", 2750]]);

describe("task #439: XIRR matches the spreadsheet", () => {
  it("Excel's documentation example (the document's worked example): 0.373362535, 37.34%", () => {
    const r = rate(EXCEL_DOC);
    expect(r.rate).toBeCloseTo(0.373362535, 8);
    expect((r.rate * 100).toFixed(2)).toBe("37.34");
    expect(r.method).toBe("newton");
    expect(Math.abs(r.npvAtRate)).toBeLessThan(1e-6);          // the discounted flows really add up to zero
    expect(r.iterations).toBeLessThanOrEqual(10);               // "usually converges in 5 to 8 iterations"
  });
  it("the document's worked-example table: days, years and present values at 37.34%", () => {
    const rows = checkRows(EXCEL_DOC, rate(EXCEL_DOC).rate);
    expect(rows.map((x) => x.days)).toEqual([0, 60, 303, 411, 456]);
    expect(rows.map((x) => x.years.toFixed(4))).toEqual(["0.0000", "0.1644", "0.8301", "1.1260", "1.2493"]);
    expect(rows.map((x) => x.pv.toFixed(2))).toEqual(["-10000.00", "2610.26", "3265.94", "2273.70", "1850.10"]);
    expect(Math.abs(rows.reduce((s, x) => s + x.pv, 0))).toBeLessThan(0.005);
  });
  const CASES: [string, Flow[], number][] = [
    ["12 monthly SIPs of 1,000, redeemed for 13,000 a month after the last (document: 15.67%)", [...sip("2024-01-01", "2024-12-01", 1000), { date: "2025-01-01", amount: 13000 }], 0.156551696089716],
    ["100 in, 150 out, 2020-01-01 to 2021-01-01 (document: 49.83%, 2020 has 366 days)", F([["2020-01-01", -100], ["2021-01-01", 150]]), 0.498339177876276],
    ["100 in, 80 out a year later (document: -19.95%)", F([["2020-01-01", -100], ["2021-01-01", 80]]), -0.19951210581765],
    ["60 monthly SIPs of 5,000 from 10 Jan 2019, worth 4,50,000 on 30 Jun 2024", [...sip("2019-01-10", "2023-12-10", 5000), { date: "2024-06-30", amount: 450000 }], 0.137394686283459],
    ["a lump sum, a top-up, a withdrawal and today's value", F([["2021-03-15", -100000], ["2022-07-01", -50000], ["2023-02-10", 30000], ["2024-11-28", 160000]]), 0.082257367404199],
    ["a loss: two purchases worth less a year later", F([["2022-01-01", -50000], ["2022-06-01", -50000], ["2023-01-01", 70000]]), -0.365727329082389],
    ["30 days, +2%: annualised to 27.24%", F([["2024-03-01", -10000], ["2024-03-31", 10200]]), 0.272434462840491],
    ["36 monthly SIPs of 2,500 on the 28th, worth 1,05,000", [...sip("2023-01-28", "2025-12-28", 2500), { date: "2026-01-15", amount: 105000 }], 0.104799845901857],
  ];
  for (const [name, fl, want] of CASES) it(name, () => {
    const r = rate(fl);
    expect(r.rate).toBeCloseTo(want, 7);
    expect((r.rate * 100).toFixed(2)).toBe((want * 100).toFixed(2));
    expect(Math.abs(npv(r.rate, prepare(fl).map((x) => (x.day - prepare(fl)[0].day) / 365), prepare(fl).map((x) => x.amount)))).toBeLessThan(1e-6 * fl.reduce((s, f) => s + Math.abs(f.amount), 0));
  });
  it("two flows only: equals the closed form (end ÷ start)^(365 ÷ days) − 1", () => {
    for (const [a, b, d0, d1] of [[100, 150, "2020-01-01", "2021-01-01"], [5000, 9000, "2015-06-30", "2026-11-28"], [1000, 400, "2019-02-28", "2024-02-29"], [1, 1.001, "2026-01-01", "2026-01-02"]] as const) {
      const days = dayNumber(d1)! - dayNumber(d0)!;
      expect(rate(F([[d0, -a], [d1, b]])).rate).toBeCloseTo(twoFlowRate(a, b, days), 9);
    }
  });
});

describe("task #439: a robust solver", () => {
  it("bad guesses (-0.95 and 50) reach the same answer (the fallback path)", () => {
    const fl = F([["2020-01-01", -100], ["2021-01-01", 150]]);
    for (const g of [-0.95, 50, -0.999, 1e6]) expect(rate(fl, g).rate).toBeCloseTo(0.498339177876276, 9);
    expect(rate(EXCEL_DOC, 50).rate).toBeCloseTo(0.373362535, 8);
  });
  it("flows out of date order give the same answer as sorted ones, and same-day flows are netted", () => {
    const shuffled = [EXCEL_DOC[3], EXCEL_DOC[0], EXCEL_DOC[4], EXCEL_DOC[2], EXCEL_DOC[1]];
    expect(rate(shuffled).rate).toBeCloseTo(rate(EXCEL_DOC).rate, 12);
    const split = [...EXCEL_DOC.slice(0, 4), { date: "2009-04-01", amount: 2000 }, { date: "2009-04-01", amount: 750 }, { date: "2008-05-05", amount: 0 }];
    expect(rate(split).rate).toBeCloseTo(rate(EXCEL_DOC).rate, 12);
  });
  it("more than one sign change: names the other rate and returns the one nearest the guess (as the spreadsheet does)", () => {
    const fl = F([["2019-01-01", -1000], ["2020-01-01", 2300], ["2021-01-01", -1320]]);
    const r = rate(fl);
    expect(r.signChanges).toBe(2);
    expect(r.rate).toBeCloseTo(0.0967647757244611, 7);         // LibreOffice's =XIRR() with its default guess
    expect(r.otherRates).toHaveLength(1);
    expect(r.otherRates[0]).toBeGreaterThan(0.15);
    expect(Math.abs(npv(r.otherRates[0], [0, 365 / 365, 731 / 365], [-1000, 2300, -1320]))).toBeLessThan(1e-6);
    expect(rate(fl, 0.25).rate).toBeCloseTo(r.otherRates[0], 7);
    expect(rate(F([["2020-01-01", -100], ["2021-01-01", 150]])).otherRates).toEqual([]);
  });
  it("very short and very long periods do not overflow", () => {
    expect(rate(F([["2026-01-01", -10000], ["2026-01-02", 10500]])).rate).toBeGreaterThan(1e7);   // +5% in a day annualises to an enormous rate
    expect(rate(F([["1925-01-01", -1], ["2025-01-01", 5000]])).rate).toBeCloseTo(twoFlowRate(1, 5000, dayNumber("2025-01-01")! - dayNumber("1925-01-01")!), 9);
    expect(rate(F([["1925-01-01", -1000], ["2025-01-01", 1]])).rate).toBeCloseTo(twoFlowRate(1000, 1, dayNumber("2025-01-01")! - dayNumber("1925-01-01")!), 9);
    expect(allRates([0, 1], [-1, 1.1]).length).toBe(1);
  });
  it("clear messages when there is no answer", () => {
    expect(xirr([])).toMatchObject({ ok: false, code: "too-few" });
    expect(xirr(F([["2024-01-01", -100]]))).toMatchObject({ ok: false, code: "too-few" });
    expect(xirr(F([["2024-01-01", -100], ["2025-01-01", -50]]))).toMatchObject({ ok: false, code: "one-sign" });
    expect(xirr(F([["2024-01-01", 100], ["2025-01-01", 50]]))).toMatchObject({ ok: false, code: "one-sign" });
    expect(xirr(F([["2024-02-30", -100], ["2025-01-01", 150]]))).toMatchObject({ ok: false, code: "bad-date" });
    expect(xirr([{ date: "2024-01-01", amount: Number.NaN }, { date: "2025-01-01", amount: 1 }])).toMatchObject({ ok: false, code: "bad-amount" });
    expect(xirr(F([["2024-01-01", -100], ["2024-01-01", 150]]))).toMatchObject({ ok: false, code: "too-few" });   // one day only: nets to one flow
    // two sign changes whose value never crosses zero: no rate exists
    const none = xirr(F([["2019-01-01", -1000], ["2020-01-01", 1500], ["2021-01-01", -1000]]));
    expect(none).toMatchObject({ ok: false, code: "no-rate" });
    for (const r of [xirr([]), none]) if (!r.ok) expect(r.message.length).toBeGreaterThan(30);
  });
});

describe("task #439: the page's building blocks", () => {
  it("dates are calendar days in UTC; impossible dates are refused", () => {
    expect(dayNumber("2020-03-01")! - dayNumber("2020-02-28")!).toBe(2);
    expect(dayNumber("2023-02-29")).toBeNull();
    expect(dayNumber("05/01/2024")).toBeNull();
    expect(dayNumber("2024-12-31")! - dayNumber("2024-01-01")!).toBe(365);
  });
  it("monthly instalments keep the day, or the month's last day when the month is shorter", () => {
    expect(monthlyDates("2024-01-31", "2024-05-31")).toEqual(["2024-01-31", "2024-02-29", "2024-03-31", "2024-04-30", "2024-05-31"]);
    expect(monthlyDates("2023-11-05", "2024-02-04")).toEqual(["2023-11-05", "2023-12-05", "2024-01-05"]);
    expect(monthlyDates("2024-01-05", "2024-01-05")).toEqual(["2024-01-05"]);
    expect(monthlyDates("2024-02-05", "2024-01-05")).toEqual([]);
    expect(monthlyDates("2000-01-01", "2199-01-01")).toHaveLength(1200);
  });
  it("pasted rows: ISO or day-first dates, Indian commas, ₹, brackets; a header skipped, a bad line named", () => {
    const r = parsePasted("Date\tAmount\n2024-01-05\t-10,000\n05/02/2024, ₹(10,000)\n05.03.2024;-1,00,000.50\n28-11-2026 2,45,000\n31-02-2024 100\n");
    expect(r.flows).toEqual([{ date: "2024-01-05", amount: -10000 }, { date: "2024-02-05", amount: -10000 }, { date: "2024-03-05", amount: -100000.5 }, { date: "2026-11-28", amount: 245000 }]);
    expect(r.bad).toEqual([6]);
    expect(toIso("5-1-2024")).toBe("2024-01-05");
    expect(toIso("2024-13-01")).toBeNull();
  });
  it("summary: invested, taken out, value, gain, absolute return and the money-weighted average days", () => {
    const s = summarise(F([["2024-01-01", -1000], ["2024-07-01", -3000], ["2024-10-01", 500]]), 4200, "2025-01-01");
    expect(s).toMatchObject({ invested: 4000, withdrawn: 500, value: 4200, gain: 700, first: "2024-01-01", last: "2025-01-01" });
    expect(s.absolutePct).toBeCloseTo(17.5, 9);
    expect(s.avgDays).toBe(Math.round((1000 * 366 + 3000 * 184) / 4000));
    expect(summarise([], 0, "2025-01-01")).toMatchObject({ invested: 0, absolutePct: null, avgDays: null });
  });
});
