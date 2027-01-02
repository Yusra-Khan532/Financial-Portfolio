// Task #727: the Bulk & block deals desk (pack src/components/DealsDesk.jsx), moved here from the IPO section (it was /ipo?view=deals, task #716;
// /deals and that address now open this desk with their filters). NSE's bulk, block and short-selling deals, each trade counted once, from
// GET /api/deals (the list: filtered, sorted, 50 a page) and GET /api/deals/summary (the most active shares and clients), read by the `deals` job.
//   The pack's parts: the summary cards (bulk bought / sold, block bought / sold, short selling), the filters (search, side, kind) with the CSV, the
//   table (sticky stock column; sort by date, qty, price, value, % of equity or the change since the deal; a stock or client filters), most active
//   shares and clients.
//   Kept from the deals page that was on /ipo (so nothing is lost and every old link opens the same thing): the period (today, 7, 30, 90 days, a year
//   or two dates), the value filter, short selling as a kind, paging, a client's own card (every deal by one client, net per share, alerts on new
//   deals), the stock's company report link, the anchor lock-ins ahead, what bulk and block deals are, the source and the note.
// Every filter is in the address (q=…&period=…&client=…), so a view can be shared. Task #751 E1: the desk is the Markets page /markets/block-bulk-deals. Describes what was traded; never advises.
import { useEffect, useMemo, useState } from "react";
import { Link, useSearchParams } from "react-router";
import { apiUrl } from "../lib/api";
import { dateFormat } from "../lib/format";
import {
  countLine, crIn, csvPath, dayIn, filtersFromParams, MINS, NO_FILTERS, paramsFromFilters, PERIODS, periodLabel, useClientDeals, useDealList, useDealSummary, useIpoDeals,
  type Deal, type DealFilters, type SortKey,
} from "../lib/deals";
import { Info } from "../components/Info";
import { DealFollow } from "../components/DealFollow";
import { DEAL_EXPLAIN, DEAL_TIPS } from "./content";
import { cr0, cr2 } from "./model";
import { PhoneDeals } from "./PhoneDeals";
import { FilterBar as PhoneBar, type FbPill } from "../components/filterbar/FilterBar";
import { LIST_PHONE, ListHead, SortList } from "../components/listpage/ListPage";
import { useMedia } from "../components/header/shared";
import { ReadDrhp } from "../components/ipo/ReadDrhp";
import { useBackState } from "../lib/backState";

const nf = (n: number) => n.toLocaleString("en-IN");
/** "11 Dec 2026, 6:50 pm IST"; a dash with no time. */
export const stampIn = (iso: string | null | undefined) => (iso ? dateFormat({ day: "numeric", month: "short", year: "numeric", hour: "numeric", minute: "2-digit", timeZone: "Asia/Kolkata" }).format(new Date(iso)) + " IST" : "—");
const signed = (v: number) => (v === 0 ? "Net ₹0 Cr" : "Net " + (v < 0 ? "−" : "+") + "₹" + Math.abs(v).toLocaleString("en-IN", { maximumFractionDigits: 2 }) + " Cr");
const pct = (v: number | null, dp = 1) => (v == null ? null : (v >= 0 ? "+" : "−") + Math.abs(v).toFixed(dp) + "%");

export function DealsDesk() {
  const [sp, setSp] = useSearchParams();
  const f = useMemo(() => filtersFromParams(sp), [sp]);
  const set = (n: Partial<DealFilters>) => setSp(paramsFromFilters({ ...f, page: 1, ...n }), { replace: true });
  const [q, setQ] = useState(f.q);
  useEffect(() => { setQ(f.q); }, [f.q]);
  useEffect(() => {
    if (q === f.q) return;
    const t = window.setTimeout(() => set({ q }), 300);
    return () => window.clearTimeout(t);
  }, [q]);  // eslint-disable-line react-hooks/exhaustive-deps
  const phone = useMedia(LIST_PHONE);   // task #660 (X4): a list of deals on a phone, the table from there up
  const list = useDealList(f);
  const sumQ = useDealSummary(f, !f.client);
  const sum = { data: f.client ? undefined : sumQ.data, isLoading: !f.client && sumQ.isLoading };   // one client picked: its own card lists its shares
  const data = list.data, t = data?.totals, cov = data?.coverage, short = f.kind === "short";
  const onSort = (k: SortKey) => set({ sort: k, dir: f.sort === k ? (f.dir === "asc" ? "desc" : "asc") : "desc" });
  const sortH = (k: SortKey, l: string) => {
    const on = f.sort === k;
    return { cls: "fn-sorth" + (on ? " fn-on" : ""), aria: (on ? (f.dir === "asc" ? "ascending" : "descending") : "none") as "ascending" | "descending" | "none", l: l + (on ? (f.dir === "asc" ? " ↑" : " ↓") : ""), pick: () => onSort(k) };
  };
  const th = (k: SortKey, l: string, right = true) => { const h = sortH(k, l); return <th scope="col" className={right ? "fn-r" : undefined} aria-sort={h.aria}><button type="button" className={h.cls} onClick={h.pick}>{h.l}</button></th>; };
  const amax = Math.max(1, ...(data?.rows || []).map((x) => x.valueCr || 0));
  const exch = cov?.exchanges?.length ? cov.exchanges.join(" · ") : "NSE";
  const label = periodLabel(f, data?.period).toLowerCase();
  const filtered = !!(f.q || f.client || f.min || f.side !== "all" || f.kind !== "all");

  // task #660 (F1): on a phone the filters are in the sheet of the one bar, and the totals come under the list
  const csv = <a className="fn-btn fn-sm" href={apiUrl(csvPath(f))} download rel="nofollow" aria-disabled={!data?.total || undefined} onClick={(e) => { if (!data?.total) e.preventDefault(); }}>Download CSV</a>;
  const word = (n: number) => (short ? (n === 1 ? "report" : "reports") : n === 1 ? "deal" : "deals");
  const pills: FbPill[] = [];
  if (f.q) pills.push({ key: "q", label: `Search: ${f.q}`, onRemove: () => { setQ(""); set({ q: "" }); } });
  if (f.client) pills.push({ key: "client", label: "One client", onRemove: () => set({ client: "" }) });
  if (f.side !== "all") pills.push({ key: "side", label: f.side === "buy" ? "Bought" : "Sold", onRemove: () => set({ side: "all" }) });
  if (f.kind !== "all") pills.push({ key: "kind", label: f.kind === "bulk" ? "Bulk" : f.kind === "block" ? "Block" : "Short selling", onRemove: () => set({ kind: "all" }) });
  if (f.min) pills.push({ key: "min", label: MINS.find(([k]) => k === f.min)![1], onRemove: () => set({ min: "" }) });
  if (f.period !== NO_FILTERS.period) pills.push({ key: "period", label: periodLabel(f, data?.period), onRemove: () => set({ period: NO_FILTERS.period, from: "", to: "" }) });
  const sorts: [SortKey, string][] = short ? [["day", "Date"], ["qty", "Quantity"], ["pct", "Share of the company"]] : [["value", "Value"], ["day", "Date"], ["qty", "Quantity"], ["pct", "Share of the company"], ["since", "Change since the deal"]];
  const totals = t && <div className="fn-dsum">
        {([["Bulk deals", t.byKind.bulk, DEAL_TIPS.bulk], ["Block deals", t.byKind.block, DEAL_TIPS.block]] as const).map(([l, k, tip]) => {
          const tot = k.buyCr + k.sellCr;
          return (
            <div key={l} className="fn-card fn-dsc">
              <div className="fn-rch"><span className="fn-tip"><span className="fn-lbl fn-help" tabIndex={0}>{l}</span><span className="fn-tb">{tip}</span></span><span className="fn-num fn-f11 fn-t3">{nf(k.trades)} trades</span></div>
              <div className="fn-num fn-rch">
                <span><span className="fn-f10 fn-t3" style={{ display: "block" }}>Bought</span><b className="fn-dsv fn-pos">{cr0(k.buyCr)}</b></span>
                <span style={{ textAlign: "right" }}><span className="fn-f10 fn-t3" style={{ display: "block" }}>Sold</span><b className="fn-dsv fn-neg">{cr0(k.sellCr)}</b></span>
              </div>
              <span className="fn-bar2">{tot > 0 && <><i style={{ width: (k.buyCr / tot) * 100 + "%", background: "var(--fn-pos)" }} /><i style={{ width: (k.sellCr / tot) * 100 + "%", background: "var(--fn-neg)" }} /></>}</span>
            </div>);
        })}
        <div className="fn-card fn-dsc">
          <span className="fn-tip"><span className="fn-lbl fn-help" tabIndex={0}>Short selling</span><span className="fn-tb">{DEAL_TIPS.short}</span></span>
          <b className="fn-num fn-dsv">{nf(t.byKind.short.qty)} shares</b>
          <span className="fn-num fn-f11 fn-t3">{nf(t.byKind.short.deals)} reports</span>
        </div>
      </div>;
  const fields = <>
        <label className="fn-q">
          <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" aria-hidden="true"><circle cx="11" cy="11" r="7" /><path d="m20 20-3.5-3.5" /></svg>
          <span className="fn-sr">Search a stock or client</span>
          <input className="fn-inp" type="search" placeholder="Search a stock or client" autoComplete="off" value={q} onChange={(e) => setQ(e.target.value)} />
        </label>
        <Seg label="Side" value={f.side} opts={[["all", "All"], ["buy", "Buy"], ["sell", "Sell"]]} onPick={(x) => set({ side: x as DealFilters["side"] })} />
        <Seg label="Kind" value={f.kind} opts={[["all", "All deals"], ["bulk", "Bulk"], ["block", "Block"], ["short", "Short selling"]]}
          onPick={(x) => set({ kind: x as DealFilters["kind"], sort: x === "short" && ["value", "client", "price", "since"].includes(f.sort) ? "qty" : f.sort })} />
        <Seg label="Period" value={f.period} opts={PERIODS.map(([k, l]) => [k, l])}
          onPick={(x) => set(x === "custom" ? { period: "custom", from: f.from || data?.period.from || "", to: f.to || data?.period.to || "" } : { period: x as DealFilters["period"], from: "", to: "" })} />
        {f.period === "custom" && <span className="fn-dates">
          <label>From <input type="date" value={f.from} max={f.to || undefined} onChange={(e) => set({ from: e.target.value })} /></label>
          <label>To <input type="date" value={f.to} min={f.from || undefined} onChange={(e) => set({ to: e.target.value })} /></label></span>}
        <label className="fn-row fn-f12 fn-t2" style={{ gap: 6 }}>Value
          <select className="fn-inp" value={f.min} onChange={(e) => set({ min: e.target.value })}>{MINS.map(([k, l]) => <option key={k} value={k}>{l}</option>)}</select></label>
  </>;

  return (
    <section aria-labelledby="fn-dl-h" className="fn-col" style={{ gap: phone ? 8 : 16 }}>
      {phone ? <>
        <ListHead id="fn-dl-h" title="Block and Bulk Deals" about="NSE's bulk, block and short-selling deals, each trade counted once: who bought and sold, how much, and how the share has moved since."
          line={<span aria-live="polite">{data ? `${nf(data.total)} ${word(data.total)}` : "Counting the deals"} · {label}, {f.sort === "value" && f.dir === "desc" ? "largest first" : `by ${(sorts.find(([k]) => k === f.sort)?.[1] ?? "value").toLowerCase()}`}</span>} />
        <PhoneBar id="deals" pills={pills} canReset={pills.length > 0} onReset={() => { setQ(""); set({ ...NO_FILTERS }); }} row={<div className="fn-root lp660-in">{fields}</div>}
          list={{ show: data ? `Show ${nf(data.total)} ${word(data.total)}` : "Show the deals", sort: <SortList value={f.sort} dir={f.dir} onPick={(k) => onSort(k as SortKey)} items={sorts.map(([v, l]) => ({ v, label: l }))} /> }} />
      </> : <>
      <div className="fn-dhead">
        <div>
          <h2 id="fn-dl-h" className="fn-h2">Bulk &amp; block deals</h2>
          <p className="fn-sub">{exch}’s bulk and block deals, each trade counted once · {label} · updated {stampIn(cov?.lastUpdated)}</p>
        </div>
        {csv}
      </div>

      {totals}

      <div className="fn-card fn-dfil" role="search" aria-label="Filter the deals">
        {fields}
        {(f.q || f.client) && <button type="button" className="fn-lnk" onClick={() => { setQ(""); set({ q: "", client: "" }); }}>Clear search</button>}
        <span className="fn-num fn-ml fn-f11 fn-t3" aria-live="polite">{data ? `${nf(data.rows.length)} of ${nf(data.total)} ${short ? (data.total === 1 ? "report" : "reports") : data.total === 1 ? "deal" : "deals"} shown` : "Counting the deals…"}</span>
      </div></>}

      {cov && !cov.first_day && <p className="fn-note" role="status">No deals are held yet: the first run of the deals job reads NSE’s files after today’s close (from 16:00 IST on trading days).</p>}
      {cov?.shorterThanPeriod && <p className="fn-note" role="status">History from {dayIn(cov.first_day)}: this period starts before the first day held, so it covers only the days from then.{!cov.historyDone ? " Older days are being added a month at a time." : ""}</p>}
      {f.client && <ClientCard k={f.client} onClose={() => set({ client: "" })} />}
      {list.isError && <div className="fn-card fn-empty" role="alert"><p className="fn-p fn-f125 fn-t2">The deals could not be loaded just now. Please try again shortly.</p></div>}

      <div className="fn-dg">
        <div className="fn-card">
          <div className="fn-tw fn-scr">
            {list.isLoading && <div className="fn-empty" role="status"><p className="fn-p fn-f125 fn-t2">Loading the deals…</p></div>}
            {data && data.total > 0 && (short ? (
              <table className="fn-dt2 fn-short">
                <caption className="fn-sr">Short-selling reports matching the filters</caption>
                <thead><tr><th scope="col" className="fn-stick">Stock</th>{th("day", "Date", false)}{th("qty", "Qty sold short")}{th("pct", "% of equity")}</tr></thead>
                <tbody>{data.rows.map((d) => (
                  <tr key={d.id}><td className="fn-stick"><Stock d={d} onPick={(s) => { setQ(s); set({ q: s }); }} /></td><td className="fn-num">{dayIn(d.day)}<span className="fn-sub2">Short selling · {d.exchange}</span></td>
                    <td className="fn-r fn-num">{nf(d.qty)}</td><td className="fn-r fn-num">{d.pctEquity != null ? d.pctEquity.toFixed(3) + "%" : <span title="The company's share count is not held">—</span>}</td></tr>))}</tbody>
              </table>) : phone ? (
              <PhoneDeals rows={data.rows} onSymbol={(s) => { setQ(s); set({ q: s }); }} onClient={(k) => { setQ(""); set({ client: k, q: "" }); }} />) : (
              <table className="fn-dt2">
                <caption className="fn-sr">Deals matching the filters</caption>
                <thead><tr>
                  <th scope="col" className="fn-stick">Stock</th>{th("day", "Date", false)}<th scope="col">Client</th><th scope="col">Side</th>
                  {th("qty", "Qty")}{th("price", "Avg price")}{th("value", "Value ₹ Cr")}{th("pct", "% of equity")}
                  <th scope="col" className="fn-r" aria-sort={sortH("since", "").aria}><button type="button" className={sortH("since", "").cls} onClick={sortH("since", "").pick}>Close now · {sortH("since", "Since deal").l}</button></th>
                </tr></thead>
                <tbody>{data.rows.map((d) => (
                  <tr key={d.id}>
                    <td className="fn-stick"><Stock d={d} onPick={(s) => { setQ(s); set({ q: s }); }} /></td>
                    <td className="fn-num">{dayIn(d.day)}<span className="fn-sub2">{d.kind === "bulk" ? "Bulk" : "Block"} · {d.exchange}</span></td>
                    <td className="fn-cl">
                      {d.client && d.clientKey ? <button type="button" className="fn-lnk fn-clamp2 fn-clb" title={`Every deal by ${d.client}`} onClick={() => { setQ(""); set({ client: d.clientKey!, q: "" }); }}>{d.client}</button>
                        : <span className="fn-t3 fn-f12">Client not published</span>}
                      {d.alsoBulk && <span className="fn-sub2">also in the bulk list</span>}
                      {d.alsoBlock && <span className="fn-sub2">also in the block list</span>}
                    </td>
                    <td><span className={"fn-side " + (d.side === "buy" ? "fn-s-buy" : "fn-s-sell")}>{d.side === "buy" ? "Buy" : d.side === "sell" ? "Sell" : "—"}</span></td>
                    <td className="fn-r fn-num">{nf(d.qty)}</td>
                    <td className="fn-r fn-num">{d.price != null ? "₹" + cr2(d.price) : <span title="NSE published no price">—</span>}</td>
                    <td className="fn-r fn-num"><b className="fn-b6">{d.valueCr != null ? cr2(d.valueCr) : "—"}</b>
                      <span className="fn-vbar"><span style={{ width: ((d.valueCr || 0) / amax) * 100 + "%", background: d.side === "buy" ? "var(--fn-pos)" : "var(--fn-neg)" }} /></span></td>
                    <td className="fn-r fn-num">{d.pctEquity != null ? d.pctEquity.toFixed(2) + "%" : <span title="The company's share count is not held">—</span>}</td>
                    <td className="fn-r fn-num">{d.closeNow != null ? "₹" + cr2(d.closeNow) : <span title="No latest close held for this share">—</span>}
                      {d.sinceDealPct != null ? <span className="fn-chg" style={{ color: d.sinceDealPct >= 0 ? "var(--fn-pos)" : "var(--fn-neg)" }}>{pct(d.sinceDealPct)}</span>
                        : d.closeNow != null ? <span className="fn-chg fn-t3" title={d.sinceNote ?? undefined}>{d.sinceNote?.startsWith("a split") ? "split or bonus since" : "not compared"}</span> : null}</td>
                  </tr>))}</tbody>
              </table>))}
            {data && !data.total && <div className="fn-empty">
              <p className="fn-p fn-f125 fn-t2">{f.period === "1d" && cov?.last_day ? `No deals are held for today yet: NSE publishes the day’s deals after the close. The latest day held is ${dayIn(cov.last_day)}.` : "No deals match these filters."}</p>
              {f.period === "1d" && cov?.last_day ? <button type="button" className="fn-btn fn-sm" onClick={() => set({ period: "custom", from: cov.last_day!, to: cov.last_day! })}>Show {dayIn(cov.last_day)}, the latest day held</button>
                : filtered && <button type="button" className="fn-btn fn-sm" onClick={() => { setQ(""); set({ ...NO_FILTERS, period: f.period, from: f.from, to: f.to }); }}>Clear search</button>}
            </div>}
          </div>
          {data && data.pages > 1 && <nav className="fn-pager" aria-label="Pages">
            <button type="button" className="fn-btn fn-sm" disabled={f.page <= 1} onClick={() => setSp(paramsFromFilters({ ...f, page: f.page - 1 }), { replace: true })}>← Previous</button>
            <span>Page {nf(f.page)} of {nf(data.pages)} · {nf(data.total)} rows</span>
            <button type="button" className="fn-btn fn-sm" disabled={f.page >= data.pages} onClick={() => setSp(paramsFromFilters({ ...f, page: f.page + 1 }), { replace: true })}>Next →</button>
          </nav>}
        </div>
        <div className="fn-col" style={{ gap: 16 }}>
          {phone && <>{csv}{totals}</>}
          <div className="fn-card fn-rc fn-rc--8" style={{ color: "var(--fn-tx)" }}>
            <h3 className="fn-h3">Most active shares</h3>
            <span className="fn-f11 fn-t3">Value traded in these deals</span>
            {sum.data?.activeShares.length ? (() => { const top = sum.data.activeShares.slice(0, 5), mx = Math.max(1, top[0].grossCr); return top.map((a) => (
              <button key={a.symbol} type="button" className="fn-mnr fn-mnr--col" onClick={() => { setQ(a.symbol); set({ q: a.symbol, client: "" }); }}>
                <span className="fn-rch fn-f12"><b className="fn-b6">{a.symbol}</b><span className="fn-num">{cr0(a.grossCr)}</span></span>
                <span className="fn-bar2"><i style={{ width: (a.grossCr / mx) * 100 + "%", background: "var(--fn-acc)" }} /></span>
                {/* task #660 (P19): a deal with its buyer and its seller both in the list always nets to zero, so the line says how many deals; the net only when there is one */}
                <span className="fn-num fn-f10" style={{ color: a.netCr < 0 ? "var(--fn-neg)" : "var(--fn-tx3)" }}>{a.deals === 1 ? "1 deal" : `${nf(a.deals)} deals`}{Math.abs(a.netCr) >= 0.01 ? ` · ${signed(a.netCr)}` : ""}</span>
              </button>)); })()
              : <span className="fn-f12 fn-t3">{f.client ? "One client is picked: its card above lists its shares." : sum.isLoading ? "Loading…" : "No deals in this period."}</span>}
          </div>
          <div className="fn-card fn-rc fn-rc--4" style={{ color: "var(--fn-tx)" }}>
            <h3 className="fn-h3" style={{ marginBottom: 4 }}>Most active clients</h3>
            {sum.data?.activeClients.length ? sum.data.activeClients.slice(0, 5).map((c) => (
              <button key={c.clientKey} type="button" className="fn-mnr fn-mnr--top" onClick={() => { setQ(""); set({ client: c.clientKey, q: "" }); }}>
                <span className="fn-grow fn-f115 fn-t2">{c.client}</span>
                <span className="fn-num fn-f12 fn-b6" style={{ textAlign: "right", whiteSpace: "nowrap" }}>{cr0(c.grossCr)}<span className="fn-f10 fn-t3" style={{ display: "block", fontWeight: 400 }}>{c.shares === 1 ? "1 share" : `${c.shares} shares`}</span></span>
              </button>))
              : <span className="fn-f12 fn-t3">{f.client ? "One client is picked." : sum.isLoading ? "Loading…" : "No deals in this period."}</span>}
          </div>
        </div>
      </div>

      <Lockins onPick={(s) => { setQ(s); set({ q: s, period: "30d", client: "" }); }} />

      <details className="fn-card fn-ex">
        <summary>What bulk and block deals are</summary>
        <dl>{DEAL_EXPLAIN.map(([k, x]) => <div key={k} style={{ display: "contents" }}><dt>{k}</dt><dd>{x}</dd></div>)}</dl>
      </details>
      {data && <p className="fn-note">
        Source: <a href={data.sources.deals.url ?? undefined} target="_blank" rel="noopener noreferrer">{data.sources.deals.name}</a>, bulk and block deal files and the short-selling report, for {dayIn(data.period.from)} to {dayIn(data.period.to)}{cov?.first_day ? ` (history held from ${dayIn(cov.first_day)} to ${dayIn(cov.last_day)})` : ""}.
        {" "}{t && !short ? countLine(t) + "." : ""} Value = quantity × price ÷ 1 crore. % of equity = quantity ÷ the company’s shares (its market cap ÷ its price); a dash means the share count is not held.
        {" "}Close now = the latest close we hold; the change since the deal is worked out only when our close on the deal day is in the same terms as the deal price (no split or bonus since). {data.note}
      </p>}
    </section>
  );
}

function Seg({ label, value, opts, onPick }: { label: string; value: string; opts: [string, string][]; onPick: (v: string) => void }) {
  return <div className="fn-seg" role="group" aria-label={label}>{opts.map(([k, l]) => <button key={k} type="button" className={value === k ? "fn-on" : ""} aria-pressed={value === k} onClick={() => onPick(k)}>{l}</button>)}</div>;
}

function Stock({ d, onPick }: { d: Deal; onPick: (sym: string) => void }) {
  return <>
    <button type="button" className="fn-lnk fn-symb" title={`Only ${d.symbol}`} onClick={() => onPick(d.symbol)}>{d.symbol}</button>
    <Link className="fn-sub2 fn-co" to={`/stocks/${encodeURIComponent(d.symbol)}`} title={`${d.name ?? d.symbol}: company report`}>{d.name ?? "Company report"}</Link>
  </>;
}

/** One client's own card (kept from the old deals page): every deal held for it, net per share, the shares it both bought and sold, alerts. */
function ClientCard({ k, onClose }: { k: string; onClose: () => void }) {
  const c = useClientDeals(k);
  if (c.isLoading) return <div className="fn-card fn-client" role="status"><span className="fn-f12 fn-t2">Loading the client’s deals…</span></div>;
  if (c.isError || !c.data) return <div className="fn-card fn-client"><p className="fn-p fn-f125 fn-t2">No deals are held for this client. <button type="button" className="fn-lnk" onClick={onClose}>Show every client</button></p></div>;
  const d = c.data, net = d.buyCr - d.sellCr;
  return (
    <section className="fn-card fn-client" aria-label={`Deals by ${d.client}`}>
      <div className="fn-rch" style={{ alignItems: "flex-start", flexWrap: "wrap" }}>
        <div className="fn-col" style={{ gap: 4 }}>
          <span className="fn-lbl">Client</span>
          <h3 className="fn-h3">{d.client}</h3>
          <p className="fn-p fn-f12 fn-t2">Every bulk and block deal held for this client{d.spellings.length > 1 ? `, under ${d.spellings.length} spellings of the name` : ""}. Bought {crIn(d.buyCr)}, sold {crIn(d.sellCr)}, <span style={{ color: net < 0 ? "var(--fn-neg)" : net > 0 ? "var(--fn-pos)" : undefined }}>{signed(net).replace("Net", "net")}</span>.</p>
        </div>
        <button type="button" className="fn-btn fn-sm" onClick={onClose}>Every client ×</button>
      </div>
      <DealFollow what="client" value={d.clientKey} label={d.client ?? "this client"} />
      {d.bothSides.length > 0 && <p className="fn-p fn-f12 fn-t2"><b className="fn-b6">Both bought and sold:</b> {d.bothSides.join(", ")}</p>}
      <div className="fn-tw fn-tw--lk fn-scr">
        <table className="fn-dt2 fn-lk">
          <caption className="fn-sr">Net value per share for this client</caption>
          <thead><tr><th scope="col" className="fn-stick">Share</th><th scope="col" className="fn-r">Deals</th><th scope="col" className="fn-r">Bought</th><th scope="col" className="fn-r">Sold</th><th scope="col" className="fn-r">Net</th><th scope="col">Dates</th></tr></thead>
          <tbody>{d.shares.map((s) => (
            <tr key={s.symbol}><td className="fn-stick"><Link className="fn-symb fn-co" to={`/stocks/${encodeURIComponent(s.symbol)}`}>{s.symbol}</Link><span className="fn-sub2">{s.name}{s.bothSides ? " · Both sides" : ""}</span></td>
              <td className="fn-r fn-num">{s.deals}</td><td className="fn-r fn-num">{crIn(s.buyCr)}</td><td className="fn-r fn-num">{crIn(s.sellCr)}</td>
              <td className="fn-r fn-num" style={{ color: s.netCr < 0 ? "var(--fn-neg)" : s.netCr > 0 ? "var(--fn-pos)" : undefined }}>{signed(s.netCr).replace("Net ", "")}</td>
              <td className="fn-num">{s.first === s.last ? dayIn(s.first) : `${dayIn(s.first)} – ${dayIn(s.last)}`}</td></tr>))}</tbody>
        </table>
      </div>
    </section>
  );
}

/** The anchor lock-ins ending in the next 45 days, with the deals in each share over the last 30 days (moved with the deals from /ipo?view=deals). */
/** Task #660 part R (27-d2): the lock-ins show the first LOCKIN_FIRST (soonest first) and a Show all; 27-i3: the i on the heading. */
const LOCKIN_FIRST = 20;
const LOCKIN_TIP = { key: "fn-lockin", label: "Anchor lock-in ends", what: "Date when big early investors may sell their IPO shares." };
function Lockins({ onPick }: { onPick: (sym: string) => void }) {
  const q = useIpoDeals();
  const [all, setAll] = useBackState("lockins-all", false);
  const rows = q.data?.lockinsAhead;
  if (q.isError) return <div className="fn-card fn-client"><h3 className="fn-h3">Anchor lock-in ends ahead</h3><p className="fn-p fn-f12 fn-t2">The lock-ins could not be loaded just now.</p></div>;
  if (!rows) return null;
  return (
    <section className="fn-card fn-client" aria-labelledby="fn-lk-h">
      <div className="fn-rch" style={{ alignItems: "baseline", flexWrap: "wrap" }}>
        <h3 id="fn-lk-h" className="fn-h3 fn-lk-h">Anchor lock-in ends ahead<Info g={LOCKIN_TIP} /><span className="fn-num fn-t3" style={{ marginLeft: 8 }}>{rows.length}</span></h3>
        <span className="fn-f11 fn-t3">next 45 days, with the bulk and block deals in each share over the last 30 days</span>
      </div>
      {rows.length ? <div className="fn-tw fn-tw--lk fn-scr">
        <table className="fn-dt2 fn-lk">
          <caption className="fn-sr">Anchor lock-in ends in the next 45 days</caption>
          <thead><tr><th scope="col">Ends</th><th scope="col" className="fn-stick">Company</th><th scope="col">Lock-in</th><th scope="col">Deals, last 30 days</th><th scope="col">Offer document</th></tr></thead>
          <tbody>{(all ? rows : rows.slice(0, LOCKIN_FIRST)).map((r) => (
            <tr key={r.id + r.what}>
              <td className="fn-num">{dayIn(r.date)}</td>
              <td className="fn-stick"><Link className="fn-symb fn-co" to={`/ipo/${r.id}`}>{r.name}</Link><span className="fn-sub2">{r.symbol}</span></td>
              <td>{r.what}</td>
              <td>{r.recent ? <button type="button" className="fn-lnk fn-f12" onClick={() => onPick(r.symbol)}>{nf(r.recent.deals)} {r.recent.deals === 1 ? "trade" : "trades"}: {crIn(r.recent.buyCr)} bought, {crIn(r.recent.sellCr)} sold</button>
                : <span className="fn-t3">None{q.data?.historyFrom ? "" : " (no deals held yet)"}</span>}</td>
              <td><ReadDrhp cell id={r.id} name={r.name} className="fn-btn fn-sm" /></td>
            </tr>))}</tbody>
        </table>
      </div> : <p className="fn-p fn-f12 fn-t3">No anchor lock-in ends in the next 45 days.</p>}
      {rows.length > LOCKIN_FIRST && <div className="fn-lk-more"><span className="fn-f12 fn-t3">{all ? `All ${nf(rows.length)} shown` : `The first ${LOCKIN_FIRST} of ${nf(rows.length)}, soonest first`}</span>
        <button type="button" className="fn-btn fn-sm" aria-expanded={all} onClick={() => setAll((v) => !v)}>{all ? `Show the first ${LOCKIN_FIRST} only` : `Show all ${nf(rows.length)}`}</button></div>}
    </section>
  );
}
