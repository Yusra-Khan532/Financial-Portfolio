// Task #616 (pack 05): 05 Dividends, a half card. Two tiles (Received since 1 Apr, masked by Hide amounts; Payouts, from how many of the member's
// companies), Payouts by month (April to now), Coming up (announced ex-dates with the amount per share; record dates filed without one; until then a
// plain line) and the link to Dividends on the Equity portfolio. Header chip "FY27 · to 11 Dec". Describes what was paid; never advice.
import { useEffect, useMemo, useRef, useState, type ReactNode } from "react";
import { Link } from "react-router";
import { useQuery } from "@tanstack/react-query";
import { apiSend } from "../../../lib/api";
import type { Holding } from "../../../lib/portfolio";
import { Icon } from "../../../lib/icons";
import { codeLabel, dm, type WeekAnswer } from "../../../lib/fdWeek";
import { byMonth, comingUp, COMING_SHOWN, fromLine, paidSoFar, perShare, rupees0, yearChip, type DivAnswer } from "../../../lib/fdIncome";
import { Waiting, RetryButton } from "../../LoadState";   // task #660 (SW-28): a wait says when it is slow; a failure offers Retry

export type IncomeData = { a?: DivAnswer; loading: boolean; failed: boolean; rows: readonly Holding[]; heldNow: ReadonlySet<string>; records: WeekAnswer["records"]; dated: boolean };

/** The member's dividends: every company they bought this or an earlier year (a company sold in July still paid in June), asked for once. */
export function useIncome(rows: readonly Holding[], heldNow: ReadonlySet<string>, records: WeekAnswer["records"] | undefined): IncomeData {
  const syms = useMemo(() => [...new Set(rows.filter((h) => h.owned && h.qty > 0 && h.side !== "sell").map((h) => h.symbol.toUpperCase()))].sort(), [rows]);
  const q = useQuery({ queryKey: ["me-dividends", syms.join(",")], enabled: syms.length > 0, staleTime: 30 * 60_000, retry: 1,
    queryFn: () => apiSend<DivAnswer>("POST", "/api/me/dividends", { symbols: syms.slice(0, 600) }) });
  return { a: q.data, loading: syms.length > 0 && q.isLoading, failed: q.isError, rows, heldNow, records: records ?? [], dated: rows.some((h) => h.owned && !!h.date) };
}

/** The header's chip and ⋯ menu. */
export function IncomeTools({ d, menu }: { d: IncomeData; menu: ReactNode }) {
  const [open, setOpen] = useState(false), box = useRef<HTMLDivElement>(null);
  useEffect(() => { if (!open) return; const f = (e: MouseEvent) => { if (!box.current?.contains(e.target as Node)) setOpen(false); }; const k = (e: KeyboardEvent) => { if (e.key === "Escape") setOpen(false); };
    document.addEventListener("mousedown", f); document.addEventListener("keydown", k); return () => { document.removeEventListener("mousedown", f); document.removeEventListener("keydown", k); }; }, [open]);
  return (
    <div className="fd-m-tools fd-w-tools">
      {d.a && <span className="fd-asof" title="This financial year, from 1 April to today">{yearChip(d.a)}</span>}
      <div className="fd-m-more" ref={box}>
        <button type="button" className="fd-ib" aria-label="More for Dividends" aria-haspopup="menu" aria-expanded={open} onClick={() => setOpen(!open)}><Icon name="more" size={16} /></button>
        {open && <div className="fd-menu fd-m-menu" role="menu" onClick={() => setOpen(false)}>{menu}</div>}
      </div>
    </div>
  );
}

const Foot = () => <div className="fd-ft"><Link to="/holdings#dividends">Dividends on Equity portfolio →</Link></div>;

/** The card's body. */
export function IncomeBody({ d }: { d: IncomeData }) {
  const [all, setAll] = useState(false);
  if (!d.rows.some((h) => h.owned && h.qty > 0)) return <><p className="fd-wnone">Add your shares, with the day you bought them, to see the dividends they paid you this financial year.</p><Foot /></>;
  if (d.loading) return <Waiting className="fd-wnone">Loading your dividends…</Waiting>;
  if (d.failed || !d.a) return <><p className="fd-wnone">Your dividends could not be loaded. <RetryButton /></p><Foot /></>;
  const a = d.a, paid = paidSoFar(a, d.rows), got = paid.reduce((s, p) => s + p.rupees, 0), months = byMonth(paid, a.fyStart, a.today);
  const top = Math.max(1, ...months.map((m) => m.n)), coming = comingUp(a, d.heldNow, d.records), shown = all ? coming : coming.slice(0, COMING_SHOWN);
  return (
    <div className="fd-inc">
      <div className="fd-inc-k">
        <div data-p1-hide=""><small>Received since 1 Apr</small><b>{rupees0(got)}</b>
          <span title="Shares you held before each ex-date × the amount per share as declared; before any tax deducted at source">{paid.length ? "on the shares you held, before tax" : "No dividend on your shares yet this year"}</span></div>
        <div><small>Payouts</small><b>{paid.length}</b><span>{fromLine(paid, d.heldNow.size)}</span></div>
      </div>
      <p className="fd-wsh">Payouts by month</p>
      <div className="fd-incb" role="img" aria-label={"Payouts on your shares by month: " + months.map((m) => `${m.label} ${m.n}`).join(", ")}>
        {months.map((m) => (
          <span key={m.key} title={`${m.label} ${m.year} · ${m.n} ${m.n === 1 ? "payout" : "payouts"} on your shares`}>
            <i style={{ height: `${Math.round((m.n / top) * 46) + 3}px` }} className={m.n ? undefined : "fd-z"} /><small>{m.label}</small>
          </span>))}
      </div>
      <p className="fd-wsh">Coming up</p>
      {coming.length ? <>
        <ul className="fd-wl fd-inc-c">{shown.map((c) => (
          <li key={c.symbol + c.date}><Link to={`/stocks/${encodeURIComponent(c.symbol)}#dividends`}>
            <span className="fd-wn"><b>{codeLabel(c.symbol, null)}</b><small>{c.what}{c.perShare != null ? <> · <span data-p1-keep="">{perShare(c.perShare)}</span></> : " · the amount is in the filing"}</small></span>
            <em className="fd-when" title={c.filed ? "Record date, from the company's filing" : "Ex-date: hold the shares before this day to receive it"}>{c.filed ? "Record" : "Ex-date"} {dm(c.date)}</em></Link></li>))}</ul>
        {coming.length > COMING_SHOWN && <button type="button" className="fd-more" aria-expanded={all} onClick={() => setAll(!all)}>{all ? "Show fewer ▴" : `Show all ${coming.length} ▾`}</button>}
      </> : <p className="fd-wnone">No record dates announced for your companies yet. They appear here as soon as a company files one, with the amount per share.</p>}
      {!d.dated && <p className="fd-wfine">Your shares have no buy dates, so every dividend this year is counted as if you held them all year.</p>}
      {a.missing.length > 0 && <p className="fd-wfine">Dividend data is not stored yet for {a.missing.length} of your companies.</p>}
      <p className="fd-wfine">From the dividends each company announced (ex-date and amount per share) and your buy dates · to {dm(a.today)}.</p>
      <Foot />
    </div>
  );
}
