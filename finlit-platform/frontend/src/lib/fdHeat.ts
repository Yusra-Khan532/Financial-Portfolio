// Task #616 (pack 11), reworked by task #748 (the Dashboard developer pack of 16 Dec 2026, §11 and 07_market_breadth_and_heatmap_options): the
// heatmap's pure parts. The scope (Yours: My shares, My watchlist; then the pack's 113 groups from lib/fdScopes: 33 indices, 22 NSE sectors, 58
// industries), the four sorts (keys gain / fall / az / mcap, as the pack names them), the cap on tiles in place (120; a sector or industry the 100
// largest by market value; the expanded view shows all), the nine colour steps (tokens --hm1…9, 1 = up 1.5% or more, 5 = flat, 9 = down 1.5% or
// more), the hover tip and the footer. A stock whose move cannot be read is kept and said, never dropped. Describes the day's moves; never advice.
import { breadth, sortCells, type Cell, type HSort } from "../components/dashboard/heatmapLogic";
import type { Row } from "./screener";
import { MINUS, nf } from "./format";
import { SCOPE_GROUPS, scopeLabel } from "./fdScopes";

export const MINE = "mine";
export const WATCH = "wl";
/** The pack's four sorts, in its order and with its keys. */
export const SORTS = [["gain", "Biggest gain first"], ["fall", "Biggest fall first"], ["az", "A to Z"], ["mcap", "Market value"]] as const;
export type Sort = (typeof SORTS)[number][0];
export type View = "grid" | "list";
/** A tile: the site heatmap's cell plus its NSE industry (the hover tip names it). */
export type HCell = Cell & { ind?: string | null };

export const isHeatScope = (k: unknown): k is string => typeof k === "string" && (k === MINE || k === WATCH || SCOPE_GROUPS.some((g) => g.options.some((o) => o[0] === k)));
export const heatLabel = (k: string) => (k === MINE ? "My shares" : k === WATCH ? "My watchlist" : scopeLabel(k));
/** The NSE index key of an index scope ("idx:NIFTY50" → "NIFTY50"), else null. */
export const idxKey = (k: string) => (k.startsWith("idx:") ? k.slice(4) : null);
const isGroup = (k: string) => k.startsWith("sec:") || k.startsWith("ind:");

/** A row as a tile. */
export const toCell = (r: Row): HCell => ({ symbol: r.symbol, name: r.name || r.symbol, move: r.change_pct ?? null, cap: r.market_cap ?? 0, price: r.price ?? null, ind: r.cls_industry ?? null });

/** The member's shares (or watchlist) as tiles: each symbol with today's move from the universe (one outside it is kept, its move unreadable,
 *  named from `names` when given, so a BSE code such as 526443 still shows its company: pack 05 D-05). */
export function symCells(syms: readonly string[], rows: readonly Row[], names?: ReadonlyMap<string, string>): HCell[] {
  const by = new Map(rows.map((r) => [r.symbol, r]));
  return [...new Set(syms.map((s) => s.toUpperCase()))].map((s) => { const r = by.get(s); return r ? toCell(r) : { symbol: s, name: names?.get(s) || s, move: null, cap: 0, price: null, ind: null }; });
}
/** Kept for the old name: My shares as tiles. */
export const mineCells = symCells;

const HS: Record<Sort, HSort> = { gain: "up", fall: "dn", az: "az", mcap: "mc" };
/** "A to Z" goes by the name shown (a BSE code shows its company's name); the others as the site's heatmap sorts (a stock without a move last). */
export function sortFor<T extends Cell>(cells: readonly T[], by: Sort, label: (c: T) => string): T[] {
  return by === "az" ? [...cells].sort((a, b) => label(a).localeCompare(label(b))) : (sortCells(cells, HS[by]) as T[]);
}

/** The cap on tiles in place: 120; a sector or industry its 100 largest by market value. Taken by market value, then sorted, so the tiles in
 *  place are always the largest companies whatever the sort. The expanded view (`full`) shows every member. */
export function capFor(key: string): number { return isGroup(key) ? 100 : 120; }
export function capCells<T extends Cell>(cells: readonly T[], key: string, full: boolean): { cells: T[]; total: number } {
  const cap = capFor(key);
  if (full || cells.length <= cap) return { cells: [...cells], total: cells.length };
  return { cells: [...cells].sort((a, b) => (b.cap || 0) - (a.cap || 0)).slice(0, cap), total: cells.length };
}

/** The colour step of a move: 1 (up 1.5% or more) … 5 (flat, within ±0.05%) … 9 (down 1.5% or more); 0 when it cannot be read. */
export function hmStep(v: number | null | undefined): number {
  if (v == null || !Number.isFinite(v)) return 0;
  const S: [number, number][] = [[1.5, 1], [0.75, 2], [0.25, 3], [0.05, 4], [-0.05, 5], [-0.25, 6], [-0.75, 7], [-1.5, 8]];
  for (const [t, k] of S) if (v >= t) return k;
  return 9;
}
/** The legend's nine swatches, from the most down to the most up (as the pack draws it: −1.5% … +1.5%). */
export const LEGEND = [9, 8, 7, 6, 5, 4, 3, 2, 1] as const;

/** A move: "+5.38%", "−0.19%", a dash when it cannot be read. */
export const pc = (v: number | null | undefined) => (v == null ? MINUS : `${v > 0 ? "+" : v < 0 ? MINUS : ""}${nf(Math.abs(v), 2)}%`);
/** Market value: "₹1,37,595 Cr". */
export const cr = (v: number | null | undefined) => (v ? `₹${Math.round(v).toLocaleString("en-IN")} Cr` : MINUS);

/** The hover tip (02 i texts #49): "APOLLOHOSP · Healthcare Services · +1.37% · ₹1,37,595 Cr · you hold it". */
export function tipFor(c: HCell, name: string, held: boolean): string {
  return [name, c.ind || null, c.move == null ? "move not readable" : pc(c.move), c.cap ? cr(c.cap) : null, held ? "you hold it" : null].filter(Boolean).join(" · ");
}

/** The footer's figures: up and down (unchanged and unreadable said apart) and the size-weighted move. */
export function foot(cells: readonly Cell[]): { up: number; down: number; flat: number; none: number; move: number | null } {
  const b = breadth(cells);
  return { up: b.up, down: b.down, flat: b.flat, none: b.none, move: b.weighted };
}

/** Task #748 rework (17 Dec 2026, the pack's fitHeat, 04 §11): as many columns as fit at the minimum tile width, then that count or one fewer,
 *  whichever leaves the last row fuller (a full last row wins). Live's CSS auto-fill gave 11 tiles of 100 px at 1440, cutting 15 Nifty 50 tickers. */
export function heatCols(width: number, n: number, min: number, gap: number): number {
  const mx = Math.max(2, Math.floor((width + gap) / (min + gap)));
  let best = mx, bestR = Infinity;
  // one fewer only while 3 or more remain (2 a row on a phone is 25 rows)
  for (let c = mx; c >= Math.max(Math.min(3, mx), mx - 1); c--) { const r = n % c ? c - (n % c) : 0; if (r < bestR) { bestR = r; best = c; } if (!r) break; }
  return best;
}
/** The minimum tile width (01 §11): 98 px desktop / 64 px phone; Compact 86 / 58. */
export const heatMin = (phone: boolean, compact: boolean) => (phone ? (compact ? 58 : 64) : compact ? 86 : 98);
/** Task #748 (the 06 rerun of 18 Dec 2026): the width the widest name needs, so no ticker is cut. Compact's 58 and 86 px tiles cut ten-letter tickers
 *  ("BHAR…", "POWE…", 30 of the Nifty 50 at 390 px). Each name needs its own text width and the tile's side padding; the held dot stays in the
 *  tile's corner, as the preview has it. The grid then uses the larger of this and heatMin. */
export function heatNeed(widths: readonly number[], padL: number, padR: number): number {
  return widths.length ? Math.ceil(Math.max(...widths) + padL + padR) : 0;
}
