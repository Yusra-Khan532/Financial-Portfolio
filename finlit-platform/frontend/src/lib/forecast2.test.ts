// Forecasting v2, part 4: the pure parts of "Statistical models (tested)" (series, band runs, accuracy sentences, tooltip, table, CSV),
// on a fixture in the shape of docs/forecast/API.md.
import { describe, expect, it } from "vitest";
import { FC_RELIANCE, FC_UNCALIBRATED } from "./__fixtures__/forecast2Reliance";
import { QUARTERS_SHOWN, accuracyLines, aheadText, bandRuns, rangeMissing, stCsv, stSeries, stSummary, stTableRows, stTooltip } from "./forecast2";

const BANNED = /\b(buy|sell|hold|target|best|recommend\w*|guarantee\w*|will reach|will grow|prediction of)\b/i;
const rev = FC_RELIANCE.kinds.revenue, prof = FC_RELIANCE.kinds.profit;

describe("stSeries", () => {
  it("puts the reported years first, then the estimates, joined at the latest reported year", () => {
    const s = stSeries(rev.annual, "annual");
    expect(s.points.map((p) => p.period)).toEqual(["FY19", "FY20", "FY21", "FY22", "FY23", "FY24", "FY25", "FY26", "FY27", "FY28", "FY29", "FY30", "FY31"]);
    expect(s.lastActual).toBe(7); expect(s.firstEstimate).toBe(8);
    expect(s.points[12]).toMatchObject({ status: "estimate", lo: 835000, hi: 1660000, checked: false, h: 5 });
  });
  it("keeps only the first estimates for the forecast period chosen", () => {
    expect(stSeries(rev.annual, "annual", 3).points.filter((p) => p.status === "estimate").map((p) => p.period)).toEqual(["FY27", "FY28", "FY29"]);
  });
  it("draws the last 12 quarters and the next 4 for quarterly figures", () => {
    const s = stSeries(rev.quarterly, "quarterly");
    expect(s.points.filter((p) => p.status === "actual")).toHaveLength(QUARTERS_SHOWN);
    expect(s.points[0].period).toBe("Dec 2023"); expect(s.points[s.lastActual].period).toBe("Sep 2026");
    expect(s.points.filter((p) => p.status === "estimate").map((p) => p.period)).toEqual(["Dec 2026", "Mar 2027", "Jun 2027", "Sep 2027"]);
  });
  it("draws no estimate for an unavailable measure or after a gap", () => {
    expect(stSeries(prof.quarterly, "quarterly").points).toHaveLength(0);
    const gap = { ...rev.annual, history: [...(rev.annual.history ?? []).slice(0, -1), { period: "FY26", value: null }] };
    expect(stSeries(gap, "annual").firstEstimate).toBe(-1);
  });
});

describe("bandRuns", () => {
  it("opens the band at the latest reported year and splits it where the range is not yet checked", () => {
    const runs = bandRuns(stSeries(rev.annual, "annual"));
    expect(runs).toEqual([{ idx: [7, 8, 9, 10, 11], checked: true }, { idx: [11, 12], checked: false }]);
  });
  it("draws no band without lo and hi", () => {
    expect(bandRuns(stSeries(FC_UNCALIBRATED.kinds.revenue.annual, "annual"))).toEqual([]);
    expect(rangeMissing(FC_UNCALIBRATED, stSeries(FC_UNCALIBRATED.kinds.revenue.annual, "annual"))).toBe(true);
    expect(rangeMissing(FC_RELIANCE, stSeries(rev.annual, "annual"))).toBe(false);
  });
  it("breaks the band at a point with no range", () => {
    const s = stSeries({ ...rev.annual, points: (rev.annual.points ?? []).map((p, i) => (i === 2 ? { ...p, lo: null, hi: null } : p)) }, "annual");
    expect(bandRuns(s)).toEqual([{ idx: [7, 8, 9], checked: true }, { idx: [11, 12], checked: false }]);
  });
});

describe("words", () => {
  it("writes one accuracy sentence per horizon, with the measured numbers", () => {
    const l = accuracyLines(rev.annual, "annual");
    expect(l).toHaveLength(4);
    expect(l[0]).toBe("In past tests (749 estimates checked against later results), half the estimates one year ahead were within 11.8% of the reported figure, and 84.1% of reported figures fell inside the range. This method came closer than the latest figure held flat in 58.0% of them.");
    expect(accuracyLines(rev.annual, "annual", 1)).toHaveLength(1);
    expect(accuracyLines(rev.quarterly, "quarterly")[1]).toContain("two quarters ahead were within 8.9%");
    expect(accuracyLines(prof.annual, "annual")[0]).not.toContain("came closer than the latest figure");   // the flat method is not compared with itself
    expect(aheadText(3, "annual")).toBe("three years ahead");
  });
  it("reads a point with its range, and says when the range is not yet checked", () => {
    const s = stSeries(rev.annual, "annual");
    expect(stTooltip(s, 8)).toBe("FY27, estimate ₹10.50 lakh crore, up ₹30,130 Cr (+3.0%) on the year before; range ₹9.20 lakh crore to ₹11.70 lakh crore");
    expect(stTooltip(s, 12)).toContain("(not yet checked on later results)");
    expect(stTooltip(stSeries(rev.quarterly, "quarterly"), 12)).toContain("on the quarter before");
  });
  it("gives the table and the CSV the same numbers", () => {
    const s = stSeries(rev.annual, "annual");
    expect(stTableRows(s)[8]).toEqual(["FY27", "Estimate", "₹10.50 lakh crore", "₹9.20 lakh crore to ₹11.70 lakh crore", "Yes"]);
    expect(stTableRows(s)[12][4]).toBe("Not yet"); expect(stTableRows(s)[0][3]).toBe("—");
    const csv = stCsv("revenue", "RELIANCE", s, "Combination of tested models").split("\n");
    expect(csv[0]).toContain("Not a prediction or advice"); expect(csv[1]).toBe("Period,Type,Value (Rs crore),Range low (Rs crore),Range high (Rs crore),Range checked on later results");
    expect(csv).toContain("FY31,Estimate,1243000,835000,1660000,Not yet");
  });
  it("uses neutral words everywhere", () => {
    let t = "";
    for (const k of ["revenue", "profit"] as const) for (const f of ["annual", "quarterly"] as const) {
      const s = stSeries(FC_RELIANCE.kinds[k][f], f);
      t += stSummary(k, s, "x") + accuracyLines(FC_RELIANCE.kinds[k][f], f).join(" ") + s.points.map((_, i) => stTooltip(s, i)).join(" ") + stCsv(k, "R", s, "x") + (FC_RELIANCE.kinds[k][f].note ?? "") + (FC_RELIANCE.kinds[k][f].reason ?? "");
    }
    expect(t + FC_RELIANCE.disclaimer).not.toMatch(BANNED);
  });
});
