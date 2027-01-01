import { createContext, useContext, type ReactNode } from "react";
import { Link } from "react-router";
import { SHOW_PRICES } from "../lib/config";
import { Icon } from "../lib/icons";
import { planName } from "../lib/planNames";
import { TIER, useUI, type Gate as PlanGate } from "../lib/ui";
import { PlanButton } from "./PlanButton";

/** True on the page of a free example company: the server already sent everything, so nothing on it is locked. */
export const OpenAccess = createContext(false);

/** Task #411 (the team's 27 Nov list, bug 1): the Silver plan is gone; a Silver gate reads as Gold (lib/planNames), so it is drawn as Gold too, with
 *  Gold's colour and crown, never the retired Silver medal and grey. The gate itself is unchanged (who it opens for is lib/ui's has()). */
export const shownTier = (tier: PlanGate): PlanGate => (tier === "silver" ? "gold" : tier);

/** Locks content the current plan doesn't include. In production the API never sends locked
 *  data; this overlay is what users see in its place. */
export function Gate({ tier, title, points, more, children }: { tier: PlanGate; title: string; points: string[]; /** One more line under the card's button. */ more?: ReactNode; children: ReactNode }) {
  const { has } = useUI();
  const open = useContext(OpenAccess);
  const locked = !open && !has(tier);
  const look = shownTier(tier), t = TIER[look] ?? { n: planName(tier), ic: "crown", tc: "--t-gold" };   // task #410: a gate a mocked or older table does not name reads its plan name
  return (
    <div className={"gate" + (locked ? " is-locked" : "")}>
      <div inert={locked || undefined}>{children}</div>
      <div className="lock" style={{ "--tc": `var(${t.tc})` } as React.CSSProperties}>
        <div className="lock-card">
          <div className="lk-ic"><Icon name="lock" /></div>
          {/* task #542 R3 and item 16: a plan tag carries a lock, never a crown */}
          <span className={"tier " + look}><Icon name="lock" />{t.n} plan</span>
          <h4 aria-level={2}>{title}</h4>
          <ul>{points.map((p) => <li key={p}><Icon name="check" /><span>{p}</span></li>)}</ul>
          {/* task #542 follow-up: the card's one action is the main (primary) button, so dark mode keeps its green fill; as a plain .btn the dark theme's
              .btn:not(.primary) rule painted it the card's own colour */}
          <PlanButton tier={tier} feature={title.replace(/^Unlock /, "")} arrow />
          <span className="sub">{!SHOW_PRICES && "Pricing at launch · "}<Link to="/plans">Compare plans</Link></span>
          {more}
        </div>
      </div>
    </div>
  );
}

export function TierChip({ tier }: { tier: PlanGate }) {
  return <span className={"tier " + shownTier(tier)}>{TIER[tier]?.n ?? planName(tier)}</span>;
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
  return usePlanLocked(tier) ? <span className={"tier " + shownTier(tier)}><Icon name="lock" />{TIER[tier]?.n ?? planName(tier)}</span> : null;
}
