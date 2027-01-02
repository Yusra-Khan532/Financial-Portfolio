// Task #961, fix 4: the open Prism examples, named on every locked Prism card, and the switch that opens one company's Prism cards to everyone.
import { Fragment, type ReactNode } from "react";
import { Link } from "react-router";
import { useOpenList, usePrismOpen } from "../lib/openAccess";
import { OpenAccess } from "./Gate";

/** "See a full Prism report for Reliance Industries, HDFC Bank, Infosys, ITC or Sun Pharma.", each name a link. Nothing until the list is known. */
export function OpenPrismLine() {
  const open = useOpenList().data?.prism ?? [];
  if (!open.length) return null;
  return (
    <p className="op961">See a full Prism report for {open.map((c, i) => (
      <Fragment key={c.symbol}>{i > 0 && (i === open.length - 1 ? " or " : ", ")}<Link to={`/prism/${encodeURIComponent(c.symbol)}`}>{c.name}</Link></Fragment>))}.</p>
  );
}

/** The Prism cards of one company: open to everyone when the company is on the open list. Only these cards; the rest of its report follows the plan. */
export function PrismAccess({ symbol, children }: { symbol: string; children: ReactNode }) {
  return <OpenAccess.Provider value={usePrismOpen(symbol)}>{children}</OpenAccess.Provider>;
}
