// Task #748 (pack 01 §08): full width, left 38% (the two figures, Coming up with "₹x a share", the date box and "≈ ₹ you receive", 3 rows + See all)
// and right 62% (Payouts by month with value labels, the buy-dates note with its i).
// Task #616 (pack 05): 05 Dividends, a half card. Two tiles (Received since 1 Apr, masked by Hide amounts; Payouts, from how many of the member's
// companies), Payouts by month (April to now), Coming up (announced ex-dates with the amount per share; record dates filed without one; until then a
// plain line) and the link to Dividends on the Equity portfolio. Header chip "FY27 · to 11 Dec". Describes what was paid; never advice.
import { useEffect, useMemo, useRef, useState, type ReactNode } from "react";
import { Link } from "react-router";
import { useQuery } from "@tanstack/react-query";
import { apiSend } from "../../../lib/api";
import type { Holding } from "../../../lib/portfolio";
import { Icon } from "../../../lib/icons";
import { dm, type WeekAnswer } from "../../../lib/fdWeek";
import { CoName } from "./CoName";   // task #748 (18 Dec): the company name first, the code on the small line
import { aShare, byMonth, comingUp, COMING_SHOWN, fromLine, paidSoFar, rupees0, yearChip, type Coming, type DivAnswer } from "../../../lib/fdIncome";
import { FdInfo, SeeAll, useFdDrawer } from "./Kit";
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
const RECV_HELP = "Shares you held before each ex-date × the amount per share declared; before any tax deducted at source.";

/** One coming payout: symbol, "₹x a share", the date box and "≈ ₹ you receive" (the amount per share × the shares held now). */
function ComingRow({ c, qty }: { c: Coming; qty: number }) {
  return (
    <li><Link to={`/stocks/${encodeURIComponent(c.symbol)}#dividends`}>
      <span className="fd-wn"><CoName sym={c.symbol} line={<>{c.perShare != null ? <span data-p1-keep="">{aShare(c.perShare)}</span> : "the amount is in the filing"} · {c.what}</>} /></span>
      <span className="fd-nr"><em className="fd-dbox" title={c.filed ? "Record date, from the company's filing" : "Ex-date: hold the shares before this day to receive it"}>{dm(c.date)}</em>
        {c.perShare != null && qty > 0 && <small data-p1-hide="">≈ {rupees0(c.perShare * qty)} you receive</small>}</span></Link></li>
  );
}

/** Round steps for the chart's scale: 0 … max in at most 5 steps of 1, 2, 5, 10, 20, 50 … */
export function payTicks(top: number): number[] {
  const raw = Math.max(1, top) / 5, mag = 10 ** Math.floor(Math.log10(raw)), step = Math.max(1, [1, 2, 5, 10].map((k) => k * mag).find((s) => s >= raw) ?? 10 * mag);   // whole payouts: never a step under 1
  const out: number[] = []; for (let v = 0; v <= Math.ceil(Math.max(1, top) / step) * step + 1e-9; v += step) out.push(Math.round(v));
  return out;
}
/** Payouts by month (the pack's chart, 01 §08): a y-axis with its scale and grid lines, a bar per month with its count above, the month under it,
 *  and the month's count on hover. Task #748 rework (17 Dec 2026): the live chart had lost the scale and grid lines. */
function PayChart({ months, top, h }: { months: { key: string; label: string; year: number; n: number }[]; top: number; h: number }) {
  const ref = useRef<HTMLDivElement>(null), [w, setW] = useState(0);
  useEffect(() => { const el = ref.current; if (!el) return; const f = () => setW(el.clientWidth); f();
    if (typeof ResizeObserver === "undefined") return; const ro = new ResizeObserver(f); ro.observe(el); return () => ro.disconnect(); }, []);
  const ticks = payTicks(top), mx = ticks[ticks.length - 1] || 1, L = 26, B = 22, T = 14, W = Math.max(240, w || 480), bw = (W - L) / Math.max(1, months.length);
  const y = (v: number) => T + ((mx - v) * (h - T - B)) / mx;
  return (
    <div className="fd-incs" ref={ref} role="img" aria-label={"Payouts on your shares by month: " + months.map((m) => `${m.label} ${m.n}`).join(", ")}>
      {<svg width={W} height={h} viewBox={`0 0 ${W} ${h}`} aria-hidden="true">
        {ticks.map((t) => <g key={t}><line className="fd-ic-gl" x1={L} x2={W} y1={y(t)} y2={y(t)} /><text className="fd-ic-ax" x={L - 6} y={y(t) + 4} textAnchor="end">{t}</text></g>)}
        {months.map((m, i) => <g key={m.key}><title>{`${m.label} ${m.year} · ${m.n} ${m.n === 1 ? "payout" : "payouts"} on your shares`}</title>
          <rect className={m.n ? "fd-ic-b" : "fd-ic-b fd-ic-z"} x={L + i * bw + bw * 0.2} y={y(m.n)} width={bw * 0.6} height={Math.max(1, y(0) - y(m.n))} rx={3} />
          {m.n > 0 && <text className="fd-ic-v" x={L + i * bw + bw / 2} y={y(m.n) - 4} textAnchor="middle">{m.n}</text>}
          <text className="fd-ic-ax" x={L + i * bw + bw / 2} y={h - 6} textAnchor="middle">{m.label}</text></g>)}
      </svg>}
    </div>
  );
}

/** The card's body (task #748, pack 01 §08: full width; left 38% the two figures and Coming up, right 62% Payouts by month). */
export function IncomeBody({ d, compact = false }: { d: IncomeData; compact?: boolean }) {
  const dr = useFdDrawer();
  const qtyNow = useMemo(() => { const m = new Map<string, number>(); for (const h of d.rows) if (h.owned && h.qty > 0 && h.side !== "sell") m.set(h.symbol.toUpperCase(), (m.get(h.symbol.toUpperCase()) ?? 0) + h.qty); return m; }, [d.rows]);
  if (!d.rows.some((h) => h.owned && h.qty > 0)) return <><p className="fd-wnone">Add your shares, with the day you bought them, to see the dividends they paid you this financial year.</p><Foot /></>;
  if (d.loading) return <Waiting className="fd-wnone">Loading your dividends…</Waiting>;
  if (d.failed || !d.a) return <><p className="fd-wnone">Your dividends could not be loaded. <RetryButton /></p><Foot /></>;
  const a = d.a, paid = paidSoFar(a, d.rows), got = paid.reduce((s, p) => s + p.rupees, 0), months = byMonth(paid, a.fyStart, a.today);
  const top = Math.max(1, ...months.map((m) => m.n)), coming = comingUp(a, d.heldNow, d.records), H = compact ? 130 : 170;
  const all = () => dr.open({ title: `Coming up · ${coming.length}`, body: <ul className="fd-wl fd-inc-c">{coming.map((c) => <ComingRow key={c.symbol + c.date} c={c} qty={qtyNow.get(c.symbol) ?? 0} />)}</ul> });
  return (
    <div className="fd-inc">
      <div className="fd-inc-g">
        <div className="fd-inc-side">
          <div className="fd-inc-k">
            <div data-p1-hide=""><small>Received since 1 Apr <FdInfo about="Received since 1 April" text={RECV_HELP} /></small><b>{rupees0(got)}</b>
              <span>{paid.length ? "before tax" : "No dividend on your shares yet this year"}</span></div>
            <div><small>Payouts</small><b>{paid.length}</b><span>{fromLine(paid, d.heldNow.size)}</span></div>
          </div>
          <div className="fd-inc-next">
            <p className="fd-wsh">Coming up{coming.length ? ` · ${coming.length}` : ""}</p>
            {coming.length ? <>
              <ul className="fd-wl fd-inc-c">{coming.slice(0, COMING_SHOWN).map((c) => <ComingRow key={c.symbol + c.date} c={c} qty={qtyNow.get(c.symbol) ?? 0} />)}</ul>
              {coming.length > COMING_SHOWN && <SeeAll n={coming.length} onClick={all} />}
            </> : <p className="fd-wnone">No record dates announced for your companies yet. They show here as soon as a company files one, with the amount per share.</p>}
          </div>
        </div>
        <div className="fd-inc-ch">
          <p className="fd-wsh">Payouts by month <span className="fd-inc-u">(number of payouts)</span></p>
          <PayChart months={months} top={top} h={H} />
          {!d.dated && <p className="fd-wfine">Your shares have no buy dates, so each dividend this year counts as if you held the shares all year <FdInfo about="buy dates" text="Add buy dates on the Equity portfolio for exact figures." /></p>}
          {a.missing.length > 0 && <p className="fd-wfine">Dividend data is not stored yet for {a.missing.length} of your companies.</p>}
          <p className="fd-wfine">From the dividends each company announced (ex-date and amount per share) and your buy dates · to {dm(a.today)}.</p>
        </div>
      </div>
      <Foot />
    </div>
  );
}
