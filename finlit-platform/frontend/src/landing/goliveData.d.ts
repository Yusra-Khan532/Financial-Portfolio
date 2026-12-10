// Task #407: types for ./goliveData.js (the landing page's areas and tools, plans and recordings, from the go-live pack).
/** [icon, name, plan, line, parts, note, path, added, ownModel, tiles]; `added` is the day the tool was added (IST, "2026-11-29") or null: its New tag
 *  shows for 14 days from it (lib/nav newSince, task #542 line 32) */
export type GoLiveTool = [string, string, string, string, string[], string, string, string | null, boolean, [string, string, string][] | null];
export const AREAS: { id?: string; name: string; line: string; tools: GoLiveTool[] }[];
/** `v`: one value per plan in PLANS.P order, then the combined plan's (task #411). */
export type GoLivePlanRow = { n: string; line: string; k?: string; /** the day the row's tool was added, for its New tag (newSince) */ added?: string | null; usp?: boolean; v: string[]; ao?: string; subs: { n: string; line: string; v: string[]; ao?: string }[] };
export const PLANS: {
  /** [name, price text, colour, note, { y: yearly price in rupees } | null] */
  P: [string, string, string, string, { y: number } | null][];
  G: { id: string; name: string; line: string; addon?: boolean; rows: GoLivePlanRow[] }[];
  /** task #550: worked out from G's rows when the module loads (inPlan), never typed */
  cnt: number[]; n: number; AP?: Record<string, string>;
};
/** Task #550: a plan has a tool when its row's value is not "N" (not in the plan) or "A" (an add-on). */
export function inPlan(v: string): boolean;
/** Task #550: the landing page's heading figures, from AREAS: the number of areas and of tools, and a count in words ("Six"). */
export const AREA_COUNT: number;
export const TOOL_COUNT: number;
export function countWord(n: number): string;
export function roundedCount(n: number): string;
export const CLIPS: Record<string, string>;
/** Task #410: the combined plan (Equity Portfolio + Mutual Fund + ETF): its yearly price and the extras it adds from Gold ([name, line]). */
/** Task #411: `head`: the name and colour of its column in the landing page's table. */
export const COMBINED: { head: [string, string]; y: number; extras: [string, string][] };
