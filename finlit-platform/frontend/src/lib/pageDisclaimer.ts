// Tasks #593 and #627 (team, 7 and 8 Dec 2026): "add disclaimer at every page of every feature, it shall be in a drop box just like we have in mutual
// fund" / "Add disclaimer dropdown box in every page just like we have in mutual funds". The layout draws one Disclaimer drop-down (components/
// PageDisclaimer.tsx, the Mutual fund screener's look, styles/task373.css) under every feature page; this file says which pages get one and what it says.
// A page that draws its own disclaimer (the Mutual fund and ETF pages, DCF, the SIP / XIRR / ratio calculators, the portfolio pages, Prism, the Lab)
// marks it with data-own-disc and the layout's copy hides itself (styles/pagedisc593.css), so a page never shows two.
// The wording only describes: what the page is (information), who FinLit is (not registered with SEBI or AMFI) and the limits of the data. No advice.
import { COMPANY } from "../content/site";
import { AMFI_RISK_LINE } from "./amfiRisk";

export type PageDisc = { id: string; lead: string; points: string[] };

/** Pages that are not a feature: the home page, sign-in, account and admin pages, the company, plans, help, legal and blog pages. */
const NOT_FEATURE = [/^\/$/, /^\/(login|unsubscribe|verify-email|forgot-password|reset-password|account|console|admin)(\/|$)/,
  /^\/(plans|pricing|faq|services|about|mcp|why-we-exist|leadership-label|contact|feedback|status|browser-extension|blog)(\/|$)/, /^\/legal(\/|$)/];

/** The site's fixed disclaimer: the line every feature page's Disclaimer drop-down leads with (Global Desk Part 16, task #645: the one source the
 *  world pages print it from; backend/finlit/world/wording.py DISCLAIMER is the server's copy, held equal by backend/tests/test_world_wording.py). */
export const FIXED_DISCLAIMER = "Information only, not investment advice.";
const INFO = FIXED_DISCLAIMER;

/** A page's own disclaimer, ending with the fixed one verbatim (it is added when the text does not already hold it, or when there is no text). */
export function withFixed(text?: string | null): string {
  const t = (text ?? "").trim();
  return t.includes(FIXED_DISCLAIMER) ? t : `${t} ${FIXED_DISCLAIMER}`.trim();
}
const WHO = COMPANY.disclaimer;
const LIMITS = "Market data may be delayed. Past performance does not indicate future results.";

/** Each feature section's own sentence, chosen by the address (first match wins); every box also says who FinLit is and the limits of the data. */
const SECTIONS: { id: string; test: RegExp; lead?: string; say: string }[] = [
  { id: "funds", test: /^\/(funds|fund-score-screener|methodology\/mf-score|sip-pulse|etfs)(\/|$)/, lead: AMFI_RISK_LINE,
    say: "Fund and ETF figures describe past NAVs, prices, costs and holdings from AMFI, the exchanges and each fund house's own disclosures. Scores and ranks compare past data; they are not a forecast and not a recommendation." },
  { id: "learn", test: /^\/(learn|glossary)(\/|$)/,
    say: "Lessons and definitions explain how an idea works, with past examples. They are not trading advice. Futures and options carry high risk, and losses can be larger than the money first put in." },
  { id: "tools", test: /^\/(tools|eps-calculator|sip-calculator|xirr-calculator|sharpe-ratio-calculator|sortino-ratio-calculator|dcf|reverse-valuation)(\/|$)/,
    say: "Calculators work out figures from the numbers you enter and the assumptions shown on the page. The results depend on those inputs; they are not a forecast and not a recommendation." },
  { id: "ipo", test: /^\/(ipo|deals)(\/|$)/,
    say: "IPO details come from the offer documents and the exchanges' notices; subscription figures change through the day, and the offer document has the full terms." },
  { id: "markets", test: /^\/(markets|macro|commodities|fii-dii|news|world|sectors|sector-rotation|outlook|results|concalls|documents|timeline)(\/|$)/,
    say: "Market, flow, economic and news figures come from the sources named on the page, as of the time shown there. Readings, scores and signals describe the data; they are not a forecast and not a recommendation." },
  { id: "forum", test: /^\/forum(\/|$)/,
    say: "Posts are the views of the members who write them, not FinLit's, and are not investment advice." },
  { id: "mine", test: /^\/(dashboard|watchlist|alerts|my-investments|holdings|mf-portfolio|etf-portfolio|portfolio)(\/|$)/,
    say: "Your lists, alerts and holdings are worked out from what you entered and the latest prices we have. Figures describe the data; they are not a recommendation." },
  { id: "research", test: /^\//,
    say: "Scores, ranks, screens and reports describe companies' reported and past market data. They are not a forecast and not a recommendation to buy, sell or hold." },
];

/** The disclaimer box for an address, or null where the page is not a feature page. */
export function disclaimerFor(pathname: string): PageDisc | null {
  const path = pathname.replace(/\/+$/, "") || "/";
  if (NOT_FEATURE.some((r) => r.test(path))) return null;
  const s = SECTIONS.find((x) => x.test.test(path))!;
  return { id: s.id, lead: s.lead ?? INFO, points: [s.say, WHO, LIMITS] };
}
