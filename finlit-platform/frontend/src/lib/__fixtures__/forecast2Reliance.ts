// A GET /api/forecast/RELIANCE answer in the shape of docs/forecast/API.md, for the page's tests (the server side is built separately).
// Figures are rupees crore, made up in the scale of the company's reported history; they test the drawing, not the company.
import type { FcSeries, Forecast2 } from "../forecast2";

const quarters = ["Jun 2023", "Sep 2023", "Dec 2023", "Mar 2024", "Jun 2024", "Sep 2024", "Dec 2024", "Mar 2025", "Jun 2025", "Sep 2025", "Dec 2025", "Mar 2026", "Jun 2026", "Sep 2026"];
const qRev = [207559, 231886, 225086, 236533, 231784, 231535, 239986, 261388, 243632, 254623, 265010, 270118, 262871, 276540];

export const FC_RELIANCE: Forecast2 = {
  symbol: "RELIANCE", name: "Reliance Industries Ltd", statement: "consolidated", isLender: false, sizeBucket: "Large",
  asOf: { yearly: "FY26", quarterly: "Sep 2026" },
  calibratedAt: "2026-12-13T21:40:00Z",
  kinds: {
    revenue: {
      annual: {
        available: true, reason: null, model: "combination", modelLabel: "Combination of tested models",
        method: "Median of 4 models (naive, drift, damped trend, Theta), year by year.", unit: "Cr",
        history: [["FY19", 568337], ["FY20", 596679], ["FY21", 466307], ["FY22", 699962], ["FY23", 877835], ["FY24", 899041], ["FY25", 964693], ["FY26", 1019870]].map(([period, value]) => ({ period: period as string, value: value as number })),
        points: [
          { period: "FY27", value: 1050000, lo: 920000, hi: 1170000, rangeChecked: true },
          { period: "FY28", value: 1102000, lo: 905000, hi: 1290000, rangeChecked: true },
          { period: "FY29", value: 1151000, lo: 890000, hi: 1405000, rangeChecked: true },
          { period: "FY30", value: 1198000, lo: 860000, hi: 1530000, rangeChecked: true },
          { period: "FY31", value: 1243000, lo: 835000, hi: 1660000, rangeChecked: false },
        ],
        rangeLevel: 80,
        accuracy: [
          { h: 1, n: 749, mdape: 11.8, coverage: 84.1, beatsNaivePct: 58.0 },
          { h: 2, n: 702, mdape: 17.4, coverage: 82.6, beatsNaivePct: 57.1 },
          { h: 3, n: 655, mdape: 22.9, coverage: 81.0, beatsNaivePct: 56.3 },
          { h: 4, n: 610, mdape: 27.5, coverage: 90.2, beatsNaivePct: 55.0 },
        ],
        note: null,
      },
      quarterly: {
        available: true, reason: null, model: "combination", modelLabel: "Combination of tested models",
        method: "Median of 4 models (naive, drift, damped trend, Theta), quarter by quarter.", unit: "Cr",
        history: quarters.map((period, i) => ({ period, value: qRev[i] })),
        points: [
          { period: "Dec 2026", value: 280400, lo: 258000, hi: 301500, rangeChecked: true },
          { period: "Mar 2027", value: 284100, lo: 254800, hi: 312000, rangeChecked: true },
          { period: "Jun 2027", value: 287600, lo: 251300, hi: 321900, rangeChecked: true },
          { period: "Sep 2027", value: 291000, lo: 247700, hi: 331600, rangeChecked: false },
        ],
        rangeLevel: 80,
        accuracy: [
          { h: 1, n: 2380, mdape: 6.2, coverage: 81.5, beatsNaivePct: 52.4 },
          { h: 2, n: 2310, mdape: 8.9, coverage: 80.7, beatsNaivePct: 53.0 },
          { h: 3, n: 2240, mdape: 11.3, coverage: 79.9, beatsNaivePct: 53.8 },
        ],
        note: null,
      },
    },
    profit: {
      annual: {
        available: true, reason: null, model: "naive", modelLabel: "Latest year held flat",
        method: "The latest reported year's net profit, held for each estimate year.", unit: "Cr",
        history: [["FY19", 39588], ["FY20", 39354], ["FY21", 49128], ["FY22", 60705], ["FY23", 66702], ["FY24", 69621], ["FY25", 69648], ["FY26", 74210]].map(([period, value]) => ({ period: period as string, value: value as number })),
        points: [
          { period: "FY27", value: 74210, lo: 58600, hi: 90500, rangeChecked: true },
          { period: "FY28", value: 74210, lo: 51900, hi: 99700, rangeChecked: true },
          { period: "FY29", value: 74210, lo: 47100, hi: 107600, rangeChecked: true },
          { period: "FY30", value: 74210, lo: 43000, hi: 114900, rangeChecked: true },
          { period: "FY31", value: 74210, lo: 39800, hi: 121300, rangeChecked: false },
        ],
        rangeLevel: 80,
        accuracy: [
          { h: 1, n: 731, mdape: 19.6, coverage: 80.8, beatsNaivePct: null },
          { h: 2, n: 688, mdape: 28.4, coverage: 79.2, beatsNaivePct: null },
          { h: 3, n: 640, mdape: 35.1, coverage: 78.4, beatsNaivePct: null },
        ],
        note: "Profit is held at the latest year's figure: in past tests on listed companies, no statistical model came closer than that for yearly profit.",
      },
      quarterly: {
        available: false, reason: "Fewer than 12 quarters of net profit are stored for this company, so no quarterly estimate is made.",
        model: null, modelLabel: null, method: null, unit: "Cr", history: [], points: [], rangeLevel: null, accuracy: [], note: null,
      },
    },
  },
  disclaimer: "Estimates from the company's own reported history, with ranges from how far such estimates missed in past tests. Not a prediction or advice.",
};

/** The same answer before the first accuracy test: no ranges, no accuracy, `calibratedAt` null. */
const bare = (s: FcSeries): FcSeries => ({ ...s, points: (s.points ?? []).map((p) => ({ ...p, lo: null, hi: null })), accuracy: [], rangeLevel: null });
const k = FC_RELIANCE.kinds;
export const FC_UNCALIBRATED: Forecast2 = {
  ...FC_RELIANCE, calibratedAt: null,
  kinds: { revenue: { annual: bare(k.revenue.annual), quarterly: bare(k.revenue.quarterly) }, profit: { annual: bare(k.profit.annual), quarterly: bare(k.profit.quarterly) } },
};
