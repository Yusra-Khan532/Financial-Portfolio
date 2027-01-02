import { createContext, useContext, type ReactNode } from "react";
import { Icon } from "../lib/icons";
import { gateName } from "../lib/planNames";
import { PlanLock, shownTier } from "./PlanLock";
import { TIER, useUI, type Gate as PlanGate } from "../lib/ui";

/** True on the page of a free example company: the server already sent everything, so nothing on it is locked. */
export const OpenAccess = createContext(false);

export { shownTier };

/** Locks content the current plan doesn't include. In production the API never sends locked
 *  data; this overlay is what users see in its place. */
export function Gate({ tier, title, points, more, children }: { tier: PlanGate; title: string; points: string[]; /** One more line under the card's button. */ more?: ReactNode; children: ReactNode }) {
  const { has } = useUI();
  const open = useContext(OpenAccess);
  const locked = !open && !has(tier);
  const look = shownTier(tier), t = TIER[look] ?? { n: gateName(tier), ic: "crown", tc: "--t-gold" };   // task #410: a gate a mocked or older table does not name reads its plan name
  return (
    <div className={"gate" + (locked ? " is-locked" : "")}>
      <div inert={locked || undefined}>{children}</div>
      <div className="lock" style={{ "--tc": `var(${t.tc})` } as React.CSSProperties}>
        <PlanLock tier={tier} title={title} points={points} more={more} />
      </div>
    </div>
  );
}

export function TierChip({ tier }: { tier: PlanGate }) {
  return <span className={"tier " + shownTier(tier)}>{TIER[tier]?.n ?? gateName(tier)}</span>;
}

/** Task #542 item 16: true when what a plan tag labels is locked for this reader (the rule of Gate and LockTier: not the free example company, and a
 *  plan the reader does not have). Every plan tag on a tool asks this, so a member whose plan includes the tool never sees "Gold" on it. */
export function usePlanLocked(tier: PlanGate | null | undefined): boolean {
  let ui: ReturnType<typeof useUI> | null = null;
  // eslint-disable-next-line react-hooks/rules-of-hooks -- called once on every render; the try only catches a missing provider
  try { ui = useUI(); } catch { ui = null; }   // a part a test renders on its own has no plan: it reads as a visitor's
  const open = useContext(OpenAccess);
  return !!tier && !open && !(typeof ui?.has === "function" && ui.has(tier));   // no plan to ask (a test's partial mock): read as a visitor's
}

/** Task #502 (dev pack 44, R8: "Show tier labels only where something is locked"): the company report's plan label, drawn only when what it labels is
 *  locked for this reader, with the same rule as Gate (not the free example company, and a plan the reader does not have). Who sees what is unchanged. */
export function LockTier({ tier }: { tier: PlanGate }) {
  // task #542 item 16: the tag carries a lock, since it is only ever drawn on something locked
  return usePlanLocked(tier) ? <span className={"tier " + shownTier(tier)}><Icon name="lock" />{TIER[tier]?.n ?? gateName(tier)}</span> : null;
}
