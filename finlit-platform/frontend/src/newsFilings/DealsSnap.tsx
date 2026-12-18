// Task #727's Bulk & block deals snapshot (pack src/components/Rail.jsx), moved by task #751 E1 (Chinmay Jain, 16 Dec 2026: "Move bulk and block deals
// out of News and filings into a new Markets page") from the News & filings rail to the head of /markets/block-bulk-deals: bulk against block, each
// with its bought and sold totals as a bar, the three largest deals of the last 7 days, NSE's update time. The same markup, words and figures as the
// card had (GET /api/deals/summary for the last 7 days, NO_FILTERS); only its two buttons now act on this page: "All N →" goes to the full list below
// and a largest deal shows that stock's deals in it.
import type { UseQueryResult } from "@tanstack/react-query";
import type { DealSummary } from "../lib/deals";
import { cr0 } from "./model";
import { stampIn } from "./DealsDesk";

export function DealsSnap({ q, onAll, onDeal }: { q: UseQueryResult<DealSummary>; onAll: () => void; onDeal: (symbol: string) => void }) {
  const d = q.data, t = d?.totals;
  const sum = t ? ([["Bulk deals", t.byKind.bulk], ["Block deals", t.byKind.block]] as const) : [];
  return (
    <div className="fn-card fn-rc bbd751-snap">
      <div className="fn-rch" style={{ alignItems: "baseline" }}>
        <h2 className="fn-h3">Bulk &amp; block deals</h2>
        <button type="button" className="fn-lnk" onClick={onAll}>{t ? `All ${t.trades.toLocaleString("en-IN")} →` : "All deals →"}</button>
      </div>
      {q.isLoading && <p className="fn-p fn-f12 fn-t3" role="status">Loading the deals…</p>}
      {q.isError && <p className="fn-p fn-f12 fn-t2">The deals could not be loaded just now.</p>}
      {sum.map(([l, k]) => {
        const tot = k.buyCr + k.sellCr;
        return (
          <div key={l} className="fn-col bbd751-kind" style={{ gap: 6 }}>
            <div className="fn-rch fn-f12"><b className="fn-b6">{l}</b><span className="fn-num fn-t3">{k.trades.toLocaleString("en-IN")} trades</span></div>
            <span className="fn-bar2">{tot > 0 ? <><i style={{ width: (k.buyCr / tot) * 100 + "%", background: "var(--fn-pos)" }} /><i style={{ width: (k.sellCr / tot) * 100 + "%", background: "var(--fn-neg)" }} /></> : null}</span>
            <div className="fn-num fn-rch fn-f11"><span className="fn-pos">Bought {cr0(k.buyCr)}</span><span className="fn-neg">Sold {cr0(k.sellCr)}</span></div>
          </div>);
      })}
      {d && <div className="fn-sep bbd751-largest">
        <span className="fn-lbl">Largest this week</span>
        {d.largest.slice(0, 3).map((x) => (
          <button key={x.id} type="button" className="fn-mnr fn-mnr--60" onClick={() => onDeal(x.symbol)}>
            <span className={"fn-side " + (x.side === "buy" ? "fn-s-buy" : "fn-s-sell")}>{x.side === "buy" ? "Buy" : x.side === "sell" ? "Sell" : "—"}</span>
            <span className="fn-grow"><b className="fn-ell fn-f12 fn-b6">{x.symbol}</b><span className="fn-ell fn-f10 fn-t3">{x.client ?? "Client not published"}</span></span>
            <b className="fn-num fn-f125 fn-b6">{x.valueCr != null ? cr0(x.valueCr) : "—"}</b>
          </button>))}
        {!d.largest.length && <span className="fn-f12 fn-t3">No deals in the last 7 days.</span>}
      </div>}
      {d && <span className="fn-f10 fn-t3 bbd751-foot">NSE · updated {stampIn(d.coverage.lastUpdated)}</span>}
    </div>
  );
}
