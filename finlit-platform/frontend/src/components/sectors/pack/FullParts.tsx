// Task #537 T (dev pack 47 v4.4): the parts the full tables of Sector Pulse and Sector Rotation are built from, in the pack's markup so the pack's stylesheet
// (styles/sectors-premium.css) draws them without new rules:
//  - H4  the last 6 months as 27 weekly squares (span.spx-strip), and weeks in the current state;
//  - J7  small bars beside a number: from zero for a return (span.spx-rb), out of a scale for stocks rising and the distance below the high (span.spx-fb);
//  - K8  a sortable header cell (th > button.spx-sort + span.spx-sa): the first press puts the best first, the second reverses it, the third goes back;
//  - G5  the sticky bar of a full table page, its pills being the table's views (.spx-fullbar);
//  - K4  the opened row's floating bar (.spx-xfloat): its name, Stocks | Sub-industries in step with the tabs below, and Close;
//  - L3  the industries of an opened sector (div.spx-indl), each opening that industry's row on the Industries full table;
//  - G4, J2, K3, K7  an opened group's stocks (table.spx-xtb) and its NSE sub-industries (div.spx-sb), behind Stocks | Sub-industries tabs.
// Every figure is the server's (the board, /api/sectors/{slug}, /api/taxonomy/companies); nothing is invented. Describes, never advises.
import { Fragment, useEffect, useLayoutEffect, useMemo, useRef, useState, type ReactNode } from "react";
import { Link } from "react-router";
import { useClassifications } from "../../../lib/taxonomy";
import type { RankedStock } from "../../../lib/sectors";
import type { SectorHistory, StateKey } from "../../../lib/sectorHistory";
import { WORD, dayMon } from "../../../lib/pulsePack";
import { tw } from "../../../lib/groupWords";
import { Tip } from "./Common";
import { BARS_MOVED, usePinnedHead } from "../../../lib/pinnedHead";
import { useStuckBand } from "../../../lib/stuckBand";
import { titleOf } from "../../../lib/companyLabel";
import { Ticker, signedPct } from "./Stock537";

// ------------------------------------------------------------------------------------------------ words and letters
/** The pack's one-letter state codes (spx-s-P … spx-s-N carry the six state colours). */
export const LETTER: Record<StateKey, "P" | "C" | "R" | "F" | "W" | "N"> = { crash: "P", bouncing: "C", rising: "R", losing: "F", sold_off: "W", no_signal: "N" };
/** A state's name in the calmer words of the pack (G7, #1213): "Below trend", "Bouncing back after a deep fall". */
export const stateWord = (k: StateKey): string => WORD[k];
/** "1-yr", "-week", "-month" with a non-breaking hyphen (L5), so a heading never breaks at it. */
export const nbh = (s: string) => s.replace(/(\d)-(yr|year|week|month)/g, "$1‑$2");

// ------------------------------------------------------------------------------------------------ H4: the last 6 months, one square a week
export type Week = { date: string; k: StateKey | null };
/** A group's state at each of the history's week ends (the last 27 Friday closes), oldest first. */
export function weeksOf(h: SectorHistory | undefined, slug: string): Week[] {
  const g = h?.groups.find((x) => x.slug === slug);
  if (!h || !g) return [];
  return (h.week_ends ?? []).map((i) => ({ date: h.dates[i], k: g.states[i] ?? null }));
}
/** How many weeks in a row, up to this week, the group has been in its current state. */
export function weeksIn(w: Week[]): number {
  const last = w[w.length - 1]?.k;
  if (!last) return 0;
  let n = 0;
  for (let i = w.length - 1; i >= 0 && w[i].k === last; i--) n++;
  return n;
}
export function Strip({ weeks, small }: { weeks: Week[]; small?: boolean }) {
  if (!weeks.length) return <span className="sp-nil">–</span>;
  const now = weeks[weeks.length - 1].k, n = weeksIn(weeks);
  return (
    <span className={"spx-strip" + (small ? " spx-strip-s" : "")} role="img" aria-label={now ? `Last 6 months, one square a week: ${stateWord(now)} for the last ${n} ${n === 1 ? "week" : "weeks"}` : "Last 6 months, one square a week"}>
      <span className="spx-strip-c">{weeks.map((w, i) => <i key={w.date + i} className={(w.k ? "spx-s-" + LETTER[w.k] : "") + (i === weeks.length - 1 ? " is-now" : "")} title={`${dayMon(w.date)}: ${w.k ? stateWord(w.k) : "no reading"}`} />)}</span>
      <small>{n ? `${n} wk` : ""}</small>
    </span>
  );
}
/** The one line over a table with the strip, and the six colours (H4). */
export function StripKey() {
  return (
    <div className="sp-ckey spx-ckey7">
      <span className="spx-strip-key"><b>Last 6 months</b>one square a week, coloured by its state that week; the outlined square is this week, the number is weeks in this state.</span>
      {(["crash", "bouncing", "rising", "losing", "sold_off", "no_signal"] as StateKey[]).map((k) => <span key={k} className="sp-keyi"><i aria-hidden="true" className={"sp-sw spx-s-" + LETTER[k]} />{stateWord(k)}</span>)}
    </div>
  );
}

// ------------------------------------------------------------------------------------------------ J7: small bars beside a number
/** A bar from zero: right and green for a rise, left and red for a fall, scaled to the column's largest move (`max`). */
export function Rb({ v, max }: { v: number | null | undefined; max: number }) {
  if (v == null || !Number.isFinite(v) || !max) return null;
  const w = Math.min(50, (Math.abs(v) / max) * 50).toFixed(1);
  return <span className="spx-rb" aria-hidden="true"><i className={v >= 0 ? "up" : "dn"} style={v >= 0 ? { left: "50%", width: `${w}%` } : { right: "50%", width: `${w}%` }} /></span>;
}
/** A 48 px bar out of a scale: stocks rising out of 100 (`rise`), or the distance below the high out of the column's largest (`below`). */
export function Fb({ v, max, kind }: { v: number | null | undefined; max: number; kind: "rise" | "below" }) {
  if (v == null || !Number.isFinite(v) || !max) return null;
  return <span className={"spx-fb is-" + kind} aria-hidden="true"><i style={{ width: `${Math.min(100, (Math.abs(v) / max) * 100).toFixed(1)}%` }} /></span>;
}
export const maxAbs = (vs: (number | null | undefined)[]) => Math.max(0, ...vs.map((v) => (v == null || !Number.isFinite(v) ? 0 : Math.abs(v))));

// ------------------------------------------------------------------------------------------------ K8: sorting
export type SortKind = "num" | "text" | "quarter" | "peer" | "size" | "std";
/** The best first, per kind: largest return or count (num, "desc"), A to Z, the top quarter, Leader, Large, Strong standout. */
export type SortCol<T> = { key: string; label: string; get: (r: T) => number | string | null | undefined; best: "asc" | "desc" };
export const QUARTER_ORDER = (t: string | null | undefined) => (!t ? null : /^top/i.test(t) ? 1 : /^2nd/i.test(t) ? 2 : /^3rd/i.test(t) ? 3 : /^bottom/i.test(t) ? 4 : null);
export const PEER_ORDER = (t: string | null | undefined) => (!t ? null : /leader/i.test(t) ? 1 : /in line/i.test(t) ? 2 : /laggard/i.test(t) ? 3 : null);
export const SIZE_ORDER = (t: string | null | undefined) => (!t ? null : /^large/i.test(t) ? 1 : /^mid/i.test(t) ? 2 : /^small/i.test(t) ? 3 : /^micro/i.test(t) ? 4 : null);
type SortState = { key: string; dir: 1 | -1 } | null;
/** Rows in a column's order; rows with no value go last either way, ties keep the table's own order. */
export function sortBy<T>(rows: T[], col: SortCol<T>, dir: 1 | -1): T[] {
  return rows.map((r, i) => ({ r, i, v: col.get(r) })).sort((a, b) => {
    const x = a.v, y = b.v;
    if (x == null || y == null || x === "" || y === "") return (x == null || x === "") && (y == null || y === "") ? a.i - b.i : x == null || x === "" ? 1 : -1;
    const d = typeof x === "string" ? x.localeCompare(String(y), "en-IN", { sensitivity: "base" }) : (x as number) - (y as number);
    return d * dir || a.i - b.i;
  }).map((x) => x.r);
}
/** A table's sort: `th(key)` draws the header cell; `rows` are the rows in the chosen order (the table's own order when none). */
export function useSort<T>(rows: T[], cols: SortCol<T>[]) {
  const [s, setS] = useState<SortState>(null);
  const col = s ? cols.find((c) => c.key === s.key) ?? null : null;
  const sorted = useMemo(() => (s && col ? sortBy(rows, col, s.dir) : rows), [rows, s, col]);
  const press = (c: SortCol<T>) => {
    const first: 1 | -1 = c.best === "asc" ? 1 : -1;
    setS((x) => (!x || x.key !== c.key ? { key: c.key, dir: first } : x.dir === first ? { key: c.key, dir: (-first) as 1 | -1 } : null));
  };
  const th = (key: string, o: { className?: string; tip?: ReactNode; small?: ReactNode } = {}) => {
    const c = cols.find((x) => x.key === key)!, on = s?.key === key;
    return (
      <th key={key} scope="col" aria-sort={on ? (s!.dir > 0 ? "ascending" : "descending") : "none"} className={[o.className, on ? "spx-sorted" : ""].filter(Boolean).join(" ") || undefined}>
        <button type="button" className="spx-sort" aria-label={`Sort by ${c.label}`} onClick={() => press(c)}>{nbh(c.label)}<span className="spx-sa" aria-hidden="true">{on ? (s!.dir > 0 ? "↑" : "↓") : "↕"}</span></button>
        {o.tip}{o.small && <small>{o.small}</small>}
      </th>
    );
  };
  /** on a phone, where a table reads as cards and its header is hidden, a select picks the same orders: "key:1", "key:-1" or "" (the table's own) */
  const pick = (v: string) => { const [k, d] = v.split(":"); setS(k && cols.some((c) => c.key === k) ? { key: k, dir: d === "1" ? 1 : -1 } : null); };
  return { rows: sorted, sorted: s != null, th, clear: () => setS(null), value: s ? `${s.key}:${s.dir}` : "", pick };
}

// ------------------------------------------------------------------------------------------------ G5: the bar of a full table page
export type FullView = { key: string; label: string; count?: number | null };
/** "On this page" for a full table: one pill per view; pressing one shows that view (the view tabs leave the section header; `spx-fullbar-on` on the page). */
export function FullBar({ views, cur, onPick, rot, target }: { views: FullView[]; cur: string; onPick: (k: string) => void; rot?: boolean; target?: string }) {
  const i = Math.max(0, views.findIndex((v) => v.key === cur));
  const ol = useRef<HTMLOListElement>(null), band = useRef<HTMLDivElement>(null);
  useStuckBand(band);   // task #625: once stuck under the site header, a solid band fills the gap above the bar and round the pill
  /** a press shows the view and brings the box's top into view under the bars, as the pack's bar does (a key press keeps the place) */
  const press = (k: string) => {
    onPick(k);
    const box = target ? document.getElementById(target) : null;
    if (box && typeof window.scrollTo === "function") { const y = Math.max(0, box.getBoundingClientRect().top + window.scrollY - 150); if (y < window.scrollY) window.scrollTo({ top: y, behavior: "smooth" }); }
  };
  const key = (e: React.KeyboardEvent) => {
    const j = e.key === "ArrowRight" ? Math.min(views.length - 1, i + 1) : e.key === "ArrowLeft" ? Math.max(0, i - 1) : e.key === "Home" ? 0 : e.key === "End" ? views.length - 1 : -1;
    if (j < 0) return;
    e.preventDefault(); onPick(views[j].key);
    requestAnimationFrame(() => ol.current?.querySelectorAll<HTMLElement>("button")[j]?.focus());
  };
  const list = (
    <ol ref={ol} className={rot ? "r49-steps" : undefined} onKeyDown={key}>{views.map((v, k) => { const on = v.key === cur; return (
      <li key={v.key} className={rot ? "r49-st-li" : undefined}>
        <button type="button" className={(rot ? "r49-st" : "sx-step") + (on ? " on" : "")} data-view={v.key} aria-current={on ? "step" : undefined} tabIndex={on ? 0 : -1} onClick={() => press(v.key)}>
          {rot ? <span className="r49-st-n" aria-hidden="true">{k + 1}</span> : <i aria-hidden="true">{k + 1}</i>}<span>{v.label}</span>{v.count != null && <small>{v.count}</small>}
        </button></li>); })}</ol>
  );
  return rot
    ? <div ref={band} className="r49-barslot spx-fullbar"><div className="r49-bar-w"><nav className="r49-bar" aria-label="Views on this page">{list}</nav></div></div>
    : <div ref={band} className="sx-stepbar spx-fullbar"><nav className="sx-stepnav" aria-label="Views on this page">{list}</nav></div>;
}

// ------------------------------------------------------------------------------------------------ K4: the opened row's floating bar
/** The bottom of the bars stuck at the top of the window (the site header, the steps bar). */
function topEdge(): number {
  let y = 0;
  const els = [...document.querySelectorAll<HTMLElement>("header.top, header, .ma-hub, .sx-stepbar, .r49-barslot")].filter((e) => { const p = getComputedStyle(e).position; return (p === "fixed" || p === "sticky") && e.getClientRects().length; })
    .map((e) => e.getBoundingClientRect()).sort((a, b) => a.top - b.top);
  for (const r of els) if (r.top <= y + 14 && r.bottom > y && r.bottom < 240) y = r.bottom;
  return y;
}
/** While an opened row fills the screen, a bar stays under the steps bar: the row's name, the tabs of the opened row (in step with them) and Close. */
export function XFloat({ row, name, tabs, tab, onTab, onClose }: { row: HTMLElement | null; name: string; tabs?: { key: string; label: ReactNode }[]; tab?: string; onTab?: (k: string) => void; onClose: () => void }) {
  const bar = useRef<HTMLDivElement>(null);
  const [pos, setPos] = useState<{ top: number; left: number; width: number } | null>(null);
  useLayoutEffect(() => {
    if (!row || typeof window === "undefined") { setPos(null); return; }
    let raf = 0;
    const upd = () => {
      raf = 0;
      const top = topEdge(), r = row.getBoundingClientRect();
      if (!(r.top < top - 8 && r.bottom > top + 160)) { setPos(null); return; }
      const box = (row.closest("table") ?? row).getBoundingClientRect();
      const left = Math.max(box.left, 8), width = Math.min(box.right, document.documentElement.clientWidth - 8) - left;   // on a phone the table scrolls sideways; the bar stays on screen
      setPos((p) => (p && p.top === top && p.left === left && p.width === width ? p : { top, left, width }));
    };
    const ask = () => { if (!raf) raf = requestAnimationFrame(upd); };
    upd();
    addEventListener("scroll", ask, { passive: true }); addEventListener("resize", ask);
    return () => { removeEventListener("scroll", ask); removeEventListener("resize", ask); if (raf) cancelAnimationFrame(raf); };
  }, [row]);
  useEffect(() => { window.dispatchEvent(new Event(BARS_MOVED)); }, [pos]);   // the pinned headers move under the bar, or back
  const back = () => { if (!row) return; const prev = (row.previousElementSibling as HTMLElement | null) ?? row; const y = prev.getBoundingClientRect().top + scrollY - topEdge() - 12; onClose(); requestAnimationFrame(() => scrollTo({ top: Math.max(0, y) })); };
  const toTab = (k: string) => { onTab?.(k); if (row) { const y = row.getBoundingClientRect().top + scrollY - topEdge() - 8; requestAnimationFrame(() => scrollTo({ top: Math.max(0, y) })); } };
  return (
    <div ref={bar} className="spx-xfloat" data-stuck="" hidden={!pos} style={pos ? { top: pos.top, left: pos.left, width: pos.width } : undefined} aria-hidden={!pos || undefined}>
      <span className="spx-xfloat-n" title={name}>{name}</span>
      {tabs && tabs.length > 1 && <span className="spx-xfloat-t">{tabs.map((t) => <button key={t.key} type="button" data-t={t.key} className={t.key === tab ? "on" : undefined} aria-pressed={t.key === tab} onClick={() => toTab(t.key)}>{t.label}</button>)}</span>}
      <button type="button" className="spx-xfloat-x" aria-label={`Close ${name}`} onClick={back}>Close<span aria-hidden="true"> ✕</span></button>
    </div>
  );
}

// ------------------------------------------------------------------------------------------------ L3: an opened sector's industries
/** An NSE industry of the sector with too few counted stocks for a reading of its own (the board's too_few_stocks): named under the list, so its count adds up
 *  with the sector's "N industries" and nothing is left out without a reason. */
export type Few = { name: string; stocks: number };
export function fewIn(board: { too_few_stocks?: { name: string; kind: string; stocks_counted: number }[] } | null | undefined, nse: (string | null | undefined)[] | null | undefined): Few[] {
  const k = (v: string) => v.trim().toLowerCase(), mine = new Set((nse ?? []).filter((v): v is string => !!v).map(k));
  return (board?.too_few_stocks ?? []).filter((g) => g.kind !== "sector" && mine.has(k(g.name))).map((g) => ({ name: g.name, stocks: g.stocks_counted }));
}
export function FewInds({ few }: { few?: Few[] }) {
  if (!few?.length) return null;
  return <p className="spx-indl-few">{few.length === 1 ? "Not read on its own" : `${few.length} more, not read on their own`}: {few.map((f, i) => <span key={f.name}>{i ? "; " : ""}<b>{f.name}</b>, {f.stocks} counted {f.stocks === 1 ? "stock" : "stocks"}</span>)}. Too few for a reading.</p>;
}
export type IndItem = { slug: string; name: string; stocks: number; rank?: number | null; chip: ReactNode };
/** "4 industries in Financial Services": each industry with its stocks and its state (Pulse) or box and rank (Rotation); each opens its row on the Industries full table. */
export function IndList({ sector, items, rot, to, few }: { sector: string; items: IndItem[]; rot?: boolean; to: (slug: string) => string; few?: Few[] }) {
  if (items.length < 2) return null;
  return (
    <div className="spx-indl">
      <p className="spx-indl-k">{items.length} industries in {sector}<small>{rot ? "each industry's box on the Industries ranking" : "each industry's own state this week"} · Select one to open it in the Industries table</small></p>
      <ul>{items.map((x) => <li key={x.slug}><Link to={to(x.slug)} data-ind={x.slug}><b>{x.name}</b><small>{x.stocks} stocks{x.rank != null ? ` · Rank ${x.rank}` : ""}</small></Link>{x.chip}</li>)}</ul>
      <FewInds few={few} />
    </div>
  );
}

// ------------------------------------------------------------------------------------------------ stocks: one cell, one rule (K1, G3: Stock537.tsx)
export { Ticker, signedPct };
const Mv = ({ s, cls = "spx-mvr" }: { s: RankedStock | undefined; cls?: string }) => s
  ? <Ticker s={s} logo={false} cls={cls}><b>{titleOf(s)}</b><em className={(s.return_6m_pct ?? 0) >= 0 ? "up" : "dn"}>{signedPct(s.return_6m_pct)}</em></Ticker>
  : <>–</>;
const PEER_CODE = (p: string | null | undefined) => (!p ? "na" : /leader/i.test(p) ? "Le" : /laggard/i.test(p) ? "La" : "In");

// ------------------------------------------------------------------------------------------------ G4, J2, K8: an opened group's stocks
export type SizeOf = (sym: string) => string | null;
/** The opened row's stock list: the top 10 and the bottom 5 (all of them up to 15), every column sortable; a column with no values is not drawn. */
export function StockList({ stocks, size, lockedPeer }: { stocks: RankedStock[]; size: SizeOf; lockedPeer?: boolean }) {
  const base = useMemo(() => (stocks.length > 15 ? [...stocks.slice(0, 10), ...stocks.slice(-5)] : stocks), [stocks]);
  const max = maxAbs(base.map((s) => s.return_6m_pct));
  const sizes = useMemo(() => new Map(base.map((s) => [s.symbol, size(s.symbol)])), [base, size]);
  const hasSize = [...sizes.values()].some((v) => v && v !== "–");
  const cols: SortCol<RankedStock>[] = [
    { key: "rank", label: "Rank", get: (s) => s.rank_6m ?? null, best: "asc" },
    { key: "stock", label: "Stock", get: (s) => s.symbol, best: "asc" },
    { key: "size", label: "Size", get: (s) => SIZE_ORDER(sizes.get(s.symbol)), best: "asc" },
    { key: "r6", label: "6 months", get: (s) => s.return_6m_pct, best: "desc" },
    { key: "q", label: tw("In its industry"), get: (s) => QUARTER_ORDER(s.quarter_name), best: "asc" },
    { key: "peer", label: "Vs peers", get: (s) => PEER_ORDER(s.peer_label), best: "asc" },
    { key: "std", label: "Standout", get: (s) => (s.leader_flag ? (s.leader_flag.tier_code === 2 || /full/i.test(s.leader_flag.tier) ? 1 : 2) : null), best: "asc" },
  ];
  const so = useSort(base, cols);
  const mid = stocks.length > 15 && !so.sorted;
  const n = (cols.length - (hasSize ? 0 : 1));
  const row = (s: RankedStock, i: number) => (
    <tr key={s.symbol}><td>{s.rank_6m ?? i + 1}</td><td><Ticker s={s} /></td>
      {hasSize && <td>{sizes.get(s.symbol) ?? "–"}</td>}
      <td className={"r spx-rbc " + ((s.return_6m_pct ?? 0) >= 0 ? "sp-good" : "sp-red")}>{signedPct(s.return_6m_pct)}<Rb v={s.return_6m_pct} max={max} /></td>
      <td>{s.quarter_name ? <span className={"sp-q sp-q" + (s.quarter ?? 0)}>{s.quarter_name}</span> : "–"}</td>
      <td>{s.peer_label ? <span className={"sp-q sp-peer-" + s.peer_label.toLowerCase().replace(/\s+/g, "")}>{s.peer_label}</span> : lockedPeer ? <span className="sp-nil" title="Part of the Gold plan">Gold</span> : "–"}</td>
      <td>{s.leader_flag ? <span className="sp-q sp-standout">Standout</span> : ""}</td></tr>
  );
  return (
    <div className="sp-stocks"><table className="sp-tb spx-xtb spx-sortable">
      <thead><tr>
        {so.th("rank", { tip: <Tip label="About “Rank”" text={tw("Its place among the industry's counted stocks by 6-month return, 1 the highest.")} /> })}
        {so.th("stock")}
        {hasSize && so.th("size", { tip: <Tip label="About “Size”" text="FinLit's size scale: Large above ₹75,000 Cr, Mid ₹25,000–75,000 Cr, Small ₹10,000–25,000 Cr, Micro below ₹10,000 Cr." /> })}
        {so.th("r6", { className: "r", tip: <Tip label="About “6 months”" text="The share price change over the last 6 months." /> })}
        {so.th("q", { tip: <Tip label={`About “${tw("In its industry")}”`} text={tw("Where the stock's 6-month return falls among the industry's counted stocks. Top quarter: the strongest 25%. Bottom quarter: the weakest 25%.")} /> })}
        {so.th("peer", { tip: <Tip label="About “Vs peers”" text="Leader, In line, Laggard. Each share's price over the last 12 months is compared with similar companies and with its sector index. Leader: among the strongest of its group and ahead of the index. Laggard: among the weakest and behind it. It describes the past, not the future. A dash means the stock is not in a FinLit peer group." /> })}
        {so.th("std", { tip: <Tip label="About “Standout”" text={tw("At a new 1-year high while its industry is still well below its own high.")} /> })}
      </tr></thead>
      <tbody>{mid
        ? <>{so.rows.slice(0, 10).map(row)}<tr className="sp-mid-row"><td colSpan={n}>… {stocks.length - 15} {tw("more in the middle: open the industry page to see all")} {stocks.length} …</td></tr>{so.rows.slice(10).map((s, i) => row(s, i + stocks.length - 5))}</>
        : so.rows.map(row)}</tbody>
    </table></div>
  );
}

// ------------------------------------------------------------------------------------------------ K3, K7: sub-industries
const NO_TABLE = { current: null };
export type Sub = { name: string; stocks: RankedStock[]; median: number | null; top: number; best?: RankedStock; weak?: RankedStock };
export type SubReading = { all: number; named: number; withReading: Sub[]; small: Sub[]; none: RankedStock[]; median: number | null; one: Sub | null };
export const median = (vs: (number | null | undefined)[]): number | null => {
  const a = vs.filter((v): v is number => v != null && Number.isFinite(v)).sort((x, y) => x - y);
  if (!a.length) return null;
  const m = Math.floor(a.length / 2);
  return a.length % 2 ? a[m] : (a[m - 1] + a[m]) / 2;
};
/** The group's counted stocks by NSE basic industry: those with 5 or more stocks get a reading (strongest middle stock first), the rest sit together,
 *  and the unclassified are named. One sub-industry with 85% or more of the classified stocks, and no second with a reading, is the whole group (`one`). */
export function subReading(stocks: RankedStock[], basic: (sym: string) => string | null | undefined): SubReading {
  const by = new Map<string, RankedStock[]>(), none: RankedStock[] = [];
  for (const s of stocks) { const b = basic(s.symbol); if (!b) none.push(s); else (by.get(b) ?? by.set(b, []).get(b)!).push(s); }
  const subs: Sub[] = [...by.entries()].map(([name, ss]) => {
    const withR = ss.filter((s) => s.return_6m_pct != null).sort((a, b) => (b.return_6m_pct as number) - (a.return_6m_pct as number));
    return { name, stocks: [...ss].sort((a, b) => (b.return_6m_pct ?? -1e9) - (a.return_6m_pct ?? -1e9)), median: median(ss.map((s) => s.return_6m_pct)), top: ss.filter((s) => s.quarter === 1).length, best: withR[0], weak: withR.length > 1 ? withR[withR.length - 1] : undefined };
  });
  const withReading = subs.filter((s) => s.stocks.length >= 5).sort((a, b) => (b.median ?? -1e9) - (a.median ?? -1e9) || a.name.localeCompare(b.name));
  const small = subs.filter((s) => s.stocks.length < 5).sort((a, b) => b.stocks.length - a.stocks.length || a.name.localeCompare(b.name));
  const named = stocks.length - none.length, biggest = [...subs].sort((a, b) => b.stocks.length - a.stocks.length)[0];
  const one = biggest && named > 0 && biggest.stocks.length / named >= 0.85 && withReading.filter((s) => s !== biggest).length === 0 ? biggest : null;
  return { all: subs.length, named, withReading, small, none, median: median(stocks.map((s) => s.return_6m_pct)), one };
}
/** NSE's basic industry of each stock (GET /api/taxonomy/companies, cached); undefined while loading. */
export function useBasicIndustry(stocks: RankedStock[] | null | undefined) {
  const q = useClassifications((stocks ?? []).map((s) => s.symbol));
  const data = q.data;
  return useMemo(() => (data ? (sym: string) => data[sym.toUpperCase()]?.basic_industry ?? null : undefined), [data]);
}
const qWord = (q: number) => (q === 1 ? "Top quarter" : q === 2 ? "2nd quarter" : q === 3 ? "3rd quarter" : "Bottom quarter");
/** A sub-industry opened: one line, where its stocks sit among the group's quarters, then a short table (10 rows, then Show all). */
function SubStocks({ sub, size }: { sub: Sub; size: SizeOf }) {
  const [all, setAll] = useState(false);
  const max = maxAbs(sub.stocks.map((s) => s.return_6m_pct));
  const q = [1, 2, 3, 4].map((k) => sub.stocks.filter((s) => s.quarter === k).length), le = sub.stocks.filter((s) => PEER_CODE(s.peer_label) === "Le").length, la = sub.stocks.filter((s) => PEER_CODE(s.peer_label) === "La").length;
  const cols: SortCol<RankedStock>[] = [
    { key: "n", label: "#", get: (s) => sub.stocks.indexOf(s) + 1, best: "asc" },
    { key: "stock", label: "Stock", get: (s) => s.symbol, best: "asc" },
    { key: "r6", label: "6 months", get: (s) => s.return_6m_pct, best: "desc" },
    { key: "q", label: tw("In its industry"), get: (s) => QUARTER_ORDER(s.quarter_name ?? (s.quarter ? qWord(s.quarter) : null)), best: "asc" },
    { key: "peer", label: "Against its peers", get: (s) => PEER_ORDER(s.peer_label), best: "asc" },
    { key: "size", label: "Size", get: (s) => SIZE_ORDER(size(s.symbol)), best: "asc" },
  ];
  const so = useSort(sub.stocks, cols);
  const md = sub.median;
  return (
    <div className="spx-sbm">
      <div className="spx-sbm-sum"><span><b>{sub.stocks.length} stocks</b>{md != null && <>, middle stock <b className={md >= 0 ? "up" : "dn"}>{signedPct(md)}</b> over 6 months</>}</span>
        <span className="spx-sbm-q" title={tw("Where its stocks sit among all the industry's stocks")}><em>{tw("In the industry's")}</em>{q.map((n, i) => n > 0 && <i key={i} className={"q" + (i + 1)} style={{ flex: `${n} 1 0` }} title={`${qWord(i + 1)}: ${n}`}>{n}</i>)}<em>top → bottom quarter</em></span>
        <span>{le} {le === 1 ? "Leader" : "Leaders"} · {la} {la === 1 ? "Laggard" : "Laggards"}</span></div>
      <table className="spx-sbm-t spx-sortable">
        <thead><tr>{so.th("n")}{so.th("stock")}{so.th("r6")}{so.th("q")}{so.th("peer")}{so.th("size")}</tr></thead>
        <tbody>{so.rows.map((s, i) => (
          <tr key={s.symbol} className={i >= 10 ? "spx-sbm-more-r" : undefined} hidden={i >= 10 && !all}><td>{sub.stocks.indexOf(s) + 1}</td><td><Ticker s={s} logo={false} cls="spx-mvr spx-mvr-s" /></td>
            <td><span className="spx-sbm-v"><b className={(s.return_6m_pct ?? 0) >= 0 ? "up" : "dn"}>{signedPct(s.return_6m_pct)}</b><Rb v={s.return_6m_pct} max={max} /></span></td>
            <td>{s.quarter_name ?? (s.quarter ? qWord(s.quarter) : "–")}</td><td>{s.peer_label ? <span className={"spx-peer spx-peer-" + PEER_CODE(s.peer_label)}>{s.peer_label}</span> : "–"}</td><td>{size(s.symbol) ?? "–"}</td></tr>))}</tbody>
      </table>
      {sub.stocks.length > 10 && <button type="button" className="spx-sbm-more" aria-expanded={all} onClick={() => setAll(!all)}>{all ? "Show the first 10 ▴" : `Show all ${sub.stocks.length} ▾`}</button>}
    </div>
  );
}
/** The sub-industry panel (K3): four figures, one row per sub-industry with a reading (each opens to its stocks), the smaller ones together, the unclassified on one line. */
export function SubPanel({ id, name, sr, size, pin }: { id: string; name: string; sr: SubReading; size: SizeOf; pin?: boolean }) {
  const [open, setOpen] = useState<Set<string>>(new Set());
  const tbl = useRef<HTMLTableElement>(null);
  const flip = (k: string) => setOpen((o) => { const n = new Set(o); if (n.has(k)) n.delete(k); else n.add(k); return n; });
  const max = maxAbs([...sr.withReading.map((s) => s.median), sr.median]);
  const strong = sr.withReading[0], weak = sr.withReading.length > 1 ? sr.withReading[sr.withReading.length - 1] : undefined;
  const pos = (v: number) => (50 + (max ? (v / max) * 50 : 0)).toFixed(1);
  const cols: SortCol<Sub>[] = [
    { key: "name", label: "Sub-industry", get: (s) => s.name, best: "asc" },
    { key: "n", label: "Stocks", get: (s) => s.stocks.length, best: "desc" },
    { key: "md", label: "Middle stock, 6 months", get: (s) => s.median, best: "desc" },
    { key: "top", label: tw("In the industry's top quarter"), get: (s) => s.top / Math.max(1, s.stocks.length), best: "desc" },
    { key: "best", label: "Best, 6 months", get: (s) => s.best?.return_6m_pct ?? null, best: "desc" },
    { key: "weak", label: "Weakest, 6 months", get: (s) => s.weak?.return_6m_pct ?? null, best: "desc" },
  ];
  const so = useSort(sr.withReading, cols);
  usePinnedHead(pin ? tbl : NO_TABLE, [so.rows, open]);                    // K7: outside a full table (Inside a sector) the panel pins its own header
  const smallN = sr.small.reduce((t, s) => t + s.stocks.length, 0);
  const pill = (s: RankedStock) => <Ticker key={s.symbol} s={s} logo={false} cls={"spx-sp spx-sp-" + PEER_CODE(s.peer_label)}><b>{titleOf(s)}</b>{s.return_6m_pct != null && <em className={s.return_6m_pct >= 0 ? "up" : "dn"}>{signedPct(s.return_6m_pct)}</em>}</Ticker>;
  return (
    <div className="spx-sb">
      <div className="spx-sb-kpi">
        <div><b>{sr.all}</b><span>NSE sub-industries</span></div>
        <div><b>{sr.withReading.length}</b><span>with 5 or more stocks, enough for a reading</span></div>
        <div><b className={(sr.median ?? 0) >= 0 ? "up" : "dn"}>{signedPct(sr.median)}</b><span>middle stock of {name}, 6 months</span></div>
        <div>{strong ? <><b className="spx-sb-k-n">{strong.name}</b><span>strongest: middle stock {signedPct(strong.median)}{weak ? <>; weakest {weak.name} {signedPct(weak.median)}</> : null}</span></> : <><b className="spx-sb-k-n">–</b><span>no sub-industry has 5 or more stocks yet</span></>}</div>
      </div>
      {(sr.withReading.length > 0 || sr.small.length > 0) && <table ref={tbl} className="spx-sb-t spx-sortable">
        <thead><tr>
          {so.th("name", { small: "select one to see its stocks" })}{so.th("n")}{so.th("md", { small: sr.median != null ? tw(`the line: the whole industry, ${signedPct(sr.median)}`) : undefined })}{so.th("top")}{so.th("best")}{so.th("weak")}
        </tr></thead>
        <tbody>
          {so.rows.map((s) => { const k = `${id}-${sr.withReading.indexOf(s)}`, on = open.has(k), m = s.median ?? 0; return (
            <Fragment key={s.name}>
              <tr className="spx-sb-r"><th scope="row"><button type="button" className="spx-sb-b" aria-expanded={on} aria-controls={k} onClick={() => flip(k)}><i aria-hidden="true" />{s.name}</button></th>
                <td>{s.stocks.length}</td>
                <td><span className="spx-sb-m"><span className="spx-sb-bar" aria-hidden="true"><i className={m >= 0 ? "up" : "dn"} style={m >= 0 ? { left: "50%", width: `${(+pos(m) - 50).toFixed(1)}%` } : { right: "50%", width: `${(50 - +pos(m)).toFixed(1)}%` }} />{sr.median != null && <s style={{ left: `${pos(sr.median)}%` }} />}</span><b className={m >= 0 ? "up" : "dn"}>{signedPct(s.median)}</b></span></td>
                <td><span className="spx-sb-q"><b>{s.top}</b> of {s.stocks.length}</span></td>
                <td className="spx-sb-bw"><Mv s={s.best} /></td><td className="spx-sb-bw"><Mv s={s.weak} /></td></tr>
              <tr className="spx-sb-x" id={k} hidden={!on}><td colSpan={6}>{on && <SubStocks sub={s} size={size} />}</td></tr>
            </Fragment>); })}
          {sr.small.length > 0 && <>
            <tr className="spx-sb-r spx-sb-sm"><th scope="row" colSpan={6}><button type="button" className="spx-sb-b" aria-expanded={open.has(id + "-small")} aria-controls={id + "-small"} onClick={() => flip(id + "-small")}><i aria-hidden="true" />{sr.small.length} smaller sub-industr{sr.small.length === 1 ? "y" : "ies"}<small>{smallN} {smallN === 1 ? "stock" : "stocks"}, {sr.small.length === 1 ? "fewer than 5" : "fewer than 5 each"}: too few for a reading</small></button></th></tr>
            <tr className="spx-sb-x" id={id + "-small"} hidden={!open.has(id + "-small")}><td colSpan={6}><dl className="spx-sb-small">{sr.small.map((s) => <div key={s.name}><dt>{s.name} <small>{s.stocks.length}</small></dt><dd>{s.stocks.map(pill)}</dd></div>)}</dl></td></tr>
          </>}
        </tbody>
      </table>}
      {sr.none.length > 0 && <p className="spx-sb-nc"><span>No NSE sub-industry yet</span>{sr.none.map(pill)}</p>}
    </div>
  );
}
/** "Sub-industry: Civil Construction · 39 of 41 counted stocks: the industry's reading is this sub-industry's reading" (one sub-industry is the whole group, K3),
 *  then "2 not classified yet" with their tickers on hover, and any stocks in a smaller sub-industry with its name. */
export function OneSub({ sr, total }: { sr: SubReading; total: number }) {
  if (!sr.one) return null;
  const nc = sr.none.length, others = sr.small.filter((x) => x !== sr.one), on = others.reduce((t, x) => t + x.stocks.length, 0);
  return (
    <p className="spx-onesub"><span className="spx-onesub-k">Sub-industry</span><b>{sr.one.name}</b><span>{sr.one.stocks.length} of {total} counted stocks: {tw("the industry's reading")} is this sub-industry's reading</span>
      {on > 0 && <span className="spx-onesub-nc" title={others.map((x) => `${x.name}: ${x.stocks.map((y) => y.symbol).join(", ")}`).join("; ")}>{on} in {others.length === 1 ? others[0].name : `${others.length} other sub-industries`}</span>}
      {nc > 0 && <span className="spx-onesub-nc" title={sr.none.map((x) => x.symbol).join(", ")}>{nc} not classified yet</span>}</p>
  );
}

// ------------------------------------------------------------------------------------------------ J2: Stocks | Sub-industries
export type XTab = "stocks" | "sub";
/** The two tabs of an opened row; arrow keys switch them. */
export function XTabs({ id, tab, onTab, stocks, subs, label, first = "Stocks" }: { id: string; tab: XTab; onTab: (t: XTab) => void; stocks: number | null; subs: number; label: string; first?: string }) {
  const keys: XTab[] = ["stocks", "sub"];
  const key = (e: React.KeyboardEvent) => {
    if (e.key !== "ArrowRight" && e.key !== "ArrowLeft") return;
    e.preventDefault(); const n = tab === "stocks" ? "sub" : "stocks"; onTab(n);
    requestAnimationFrame(() => document.getElementById(`${id}-t-${n}`)?.focus());
  };
  return (
    <div className="spx-xtabs" role="tablist" aria-label={label} onKeyDown={key}>
      {keys.map((k) => <button key={k} id={`${id}-t-${k}`} type="button" role="tab" data-t={k} aria-selected={tab === k} aria-controls={`${id}-p-${k}`} tabIndex={tab === k ? 0 : -1} className={tab === k ? "on" : undefined} onClick={() => onTab(k)}>
        {k === "stocks" ? first : "Sub-industries"}{(k === "stocks" ? stocks : subs) != null && <> <small>{k === "stocks" ? stocks : subs}</small></>}</button>)}
    </div>
  );
}

/** Scrolls an element into view once, after the first paint (an industry opened from a link). */
export function useScrollTo(el: HTMLElement | null, on: boolean) {
  const done = useRef(false);
  useEffect(() => {
    if (!on || !el || done.current) return;
    done.current = true;
    requestAnimationFrame(() => el.scrollIntoView?.({ block: "start" }));
  }, [el, on]);
}
