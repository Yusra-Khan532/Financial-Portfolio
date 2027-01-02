// Task #660 (27 Dec 2026, C10): the one "New" tag of a feature inside a page. It shows for 14 days from the day the feature was added (lib/nav newSince,
// the rule of the menus, the Alerts page and the screens' cards: task #542 item 17) and then goes by itself, so no tag stays for ever.
import { newSince } from "../lib/nav";

/** The day each feature that carries a tag was added (India time). */
export const ADDED = {
  hideAmounts: "2026-12-11", aiCard: "2026-12-11", glossaryParts: "2026-12-11", assumptions: "2026-12-11", basketLog: "2026-12-11", seasonality: "2026-12-11",
  trackRecord: "2026-12-11", breadth: "2026-12-11", mapSets: "2026-12-11", traits: "2026-12-11", compareFigures: "2026-12-11", accountingChecks: "2026-12-11",
} as const;
export type Feature = keyof typeof ADDED;

export const tagShows = (of: Feature, now: number = Date.now()): boolean => newSince(ADDED[of], now);

/** "New" in the block's own style (`className`), or nothing once its 14 days are over. `quiet`: the words beside it are the accessible name. */
export function NewTag({ of, className, quiet }: { of: Feature; className: string; quiet?: boolean }) {
  return tagShows(of) ? <span className={className} aria-hidden={quiet || undefined}>New</span> : null;
}
