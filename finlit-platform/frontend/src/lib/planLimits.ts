// Task #875 (22 Dec 2026): the plan figures members see, from the one source the backend writes (landing/planLimits.json, exported from
// backend/finlit/auth/entitlements.py by backend/scripts/export_plan_limits.py; the backend's test keeps the two equal).
import limits from "../landing/planLimits.json";
import type { PlanKey } from "./auth";

export type PlanLimit = { watchlists: number; watchlistStocks: number; aiQuestions: number };
export const PLAN_LIMITS = limits.plans as Record<PlanKey, PlanLimit>;

/** The account page's watchlist line for a plan: the enforced lists and stocks across them, or none where the plan has no watchlist (Mutual
 *  Fund + ETF: watchlists need the equity area). An unknown plan keeps the server's own figures. Pure: tested. */
export function watchlistsShown(plan: PlanKey | null | undefined, server: { watchlist_lists: number; watchlist_symbols: number }): { lists: string; stocks: string } {
  const p = plan ? PLAN_LIMITS[plan] : undefined;
  if (p && !p.watchlists) return { lists: "Not in this plan", stocks: "Not in this plan" };
  const lists = p ? p.watchlists : server.watchlist_lists, stocks = p ? p.watchlistStocks : server.watchlist_symbols;
  return { lists: lists.toLocaleString("en-IN"), stocks: stocks.toLocaleString("en-IN") };
}
