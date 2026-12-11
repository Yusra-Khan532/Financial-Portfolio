// Small pieces the Sector Pulse pages share: the state chip, a locked block and a blank that says why. Styles: styles/sectors.css (sx-).
import type { ReactNode } from "react";
import { Icon } from "../../lib/icons";
import { TIER, useUI, type Plan } from "../../lib/ui";
import { stateClass, stateWord } from "../../lib/sectors";
import "../../styles/sectors.css";
import { capFirst } from "../../lib/dots";

/** The state as a coloured chip; the word is always written, so colour is never the only signal. */
export function StateChip({ state, big, extra, word }: { state: string | null | undefined; big?: boolean; extra?: string; word?: string }) {
  return <span className={`sx-chip ${stateClass(state)}${big ? " big" : ""}`}>{word ?? stateWord(state) ?? "No reading"}{extra ? ` · ${capFirst(extra)}` : ""}</span>;   // `word`: a shorter form for a table cell (the rest is written under the chip)
}

/** A figure the plan does not include: said in words, with the plan that opens it. Never an empty cell. */
export function LockedBlock({ plan, title, children, name }: { plan: Plan; title: string; children?: ReactNode; name?: string }) {
  const { upgrade } = useUI();
  const t = { ...TIER[plan], n: name ?? TIER[plan].n };   // `name`: the plan's name as the page words it (task #333: Silver is retired, the sector pages say Platinum)
  return (
    <div className="sx-lock" role="note">
      <b><Icon name="lock" inline /> {title}</b>
      <p>{children}</p>
      <button type="button" className="btn" onClick={() => upgrade(plan, `${title} is part of the ${t.n} plan.`)}>See {t.n}</button>
    </div>
  );
}

/** A section with nothing to show: the reason, and where to go. */
export function Blank({ title, reason, children }: { title: string; reason: string; children?: ReactNode }) {
  return (
    <section className="sx-blank" role="status">
      <h2>{title}</h2>
      <p>{reason}</p>
      {children}
    </section>
  );
}

