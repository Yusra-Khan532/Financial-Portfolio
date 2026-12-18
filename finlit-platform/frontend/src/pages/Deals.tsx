// Bulk & Block Deals moved to News & filings (task #727, Chinmay Jain, 14 Dec 2026), then to their own Markets page (task #751 E1, 18 Dec 2026):
// /markets/block-bulk-deals (pages/BlockBulkDeals.tsx; the desk newsFilings/DealsDesk.tsx; data lib/deals.ts, served by finlit/dealsapi.py). /deals,
// /news?desk=deals and /ipo?view=deals still open it, every filter in the address kept (q, side, kind, period, from, to, min, sort, dir, page, client).
import { Navigate, useLocation } from "react-router";
import { dealsRedirectTo } from "../lib/deals";

/** /deals: the Block and Bulk Deals page, every parameter kept. */
export function DealsRedirect() {
  const { search } = useLocation();
  return <Navigate to={dealsRedirectTo(search)} replace />;
}
