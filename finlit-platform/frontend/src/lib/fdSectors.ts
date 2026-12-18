// Task #616 (pack 08): Sectors and industries on the dashboard. Pure functions over the feeds the site already loads: the screener universe (today's move by
// NSE sector, companies above ₹100 crore, cap-weighted: lib/markets sectorBoard), the Sector Pulse board and weekly history (states now and a week ago), the
// member's shares with their sector or industry (/api/sectors/membership) and last close. Describes past prices; never advice.
import type { Row } from "./screener";
import { sectorBoard } from "./markets";
import type { GroupRow } from "./sectors";
import type { SectorHistory, StateKey } from "./sectorHistory";
import { ORDER, WORD, keyOf, statesAt } from "./pulsePack";
import { shares as split, valueOf, type HeldShare, type YourGroup } from "./yourSectors";

export type SecMove = { sector: string; move: number; cap: number; n: number };
/** Today's move by NSE sector, biggest rise first, with how many sectors rose and fell and the largest move (to scale the bars). */
export function todayMoves(rows: readonly Row[]): { list: SecMove[]; up: number; down: number; max: number } {
  const list = sectorBoard(rows).filter((s) => Number.isFinite(s.move)).sort((a, b) => b.move - a.move);
  return { list, up: list.filter((s) => s.move > 0).length, down: list.filter((s) => s.move < 0).length, max: Math.max(0, ...list.map((s) => Math.abs(s.move))) };
}
/** The top and bottom `k` with a gap between them, or every row when asked (or when there are no more than 2k). */
export function edges<T>(list: readonly T[], all: boolean, k = 5): { top: T[]; bottom: T[] } {
  return all || list.length <= 2 * k ? { top: [...list], bottom: [] } : { top: list.slice(0, k), bottom: list.slice(-k) };
}
/** A bar's half-width (percent of the track): the largest move fills one half. */
export const barW = (move: number, max: number): number => (max > 0 ? Math.min(50, (Math.abs(move) / max) * 50) : 0);

export type Part = { key: StateKey | "none"; p: number };
/** "Below trend", "Not read" (a share whose group Sector Pulse does not read: too few stocks, or no NSE sector). */
export const partWord = (k: StateKey | "none"): string => (k === "none" ? "Not read" : WORD[k]);

/** The market's groups by state: this week (the board) and a week ago (the history), in the pack's order, states with none in either week left out. */
export function marketMix(rows: readonly GroupRow[], h: SectorHistory | undefined): { key: StateKey; now: number; was: number | null }[] {
  const was = statesAt(h, 1), now = new Map<StateKey, number>();
  for (const r of rows) { const k = keyOf(r); now.set(k, (now.get(k) ?? 0) + 1); }
  return ORDER.map((key) => ({ key, now: now.get(key) ?? 0, was: was ? was[key] : null })).filter((x) => x.now > 0 || (x.was ?? 0) > 0);
}

/** The member's shares by state, by value at the last close (parts add up to 100), and the biggest state now against its share a week ago. */
export function myMix(groups: readonly YourGroup[], held: readonly HeldShare[]): { parts: Part[]; lead: { key: StateKey; p: number; was: number } | null; total: number } {
  const total = held.reduce((a, x) => a + valueOf(x), 0);
  if (!total) return { parts: [], lead: null, total: 0 };
  const now = new Map<StateKey, number>(), before = new Map<StateKey, number>();
  for (const g of groups) { now.set(g.key, (now.get(g.key) ?? 0) + g.value); if (g.was) before.set(g.was, (before.get(g.was) ?? 0) + g.value); }
  const inGroups = groups.reduce((a, g) => a + g.value, 0), keys = ORDER.filter((k) => (now.get(k) ?? 0) > 0);
  const p = split([...keys.map((k) => now.get(k)!), Math.max(0, total - inGroups)]);
  const parts: Part[] = [...keys.map((key, i) => ({ key, p: p[i] })), { key: "none" as const, p: p[p.length - 1] }].filter((x) => x.p > 0);
  const top = [...keys].sort((a, b) => now.get(b)! - now.get(a)!)[0];
  // the lead's figure is its part of the bar, rounded, so the line and the bar never disagree (74.5% in the bar reads "75%", not 74)
  return { parts, total, lead: top ? { key: top, p: Math.round(p[keys.indexOf(top)]), was: Math.round(((before.get(top) ?? 0) / total) * 100) } : null };
}
/** "64% below trend, same as a week ago", "40% losing steam, up from 31%". */
export function leadWords(l: { key: StateKey; p: number; was: number } | null): string {
  if (!l) return "";
  const s = `${l.p}% ${WORD[l.key].toLowerCase()}`;
  return l.p === l.was ? `${s}, same as a week ago` : `${s}, ${l.p > l.was ? "up" : "down"} from ${l.was}%`;
}

export type Leaf = { slug: string; name: string; key: StateKey; was: StateKey | null; p: number; sector: string; /** how many of the member's shares */ n: number };
export type Branch = Leaf & { kids: Leaf[] };
const leaf = (g: YourGroup, total: number): Leaf => ({ slug: g.row.slug, name: g.row.name, key: g.key, was: g.was, p: total > 0 ? (g.value / total) * 100 : 0, sector: g.row.sector || g.row.name, n: g.shares.length });
/** The member's sectors by share of the portfolio, each with the member's industries inside it (an industry group read whole as its sector sits under itself). */
export function myTree(sectors: readonly YourGroup[], industries: readonly YourGroup[], total: number): Branch[] {
  return [...sectors].sort((a, b) => b.value - a.value).map((g) => ({ ...leaf(g, total), kids: industries.filter((i) => (i.row.sector || i.row.name) === g.row.name).sort((a, b) => b.value - a.value).map((i) => leaf(i, total)) }));
}
/** The member's industry groups by share of the portfolio. */
export const myIndustries = (industries: readonly YourGroup[], total: number): Leaf[] => [...industries].sort((a, b) => b.value - a.value).map((g) => leaf(g, total));
/** A share of the portfolio: "7.3%" below 10, "30%" from 10 up (the pack's figures). */
export const share = (p: number): string => (p < 10 ? `${p.toFixed(1)}%` : `${Math.round(p)}%`);

/** "Week to 4 Dec": the last weekly close in the history (as the Alerts section reads it), else the board's day. */
export function weekOf(h: SectorHistory | undefined, boardDate: string | null | undefined): string | null {
  if (h?.dates.length) { const ends = h.week_ends ?? []; return h.dates[ends.length ? ends[ends.length - 1] : h.dates.length - 1] ?? boardDate ?? null; }
  return boardDate ?? null;
}

/** Task #748 (pack 01 §07): the share of the member's shares in sectors that read "Below trend" on Sector Pulse (0 to 100). */
export const belowShare = (list: readonly Leaf[]): number => list.filter((x) => x.key === "sold_off").reduce((a, x) => a + x.p, 0);
/** The tag's tone for a state: Sector Pulse's own colours (#753), Below trend amber and Losing steam red, as the Alerts table; Bouncing back and Rising together
 *  green, the rest plain. Task #748 (team, 18 Dec 2026): the 16 Dec pack had them the other way round, so section 07 disagreed with Sector Pulse and Alerts. */
export const stateTone = (k: StateKey): "r" | "a" | "g" | "" => (k === "sold_off" ? "a" : k === "losing" ? "r" : k === "bouncing" || k === "crash" || k === "rising" ? "g" : "");
