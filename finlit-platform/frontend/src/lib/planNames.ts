// Task #388 (developer file 36, part B item 2): the plan list in one place. Every plan name a member reads (the lock card, "on Gold and Platinum" in the
// Questions) is read from here, never written as a fixed string, so renaming or adding a plan is one change here.
// Task #410 (owner, 27 Nov 2026): the plans on sale are the landing page's (landing/goliveData.js): Free, Mutual Fund + ETF, Equity Portfolio, the
// combined plan, Gold and Platinum. A gate still names an access tier (basic, silver, gold) or a new gate ("platinum", "equity", "mfetf"); each reads
// as the plans that open it. The old Silver tier is opened by the one-area plans for their own area and in full by Gold and Platinum, so a Silver gate
// reads "Gold"; Basic reads "Free".
// Task #959 (1 Jan 2027, "remove these plans from everywhere"): Equity Portfolio and Combined are no longer offered. They are in OFF_SALE: no list, menu,
// lock or sentence names them, and a gate they opened ("equity", "combined") names Gold. A member who already has one keeps its name and its access.
import type { PlanKey } from "./auth";

/** The plans on offer in order, lowest first, with the name a member reads. */
export const PLAN_LIST: readonly { id: PlanKey; name: string }[] = [
  { id: "free", name: "Free" },
  { id: "mfetf", name: "Mutual Fund + ETF" },
  { id: "gold", name: "Gold" },
  { id: "platinum", name: "Platinum" },
];
/** Task #959: plans no longer offered; only a member who already has one reads its name (memberPlanName, planName of the member's own plan). */
export const OFF_SALE: readonly { id: PlanKey; name: string }[] = [{ id: "equity", name: "Equity Portfolio" }, { id: "combined", name: "Combined" }];
export const isOffered = (k: PlanKey): boolean => !OFF_SALE.some((p) => p.id === k);
const NAME: Record<string, string> = Object.fromEntries([...PLAN_LIST, ...OFF_SALE].map((p) => [p.id, p.name]));
/** The plans on offer that open each gate, lowest first. */
const FROM: Record<string, PlanKey[]> = {
  basic: ["free", "mfetf", "gold", "platinum"], free: ["free", "mfetf", "gold", "platinum"],
  silver: ["gold", "platinum"], gold: ["gold", "platinum"], platinum: ["platinum"],
  equity: ["gold", "platinum"], mfetf: ["mfetf", "gold", "platinum"], combined: ["gold", "platinum"],
};

/** What a lock calls the plan that opens it: the smallest plan on offer ("Gold" for the shares you own, "Mutual Fund + ETF" for funds). */
export const gateName = (gate: string): string => (gate === "equity" || gate === "combined" ? NAME.gold : planName(gate));

/** A member's plan's name ("Platinum"); a Silver gate reads "Gold" (the smallest full plan that opens it), Basic reads "Free". For a gate: gateName. */
export const planName = (p: string): string => NAME[p] ?? (p === "basic" ? "Free" : p === "silver" ? "Gold" : p);

/** The plans that open a gate, in order, with their names. */
export const plansOpening = (from: string): readonly { id: PlanKey; name: string }[] => (FROM[from] ?? []).map((k) => ({ id: k, name: NAME[k] }));

/** The names of the plans that open a gate, in order: ["Gold", "Platinum"]. */
export const plansFrom = (from: string): string[] => (FROM[from] ?? []).map((k) => NAME[k]);

/** The same list in words: "Gold and Platinum", "Platinum", "Mutual Fund + ETF, Gold and Platinum". */
export const plansFromText = (from: string): string => { const xs = plansFrom(from); return xs.length <= 1 ? xs.join("") : `${xs.slice(0, -1).join(", ")} and ${xs[xs.length - 1]}`; };

/** Task #701: the plans that open a gate, in words for "… is part of {partOf(gate)}.", as the server words it (entitlements.part_of): a Silver gate is
 *  open on every paid plan (each opens the Silver tier), a Gold gate on Gold and Platinum, Basic is the Free plan. */
export const partOf = (from: string): string => {
  if (from === "silver") return "every paid plan";
  if (from === "basic" || from === "free") return "the Free plan";
  const n = plansFrom(from).length;
  return n ? `the ${plansFromText(from)} plan${n > 1 ? "s" : ""}` : `the ${gateName(from)} plan`;
};

/** Task #701: a gate's short tag (a lock chip, a table cell): a Silver gate reads "Paid plans" (lib/alertCatalog TIER_LABEL, lib/forum BOARD_NAME), any
 *  other gate its plan name. */
export const gateTag = (from: string): string => (from === "silver" ? "Paid plans" : gateName(from));

/** Task #701: the plans on each access tier (auth tierOf; entitlements.TIER_OF on the server), lowest first: the forum has one board per tier. Here, not
 *  read from auth at load, so a test that mocks auth still loads the pages that name them (planNames701.test keeps the two equal). */
export const TIER_PLANS: Record<"basic" | "silver" | "gold", readonly PlanKey[]> = { basic: ["free"], silver: ["mfetf", "equity", "combined"], gold: ["gold", "platinum"] };

/** The names of a tier's plans on offer in words: "Mutual Fund + ETF", "Gold and Platinum". */
export const tierPlansText = (t: "basic" | "silver" | "gold"): string => {
  const xs = TIER_PLANS[t].filter(isOffered).map((k) => NAME[k]);
  return xs.length <= 1 ? xs.join("") : `${xs.slice(0, -1).join(", ")} and ${xs[xs.length - 1]}`;
};

/** Task #410: the name of the member's plan for a badge: the plan key when there is one, else the plan that keeps the tier's access (basic Free,
 *  silver Combined, gold Platinum: a demo preview, or a test that mocks the account). */
export const memberPlanName = (key: string | null | undefined, tier: string): string =>
  planName(key || (tier === "gold" ? "platinum" : tier === "silver" ? "combined" : "free"));
