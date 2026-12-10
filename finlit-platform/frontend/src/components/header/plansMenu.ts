// Task #553 (HEADER-SPEC "Plans", header-menus.json "pricing"): the header's Plans menu, read from the one plan and price source (landing/goliveData.js),
// never a copied number. The data (about 64 KB) is not in the first download: it loads the first time the Plans menu is about to open (a hover on its
// button, a click, the phone menu's Plans section), and the menu shows its rows as soon as it is in.
// While SHOW_PRICES (lib/config.ts) is false every paid plan reads "Launching soon · N of <total> tools" (the total is PLANS.n, never typed); with it true, "₹… + GST billed yearly" and "₹…/mo".
import type { PlanKey } from "../../lib/auth";
import { SHOW_PRICES } from "../../lib/config";
import { capFirst } from "../../lib/dots";

type GoLive = typeof import("../../landing/goliveData.js");
export type PlanRow = { key: PlanKey; name: string; tools: number; yearly: number };
export type PlansInfo = { total: number; standard: PlanRow[]; oneNeed: PlanRow[] };

/** goliveData's plans in its own order (PLANS.P: Free, Mutual Fund + ETF, Equity Portfolio, Gold, Platinum), each with its plan key. */
const ORDER: PlanKey[] = ["free", "mfetf", "equity", "gold", "platinum"];

/** The plan rows from the plan data: tool counts from PLANS.cnt; the combined plan's count as the landing page's table counts it (golive.js: every row
 *  its sixth value opens, "N" and "A" not), its name and price from COMBINED. */
export function plansFrom({ PLANS, COMBINED }: Pick<GoLive, "PLANS" | "COMBINED">): PlansInfo {
  const row = (i: number): PlanRow => ({ key: ORDER[i], name: PLANS.P[i][0], tools: PLANS.cnt[i], yearly: PLANS.P[i][4]?.y ?? 0 });
  let combined = 0;
  PLANS.G.forEach((g) => g.rows.forEach((r) => { if (r.v[5] !== "N" && r.v[5] !== "A") combined++; }));
  return {
    total: PLANS.n,
    standard: [row(0), row(3), row(4)],
    oneNeed: [row(1), row(2), { key: "combined", name: COMBINED.head[0], tools: combined, yearly: COMBINED.y }],
  };
}

let cache: PlansInfo | null = null;
let pending: Promise<PlansInfo> | null = null;
/** The plan rows, loaded once (the first call starts the download; later calls share it). */
export function loadPlans(): Promise<PlansInfo> {
  if (cache) return Promise.resolve(cache);
  pending ??= import("../../landing/goliveData.js").then((m) => (cache = plansFrom(m)));
  return pending;
}
export const plansNow = (): PlansInfo | null => cache;

const inr = (n: number) => "₹" + Math.round(n).toLocaleString("en-IN");
/** "18 of <total> tools", or "all <total> tools" for the plan that has every tool; the total is the data's PLANS.n. */
const toolsText = (r: PlanRow, total: number) => (r.tools >= total ? `all ${total} tools` : `${r.tools} of ${total} tools`);

/** The row's line, shown in the menu's footer line while the row is hovered or focused (header-menus.json `sub`). */
export function planLine(r: PlanRow, info: PlansInfo, prices: boolean = SHOW_PRICES): string {
  const tools = toolsText(r, info.total);
  if (r.key === "free") return `Free for good · ${capFirst(tools)}`;
  if (r.key === "combined") {
    const apart = info.oneNeed.filter((x) => x.key !== "combined").reduce((n, x) => n + x.yearly, 0);
    return (prices ? `${inr(r.yearly)} + GST billed yearly, ${inr(apart - r.yearly)} less than the two apart` : "Launching soon; both one-area plans for less") + ` · ${capFirst(tools)}`;
  }
  return (prices ? `${inr(r.yearly)} + GST billed yearly` : "Launching soon") + ` · ${capFirst(tools)}`;
}
/** The price at the row's right edge with prices on ("₹458/mo", Free "₹0"); nothing while prices are hidden. */
export const planMeta = (r: PlanRow, prices: boolean = SHOW_PRICES): string => (!prices ? "" : r.key === "free" ? "₹0" : `${inr(r.yearly / 12)}/mo`);
/** The Plans menu's one-liner (Header.dc.html). */
export const plansLine = (prices: boolean = SHOW_PRICES): string =>
  prices ? "Start free; pay yearly, shown per month before GST. Payments open soon." : "Free works today. Paid plans, and their prices, arrive at launch.";
