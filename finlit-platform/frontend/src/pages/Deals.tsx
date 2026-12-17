// Bulk & Block Deals moved to News & filings (task #727, Chinmay Jain, 14 Dec 2026: "remove it from IPO section and add here", with the team's News &
// filings pack): the deals desk is /news?desk=deals (newsFilings/DealsDesk.tsx; data lib/deals.ts, served by finlit/dealsapi.py). /deals and
// /ipo?view=deals still open it, every filter in the address kept (q, side, kind, period, from, to, min, sort, dir, page, client).
import { Navigate, useLocation } from "react-router";
import { dealsRedirectTo } from "../lib/deals";

/** /deals: the deals desk of News & filings, every parameter kept. */
export function DealsRedirect() {
  const { search } = useLocation();
  return <Navigate to={dealsRedirectTo(search)} replace />;
}
