// Task #497: the AUM watch on the mutual fund report. When a fund's AUM moved far more than its own history and similar funds explain, the issue is shown
// directly under the fund's glance (no hover): what moved, how much, since when, against similar funds, its usual month, still moving or held, a chart of
// its month-end AUM against the similar funds' median, what AUM alone cannot tell, and the source with its date. A fund in line, or not judged yet, shows the
// same box with its verdict, the brief's row of figures (AUM, 1, 3 and 12 months, unusual since) and the chart open (6 Dec 2026 rework); a fund with no AUM
// history on file shows no box. The ETF report shows it too, by the ETF's ISIN. Figures: /api/mf/{code}/aum-watch (finlit/mfaum.py). Describes; never advice.
// Task #636: the red dot blinks beside the fund's name in the lists and on the fund page, with a brief note on hover; on the fund page the alert
// opens by itself once and shrinks back into the dot (AumAlert).
import { useCallback, useEffect, useId, useLayoutEffect, useMemo, useRef, useState } from "react";
import { createPortal } from "react-dom";
import { useQuery } from "@tanstack/react-query";
import { ApiError, apiGet } from "../lib/api";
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
    peerPct: number | null; peers: number; group: string; band: number; usual?: number | null; status: string; asOfLabel: string; text: string } | null;
};

const MON = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
export const monthLabel = (iso: string) => { const [y, m] = iso.split("-").map(Number); return `${MON[m - 1]} ${y}`; };
const signed = (x: number, d = 1) => `${x >= 0 ? "+" : "−"}${Math.abs(x).toFixed(d)}%`;
export const crore = (x: number) => `₹${Math.round(Math.abs(x)).toLocaleString("en-IN")} Cr`;

/** Task #660 part S (31-d3: "Unusual AUM move" table 35 rows, 1,369 px, no paging): the months the figures table shows first; "Show all" adds the rest. */
const ROWS_FIRST = 12;
/** The chart: the fund's month-end AUM and the similar funds' median, both indexed to 100 at the first month (one axis), the unusual stretch in red. */
export function AumChart({ w }: { w: AumWatchFull }) {
  const pts = (w.series ?? []).filter((p) => p.index != null);
  const [hi, setHi] = useState<number | null>(null);
  const [allRows, setAllRows] = useState(false);   // task #660 part S (31-d3): the figures table opens on the latest 12 months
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
        <table data-pin-head><thead><tr><th scope="col">Month</th><th scope="col" className="r">AUM</th><th scope="col" className="r">Index</th><th scope="col" className="r">Similar funds</th></tr></thead>
          <tbody>{(allRows ? pts : pts.slice(-ROWS_FIRST)).map((p) => <tr key={p.month}><th scope="row">{monthLabel(p.month)}</th><td className="r">{crore(p.crore)}</td><td className="r">{(p.index as number).toFixed(1)}</td><td className="r">{p.peerIndex == null ? "–" : p.peerIndex.toFixed(1)}</td></tr>)}</tbody></table>
        {pts.length > ROWS_FIRST && <button type="button" className="mf-awr-all" aria-expanded={allRows} onClick={() => setAllRows((a) => !a)}>{allRows ? `Show the latest ${ROWS_FIRST} months` : `Show all ${pts.length} months`}</button>}
      </details>
    </figure>
  );
}

/** Task #636 (the team's design file, fund-page-aum-alert.html: "the alert title says 'move' on purpose: ... set the wording from the real direction of
 *  the change"): the word for the alert's title. The watch's `dir` is the direction against similar funds, so a fund whose AUM rose, but by far less
 *  than similar funds', used to read "Unusual AUM fall" over "AUM rose ₹32,596 Cr". It reads "rise" or "fall" only when both agree, else "move". */
export const aumWord = (dir: "up" | "down", pct: number) => (dir === "up" && pct >= 0 ? "rise" : dir === "down" && pct <= 0 ? "fall" : "move");
export const aumTitle = (w: Pick<AumWatch, "dir" | "changePct" | "sinceLabel">) => `Unusual AUM ${aumWord(w.dir, w.changePct)} since ${w.sinceLabel}`;
/** Task #636 (team: "when hover over it just give a brief about"): the short note the red dot shows; the full sentence stays in its spoken name. */
export function aumBrief(w: AumWatch) {
  const peers = w.peerPct == null ? "" : `; similar funds (${w.group}) ${signed(w.peerPct)}`;
  return `Since ${w.sinceLabel} its AUM is ${w.changePct >= 0 ? "up" : "down"} ${Math.abs(w.changePct).toFixed(1)}% (${crore(w.changeCrore)})${peers}. Its usual month ${usualPace(w.usual, w.band)}. ${capFirst(w.status)}.`;
}
/** Task #497 check (11 Dec 2026): a fund that usually outgrows similar funds by 1.8% a month is flagged when it only keeps pace with them, and
 *  "+25.3%; similar funds +27.7%" alone read as in line: its usual pace is said when it is 0.5% a month or more either way. */
export const showsPace = (usual: number | null | undefined): usual is number => usual != null && Math.abs(usual) >= 0.5;
export const usualPace = (usual: number | null | undefined, band: number) =>
  showsPace(usual) ? `runs ${Math.abs(usual).toFixed(1)}% ${usual > 0 ? "ahead of" : "behind"} similar funds, give or take ${band.toFixed(1)}%` : `stays within ±${band.toFixed(1)}%`;

/** The hover, focus or tap state of a red dot: shown beside one element; hidden again by leaving it, Esc, a tap elsewhere or any scroll. */
function useAumTip() {
  const [at, setAt] = useState<HTMLElement | null>(null);
  useEffect(() => {
    if (!at) return;
    const since = Date.now();
    const hide = () => setAt(null);
    // a tap focuses the dot, and the list's own sideways scroller may then scroll a little: only a scroll after the first 0.3 s hides the note
    const scrolled = () => { if (Date.now() - since > 300) hide(); };
    const key = (e: KeyboardEvent) => { if (e.key === "Escape") hide(); };
    const out = (e: PointerEvent) => { if (!at.contains(e.target as Node | null)) hide(); };
    addEventListener("scroll", scrolled, true); addEventListener("keydown", key); addEventListener("pointerdown", out, true);
    return () => { removeEventListener("scroll", scrolled, true); removeEventListener("keydown", key); removeEventListener("pointerdown", out, true); };
  }, [at]);
  return [at, setAt] as const;
}
const Warn = () => <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.4" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true"><path d="M12 3l10 18H2z" /><path d="M12 10v5" /><path d="M12 18.5v.01" /></svg>;
/** The brief warning above (or, near the top of the window, below) a red dot. */
function AumTip({ anchor, w, hint }: { anchor: HTMLElement; w: AumWatch; hint: string }) {
  const ref = useRef<HTMLDivElement>(null);
  useLayoutEffect(() => {
    const el = ref.current; if (!el) return;
    const r = anchor.getBoundingClientRect(), vw = document.documentElement.clientWidth || innerWidth, tw = el.offsetWidth, th = el.offsetHeight;
    el.style.left = `${Math.max(8, Math.min(vw - tw - 8, r.left + r.width / 2 - tw / 2))}px`;
    const top = r.top - th - 10;
    el.style.top = `${top < 72 ? r.bottom + 10 : top}px`;   // 72: below the site's 62px header
  }, [anchor]);
  return createPortal(<div ref={ref} className="mf-awt" role="tooltip"><b><Warn />{aumTitle(w)}</b>{aumBrief(w)}<small>{hint}</small></div>, document.body);
}

/** Task #497, reworked by task #636 (team, 10 Dec 2026: "for unusual changes in AUM it shall look like this in list, only the red dot ... when hover
 *  over it just give a brief about, and light shall blink"): the blinking red dot beside a flagged fund's NAME in the Mutual funds list and the MF
 *  screener (it used to sit beside the fund size, off-screen to the right). Hover, focus or tap shows a brief note; its spoken name has the full sentence.
 *  The blink stops for readers who ask for reduced motion; on a touch screen the tap area is 44px. */
export function AumDot({ w }: { w: AumWatch }) {
  const [at, setAt] = useAumTip();
  // as task #398 found for the (i) pop-ups: after a tap the phone's browser fires a made-up "mouse leave" (and later a blur), which closed the note at
  // once; a note opened by a finger stays until a tap elsewhere, Esc or a scroll
  const finger = useRef(false);
  return (<>
    <button type="button" className="mf-aw" aria-label={`Unusual AUM move. ${w.text}`} onPointerDown={(e) => { finger.current = e.pointerType === "touch"; }}
      onMouseEnter={(e) => setAt(e.currentTarget)} onMouseLeave={() => { if (!finger.current) setAt(null); }}
      onFocus={(e) => setAt(e.currentTarget)} onBlur={() => { if (!finger.current) setAt(null); }}
      onClick={(e) => { e.stopPropagation(); e.preventDefault(); setAt(e.currentTarget); }}><span className="mf-aw-d mf-aw-blink" aria-hidden="true" /></button>
    {at && <AumTip anchor={at} w={w} hint={`Month-end AUM from AMFI, to ${w.asOfLabel}. The fund's page has the chart and figures.`} />}
  </>);
}

export const useAumWatch = (code: number | string, enabled = true) => useQuery<AumWatchFull>({ queryKey: ["mf", "aum-watch", code], queryFn: () => apiGet<AumWatchFull>(`/api/mf/${code}/aum-watch`), staleTime: 30 * 60_000, retry: (n, e) => !(e instanceof ApiError && e.status === 404) && n < 1, enabled: enabled && code !== "" });
type AlertState = "closed" | "open" | "closing";
/** Task #636 (the team's design file, fund-page-aum-alert.html: "see the alert pop up, how it comes and hides"): on a flagged fund's page, the blinking
 *  red dot right after the fund's name. Hover or focus shows the brief note; a click or tap opens the alert. The alert also opens by itself once, a
 *  moment (0.9 s) after the page loads, growing out of the dot; the cross, Esc, or any scroll outside it shrinks it back into the dot. Nothing else on
 *  the page changes: the AUM watch box under the glance stays as it is. Same figures and cache as the box (/api/mf/{code}/aum-watch). */
export function AumAlert({ code }: { code: number | string }) {
  const q = useAumWatch(code);
  const w = q.data;
  if (!w || w.status !== "flag" || !w.flag) return null;
  return <AumAlertDot w={w} f={w.flag} />;
}
function AumAlertDot({ w, f }: { w: AumWatchFull; f: NonNullable<AumWatchFull["flag"]> }) {
  const dot = useRef<HTMLButtonElement>(null), pop = useRef<HTMLElement>(null);
  const [st, setSt] = useState<AlertState>("closed"), [shown, setShown] = useState(false);
  const [tipAt, setTipAt] = useAumTip();
  const openedAt = useRef(0), byUser = useRef(false), auto = useRef(false);
  const hid = useId();
  const brief = f as unknown as AumWatch;   // the flag carries every field of the list's AumWatch
  const open = useCallback((user: boolean) => { auto.current = true; setTipAt(null); byUser.current = user; openedAt.current = Date.now(); setShown(false); setSt("open"); }, [setTipAt]);
  const close = useCallback(() => {
    if (pop.current?.contains(document.activeElement)) dot.current?.focus({ preventScroll: true });   // focus goes back to the dot it came from
    setSt((s) => (s === "open" ? "closing" : s));
  }, []);
  // it opens by itself once, a moment after the page has settled
  useEffect(() => { const t = window.setTimeout(() => { if (!auto.current) open(false); }, 900); return () => window.clearTimeout(t); }, [open]);
  // it grows from, and shrinks back into, its dot
  useLayoutEffect(() => {
    const p = pop.current, d = dot.current;
    if (!p || !d || st === "closed") return;
    const r = d.getBoundingClientRect();
    p.style.transformOrigin = `${r.left + r.width / 2 - p.offsetLeft}px ${r.top + r.height / 2 - (p.offsetTop - p.offsetHeight / 2)}px`;
    if (st !== "open") return;
    if (byUser.current) p.focus({ preventScroll: true });   // opened by the reader: focus moves into it; opened by itself: focus stays where it is
    const raf = requestAnimationFrame(() => setShown(true));
    return () => cancelAnimationFrame(raf);
  }, [st]);
  useEffect(() => {
    if (st === "closing") {
      const reduce = typeof matchMedia !== "undefined" && matchMedia("(prefers-reduced-motion: reduce)").matches;
      const t = window.setTimeout(() => { setSt((s) => (s === "closing" ? "closed" : s)); setShown(false); }, reduce ? 0 : 280);
      return () => window.clearTimeout(t);
    }
    if (st !== "open") return;
    const zoomed = () => !!document.querySelector(".cz-modal");   // the chart enlarged from inside the alert keeps it open
    const key = (e: KeyboardEvent) => { if (e.key === "Escape" && !zoomed()) close(); };
    const scroll = (e: Event) => {
      const t = e.target;
      if (t instanceof Node && (pop.current?.contains(t) || (t instanceof Element && t.closest(".cz-modal")))) return;
      if (zoomed() || Date.now() - openedAt.current < 400) return;
      close();
    };
    addEventListener("keydown", key); addEventListener("scroll", scroll, true);
    return () => { removeEventListener("keydown", key); removeEventListener("scroll", scroll, true); };
  }, [st, close]);
  const title = aumTitle(f);
  return (<>
    <button type="button" ref={dot} className="mf-aw mf-aw-h1" aria-label={`${title}: open the alert`} aria-expanded={st === "open"} aria-haspopup="dialog"
      onMouseEnter={(e) => { if (st !== "open") setTipAt(e.currentTarget); }} onMouseLeave={() => setTipAt(null)}
      onFocus={(e) => { if (st !== "open") setTipAt(e.currentTarget); }} onBlur={() => setTipAt(null)}
      onClick={(e) => { e.preventDefault(); e.stopPropagation(); open(true); }}><span className="mf-aw-d mf-aw-blink" aria-hidden="true" /></button>
    {tipAt && st !== "open" && <AumTip anchor={tipAt} w={brief} hint="Click or tap the dot to open the chart and figures." />}
    {st !== "closed" && createPortal(
      <section ref={pop} className={"mf-awr flag mf-awp" + (st === "closing" ? " to-dock" : shown ? " show" : "")} role="dialog" aria-labelledby={hid} tabIndex={-1}>
        <div className="mf-awp-head">
          <span className="mf-aw-d mf-aw-blink" aria-hidden="true" />
          <h2 id={hid}>{title}</h2>
          <button type="button" className="mf-awp-x" aria-label="Close the alert" onClick={close}>
            <svg width="16" height="16" viewBox="0 0 16 16" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" aria-hidden="true"><path d="M3 3l10 10M13 3L3 13" /></svg></button>
        </div>
        <p className="mf-awr-lead">{f.text}</p>
        <FlagFigs f={f} />
        {w.figures && <AumRow f={w.figures} judged />}
        {/* data-ct-panel: the chart's enlarge arrow stays in the chart's own corner, not the alert's (where the cross is) */}
        <div data-ct-panel=""><AumChart w={w} /></div>
        <p className="mf-awr-note">{CAVEAT}</p>
        <Src w={w} />
      </section>, document.body)}
  </>);
}

const CAVEAT = "AUM alone cannot separate money flowing in or out from the fund's own performance, a merger, a new offer or a reclassification; the fund house's factsheet says which. A screen, not a diagnosis, and not a recommendation.";

/** The brief's "How an alert is decided" (task #497 document, page 5), folded under the box on every fund. */
const HOW = [
  "Each month's change in AUM is compared with the median change of the other funds in the same group, which takes out market movement.",
  "Each fund is held to its own history: its usual month-to-month move sets the yardstick, and no fund is judged tighter than ±1.5% a month. A fund that usually grows faster (or slower) than similar funds is judged against that usual pace, which the note then gives.",
  "A fund gets a red dot when one month is far outside that yardstick, or when smaller moves in the same direction keep adding up.",
  "“Since when” is the month that run of unusual moves began. “How much” is the change in AUM from the month before it began to the latest month.",
  "An alert stays on for six months after the last unusual month. It reads “still moving” if the latest two months, taken together, are still out of line, “moved, then held” if AUM has settled near its new level, and “moved, then reversed” if it has since given most of the move back.",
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

/** A flagged fund's four figures: how much, since when, similar funds, its usual month (the box and the alert both show them). */
function FlagFigs({ f }: { f: NonNullable<AumWatchFull["flag"]> }) {
  return (
    <dl className="mf-awr-figs">
      <div><dt>How much</dt><dd>{f.changeCrore >= 0 ? "+" : "−"}{crore(f.changeCrore)}<small>{signed(f.changePct)} since {monthLabel(f.fromMonth)}</small></dd></div>
      <div><dt>Since</dt><dd>{f.sinceLabel}<small>{f.months} {f.months === 1 ? "month" : "months"} · {capFirst(f.status)}</small></dd></div>
      <div><dt>Similar funds</dt><dd>{f.peerPct == null ? "–" : signed(f.peerPct)}<small>median of {f.peers} {f.group} funds</small></dd></div>
      <div><dt>Its usual month</dt><dd>{showsPace(f.usual) ? `${signed(f.usual)} ±${f.band.toFixed(1)}%` : `±${f.band.toFixed(1)}%`}<small>{showsPace(f.usual) ? `${f.usual > 0 ? "ahead of" : "behind"} similar funds, from its own history` : "against similar funds, from its own history"}</small></dd></div>
    </dl>
  );
}
function Src({ w }: { w: AumWatchFull }) {
  return w.source ? <p className="mf-awr-src">Source: <a href={w.sourceUrl} target="_blank" rel="noreferrer">{w.source}</a>{w.asOfLabel ? `, to ${w.asOfLabel}` : ""}.</p> : null;
}

/** Task #652 (the team, 11 Dec 2026: "give a hide button for it after alert is closed"): once the alert has popped up and been closed, the flagged
 *  box under the fund's glance can be folded to its title line with Hide, and opened again with Show. Remembered on this device for this fund and this
 *  alert (the month it began), so a new alert shows in full again; without storage it simply starts open. Only the flagged box has it. */
const hideKey = (code: number | string, since: string) => `finlit.aumHide.${code}.${since}`;
// Task #656 (the team, 12 Dec 2026: "The fund page's 'Unusual AUM move' card has a Hide button; the ETF page's AUM Watch card has only an expand icon.
// Add the same Hide button and remember the choice."): on the ETF page (`hideAll`) the box has Hide whatever it says, remembered per ETF and per verdict
// (the key ends in "clear" or "pending", or the month an alert began), so a new verdict or a new alert shows in full again.
function useAumHidden(code: number | string | undefined, since: string | undefined): [boolean, (v: boolean) => void] {
  const key = code != null && since ? hideKey(code, since) : null;
  const [hidden, set] = useState(() => { try { return !!key && localStorage.getItem(key) === "1"; } catch { return false; } });
  const setHidden = useCallback((v: boolean) => {
    set(v);
    try { if (key) { if (v) localStorage.setItem(key, "1"); else localStorage.removeItem(key); } } catch { /* storage blocked: it stays as chosen until the page reloads */ }
  }, [key]);
  return [hidden, setHidden];
}

export function AumWatchView({ w, code, hideAll = false }: { w: AumWatchFull; code?: number | string; hideAll?: boolean }) {
  const [hidden, setHidden] = useAumHidden(code, w.status === "flag" ? w.flag?.since : hideAll ? w.status : undefined);
  const H = hideAll ? "h3" : "h2";   // task #656: on the ETF page the box sits under its numbered part heading "AUM watch"
  const src = <Src w={w} />;
  const row = w.figures ? <AumRow f={w.figures} judged={w.status !== "pending"} /> : null;
  if (w.status === "flag" && w.flag) {
    const f = w.flag;
    if (hidden) return (
      <section className="mf-awr flag mf-awr-hidden" aria-labelledby="mf-awr-h" id="aum-watch">
        <H id="mf-awr-h" className="mf-awr-t"><span className="mf-aw-d" aria-hidden="true" />{aumTitle(f)}
          <button type="button" className="mf-awr-hide" aria-expanded={false} onClick={() => setHidden(false)}>Show</button></H>
        <p className="mf-awr-src">{hideAll ? "Hidden on this device. Show opens it again." : "Hidden on this device. The red dot beside the fund's name still opens the alert."}</p>
      </section>
    );
    return (
      <section className="mf-awr flag" aria-labelledby="mf-awr-h" id="aum-watch">
        <H id="mf-awr-h" className="mf-awr-t"><span className="mf-aw-d" aria-hidden="true" />{aumTitle(f)}
          {code != null && <button type="button" className="mf-awr-hide" aria-expanded onClick={() => setHidden(true)}>Hide</button>}</H>
        <p className="mf-awr-lead">{f.text}</p>
        <FlagFigs f={f} />
        {row}
        {/* data-ct-panel: the chart's enlarge arrow stays in the chart's own corner, clear of the Hide button (task #652) */}
        <div data-ct-panel=""><AumChart w={w} /></div>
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
    const tag = <span className={"mf-awr-tag " + w.status}>{pending ? "Not judged yet" : "No unusual move"}</span>;
    const hide = hideAll && code != null;
    if (hide && hidden) return (
      <section className={"mf-awr mf-awr-hidden " + w.status} aria-labelledby="mf-awr-h" id="aum-watch">
        <H id="mf-awr-h" className="mf-awr-t mf-awr-h2">{hideAll ? null : <>AUM watch{" "}</>}{tag}
          <button type="button" className="mf-awr-hide" aria-expanded={false} onClick={() => setHidden(false)}>Show</button></H>
        <p className="mf-awr-src">Hidden on this device. Show opens it again.</p>
      </section>
    );
    return (
      <section className={"mf-awr " + w.status} aria-labelledby="mf-awr-h" id="aum-watch">
        <H id="mf-awr-h" className="mf-awr-t mf-awr-h2">{hideAll ? null : <>AUM watch{" "}</>}{tag}
          {hide && <button type="button" className="mf-awr-hide" aria-expanded onClick={() => setHidden(true)}>Hide</button>}</H>
        <p className="mf-awr-lead">{w.why}</p>
        {pending && left > 0 && <p className="mf-awr-src">Month-end figures loaded: {w.monthsLoaded} of {w.monthsNeeded}. A verdict shows once all {w.monthsNeeded} are in.</p>}
        {row}
        {hide ? <div data-ct-panel=""><AumChart w={w} /></div> : <AumChart w={w} />}{/* with Hide, the enlarge arrow stays in the chart's own corner (task #652) */}
        <p className="mf-awr-note">{CAVEAT}</p>
        <AumHow />
        {src}
      </section>
    );
  }
  return null;   // task #542 (M6): no box while there is nothing to show (e.g. the fund's AUM history is still being loaded from AMFI)
}

/** `code`: the scheme code, or (the ETF page) the ETF's ISIN, which /api/mf/{isin}/aum-watch answers for its scheme. */
export function AumWatchPanel({ code, hideAll = false }: { code: number | string; hideAll?: boolean }) {
  const q = useAumWatch(code);   // task #636: the same query (and cache) as the fund page's red dot and alert
  if (q.isPending) return null;
  // an ETF whose ISIN is not in the fund list (404) has no AUM history to show: no box, as for "none"
  if (q.error instanceof ApiError && q.error.status === 404) return null;
  if (q.isError || !q.data) return <section className="mf-awr none" aria-labelledby="mf-awr-h"><h2 id="mf-awr-h" className="mf-awr-h2">AUM watch</h2><p className="mf-awr-lead">The AUM watch could not be read right now; the fund's other figures are not affected.</p></section>;
  return <AumWatchView w={q.data} code={code} hideAll={hideAll} />;
}
