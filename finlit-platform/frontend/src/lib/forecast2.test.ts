// Forecasting v2, part 4: the pure parts of "Statistical models (tested)" (series, band runs, accuracy lines, reasons, tooltip, table, CSV),
// on real answers of the backend's response builder (docs/forecast/API.md).
import { describe, expect, it } from "vitest";
import { FC_RELIANCE, FC_SHORT_QUARTERS, FC_UNCALIBRATED } from "./__fixtures__/forecast2Reliance";
import { AXIS_HEADROOM, QUARTERS_SHOWN, accuracyLines, aheadText, bandRuns, clippedPeriods, listPeriods, noRangeNotes, rangeMissing, rangeText, stCsv, stDomain, stSeries, stSummary, stTableRows, stTooltip } from "./forecast2";

const BANNED = /\b(buy|sell|hold|target|best|recommend\w*|guarantee\w*|will reach|will grow|prediction of)\b/i;
const TOO_WIDE = "Past estimates this far ahead missed by too much for a useful range.";
const rev = FC_RELIANCE.kinds.revenue;

describe("stSeries", () => {
  it("puts the reported years first, then the estimates, joined at the latest reported year", () => {
    const s = stSeries(rev.annual, "annual");
    expect(s.points.map((p) => p.period)).toEqual(["FY19", "FY20", "FY21", "FY22", "FY23", "FY24", "FY25", "FY26", "FY27", "FY28", "FY29", "FY30", "FY31"]);
    expect(s.lastActual).toBe(7); expect(s.firstEstimate).toBe(8);
    expect(s.points[8]).toMatchObject({ status: "estimate", h: 1, lo: 1005153.31, hi: 1370436.52, checked: true, scaled: true, reason: null });
    expect(s.points[11]).toMatchObject({ h: 4, lo: null, hi: null, checked: true, scaled: false, reason: TOO_WIDE });
  });
  it("keeps only the first estimates for the forecast period chosen", () => {
    expect(stSeries(rev.annual, "annual", 3).points.filter((p) => p.status === "estimate").map((p) => p.period)).toEqual(["FY27", "FY28", "FY29"]);
  });
  it("draws the last 12 quarters and the next 4 for quarterly figures", () => {
    const s = stSeries(rev.quarterly, "quarterly");
    expect(s.points.filter((p) => p.status === "actual")).toHaveLength(QUARTERS_SHOWN);
    expect(s.points[s.lastActual].period).toBe("Sep 2026");
    expect(s.points.filter((p) => p.status === "estimate").map((p) => p.period)).toEqual(["Dec 2026", "Mar 2027", "Jun 2027", "Sep 2027"]);
  });
  it("draws no estimate for an unavailable measure or after a gap", () => {
    expect(FC_SHORT_QUARTERS.kinds.profit.quarterly.available).toBe(false);
    expect(stSeries(FC_SHORT_QUARTERS.kinds.profit.quarterly, "quarterly").firstEstimate).toBe(-1);
    const gap = { ...rev.annual, history: [...(rev.annual.history ?? []).slice(0, -1), { period: "FY26", value: null }] };
    expect(stSeries(gap, "annual").firstEstimate).toBe(-1);
  });
});

describe("bandRuns and points without a range", () => {
  it("opens the band at the latest reported year and stops it at the last point with a range", () => {
    expect(bandRuns(stSeries(rev.annual, "annual"))).toEqual([{ idx: [7, 8, 9, 10], checked: true }]);
    expect(noRangeNotes(stSeries(rev.annual, "annual"))).toEqual([{ periods: ["FY30", "FY31"], reason: TOO_WIDE }]);
    expect(listPeriods(["FY30", "FY31"])).toBe("FY30 and FY31"); expect(listPeriods(["FY30", "FY31", "FY32"])).toBe("FY30, FY31 and FY32");
  });
  it("splits the band where the range is not yet checked on later results", () => {
    expect(bandRuns(stSeries(rev.quarterly, "quarterly"))).toEqual([{ idx: [11, 12, 13], checked: true }, { idx: [13, 14, 15], checked: false }]);
  });
  it("draws no band before the first accuracy run, and every point says why", () => {
    const s = stSeries(FC_UNCALIBRATED.kinds.revenue.annual, "annual");
    expect(bandRuns(s)).toEqual([]);
    expect(noRangeNotes(s)).toEqual([{ periods: ["FY27", "FY28", "FY29", "FY30", "FY31"], reason: "The range appears after tonight's accuracy test has run." }]);
    expect(rangeMissing(FC_UNCALIBRATED, s)).toBe(false);   // the points' own reason says it; no second line
  });
});

describe("words", () => {
  it("writes one short line per horizon, with estimates and companies", () => {
    const s = stSeries(rev.annual, "annual"), l = accuracyLines(rev.annual, "annual", undefined, s);
    expect(l).toHaveLength(5);
    expect(l[0]).toBe("One year ahead: in past tests on 239 estimates from 82 large companies, half were within 6.5% of the reported figure and 79.3% fell inside the range.");
    expect(l[3]).toBe("Four years ahead: in past tests on 124 estimates from 76 large companies, half were within 35.9% of the reported figure; no range is shown this far ahead.");
    for (const x of l) expect(x.split(/\s+/).length).toBeLessThanOrEqual(30);
    expect(accuracyLines(rev.annual, "annual", 1, s)).toHaveLength(1);
    const q = accuracyLines(rev.quarterly, "quarterly", undefined, stSeries(rev.quarterly, "quarterly"));
    expect(q[2]).toContain("Three quarters ahead"); expect(q[2]).toContain("the range is not yet checked on later results");
    expect(accuracyLines(FC_UNCALIBRATED.kinds.revenue.annual, "annual")).toEqual([]);
    expect(aheadText(3, "annual")).toBe("three years ahead");
  });
  it("reads a point with its range, or with the reason it has none", () => {
    const s = stSeries(rev.annual, "annual");
    expect(stTooltip(s, 8)).toBe("FY27, estimate ₹11.32 lakh crore, up ₹56,757 Cr (+5.3%) on the year before; range ₹10.05 lakh crore to ₹13.70 lakh crore");
    expect(stTooltip(s, 11)).toBe(`FY30, estimate ₹13.25 lakh crore, up ₹67,421 Cr (+5.4%) on the year before; no range: ${TOO_WIDE}`);
    const q = stSeries(rev.quarterly, "quarterly");
    expect(stTooltip(q, 14)).toContain("(not yet checked on later results)"); expect(stTooltip(q, 12)).toContain("on the quarter before");
  });
  it("gives the table and the CSV the same numbers and reasons", () => {
    const s = stSeries(rev.annual, "annual");
    expect(stTableRows(s)[8]).toEqual(["FY27", "Estimate", "₹11.32 lakh crore", "₹10.05 lakh crore to ₹13.70 lakh crore", "Yes"]);
    expect(stTableRows(s)[11]).toEqual(["FY30", "Estimate", "₹13.25 lakh crore", `No range: ${TOO_WIDE}`, "—"]);
    const csv = stCsv("revenue", "RELIANCE", s, "Combination of tested models").split("\n");
    expect(csv[0]).toContain("Not a prediction or advice");
    expect(csv[1]).toBe("Period,Type,Value (Rs crore),Range low (Rs crore),Range high (Rs crore),Range checked on later results,Note");
    expect(csv).toContain("FY27,Estimate,1132432.06,1005153.31,1370436.52,Yes,");
    expect(csv).toContain(`FY30,Estimate,1324574.69,,,,${TOO_WIDE}`);
  });
  it("uses neutral words everywhere", () => {
    let t = "";
    for (const d of [FC_RELIANCE, FC_UNCALIBRATED, FC_SHORT_QUARTERS]) for (const k of ["revenue", "profit"] as const) for (const f of ["annual", "quarterly"] as const) {
      const b = d.kinds[k][f], s = stSeries(b, f);
      t += stSummary(k, s, "x") + accuracyLines(b, f, undefined, s).join(" ") + s.points.map((_, i) => stTooltip(s, i)).join(" ") + stCsv(k, "R", s, "x")
        + (b.note ?? "") + (b.reason ?? "") + (b.method ?? "") + (b.spread?.text ?? "") + (b.rangeWindow?.text ?? "");
    }
    expect(t + FC_RELIANCE.disclaimer).not.toMatch(BANNED);
  });
});

describe("the y-axis and ranges past it", () => {
  // the axis is set by the reported figures and the estimates, never by the band; a range past it is clipped at the plot edge and listed
  const wide = () => { const d = structuredClone(FC_RELIANCE); const p = d.kinds.revenue.annual.points?.[0]; if (p) p.hi = 5 * p.value!; return d; };
  const vals = (s: ReturnType<typeof stSeries>) => s.points.map((p) => p.value).filter((v): v is number => v != null);
  it("keeps the axis top within 1.35x of the largest value for every series", () => {
    for (const d of [FC_RELIANCE, FC_UNCALIBRATED, FC_SHORT_QUARTERS, wide()]) for (const k of ["revenue", "profit"] as const) for (const f of ["annual", "quarterly"] as const) {
      const v = vals(stSeries(d.kinds[k][f], f)); if (!v.length || Math.max(...v) <= 0) continue;
      const dom = stDomain(v);
      expect(dom.max).toBeLessThanOrEqual(AXIS_HEADROOM * Math.max(...v) + 1e-6);
      expect(dom.max).toBeGreaterThanOrEqual(Math.max(...v)); expect(dom.min).toBeLessThanOrEqual(Math.min(...v));
    }
  });
  it("lists an estimate whose range goes past the axis, and keeps its exact range in the table and CSV", () => {
    const s = stSeries(wide().kinds.revenue.annual, "annual"), dom = stDomain(vals(s));
    const p = s.points.find((x) => x.period === "FY27");
    expect(p?.hi).toBeGreaterThan(dom.max);
    expect(clippedPeriods(s, dom)).toContain("FY27");
    expect(stTableRows(s).find((r) => r[0] === "FY27")?.[3]).toBe(p ? rangeText(p) : "");
    expect(stCsv("revenue", "RELIANCE", s, "x").split("\n").find((l) => l.startsWith("FY27"))).toContain(String(p?.hi));
  });
});
