// "Statistical models (tested)" on /outlook/:symbol (forecasting v2, part 4): the chart card of one measure and its details panel (estimate table,
// how accurate this has been, how it is made). Data: GET /api/forecast/{symbol} (lib/forecast2.ts, docs/forecast/API.md). Describes only.
import { useMemo } from "react";
import { KIND_LABEL, type Kind } from "../lib/outlook";
import { fmtCr } from "../lib/outlookChart";
import { nf } from "../lib/format";
import { Icon } from "../lib/icons";
import { FREQS, NO_RANGE_YET, accuracyLines, listPeriods, noRangeNotes, rangeMissing, rangeText, stSeries, type Forecast2, type Freq, type FcSeries, type StSeries } from "../lib/forecast2";
import type { ApiError } from "../lib/api";
import { ForecastChart } from "../charts/ForecastChart";
import { Info } from "./Info";

export type ForecastQuery = { data?: Forecast2; isLoading: boolean; isFetching: boolean; error: ApiError | null };
export const STAT_LABEL = "Statistical models (tested)";
const FREQ_WORD: Record<Freq, string> = { annual: "Yearly", quarterly: "Quarterly" };

/** Yearly | Quarterly, one per measure (the chart card and the details tab of that measure share it). */
export function FreqSwitch({ kind, value, onChange, where }: { kind: Kind; value: Freq; onChange: (f: Freq) => void; where: string }) {
  const id = `ol-st-fq-${where}-${kind}`;
  return (
    <span className="ol-st-freq" role="radiogroup" aria-labelledby={id}>
      <span id={id} className="sr-only">{KIND_LABEL[kind]}: yearly or quarterly figures</span>
      {FREQS.map((f) => <button key={f.key} type="button" role="radio" aria-checked={value === f.key} className={value === f.key ? "on" : ""} onClick={() => onChange(f.key)}>{f.label}</button>)}
    </span>
  );
}

function Skel() {
  return <div className="ol-skel" aria-busy="true" aria-label="Loading the estimate"><div className="sk-lines"><i /><i /><i /><i /><i /></div></div>;
}

const errorText = (e: ApiError) => (e.status === 404 ? "This company's report is not stored yet. Open its page once, then come back." : (e.body?.detail as string) || "Could not load the tested estimate.");
const labelOf = (s: FcSeries | null | undefined) => s?.modelLabel || "tested model";

/** The measure's note (e.g. profit held flat), shown above the chart and the table when there is one. */
const Note = ({ s }: { s: FcSeries | null | undefined }) => (s?.note ? <p className="ol-st-note" role="note"><Icon name="info" /><span>{s.note}</span></p> : null);
const HowMade = ({ s }: { s: FcSeries | null | undefined }) => (s?.available && (s.modelLabel || s.method) ? (
  <p className="ol-st-how"><b>How this estimate is made:</b> {s.modelLabel}{s.modelLabel && s.method ? ". " : ""}{s.method}{s.basis ? <> Figures used: {s.basis}.</> : null}</p>) : null);
/** Estimates drawn without a range, each group with its reason (the band stops at the last point with a range). */
const NoRange = ({ series }: { series: StSeries }) => <>{noRangeNotes(series).map((g) => <p key={g.reason} className="ol-st-small ol-st-norange">No range for {listPeriods(g.periods)}: {g.reason}</p>)}</>;

/** One measure's chart card in the two-card row. */
export function StatChartCard({ sym, kind, q, freq, setFreq, maxH }: { sym: string; kind: Kind; q: ForecastQuery; freq: Freq; setFreq: (f: Freq) => void; maxH?: number }) {
  const s = q.data?.kinds?.[kind]?.[freq] ?? null;
  const series = useMemo(() => stSeries(s, freq, freq === "annual" ? maxH : undefined), [s, freq, maxH]);
  const hid = `ol-ch-${kind}`;
  const what = `The solid line and filled dots are the ${kind === "profit" ? "net profit" : "revenue"} the company reported each ${freq === "annual" ? "financial year" : "quarter"}. The dotted line and hollow dots after the divider are the estimate of the method that came closest in past tests, and the light band is its range: how far such estimates missed before. Estimates are not results.`;
  const title = <>{KIND_LABEL[kind]}: reported and estimate <Info g={{ key: hid + "-st", label: `${KIND_LABEL[kind]}: reported and estimate`, what }} /></>;
  const sub = <><b>{KIND_LABEL[kind]}</b> · ₹ crore · {FREQ_WORD[freq]} · {STAT_LABEL}</>;
  const sw = <FreqSwitch kind={kind} value={freq} onChange={setFreq} where="card" />;
  const head = <div className="ol-chart-top has-title"><div className="ol-cc-t"><i className="ol-cc-ac" style={{ background: kind === "revenue" ? "var(--c1)" : "var(--c2)" }} aria-hidden="true" /><div><h2 id={hid} className="ol-cc-h">{title}</h2><p className="ol-cc-sub">{sub}</p></div></div><div className="ol-chart-acts">{sw}</div></div>;
  return (
    <section className={"card ol-chartcard ol-st-card ol-cc-" + kind + (q.isFetching ? " is-busy" : "")} aria-labelledby={hid} aria-busy={q.isFetching}>
      {q.isLoading && !q.data ? <>{head}<Skel /></> : q.error && !q.data ? <>{head}<p className="formerr" role="alert">{errorText(q.error)}</p></> : !s ? head : series.points.length === 0 ? (
        <>{head}<p className="ol-empty" role="note"><b>No estimate drawn.</b> {s.reason || "No reported figures are stored for this measure."}</p></>
      ) : (
        <>
          <ForecastChart kind={kind} symbol={sym} series={series} label={labelOf(s)} title={title} sub={sub} titleId={hid} controls={sw} lead={<Note s={s} />} />
          {!s.available && <p className="ol-empty" role="note"><b>No estimate drawn.</b> {s.reason}</p>}
          <NoRange series={series} />
          {rangeMissing(q.data, series) && <p className="ol-st-small">{NO_RANGE_YET}</p>}
          <HowMade s={s} />
        </>)}
    </section>
  );
}

/** The details tab of one measure: the estimate table, how accurate this has been, how it is made, and the disclaimer. */
export function StatDetails({ kind, q, freq, setFreq, maxH }: { kind: Kind; q: ForecastQuery; freq: Freq; setFreq: (f: Freq) => void; maxH?: number }) {
  const d = q.data, s = d?.kinds?.[kind]?.[freq] ?? null;
  const series = useMemo(() => stSeries(s, freq, freq === "annual" ? maxH : undefined), [s, freq, maxH]);
  const hid = `ol-st-det-${kind}`;
  const est = series.points.filter((p) => p.status === "estimate");
  const last = series.lastActual >= 0 ? series.points[series.lastActual] : null;
  const acc = accuracyLines(s, freq, freq === "annual" ? maxH : undefined, series);
  const word = freq === "annual" ? "Year" : "Quarter";
  return (
    <section className="card ol-st-detail" aria-labelledby={hid}>
      <div className="ol-st-dh">
        <h2 id={hid}>{KIND_LABEL[kind]}, {FREQ_WORD[freq].toLowerCase()} <span className="ol-badge">{STAT_LABEL}</span></h2>
        <FreqSwitch kind={kind} value={freq} onChange={setFreq} where="tab" />
      </div>
      {q.isLoading && !d ? <Skel /> : q.error && !d ? <p className="formerr" role="alert">{errorText(q.error)}</p> : !s ? null : (
        <>
          <Note s={s} />
          {!s.available ? <p className="ol-empty"><b>No estimate.</b> {s.reason}</p> : (
            <div className="ol-ctable ol-st-table"><table>
              <caption className="sr-only">{KIND_LABEL[kind]}: estimate and range by {word.toLowerCase()}, in rupees crore</caption>
              <thead><tr><th scope="col">{word}</th><th scope="col" className="num">Estimate, ₹ crore</th><th scope="col" className="num">Range, ₹ crore</th><th scope="col">Range checked on later results</th></tr></thead>
              <tbody>
                {last && <tr className="is-rep"><th scope="row">{last.period}<small>Reported</small></th><td className="num mono">{nf(last.value ?? 0, 0)}</td><td className="num">—</td><td>—</td></tr>}
                {est.map((p) => (
                  <tr key={p.period} className={"is-est" + (p.lo != null && !p.checked ? " is-unchecked" : "")}>
                    <th scope="row">{p.period}</th>
                    <td className="num mono">{nf(p.value ?? 0, 0)}</td>
                    {p.lo == null || p.hi == null
                      ? <td className="ol-st-why">No range{p.reason ? <small>{p.reason}</small> : null}</td>
                      : <td className="num mono">{nf(p.lo, 0)} to {nf(p.hi, 0)}{p.scaled ? <small className="ol-st-tag">scaled</small> : null}</td>}
                    <td>{p.lo == null ? "—" : p.checked ? "Yes" : "Not yet"}</td>
                  </tr>))}
              </tbody>
            </table></div>)}
          {s.available && rangeMissing(d, series) && <p className="ol-st-small">{NO_RANGE_YET}</p>}
          {s.available && est.some((p) => p.lo != null && !p.checked) && <p className="ol-st-small">“Not yet”: {est.find((p) => p.lo != null && !p.checked)?.reason ?? "this range could not yet be checked on later results."} It is drawn lighter.</p>}
          {s.available && (
            <div className="ol-st-acc">
              <h3>How accurate has this been</h3>
              {s.rangeWindow?.text && <p className="ol-st-win">{s.rangeWindow.text}</p>}
              {acc.length ? <ul>{acc.map((l) => <li key={l}>{l}</li>)}</ul> : <p className="ol-st-small">{d?.calibratedAt == null ? NO_RANGE_YET : "No accuracy figures are stored for this measure yet."}</p>}
              {s.rangeLevel != null && est.some((p) => p.lo != null) && <p className="ol-st-small">Each range is set so that about {nf(s.rangeLevel, 0)}% of later results fall inside it{est[0] && rangeText(est[0]) ? `; for ${est[0].period} it runs from ${fmtCr(est[0].lo)} to ${fmtCr(est[0].hi)}` : ""}.</p>}
              {s.spread?.text && est.some((p) => p.scaled) && <p className="ol-st-small">{s.spread.text}</p>}
              {d?.sizeNote && <p className="ol-st-small">{d.sizeNote}</p>}
            </div>)}
          <HowMade s={s} />
          {d && <p className="ol-disc">{d.disclaimer} Information only, not investment advice.</p>}
        </>)}
    </section>
  );
}
