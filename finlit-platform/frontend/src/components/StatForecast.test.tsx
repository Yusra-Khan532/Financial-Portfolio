// "Statistical models (tested)" as drawn (forecasting v2, part 4): the reported periods a continuous solid line, the estimate dotted, the range a light
// band only where lo/hi exist (lighter where not yet checked, stopping where a range is not shown, with the reason), the quarterly view, the accuracy
// box (window, one short line per horizon, spread), the flat-profit note, the real method text and the reasons. Real answers of the backend's builder.
import { describe, expect, it } from "vitest";
import { renderToStaticMarkup } from "react-dom/server";
import { FC_RELIANCE, FC_SHORT_QUARTERS, FC_UNCALIBRATED } from "../lib/__fixtures__/forecast2Reliance";
import type { Forecast2, Freq } from "../lib/forecast2";
import type { Kind } from "../lib/outlook";
import { StatChartCard, StatDetails, type ForecastQuery } from "./StatForecast";

const BANNED = /\b(buy|sell|hold|target|best|recommend\w*|guarantee\w*|will reach|will grow|prediction of)\b/i;
const TOO_WIDE = "Past estimates this far ahead missed by too much for a useful range.";
const q = (data: Forecast2 = FC_RELIANCE): ForecastQuery => ({ data, isLoading: false, isFetching: false, error: null });
const card = (kind: Kind, freq: Freq, data?: Forecast2, maxH?: number) => renderToStaticMarkup(<StatChartCard sym="RELIANCE" kind={kind} q={q(data)} freq={freq} setFreq={() => {}} maxH={maxH} />);
const details = (kind: Kind, freq: Freq, data?: Forecast2, maxH?: number) => renderToStaticMarkup(<StatDetails kind={kind} q={q(data)} freq={freq} setFreq={() => {}} maxH={maxH} />);
// &amp; is decoded last, so an escaped "&amp;quot;" stays "&quot;" (one level of escaping, as rendered)
const text = (html: string) => html.replace(/<[^>]+>/g, " ").replace(/&#x27;/g, "'").replace(/&quot;/g, '"').replace(/&amp;/g, "&").replace(/\s+/g, " ");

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
    expect((est[0]?.match(/[ML]/g) ?? []).length).toBe(1 + 5);                              // the joint and five estimate years, ranged or not
    expect((html.match(/<circle[^>]*fill="var\(--s1\)"/g) ?? []).length).toBe(5 + 1);     // hollow dots, plus the legend sample
    expect(html).toContain("Forecast starts FY27");
  });
  it("stops the band at the last year with a range and says why the later years have none", () => {
    const bands = html.match(/<polygon class="ol-st-band[^"]*"[^>]*>/g) ?? [];
    expect(bands).toHaveLength(1);
    expect(bands[0]).toContain('class="ol-st-band"'); expect(bands[0]).toContain('fill-opacity="0.22"');
    expect(bands[0]?.match(/points="([^"]*)"/)?.[1].split(" ")).toHaveLength(8);                               // FY26 to FY29, bottom and top: 8 corners
    expect(text(html)).toContain(`No range for FY30 and FY31: ${TOO_WIDE}`);
  });
  it("draws the band lighter where the range is not yet checked, with a legend note", () => {
    const qh = card("revenue", "quarterly");
    const bands = qh.match(/<polygon class="ol-st-band[^"]*"[^>]*>/g) ?? [];
    expect(bands).toHaveLength(2);
    expect(bands[1]).toContain('class="ol-st-band is-unchecked"'); expect(bands[1]).toContain('fill-opacity="0.1"');
    expect(qh).toContain("Lighter: range not yet checked on later results");
    expect(html).not.toContain("Lighter: range");
  });
  it("draws no band before the first accuracy run, and says why", () => {
    const bare = card("revenue", "annual", FC_UNCALIBRATED);
    expect(bare).not.toContain("<polygon"); expect(bare).toContain('stroke-dasharray="2 5"');
    expect(text(bare)).toContain("No range for FY27, FY28, FY29, FY30 and FY31: The range appears after tonight's accuracy test has run.");
  });
  it("shows quarter labels on the quarterly view", () => {
    const qh = card("revenue", "quarterly");
    for (const l of ["Sep 2026", "Mar 2027", "Sep 2027"]) expect(qh).toContain(`>${l}</text>`);   // 16 quarters: every second label, counted back from the last
    expect(qh).toContain("Forecast starts Dec 2026"); expect(qh).not.toContain(">FY26<");
    expect(qh).toContain("read one quarter at a time");
    expect(qh).toMatch(/role="radio" aria-checked="true" class="on">Quarterly/);
  });
  it("has the Yearly | Quarterly switch, Show as table, Download CSV, the arrow-key reading and the real method", () => {
    expect(html).toMatch(/role="radio" aria-checked="true" class="on">Yearly/);
    expect(html).toContain("Show as table"); expect(html).toContain("Download CSV"); expect(html).toContain('tabindex="0"');
    expect(html).toContain("read one year at a time");
    expect(text(html)).toContain("How this estimate is made: Combination of tested models. Median of 3 models (drift, damped trend, theta), period by period. Figures used: revenue.");
    expect(html).not.toContain("naive, drift");
  });
  it("puts the flat-profit note above the chart", () => {
    const p = card("profit", "annual");
    const note = p.indexOf("ol-st-note"), plot = p.indexOf("ol-plot");
    expect(note).toBeGreaterThan(0); expect(note).toBeLessThan(plot);
    expect(text(p)).toContain("In past tests on 744 companies, no statistical model came closer than holding the latest year's profit flat");
  });
  it("gives the reason for a measure with no estimate", () => {
    const p = card("profit", "quarterly", FC_SHORT_QUARTERS);
    expect(p).not.toContain("ol-st-est"); expect(text(p)).toContain("Needs at least 8 quarters reported one after another for a tested estimate");
    expect(p).toContain("Quarterly");   // the switch stays, so the reader can go back to yearly
  });
  it("shows a loading skeleton and an error like the other cards", () => {
    expect(renderToStaticMarkup(<StatChartCard sym="X" kind="revenue" q={{ isLoading: true, isFetching: true, error: null }} freq="annual" setFreq={() => {}} />)).toContain("ol-skel");
    const err = renderToStaticMarkup(<StatChartCard sym="X" kind="revenue" q={{ isLoading: false, isFetching: false, error: { status: 404, body: {} } as never }} freq="annual" setFreq={() => {}} />);
    expect(err).toContain('role="alert"'); expect(err).toContain("not stored yet");
  });
});

describe("the tested estimate's details", () => {
  it("lists each period's estimate, range and whether the range was checked, and the reason where there is no range", () => {
    const h = details("revenue", "annual"), t = text(h);
    expect(t).toContain("FY26 Reported 10,75,675");
    expect(t).toContain("FY27 11,32,432 10,05,153 to 13,70,437 scaled Yes");
    expect(t).toContain(`FY30 13,24,575 No range ${TOO_WIDE} —`);
    const qt = details("revenue", "quarterly");
    expect(qt).toContain('class="is-est is-unchecked"'); expect(text(qt)).toContain("Not yet");
    expect(text(qt)).toContain("“Not yet”: This range could not yet be checked on later results (too few later reports). It is drawn lighter.");
  });
  it("says how accurate this has been: the window, one short line per horizon, the spread", () => {
    const t = text(details("revenue", "annual"));
    expect(t).toContain("How accurate has this been Ranges come from how estimates missed in FY24 to FY26 results.");
    expect(t).toContain("One year ahead: in past tests on 239 estimates from 82 large companies, half were within 6.5% of the reported figure and 79.3% fell inside the range.");
    expect(t).toContain("Four years ahead: in past tests on 124 estimates from 76 large companies, half were within 35.9% of the reported figure; no range is shown this far ahead.");
    expect(t).toContain("Ranges marked 'scaled' are sized to how much this company's revenue has moved");
    expect(t).toContain("Each range is set so that about 80% of later results fall inside it");
    expect(text(details("revenue", "annual", undefined, 1))).not.toContain("Two years ahead");   // only the horizons shown
  });
  it("shows the flat-profit note, the method and the disclaimer", () => {
    const t = text(details("profit", "annual"));
    expect(t).toContain("so this estimate holds it flat"); expect(t).toContain("How this estimate is made: Latest year held flat. The latest reported year's figure, held flat for every year ahead.");
    expect(t).toContain("Not a prediction or advice. Information only, not investment advice.");
  });
  it("before the first accuracy run, says the range appears after tonight's test, with no accuracy lines", () => {
    const t = text(details("revenue", "annual", FC_UNCALIBRATED));
    expect(t).toContain("No range The range appears after tonight's accuracy test has run."); expect(t).not.toContain("estimates from");
  });
  it("gives the reason for an unavailable measure", () => {
    const t = text(details("profit", "quarterly", FC_SHORT_QUARTERS));
    expect(t).toContain("No estimate."); expect(t).toContain("Needs at least 8 quarters reported one after another"); expect(t).not.toContain("How accurate");
  });
  it("uses neutral words everywhere", () => {
    let all = "";
    for (const d of [FC_RELIANCE, FC_UNCALIBRATED, FC_SHORT_QUARTERS]) for (const k of ["revenue", "profit"] as const) for (const f of ["annual", "quarterly"] as const) all += text(card(k, f, d)) + text(details(k, f, d));
    expect(all.match(BANNED)?.[0] ?? null).toBeNull();
  });
});

describe("a range past the axis", () => {
  // the axis is set by the reported figures and estimates (top at most 1.35x the largest), not by the band; a band past it is clipped at the plot edge
  const wide = structuredClone(FC_RELIANCE);
  const p = wide.kinds.revenue.annual.points?.[0];
  if (p) p.hi = 5 * p.value;   // FY27: hi 5x the estimate
  const html = card("revenue", "annual", wide);
  const H = 310, PT = 30, PB = 30;
  it("keeps the axis top within 1.35x of the largest reported or estimated value", () => {
    const vals = [...(wide.kinds.revenue.annual.history ?? []).map((h) => h.value), ...(wide.kinds.revenue.annual.points ?? []).map((x) => x.value)].filter((v): v is number => v != null);
    const ticks = [...html.matchAll(/<text[^>]*class="ol-ax mono"[^>]*>([^<]*)<\/text>/g)].map((m) => m[1]);
    expect(ticks.length).toBeGreaterThan(2);
    const unitName = html.match(/<text x="4" y="14"[^>]*>([^<]*)<\/text>/)?.[1] ?? "";
    const mult = /lakh crore/.test(unitName) ? 1e5 : 1;
    const top = Math.max(...ticks.map((t) => Number(t.replace(/[^0-9.\-]/g, "")) * mult));
    expect(top).toBeLessThanOrEqual(1.35 * Math.max(...vals));
    expect(top).toBeLessThan(p?.hi ?? 0);
  });
  it("keeps every band corner inside the plot", () => {
    const ys = (html.match(/<polygon class="ol-st-band[^"]*"[^>]*>/g) ?? []).flatMap((b) => (b.match(/points="([^"]*)"/)?.[1] ?? "").split(" ").map((c) => Number(c.split(",")[1])));
    expect(ys.length).toBeGreaterThan(0);
    for (const y of ys) { expect(y).toBeGreaterThanOrEqual(PT); expect(y).toBeLessThanOrEqual(H - PB); }
  });
  it("marks the clipped edge and says so under the chart, keeping the exact range in the table", () => {
    expect(html).toMatch(/<path class="ol-st-clip"/);
    expect(text(html)).toMatch(/The range for [^.]*FY27[^.]* goes beyond the chart; see the table\./);
    expect(text(html)).not.toMatch(BANNED);
  });
});
