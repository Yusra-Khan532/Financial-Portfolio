// Task #702 (27 Dec 2026): one rule for adding a company to a watchlist, for every button that does it (company report, search, screener, prebuilt
// screens, Discover, forum, concalls). The server opens watchlists to the plans with the shares area (PLAN_FOR_WATCHLIST) and refuses the rest, and it
// counts each company once across all lists; some pages asked the access tier instead, so a Mutual Fund + ETF member was told a company was added and
// the server then refused to keep it. A plan without watchlists is asked first, before a company is added or removed; then the room left on the plan.
import { PLAN_FOR_WATCHLIST } from "./planGates";
import { partOf, plansFromText } from "./planNames";
import type { Gate } from "./ui";
import type { WState } from "./watchlist";
import { PLAN_LIMITS } from "./planLimits";

type Ui = { has: (g: Gate) => boolean; upgrade: (g: Gate, why?: string) => void; toast: (msg: string) => void };
const n = (x: number) => x.toLocaleString("en-IN");

/** Companies the member's plan keeps across all lists: the figures the server enforces (landing/planLimits.json, exported from entitlements.py). */
export const watchLimit = (has: Ui["has"]): number => (!has(PLAN_FOR_WATCHLIST) ? 0 : PLAN_LIMITS[has("gold") ? "gold" : "equity"].watchlistStocks);

/** Whether the plan has watchlists; if not, says which plans do and returns false. */
export function watchOpen(ui: Ui): boolean {
  if (ui.has(PLAN_FOR_WATCHLIST)) return true;
  ui.upgrade(PLAN_FOR_WATCHLIST, `Watchlists are part of ${partOf(PLAN_FOR_WATCHLIST)}.`);
  return false;
}

/** The companies of `syms` that may be added now: those already on a list always, new ones up to the plan's limit. `left` is how many did not fit. */
export function watchFit(state: Pick<WState, "lists">, syms: string[], limit: number): { fit: string[]; left: number } {
  const held = new Set(state.lists.flatMap((l) => l.symbols)), fit: string[] = [];
  let left = 0;
  for (const s of new Set(syms)) { if (held.has(s)) fit.push(s); else if (held.size < limit) { held.add(s); fit.push(s); } else left += 1; }
  return { fit, left };
}

/** Says the watchlist is full: the higher plans' figure where there is one, else only that it is full. */
export function watchFull(ui: Ui): void {
  const lim = watchLimit(ui.has);
  if (ui.has("gold")) ui.toast(`Your watchlist is full (${n(lim)} stocks).`);
  else ui.upgrade("gold", `Your plan keeps up to ${n(lim)} stocks; ${plansFromText("gold")} keep up to ${n(PLAN_LIMITS.gold.watchlistStocks)}.`);
}

/** One company: true when it may be added; otherwise the member has been told why. */
export function mayWatch(ui: Ui, state: Pick<WState, "lists">, sym: string): boolean {
  if (!watchOpen(ui)) return false;
  if (watchFit(state, [sym], watchLimit(ui.has)).fit.length) return true;
  watchFull(ui);
  return false;
}

/** Several companies at once (the screener's ticked rows): adds what fits and says how many were left out. Returns what was added. */
export function watchMany(ui: Ui, store: { get: () => WState; has: (s: string) => boolean; add: (s: string) => void }, syms: string[]): string[] {
  if (!watchOpen(ui)) return [];
  const fresh = [...new Set(syms)].filter((s) => !store.has(s));
  if (!fresh.length) { ui.toast("These companies are already on your watchlist."); return []; }
  const { fit, left } = watchFit(store.get(), fresh, watchLimit(ui.has));
  if (!fit.length) { watchFull(ui); return []; }
  fit.forEach((s) => store.add(s));
  const added = `${fit.length} ${fit.length === 1 ? "company" : "companies"} added to your watchlist.`;
  ui.toast(left ? `${added} ${left} did not fit: your plan keeps up to ${n(watchLimit(ui.has))} stocks.` : added);
  return fit;
}
