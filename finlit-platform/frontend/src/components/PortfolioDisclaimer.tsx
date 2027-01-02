// Task #634 (team, 10 Dec 2026: "why disclamer is written twice it shall be like dashboard"): the portfolio pages' Disclaimer was a fold titled
// "Disclaimer" holding a box titled "Disclaimer" again. It is now one drop-down, the dashboard's (the Mutual fund screener's box, DiscDrop): the
// "Disclaimer" tag, the lead line always in view and "Details"; open, the page's own text word for word, who FinLit is, and the legal links.
import type { ReactNode } from "react";
import { Link } from "react-router";
import { COMPANY } from "../content/site";
import { DiscDrop } from "./DiscDrop";

const TEXT = {
  equity: "This page describes the shares in your list using Prism Fundamental scores, technical trend scores and past prices. The scores are calculated from many parameters, and not all of them are shown here. Until you add quantities, every share counts the same, so the figures describe the list, not your actual holdings. Prices and scores can be delayed or change after this page was worked out. Nothing here is investment advice, a recommendation to buy, sell or hold any share, or a prediction of future returns. Investments in the securities market are subject to market risks; please check the details and consult a registered adviser before you invest.",
  mf: "This page describes your mutual funds using FinLit's Mutual Fund Score, the funds' published NAVs and the fund houses' monthly portfolio files. Holdings are published once a month and may have changed since; NAVs and scores can be delayed. The scores are calculated from many parameters, and not all of them are shown here. Until you add units, every fund counts the same, so the figures describe the list, not your actual investment. Past performance does not guarantee future returns. Nothing here is investment advice or a recommendation to buy, sell or hold any fund or share. Mutual fund investments are subject to market risks; read all scheme-related documents carefully.",
  etf: "Information only, not investment advice. Prices are NSE closing prices; NAV, costs and fund houses are from AMFI; holdings are from each fund house's monthly portfolio file. Returns are price returns: dividends are not included. Until you add quantities, every ETF counts the same, so the figures describe the list, not your actual holdings. Nothing on this page is a recommendation to buy, sell or hold any ETF.",
} as const;

/** The lead line, in view while the drop-down is closed (the dashboard's). */
export const PORTFOLIO_DISC_LEAD = "Information only, not investment advice.";

/** The Disclaimer drop-down at the end of a portfolio page, once (task #634: the dashboard's box). `children` (task #391, developer file 41 v4 E2): a
 *  page's own disclaimer paragraphs (All my investments); without it, the kind's text. `fold`: the open state the page keeps for the visit. */
export function PortfolioDisclaimer({ kind = "all", children, fold }: { kind?: keyof typeof TEXT | "all"; children?: ReactNode; fold?: { open: boolean; onOpen: (open: boolean) => void } }) {
  return (
    <DiscDrop className="pgb-disc" tag="h2" lead={PORTFOLIO_DISC_LEAD} fold={fold}>
      {children ?? (kind !== "all" ? <p>{TEXT[kind]}</p> : null)}
      <p>{COMPANY.disclaimer}</p>
      <p><Link to="/legal/disclosures">Research disclosures</Link> · <Link to="/legal/terms">Terms</Link></p>
    </DiscDrop>
  );
}
