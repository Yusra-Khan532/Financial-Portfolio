// Task #660 (G4): the page's own main figures on the right side of its title card, on a computer of 1280 px or wider (it was empty there). Nothing is drawn on a
// phone or a tablet. A figure still loading keeps its room, so the card does not move; a figure that does not exist is left out, never 0.
import type { ReactNode } from "react";
import { useMedia } from "./header/shared";
import { realValue } from "../lib/pageHeader";
import "../styles/headFigures660.css";

export type HeadFigure = { label: string; /** undefined: loading; null: there is none */ value: string | null | undefined; tone?: "up" | "down"; title?: string };
export const HEAD_WIDE = "(min-width: 1280px)";
export const useHeadWide = () => useMedia(HEAD_WIDE);

export function HeadFigures({ items, action }: { items: HeadFigure[]; action?: ReactNode }) {
  const wide = useHeadWide(), shown = items.filter((x) => x.value === undefined || realValue(x.value));
  if (!wide || (!shown.length && !action)) return null;
  return (
    <div className="hf660" data-testid="head-figures">
      {shown.length > 0 && <dl aria-label="Main figures">{shown.map((x) => (
        <div key={x.label} className={x.value === undefined ? "hf660-wait" : undefined} aria-hidden={x.value === undefined || undefined}>
          <dt title={x.title}>{x.label}</dt><dd className={x.tone}>{x.value ?? "0,000"}</dd></div>))}</dl>}
      {action}
    </div>
  );
}
