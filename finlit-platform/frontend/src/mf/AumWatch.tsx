// Task #497: the AUM watch on the mutual fund report. When a fund's AUM moved far more than its own history and similar funds explain, the issue is shown
// directly under the fund's glance (no hover): what moved, how much, since when, against similar funds, its usual month, still moving or held, a chart of
// its month-end AUM against the similar funds' median, what AUM alone cannot tell, and the source with its date. A fund in line, or not judged yet, shows the
// same box with its verdict, the brief's row of figures (AUM, 1, 3 and 12 months, unusual since) and the chart open (6 Dec 2026 rework); a fund with no AUM
// history on file shows no box. The ETF report shows it too, by the ETF's ISIN. Figures: /api/mf/{code}/aum-watch (finlit/mfaum.py). Describes; never advice.
import { useEffect, useMemo, useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { ApiError, apiGet } from "../lib/api";
import { useInfoPop } from "../components/Info";
import type { AumWatch } from "../lib/mf";
import { ChartZoom } from "../components/ChartZoom";
import "./aumWatch.css";
import "../styles/mfaudit624c.css";   // task #624 (MF-22): a chevron on the fold-outs
import { capFirst } from "../lib/dots";

export type AumPoint = { month: string; crore: number; index: number | null; peerIndex: number | null };
/** The brief's "All funds" row for this fund: its latest month-end AUM, the plain change in AUM over 1, 3 and 12 months, and the month an unusual run began. */
export type AumFigures = { month: string | null; monthLabel: string | null; aumCrore: number | null; chg1: number | null; chg3: number | null; chg12: number | null; unusualSince: string | null };
export type AumWatchFull = {
  /** "pending": the fund has too few months on file to be judged yet (6 Dec 2026: it used to read "clear") */
  status: "flag" | "clear" | "pending" | "none"; why?: string | null; asOf?: string; asOfLabel?: string; group?: string; source?: string; sourceUrl?: string; series?: AumPoint[];
  figures?: AumFigures; monthsLoaded?: number; monthsNeeded?: number;
  flag?: { dir: "up" | "down"; since: string; sinceLabel: string; months: number; fromMonth: string; aumFrom: number; aumNow: number; changeCrore: number; changePct: number;
    peerPct: number | null; peers: number; group: string; band: number; status: string; asOfLabel: string; text: string } | null;
};

const MON = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
export const monthLabel = (iso: string) => { const [y, m] = iso.split("-").map(Number); return `${MON[m - 1]} ${y}`; };
const signed = (x: number, d = 1) => `${x >= 0 ? "+" : "−"}${Math.abs(x).toFixed(d)}%`;
export const crore = (x: number) => `₹${Math.round(Math.abs(x)).toLocaleString("en-IN")} Cr`;

/** The chart: the fund's month-end AUM and the similar funds' median, both indexed to 100 at the first month (one axis), the unusual stretch in red. */
export function AumChart({ w }: { w: AumWatchFull }) {
  const pts = (w.series ?? []).filter((p) => p.index != null);
  const [hi, setHi] = useState<number | null>(null);
  // drawn at the width it is shown at, so its text stays 12px: a phone gets its own narrower drawing (the 640-wide one shrank its labels into each other)
  const narrowQ = "(max-width: 640px)", [narrow, setNarrow] = useState(() => typeof matchMedia !== "undefined" && matchMedia(narrowQ).matches);
  useEffect(() => { if (typeof matchMedia === "undefined") return; const m = matchMedia(narrowQ), f = () => setNarrow(m.matches); m.addEventListener?.("change", f); return () => m.removeEventListener?.("change", f); }, []);
  const W = narrow ? 340 : 640, H = narrow ? 230 : 220, L = 36, R = narrow ? 86 : 118, T = 14, B = 26;
  const ys = pts.flatMap((p) => [p.index as number, ...(p.peerIndex != null ? [p.peerIndex] : [])]);
  const span = Math.max(100, ...ys) - Math.min(100, ...ys), step = [10, 20, 25, 50, 100, 200, 250, 500].find((s0) => span / s0 <= 5) ?? 1000;   // about 5 gridlines at most
  const lo = Math.floor(Math.min(100, ...ys) / step) * step, top = Math.ceil(Math.max(100, ...ys) / step) * step || lo + step;
  const x = (i: number) => L + (pts.length < 2 ? 0 : (i / (pts.length - 1)) * (W - L - R)), y = (v: number) => T + (1 - (v - lo) / (top - lo || 1)) * (H - T - B);
  const path = (vals: (number | null)[]) => vals.map((v, i) => (v == null ? "" : `${i && vals[i - 1] != null ? "L" : "M"}${x(i).toFixed(1)},${y(v).toFixed(1)}`)).join("");
  const from = w.flag ? pts.findIndex((p) => p.month === w.flag!.fromMonth) : -1;
  const ticks = useMemo(() => { const out: number[] = []; for (let v = lo; v <= top; v += step) out.push(v); return out; }, [lo, top, step]);
  if (pts.length < 2) return null;
  const last = pts.length - 1, peerLast = [...pts].reverse().find((p) => p.peerIndex != null);
  const h = hi == null ? null : pts[hi];
  // the two end labels sit at least 14 apart, in the order of their lines (6 Dec 2026: on a phone "This fund" and "Similar funds" printed over each other
  // when the lines ended close together, because only the lower label was ever moved, and always downwards)
  const ends = (() => {
    const fund = y(pts[last].index as number), peer = peerLast ? y(peerLast.peerIndex as number) : fund + 14, gap = 14;
    if (Math.abs(fund - peer) >= gap) return { fund, peer };
    const mid = (fund + peer) / 2, up = fund <= peer ? "fund" : "peer";
    return up === "fund" ? { fund: mid - gap / 2, peer: mid + gap / 2 } : { fund: mid + gap / 2, peer: mid - gap / 2 };
  })();
  return (
    <figure className="mf-awr-fig">
      <figcaption className="mf-awr-cap">Month-end AUM, indexed to 100 in {monthLabel(pts[0].month)}{w.flag ? "; red marks the unusual stretch, the ring the month before it began" : ""}.</figcaption>
      <ul className="mf-awr-key" aria-hidden="true"><li><i className="f" />This fund</li><li><i className="p" />Similar funds ({w.group}), median</li>{w.flag && <li><i className="u" />Unusual stretch</li>}</ul>
      <ChartZoom label="Month-end AUM of this fund against similar funds">
      <div className="mf-awr-plot">
        <svg viewBox={`0 0 ${W} ${H}`} role="img" aria-label={`Month-end AUM of this fund against the median of similar funds, indexed to 100 in ${monthLabel(pts[0].month)}: this fund ${(pts[last].index as number).toFixed(0)}, similar funds ${peerLast?.peerIndex?.toFixed(0) ?? "not known"} in ${monthLabel(pts[last].month)}.`}
          onMouseLeave={() => setHi(null)}
          onMouseMove={(e) => { const r = e.currentTarget.getBoundingClientRect(), px = ((e.clientX - r.left) / r.width) * W; setHi(Math.max(0, Math.min(last, Math.round(((px - L) / (W - L - R)) * last)))); }}>
          {ticks.map((t) => <g key={t}><line className="mf-awr-grid" x1={L} x2={W - R} y1={y(t)} y2={y(t)} /><text className="mf-awr-ax" x={L - 6} y={y(t) + 4} textAnchor="end">{t}</text></g>)}
          {[0, Math.floor(last / 2), last].map((i) => <text key={i} className="mf-awr-ax" x={x(i)} y={H - 6} textAnchor={i === 0 ? "start" : i === last ? "end" : "middle"}>{monthLabel(pts[i].month)}</text>)}
          <path className="mf-awr-p" d={path(pts.map((p) => p.peerIndex))} />
          <path className="mf-awr-f" d={path(pts.map((p) => p.index))} />
          {from >= 0 && <path className="mf-awr-u" d={path(pts.map((p, i) => (i >= from ? p.index : null)))} />}
          {from >= 0 && <circle className="mf-awr-ring" cx={x(from)} cy={y(pts[from].index as number)} r={5} />}
          <text className="mf-awr-lab" x={W - R + 8} y={ends.fund + 4}>This fund</text>
          {peerLast && <text className="mf-awr-lab mute" x={W - R + 8} y={ends.peer + 4}>Similar funds</text>}
          {h && <g><line className="mf-awr-cross" x1={x(hi as number)} x2={x(hi as number)} y1={T} y2={H - B} /><circle className="mf-awr-dot" cx={x(hi as number)} cy={y(h.index as number)} r={4} /></g>}
        </svg>
        {h && <div className="mf-awr-tip" role="presentation" style={{ left: `${(x(hi as number) / W) * 100}%` }}>
          <b>{monthLabel(h.month)}</b><span>AUM {crore(h.crore)} · Index {(h.index as number).toFixed(0)}</span><span>Similar funds {h.peerIndex == null ? "not known" : h.peerIndex.toFixed(0)}</span></div>}
      </div>
      </ChartZoom>
      <details className="mf-awr-tbl"><summary>See the figures</summary>
        <table><thead><tr><th scope="col">Month</th><th scope="col" className="r">AUM</th><th scope="col" className="r">Index</th><th scope="col" className="r">Similar funds</th></tr></thead>
          <tbody>{pts.map((p) => <tr key={p.month}><th scope="row">{monthLabel(p.month)}</th><td className="r">{crore(p.crore)}</td><td className="r">{(p.index as number).toFixed(1)}</td><td className="r">{p.peerIndex == null ? "–" : p.peerIndex.toFixed(1)}</td></tr>)}</tbody></table>
      </details>
    </figure>
  );
}

/** Task #497: the red dot beside a fund's size when its AUM moved far more than its own history and similar funds explain. Hover, focus or tap shows
 *  what is wrong (how much, since when, against similar funds, its usual month, still moving or held), in the same pop-up as the checklist. */
export function AumDot({ w }: { w: AumWatch }) {
  const show = useInfoPop();
  const g = {
    key: "aumwatch", label: `Unusual AUM ${w.dir === "up" ? "rise" : "fall"} since ${w.sinceLabel}`, lines: [w.text],
    read: `A red dot means the fund's AUM moved far more than its own history and similar funds (${w.group}) explain; month-end AUM from AMFI, to ${w.asOfLabel}. AUM alone cannot separate money flowing in or out from performance, a merger, a new offer or a reclassification; the fund house's factsheet says which. Not a recommendation.`,
  };
  return (
    <button type="button" className="mf-aw" aria-label={`Unusual AUM move. ${w.text}`}
      onMouseEnter={(e) => show(g, e.currentTarget)} onMouseLeave={() => show(null)} onFocus={(e) => show(g, e.currentTarget)} onBlur={() => show(null)}
      onClick={(e) => { e.stopPropagation(); e.preventDefault(); show(g, e.currentTarget); }}><span className="mf-aw-d" aria-hidden="true" /></button>
  );
}

const CAVEAT = "AUM alone cannot separate money flowing in or out from the fund's own performance, a merger, a new offer or a reclassification; the fund house's factsheet says which. A screen, not a diagnosis, and not a recommendation.";

/** The brief's "How an alert is decided" (task #497 document, page 5), folded under the box on every fund. */
const HOW = [
  "Each month's change in AUM is compared with the median change of the other funds in the same group, which takes out market movement.",
  "Each fund is held to its own history: its usual month-to-month move sets the yardstick, and no fund is judged tighter than ±1.5% a month.",
  "A fund gets a red dot when one month is far outside that yardstick, or when smaller moves in the same direction keep adding up.",
  "“Since when” is the month that run of unusual moves began. “How much” is the change in AUM from the month before it began to the latest month.",
  "An alert stays on for six months after the last unusual month. It reads “still moving” if the latest two months, taken together, are still out of line, and “moved, then held” if AUM has settled near its new level.",
];
function AumHow() {
  return <details className="mf-awr-how"><summary>How an alert is decided</summary><ul>{HOW.map((t) => <li key={t}>{t}</li>)}</ul></details>;
}

const chg = (x: number | null | undefined) => (x == null ? null : signed(x));
/** The row of the brief's "All funds" table for this fund: AUM at the latest month end, the 1, 3 and 12 month change (market moves included) and since when
 *  it is unusual ("—" when it is not). A change with a month missing says why instead of a blank. */
export function AumRow({ f, judged }: { f: AumFigures; judged: boolean }) {
  const na = "not on file yet";
  const cells: [string, string, string | null][] = [
    [`AUM, ${f.monthLabel ?? "latest month"}`, f.aumCrore == null ? "–" : crore(f.aumCrore), f.aumCrore == null ? "no month-end figure" : null],
    ["1 month", chg(f.chg1) ?? "–", f.chg1 == null ? na : null],
    ["3 months", chg(f.chg3) ?? "–", f.chg3 == null ? na : null],
    ["12 months", chg(f.chg12) ?? "–", f.chg12 == null ? na : null],
    ["Unusual since", f.unusualSince ?? "—", f.unusualSince ? null : judged ? "no unusual move" : "not judged yet"],
  ];
  return (
    <dl className="mf-awr-row" aria-label="Fund size and its change">
      {cells.map(([k, v, note]) => <div key={k} className={k === "Unusual since" && f.unusualSince ? "u" : undefined}><dt>{k}</dt><dd>{v}{note && <small>{note}</small>}</dd></div>)}
    </dl>
  );
}

export function AumWatchView({ w }: { w: AumWatchFull }) {
  const src = w.source ? <p className="mf-awr-src">Source: <a href={w.sourceUrl} target="_blank" rel="noreferrer">{w.source}</a>{w.asOfLabel ? `, to ${w.asOfLabel}` : ""}.</p> : null;
  const row = w.figures ? <AumRow f={w.figures} judged={w.status !== "pending"} /> : null;
  if (w.status === "flag" && w.flag) {
    const f = w.flag;
    return (
      <section className="mf-awr flag" aria-labelledby="mf-awr-h" id="aum-watch">
        <h2 id="mf-awr-h"><span className="mf-aw-d" aria-hidden="true" />Unusual AUM {f.dir === "up" ? "rise" : "fall"} since {f.sinceLabel}</h2>
        <p className="mf-awr-lead">{f.text}</p>
        <dl className="mf-awr-figs">
          <div><dt>How much</dt><dd>{f.changeCrore >= 0 ? "+" : "−"}{crore(f.changeCrore)}<small>{signed(f.changePct)} since {monthLabel(f.fromMonth)}</small></dd></div>
          <div><dt>Since</dt><dd>{f.sinceLabel}<small>{f.months} {f.months === 1 ? "month" : "months"} · {capFirst(f.status)}</small></dd></div>
          <div><dt>Similar funds</dt><dd>{f.peerPct == null ? "–" : signed(f.peerPct)}<small>median of {f.peers} {f.group} funds</small></dd></div>
          <div><dt>Its usual month</dt><dd>±{f.band.toFixed(1)}%<small>against similar funds, from its own history</small></dd></div>
        </dl>
        {row}
        <AumChart w={w} />
        <p className="mf-awr-note">{CAVEAT}</p>
        <AumHow />
        {src}
      </section>
    );
  }
  if (w.status === "clear" || w.status === "pending") {
    // 6 Dec 2026 (the team's rework: "we are not able to see this feature anywhere"): a fund with no alert, or not judged yet, shows the same box in full,
    // not a folded one-liner: its verdict in words, the brief's row of figures, the chart against similar funds, how an alert is decided, the source and date
    const pending = w.status === "pending";
    const left = pending && w.monthsNeeded && w.monthsLoaded != null ? Math.max(0, w.monthsNeeded - w.monthsLoaded) : 0;
    return (
      <section className={"mf-awr " + w.status} aria-labelledby="mf-awr-h" id="aum-watch">
        <h2 id="mf-awr-h" className="mf-awr-h2">AUM watch{" "}<span className={"mf-awr-tag " + w.status}>{pending ? "Not judged yet" : "No unusual move"}</span></h2>
        <p className="mf-awr-lead">{w.why}</p>
        {pending && left > 0 && <p className="mf-awr-src">Month-end figures loaded: {w.monthsLoaded} of {w.monthsNeeded}. A verdict shows once all {w.monthsNeeded} are in.</p>}
        {row}
        <AumChart w={w} />
        <p className="mf-awr-note">{CAVEAT}</p>
        <AumHow />
        {src}
      </section>
    );
  }
  return null;   // task #542 (M6): no box while there is nothing to show (e.g. the fund's AUM history is still being loaded from AMFI)
}

/** `code`: the scheme code, or (the ETF page) the ETF's ISIN, which /api/mf/{isin}/aum-watch answers for its scheme. */
export function AumWatchPanel({ code }: { code: number | string }) {
  const q = useQuery<AumWatchFull>({ queryKey: ["mf", "aum-watch", code], queryFn: () => apiGet<AumWatchFull>(`/api/mf/${code}/aum-watch`), staleTime: 30 * 60_000, retry: (n, e) => !(e instanceof ApiError && e.status === 404) && n < 1 });
  if (q.isPending) return null;
  // an ETF whose ISIN is not in the fund list (404) has no AUM history to show: no box, as for "none"
  if (q.error instanceof ApiError && q.error.status === 404) return null;
  if (q.isError || !q.data) return <section className="mf-awr none" aria-labelledby="mf-awr-h"><h2 id="mf-awr-h" className="mf-awr-h2">AUM watch</h2><p className="mf-awr-lead">The AUM watch could not be read right now; the fund's other figures are not affected.</p></section>;
  return <AumWatchView w={q.data} />;
}
