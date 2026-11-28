// Task #395 (Profit and revenue forecasting redesign): the takeaways' numbers in semibold, the year table's estimate rows set apart, and the chart cards'
// title, line and controls together at the top.
import { renderToStaticMarkup } from "react-dom/server";
import { describe, expect, it } from "vitest";
import { YearTable, boldNumbers } from "./Outlook";
import { OutlookChart, buildSeries } from "../charts/OutlookChart";
import type { Outlook } from "../lib/outlook";

const html = (n: React.ReactNode) => renderToStaticMarkup(<>{n}</>);
const d = { kind: "profit", forecast: { available: true, reason: null, rule: "The weighted rate is held constant for every forecast year.", base: { period: "FY26", valueCr: 49210 },
  years: [{ period: "FY27", valueCr: 51395, growthPct: 4.44, changeCr: 2185 }, { period: "FY28", valueCr: 53677, growthPct: 4.44, changeCr: 2282 }] }, rate: { ratePct: 4.44, rows: [], unavailable: [] } } as unknown as Outlook;

describe("task #395", () => {
  it("bolds the figures of a takeaway but never the digits of a year label", () => {
    const out = html(boldNumbers("Profit is estimated to grow 4.4% in FY27, from ₹49,210 Cr to ₹51,395 Cr, adding +2.33 points."));
    expect(out).toContain("<b>4.4%</b>"); expect(out).toContain("<b>₹49,210 Cr</b>"); expect(out).toContain("<b>₹51,395 Cr</b>"); expect(out).toContain("<b>+2.33 points</b>");
    expect(out).toContain("in FY27,"); expect(out).not.toContain("<b>27");
  });
  it("sets estimate rows apart from the reported row, with a Type mark on each", () => {
    const out = html(<YearTable d={d} />);
    expect(out.match(/class="is-est"/g)?.length).toBe(2); expect(out.match(/class="is-rep"/g)?.length).toBe(1);
    expect(out).toContain('<span class="ol-type">Reported</span>'); expect(out).toContain('<span class="ol-type est">Estimate</span>');
    expect(out).toContain("<b>+4.44%</b>");
  });
  it("draws the card title, its colour bar and its line beside Show as table and Download CSV", () => {
    const s = buildSeries([{ period: "FY25", valueCr: 100, reportedCr: 100, adjusted: false }, { period: "FY26", valueCr: 110, reportedCr: 110, adjusted: false }], [{ period: "FY27", valueCr: 120, growthPct: 9, changeCr: 10 }]);
    const out = renderToStaticMarkup(<OutlookChart kind="revenue" symbol="X" series={s} who="FinLit model" horizonLabel="short-term" title="Revenue: reported and estimate" sub="Revenue · ₹ crore" titleId="t1" />);
    const top = out.slice(out.indexOf("ol-chart-top"), out.indexOf("ol-plot"));
    expect(top).toContain('id="t1"'); expect(top).toContain("Revenue: reported and estimate"); expect(top).toContain("ol-cc-ac"); expect(top).toContain("Revenue · ₹ crore");
    expect(top).toContain("Show as table"); expect(top).toContain("Download CSV");
    expect(out).toContain("Forecast starts FY27"); expect(out).toContain('stroke-dasharray="4 4"');   // the boundary between reported and estimated years
  });
});
