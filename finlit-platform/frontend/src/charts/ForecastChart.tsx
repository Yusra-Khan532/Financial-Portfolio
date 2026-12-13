// "Statistical models (tested)" chart on /outlook/:symbol (forecasting v2, part 4): one measure, yearly or quarterly. The reported periods are a
// continuous solid line with filled dots; the estimate is a dotted line with hollow dots, joined at the latest reported period; the range is a light
// band (lighter where it has not yet been checked on later results). Same axis, divider, tooltip, table and colour tokens as OutlookChart, which keeps
// its own drawing.
import { useId, useState, type ReactNode } from "react";
import { useWidth } from "../components/prism/PrismCharts";
import { ChartZoom, useZoomHeight } from "../components/ChartZoom";
import { axisUnit, fmtCr, labelIndices } from "../lib/outlookChart";
import { KIND_LABEL, type Kind } from "../lib/outlook";
import { DOT_DASH, bandHi, bandLo, bandRuns, clippedPeriods, listPeriods, rangeText, stDomain, stChange, stCsv, stSummary, stTableRows, stTooltip, stepWord, type StSeries } from "../lib/forecast2";
import { MINUS, nf } from "../lib/format";
import { saveFile } from "../stock/derive";

const COLOR: Record<Kind, string> = { revenue: "var(--c1)", profit: "var(--c2)" };   // the same colours as the page's other charts
/** Band fill strength: checked on later results, and not yet checked (lighter). */
export const BAND_OPACITY = { checked: 0.22, unchecked: 0.1 };

/** `controls` sit with Show as table and Download CSV (the Yearly | Quarterly switch); `lead` is shown between the title row and the plot (the note). */
export function ForecastChart({ kind, symbol, series, label, title, sub, titleId, controls, lead }: { kind: Kind; symbol: string; series: StSeries; label: string; title?: ReactNode; sub?: ReactNode; titleId?: string; controls?: ReactNode; lead?: ReactNode }) {
  const uid = useId().replace(/:/g, "");
  const [ref, width] = useWidth<HTMLDivElement>(640);
  const [active, setActive] = useState<number | null>(null);
  const [table, setTable] = useState(false);
  const [plot, zoomH] = useZoomHeight<HTMLDivElement>(width < 520 ? 270 : 310);
  const color = COLOR[kind], name = KIND_LABEL[kind], step = stepWord(series.freq);
  const pts = series.points, n = pts.length;
  // the axis comes from the reported figures and the estimates only; a range past it is clipped at the plot edge (the table and CSV keep it whole)
  const vals = pts.map((p) => p.value).filter((v): v is number => v != null && Number.isFinite(v));
  if (n < 1 || !vals.length) return <p className="ol-empty">No reported {name.toLowerCase()} figures are stored for this company, so there is nothing to chart.</p>;

  const dom = stDomain(vals), unit = axisUnit(Math.max(...vals.map(Math.abs), Math.abs(dom.min), Math.abs(dom.max)), dom.step);
  const W = Math.max(280, width), H = zoomH;
  const longest = Math.max(...pts.map((p) => p.period.length), 1);
  // the right margin holds half of the last label ("Sep 2027" is twice as long as "FY31")
  const pl = 14 + Math.max(...dom.ticks.map((t) => unit.fmt(t).length)) * 6.6, pr = Math.max(W < 520 ? 14 : 22, Math.ceil(longest * 3.4)), pt = 30, pb = 30, pw = W - pl - pr;
  const X = (i: number) => (n === 1 ? pl + pw / 2 : pl + (i * pw) / (n - 1));
  const Y = (v: number) => pt + (1 - (v - dom.min) / (dom.max - dom.min || 1)) * (H - pt - pb);
  const showLabel = labelIndices(n, pw, longest);
  const crossesZero = dom.min < 0 && dom.max > 0;
  const line = (idx: number[], f: (i: number) => number) => idx.map((i, k) => `${k ? "L" : "M"}${X(i).toFixed(1)},${Y(f(i)).toFixed(1)}`).join("");

  // solid line: runs of reported points (a missing period breaks the line, it is never bridged)
  const runs: number[][] = [];
  pts.forEach((p, i) => { if (p.status === "actual" && p.value != null) { const r = runs[runs.length - 1]; if (r && r[r.length - 1] === i - 1) r.push(i); else runs.push([i]); } });
  const est = pts.map((p, i) => (p.status === "estimate" ? i : -1)).filter((i) => i >= 0);
  const joint = series.lastActual;
  const estPath = est.length && joint >= 0 ? line([joint, ...est], (i) => pts[i].value as number) : "";
  const bands = bandRuns(series);
  const top = pt, bottom = H - pb, YC = (v: number) => Math.min(bottom, Math.max(top, Y(v)));   // clamped to the plot
  const poly = (idx: number[]) => [...idx.map((i) => `${X(i).toFixed(1)},${YC(bandLo(pts[i])).toFixed(1)}`), ...[...idx].reverse().map((i) => `${X(i).toFixed(1)},${YC(bandHi(pts[i])).toFixed(1)}`)].join(" ");
  const clipped = clippedPeriods(series, dom);
  const marks = pts.flatMap((p, i) => (p.status !== "estimate" || p.lo == null || p.hi == null ? [] : [...(p.hi > dom.max ? [{ i, up: true }] : []), ...(p.lo < dom.min ? [{ i, up: false }] : [])]));
  const anyBand = bands.length > 0, anyUnchecked = bands.some((b) => !b.checked);
  const divX = est.length ? (X(joint) + X(est[0])) / 2 : null;
  const summary = stSummary(kind, series, label);

  const move = (e: React.PointerEvent<SVGRectElement>) => {
    const r = e.currentTarget.getBoundingClientRect(), x = ((e.clientX - r.left) / r.width) * pw;
    setActive(n === 1 ? 0 : Math.max(0, Math.min(n - 1, Math.round((x / pw) * (n - 1)))));
  };
  const key = (e: React.KeyboardEvent) => {
    const to = e.key === "ArrowRight" ? Math.min(n - 1, (active ?? -1) + 1) : e.key === "ArrowLeft" ? Math.max(0, (active ?? n) - 1) : e.key === "Home" ? 0 : e.key === "End" ? n - 1 : e.key === "Escape" ? null : undefined;
    if (to !== undefined) { e.preventDefault(); setActive(to); }
  };
  const tip = active != null ? pts[active] : null;
  const ch = active != null ? stChange(pts, active) : null;
  const tipY = tip && tip.value != null ? YC(tip.hi ?? tip.value) : pt;
  const fileFreq = series.freq === "annual" ? "yearly" : "quarterly";

  return (
    <ChartZoom label={name} className="cz-r">
    <div className="ol-chart ol-st-chart" ref={ref}>
      <div className={"ol-chart-top" + (title ? " has-title" : "")}>
        {title ? <div className="ol-cc-t"><i className="ol-cc-ac" style={{ background: color }} aria-hidden="true" /><div><h2 id={titleId} className="ol-cc-h">{title}</h2>{sub && <p className="ol-cc-sub" style={{ ["--ol-k" as string]: color }}>{sub}</p>}</div></div> : <h3 style={{ color }}>{name}</h3>}
        <div className="ol-chart-acts">
          {controls}
          <button type="button" className="ol-cbtn" aria-expanded={table} onClick={() => setTable((v) => !v)}>{table ? "Hide table" : "Show as table"}</button>
          <button type="button" className="ol-cbtn" onClick={() => saveFile(`FinLit-${symbol}-${kind}-${fileFreq}-tested-estimate.csv`, stCsv(kind, symbol, series, label), "text/csv;charset=utf-8")}>Download CSV</button>
        </div>
      </div>
      {lead}
      <div className="ol-plot" ref={plot} tabIndex={0} role="group" aria-label={`${name} chart, ${fileFreq}. Use the left and right arrow keys to read one ${step} at a time.`} aria-describedby={`${uid}-sum`}
        onKeyDown={key} onFocus={() => setActive((a) => a ?? Math.max(0, series.lastActual))} onBlur={() => setActive(null)} onPointerLeave={() => setActive(null)}>
        <svg width={W} height={H} viewBox={`0 0 ${W} ${H}`} role="img" aria-label={summary}>
          <text x={4} y={14} textAnchor="start" className="ol-ax" fill="var(--faint)">{unit.name}</text>
          {dom.ticks.map((t) => (
            <g key={t}><line x1={pl} x2={W - pr} y1={Y(t)} y2={Y(t)} stroke={t === 0 && crossesZero ? "var(--border-strong)" : "var(--border)"} strokeWidth={t === 0 && crossesZero ? 1.6 : 1} />
              <text x={pl - 8} y={Y(t) + 4} textAnchor="end" className="ol-ax mono" fill={t === 0 && crossesZero ? "var(--text)" : "var(--faint)"}>{unit.fmt(t)}</text></g>))}
          {est.length > 0 && divX != null && (
            <g className="ol-fc"><rect x={divX} y={pt} width={W - pr - divX} height={H - pt - pb} fill={color} opacity=".05" />
              <line x1={divX} x2={divX} y1={pt - 6} y2={H - pb} stroke="var(--muted)" strokeWidth="1.2" strokeDasharray="4 4" />
              <text x={divX + (divX > W * 0.62 ? -6 : 6)} y={pt - 11} textAnchor={divX > W * 0.62 ? "end" : "start"} className="ol-ax" fontWeight="600" fill="var(--muted)">Forecast starts {pts[est[0]].period}</text></g>)}
          {bands.map((b, k) => <polygon key={"b" + k} className={"ol-st-band" + (b.checked ? "" : " is-unchecked")} points={poly(b.idx)} fill={color} fillOpacity={b.checked ? BAND_OPACITY.checked : BAND_OPACITY.unchecked} stroke="none" />)}
          {marks.map((m) => <path key={`c${m.i}${m.up}`} className="ol-st-clip" d={m.up ? `M${(X(m.i) - 5).toFixed(1)},${top + 6}L${X(m.i).toFixed(1)},${top}L${(X(m.i) + 5).toFixed(1)},${top + 6}Z` : `M${(X(m.i) - 5).toFixed(1)},${bottom - 6}L${X(m.i).toFixed(1)},${bottom}L${(X(m.i) + 5).toFixed(1)},${bottom - 6}Z`} fill={color} />)}
          {pts.map((p, i) => showLabel(i) && <text key={i} x={X(i)} y={H - 9} textAnchor="middle" className="ol-ax" fill={p.status === "estimate" ? "var(--muted)" : "var(--faint)"}>{p.period}</text>)}
          {active != null && <line x1={X(active)} x2={X(active)} y1={pt} y2={H - pb} stroke="var(--border-strong)" />}
          {runs.map((r, k) => <path key={k} className="ol-st-rep" d={line(r, (i) => pts[i].value as number)} fill="none" stroke={color} strokeWidth="2.8" strokeLinecap="round" strokeLinejoin="round" />)}
          {estPath && <path className="ol-st-est" d={estPath} fill="none" stroke={color} strokeWidth="2.8" strokeDasharray={DOT_DASH} strokeLinecap="round" strokeLinejoin="round" />}
          {pts.map((p, i) => p.value != null && (
            <circle key={i} cx={X(i)} cy={Y(p.value)} r={i === active ? 6.5 : 4.5} fill={p.status === "actual" ? color : "var(--s1)"} stroke={color} strokeWidth="2.4" />))}
          <rect x={pl} y={pt} width={pw} height={H - pt - pb} fill="transparent" onPointerMove={move} onPointerDown={move} />
        </svg>
        {tip && (
          <div className="ol-tip" style={{ left: `${Math.min(W - 120, Math.max(120, X(active as number)))}px`, top: Math.max(4, Math.min(tipY - 8, H - 170)) }} aria-hidden="true">
            <b>{tip.period}</b>
            <span className={"ol-tip-kind " + tip.status}><i />{tip.value == null ? "Not reported" : tip.status === "actual" ? "Reported" : "Estimate"}</span>
            {tip.value != null && <em>{fmtCr(tip.value)}</em>}
            {rangeText(tip) ? <small className="ol-st-tiprange">Range {rangeText(tip)}{tip.scaled ? " (scaled)" : ""}{tip.checked ? "" : " · not yet checked on later results"}</small>
              : tip.status === "estimate" && tip.reason ? <small className="ol-st-tipwhy">No range: {tip.reason}</small> : null}
            {ch && <small>{`${ch.abs >= 0 ? "Up" : "Down"} ${fmtCr(Math.abs(ch.abs))}${ch.pct == null ? "" : ` (${ch.pct >= 0 ? "+" : MINUS}${nf(Math.abs(ch.pct), 1)}%)`} on the ${step} before`}</small>}
          </div>)}
      </div>
      <p className="sr-only" id={`${uid}-sum`}>{summary}</p>
      <p className="sr-only" aria-live="polite">{active != null ? stTooltip(series, active) : ""}</p>
      <ul className="ol-legend" aria-label="How to read the chart">
        <li><svg width="34" height="12" aria-hidden="true"><line x1="1" x2="33" y1="6" y2="6" stroke={color} strokeWidth="2.8" strokeLinecap="round" /><circle cx="17" cy="6" r="4" fill={color} stroke={color} strokeWidth="2" /></svg>Reported</li>
        {est.length > 0 && <li><svg width="34" height="12" aria-hidden="true"><line x1="2" x2="32" y1="6" y2="6" stroke={color} strokeWidth="2.8" strokeDasharray={DOT_DASH} strokeLinecap="round" /><circle cx="17" cy="6" r="4" fill="var(--s1)" stroke={color} strokeWidth="2" /></svg>Estimate ({label})</li>}
        {anyBand && <li><svg width="34" height="12" aria-hidden="true"><rect x="1" y="1" width="32" height="10" fill={color} fillOpacity={BAND_OPACITY.checked} /></svg>Range</li>}
        {anyUnchecked && <li className="ol-st-lg-un"><svg width="34" height="12" aria-hidden="true"><rect x="1" y="1" width="32" height="10" fill={color} fillOpacity={BAND_OPACITY.unchecked} /></svg>Lighter: range not yet checked on later results</li>}
      </ul>
      {clipped.length > 0 && <p className="ol-st-small ol-st-clipnote">The range for {listPeriods(clipped)} goes beyond the chart; see the table.</p>}
      {table && (
        <div className="ol-ctable"><table><caption>{name}, ₹ crore, by {step}</caption>
          <thead><tr>{[series.freq === "annual" ? "Year" : "Quarter", "Type", "Value", "Range", "Range checked"].map((h) => <th key={h} scope="col">{h}</th>)}</tr></thead>
          <tbody>{stTableRows(series).map((r, i) => <tr key={i}>{r.map((c, j) => (j === 0 ? <th scope="row" key={j}>{c}</th> : <td key={j}>{c}</td>))}</tr>)}</tbody></table></div>)}
    </div>
    </ChartZoom>
  );
}
