// Task #748 (pack 01 §09) adds the 10 / 30 sessions switch and the (i) on the totals.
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
import { FdInfo } from "./Kit";
import { Waiting } from "../../LoadState";   // task #660 (SW-28): a wait says when it is slow; a failure offers Retry
import { touchWords } from "../../../lib/touchWords";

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

/** Task #748 rework (17 Dec, point 13): the y-axis of the preview, a nice step from half the largest bar, the same distance above and below 0
 *  ("+20k", "+10k", "0", "−10k", "−20k" in ₹ crore). */
export function flowTicks(max: number): { step: number; top: number; ticks: number[] } {
  const raw = Math.max(1, max) / 2, mag = 10 ** Math.floor(Math.log10(raw)), step = [1, 2, 5, 10].map((k) => k * mag).find((x) => x >= raw) ?? 10 * mag;
  const top = Math.ceil(Math.max(1, max) / step) * step, ticks: number[] = [];
  for (let v = -top; v <= top + 1e-9; v += step) ticks.push(Math.round(v));
  return { step, top, ticks };
}
/** "+20k", "−5k", "0", "+500" for an axis label in ₹ crore. */
export const tickLabel = (v: number): string => (v === 0 ? "0" : `${v > 0 ? "+" : "−"}${Math.abs(v) >= 1000 ? `${+(Math.abs(v) / 1000).toFixed(1)}k` : Math.abs(v)}`);

/** The chart's height as the preview fits it: start at 200 px (Compact 150) and grow or shrink by the gap between this card and Global markets
 *  beside it, so the two end on one line (140 to 420 px; Compact from 110). On a phone, where the cards stack, the start height. */
export const FLOW_H = { detailed: { start: 200, min: 140 }, compact: { start: 150, min: 110 }, max: 420 } as const;
export const fitFlowH = (h: number, gap: number, compact: boolean): number => Math.max(FLOW_H[compact ? "compact" : "detailed"].min, Math.min(FLOW_H.max, Math.round(h + gap)));

/** The card's height without the stretch of its grid row: less the body's space under what it holds, and less a foot link pushed down to the
 *  card's foot (Global markets) beyond the usual 16 px above it. */
const natural = (card: HTMLElement | null): number | null => {
  const body = card?.querySelector<HTMLElement>(".fd-body"), inner = body?.firstElementChild, last = inner?.lastElementChild, prev = last?.previousElementSibling;
  if (!card || !body || !inner) return null;
  const r = (e: Element) => e.getBoundingClientRect();
  return card.offsetHeight - Math.max(0, r(body).bottom - r(inner).bottom) - (last && prev ? Math.max(0, r(last).top - r(prev).bottom - 16) : 0);
};
function useFitHeight(compact: boolean): [number, (el: HTMLDivElement | null) => void] {
  const start = FLOW_H[compact ? "compact" : "detailed"].start, [h, setH] = useState<number>(start), [el, setEl] = useState<HTMLDivElement | null>(null);
  useEffect(() => setH(start), [start]);
  useEffect(() => {
    if (!el || typeof ResizeObserver === "undefined") return;
    const fit = () => {
      const a = document.getElementById("fd-flows"), b = document.getElementById("fd-global");
      if (!a || !b || b.classList.contains("fd-folded") || a.classList.contains("fd-folded") || Math.abs(a.getBoundingClientRect().top - b.getBoundingClientRect().top) > 2) { setH(start); return; }
      const na = natural(a), nb = natural(b);
      if (na == null || nb == null || Math.abs(nb - na) < 4) return;
      setH((x) => fitFlowH(x, nb - na, compact));
    };
    const ro = new ResizeObserver(() => requestAnimationFrame(fit));
    ro.observe(el); const g = document.querySelector("#fd-global .fd-body > *"); if (g) ro.observe(g);
    fit(); return () => ro.disconnect();
  }, [el, compact, start]);
  return [h, setEl];
}

/** 30 sessions: per day an FII bar and a DII bar side by side, buying above the line and selling below, on a y-axis in ₹ crore with grid lines and
 *  the first and last day under it. Hover, tap or the arrow keys pick a day. */
function Bars({ bars, pick, onPick, h }: { bars: ReturnType<typeof lastN>; pick: number | null; onPick: (i: number | null) => void; h: number }) {
  const ref = useRef<HTMLDivElement>(null), [w, setW] = useState(0);
  useEffect(() => { const el = ref.current; if (!el) return; const f = () => setW(el.clientWidth); f();
    if (typeof ResizeObserver === "undefined") return; const ro = new ResizeObserver(f); ro.observe(el); return () => ro.disconnect(); }, []);
  const W = Math.max(260, w || 540), L = 40, B = 20, T = 8, { top, ticks } = flowTicks(scale(bars));
  const y = (v: number) => T + ((top - v) * (h - T - B)) / (2 * top), step = (W - L) / bars.length, bw = Math.max(2, step * 0.36);
  const at = (e: PointerEvent<SVGSVGElement>) => { const r = e.currentTarget.getBoundingClientRect(), x = e.clientX - r.left - (L / W) * r.width; onPick(Math.max(0, Math.min(bars.length - 1, Math.floor((x / (r.width * (1 - L / W))) * bars.length)))); };
  const key = (e: KeyboardEvent<SVGSVGElement>) => {
    if (e.key === "ArrowLeft" || e.key === "ArrowRight") { e.preventDefault(); const d = e.key === "ArrowLeft" ? -1 : 1; onPick(Math.max(0, Math.min(bars.length - 1, (pick ?? (d < 0 ? bars.length : -1)) + d))); }
    else if (e.key === "Escape") onPick(null);
  };
  const t = totals(bars);
  return (
    <div className="fd-fl-cw" ref={ref}>
      <svg className="fd-fl-svg" width={W} height={h} viewBox={`0 0 ${W} ${h}`} role="img" tabIndex={0} onPointerMove={at} onPointerDown={at} onPointerLeave={(e) => { if (e.pointerType === "mouse") onPick(null); }} onKeyDown={key} onBlur={() => onPick(null)}
        aria-label={`FII and DII net flows, last ${bars.length} sessions from ${dm(bars[0].d)} to ${dm(bars[bars.length - 1].d)}: FII ${cr(t.fii)}, DII ${cr(t.dii)} in all. Left and right arrows read one day.`}>
        {ticks.map((v) => <g key={v}><line x1={L} x2={W} y1={y(v)} y2={y(v)} className={v === 0 ? "fd-fl-z" : "fd-fl-gl"} /><text x={L - 6} y={y(v) + 4} textAnchor="end" className="fd-fl-ta">{tickLabel(v)}</text></g>)}
        {bars.map((d, i) => { const x = L + i * step + step / 2, f = d.fii?.net, g = d.dii?.net, dim = pick != null && pick !== i; return (
          <g key={d.d} className={dim ? "fd-fl-dim" : undefined}>
            {pick === i && <rect x={L + i * step} y={T} width={step} height={h - T - B} className="fd-fl-hi" />}
            {typeof f === "number" && <rect x={x - bw - 0.5} y={Math.min(y(0), y(f))} width={bw} height={Math.max(1, Math.abs(y(f) - y(0)))} rx={1.5} className="fd-fl-fii" />}
            {typeof g === "number" && <rect x={x + 0.5} y={Math.min(y(0), y(g))} width={bw} height={Math.max(1, Math.abs(y(g) - y(0)))} rx={1.5} className="fd-fl-dii" />}</g>); })}
        <text x={L} y={h - 5} className="fd-fl-ta">{dm(bars[0].d)}</text><text x={W} y={h - 5} textAnchor="end" className="fd-fl-ta">{dm(bars[bars.length - 1].d)}</text>
      </svg>
    </div>
  );
}

const FLOW_N_PREF = "fd748-flowN";   // task #748 (pack 01 §09): the 10 / 30 sessions switch, remembered in this browser
const readN = (): 10 | 30 => { try { return localStorage.getItem(FLOW_N_PREF) === "10" ? 10 : 30; } catch { return 30; } };
const TOT_HELP = "Sum of daily net figures, cash market, exchange trades only. IPO and QIP allotments are not included.";

export function FlowsBody({ compact = false }: { compact?: boolean }) {
  const q = useFlows(), f = q.data, l = f?.latest, [pick, setPick] = useState<number | null>(null), [n, setNRaw] = useState<10 | 30>(readN);
  const [h, fitRef] = useFitHeight(compact);
  const setN = (v: 10 | 30) => { setNRaw(v); setPick(null); try { localStorage.setItem(FLOW_N_PREF, String(v)); } catch { /* this visit only */ } };
  if (q.isLoading) return <Waiting className="fd-wnone">Loading FII / DII figures…</Waiting>;
  if (q.isError || !f || !l) return <p className="fd-wnone">FII / DII figures are not available right now. They load after each trading day. <Link to="/fii-dii">Open FII / DII →</Link></p>;
  const bars = lastN(f.days, n), t = totals(bars), items = things(f), day = dm(l.d);
  // Task #748 rework (17 Dec, point 13): the preview's order and sizes. Two small boxes (label · day, figure, run), the legend and the switch
  // above the chart, the chart on a y-axis, the totals, then the link with "n things to know" beside it (it had its own row, which the preview has not).
  return (
    <div className="fd-fl" ref={fitRef}>
      <div className="fd-fl-x">
        <div className="fd-fl-big"><small>FII / FPI net · {day}</small><b className={cls(l.fii.net)}>{arrow(l.fii.net)}<span className="fd-fl-nw">{cr(l.fii.net)}</span></b><span>{runWords(f.streaks.fii)}</span></div>
        <div className="fd-fl-big"><small>DII net · {day}</small>{l.dii?.net != null ? <><b className={cls(l.dii.net)}>{arrow(l.dii.net)}<span className="fd-fl-nw">{cr(l.dii.net)}</span></b><span>{runWords(f.streaks.dii)}</span></>
          : <><b>—</b><span>{diiState(f) === "none" ? "Not published by a permitted source" : "Not published for this day"}</span></>}</div>
      </div>
      {bars.length > 0 && <>
        <p className="fd-fl-lg" aria-live="polite"><span><i className="fd-fl-fii" />FII</span><span><i className="fd-fl-dii" />DII</span>
          {pick != null ? <b className="fd-fl-ro">{readout(bars[pick])}</b> : <span className="fd-fl-hint">{touchWords("₹ crore · hover a bar")}</span>}
          <span className="fd-seg fd-sm fd-fl-n" role="group" aria-label="Sessions">{([10, 30] as const).map((v) => <button key={v} type="button" aria-pressed={n === v} onClick={() => setN(v)}>{v} sessions</button>)}</span></p>
        <Bars bars={bars} pick={pick} onPick={setPick} h={h} />
        <p className="fd-fl-tot">Last {bars.length} sessions: <span className="fd-fl-nw">FII <b className={cls(t.fii)}>{cr(t.fii)}</b></span>{t.dii != null && <> · <span className="fd-fl-nw">DII <b className={cls(t.dii)}>{cr(t.dii)}</b></span></>}
          <FdInfo about="the session totals" text={TOT_HELP} />{(t.fiiDays < bars.length || (t.dii != null && t.diiDays < bars.length)) && <small> · {t.fiiDays < bars.length ? `FII on ${t.fiiDays} of them` : ""}{t.fiiDays < bars.length && t.dii != null && t.diiDays < bars.length ? ", " : ""}{t.dii != null && t.diiDays < bars.length ? `DII on ${t.diiDays}` : ""}</small>}</p>
      </>}
      <div className="fd-ft fd-fl-ft"><Link to="/fii-dii">Full FII/DII data and history →</Link>{items.length > 0 && <Things items={items} />}</div>
    </div>
  );
}
