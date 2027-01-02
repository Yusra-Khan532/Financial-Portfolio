import type { ReactNode } from "react";
import { Link } from "react-router";
import { SHOW_PRICES } from "../lib/config";
import { Icon } from "../lib/icons";
import { gateName } from "../lib/planNames";
import { TIER, useUI, type Gate as PlanGate } from "../lib/ui";

/** Task #411: the Silver plan is gone; a Silver lock reads, and is drawn, as Gold. Task #959: so do the locks Equity Portfolio and Combined opened. */
export const shownTier = (tier: PlanGate): PlanGate => (tier === "silver" || tier === "equity" || tier === "combined" ? "gold" : tier);

/** Task #660 (27 Dec 2026, B2): what every lock's button says. Paid plans are still "Launching soon", so nothing can be unlocked today: the button asks for
 *  a message on the day the plan opens. With prices on (lib/config SHOW_PRICES) it says "Unlock with Gold" again. */
export const unlockText = (tier: PlanGate): string => { const n = TIER[shownTier(tier)]?.n ?? gateName(tier); return SHOW_PRICES ? `Unlock with ${n}` : `Tell me when ${n} opens`; };
export const unlockPaid = (): string => (SHOW_PRICES ? "Unlock with a paid plan" : "Tell me when paid plans open");

/** The one lock of the site (B2; there were six designs): the plan's tag with a lock, what is locked, what it holds, one button and "Compare plans". */
export function PlanLock({ tier, title, points, why, level = 2, children }: { tier: PlanGate; title: string; points?: readonly string[]; /** the sentence the plan page opens with */ why?: string; level?: 2 | 3 | 4; children?: ReactNode }) {
  const { upgrade } = useUI();
  const look = shownTier(tier), t = TIER[look] ?? { n: gateName(tier), ic: "crown", tc: "--t-gold" };
  return (
    <div className="lock-card" style={{ "--tc": `var(${t.tc})` } as React.CSSProperties}>
      <div className="lk-ic"><Icon name="lock" /></div>
      <span className={"tier " + look}><Icon name="lock" />{t.n} plan</span>
      <h4 aria-level={level}>{title}</h4>
      {children && <p>{children}</p>}
      {points && points.length > 0 && <ul>{points.map((p) => <li key={p}><Icon name="check" /><span>{p}</span></li>)}</ul>}
      <button type="button" className="btn primary" onClick={() => upgrade(tier, why ?? `${title} is part of ${t.n}.`)}>{unlockText(tier)} <Icon name={SHOW_PRICES ? "arrow" : "bell"} /></button>
      <span className="sub">{SHOW_PRICES ? "" : "Launching soon · "}<Link to="/plans">Compare plans</Link></span>
    </div>
  );
}
