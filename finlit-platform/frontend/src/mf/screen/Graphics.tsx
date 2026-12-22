// The Mutual Fund Screener's "Result at a glance" (task #131, the team's 14 Nov design), both drawn only from numbers the server sends:
//   RiskReturn  each fund of the result as a dot, coloured by its type (equity, hybrid, debt, other) with a legend: yearly 3-year return up, volatility
//               along, a dashed line at 0% and signed axis labels. Hovering or focusing a dot shows the fund's name and both figures. A picture of where
//               the result sits, never a ranking.
//   FlowBars    AMFI's net flow of each category in the result: its latest month in the six months held (the pack's figures: Liquid +₹70,534 Cr is
//               October's), as diverging bars from a centre line (in to the right in green, out to the left in red), largest first, all on one scale.
//               A category far above the rest is drawn to the edge and marked "bar cut".
// Task #450 (team, 28 Nov 2026): "hide the red boxes ... we need to show but we need to hide": the two reading notes under the pictures (the scatter's
// axes and "does not rank it" line, the flow bars' months and "bar cut" line) are kept but folded behind an (i) on each heading (RISK_RETURN_HELP,
// flowHelp); the enlarged scatter still shows its note in full, as it has the room. The flow rows then fill the card's height beside the scatter.
import { useState } from "react";
import { Link } from "react-router";
import { MINUS, nf, dateFormat } from "../../lib/format";
import type { FundType, ScreenFacets } from "../../lib/mfScreen";
import { ChartZoom, useChartZoomed } from "../../components/ChartZoom";
import type { Glossary } from "../../lib/api";
import { keyLabel } from "../../lib/mfCategories";

/** About `count` round tick values covering [lo, hi]. */
export function niceTicks(lo: number, hi: number, count = 4): number[] {
  if (!(hi > lo)) return [lo];
  const raw = (hi - lo) / count, mag = 10 ** Math.floor(Math.log10(raw)), k = raw / mag, step = (k < 1.5 ? 1 : k < 3.5 ? 2 : k < 7.5 ? 5 : 10) * mag;
  const out: number[] = [];
  for (let v = Math.ceil(lo / step) * step; v <= hi + step * 1e-9; v += step) out.push(Math.round(v / step) * step);
  return out;
}

/** A percentage with its sign as a real minus ("−10%"); zero and positives plain ("0%", "20%"), as the axis labels of the design show. */
export const axisPct = (v: number) => (v < 0 ? MINUS + nf(-v, 0) : nf(v, 0)) + "%";
/** A figure with its sign always shown ("+17.9%", "−3.8%"). */
const signed = (v: number, d = 1) => (v > 0 ? "+" : v < 0 ? MINUS : "") + nf(Math.abs(v), d) + "%";

export const TYPE_LABEL: Record<FundType, string> = { equity: "Equity", hybrid: "Hybrid", debt: "Debt", other: "Other" };
const TYPES: FundType[] = ["equity", "hybrid", "debt", "other"];

/** Task #450: the scatter's reading note, behind the (i) on "Return against risk" (and shown in full in the enlarged view). */
export const RISK_RETURN_HELP: Glossary = { key: "mfs-risk-return", label: "Return against risk",
  what: "Across: volatility, 3 years · Up: return, 3 years a year.", read: "Past figures from month-end NAVs. The picture describes the result; it does not rank it." };
/** In the enlarged view the note is shown under the picture (the page keeps it behind the (i)). */
function ZoomNote() {
  return useChartZoomed() ? <figcaption className="faint">{RISK_RETURN_HELP.what} {RISK_RETURN_HELP.read}</figcaption> : null;
}

const W = 420, H = 240, L = 44, R = 12, T = 12, B = 30;
/* Task #660 part S (30-ph1): a y label on the floor of the chart (the "0%" when no fund lost money) sits just above the axis line, so it no longer meets
   the x axis's "0%" at the corner (6 x 8 px on a phone), and an x label on the chart's left edge starts there instead of centring over the corner. */
export function RiskReturn({ data }: { data?: ScreenFacets["scatter"] }) {
  const [hot, setHot] = useState<number | null>(null);
  const pts = data?.points ?? [];
  if (pts.length < 3) return <p className="muted mfs-gl-none">{data ? "Fewer than three funds in this result have both a 3-year return and a volatility, so no picture is drawn." : "Loading…"}</p>;
  const xs = pts.map((p) => p[3]), ys = pts.map((p) => p[2]);
  const x0 = 0, x1 = Math.max(...xs) * 1.05 || 1, y0 = Math.min(0, ...ys) * 1.05, y1 = Math.max(...ys) * 1.05 || 1;
  const X = (v: number) => L + ((v - x0) / (x1 - x0)) * (W - L - R), Y = (v: number) => T + (1 - (v - y0) / (y1 - y0)) * (H - T - B);
  const xt = niceTicks(x0, x1, 4), yt = niceTicks(y0, y1, 4);
  const typeOf = (p: (typeof pts)[number]): FundType => (p[4] && TYPES.includes(p[4]) ? p[4] : "other");
  const present = TYPES.filter((t) => pts.some((p) => typeOf(p) === t));
  const tip = hot != null ? pts[hot] : null;
  return (
    <ChartZoom label={"Fund return against risk"}>
    <figure className="mfs-fig">
      <p className="faint mfs-sc-cap">Each dot is a fund{data && data.eligible > data.shown ? `: the ${nf(data.shown, 0)} largest of the ${nf(data.eligible, 0)} that have both figures.` : ` (${nf(pts.length, 0)} funds with both figures).`}</p>
      <div className="mfs-sc-box">
        <svg viewBox={`0 0 ${W} ${H}`} role="group" aria-label={`Volatility and 3-year return of ${pts.length} funds in the result, coloured by fund type`} className="mfs-sc">
          {yt.map((v) => <g key={"y" + v}><line x1={L} x2={W - R} y1={Y(v)} y2={Y(v)} className={v === 0 ? "ax0" : "gr"} /><text x={L - 6} y={Y(v) + (Y(v) > H - B - 10 ? -4 : 3.5)} textAnchor="end">{axisPct(v)}</text></g>)}
          {xt.map((v) => <g key={"x" + v}><line x1={X(v)} x2={X(v)} y1={T} y2={H - B} className="gr" /><text x={X(v)} y={H - B + 14} textAnchor={X(v) - L < 10 ? "start" : "middle"}>{axisPct(v)}</text></g>)}
          {pts.map((p, i) => { const [code, name, ret, vol] = p; return (
            <Link key={code} to={`/funds/${code}`} aria-label={`${name}, ${TYPE_LABEL[typeOf(p)]}: return ${signed(ret)} a year over 3 years, volatility ${nf(vol, 1)}%`}
              onMouseEnter={() => setHot(i)} onMouseLeave={() => setHot((h) => (h === i ? null : h))} onFocus={() => setHot(i)} onBlur={() => setHot((h) => (h === i ? null : h))}>
              <circle cx={X(vol)} cy={Y(ret)} r={hot === i ? 5.4 : 3.8} className={"dot t-" + typeOf(p)} />
            </Link>); })}
        </svg>
        {tip && (
          <div className="mfs-sc-tip" role="status" style={{ left: `${(X(tip[3]) / W) * 100}%`, top: `${(Y(tip[2]) / H) * 100}%` }}>
            <b>{tip[1]}</b><span>Return, 3 years a year: {signed(tip[2])}</span><span>Volatility, 3 years: {nf(tip[3], 1)}%</span>
          </div>)}
      </div>
      <ul className="mfs-sc-key" aria-label="Fund type">{present.map((t) => <li key={t}><i className={"t-" + t} aria-hidden="true" />{TYPE_LABEL[t]}</li>)}</ul>
      <ZoomNote />
    </figure>
    </ChartZoom>
  );
}

export type FlowRow = { key: string; label: string; total: number; month: string; cut: boolean; width: number };
/** Each category's net flow in its latest month with a figure (a category with no figure at all is dropped), largest first, on one shared scale.
 *  When the largest is more than three times the next, the scale is set by the next one and the largest is drawn to the edge and marked cut, so one
 *  large category does not flatten the others. `width` is the share of half the track, 0 to 1. */
export function flowRows(flows: ScreenFacets["flows"]): FlowRow[] {
  const rows = flows.map((f) => { let i = f.net.length - 1; while (i >= 0 && !(f.net[i] != null && Number.isFinite(f.net[i] as number))) i--; return i < 0 ? null : { key: f.key, label: !f.label || f.label === f.key ? keyLabel(f.key) : f.label, total: f.net[i] as number, month: f.months[i] ?? "" }; })
    .filter((r): r is { key: string; label: string; total: number; month: string } => r != null).sort((a, b) => b.total - a.total);
  const abs = rows.map((r) => Math.abs(r.total)).sort((a, b) => b - a);
  const scale = abs.length > 1 && abs[1] > 0 && abs[0] > 3 * abs[1] ? abs[1] * 1.25 : abs[0] || 1;
  return rows.map((r) => ({ ...r, cut: Math.abs(r.total) > scale, width: Math.min(1, Math.abs(r.total) / scale) }));
}
const crore = (v: number) => (v > 0 ? "+" : v < 0 ? MINUS : "") + "₹" + nf(Math.abs(v), 0) + " Cr";

/** "2026-10" as "Oct 2026" (other labels are returned as they are). */
export const monthText = (m: string) => { const x = /^(\d{4})-(\d{2})$/.exec(m); return x ? dateFormat({ month: "short", year: "numeric", timeZone: "UTC" }).format(new Date(Date.UTC(+x[1], +x[2] - 1, 1))) : m; };

/** Task #450: the flow bars' reading note (which months, and why a bar is cut), behind the (i) on "Where the money is moving"; null while there are no bars. */
export function flowHelp(flows?: ScreenFacets["flows"]): Glossary | null {
  const rows = flows ? flowRows(flows.slice(0, 6)) : [];
  if (!rows.length) return null;
  const cut = rows.filter((r) => r.cut);
  return { key: "mfs-flows", label: "Where the money is moving",
    what: `Money in on the right, money out on the left. Each bar is the category's latest month (${[...new Set(rows.map((r) => monthText(r.month)))].join(", ")}).`,
    note: cut.map((r) => `${/funds?$/i.test(r.label) ? r.label : r.label + " funds"} ${r.total >= 0 ? "take in" : "pay out"} far more than any other category, so ${cut.length > 1 ? "their bars are" : "its bar is"} cut.`).join(" ") || undefined };
}

export function FlowBars({ flows }: { flows?: ScreenFacets["flows"] }) {
  if (!flows) return <p className="muted mfs-gl-none">Loading…</p>;
  const rows = flowRows(flows.slice(0, 6));
  if (!rows.length) return <p className="muted mfs-gl-none">AMFI's monthly category report has no rows for the categories in this result yet.</p>;
  return (
    <>
      <ul className="mfs-flows" aria-label="Net flow by category, last six months">
        {rows.map((r) => (
          <li key={r.key}>
            <span className="mfs-fl-n">{r.label}</span>
            <span className="mfs-fl-track" role="img" aria-label={`${r.label}: ${r.total >= 0 ? "net inflow" : "net outflow"} of ₹${nf(Math.abs(r.total), 0)} crore in ${monthText(r.month)}${r.cut ? "; bar cut, drawn to the edge" : ""}`}>
              <i className={r.total >= 0 ? "up" : "down"} style={{ width: `${r.width * 50}%` }} />
              {r.cut && <em className={r.total >= 0 ? "up" : "down"}>bar cut</em>}
            </span>
            <span className={"mfs-fl-v " + (r.total >= 0 ? "up" : "down")} title={monthText(r.month)}>{crore(r.total)}</span>
          </li>))}
      </ul>
    </>
  );
}
