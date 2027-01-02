// Task #958: the door to the Add alert button. The pages that show it load its code only when the feature is open, so nothing is added to them while it is off.
import { Suspense, useMemo, type ComponentProps } from "react";
import { lazyPage as lazy } from "../lib/resilience";
import { useAlertsV2 } from "./open";
import { usePage } from "./data";

const Button = lazy(() => import("./AddAlertButton").then((m) => ({ default: m.AddAlertButton })));
export const AddAlertButton = (p: ComponentProps<typeof Button>) => <Suspense fallback={<button type="button" className={p.className} disabled>{p.small ? "" : "Add alert"}</button>}><Button {...p} /></Suspense>;
export { useAlertsV2 };

/** The member's price levels on this share that are on, for the dashed lines of the company chart. Empty while the feature is closed. */
export type PriceLevel = { value: number; text: string };
const NONE: PriceLevel[] = [];
export function usePriceLevels(code: string): PriceLevel[] {
  const rules = usePage().data?.rules;
  return useMemo(() => {
    const got = rules?.filter((r) => r.status === "on" && r.kind === "stock" && r.code === code && r.value != null && (r.alert === "price_above" || r.alert === "price_below")).map((r) => ({ value: r.value!, text: r.label }));
    return got?.length ? got : NONE;
  }, [rules, code]);
}
