// Task #616 (pack 11): Index heatmap on the dashboard. Pure functions over the screener universe and NSE's constituent lists (components/dashboard/
// heatmapLogic: the index lists, the fallback when a list is not loaded, the seven colours, the weighted move): the picker's order (My shares, the pack's
// 14 indices, then the site's other indices), the three sorts, the fold for Compact and phone (top 10, "N more in between", bottom 10), the list's two
// columns and the footer. A stock whose move cannot be read is kept and said, never dropped. Describes the day's moves; never advice.
import { ALL, breadth, byId, sortCells, type Cell, type HIndex, type HSort } from "../components/dashboard/heatmapLogic";
import type { Row } from "./screener";
import { MINUS, nf } from "./format";

/** The pack's 14 indices, in its order; the site's other indices follow under "More indices". */
export const PACK14 = ["n50", "next50", "mid50", "midsel", "sm50", "bank", "it", "auto", "pharma", "fmcg", "metal", "fin", "realty", "psubank"] as const;
export const MORE: HIndex[] = ALL.filter((x) => !(PACK14 as readonly string[]).includes(x.id));
export const MINE = "mine";
export const idxLabel = (id: string) => (id === MINE ? "My shares" : byId(id).label);

/** The pack's three sorts, then Market value, which the site's heatmap already offered. */
export const SORTS: [HSort, string][] = [["up", "Biggest gain first"], ["dn", "Biggest fall first"], ["az", "A to Z"], ["mc", "Market value"]];

/** The member's shares as tiles: each held symbol with today's move from the universe (a share outside it is kept, its move unreadable). */
export function mineCells(held: readonly string[], rows: readonly Row[]): Cell[] {
  const by = new Map(rows.map((r) => [r.symbol, r]));
  return [...new Set(held.map((s) => s.toUpperCase()))].map((s) => { const r = by.get(s); return { symbol: s, name: r?.name || s, move: r?.change_pct ?? null, cap: r?.market_cap ?? 0, price: r?.price ?? null }; });
}

/** "A to Z" sorts by the name shown (a BSE code shows its company's name), the others as the site's heatmap does. */
export function sortFor(cells: readonly Cell[], by: HSort, label: (c: Cell) => string): Cell[] {
  return by === "az" ? [...cells].sort((a, b) => label(a).localeCompare(label(b))) : sortCells(cells, by);
}

/** Compact and phone: the first 10 and the last 10 with the count between, once an index has more than 20 stocks (and "Show all" is not pressed). */
export function fold(cells: readonly Cell[], on: boolean): { head: Cell[]; gap: number; tail: Cell[] } {
  if (!on || cells.length <= 20) return { head: [...cells], gap: 0, tail: [] };
  return { head: cells.slice(0, 10), gap: cells.length - 20, tail: cells.slice(-10) };
}

/** List: two columns, the first `cap` stocks (16) until "Show all"; the left column holds the first half, so it reads down then across. */
export function listPairs(cells: readonly Cell[], cap: number | null): { pairs: [Cell, Cell | null][]; more: number } {
  const l = cap != null && cells.length > cap ? cells.slice(0, cap) : [...cells], half = Math.ceil(l.length / 2);
  return { pairs: Array.from({ length: half }, (_, i) => [l[i], l[i + half] ?? null] as [Cell, Cell | null]), more: cap != null ? Math.max(0, cells.length - cap) : 0 };
}

/** A move: "+5.38%", "−0.19%", a dash when it cannot be read. */
export const pc = (v: number | null | undefined) => (v == null ? MINUS : `${v > 0 ? "+" : v < 0 ? MINUS : ""}${nf(Math.abs(v), 2)}%`);
/** The bar beside a move in the list: 12 px per 1%, at most 60 px. */
export const barPx = (v: number | null | undefined) => (v == null ? 0 : Math.min(60, Math.round(Math.abs(v) * 12)));

/** The footer's figures: up and down (unchanged and unreadable said apart), and the move: weighted by market value for an index, the plain average
 *  of the member's shares for My shares. */
export function foot(cells: readonly Cell[], mine: boolean): { up: number; down: number; flat: number; none: number; move: number | null; how: string } {
  const b = breadth(cells);
  if (!mine) return { up: b.up, down: b.down, flat: b.flat, none: b.none, move: b.weighted, how: "move weighted by market value" };
  const xs = cells.map((c) => c.move).filter((v): v is number => typeof v === "number");
  return { up: b.up, down: b.down, flat: b.flat, none: b.none, move: xs.length ? Math.round((xs.reduce((a, v) => a + v, 0) / xs.length) * 100) / 100 : null, how: "average move of your shares" };
}
