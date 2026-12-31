// Task #751 E1 (Chinmay Jain, 16 Dec 2026, the change spec: "Move bulk and block deals out of News and filings into a new Markets page"): the page
// "Block and Bulk Deals" at /markets/block-bulk-deals, in the Markets menu. It shows what News & filings showed, from the same source and the same
// components, with no new data logic: the snapshot card that was in the News & filings rail (newsFilings/DealsSnap.tsx: bulk against block with the
// bought and sold totals, "Largest this week") and, under it, the full list that its "All N →" opened (newsFilings/DealsDesk.tsx: every trade with
// its filters, CSV, most active shares and clients, a client's card, anchor lock-ins). /news?desk=deals, /deals and /ipo?view=deals lead here with
// their filters (lib/deals.ts dealsRedirectTo). Describes what was traded; never advises.
import { useEffect } from "react";
import { Link, useSearchParams } from "react-router";
import { filtersFromParams, NO_FILTERS, paramsFromFilters, useDealSummary } from "../lib/deals";
import { useDocTitle } from "../lib/title";
import { LIST_PHONE } from "../components/listpage/ListPage";
import { useMedia } from "../components/header/shared";
import { DealsDesk } from "../newsFilings/DealsDesk";
import { HeadFigures } from "../components/HeadFigures";
import { dealFigures } from "../lib/headFigures";
import { DealsSnap } from "../newsFilings/DealsSnap";
import "../newsFilings/news-filings.css";
import "../styles/news660ab.css";   // task #752: the deals pack's action-green buttons (task #660 AB), loaded before by the old News & filings page
import "../styles/block-bulk-deals751.css";

export const DEALS_DISCLAIMER = "Deals as NSE published them. Information only, not investment advice.";

const toList = () => document.getElementById("fn-dl-h")?.scrollIntoView({ behavior: "smooth", block: "start" });

export function BlockBulkDealsPage() {
  useDocTitle("Block and Bulk Deals", "NSE's bulk and block deals, each trade counted once: bought and sold by kind, the largest deals this week, and every trade with its client, price, value and share of the company.");
  const sum = useDealSummary(NO_FILTERS);
  const [sp, setSp] = useSearchParams();
  // the page opens at its top; a shared link with filters opens at the list it filters
  useEffect(() => { if ([...sp.keys()].length) window.setTimeout(toList, 0); }, []);  // eslint-disable-line react-hooks/exhaustive-deps
  const onDeal = (symbol: string) => { setSp(paramsFromFilters({ ...filtersFromParams(sp), q: symbol, client: "", page: 1 }), { replace: false }); window.setTimeout(toList, 0); };
  const phone = useMedia(LIST_PHONE);   // task #660 (F1): on a phone the list comes first, under its own title; the snapshot follows it
  return (
    <div className="wrap fn-root fn-page bbd751">
      <main className="fn-main" id="fn-main">
        {!phone && <section className="fn-intro">
          <div className="fn-intro__l">
            <nav aria-label="Breadcrumb" className="fn-crumbs"><Link to="/">Home</Link><span aria-hidden="true">›</span><Link to="/markets">Markets</Link><span aria-hidden="true">›</span><span className="fn-here">Block and Bulk Deals</span></nav>
            <h1 className="ui-title fn-h1">Block and Bulk Deals</h1>
            <p className="fn-lead">NSE's bulk, block and short-selling deals, each trade counted once: who bought and sold, how much, and how the share has moved since.</p>
          </div>
          <HeadFigures items={dealFigures(sum)} />
        </section>}
        {!phone && <DealsSnap q={sum} onAll={toList} onDeal={onDeal} />}
        <DealsDesk />
        {phone && <DealsSnap q={sum} onAll={toList} onDeal={onDeal} />}
        <p className="fn-card fn-disc">{DEALS_DISCLAIMER}</p>
      </main>
    </div>
  );
}
