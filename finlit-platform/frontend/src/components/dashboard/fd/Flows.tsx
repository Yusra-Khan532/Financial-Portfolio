// Task #616 (pack 09): FII / DII flows (#fd-flows). README: half card. FII/FPI net and DII net (₹ crore, days of buying/selling), 30-session bars (hover a bar
// for the day), totals for 30 sessions, link to full data. Chip "NSE provisional · <date>". qa: bars hover; totals add up.
// Every figure is GET /api/flows (NSE's provisional report, NSDL for the days it fills); the totals are the sums of exactly the bars drawn. Describes past
// flows; never advice.
import { useEffect, useRef, useState, type KeyboardEvent, type PointerEvent, type ReactNode } from "react";
import { Link } from "react-router";
import { useFlows } from "../../../lib/flows";
import { diiState } from "../../../lib/flowsMath";
import { Icon } from "../../../lib/icons";
import { chip, cr, dm, lastN, readout, runWords, scale, things, totals } from "../../../lib/fdFlows";
import { Things } from "./Sectors";
import { Waiting } from "../../LoadState";   // task #660 (SW-28): a wait says when it is slow; a failure offers Retry

const cls = (v: number | null | undefined) => (v == null || v === 0 ? undefined : v > 0 ? "fd-up" : "fd-dn");
const arrow = (v: number | null | undefined) => (v == null || v === 0 ? "" : v > 0 ? "▲ " : "▼ ");

/** The line under the title (the pack's). */
export const FLOWS_NOTE = "Net buying (+) or selling (−), ₹ crore, cash market";

/** The chip "NSE provisional · 4 Dec" and the ⋯ menu. */
export function FlowsTools({ menu }: { menu: ReactNode }) {
  const q = useFlows(), c = chip(q.data);
  const [m, setM] = useState(false), box = useRef<HTMLDivElement>(null);
  useEffect(() => { if (!m) return; const f = (e: MouseEvent) => { if (!box.current?.contains(e.target as Node)) setM(false); }; const k = (e: globalThis.KeyboardEvent) => { if (e.key === "Escape") setM(false); };
    document.addEventListener("mousedown", f); document.addEventListener("keydown", k); return () => { document.removeEventListener("mousedown", f); document.removeEventListener("keydown", k); }; }, [m]);
  return (
    <div className="fd-m-tools fd-w-tools fd-fl-tools">
      {c && <span className="fd-asof" title="The source and day of the latest session's figures">{c}</span>}
      <div className="fd-m-more" ref={box}>
        <button type="button" className="fd-ib" aria-label="More for FII / DII flows" aria-haspopup="menu" aria-expanded={m} onClick={() => setM(!m)}><Icon name="more" size={16} /></button>
        {m && <div className="fd-menu fd-m-menu" role="menu" onClick={() => setM(false)}>{menu}</div>}
      </div>
    </div>
  );
}

const W = 600, H = 150, MID = H / 2;
/** 30 sessions: per day an FII bar and a DII bar side by side, buying above the line and selling below. Hover, tap or the arrow keys pick a day. */
function Bars({ bars, pick, onPick }: { bars: ReturnType<typeof lastN>; pick: number | null; onPick: (i: number | null) => void }) {
  const max = scale(bars), step = W / bars.length, bw = Math.max(2, step * 0.36), y = (v: number) => (Math.abs(v) / max) * (MID - 6);
  const at = (e: PointerEvent<SVGSVGElement>) => { const r = e.currentTarget.getBoundingClientRect(); onPick(Math.max(0, Math.min(bars.length - 1, Math.floor(((e.clientX - r.left) / r.width) * bars.length)))); };
  const key = (e: KeyboardEvent<SVGSVGElement>) => {
    if (e.key === "ArrowLeft" || e.key === "ArrowRight") { e.preventDefault(); const d = e.key === "ArrowLeft" ? -1 : 1; onPick(Math.max(0, Math.min(bars.length - 1, (pick ?? (d < 0 ? bars.length : -1)) + d))); }
    else if (e.key === "Escape") onPick(null);
  };
  const t = totals(bars);
  return (
    <svg className="fd-fl-svg" viewBox={`0 0 ${W} ${H}`} role="img" tabIndex={0} onPointerMove={at} onPointerDown={at} onPointerLeave={(e) => { if (e.pointerType === "mouse") onPick(null); }} onKeyDown={key} onBlur={() => onPick(null)}
      aria-label={`FII and DII net flows, last ${bars.length} sessions from ${dm(bars[0].d)} to ${dm(bars[bars.length - 1].d)}: FII ${cr(t.fii)}, DII ${cr(t.dii)} in all. Left and right arrows read one day.`}>
      <line x1={0} x2={W} y1={MID} y2={MID} className="fd-fl-z" />
      {bars.map((d, i) => { const x = i * step + step / 2, f = d.fii?.net, g = d.dii?.net, dim = pick != null && pick !== i; return (
        <g key={d.d} className={dim ? "fd-fl-dim" : undefined}>
          {pick === i && <rect x={i * step} y={0} width={step} height={H} className="fd-fl-hi" />}
          {typeof f === "number" && <rect x={x - bw - 0.5} y={f >= 0 ? MID - y(f) : MID} width={bw} height={Math.max(1, y(f))} rx={1.5} className="fd-fl-fii" />}
          {typeof g === "number" && <rect x={x + 0.5} y={g >= 0 ? MID - y(g) : MID} width={bw} height={Math.max(1, y(g))} rx={1.5} className="fd-fl-dii" />}</g>); })}
    </svg>
  );
}

export function FlowsBody() {
  const q = useFlows(), f = q.data, l = f?.latest, [pick, setPick] = useState<number | null>(null);
  if (q.isLoading) return <Waiting className="fd-wnone">Loading FII / DII figures…</Waiting>;
  if (q.isError || !f || !l) return <p className="fd-wnone">FII / DII figures are not available right now. They load after each trading day. <Link to="/fii-dii">Open FII / DII →</Link></p>;
  const bars = lastN(f.days), t = totals(bars), items = things(f);
  return (
    <div className="fd-fl">
      {items.length > 0 && <div className="fd-fl-tk"><Things items={items} /></div>}
      <div className="fd-fl-x">
        <div className="fd-fl-big"><small>FII / FPI net</small><b className={cls(l.fii.net)}>{arrow(l.fii.net)}<span className="fd-fl-nw">{cr(l.fii.net)}</span></b><span>{runWords(f.streaks.fii)}</span></div>
        <div className="fd-fl-big"><small>DII net</small>{l.dii?.net != null ? <><b className={cls(l.dii.net)}>{arrow(l.dii.net)}<span className="fd-fl-nw">{cr(l.dii.net)}</span></b><span>{runWords(f.streaks.dii)}</span></>
          : <><b>—</b><span>{diiState(f) === "none" ? "Not published by a permitted source" : "Not published for this day"}</span></>}</div>
      </div>
      {bars.length > 0 && <>
        <Bars bars={bars} pick={pick} onPick={setPick} />
        <div className="fd-fl-ax" aria-hidden="true"><span>{dm(bars[0].d)}</span><span>{dm(bars[bars.length - 1].d)}</span></div>
        <p className="fd-fl-lg" aria-live="polite"><span><i className="fd-fl-fii" />FII</span><span><i className="fd-fl-dii" />DII</span>
          {pick != null ? <b className="fd-fl-ro">{readout(bars[pick])}</b> : <span className="fd-fl-hint">hover a bar for the day</span>}</p>
        <p className="fd-fl-tot">Last {bars.length} sessions: <span className="fd-fl-nw">FII <b className={cls(t.fii)}>{cr(t.fii)}</b></span>{t.dii != null && <> · <span className="fd-fl-nw">DII <b className={cls(t.dii)}>{cr(t.dii)}</b></span></>}
          {(t.fiiDays < bars.length || (t.dii != null && t.diiDays < bars.length)) && <small> · {t.fiiDays < bars.length ? `FII on ${t.fiiDays} of them` : ""}{t.fiiDays < bars.length && t.dii != null && t.diiDays < bars.length ? ", " : ""}{t.dii != null && t.diiDays < bars.length ? `DII on ${t.diiDays}` : ""}</small>}</p>
      </>}
      <div className="fd-ft"><Link to="/fii-dii">Full FII/DII data and history →</Link></div>
    </div>
  );
}
