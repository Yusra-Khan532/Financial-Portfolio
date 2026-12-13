// The scenario planner's chart: one metric (revenue or net profit), the reported years as a continuous solid line with filled dots, and each case
// as a dotted line with hollow dots, all joined at the latest reported year. Same axis, divider and colour tokens as OutlookChart, which is left as it is.
import { useId, useState } from "react";
import { useWidth } from "../components/prism/PrismCharts";
import { ChartZoom, useZoomHeight } from "../components/ChartZoom";
import { axisUnit, chartDomain, fmtCr, labelIndices } from "../lib/outlookChart";

export type CaseLine = { key: string; label: string; color: string; values: number[] };
export type ScenarioChartProps = { id: string; title: string; color: string; history: { period: string; value: number | null }[]; future: string[]; cases: CaseLine[] };

/** Dotted case line: short dashes with round ends read as dots. */
export const CASE_DASH = "2 5";

export function scenarioSummary(title: string, history: ScenarioChartProps["history"], future: string[], cases: CaseLine[]): string {
  const rep = history.filter((h) => h.value != null);
  if (!rep.length) return `${title}: no reported figures are stored.`;
  const l = rep[rep.length - 1], last = future[future.length - 1];
  return `${title}: reported ${fmtCr(l.value)} in ${l.period}. ${cases.map((c) => `${c.label}: ${fmtCr(c.values[c.values.length - 1])} by ${last}`).join("; ")}. If these assumptions held; not a prediction.`;
}

export function ScenarioChart({ id, title, color, history, future, cases }: ScenarioChartProps) {
  const uid = useId().replace(/:/g, "");
  const [ref, width] = useWidth<HTMLDivElement>(560);
  const [active, setActive] = useState<number | null>(null);
  const [plot, zoomH] = useZoomHeight<HTMLDivElement>(width < 520 ? 250 : 290);   // enlarged, the chart fills the height too
  const periods = [...history.map((h) => h.period), ...future], n = periods.length, nh = history.length;
  const joint = (() => { let j = -1; history.forEach((h, i) => { if (h.value != null) j = i; }); return j; })();
  const vals = [...history.map((h) => h.value), ...cases.flatMap((c) => c.values)].filter((v): v is number => v != null && Number.isFinite(v));
  const summary = scenarioSummary(title, history, future, cases);
  if (!vals.length || joint < 0) return <p className="ol-empty">No reported figures are stored for this metric, so there is nothing to chart.</p>;

  const dom = chartDomain(vals), unit = axisUnit(Math.max(...vals.map(Math.abs), Math.abs(dom.min), Math.abs(dom.max)), dom.step);
  const W = Math.max(280, width), H = zoomH;
  const pl = 14 + Math.max(...dom.ticks.map((t) => unit.fmt(t).length)) * 6.6, pr = W < 520 ? 14 : 22, pt = 30, pb = 30, pw = W - pl - pr;
  const X = (i: number) => (n === 1 ? pl + pw / 2 : pl + (i * pw) / (n - 1));
  const Y = (v: number) => pt + (1 - (v - dom.min) / (dom.max - dom.min || 1)) * (H - pt - pb);
  const showLabel = labelIndices(n, pw, Math.max(...periods.map((p) => p.length), 1));
  const crossesZero = dom.min < 0 && dom.max > 0;
  const line = (xy: [number, number][]) => xy.map(([x, y], k) => `${k ? "L" : "M"}${x.toFixed(1)},${y.toFixed(1)}`).join("");

  // reported: runs of years with a figure (a missing year breaks the line; it is never bridged)
  const runs: number[][] = [];
  history.forEach((h, i) => { if (h.value != null) { const r = runs[runs.length - 1]; if (r && r[r.length - 1] === i - 1) r.push(i); else runs.push([i]); } });
  const jv = history[joint].value as number;
  const divX = future.length ? (X(joint) + X(nh)) / 2 : null;

  const move = (e: React.PointerEvent<SVGRectElement>) => {
    const r = e.currentTarget.getBoundingClientRect(), x = ((e.clientX - r.left) / r.width) * pw;
    setActive(n === 1 ? 0 : Math.max(0, Math.min(n - 1, Math.round((x / pw) * (n - 1)))));
  };
  const key = (e: React.KeyboardEvent) => {
    const to = e.key === "ArrowRight" ? Math.min(n - 1, (active ?? -1) + 1) : e.key === "ArrowLeft" ? Math.max(0, (active ?? n) - 1) : e.key === "Home" ? 0 : e.key === "End" ? n - 1 : e.key === "Escape" ? null : undefined;
    if (to !== undefined) { e.preventDefault(); setActive(to); }
  };
  const readOut = (i: number) => (i < nh ? `${periods[i]}, reported ${history[i].value == null ? "not reported" : fmtCr(history[i].value)}` : `${periods[i]}: ${cases.map((c) => `${c.label} ${fmtCr(c.values[i - nh])}`).join(", ")}`);
  const tipTop = active != null ? (active < nh ? (history[active].value == null ? pt : Y(history[active].value as number)) : Math.min(...cases.map((c) => Y(c.values[active - nh])))) : pt;

  return (
    <ChartZoom label={title} className="cz-r">
    <div className="ol-chart ol-sc-chart" ref={ref}>
      <h3 id={id} className="ol-sc-ch"><i className="ol-cc-ac" style={{ background: color }} aria-hidden="true" />{title} <small>₹ crore</small></h3>
      <div className="ol-plot" ref={plot} tabIndex={0} role="group" aria-label={`${title} chart. Use the left and right arrow keys to read one year at a time.`} aria-describedby={`${uid}-sum`}
        onKeyDown={key} onFocus={() => setActive((a) => a ?? joint)} onBlur={() => setActive(null)} onPointerLeave={() => setActive(null)}>
        <svg width={W} height={H} viewBox={`0 0 ${W} ${H}`} role="img" aria-label={summary}>
          <text x={4} y={14} textAnchor="start" className="ol-ax" fill="var(--faint)">{unit.name}</text>
          {dom.ticks.map((t) => (
            <g key={t}><line x1={pl} x2={W - pr} y1={Y(t)} y2={Y(t)} stroke={t === 0 && crossesZero ? "var(--border-strong)" : "var(--border)"} strokeWidth={t === 0 && crossesZero ? 1.6 : 1} />
              <text x={pl - 8} y={Y(t) + 4} textAnchor="end" className="ol-ax mono" fill={t === 0 && crossesZero ? "var(--text)" : "var(--faint)"}>{unit.fmt(t)}</text></g>))}
          {divX != null && (
            <g className="ol-fc"><rect x={divX} y={pt} width={W - pr - divX} height={H - pt - pb} fill={color} opacity=".09" />
              <line x1={divX} x2={divX} y1={pt - 6} y2={H - pb} stroke="var(--muted)" strokeWidth="1.2" strokeDasharray="4 4" />
              <text x={divX + (divX > W * 0.62 ? -6 : 6)} y={pt - 11} textAnchor={divX > W * 0.62 ? "end" : "start"} className="ol-ax" fontWeight="600" fill="var(--muted)">Forecast starts {future[0]}</text></g>)}
          {periods.map((p, i) => showLabel(i) && <text key={p + i} x={X(i)} y={H - 9} textAnchor="middle" className="ol-ax" fill={i >= nh ? "var(--muted)" : "var(--faint)"}>{p}</text>)}
          {active != null && <line x1={X(active)} x2={X(active)} y1={pt} y2={H - pb} stroke="var(--border-strong)" />}
          {runs.map((r, k) => <path key={k} className="ol-sc-rep" d={line(r.map((i) => [X(i), Y(history[i].value as number)]))} fill="none" stroke={color} strokeWidth="2.8" strokeLinecap="round" strokeLinejoin="round" />)}
          {cases.map((c) => <path key={c.key} className="ol-sc-line" data-case={c.key} d={line([[X(joint), Y(jv)], ...c.values.map((v, k): [number, number] => [X(nh + k), Y(v)])])} fill="none" stroke={c.color} strokeWidth="2.6" strokeDasharray={CASE_DASH} strokeLinecap="round" strokeLinejoin="round" />)}
          {history.map((h, i) => h.value != null && <circle key={"r" + i} cx={X(i)} cy={Y(h.value)} r={i === active ? 6.5 : 4.5} fill={color} stroke={color} strokeWidth="2.4" />)}
          {cases.map((c) => c.values.map((v, k) => <circle key={c.key + k} cx={X(nh + k)} cy={Y(v)} r={nh + k === active ? 5.5 : 3.8} fill="var(--s1)" stroke={c.color} strokeWidth="2.2" />))}
          <rect x={pl} y={pt} width={pw} height={H - pt - pb} fill="transparent" onPointerMove={move} onPointerDown={move} />
        </svg>
        {active != null && (
          <div className="ol-tip" style={{ left: `${Math.min(W - 120, Math.max(120, X(active)))}px`, top: Math.max(4, Math.min(tipTop - 8, H - 150)) }} aria-hidden="true">
            <b>{periods[active]}</b>
            {active < nh ? (<><span className="ol-tip-kind actual"><i />{history[active].value == null ? "Not reported" : "Reported"}</span>{history[active].value != null && <em>{fmtCr(history[active].value)}</em>}</>)
              : cases.map((c) => <span key={c.key} className="ol-sc-tiprow"><i style={{ borderTopColor: c.color }} />{c.label}<b className="mono">{fmtCr(c.values[active - nh])}</b></span>)}
          </div>)}
      </div>
      <p className="sr-only" id={`${uid}-sum`}>{summary}</p>
      <p className="sr-only" aria-live="polite">{active != null ? readOut(active) : ""}</p>
      <ul className="ol-legend" aria-label="How to read the chart">
        <li><svg width="34" height="12" aria-hidden="true"><line x1="1" x2="33" y1="6" y2="6" stroke={color} strokeWidth="2.8" strokeLinecap="round" /><circle cx="17" cy="6" r="4" fill={color} stroke={color} strokeWidth="2" /></svg>Reported</li>
        {cases.map((c) => <li key={c.key}><svg width="34" height="12" aria-hidden="true"><line x1="2" x2="32" y1="6" y2="6" stroke={c.color} strokeWidth="2.6" strokeDasharray={CASE_DASH} strokeLinecap="round" /><circle cx="17" cy="6" r="3.6" fill="var(--s1)" stroke={c.color} strokeWidth="2" /></svg>{c.label}</li>)}
      </ul>
    </div>
    </ChartZoom>
  );
}
