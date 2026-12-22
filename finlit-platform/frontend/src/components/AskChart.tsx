// Task #779 (FinLit AI plan D17): a chart under a FinLit AI answer, drawn from the figures the answer's own tools returned (lib/askCharts.ts), with
// its source and date. Plain SVG sized to its box (a phone gets a narrower chart, never smaller text); bars for statement figures, lines for prices,
// ratios and shareholding; one value axis; a legend for two or more series and the last value named at the end of each line; a tooltip on hover
// (and on tap); "See the figures" opens the same numbers as a table. Colours: scoped --achart-1..3 (styles/ask-charts.css), validated for colour
// blindness and contrast in light and dark. Text wears the text tokens, never a series colour.
import { useEffect, useMemo, useRef, useState, type MouseEvent as ReactMouseEvent } from "react";
import { Link } from "react-router";
import { axis, fmtValue, type AskChart as Chart } from "../lib/askCharts";
import { fmtDate } from "../lib/format";
import { ChartZoom } from "./ChartZoom";
import "../styles/ask-charts.css";

const H = 180, PAD = { top: 10, right: 12, bottom: 24, left: 56 };

function useWidth(): [React.RefObject<HTMLDivElement | null>, number] {
  const ref = useRef<HTMLDivElement | null>(null);
  const [w, setW] = useState(320);
  useEffect(() => {
    const el = ref.current;
    if (!el) return;
    const read = () => { const n = Math.round(el.getBoundingClientRect().width); if (n > 0) setW(n); };
    read();
    if (typeof ResizeObserver === "undefined") return;
    const ro = new ResizeObserver(read);
    ro.observe(el);
    return () => ro.disconnect();
  }, []);
  return [ref, w];
}

const short = (v: number, unit: string) => {
  const a = Math.abs(v), s = v < 0 ? "−" : "";
  const n = a >= 1e5 ? `${(a / 1e5).toFixed(a >= 1e6 ? 0 : 1)}L` : a >= 1000 ? `${(a / 1000).toFixed(a >= 1e4 ? 0 : 1)}k` : `${Number(a.toFixed(a >= 100 ? 0 : 1))}`;
  return unit.startsWith("₹") ? `${s}₹${n}` : unit.startsWith("%") ? `${s}${n}%` : `${s}${n}`;
};

// task #890: a deep report draws the same chart; `drawn` replaces the answer's line under it and `xHead` names the table's period column
export function AskChart({ chart, onLeave, drawn = "Drawn from the figures FinLit read for this answer.", xHead = "Period" }: { chart: Chart; onLeave?: () => void; drawn?: string; xHead?: string }) {
  const [box, width] = useWidth();
  const [hover, setHover] = useState<number | null>(null);
  const W = Math.max(240, width);
  const n = chart.x.length;
  const plotW = W - PAD.left - PAD.right, plotH = H - PAD.top - PAD.bottom;
  const all = chart.series.flatMap((s) => s.values.filter((v): v is number => v != null));
  const ax = useMemo(() => axis(all, chart.kind === "bar"), [all.join(","), chart.kind]);   // eslint-disable-line react-hooks/exhaustive-deps
  const y = (v: number) => PAD.top + plotH - ((v - ax.min) / (ax.max - ax.min)) * plotH;
  const band = plotW / n;
  const xAt = (i: number) => PAD.left + band * i + band / 2;
  // dates as "8 Nov" (or "Nov 2025" over more than a year); room for each label from its length, so labels never run into each other
  const isDay = chart.x.every((p) => /^\d{4}-\d{2}-\d{2}$/.test(p));
  const longSpan = isDay && chart.x[0].slice(0, 4) !== chart.x[n - 1].slice(0, 4) && Date.parse(chart.x[n - 1]) - Date.parse(chart.x[0]) > 300 * 864e5;
  const tickText = (p: string) => (!isDay ? p : longSpan ? fmtDate(p, { year: true }).replace(/^\d+\s/, "") : fmtDate(p, { year: false }));
  const room = Math.max(...chart.x.map((p) => tickText(p).length)) * 6.8 + 14;
  const labelEvery = Math.max(1, Math.ceil(n / Math.max(2, Math.floor(plotW / room))));
  const pick = (e: ReactMouseEvent<SVGRectElement>) => {
    const r = e.currentTarget.getBoundingClientRect();
    const i = Math.floor(((e.clientX - r.left) / r.width) * n);
    if (Number.isFinite(i) && r.width > 0) setHover(Math.max(0, Math.min(n - 1, i)));
  };
  const multi = chart.series.length > 1;
  const zero = chart.kind === "bar" ? y(Math.max(ax.min, Math.min(0, ax.max))) : 0;
  const barGap = 2, groupW = Math.max(2, band * 0.72), barW = Math.max(1, (groupW - barGap * (chart.series.length - 1)) / chart.series.length);
  const tipLeft = hover == null ? 0 : Math.min(Math.max(xAt(hover), 90), W - 90);
  const asOf = chart.asOf ? fmtDate(chart.asOf) : "";
  return (
    <figure className="achart" aria-label={chart.title}>
      <figcaption className="achart-h">{chart.title}<span className="achart-unit">{chart.unit}</span></figcaption>
      {multi && (
        <ul className="achart-legend" aria-label="Series">
          {chart.series.map((s, k) => <li key={s.name}><i className={`achart-sw achart-c${k + 1}${chart.kind === "line" ? " achart-sw-line" : ""}`} aria-hidden="true" />{s.name}</li>)}
        </ul>
      )}
      <ChartZoom label={chart.title}>{/* the site's shared enlarge arrow, as on every chart */}
      <div className="achart-box" ref={box}>
        <svg width={W} height={H} viewBox={`0 0 ${W} ${H}`} role="img" aria-label={`${chart.title}. ${chart.series.map((s) => `${s.name}: ${fmtValue(s.values[s.values.length - 1] ?? null, chart.unit)} in ${chart.x[n - 1]}`).join("; ")}.`}>
          {ax.ticks.map((t) => (
            <g key={t}>
              <line className="achart-grid" x1={PAD.left} x2={W - PAD.right} y1={y(t)} y2={y(t)} />
              <text className="achart-tick" x={PAD.left - 6} y={y(t)} dy="0.32em" textAnchor="end">{short(t, chart.unit)}</text>
            </g>
          ))}
          {chart.x.map((p, i) => (i % labelEvery === 0 || i === n - 1) && (i === n - 1 || n - 1 - i >= labelEvery * (chart.kind === "line" ? 1.4 : 0.8)) ? (
            <text key={p + i} className="achart-tick" x={xAt(i)} y={H - 6} textAnchor={i === 0 && chart.kind === "line" ? "start" : i === n - 1 && chart.kind === "line" ? "end" : "middle"}>{tickText(p)}</text>
          ) : null)}
          {chart.kind === "bar" ? chart.series.map((s, k) => s.values.map((v, i) => {
            if (v == null) return null;
            const x0 = xAt(i) - groupW / 2 + k * (barW + barGap), top = Math.min(y(v), zero), h = Math.max(1, Math.abs(y(v) - zero)), r = Math.min(4, barW / 2, h);
            const up = v >= 0;
            const d = up ? `M${x0},${top + h}V${top + r}Q${x0},${top} ${x0 + r},${top}H${x0 + barW - r}Q${x0 + barW},${top} ${x0 + barW},${top + r}V${top + h}Z`
              : `M${x0},${top}V${top + h - r}Q${x0},${top + h} ${x0 + r},${top + h}H${x0 + barW - r}Q${x0 + barW},${top + h} ${x0 + barW},${top + h - r}V${top}Z`;
            return <path key={`${k}-${i}`} className={`achart-bar achart-c${k + 1}${hover != null && hover !== i ? " achart-dim" : ""}`} d={d} />;
          })) : chart.series.map((s, k) => {
            const segs: string[] = [];
            let open = false;
            s.values.forEach((v, i) => { if (v == null) { open = false; return; } segs.push(`${open ? "L" : "M"}${xAt(i)},${y(v)}`); open = true; });
            const lastI = s.values.map((v, i) => (v == null ? -1 : i)).filter((i) => i >= 0).pop()!;
            return (
              <g key={s.name}>
                <path className={`achart-line achart-c${k + 1}`} d={segs.join("")} />
                <circle className={`achart-dot achart-c${k + 1}`} cx={xAt(lastI)} cy={y(s.values[lastI]!)} r={4} />
              </g>
            );
          })}
          {chart.kind === "bar" && <line className="achart-base" x1={PAD.left} x2={W - PAD.right} y1={zero} y2={zero} />}
          {hover != null && chart.kind === "line" && <>
            <line className="achart-cross" x1={xAt(hover)} x2={xAt(hover)} y1={PAD.top} y2={PAD.top + plotH} />
            {chart.series.map((s, k) => s.values[hover] != null && <circle key={s.name} className={`achart-dot achart-c${k + 1}`} cx={xAt(hover)} cy={y(s.values[hover]!)} r={4} />)}
          </>}
          <rect className="achart-hit" x={PAD.left} y={PAD.top} width={plotW} height={plotH} onPointerMove={pick} onPointerDown={pick} onMouseMove={pick} onPointerLeave={() => setHover(null)} onMouseLeave={() => setHover(null)} />
        </svg>
        {hover != null && (
          <div className="achart-tip" style={{ left: tipLeft }} role="status">
            <b>{isDay ? fmtDate(chart.x[hover]) : chart.x[hover]}</b>
            {chart.series.map((s, k) => <span key={s.name}>{multi && <i className={`achart-sw achart-c${k + 1}`} aria-hidden="true" />}{multi ? `${s.name}: ` : ""}{fmtValue(s.values[hover], chart.unit)}</span>)}
          </div>
        )}
      </div>
      </ChartZoom>
      <details className="achart-table">
        <summary>See the figures</summary>
        <div className="achart-scroll">
          <table>
            <thead><tr><th scope="col">{xHead}</th>{chart.series.map((s) => <th key={s.name} scope="col">{s.name}</th>)}</tr></thead>
            <tbody>{chart.x.map((p, i) => <tr key={p + i}><th scope="row">{p}</th>{chart.series.map((s) => <td key={s.name}>{fmtValue(s.values[i], chart.unit)}</td>)}</tr>)}</tbody>
          </table>
        </div>
      </details>
      <p className="achart-src">
        Source: {chart.source}{asOf ? `, as of ${asOf}` : ""}. {drawn}
        {chart.note ? ` ${chart.note}` : ""}
        {chart.link && <> <Link to={chart.link} onClick={onLeave}>Open the company page</Link></>}
      </p>
    </figure>
  );
}
