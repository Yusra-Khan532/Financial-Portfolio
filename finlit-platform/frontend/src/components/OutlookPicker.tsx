import "../styles/outlook.css";   // the picker is also used by Stress Lab, which does not load the Outlook page
// "Choose a company" for the profit and revenue forecasting: a short explanation of the simulator, search by company name or NSE symbol, five quick picks, the companies last
// opened here, and (for the open company) a small market snapshot. Numbers come from the screener list; a missing one is a dash, never zero.
import { useEffect, useId, useMemo, useState, type ReactNode } from "react";
import { Link, useNavigate } from "react-router";
import { Icon } from "../lib/icons";
import { capSize, cr, nf, MINUS } from "../lib/format";
import { QUICK_PICKS, readRecent } from "../lib/outlookPick";
import { useUniverse, type Row } from "../lib/screener";
import { useIndexFilter } from "./SearchFilters";
import { CoLogo } from "./CoLogo";

const pct = (v: number | null | undefined) => (v == null ? MINUS : `${v > 0 ? "+" : v < 0 ? MINUS : ""}${nf(Math.abs(v), 2)}%`);
const tone = (v: number | null | undefined) => (v == null || v === 0 ? "" : v > 0 ? " up" : " dn");

/** The open company's five figures. `strip` (the forecasting page, task #395): one KPI strip of equal cells, each figure with a short line saying what it is. */
function Snapshot({ r, strip = false }: { r: Row; strip?: boolean }) {
  const cap = capSize(r.market_cap);
  const items: [string, string, string | undefined, string | null][] = [
    ["Price", r.price == null ? MINUS : "₹" + nf(r.price, 2), undefined, "per share"], ["Today", pct(r.change_pct), tone(r.change_pct), "vs previous close"],
    ["Market cap", r.market_cap == null ? MINUS : "₹" + cr(r.market_cap) + " Cr", undefined, cap ? cap.toLowerCase() : null],
    ["P/E", r.pe == null ? MINUS : nf(r.pe, 1) + "×", undefined, "price to earnings"], ["1-year return", pct(r.return_1y), tone(r.return_1y), "over 12 months"],
  ];
  return (
    <dl className={strip ? "olp-snap olp-kpis" : "olp-snap"} aria-label={`${r.name || r.symbol} at a glance`}>
      {items.map(([k, v, t, sub]) => <div key={k}><dt>{k}</dt><dd className={"mono" + (t ?? "")}>{v}{strip && sub && <small className="olp-kpi-s">{sub}</small>}</dd></div>)}
    </dl>);
}

/** `current`: the company open on the page (none on the landing page). `layout="split"` (the forecasting page, task #395): the selected company and the search side by side,
 *  the snapshot as one KPI strip, and Quick picks / Last searched as two labelled rows; the default layout (the landing page, Stress Lab) is unchanged. */
export function OutlookPicker({ current, intro, base = "/outlook", introText, picks, onRetryPicks, recents = true, layout = "stack" }: {
  current?: string; intro?: boolean; base?: string; introText?: ReactNode; layout?: "stack" | "split";
  /** Quick picks from the caller (Stress Lab: only covered companies that have a stored page); `null` while they load, [] when none is ready. Left out: the Outlook picks. */
  picks?: { symbol: string; name: string }[] | null;
  /** Set by the caller when its quick picks failed to load (or took too long): the empty list then says so, with Try again, instead of "appear here once ready". */
  onRetryPicks?: () => void;
  /** "Last searched" is the Outlook page's own list; a page with its own coverage rule (Stress Lab) turns it off. */
  recents?: boolean;
}) {
  const to = (s: string) => `${base}/${encodeURIComponent(s)}`, to_ = to;
  const nav = useNavigate();
  const [q, setQ] = useState("");
  const sf = useIndexFilter(true);
  const uni = useUniverse(true);
  const hits = useMemo(() => (q.trim() ? sf.search(q, 8) : []), [sf.search, q]);   // eslint-disable-line react-hooks/exhaustive-deps
  // Task #395: the suggestions are a list the arrow keys move through (Down/Up, Home/End), Enter opens the highlighted one (else the first), Escape closes the list.
  const [hi, setHi] = useState(-1);
  const lid = useId().replace(/:/g, "");
  useEffect(() => { setHi(-1); }, [q]);
  const onSearchKey = (e: React.KeyboardEvent<HTMLInputElement>) => {
    if (e.key === "Escape") { if (q) { e.preventDefault(); setQ(""); } return; }
    if (!hits.length) return;
    const n = hits.length;
    const to = e.key === "ArrowDown" ? (hi + 1) % n : e.key === "ArrowUp" ? (hi <= 0 ? n - 1 : hi - 1) : e.key === "Home" && hi >= 0 ? 0 : e.key === "End" && hi >= 0 ? n - 1 : null;
    if (to != null) { e.preventDefault(); setHi(to); return; }
    if (e.key === "Enter") { e.preventDefault(); nav(to_(hits[hi >= 0 ? hi : 0][0])); }
  };
  const by = useMemo(() => new Map((uni.data?.rows ?? []).map((r) => [r.symbol.toUpperCase(), r])), [uni.data]);
  const own = picks !== undefined;                                  // the caller decides the quick picks
  const list = own ? picks ?? [] : QUICK_PICKS;
  const all = recents ? readRecent() : [], recent = all.filter((s) => s !== current?.toUpperCase());
  const shown = current ?? all[0] ?? list[0]?.symbol ?? QUICK_PICKS[0].symbol;       // the landing page shows the last company opened, else Reliance, so it is never empty
  const open = by.get(shown.toUpperCase());
  const cur = current?.toUpperCase();
  const search = (
    <label className="ol-search"><Icon name="search" /><span className="sr-only">Search a company by name or NSE symbol</span>
      <input type="search" value={q} onChange={(e) => setQ(e.target.value)} placeholder={layout === "split" ? "Change company: name or NSE symbol" : "Search by company name or NSE symbol, e.g. Reliance or TCS"} autoComplete="off" spellCheck={false} maxLength={60}
        aria-controls={hits.length ? lid : undefined} aria-activedescendant={hi >= 0 && hits[hi] ? `${lid}-${hi}` : undefined} onKeyDown={onSearchKey} /></label>);
  const results = (<>
    {hits.length > 0 && <ul className="ol-hits" id={lid} aria-label="Matching companies">{hits.map((h, i) => { const on = cur === h[0].toUpperCase(); return (
      <li key={h[0]}><Link to={to(h[0])} id={`${lid}-${i}`} className={(i === hi ? "is-hi" : "") + (on ? " is-cur" : "")} aria-current={on ? "page" : undefined} onMouseEnter={() => setHi(i)}>
        <span className="ol-hn"><CoLogo symbol={h[0]} name={h[1]} size={22} inline /><b>{h[1]}</b></span><span className="ol-hs">{on && <em className="olp-sel">Selected</em>}<span className="mono faint">{h[4] || h[0]}</span></span></Link></li>); })}</ul>}
    {q.trim() && sf.idx.data && hits.length === 0 && <p className="faint">No listed company matches “{q.trim()}”.</p>}
  </>);
  const chips = (<>
    <div className="olp-row"><span className="olp-l" id="olp-qp">Quick picks</span>
      <ul className="olp-chips" aria-labelledby="olp-qp">{list.map((p) => { const r = by.get(p.symbol); return (
        <li key={p.symbol}><Link to={to(p.symbol)} className={"olp-chip" + (cur === p.symbol ? " on" : "")} aria-current={cur === p.symbol ? "page" : undefined}>
          <CoLogo symbol={p.symbol} name={p.name} size={20} inline /><b>{p.name}</b>{r && <small className={"mono" + tone(r.change_pct)}>{pct(r.change_pct)}</small>}</Link></li>); })}</ul>{own && picks === null && <span className="faint olp-wait">Loading…</span>}{own && picks && !picks.length && (onRetryPicks
          ? <span className="faint olp-wait" role="status">Quick picks did not load. Search for a company above, or <button type="button" onClick={onRetryPicks}>try again</button>.</span>
          : <span className="faint olp-wait">Quick picks appear here once company pages are ready. Search for a company above.</span>)}</div>
    {recent.length > 0 && (
      <div className="olp-row"><span className="olp-l" id="olp-rc">Last searched</span>
        <ul className="olp-chips" aria-labelledby="olp-rc">{recent.map((s) => <li key={s}><Link to={to(s)} className="olp-chip"><CoLogo symbol={s} name={by.get(s)?.name} size={20} inline /><b>{by.get(s)?.name ?? s}</b><small className="mono faint">{s}</small></Link></li>)}</ul></div>)}
  </>);
  if (layout === "split") {
    const name = open?.name || shown;
    return (
      <section className="card olp olp-split" aria-labelledby="olp-h">
        <h2 id="olp-h" className="sr-only">{current ? "Change company" : "Choose a company"}</h2>
        <div className="olp-top">
          <div className="olp-selco" aria-label={`Selected company: ${name}`}>
            <CoLogo symbol={shown} name={open?.name ?? undefined} size={32} inline />
            <span className="olp-selco-t"><b>{name}</b><small>NSE: <span className="mono">{shown}</span> · Snapshot</small></span>
            <em className="olp-sel">Selected</em>
          </div>
          <div className="olp-find">{search}{results}</div>
        </div>
        {open && <Snapshot r={open} strip />}
        <div className="olp-groups">{chips}</div>
        <p className="ol-disc faint">Estimates from past results, not a prediction or advice.</p>
      </section>);
  }
  return (
    <section className="card olp" aria-labelledby="olp-h">
      <h2 id="olp-h">{current ? "Change company" : "Choose a company"}</h2>
      {intro && (introText ? <p className="olp-intro">{introText}</p> : <p className="olp-intro">This simulator estimates a company's <b>revenue and net profit</b> for the next 1, 3 or 5 years from its own reported growth and its sector's. Use <b>our model</b>, or <b>set your own</b> weights and see how the estimate changes. It is a what-if tool built on past results, not a prediction or advice.</p>)}
      {open && !(own && !current && !list.length) && <><p className="olp-cap faint">Snapshot: <b>{open.name || open.symbol}</b></p><Snapshot r={open} /></>}
      {search}
      {results}
      {chips}
      <p className="ol-disc faint">Estimates from past results, not a prediction or advice.</p>
    </section>);
}
