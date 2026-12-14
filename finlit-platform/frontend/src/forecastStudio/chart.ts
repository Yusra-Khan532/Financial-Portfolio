// Task #722: the chart's geometry (the pack's lib/chart.js), on the site's figures. Pure: no React. Two site rules kept from the tested-estimate chart
// (forecasting v2, part 4): the y-axis is set by the reported figures and the estimates (and the method lines drawn), never by the range, at most
// AXIS_HEADROOM x their spread past them, and a range that goes past the axis is clipped at the plot edge and named in a note; the band is drawn only
// where an estimate has a range, and stops where one has none. A year without a figure breaks the line.
import type { MetricKey } from "./format";
import { methodValue, type MethodLine, type Row } from "./data";

export const AXIS_HEADROOM = 0.35;
export type Col = { i: number; y: string; est: boolean; v: number | null; lo: number | null; hi: number | null; why: string | null; x: number; yPos: number | null; prev: Col | null };
export type Geometry = {
  viewBox: string; width: number; height: number; plotTop: number; plotBottom: number; plotLeft: number; plotRight: number;
  hist: string[]; fut: string; band: string; grid: { y: number; label: string }[]; todayX: number | null; colWidth: number; cols: Col[];
  lines: { k: string; label: string; color: string; on: boolean; points: string }[]; single: string | null; singleColor: string | null; clipped: string[]; empty: boolean; lastIndex: number;
};

export function chartGeometry({ history, rows, metric, short, methods, showAll, hoverMethod, width = 720, height = 280 }: {
  history: Row[]; rows: Row[]; metric: MetricKey; short: (v: number) => string; methods: MethodLine[]; showAll: boolean; hoverMethod: string | null; width?: number; height?: number;
}): Geometry {
  const pl = 56, pr = 16, pt = 16, pb = 32;
  const lo_ = `${metric}Lo` as const, hi_ = `${metric}Hi` as const, why_ = `${metric}Why` as const;
  const pts = [...history.map((r) => ({ y: r.y, est: false, v: r[metric], lo: null, hi: null, why: null })),
    ...rows.map((r) => ({ y: r.y, est: true, v: r[metric], lo: r[lo_], hi: r[hi_], why: r[why_] }))];
  const n = pts.length, last = history.length - 1;
  const lastV = last >= 0 ? history[last][metric] : null;
  const lineOf = (m: MethodLine) => rows.map((_, j) => methodValue(m, metric, j + 1));
  const drawn = showAll ? methods : hoverMethod ? methods.filter((m) => m.key === hoverMethod) : [];
  const vals = [...pts.map((p) => p.v), ...drawn.flatMap(lineOf)].filter((v): v is number => v != null && Number.isFinite(v));
  const empty = vals.length === 0;
  let lo = empty ? 0 : Math.min(...vals), hi = empty ? 1 : Math.max(...vals);
  const spread = hi - lo || Math.abs(hi) || 1;
  const bandVals = pts.flatMap((p) => [p.lo, p.hi]).filter((v): v is number => v != null && Number.isFinite(v));
  const capHi = hi + spread * AXIS_HEADROOM, capLo = lo - spread * AXIS_HEADROOM;
  if (bandVals.length) { hi = Math.min(capHi, Math.max(hi, ...bandVals)); lo = Math.max(capLo, Math.min(lo, ...bandVals)); }
  const pad = (hi - lo || 1) * 0.08; lo -= pad; hi += pad;
  const X = (i: number) => pl + (n > 1 ? (i * (width - pl - pr)) / (n - 1) : (width - pl - pr) / 2);
  const Yraw = (v: number) => pt + (1 - (v - lo) / (hi - lo)) * (height - pt - pb);
  const Y = (v: number) => Math.min(height - pb, Math.max(pt, Yraw(v)));
  const xy = (i: number, v: number) => `${X(i).toFixed(1)},${Y(v).toFixed(1)}`;
  // reported: one polyline per unbroken run of figures
  const hist: string[] = [];
  let run: string[] = [];
  pts.slice(0, history.length).forEach((p, i) => { if (p.v == null) { if (run.length > 1) hist.push(run.join(" ")); run = []; } else run.push(xy(i, p.v)); });
  if (run.length > 1) hist.push(run.join(" "));
  const start = lastV != null ? [{ i: last, v: lastV }] : [];
  const futPts = [...start, ...rows.map((r, j) => ({ i: history.length + j, v: r[metric] }))];
  const futRun: string[] = [];
  for (const p of futPts) { if (p.v == null) break; futRun.push(xy(p.i, p.v)); }
  // band: from the latest reported figure, over the estimates that have a range, stopping at the first that has none
  const withRange: { i: number; lo: number; hi: number }[] = [];
  for (let j = 0; j < rows.length; j++) { const r = rows[j]; if (r[lo_] == null || r[hi_] == null) break; withRange.push({ i: history.length + j, lo: r[lo_] as number, hi: r[hi_] as number }); }
  const band = lastV != null && withRange.length ? [`${xy(last, lastV)}`, ...withRange.map((b) => xy(b.i, b.hi)), ...withRange.slice().reverse().map((b) => xy(b.i, b.lo))].join(" ") : "";
  const clipped = withRange.filter((b) => b.hi > hi || b.lo < lo).map((b) => pts[b.i].y);
  const methodPts = (m: MethodLine) => { const out = lastV != null ? [xy(last, lastV)] : []; for (const [j, v] of lineOf(m).entries()) { if (v == null) break; out.push(xy(history.length + j, v)); } return out.length > 1 ? out.join(" ") : ""; };
  const cols: Col[] = [];
  pts.forEach((p, i) => cols.push({ i, ...p, x: X(i), yPos: p.v == null ? null : Y(p.v), prev: i > 0 ? cols[i - 1] : null }));
  const single = !showAll && hoverMethod ? methods.find((m) => m.key === hoverMethod) ?? null : null;
  return {
    viewBox: `0 0 ${width} ${height}`, width, height, plotTop: pt, plotBottom: height - pb, plotLeft: pl, plotRight: width - pr,
    hist, fut: futRun.length > 1 ? futRun.join(" ") : "", band,
    grid: [0, 1, 2, 3, 4].map((k) => { const v = lo + ((hi - lo) * k) / 4; return { y: Yraw(v), label: short(v) }; }),
    todayX: last >= 0 ? X(last) : null, colWidth: n > 1 ? (width - pl - pr) / (n - 1) : width - pl - pr, cols,
    lines: showAll ? methods.map((m) => ({ k: m.key, label: m.label, color: m.color, on: hoverMethod === m.key, points: methodPts(m) })).filter((l) => l.points) : [],
    single: single ? methodPts(single) || null : null, singleColor: single?.color ?? null, clipped, empty, lastIndex: last,
  };
}
