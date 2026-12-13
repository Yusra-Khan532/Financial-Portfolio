// "Statistical models (tested)" as drawn (forecasting v2, part 4): the reported periods a continuous solid line, the estimate dotted, the range a light
// band only where lo/hi exist (lighter where not yet checked), the quarterly view, the accuracy sentences, the flat-profit note and the reasons.
import { describe, expect, it } from "vitest";
import { renderToStaticMarkup } from "react-dom/server";
import { FC_RELIANCE, FC_UNCALIBRATED } from "../lib/__fixtures__/forecast2Reliance";
import type { Forecast2, Freq } from "../lib/forecast2";
import type { Kind } from "../lib/outlook";
import { StatChartCard, StatDetails, type ForecastQuery } from "./StatForecast";

const BANNED = /\b(buy|sell|hold|target|best|recommend\w*|guarantee\w*|will reach|will grow|prediction of)\b/i;
const q = (data: Forecast2 = FC_RELIANCE): ForecastQuery => ({ data, isLoading: false, isFetching: false, error: null });
const card = (kind: Kind, freq: Freq, data?: Forecast2, maxH?: number) => renderToStaticMarkup(<StatChartCard sym="RELIANCE" kind={kind} q={q(data)} freq={freq} setFreq={() => {}} maxH={maxH} />);
const details = (kind: Kind, freq: Freq, data?: Forecast2, maxH?: number) => renderToStaticMarkup(<StatDetails kind={kind} q={q(data)} freq={freq} setFreq={() => {}} maxH={maxH} />);
const text = (html: string) => html.replace(/<[^>]+>/g, " ").replace(/&#x27;/g, "'").replace(/&amp;/g, "&").replace(/&quot;/g, '"').replace(/\s+/g, " ");

describe("the tested estimate's chart card", () => {
  const html = card("revenue", "annual");
  it("draws the reported years as one continuous solid line with filled dots", () => {
    const rep = html.match(/<path class="ol-st-rep"[^>]*>/g) ?? [];
    expect(rep).toHaveLength(1);
    expect(rep[0]).not.toContain("stroke-dasharray");
    expect((rep[0]?.match(/[ML]/g) ?? []).length).toBe(8);                                  // FY19 to FY26 in one path
    expect((html.match(/<circle[^>]*fill="var\(--c1\)"/g) ?? []).length).toBe(8 + 1);     // filled dots, plus the legend sample
  });
  it("draws the estimate as a dotted line with round ends and hollow dots, joined at the latest reported year", () => {
    const est = html.match(/<path class="ol-st-est"[^>]*>/g) ?? [];
    expect(est).toHaveLength(1);
    expect(est[0]).toContain('stroke-dasharray="2 5"'); expect(est[0]).toContain('stroke-linecap="round"');
    expect((est[0]?.match(/[ML]/g) ?? []).length).toBe(1 + 5);                              // the joint and five estimate years
    expect((html.match(/<circle[^>]*fill="var\(--s1\)"/g) ?? []).length).toBe(5 + 1);     // hollow dots, plus the legend sample
    expect(html).toContain("Forecast starts FY27");
  });
  it("draws the range as a light band, lighter where it has not yet been checked, with a legend note", () => {
    const bands = html.match(/<polygon class="ol-st-band[^"]*"[^>]*>/g) ?? [];
    expect(bands).toHaveLength(2);
    expect(bands[0]).toContain('class="ol-st-band"'); expect(bands[0]).toContain('fill-opacity="0.22"');
    expect(bands[1]).toContain('class="ol-st-band is-unchecked"'); expect(bands[1]).toContain('fill-opacity="0.1"');
    expect(html).toContain("Lighter: range not yet checked on later results");
  });
  it("draws no band when the estimates carry no range, and says why", () => {
    const bare = card("revenue", "annual", FC_UNCALIBRATED);
    expect(bare).not.toContain("<polygon"); expect(bare).not.toContain("Lighter: range");
    expect(bare).toContain('stroke-dasharray="2 5"');
    expect(text(bare)).toContain("The range appears after tonight's accuracy test has run.");
  });
  it("keeps the band to the checked years for a 1-year period", () => {
    const one = card("revenue", "annual", undefined, 1);
    expect(one.match(/<polygon/g)).toHaveLength(1); expect(one).not.toContain("is-unchecked");
  });
  it("shows quarter labels on the quarterly view", () => {
    const qh = card("revenue", "quarterly");
    for (const l of ["Sep 2026", "Mar 2027", "Sep 2027"]) expect(qh).toContain(`>${l}</text>`);   // 16 quarters: every second label, counted back from the last
    expect(qh).toContain("Forecast starts Dec 2026"); expect(qh).not.toContain(">FY26<");
    expect(qh).toContain("read one quarter at a time");
    expect(qh).toMatch(/role="radio" aria-checked="true" class="on">Quarterly/);
  });
  it("has the Yearly | Quarterly switch, Show as table, Download CSV and the arrow-key reading", () => {
    expect(html).toMatch(/role="radio" aria-checked="true" class="on">Yearly/);
    expect(html).toContain("Show as table"); expect(html).toContain("Download CSV"); expect(html).toContain('tabindex="0"');
    expect(html).toContain("read one year at a time");
    expect(text(html)).toContain("How this estimate is made: Combination of tested models. Median of 4 models");
  });
  it("puts the flat-profit note above the chart", () => {
    const p = card("profit", "annual");
    const note = p.indexOf("ol-st-note"), plot = p.indexOf("ol-plot");
    expect(note).toBeGreaterThan(0); expect(note).toBeLessThan(plot);
    expect(text(p)).toContain("Profit is held at the latest year's figure");
  });
  it("gives the reason for a measure with no estimate", () => {
    const p = card("profit", "quarterly");
    expect(p).not.toContain("<svg width"); expect(text(p)).toContain("Fewer than 12 quarters of net profit are stored");
    expect(p).toContain("Quarterly");   // the switch stays, so the reader can go back to yearly
  });
  it("shows a loading skeleton and an error like the other cards", () => {
    expect(renderToStaticMarkup(<StatChartCard sym="X" kind="revenue" q={{ isLoading: true, isFetching: true, error: null }} freq="annual" setFreq={() => {}} />)).toContain("ol-skel");
    const err = renderToStaticMarkup(<StatChartCard sym="X" kind="revenue" q={{ isLoading: false, isFetching: false, error: { status: 404, body: {} } as never }} freq="annual" setFreq={() => {}} />);
    expect(err).toContain('role="alert"'); expect(err).toContain("not stored yet");
  });
});

describe("the tested estimate's details", () => {
  it("lists each period's estimate, range and whether the range was checked", () => {
    const t = text(details("revenue", "annual"));
    expect(t).toContain("FY26 Reported 10,19,870");
    expect(t).toContain("FY27 10,50,000 9,20,000 to 11,70,000 Yes");
    expect(t).toContain("FY31 12,43,000 8,35,000 to 16,60,000 Not yet");
    expect(details("revenue", "annual")).toContain('class="is-est is-unchecked"');
  });
  it("says how accurate this has been, per horizon, with the measured numbers", () => {
    const t = text(details("revenue", "annual"));
    expect(t).toContain("How accurate has this been");
    expect(t).toContain("half the estimates one year ahead were within 11.8% of the reported figure, and 84.1% of reported figures fell inside the range");
    expect(t).toContain("749 estimates"); expect(t).toContain("three years ahead were within 22.9%");
    expect(t).toContain("about 80% of reported figures in past tests fell inside it");
    expect(text(details("revenue", "annual", undefined, 1))).not.toContain("two years ahead");   // only the horizons shown
  });
  it("shows the flat-profit note, the method and the disclaimer", () => {
    const t = text(details("profit", "annual"));
    expect(t).toContain("Profit is held at the latest year's figure"); expect(t).toContain("How this estimate is made: Latest year held flat.");
    expect(t).toContain("Not a prediction or advice. Information only, not investment advice.");
  });
  it("gives the reason for an unavailable measure", () => {
    const t = text(details("profit", "quarterly"));
    expect(t).toContain("No estimate."); expect(t).toContain("Fewer than 12 quarters of net profit are stored"); expect(t).not.toContain("How accurate");
  });
  it("uses neutral words everywhere", () => {
    let all = "";
    for (const k of ["revenue", "profit"] as const) for (const f of ["annual", "quarterly"] as const) all += text(card(k, f)) + text(details(k, f)) + text(card(k, f, FC_UNCALIBRATED)) + text(details(k, f, FC_UNCALIBRATED));
    expect(all).not.toMatch(BANNED);
  });
});
