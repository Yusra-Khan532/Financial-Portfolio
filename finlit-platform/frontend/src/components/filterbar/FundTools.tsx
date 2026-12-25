// Task #656 ("New layout, top to bottom", 1. Header card): the fund pages' tool tabs, "All funds · Mutual Fund Score screener · Compare · ETFs ·
// SIP Pulse", the current one marked, and the data status chip under them, e.g. "NAVs of 11 Dec 2026 for all 14,061 schemes · AUM: Nov 2026 month-end"
// (as the Advanced stock screener's "Prism scores 12 Dec 2026 · Prices of the 11 Dec close").
import type { ReactNode } from "react";
import { Link, useLocation } from "react-router";
import { tabClass } from "../ui";

export const FUND_TOOLS: { to: string; label: string }[] = [
  { to: "/funds", label: "All funds" },
  { to: "/fund-score-screener", label: "Mutual Fund Score screener" },
  { to: "/funds/compare", label: "Compare" },
  { to: "/etfs", label: "ETFs" },
  { to: "/sip-pulse", label: "SIP Pulse" },
];

/** `wait` (task #918): the chip is still on its way; its room is kept with a stand-in of the usual length, because on most widths it takes a line of its own. */
export function FundTools({ chip, wait }: { chip?: ReactNode; wait?: string }) {
  const { pathname } = useLocation();
  const here = pathname.replace(/\/+$/, "") || "/";
  return (
    <div className="fb-tools">
      <nav className="ui-tabs fb-tabs" aria-label="Fund tools">
        {FUND_TOOLS.map((t) => <Link key={t.to} to={t.to} className={tabClass("fb-tab")} aria-current={here === t.to ? "page" : undefined}>{t.label}</Link>)}
      </nav>
      {chip && <p className="fb-chip"><i aria-hidden="true" />{chip}</p>}
      {!chip && wait && <p className="fb-chip room-kept" aria-hidden="true"><i />{wait}</p>}
    </div>);
}
