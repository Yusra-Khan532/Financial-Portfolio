// Task #621 (rework): whether a member's plan includes FinLit AI's written answers, read from the landing page's plan table (landing/goliveData.js,
// the "FinLit AI" row: Free, Mutual Fund + ETF and Equity Portfolio "N"; Gold 100, Platinum 300 and the combined plan 60 a month). The Ask box uses
// it so a paid member's own question goes to the server (which answers an advice question with the fixed reply) even while the month's count is
// still loading or could not be read; the server still checks the plan and the count.
import { PLANS, inPlan } from "../landing/goliveData.js";
import type { PlanKey } from "./auth";

/** Each plan's column in a goliveData row's `v`: PLANS.P's order (Free, Mutual Fund + ETF, Equity Portfolio, Gold, Platinum), then the combined plan. */
const COLUMN: Record<PlanKey, number> = { free: 0, mfetf: 1, equity: 2, gold: 3, platinum: 4, combined: 5 };
const AI_ROW = PLANS.G.flatMap((g) => g.rows).find((r) => r.n === "FinLit AI");

/** True when plan `key` has FinLit AI's written answers. An administrator in the "everything" view (`seesAll`) has every plan's features. */
export function writtenAnswersInPlan(key: PlanKey | null | undefined, seesAll = false): boolean {
  if (seesAll) return true;
  if (!key || !AI_ROW) return false;
  const v = AI_ROW.v[COLUMN[key]];
  return typeof v === "string" && inPlan(v);
}
