// Bulk & block deals, /deals (task #752 F-2). The News & filings pack of 17 Dec 2026 takes the deals off /news ("no bulk/block deals", 01 §C), so
// they have their own page again, as before task #727: the same desk (newsFilings/DealsDesk.tsx: NSE's bulk, block and short-selling deals, each
// trade counted once, GET /api/deals and /api/deals/summary), its filters in the address. The old addresses /ipo?view=deals and /news?desk=deals
// lead here with their filters (lib/deals.ts dealsRedirectTo). Describes what was traded; never advises.
import { Navigate, useLocation } from "react-router";
import { dealsRedirectTo } from "../lib/deals";
import { useDocTitle } from "../lib/title";
import { DealsDesk } from "../newsFilings/DealsDesk";
import "../newsFilings/news-filings.css";
import "../styles/news660ab.css";

export const DEALS_NOTE = "Deals as NSE published them, each trade counted once. Information only, not investment advice.";

export function DealsPage() {
  useDocTitle("Bulk and block deals", "NSE's bulk, block and short-selling deals: who traded, how much and at what price, each trade counted once, with the most active shares and clients.");
  return (
    <div className="wrap fn-root fn-page">
      <div className="fn-main" id="fn-main">
        <section className="fn-intro">
          <div className="fn-intro__l">
            <h1 className="ui-title fn-h1">Bulk &amp; block deals</h1>
            <p className="fn-lead">Large trades NSE reports each day: bulk deals, block deals and short selling, each trade counted once.</p>
          </div>
        </section>
        <DealsDesk />
        <p className="fn-card fn-disc">{DEALS_NOTE}</p>
      </div>
    </div>
  );
}

/** An old address of the deals (/ipo?view=deals&…, /news?desk=deals&…): /deals with the same filters. */
export function DealsRedirect() {
  const { search } = useLocation();
  return <Navigate to={dealsRedirectTo(search)} replace />;
}
