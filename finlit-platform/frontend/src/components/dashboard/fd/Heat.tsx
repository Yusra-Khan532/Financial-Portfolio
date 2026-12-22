// Task #616 (pack 11): Index heatmap (#fd-heat), reworked by task #748 (the Dashboard developer pack of 16 Dec 2026, §11 and
// 07_market_breadth_and_heatmap_options). Header: scope picker (Yours: My shares, My watchlist · 33 indices · 22 NSE sectors · 58 industries, each
// with its count of stocks priced today), sort (Biggest gain first · Biggest fall first · A to Z · Market value), Grid | List, expand. Grid: tiles
// sized to fit (min 98 px desktop / 64 px phone; Compact 86 / 58), name and move, coloured in nine steps (--hm1…9), held stocks with a dark ring and a
// dot. A big scope shows its 120 largest in place (a sector or industry its 100 largest), the expanded view every member. List: 12 rows, then "See all".
// Footer: "Nifty 50 · 18 up · 32 down · size-weighted −0.27% · ▢ you hold it" and the legend −1.5% … +1.5%. The choices are remembered in this
// browser (keys hmScope, hmSort, hmView, the pack's names). An index's members are NSE's published list (/api/markets/members); the Nifty 50 falls
// back to the 50 largest companies while the list is not loaded, said under the tiles. Describes the day's moves; never advice.
import { useEffect, useMemo, useRef, useState, useSyncExternalStore, type ReactNode } from "react";
import { Link } from "react-router";
import { Icon } from "../../../lib/icons";
import { useMembers } from "../../../lib/markets";
import { usePortfolio } from "../../../lib/portfolio";
import { useWatchlist } from "../../../lib/watchlist";
import type { Row } from "../../../lib/screener";
import { MINUS } from "../../../lib/format";
import { shortLabel, coTitle } from "../../../lib/companyLabel";
import { coOf } from "../../../lib/fdNames";
import { SCOPE_GROUPS, scopeRows } from "../../../lib/fdScopes";
import { byId, priceDay, resolve } from "../heatmapLogic";
import { LEGEND, MINE, SORTS, WATCH, capCells, cr, foot, heatCols, heatLabel, heatMin, heatNeed, hmStep, idxKey, isHeatScope, pc, sortFor, symCells, tipFor, toCell, type HCell, type Sort, type View } from "../../../lib/fdHeat";
import { SeeAll, useFdDrawer } from "./Kit";
import { Waiting, RetryButton } from "../../LoadState";   // task #660 (SW-28): a wait says when it is slow; a failure offers Retry

// ------------------------------------------------------------------------------------------------ the remembered choices
type P = { hmScope: string; hmSort: Sort; hmView: View };
const HM_PREF = "fd748-hm", DEF: P = { hmScope: "idx:NIFTY50", hmSort: "gain", hmView: "grid" };
const OLD_SORT: Record<string, Sort> = { up: "gain", dn: "fall", az: "az", mc: "mcap" };
/** This browser's choice; on a first visit, the site heatmap's own choice (key "fl-hm") carried over, so nobody loses the index they picked. */
function readP(): P {
  try {
    const raw = JSON.parse(localStorage.getItem(HM_PREF) || "null");
    if (raw && typeof raw === "object") return { hmScope: isHeatScope(raw.hmScope) ? raw.hmScope : DEF.hmScope, hmSort: SORTS.some(([k]) => k === raw.hmSort) ? raw.hmSort : DEF.hmSort, hmView: raw.hmView === "list" ? "list" : "grid" };
    const old = JSON.parse(localStorage.getItem("fl-hm") || "null");
    if (old && typeof old === "object") {
      const sc = old.idx === MINE ? MINE : typeof old.idx === "string" ? `idx:${byId(old.idx).code}` : DEF.hmScope;
      return { hmScope: isHeatScope(sc) ? sc : DEF.hmScope, hmSort: OLD_SORT[old.sort] ?? DEF.hmSort, hmView: old.view === "list" ? "list" : "grid" };
    }
  } catch { /* the default */ }
  return DEF;
}
let cur: P | null = null;
const subs = new Set<() => void>();
const store = {
  get: () => (cur ??= readP()),
  set: (x: Partial<P>) => { cur = { ...store.get(), ...x }; try { localStorage.setItem(HM_PREF, JSON.stringify(cur)); } catch { /* this visit only */ } subs.forEach((f) => f()); },
  sub: (f: () => void) => { subs.add(f); return () => { subs.delete(f); }; },
};
/** Tests start from a clean browser. */
export const resetHeatPrefs = () => { cur = null; };

// ------------------------------------------------------------------------------------------------ the state
export type HeatState = { p: P; set: (x: Partial<P>) => void; hasMine: boolean; hasWatch: boolean; all: HCell[]; cells: HCell[]; total: number; basis: "list" | "cap" | "none" | "yours";
  label: string; held: Set<string>; counts: Map<string, number>; rows: readonly Row[]; names?: ReadonlyMap<string, string> };
const tileName = (c: HCell) => shortLabel(c, 14);
/** Task #748 (18 Dec, point 3): the List view names each company (no "Ltd"), the code on its small line; a tile is too tight and keeps its code. */
const listName = (c: HCell) => coOf(c.symbol, c.name).name;
/** One state for the tools, the note and the body. `full`: the expanded view, every member. `names`: company names from Your money, so a
 *  holding the price universe lacks (a BSE code) still shows its company (pack 05 D-05). */
export function useHeat(rows: readonly Row[], full = false, names?: ReadonlyMap<string, string>): HeatState {
  const members = useMembers().data?.indices, p0 = useSyncExternalStore(store.sub, store.get, store.get);
  const holdings = usePortfolio().holdings, wl = useWatchlist();
  const heldList = useMemo(() => holdings.filter((h) => h.owned !== false).map((h) => h.symbol.toUpperCase()), [holdings]);
  const wlList = useMemo(() => [...new Set(wl.lists.flatMap((l) => l.symbols))], [wl]);
  const held = useMemo(() => new Set(heldList), [heldList]), hasMine = heldList.length > 0, hasWatch = wlList.length > 0;
  const scope = (p0.hmScope === MINE && !hasMine) || (p0.hmScope === WATCH && !hasWatch) ? DEF.hmScope : p0.hmScope;
  const res = useMemo((): { cells: HCell[]; basis: HeatState["basis"] } => {
    if (scope === MINE) return { cells: symCells(heldList, rows, names), basis: "yours" };
    if (scope === WATCH) return { cells: symCells(wlList, rows), basis: "yours" };
    const k = idxKey(scope);
    if (k && !(members?.[k]?.length)) {
      if (k === "NIFTY50") { const by = new Map(rows.map((r) => [r.symbol, r])); return { cells: resolve(byId("n50"), rows, undefined).cells.map((c) => ({ ...c, ind: by.get(c.symbol)?.cls_industry ?? null })), basis: "cap" }; }
      return { cells: [], basis: "none" };
    }
    if (k) { const by = new Map(rows.map((r) => [r.symbol, r])); return { cells: (members?.[k] ?? []).map((s) => { const r = by.get(s); return r ? toCell(r) : { symbol: s, name: s, move: null, cap: 0, price: null, ind: null }; }), basis: "list" }; }
    return { cells: scopeRows(scope, rows, members).map(toCell), basis: "list" };
  }, [scope, heldList, wlList, rows, members, names]);
  const capped = useMemo(() => capCells(res.cells, scope, full), [res, scope, full]);
  const cells = useMemo(() => sortFor(capped.cells, p0.hmSort, p0.hmView === "list" ? listName : tileName), [capped, p0.hmSort, p0.hmView]);   // A to Z by the name the view shows
  // 07 options rule 3: the count beside each choice is its members with a price today
  const counts = useMemo(() => { const m = new Map<string, number>(), priced = (r: Row) => (r.price ?? 0) > 0 && r.change_pct != null;
    for (const g of SCOPE_GROUPS) for (const [k] of g.options) m.set(k, scopeRows(k, rows, members).filter(priced).length);
    const by = new Map(rows.map((r) => [r.symbol, r]));
    m.set(MINE, heldList.filter((s) => { const r = by.get(s); return !!r && priced(r); }).length); m.set(WATCH, wlList.filter((s) => { const r = by.get(s); return !!r && priced(r); }).length);
    return m; }, [rows, members, heldList, wlList]);
  return { p: { ...p0, hmScope: scope }, set: store.set, hasMine, hasWatch, all: res.cells, cells, total: capped.total, basis: res.basis, label: heatLabel(scope), held, counts, rows, names };
}

/** The line under the title: "Every stock the same size; colour is the day's move · Nifty 50 · 50 stocks". */
export function heatNote(label: string, n: number | null): string {
  return `Every stock the same size; colour is the day's move · ${label}${n != null ? ` · ${n} ${n === 1 ? "stock" : "stocks"}` : ""}`;
}

// ------------------------------------------------------------------------------------------------ the tools
function Controls({ s, idp = "" }: { s: HeatState; idp?: string }) {
  const { p, set, counts, hasMine, hasWatch } = s, n = (k: string) => (counts.get(k) ? ` (${counts.get(k)})` : "");
  return <>
    <label className="fd-ht-sel fd-ht-scope"><span className="sr-only">Scope</span>
      <select id={idp + "hmScope"} value={p.hmScope} onChange={(e) => set({ hmScope: e.target.value })} aria-label="Scope">
        {(hasMine || hasWatch) && <optgroup label="Yours">
          {hasMine && <option value={MINE}>My shares{n(MINE)}</option>}
          {hasWatch && <option value={WATCH}>My watchlist{n(WATCH)}</option>}
        </optgroup>}
        {SCOPE_GROUPS.map((g) => <optgroup key={g.group} label={g.group}>{g.options.map(([k, l]) => <option key={k} value={k}>{l}{n(k)}</option>)}</optgroup>)}
      </select><Icon name="chevronDown" size={14} /></label>
    <span className="fd-ht-row2">
      <label className="fd-ht-sel"><span className="sr-only">Sort</span>
        <select id={idp + "hmSort"} value={p.hmSort} onChange={(e) => set({ hmSort: e.target.value as Sort })} aria-label="Sort tiles">
          {SORTS.map(([v, l]) => <option key={v} value={v}>{l}</option>)}
        </select><Icon name="chevronDown" size={14} /></label>
      <span className="fd-seg fd-ht-seg" role="group" aria-label="View">
        {(["grid", "list"] as const).map((v) => <button key={v} type="button" aria-pressed={p.hmView === v} onClick={() => set({ hmView: v })}>{v === "grid" ? "Grid" : "List"}</button>)}
      </span>
    </span>
  </>;
}

/** The header tools: scope, sort, Grid | List, expand and the ⋯ menu. */
export function HeatTools({ s, menu }: { s: HeatState; menu: ReactNode }) {
  const [m, setM] = useState(false), box = useRef<HTMLDivElement>(null), expand = useOpenHeat(s.rows, s.names);
  useEffect(() => { if (!m) return; const f = (e: MouseEvent) => { if (!box.current?.contains(e.target as Node)) setM(false); }; const k = (e: KeyboardEvent) => { if (e.key === "Escape") setM(false); };
    document.addEventListener("mousedown", f); document.addEventListener("keydown", k); return () => { document.removeEventListener("mousedown", f); document.removeEventListener("keydown", k); }; }, [m]);
  return (
    <div className="fd-m-tools fd-w-tools fd-ht-tools">
      <Controls s={s} />
      <button type="button" className="fd-ib fd-hs" aria-label="Expand Heatmap" title="Expanded view: every row and detail" onClick={expand}><Icon name="expand" size={16} /></button>
      <div className="fd-m-more" ref={box}>
        <button type="button" className="fd-ib" aria-label="More for Heatmap" aria-haspopup="menu" aria-expanded={m} onClick={() => setM(!m)}><Icon name="more" size={16} /></button>
        {m && <div className="fd-menu fd-m-menu" role="menu" onClick={() => setM(false)}>{menu}</div>}
      </div>
    </div>
  );
}

/** The expanded view in the side panel: its own controls and every member of the scope. */
export function useOpenHeat(rows: readonly Row[], names?: ReadonlyMap<string, string>) {
  const d = useFdDrawer();
  return () => d.open({ title: "Heatmap", wide: true, body: <HeatFull rows={rows} names={names} /> });
}
function HeatFull({ rows, names }: { rows: readonly Row[]; names?: ReadonlyMap<string, string> }) {
  const s = useHeat(rows, true, names);
  return <div className="fd-ht-full"><div className="fd-ht-tools fd-ht-ftools"><Controls s={s} idp="m-" /></div><HeatBody s={s} loading={false} asOf={null} compact={false} full /></div>;
}

// ------------------------------------------------------------------------------------------------ the body
function Tile({ c, held }: { c: HCell; held: boolean }) {
  const k = hmStep(c.move), name = shortLabel(c, 40);
  return (
    <Link role="listitem" to={`/stocks/${encodeURIComponent(c.symbol)}`} className={"hmx-t fd-ht-tile" + (k ? "" : " nm") + (held ? " fd-ht-held" : "")}
      style={k ? { background: `var(--hm${k})`, color: `var(--hmf${k})` } : undefined} data-hm={k}
      title={tipFor(c, name, held)} aria-label={`${name} ${c.move == null ? "move not readable" : pc(c.move)}${held ? ", you hold it" : ""}`}>
      <span className="fd-ht-hd"><b title={coTitle(c)}>{tileName(c)}</b>{held && <i className="fd-ht-dot" aria-hidden="true">●</i>}</span><em>{c.move == null ? MINUS : pc(c.move)}</em>
    </Link>
  );
}

/** The grid's columns by the pack's rule (heatCols), worked out from the grid's own width and kept current as it changes. */
/** The width the widest tile name needs (lib/fdHeat heatNeed). The text is measured, not its box, so a wider tile never asks for a wider tile. */
function nameNeed(grid: HTMLElement): number {
  const tile = grid.querySelector<HTMLElement>(".fd-ht-tile"); if (!tile) return 0;
  const ts = getComputedStyle(tile), r = document.createRange();
  const widths = [...grid.querySelectorAll<HTMLElement>(".fd-ht-tile b")].map((b) => { r.selectNodeContents(b); return r.getBoundingClientRect().width; });
  return heatNeed(widths, parseFloat(ts.paddingLeft) || 0, parseFloat(ts.paddingRight) || 0);
}
function useHeatGrid(n: number, compact: boolean, view: string, names: string) {
  // a callback ref: the grid first appears after "Loading…", so the measuring starts when the grid itself is drawn
  const [el, ref] = useState<HTMLDivElement | null>(null), [cols, setCols] = useState<number | null>(null);
  useEffect(() => {
    if (!el || typeof ResizeObserver === "undefined") return;
    const fit = () => { const w = el.clientWidth; if (!w) return; const gap = parseFloat(getComputedStyle(el).columnGap) || 6;
      setCols(heatCols(w, n, Math.max(heatMin(window.innerWidth < 640, compact), nameNeed(el)), gap)); };
    fit(); const ro = new ResizeObserver(fit); ro.observe(el);
    let live = true; document.fonts?.ready.then(() => { if (live) fit(); });   // the names' widths change once the web font is in
    return () => { live = false; ro.disconnect(); };
  }, [el, n, compact, view, names]);
  return { ref, style: cols ? { gridTemplateColumns: `repeat(${cols}, minmax(0, 1fr))` } : undefined };
}

export function HeatBody({ s, loading, failed = false, asOf, compact, full = false }: { s: HeatState; loading: boolean; failed?: boolean; asOf: string | null; compact: boolean; full?: boolean }) {
  const { p, cells, all, total, held, basis, label } = s, day = priceDay(asOf), open = useOpenHeat(s.rows, s.names), grid = useHeatGrid(cells.length, compact, p.hmView, cells.map((c) => c.symbol).join());
  if (loading) return <Waiting className="fd-wnone">Loading today's moves…</Waiting>;
  if (failed) return <p className="fd-wnone">Today's prices could not be loaded. <RetryButton /></p>;
  if (!cells.length) return <p className="fd-wnone">{basis === "none" ? `NSE's published list of the ${label} stocks has not been loaded yet; it is fetched with the nightly index refresh. Every other choice here is ready.` : "No traded stocks for this group today."}</p>;
  const ft = foot(all), mine = p.hmScope === MINE, isHeld = (c: HCell) => !mine && held.has(c.symbol);
  const rowsShown = full ? cells : cells.slice(0, 12);
  const capNote = cells.length < total ? ` · largest ${cells.length} of ${total} by market value (all ${total} in the expanded view)` : "";
  return (
    <div className={"fd-ht" + (compact ? " fd-ht-c" : "")}>
      {p.hmView === "grid" ? <div className="hmx">
        <div className="hmx-grid fd-ht-grid" role="list" aria-label={`${label} stocks by the day's move`} id={full ? "fd-ht-tiles-m" : "fd-ht-tiles"} data-n={cells.length} ref={grid.ref} style={grid.style}>
          {cells.map((c) => <Tile key={c.symbol} c={c} held={isHeld(c)} />)}
        </div>
      </div> : <>
        <table className="fd-ht-t" id={full ? "fd-ht-list-m" : "fd-ht-list"}>
          <caption className="sr-only">{label}: each stock's move today, {SORTS.find(([v]) => v === p.hmSort)?.[1].toLowerCase()}</caption>
          <thead><tr><th scope="col">Stock</th><th scope="col" className="fd-hs">Industry</th><th scope="col" className="n">Today</th><th scope="col" className="n fd-hs">Market value</th></tr></thead>
          <tbody>{rowsShown.map((c) => <tr key={c.symbol}>
            <td><span className="fd-nm fd-ht-nm"><span><Link to={`/stocks/${encodeURIComponent(c.symbol)}`} title={coOf(c.symbol, c.name).full}><b>{listName(c)}</b></Link>{isHeld(c) && <span className="fd-tag fd-ht-tag">Held</span>}</span>
              {coOf(c.symbol, c.name).code && <small className="fd-fa">{coOf(c.symbol, c.name).code}</small>}</span></td>
            <td className="fd-hs">{c.ind || MINUS}</td>
            <td className={"n" + (c.move == null ? "" : c.move > 0 ? " fd-up" : c.move < 0 ? " fd-dn" : "")}>{pc(c.move)}</td>
            <td className="n fd-hs">{cr(c.cap)}</td></tr>)}</tbody>
        </table>
        {!full && cells.length > 12 && <SeeAll label={`See all ${total}`} onClick={open} />}
      </>}
      <div className="fd-ht-ft">
        <span><b>{label}</b> · <b className="fd-up">{ft.up} up</b> · <b className="fd-dn">{ft.down} down</b>{ft.flat ? ` · ${ft.flat} unchanged` : ""}{ft.none ? ` · ${ft.none} not readable` : ""}
          {ft.move != null && <> · size-weighted <b className={ft.move > 0 ? "fd-up" : ft.move < 0 ? "fd-dn" : undefined}>{pc(Math.round(ft.move * 100) / 100)}</b></>}{day ? ` · ${day}` : ""}{capNote}
          {!mine && all.some((c) => held.has(c.symbol)) && <> · <span className="fd-ht-key"><i aria-hidden="true" />you hold it</span></>}</span>
        <span className="fd-ht-lg" aria-hidden="true">−1.5% {LEGEND.map((k) => <i key={k} style={{ background: `var(--hm${k})` }} />)} +1.5%</span>
      </div>
      {basis === "cap" && <p className="fd-wfine">NSE's Nifty 50 list is not loaded yet, so this shows the 50 largest listed companies by market value (not the official index).</p>}
    </div>
  );
}
