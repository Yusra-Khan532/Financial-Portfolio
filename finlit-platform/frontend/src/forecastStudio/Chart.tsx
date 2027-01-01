// Task #722: the studio chart (the pack's ForecastChart.jsx): reported years solid, the estimate dotted and moving, the measured range shaded, a hover
// column with its tooltip, the method lines, the "Playing" badge. Arrow keys move the reading year by year (the site's rule for charts); the table
// below carries the same numbers.
import type { KeyboardEvent } from "react";
import type { Geometry } from "./chart";
import { DASH, pc, type Metric } from "./format";

export function StudioChart({ g, M, hoverYear, onHoverYear, playing, playLabel, playSub, ariaLabel, mine }: {
  g: Geometry; M: Metric; hoverYear: string | null; onHoverYear: (y: string | null) => void; playing: boolean; playLabel: string; playSub: string; ariaLabel: string; mine: boolean;
}) {
  const hov = g.cols.find((c) => c.y === hoverYear);
  const tipLeft = hov ? Math.min(66, Math.max(2, (hov.x / g.width) * 100 + 2)) : 0;
  const onKey = (e: KeyboardEvent) => {
    if (!["ArrowLeft", "ArrowRight", "Home", "End", "Escape"].includes(e.key)) return;
    e.preventDefault();
    if (e.key === "Escape") { onHoverYear(null); return; }
    const at = hov ? hov.i : e.key === "ArrowLeft" ? g.cols.length : -1;
    const to = e.key === "Home" ? 0 : e.key === "End" ? g.cols.length - 1 : Math.max(0, Math.min(g.cols.length - 1, at + (e.key === "ArrowRight" ? 1 : -1)));
    onHoverYear(g.cols[to]?.y ?? null);
  };
  const change = hov && hov.v != null && hov.prev?.v != null && hov.prev.v > 0 && hov.v > 0 ? pc(hov.v / hov.prev.v - 1) : null;
  return (
    <div className="fcs-chart-wrap" onMouseLeave={() => onHoverYear(null)} tabIndex={0} onKeyDown={onKey} onBlur={() => onHoverYear(null)}
      aria-label={`${ariaLabel}. Use the left and right arrow keys to read each year.`}>
      {playing && <div className="fcs-playbadge" role="status"><span className="fcs-lbl">Playing</span><b className="fcs-num">{playLabel}</b><span className="fcs-num">{playSub}</span></div>}
      <svg className="fcs-ch" viewBox={g.viewBox} role="img" aria-label={ariaLabel}>
        {g.grid.map((l, i) => (
          <g key={i}><line x1={g.plotLeft} x2={g.plotRight} y1={l.y} y2={l.y} stroke="var(--fcs-line)" /><text x={g.plotLeft - 8} y={l.y} dy="4" textAnchor="end" fontSize="11" className="fcs-ax" fill="var(--fcs-tx3)">{l.label}</text></g>
        ))}
        {g.cols.map((c) => (
          <rect key={c.y} className={`fcs-col${hoverYear === c.y ? " on" : ""}`} x={c.x - g.colWidth / 2} y={g.plotTop} width={g.colWidth} height={g.plotBottom - g.plotTop} onMouseEnter={() => onHoverYear(c.y)} />
        ))}
        {g.todayX != null && <>
          <line x1={g.todayX} x2={g.todayX} y1={g.plotTop} y2={g.plotBottom} stroke="var(--fcs-line2)" strokeDasharray="3 3" />
          <text x={g.todayX} y="12" textAnchor="middle" fontSize="11" className="fcs-ax-t" fill="var(--fcs-tx3)">LATEST REPORTED</text>
        </>}
        {g.band && <polygon className="fcs-band" points={g.band} />}
        {g.hist.map((p, i) => <polyline key={i} className="fcs-hist" points={p} />)}
        {g.fut && <polyline className="fcs-fut" points={g.fut} />}
        {g.lines.map((l) => <polyline key={l.k} className={`fcs-ml${l.on ? " on" : ""}`} points={l.points} stroke={l.color} />)}
        {g.single && <polyline className="fcs-mdl" points={g.single} />}
        {hov && <line x1={hov.x} x2={hov.x} y1={g.plotTop} y2={g.plotBottom} stroke="var(--fcs-acc)" opacity=".5" />}
        {g.cols.map((c) => c.yPos == null ? null : <circle key={c.y} className="fcs-dot" cx={c.x} cy={c.yPos} r={hoverYear === c.y ? 6 : 3.5} fill={c.est ? "var(--fcs-panel)" : "var(--fcs-acc)"} stroke="var(--fcs-acc)" strokeWidth="2" />)}
        {/* on a phone every other year label is hidden (counted from the latest reported year, which always shows), so the labels never run together */}
        {g.cols.map((c) => <text key={c.y} x={c.x} y={g.plotBottom + 22} textAnchor="middle" fontSize="11" className={`fcs-ax fcs-ax-x${(c.i - g.lastIndex) % 2 ? " fcs-alt" : ""}`} fill={c.est ? "var(--fcs-acc)" : "var(--fcs-tx3)"}>{c.y}</text>)}
      </svg>
      {hov && (
        <div className="fcs-ctip" style={{ left: `${tipLeft}%` }}>
          <div className="fcs-ctip-y">{hov.y} · {hov.est ? (mine ? "your assumptions" : "estimate") : "reported"}</div>
          {hov.est && !mine && hov.lo != null && hov.hi != null
            ? <><div className="fcs-ctip-v fcs-num">{M.fmt(hov.lo)} – {M.fmt(hov.hi)}</div><div className="fcs-num">80% range · middle figure {M.fmt(hov.v)}</div></>
            : <div className="fcs-ctip-v fcs-num">{hov.v == null ? DASH : M.fmt(hov.v)}</div>}
          {change && <div className="fcs-num">{change} vs {hov.prev?.y}</div>}
          <div className="fcs-num fcs-ctip-r">{!hov.est ? (hov.v == null ? "Not reported for this year" : "From the company's reported results")
            : hov.lo != null && hov.hi != null ? "From past figures, not advice" : `No range: ${hov.why ?? "none for this estimate."}`}</div>
        </div>
      )}
    </div>
  );
}
