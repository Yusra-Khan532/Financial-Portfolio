// Task #727: the pack's top bar (src/components/Mast.jsx) inside the site's layout. The site header already draws the logo, the site search, the
// theme switch and Sign in, so they are not drawn twice (pack README, "Never show two headers"): this bar keeps the desk switch (Filings · Bulk &
// block deals · Market news, each with its real count), the "Live · N new" chip and the LATEST ticker of filings worth a look (pauses on hover or
// focus, with its own pause button; each item opens its drawer). Task #751 E1: "Bulk & block deals" keeps its place and count and opens the deals'
// own Markets page (/markets/block-bulk-deals).
import type { View } from "./NewsFilingsPage";
import { groupColor } from "./model";
import { dealsHref } from "../lib/deals";

const nf = (n: number) => n.toLocaleString("en-IN");

export function DeskBar({ v }: { v: View }) {
  const fil = v.week.data?.total, deals = v.dealSum.data?.totals.trades, news = v.journal.data?.total;
  const desks: [View["desk"], string, number | undefined][] = [["fil", "Filings", fil], ["deals", "Bulk & block deals", deals], ["news", "Market news", news]];
  const tk = v.all.filter((f) => f.lv === "key").slice(0, 14);
  const items = (hidden: boolean) => tk.map((f) => (
    <button key={(hidden ? "b" : "a") + f.id} type="button" className="fn-ti" tabIndex={hidden ? -1 : undefined} aria-hidden={hidden || undefined} onClick={() => v.openF(f.id)}>
      <i className="fn-dt" style={{ background: groupColor(f.g) }} /><b>{f.sym && !/^\d+$/.test(f.sym) ? f.sym : f.co}</b>{f.t.length > 64 ? f.t.slice(0, 62) + "…" : f.t}<span>{v.days[f.d].wd}</span>
    </button>));
  return (
    <section className="fn-mast" aria-label="News desks and the latest filings">
      <div className="fn-mrow">
        <nav className="fn-desks" role="tablist" aria-label="News desks">
          {desks.map(([k, l, n]) => (
            <button key={k} type="button" className={"fn-desk" + (v.desk === k ? " fn-on" : "")} role="tab" aria-selected={v.desk === k} onClick={() => (k === "deals" ? v.go(dealsHref()) : v.setDesk(k))}
              title={k === "deals" ? "Opens Block and Bulk Deals, in Markets" : undefined}>
              {l}{n != null && <>{" "}<span className="fn-c fn-num">{nf(n)}</span></>}</button>))}
        </nav>
        {v.newN > 0 && <div className="fn-ml fn-row fn-g8">
          <button type="button" className="fn-live" onClick={v.showNew}><i /><span className="fn-lv-l">Live ·</span><b className="fn-num">{v.newN} new</b></button>
        </div>}
      </div>
      <div className="fn-tick" aria-label="Latest filings worth a look">
        <span className="fn-tl0">
          <svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.4" aria-hidden="true"><path d="M3 12h4l3-8 4 16 3-8h4" /></svg>
          LATEST
        </span>
        <div className="fn-tvp">
          {tk.length ? <div className={"fn-ttrack" + (v.ui.tkPause ? " fn-paused" : "")}>{items(false)}{items(true)}</div>
            : <span className="fn-tkempty">{v.loading ? "Loading the filings worth a look…" : "No filing worth a look in the days loaded yet."}</span>}
        </div>
        <button type="button" className="fn-ic fn-tkbtn" aria-label={v.ui.tkPause ? "Play the ticker" : "Pause the ticker"} onClick={() => v.set({ tkPause: !v.ui.tkPause })} disabled={!tk.length}>
          <svg width="12" height="12" viewBox="0 0 24 24" fill="currentColor" aria-hidden="true"><path d={v.ui.tkPause ? "M7 4l13 8-13 8z" : "M7 5h3v14H7zM14 5h3v14h-3z"} /></svg>
        </button>
      </div>
    </section>
  );
}
