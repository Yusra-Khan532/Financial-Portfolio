// Task #727: "This week in filings" (4 numbers that count up on load) and the "Filing pulse" grid of the six topic groups by day, Monday to Sunday
// order as the pack (oldest left): darker = more filings, a pulsing amber ring on the busiest cell; tap a cell for the drill-down, a topic name for
// that topic all week, a day for that whole day (pack src/components/WeekOverview.jsx). Every number is GET /api/feed/counts for the week.
import { Fragment } from "react";
import type { View } from "./NewsFilingsPage";
import { GROUPS } from "./content";
import { dateFormat } from "../lib/format";
import { dealsHref } from "../lib/deals";   // task #751 E1: the deals are on their own Markets page

const nf = (n: number) => n.toLocaleString("en-IN");

export function WeekOverview({ v }: { v: View }) {
  const w = v.week.data, days = v.days, order = [6, 5, 4, 3, 2, 1, 0];
  const dayN = Object.fromEntries((w?.days || []).map(([d, n]) => [d, n]));
  const busiest = days.reduce<{ i: number; n: number } | null>((b, x, i) => { const n = dayN[x.iso] || 0; return !b || n > b.n ? { i, n } : b; }, null);
  const tN = Object.fromEntries((w?.topics || []).map(([k, , n]) => [k, n]));
  const sum = v.dealSum.data?.totals;
  const dt = v.dayTopic;
  const gDay = (gi: number, d: number) => (dt ? GROUPS[gi][2].reduce((a, t) => a + (dt[days[d].iso + ":" + t] || 0), 0) : 0);
  const gWeek = (gi: number) => days.reduce((a, _x, d) => a + gDay(gi, d), 0);
  let mx = 0;
  if (dt) GROUPS.forEach((_g, gi) => order.forEach((d) => { mx = Math.max(mx, gDay(gi, d)); }));
  // a number still on its way is a quiet bar with its words for a screen reader, never "…" or 0; one that failed says so
  const dash = (x: string | number | null | undefined, why: string) => (x != null ? x : <><span className="fn-skel" aria-hidden="true" /><span className="fn-sr">{why}</span></>);
  const busyDay = busiest && w ? `${dateFormat({ weekday: "long" }).format(new Date(days[busiest.i].iso + "T00:00:00"))} ${days[busiest.i].dm}` : null;
  return (
    <section className="fn-wk" aria-label="This week">
      <div className="fn-card fn-wkc">
        <div>
          <h2 className="fn-h2">This week in filings</h2>
          <p className="fn-sub">{v.weekLabel}{v.exch ? ` · ${v.exch}` : ""}</p>
        </div>
        <div className="fn-kg">
          <div className="fn-kp"><span className="fn-lbl">Filings</span><span className="fn-kv fn-num">{dash(w ? v.cuN(w.total) : null, v.week.isError ? "The counts could not be loaded" : "Counting")}</span><span className="fn-ks">from listed companies</span></div>
          <div className="fn-kp"><span className="fn-lbl">Busiest day</span><span className="fn-kv fn-num">{dash(w && busiest ? v.cuN(busiest.n) : null, v.week.isError ? "The counts could not be loaded" : "Counting")}</span><span className="fn-ks">{busyDay ?? (v.week.isError ? "Not loaded" : "Counting")}</span></div>
          <div className="fn-kp"><span className="fn-lbl">Results filings</span><span className="fn-kv fn-num">{dash(w ? v.cuN(tN.results || 0) : null, v.week.isError ? "The counts could not be loaded" : "Counting")}</span><span className="fn-ks">{w ? `plus ${nf(tN.meetings || 0)} on meetings and votes` : v.week.isError ? "Not loaded" : "Counting"}</span></div>
          <div className="fn-kp">
            <span className="fn-lbl">Bulk &amp; block deals</span>
            <span className="fn-kv fn-num">{dash(sum ? v.cuN(sum.trades) : null, v.dealSum.isError ? "The deals could not be loaded" : "Counting")}</span>
            <span className="fn-ks">trades, NSE ·{" "}<button type="button" className="fn-lnk" onClick={() => v.go(dealsHref())}>see deals</button></span>
          </div>
        </div>
      </div>
      <div className="fn-card fn-wkc fn-wkc--pulse">
        <div className="fn-pulse-h">
          <h2 className="fn-h2">Filing pulse</h2>
          <span>Darker = more filings · <span className="fn-warn">ring</span> = busiest · tap a square</span>
        </div>
        {!dt ? <div className="fn-blank" role="status">{v.pulseFailed ? "The filings by topic and day could not be loaded just now. The feed below still works." : "Counting the filings by topic and day…"}</div> : (
          <div className="fn-hm" role="grid" aria-label="Filings by topic and day">
            <span />
            {order.map((d) => (
              <button key={d} type="button" className={"fn-hbtn fn-hday" + (v.ui.day === d && v.ui.grp === "all" ? " fn-on" : "")} aria-label={`Show all filings on ${days[d].wd} ${days[d].dm}`}
                onClick={() => v.set({ day: d, grp: "all", more: {} })}>{days[d].wd}<br /><b className="fn-num">{nf(dayN[days[d].iso] || 0)}</b></button>))}
            <span className="fn-hwk">Week</span>
            {GROUPS.map((g, gi) => (
              <Fragment key={g[0]}>
                <button type="button" className={"fn-hl fn-hbtn" + (v.ui.grp === g[0] && v.ui.day < 0 ? " fn-on" : "")} aria-label={`Show all ${g[1]} this week`}
                  onClick={() => v.set({ grp: g[0], day: -1, more: {} })}><i style={{ background: g[4] }} />{g[1]}</button>
                {order.map((d, ci) => {
                  const n = gDay(gi, d), tip = `${days[d].wd} ${days[d].dm} · ${g[1]}: ${n} filings`;
                  return (
                    <button key={d} type="button" className={"fn-hcell" + (mx && n / mx > .55 ? " fn-hi" : "") + (v.ui.day === d && v.ui.grp === g[0] ? " fn-on" : "") + (mx && n === mx ? " fn-top" : "")}
                      style={{ animationDelay: (gi * 7 + ci) * 22 + "ms" }} aria-label={tip} onClick={() => v.set({ day: d, grp: g[0], more: {} })}>
                      <span className="fn-hf" style={{ background: g[4], opacity: n === 0 ? 0.04 : 0.12 + (0.88 * n) / (mx || 1) }} />
                      <span className="fn-hn fn-num">{n}</span>
                      <span className="fn-tb fn-up" role="tooltip">{tip}</span>
                    </button>);
                })}
                <b className="fn-num fn-hwkn">{nf(gWeek(gi))}</b>
              </Fragment>))}
          </div>)}
      </div>
    </section>
  );
}

/** The drill-down card under the two week cards (pack PageView "drill"): a day and a topic picked in the pulse. */
export function Drill({ v }: { v: View }) {
  const d = v.drill!;
  return (
    <div className="fn-card fn-drill" aria-live="polite">
      <div className="fn-col" style={{ gap: 4 }}>
        <span className="fn-lbl fn-tdot"><i style={{ background: d.c }} />{d.l}</span>
        <b className="fn-num fn-drill__n">{d.n} <span>filings</span></b>
        <span className="fn-f11 fn-t2">{d.share}</span>
        <span className={"fn-f11 " + (d.up ? "fn-pos" : "fn-t2")}>{d.vs}</span>
        <button type="button" className="fn-lnk fn-t3" style={{ alignSelf: "flex-start", marginTop: 4 }} onClick={() => v.set({ day: -1, grp: "all" })}>Clear ×</button>
      </div>
      <div className="fn-col" style={{ gap: 4, minWidth: 0 }}>
        <span className="fn-lbl">Top ones · also in the feed below</span>
        {d.top.map((f) => (
          <button key={f.id} type="button" className="fn-mnr fn-mnr--6" onClick={() => v.openF(f.id)}>
            <span className="fn-grow"><b className="fn-ell fn-f125" style={{ fontWeight: 500 }}>{f.t}</b><span className="fn-ell fn-f10 fn-t3">{f.co}</span></span>
            {f.lv === "key" && <span className="fn-key">★</span>}
          </button>))}
        {d.none && <span className="fn-f12 fn-t3">None in the filings loaded with these filters.</span>}
      </div>
    </div>
  );
}
