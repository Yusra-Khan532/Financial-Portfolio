// Task #616 (pack 11): Index heatmap (#fd-heat). README: Index picker (14 indices), Sort (biggest gain first…), Grid · List. Grid: every stock the same
// size, coloured by the day's move, dot on stocks you hold, BSE codes shown as names. Compact and phone: top 10 and bottom 10 with "Show all 50". List:
// two columns, 16 rows then "Show all 50 stocks". Footer: up/down count, weighted move, legend. qa: index and sort pickers; Grid/List; folds on phone and
// Compact; holdings dot.
// The stocks and moves are the screener universe's (the same rows as the rest of the dashboard); an index's members are NSE's published list
// (/api/markets/members), with the site's fallback when a list is not loaded (heatmapLogic.resolve), said under the tiles. The tiles reuse the site's
// heatmap tile (.hmx-grid / .hmx-t: white text, dark text on a tile whose move cannot be read). Describes the day's moves; never advice.
import { useEffect, useMemo, useRef, useState, type ReactNode } from "react";
import { Link } from "react-router";
import { Icon } from "../../../lib/icons";
import { useMembers } from "../../../lib/markets";
import { usePortfolio } from "../../../lib/portfolio";
import type { Row } from "../../../lib/screener";
import { MINUS } from "../../../lib/format";
import { shortLabel, coTitle } from "../../../lib/companyLabel";
import { useIsPhone } from "../parts";
import { MOVE_COLOURS, PREF_KEY, byId, moveColour, priceDay, readPrefs, resolve, type Cell, type HPrefs, type HSort } from "../heatmapLogic";
import { MINE, MORE, PACK14, SORTS, barPx, fold, foot, idxLabel, listPairs, mineCells, pc, sortFor } from "../../../lib/fdHeat";
import { Waiting, RetryButton } from "../../LoadState";   // task #660 (SW-28): a wait says when it is slow; a failure offers Retry

type View = "grid" | "list";
type P = { idx: string; sort: HSort; view: View };
/** The choice of index, sort and view is the site heatmap's own (this browser, key "fl-hm"); its Map view opens here as Grid. */
function usePrefs(): [P, (x: Partial<P>) => void] {
  const [p, setP] = useState<P>(() => { let r: HPrefs; try { r = readPrefs(localStorage.getItem(PREF_KEY)); } catch { r = readPrefs(null); } let idx = r.idx;
    try { const raw = JSON.parse(localStorage.getItem(PREF_KEY) || "{}"); if (raw?.idx === MINE) idx = MINE; } catch { /* the default */ }
    return { idx, sort: r.sort, view: r.view === "list" ? "list" : "grid" }; });
  const set = (x: Partial<P>) => setP((o) => { const n = { ...o, ...x }; try { localStorage.setItem(PREF_KEY, JSON.stringify(n)); } catch { /* this visit only */ } return n; });
  return [p, set];
}

/** The line under the title: "Every stock the same size; colour is the day's move · Nifty 50 · 50 stocks". */
export function heatNote(label: string, n: number | null): string {
  return `Every stock the same size; colour is the day's move · ${label}${n != null ? ` · ${n} ${n === 1 ? "stock" : "stocks"}` : ""}`;
}

/** The tools: Index and Sort pickers, the Grid · List switch and the ⋯ menu. */
export function HeatTools({ s, menu }: { s: HeatState; menu: ReactNode }) {
  const [m, setM] = useState(false), box = useRef<HTMLDivElement>(null);
  useEffect(() => { if (!m) return; const f = (e: MouseEvent) => { if (!box.current?.contains(e.target as Node)) setM(false); }; const k = (e: KeyboardEvent) => { if (e.key === "Escape") setM(false); };
    document.addEventListener("mousedown", f); document.addEventListener("keydown", k); return () => { document.removeEventListener("mousedown", f); document.removeEventListener("keydown", k); }; }, [m]);
  const { p, set, hasMine } = s;
  return (
    <div className="fd-m-tools fd-w-tools fd-ht-tools">
      <label className="fd-ht-sel"><small>Index</small>
        <select value={p.idx} onChange={(e) => set({ idx: e.target.value })} aria-label="Index">
          {hasMine && <option value={MINE}>My shares</option>}
          <optgroup label="Indices">{PACK14.map((id) => <option key={id} value={id}>{byId(id).label}</option>)}</optgroup>
          <optgroup label="More indices">{MORE.map((x) => <option key={x.id} value={x.id}>{x.label}</option>)}</optgroup>
        </select><Icon name="chevronDown" size={14} /></label>
      <label className="fd-ht-sel"><small>Sort</small>
        <select value={p.sort} onChange={(e) => set({ sort: e.target.value as HSort })} aria-label="Sort tiles">
          {SORTS.map(([v, l]) => <option key={v} value={v}>{l}</option>)}
        </select><Icon name="chevronDown" size={14} /></label>
      <div className="fd-seg fd-ht-seg" role="group" aria-label="View">
        {(["grid", "list"] as const).map((v) => <button key={v} type="button" aria-pressed={p.view === v} onClick={() => set({ view: v })}>{v === "grid" ? "Grid" : "List"}</button>)}
      </div>
      <div className="fd-m-more" ref={box}>
        <button type="button" className="fd-ib" aria-label="More for Index heatmap" aria-haspopup="menu" aria-expanded={m} onClick={() => setM(!m)}><Icon name="more" size={16} /></button>
        {m && <div className="fd-menu fd-m-menu" role="menu" onClick={() => setM(false)}>{menu}</div>}
      </div>
    </div>
  );
}

export type HeatState = { p: P; set: (x: Partial<P>) => void; hasMine: boolean; cells: Cell[]; basis: "list" | "cap" | "sector" | "none" | "mine"; label: string; held: Set<string> };
/** One state for the tools, the note and the body (the Dashboard calls it once). */
export function useHeat(rows: readonly Row[]): HeatState {
  const members = useMembers().data?.indices, [p, set] = usePrefs();
  const holdings = usePortfolio().holdings;
  const heldList = useMemo(() => holdings.filter((h) => h.owned !== false).map((h) => h.symbol.toUpperCase()), [holdings]);
  const held = useMemo(() => new Set(heldList), [heldList]), hasMine = heldList.length > 0;
  const idx = p.idx === MINE && !hasMine ? "n50" : p.idx;
  const res = useMemo(() => (idx === MINE ? { cells: mineCells(heldList, rows), basis: "mine" as const } : resolve(byId(idx), rows, members)), [idx, heldList, rows, members]);
  const cells = useMemo(() => sortFor(res.cells, p.sort, tileName), [res, p.sort]);
  return { p: { ...p, idx }, set, hasMine, cells, basis: res.basis, label: idxLabel(idx), held };
}

const tileName = (c: Cell) => shortLabel(c, 14);
const tipText = (c: Cell, day: string | null, held: boolean) =>
  `${shortLabel(c, 40)}${c.name && c.name !== c.symbol ? ` (${c.name})` : ""}: ${c.move == null ? "move not readable" : pc(c.move)}${day ? ` at the ${day}` : ""}${held ? " · you hold it" : ""} · open the company report`;

function Tile({ c, held, day }: { c: Cell; held: boolean; day: string | null }) {
  return (
    <Link role="listitem" to={`/stocks/${encodeURIComponent(c.symbol)}`} className={"hmx-t fd-ht-tile" + (c.move == null ? " nm" : "")} style={{ background: moveColour(c.move) }}
      title={tipText(c, day, held)} aria-label={`${shortLabel(c, 40)} ${c.move == null ? "move not readable" : pc(c.move)}${held ? ", you hold it" : ""}`}>
      <span className="fd-ht-hd"><b title={coTitle(c)}>{shortLabel(c, 14)}</b>{held && <i className="fd-ht-dot" aria-hidden="true">●</i>}</span><em>{c.move == null ? MINUS : pc(c.move)}</em>
    </Link>
  );
}

export function HeatBody({ s, loading, failed = false, asOf, compact }: { s: HeatState; loading: boolean; failed?: boolean; asOf: string | null; compact: boolean }) {
  const phone = useIsPhone(), [all, setAll] = useState(false), [listAll, setListAll] = useState(false);
  const { p, cells, held, basis, label } = s, day = priceDay(asOf), mine = p.idx === MINE;
  useEffect(() => { setAll(false); setListAll(false); }, [p.idx, p.view]);
  if (loading) return <Waiting className="fd-wnone">Loading today's moves…</Waiting>;
  if (failed) return <p className="fd-wnone">Today's prices could not be loaded. <RetryButton /></p>;
  if (!cells.length) return <p className="fd-wnone">{basis === "none" ? `NSE's published list of the ${label} stocks has not been loaded yet; it is fetched with the nightly index refresh. Every other index here is ready.` : "No traded stocks for this group today."}</p>;
  const folds = (compact || phone) && cells.length > 20, f = fold(cells, folds && !all), lp = listPairs(cells, listAll ? null : 16), ft = foot(cells, mine);
  const isHeld = (c: Cell) => !mine && held.has(c.symbol);
  const why = basis === "cap" ? "NSE's Nifty 50 list is not loaded yet, so this shows the 50 largest listed companies by market value (not the official index)."
    : basis === "sector" ? `NSE's ${label} list is not loaded yet, so companies are grouped by FinLit's sector classification (not the official index).` : "";
  return (
    <div className="fd-ht">
      {p.view === "grid" ? <div className="hmx">
        <div className={"hmx-grid fd-ht-grid" + (cells.length <= 15 ? " fd-ht-few" : "")} role="list" aria-label={`${label} stocks by the day's move`} id="fd-ht-tiles">
          {f.head.map((c) => <Tile key={c.symbol} c={c} held={isHeld(c)} day={day} />)}
          {f.gap > 0 && <div className="fd-ht-gap" role="listitem">… {f.gap} more in between · <button type="button" className="fd-lk" aria-controls="fd-ht-tiles" aria-expanded={false} onClick={() => setAll(true)}>Show all {cells.length}</button></div>}
          {f.tail.map((c) => <Tile key={c.symbol} c={c} held={isHeld(c)} day={day} />)}
        </div>
        {folds && all && <div className="fd-ht-fewer"><button type="button" className="fd-lk" aria-controls="fd-ht-tiles" aria-expanded={true} onClick={() => setAll(false)}>Show fewer</button></div>}
      </div> : <>
        <table className="fd-ht-t" id="fd-ht-list">
          <caption className="sr-only">{label}: each stock's move today, in two columns, {SORTS.find(([v]) => v === p.sort)?.[1].toLowerCase()}</caption>
          <thead><tr><th scope="col">Stock</th><th scope="col">Move</th><th scope="col"><span className="sr-only">Size of the move</span></th><th scope="col">Stock</th><th scope="col">Move</th><th scope="col"><span className="sr-only">Size of the move</span></th></tr></thead>
          <tbody>{lp.pairs.map(([a, b]) => <tr key={a.symbol}>{[a, b].map((c, i) => c ? <ListCells key={c.symbol} c={c} held={isHeld(c)} /> : <td key={"e" + i} colSpan={3} />)}</tr>)}</tbody>
        </table>
        {(lp.more > 0 || listAll) && cells.length > 16 && <button type="button" className="fd-more" aria-controls="fd-ht-list" aria-expanded={listAll} onClick={() => setListAll(!listAll)}>{listAll ? "Show fewer ▴" : `Show all ${cells.length} stocks ▾`}</button>}
      </>}
      <div className="fd-ht-ft">
        <span><b className="fd-up">{ft.up} up</b> · <b className="fd-dn">{ft.down} down</b>{ft.flat ? ` · ${ft.flat} unchanged` : ""}{ft.none ? ` · ${ft.none} not readable` : ""}
          {ft.move != null && <> · {ft.how} <b className={ft.move > 0 ? "fd-up" : ft.move < 0 ? "fd-dn" : undefined}>{pc(ft.move)}</b></>}{day ? ` · ${day}` : ""}
          {!mine && cells.some((c) => held.has(c.symbol)) && <> · <i className="fd-ht-dot" aria-hidden="true">●</i> you hold it</>}</span>
        <span className="fd-ht-lg" aria-hidden="true">−2% {MOVE_COLOURS.map((c) => <i key={c} style={{ background: c }} />)} +2%</span>
      </div>
      {why && <p className="fd-wfine">{why}</p>}
    </div>
  );
}

function ListCells({ c, held }: { c: Cell; held: boolean }) {
  return <>
    <td><Link to={`/stocks/${encodeURIComponent(c.symbol)}`} title={coTitle(c)}><b>{shortLabel(c, 18)}</b></Link>{held && <><i className="fd-ht-dot" aria-hidden="true">●</i><span className="sr-only">, you hold it</span></>}</td>
    <td className={c.move == null ? undefined : c.move > 0 ? "fd-up" : c.move < 0 ? "fd-dn" : undefined}>{pc(c.move)}</td>
    <td><span className="fd-ht-mb" style={{ width: barPx(c.move), background: moveColour(c.move) }} /></td>
  </>;
}
