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

/** Task #875 (the owner, 22 Dec 2026: Gold 500, Platinum 1000): a plan's FinLit AI written answers a month as the pages write them ("1,000"). */
export function aiQuestionsText(plan: PlanKey): string {
  return PLAN_LIMITS[plan].aiQuestions.toLocaleString("en-IN");
}

/** The account page's FinLit AI line for a plan: its written answers a month, "Not in this plan" where it has none (Free, Mutual Fund + ETF,
 *  Equity Portfolio), or null (no line) when the plan is not known. Pure: tested. */
export function aiQuestionsShown(plan: PlanKey | null | undefined): string | null {
  const p = plan ? PLAN_LIMITS[plan] : undefined;
  if (!p) return null;
  return p.aiQuestions ? aiQuestionsText(plan as PlanKey) : "Not in this plan";
}
