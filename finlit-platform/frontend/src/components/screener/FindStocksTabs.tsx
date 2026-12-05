// The "Find stocks" pages as tabs (task #64, handover 11 Nov): Stock screener · Advanced stock screener (Gold) · Query builder (task #283: the Basic stock screener is retired).
// Each page is its own plan, so there is no Basic | Advanced switch on a page: the tabs move between the pages.
import { Link, useLocation } from "react-router";
import { offeredTo } from "../../lib/nav";
import { useIsGold } from "../../lib/planGate";
import { usePlanLocked } from "../Gate";
import "../../styles/presets.css";

const TABS: { to: string; label: string; plan?: "SILVER" | "GOLD" }[] = [   // free is the default: only Silver and Gold are marked
  { to: "/screener", label: "Stock screener" },
  { to: "/advanced-score-screener", label: "Advanced stock screener", plan: "GOLD" },
  { to: "/query-builder", label: "Query builder" },
];

/** `bare`: no "Find stocks" label of its own, for a page whose head already says it (the Stock screener, file 04). */
export function FindStocksTabs({ bare = false }: { bare?: boolean }) {
  const { pathname } = useLocation();
  const gold = useIsGold();
  // task #542 item 16: a tab's plan tag only for a reader whose plan does not include it
  const locked = { SILVER: usePlanLocked("silver"), GOLD: usePlanLocked("gold") };
  return (
    <nav className={"fst" + (bare ? " fst-bare" : "")} aria-label="Find stocks">
      {!bare && <span className="fst-k">Find stocks</span>}
      {TABS.filter(offeredTo(gold)).map((t) => {
        const on = pathname === t.to || pathname === t.to + "/";
        return <Link key={t.to} to={t.to} className={"fst-t" + (on ? " on" : "")} aria-current={on ? "page" : undefined}>{t.label}{t.plan && locked[t.plan] && <i className={"fst-p " + t.plan.toLowerCase()}>{t.plan}</i>}</Link>;
      })}
    </nav>
  );
}
