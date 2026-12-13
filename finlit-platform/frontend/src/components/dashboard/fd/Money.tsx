// Task #616 (dashboard pack 01, Your money): section 01 of the dashboard. Tabs All · Equity · Mutual funds · ETFs · Watchlist with counts, the eye
// (Hide amounts, Alt+H), the expanded view and ⋯. All: one row per asset class (value, today in ₹ and %, 1 year, share of total, its score, the trend
// words), the total row and "Moved most today". Equity and Watchlist: the holdings table with search, filters, Sort, Columns and group bands. Mutual
// funds and ETFs: the figures and a row per fund type / per ETF. Every rupee amount of the member's money sits inside data-p1-hide (masked by the eye);
// prices, percentages, counts and scores stay. Every blank says why. Describes; never advises.
import { useEffect, useMemo, useRef, useState, type ReactNode } from "react";
import { Link } from "react-router";
import { useQueries, useQuery } from "@tanstack/react-query";
import { apiGet, apiSend, useQuotesFor, type Financials } from "../../../lib/api";
import { quoteMap } from "../../../lib/globalSearch";
import { useMfPortfolio } from "../../../lib/mfPortfolio";
import { useEtfPortfolio } from "../../../lib/etfPortfolio";
import { usePlanModel, usePlanPrism, scoreView } from "../../../lib/planScore";
import { capBucket } from "../../../lib/capBuckets";
import type { Leadership } from "../../../lib/leadership";
import { useAlerts } from "../../../lib/alerts";
import { useIndices } from "../../../lib/indices";
import { yoyLabel, quarterEndLabel, dayMonth } from "../../../lib/dashboard";
import { aggOf } from "../../../lib/ledger";
import type { DashPick } from "../../../lib/dashPick";
import type { Row } from "../../../lib/screener";
import { MINUS, nf } from "../../../lib/format";
import { Icon } from "../../../lib/icons";
import { CoLogo } from "../../CoLogo";
import { PrismBadge, FundScoreBadge } from "../../ScoreBadge";
import { HideAmountsButton } from "../../../p1/hide/HideAmounts";
import {
  BANDS, CLASS_LABEL, COLS, NO_FILTER, PEERS, SIZES, SORT_MENU, USUAL_COLS, bands, classRow, filterRows, fundTypes, fundWord, isFiltered, middleWord,
  movedMost, nounOf, rowsToShow, sortLabel, sortRows, trendArrow, trendTone, withShares,
  type ClassKey, type ClassRow, type Cols, type EqFilter, type EqRow, type Item, type MoneyTab, type Periods, type Size, type Sort, type SortKey,
} from "../../../lib/fdMoney";
import { financialsOf } from "../../../lib/finBatch";   // task #660 (A1c): one call for all the companies on the Dashboard

const sign = (v: number) => (v > 0 ? "+" : v < 0 ? MINUS : "");
const pc = (v: number | null | undefined, d = 2) => (v == null ? MINUS : sign(v) + nf(Math.abs(v), d) + "%");
const rs = (v: number | null | undefined, signed = false) => (v == null ? MINUS : (signed ? sign(v) : "") + "₹" + Math.round(Math.abs(v)).toLocaleString("en-IN"));
const tone = (v: number | null | undefined) => (v == null || Math.abs(v) < 0.005 ? "fd-fa" : v > 0 ? "fd-up" : "fd-dn");
const PEER_WORD = { leader: "Leader", in_line: "In line", laggard: "Laggard" } as const;
const CLASS_DOT: Record<ClassKey, string> = { eq: "fd-dot-eq", mf: "fd-dot-mf", etf: "fd-dot-etf" };

export type MoneyIn = { pick: DashPick; held: ReadonlySet<string>; followed: { symbol: string; name: string | null }[]; watch: ReadonlySet<string>; rows: Row[]; funds: boolean };

/** Every figure of the section, asked for once (the tabs share it). */
export function useMoney({ pick, held, followed, watch, rows, funds: fundsOn }: MoneyIn) {
  const model = usePlanModel();
  const heldSyms = useMemo(() => [...held].sort(), [held]);
  const watchSyms = useMemo(() => followed.map((f) => f.symbol).filter((s) => watch.has(s) && !held.has(s)), [followed, watch, held]);
  const allSyms = useMemo(() => [...heldSyms, ...watchSyms], [heldSyms, watchSyms]);
  const quotes = useQuotesFor(allSyms), qm = quoteMap(quotes.data);
  const mf = useMfPortfolio(fundsOn, pick.param.mf), etf = useEtfPortfolio(fundsOn, pick.param.etf);
  const mfHold = (mf.data?.holdings ?? []).filter((h) => (h.units ?? 0) > 0 || h.current != null);
  const etfItems = (etf.data?.items ?? []).filter((e) => !e.gone);
  const codes = mfHold.map((h) => h.code), etfSyms = etfItems.map((e) => e.symbol);
  const per = useQuery({
    queryKey: ["money-periods", heldSyms.join(","), codes.join(","), etfSyms.join(",")],
    queryFn: () => apiSend<{ today: string; shares: Record<string, Periods>; funds: Record<string, Periods>; etfs: Record<string, Periods> }>("POST", "/api/me/money-periods", { shares: heldSyms, funds: codes, etfs: etfSyms }),
    enabled: heldSyms.length + codes.length + etfSyms.length > 0, staleTime: 10 * 60_000, retry: false,
  });
  const pm = usePlanPrism(allSyms, model);
  const fins = useQueries({ queries: allSyms.map((s) => ({ queryKey: ["stock", s, "/financials"], queryFn: () => financialsOf<Financials>(s), staleTime: 60_000, retry: false })) });
  const leads = useQueries({ queries: allSyms.map((s) => ({ queryKey: ["leadership", s], queryFn: () => apiGet<Leadership>(`/api/stocks/${encodeURIComponent(s)}/leadership`), staleTime: 15 * 60_000, retry: false })) });
  const bySym = useMemo(() => new Map(rows.map((r) => [r.symbol, r])), [rows]);
  const nameOf = new Map(followed.map((f) => [f.symbol, f.name]));

  const eqRow = (s: string, i: number): EqRow => {
    const q = qm.get(s), r = bySym.get(s), v = scoreView(pm[s]), p = pm[s] && pm[s] !== "error" ? pm[s] : null;
    const pl = fins[i]?.data?.quarterly?.pl, l = leads[i]?.data;
    const rev = pl ? yoyLabel(pl.rows.revenue, pl.periodEnds) : null, np = pl ? yoyLabel(pl.rows.net_profit, pl.periodEnds) : null;
    const finWhy = fins[i]?.isError ? "Results not available for this company yet" : null;
    return {
      sym: s, name: nameOf.get(s) ?? r?.name ?? null, ind: r?.cls_industry ?? r?.nse_industry ?? null, size: (capBucket(r?.market_cap ?? null)?.short as Size | undefined) ?? null,
      price: q?.price ?? r?.price ?? null, today: q?.chg ?? r?.change_pct ?? null, prism: model === "prism" ? v.score : null, band: model === "prism" ? v.word : null, prismWhy: v.pending ? "Loading" : v.why,
      st: p?.shortTerm?.word ?? null, lt: p?.longTerm?.word ?? null,
      peer: l && l.available ? { w: PEER_WORD[l.label], rank: l.rank, of: l.peerGroup.ranked } : null,
      rev: rev ? { pct: rev.pct, text: rev.text, why: finWhy ?? rev.reason } : finWhy ? { pct: null, text: null, why: finWhy } : null,
      prof: np ? { pct: np.pct, text: np.text, why: finWhy ?? np.reason } : finWhy ? { pct: null, text: null, why: finWhy } : null,
    };
  };
  const eq = heldSyms.map((s, i) => eqRow(s, i));
  const wl = watchSyms.map((s, i) => eqRow(s, heldSyms.length + i));
  const P = per.data;
  const eqItems: Item[] = heldSyms.map((s, i) => {
    const qty = aggOf(pick.holdings, s, "all")?.qty ?? null, price = eq[i].price;
    return { key: s, value: qty != null && price != null ? qty * price : null, chg: eq[i].today, w: P?.shares[s]?.w ?? null, m: P?.shares[s]?.m ?? null, y: P?.shares[s]?.y ?? bySym.get(s)?.return_1y ?? null };
  });
  const mfItems: Item[] = mfHold.map((h) => ({ key: String(h.code), value: h.current, chg: h.change?.pct ?? null, w: P?.funds[String(h.code)]?.w ?? null, m: P?.funds[String(h.code)]?.m ?? null, y: h.returns?.r1y ?? null }));
  const etfIt: Item[] = etfItems.map((e) => ({ key: e.symbol, value: e.value ?? null, chg: e.changePct ?? null, w: P?.etfs[e.symbol]?.w ?? null, m: P?.etfs[e.symbol]?.m ?? null, y: e.ret1y ?? null }));
  const scored = eq.filter((r) => r.prism != null);
  const avgPrism = scored.length ? Math.round(scored.reduce((a, r) => a + (r.prism as number), 0) / scored.length) : null;
  const sum = mf.data?.summary;
  const classes = withShares([
    classRow("eq", eqItems, { score: model === "prism" ? { kind: "prism", value: avgPrism, label: avgPrism == null ? null : avgPrism >= 80 ? "Strong" : avgPrism >= 65 ? "Healthy" : avgPrism >= 50 ? "Average" : "Weak", locked: false,
      why: avgPrism == null ? (!heldSyms.length ? "No shares added yet." : eq.some((r) => /could not be loaded/.test(r.prismWhy ?? "")) ? "The FinLit Prism scores could not be loaded. Try again in a moment." : eq.some((r) => r.prismWhy === "Loading") ? "Loading" : "FinLit Prism has not rated your shares yet.") : `Average of your ${scored.length} rated ${scored.length === 1 ? "share" : "shares"}` }
      : { kind: "prism", value: null, label: null, locked: true, why: "FinLit Prism comes with a plan that has it." },
      st: middleWord(eq.map((r) => r.st)), lt: middleWord(eq.map((r) => r.lt)) }),
    classRow("mf", mfItems, { score: { kind: "mfs", value: sum?.score?.value != null ? Math.round(sum.score.value) : null, label: sum?.score?.label ?? fundWord(sum?.score?.value ?? null), locked: !!sum?.score?.locked,
      why: sum?.score?.locked ? "The Mutual Fund Score comes with Gold." : sum?.score?.why ?? (mfItems.length ? `Average of your ${mfItems.length} ${nounOf("mf", mfItems.length)}` : mf.isError && !mf.data ? "Your mutual funds could not be loaded just now." : "No mutual funds added yet.") } }),
    classRow("etf", etfIt, { score: { kind: "none", value: null, label: null, locked: false, why: "ETFs get no Mutual Fund Score" } }),
  ]);
  const idx = useIndices();   // the market's last close, when the quotes carry no date of their own
  const priced = [...qm.values()].map((q) => q.date).filter((d): d is string => !!d).sort().pop() ?? (idx.data?.asOf ? idx.data.asOf.slice(0, 10) : null);
  const navOn = mf.data?.dataDate ?? null;
  const quarter = fins.map((f) => f.data?.quarterly?.pl?.periodEnds?.slice(-1)[0]).filter((x): x is string => !!x).sort().pop() ?? null;
  const loading = quotes.isLoading || pick.holdings === undefined;
  // Task #616 rework 2 (live check of 12 Dec 2026): when the fund or ETF list could not be loaded, section 01 showed "0 funds" and a total without
  // them, and the five figures copied it (−₹54,315 for 40 s instead of −₹1,59,305). A list that failed now says so, the total and the shares of it
  // stay blank with the reason, and the list is asked for again every RELOAD_MS until it answers.
  const failed: Record<ClassKey, boolean> = { eq: false, mf: fundsOn && mf.isError && !mf.data, etf: fundsOn && etf.isError && !etf.data };
  const missing = missingLine(failed);
  const refetchMf = mf.refetch, refetchEtf = etf.refetch;
  useEffect(() => {
    if (!missing) return;
    const t = setInterval(() => { if (failed.mf) void refetchMf(); if (failed.etf) void refetchEtf(); }, RELOAD_MS);
    return () => clearInterval(t);
  }, [missing, failed.mf, failed.etf, refetchMf, refetchEtf]);
  const shown = missing ? { rows: classes.rows.map((r) => ({ ...r, share: null })), total: { ...classes.total, value: null, today: null, todayPct: null, week: null, month: null, y1: null } } : classes;
  return { model, eq, wl, classes: shown, failed, missing, mfHold, etfItems, periods: P, priced, navOn, quarter: quarter ? quarterEndLabel(quarter) : null, loading, fundsLoading: mf.isLoading || etf.isLoading,
    counts: { all: heldSyms.length + mfHold.length + etfItems.length, eq: heldSyms.length, mf: mfHold.length, etf: etfItems.length, watch: watchSyms.length } as Record<MoneyTab, number> };
}
export type MoneyData = ReturnType<typeof useMoney>;

/** How often a fund or ETF list that could not be loaded is asked for again (task #616 rework 2). */
export const RELOAD_MS = 30_000;
/** The money tile's short form: "Your mutual funds could not be loaded" (null when every list arrived). */
export function missingShort(failed: Record<ClassKey, boolean>): string | null {
  const names = [failed.mf && "mutual funds", failed.etf && "ETFs"].filter(Boolean) as string[];
  return names.length ? `Your ${names.join(" and ")} could not be loaded` : null;
}
/** "Your mutual funds could not be loaded just now" (null when every list arrived): the reason section 01's total and the money tile stay blank. */
export function missingLine(failed: Record<ClassKey, boolean>): string | null {
  const names = [failed.mf && "mutual funds", failed.etf && "ETFs"].filter(Boolean) as string[];
  return names.length ? `Your ${names.join(" and ")} could not be loaded just now, so the total waits for ${names.length > 1 ? "them" : "it"}. This tries again by itself every 30 seconds.` : null;
}

const TABS: [MoneyTab, string][] = [["all", "All"], ["eq", "Equity"], ["mf", "Mutual funds"], ["etf", "ETFs"], ["watch", "Watchlist"]];

/** The tabs, the eye, the expanded view and ⋯, in the section's head. */
export function MoneyTools({ tab, onTab, counts, onExpand, menu }: { tab: MoneyTab; onTab: (t: MoneyTab) => void; counts: Record<MoneyTab, number>; onExpand: () => void; menu: ReactNode }) {
  const [open, setOpen] = useState(false), box = useRef<HTMLDivElement>(null);
  useEffect(() => { if (!open) return; const f = (e: MouseEvent) => { if (!box.current?.contains(e.target as Node)) setOpen(false); }; const k = (e: KeyboardEvent) => { if (e.key === "Escape") setOpen(false); };
    document.addEventListener("mousedown", f); document.addEventListener("keydown", k); return () => { document.removeEventListener("mousedown", f); document.removeEventListener("keydown", k); }; }, [open]);
  const keyNav = (e: React.KeyboardEvent) => {
    if (e.key !== "ArrowRight" && e.key !== "ArrowLeft") return;
    const i = TABS.findIndex(([k]) => k === tab), n = TABS[(i + (e.key === "ArrowRight" ? 1 : TABS.length - 1)) % TABS.length][0];
    onTab(n); requestAnimationFrame(() => document.getElementById("fd-mt-" + n)?.focus());
  };
  return (
    <div className="fd-m-tools">
      <div className="fd-m-tabs" role="tablist" aria-label="Which investments" onKeyDown={keyNav}>
        {TABS.map(([k, l]) => <button key={k} id={"fd-mt-" + k} type="button" role="tab" aria-selected={tab === k} aria-controls="fd-m-panel" tabIndex={tab === k ? 0 : -1} onClick={() => onTab(k)}>{l}<small>{counts[k]}</small></button>)}
      </div>
      <HideAmountsButton className="fd-m-eye" />
      <button type="button" className="fd-ib" aria-label="Expand Your money" title="Expand" onClick={onExpand}><Icon name="expand" size={16} /></button>
      <div className="fd-m-more" ref={box}>
        <button type="button" className="fd-ib" aria-label="More for Your money" aria-haspopup="menu" aria-expanded={open} onClick={() => setOpen(!open)}><Icon name="more" size={16} /></button>
        {open && <div className="fd-menu fd-m-menu" role="menu" onClick={() => setOpen(false)}>{menu}</div>}
      </div>
    </div>
  );
}

function Score({ r }: { r: ClassRow }) {
  const s = r.score;
  if (s.kind === "none") return <span className="fd-msc"><span className="fd-fa">Not scored</span><small>{s.why}</small></span>;
  if (s.locked) return <span className="fd-msc"><Link className="fd-lock" to="/plans">See plans</Link><small>{s.why}</small></span>;
  if (s.value == null) return <span className="fd-msc"><span className="fd-fa">{MINUS}</span><small>{s.why}</small></span>;
  return <span className="fd-msc">{s.kind === "prism" ? <PrismBadge score={s.value} label={s.label ?? ""} size="sm" /> : <FundScoreBadge score={s.value} label={s.label ?? ""} size="sm" />}
    <small>{s.kind === "prism" ? "FinLit Prism" : "Mutual Fund Score"}</small></span>;
}
function Trend({ w, why }: { w: string | null; why: string }) {
  return w ? <span className={"fd-tr " + trendTone(w)}><span aria-hidden="true">{trendArrow(w)}</span> {w}</span> : <span className="fd-fa" title={why}>{MINUS}<span className="fd-sr">{why}</span></span>;
}
const TREND_WHY: Record<ClassKey, string> = { eq: "Trend words come with FinLit Prism", mf: "Funds are read by NAV returns, not a price trend", etf: "Price trends for ETFs are on ETF portfolio" };

function AllTab({ d, open, setOpen, compact }: { d: MoneyData; open: ClassKey | null; setOpen: (k: ClassKey | null) => void; compact: boolean }) {
  const [mvAll, setMvAll] = useState(false);
  const { rows, total } = d.classes;
  const movers = movedMost(d.eq.map((r) => ({ ...r, chg: r.today })));
  const when = d.priced ? `Prices at the ${dayMonth(d.priced)} close${d.navOn && d.navOn !== d.priced ? ` · NAVs of ${dayMonth(d.navOn)}` : ""}` : "Prices at the last close";
  return (<>
    {d.missing && <p className="fd-wnone" role="status">{d.missing}</p>}
    <div className="fd-mtw" data-p1-hide="">
      <table className="fd-mt">
        <thead><tr><th scope="col">Investments</th><th scope="col">Value</th><th scope="col">Today</th><th scope="col">1 year</th><th scope="col">Share of total</th><th scope="col">Score</th>
          <th scope="col">Short-term trend</th><th scope="col">Long-term trend</th><th scope="col"><span className="fd-sr">Open</span></th></tr></thead>
        <tbody>{rows.map((r) => {
          const on = open === r.k;
          return [
            <tr key={r.k} className={"fd-mrow" + (on ? " on" : "")} aria-expanded={on} tabIndex={0} onClick={() => setOpen(on ? null : r.k)} onKeyDown={(e) => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); setOpen(on ? null : r.k); } }}>
              <td><span className="fd-an"><i className={CLASS_DOT[r.k]} aria-hidden="true" /><span><b>{r.label}</b><small>{d.failed[r.k] ? "Could not be loaded" : `${r.count} ${r.noun}`}</small></span></span></td>
              <td className="n">{r.value == null ? <span className="fd-fa" title={d.failed[r.k] ? "This list could not be loaded just now" : r.count ? "No quantity or price yet" : "None added yet"}>{MINUS}</span> : rs(r.value)}</td>
              <td className={"n " + tone(r.today)}>{r.today == null ? MINUS : rs(r.today, true)}<small>{pc(r.todayPct)}</small></td>
              <td className={"n " + tone(r.y1)}>{pc(r.y1, 1)}</td>
              <td><span className="fd-shr"><span><i className={CLASS_DOT[r.k]} style={{ width: `${(r.share ?? 0).toFixed(1)}%` }} /></span>{r.share == null ? MINUS : Math.round(r.share) + "%"}</span></td>
              <td><Score r={r} /></td>
              <td><Trend w={r.st} why={TREND_WHY[r.k]} /></td><td><Trend w={r.lt} why={TREND_WHY[r.k]} /></td>
              <td className="cv"><Icon name="chevronDown" size={16} /></td>
            </tr>,
            on && <tr key={r.k + "-d"} className="fd-mdx"><td colSpan={9}><ClassDetail d={d} r={r} /></td></tr>,
          ];
        })}</tbody>
        <tfoot><tr className="fd-mtot"><td><b>Total</b></td><td className="n"><b>{rs(total.value)}</b></td><td className={"n " + tone(total.today)}><b>{total.today == null ? MINUS : rs(total.today, true)}</b><small>{pc(total.todayPct)}</small></td>
          <td className={"n " + tone(total.y1)}><b>{pc(total.y1, 1)}</b></td><td className="n">{total.value ? "100%" : MINUS}</td><td colSpan={4} className="fd-fa fd-mnote">{when}</td></tr></tfoot>
      </table>
    </div>
    {!compact && movers.length > 0 && <div className="fd-mvs">
      <p className="fd-sh">Moved most today</p>
      <div className={"fd-mvg" + (mvAll ? " open" : "")}>{movers.map((m) => (
        <Link key={m.sym} className="fd-mvc" to={`/stocks/${encodeURIComponent(m.sym)}`}>
          <span className="nm"><b>{/^\d+$/.test(m.sym) && m.name ? m.name : m.sym}</b><small>{m.ind ?? ""}</small></span><span className={"r " + tone(m.today)}>{pc(m.today)}</span>
          {(m.st || m.lt) && <span className="tp"><span>S</span> <Trend w={m.st} why="" /> <span>L</span> <Trend w={m.lt} why="" /></span>}
        </Link>))}</div>
      {movers.length > 2 && <button type="button" className="fd-more fd-mv-more" aria-expanded={mvAll} onClick={() => setMvAll(!mvAll)}>{mvAll ? "Show fewer ▴" : `Show ${movers.length - 2} more ▾`}</button>}
    </div>}
    <div className="fd-ft"><Link to="/my-investments">All my investments →</Link><Link to="/holdings">Equity portfolio →</Link><Link to="/mf-portfolio">MF portfolio →</Link><Link to="/etf-portfolio">ETF portfolio →</Link></div>
  </>);
}

function ClassDetail({ d, r }: { d: MoneyData; r: ClassRow }) {
  // on a phone the table shows Investments, Value and Today; the rest of the row is here
  const phone = <div className="fd-pd fd-ph-only"><div><small>Share of total</small><b>{r.share == null ? MINUS : Math.round(r.share) + "%"}</b></div><div><small>Score</small><Score r={r} /></div>
    <div><small>Short-term trend</small><Trend w={r.st} why={TREND_WHY[r.k]} /></div><div><small>Long-term trend</small><Trend w={r.lt} why={TREND_WHY[r.k]} /></div></div>;
  const per = <>{phone}<div className="fd-pd">{[["Today", r.todayPct, 2], ["This week", r.week, 1], ["This month", r.month, 1], ["1 year", r.y1, 1]].map(([l, v, n]) =>
    <div key={l as string}><small>{l}</small><b className={tone(v as number | null)}>{pc(v as number | null, n as number)}</b></div>)}</div></>;
  if (r.k === "eq") {
    const counts = BANDS.map((b) => [b, d.eq.filter((x) => (x.band ?? "").toLowerCase() === b.toLowerCase()).length] as const);
    const st = d.eq.reduce((a, x) => { const t = trendTone(x.st); if (t) a[t]++; return a; }, { up: 0, flat: 0, down: 0 } as Record<string, number>);
    return <div className="fd-mdet">{per}
      {d.model === "prism" && d.eq.some((x) => x.band) && <p className="fd-note">By FinLit Prism band: {counts.filter(([, n]) => n).map(([b, n]) => `${n} ${b}`).join(" · ")}. Short-term trend: {st.up} rising, {st.flat} sideways, {st.down} falling.</p>}
      <div className="fd-ft"><Link to="/holdings">Open Equity portfolio →</Link></div></div>;
  }
  return <div className="fd-mdet">{per}<p className="fd-note">{r.k === "mf"
    ? `${r.count} ${r.noun}. Each fund's Mutual Fund Score, returns against its category, costs and the overlap between your funds are on MF portfolio. NAVs update after the market closes.`
    : `${r.count} ${r.noun}. Tracking difference, costs, the index each one follows and its price against NAV are on ETF portfolio.`}</p>
    <div className="fd-ft"><Link to={r.page}>Open {r.k === "mf" ? "MF" : "ETF"} portfolio →</Link></div></div>;
}

function Kpis({ r }: { r: ClassRow }) {
  return <div className="fd-kpis" data-p1-hide="">
    <div><small>Value</small><b>{rs(r.value)}</b></div>
    <div><small>Today</small><b className={tone(r.today)}>{r.today == null ? MINUS : rs(r.today, true)} <em>{pc(r.todayPct)}</em></b></div>
    {([["This week", r.week], ["This month", r.month], ["1 year", r.y1]] as const).map(([l, v]) =>
      <div key={l}><small>{l}</small><b className={tone(v)} title={v == null ? "Not enough stored prices for this yet" : undefined}>{pc(v, 1)}</b></div>)}
  </div>;
}

const COL_OF: Record<string, SortKey> = { size: "size", price: "price", today: "today", prism: "prism", peer: "peer", st: "st", lt: "lt", rev: "rev", prof: "prof", ind: "ind" };

/** The Equity (and Watchlist) table: search, Any size, Any FinLit Prism, Any peer standing, Sort, Columns, the count line, the group bands. */
export function EqTable({ rows, kind, compact, quarter, prismOn, full = false }: { rows: EqRow[]; kind: "eq" | "watch"; compact: boolean; quarter: string | null; prismOn: boolean; full?: boolean }) {
  const [f, setF] = useState<EqFilter>(NO_FILTER), [sort, setSort] = useState<Sort>({ key: "move", dir: -1 });
  const [cols, setCols] = useState<Cols>(full ? { ...USUAL_COLS, ind: true, st: true, lt: true } : USUAL_COLS), [colsOpen, setColsOpen] = useState(false), [all, setAll] = useState(full);
  const { alerts } = useAlerts();
  const filtered = isFiltered(f), list = sortRows(filterRows(rows, f), sort);
  const n = rowsToShow(list.length, filtered, compact, all), shown = list.slice(0, n);
  const noun = rows.length === 1 ? "stock" : "stocks";
  const on = COLS.filter((c) => cols[c.k]);
  const head = (k: SortKey, label: string, cls = "") => {
    const active = sort.key === k;
    return <th scope="col" className={cls} aria-sort={active ? (sort.dir === 1 ? "ascending" : "descending") : "none"}>
      <button type="button" className="fd-sortb" onClick={() => setSort(active ? { key: k, dir: sort.dir === 1 ? -1 : 1 } : { key: k, dir: k === "name" || k === "ind" ? 1 : -1 })}>
        {label}<span aria-hidden="true">{active ? (sort.dir === 1 ? " ▲" : " ▼") : " ↕"}</span></button></th>;
  };
  const yoy = (y: EqRow["rev"]) => !y ? <span className="fd-fa" title="No quarterly results on file yet">{MINUS}</span> : y.pct != null ? <span className={tone(y.pct)}>{pc(y.pct, 1)}</span>
    : y.text ? <span className={/turned profit|narrowed/i.test(y.text) ? "fd-up" : "fd-dn"}>{y.text}</span> : <span className="fd-fa" title={y.why ?? "Not reported yet"}>{MINUS}</span>;
  const cell = (r: EqRow, k: string) => {
    switch (k) {
      case "ind": return <td key={k} className="fd-tl">{r.ind ?? MINUS}</td>;
      case "size": return <td key={k}>{r.size ?? <span className="fd-fa" title="Market value not on file">{MINUS}</span>}</td>;
      case "price": return <td key={k} className="n" data-p1-keep="">{r.price == null ? <span className="fd-fa" title="No traded price held yet">{MINUS}</span> : "₹" + nf(r.price, 2)}</td>;
      case "today": return <td key={k} className={"n " + tone(r.today)}>{pc(r.today)}</td>;
      case "prism": return <td key={k}>{!prismOn ? <Link className="fd-lock" to="/plans" title="FinLit Prism comes with a plan that has it">See plans</Link> : r.prism == null ? (r.band === "Not rated" || !r.prismWhy || /not rated|has not rated/i.test(r.prismWhy) ? <span className="fd-fa" title={r.prismWhy ?? "FinLit Prism has not rated this company yet"}>Not rated</span>
        : <span className="fd-fa" title={r.prismWhy}>{MINUS}<span className="fd-sr">{r.prismWhy}</span></span>) : <PrismBadge score={r.prism} label={r.band ?? ""} size="sm" />}</td>;
      case "peer": return <td key={k}>{r.peer ? <span className="fd-peer"><span className={"fd-pl " + r.peer.w.replace(" ", "").toLowerCase()}>{r.peer.w}</span><small>{r.peer.rank} of {r.peer.of} peers</small></span> : <span className="fd-fa" title="Not ranked among its peers">Not ranked</span>}</td>;
      case "st": return <td key={k}><Trend w={r.st} why={prismOn ? "No trend reading yet" : "Trend words come with FinLit Prism"} /></td>;
      case "lt": return <td key={k}><Trend w={r.lt} why={prismOn ? "No trend reading yet" : "Trend words come with FinLit Prism"} /></td>;
      case "rev": return <td key={k} className="n">{yoy(r.rev)}</td>;
      case "prof": return <td key={k} className="n">{yoy(r.prof)}</td>;
      case "alert": { const mine = alerts.filter((a) => a.symbol === r.sym && a.status !== "done");
        return <td key={k} className="n">{mine.length ? <Link to="/alerts" title={mine.map((a) => a.label).join(", ")}>{mine.length === 1 ? (mine[0].met ? "Alert met" : "Alert set") : `${mine.length} alerts`}</Link> : <Link to={`/alerts?symbol=${encodeURIComponent(r.sym)}`}>Add alert</Link>}</td>; }
    }
    return null;
  };
  if (!rows.length) return kind === "eq"
    ? <div className="fd-empty"><b>No shares in your portfolio yet</b><p>Add the shares you hold, by name or from your broker's file, to see them here.</p><Link className="fd-btn" to="/holdings">Add your shares</Link></div>
    : <div className="fd-empty"><b>No stocks on your watchlist that you don't hold</b><p>Follow a few stocks to see their price, score and latest results here.</p><Link className="fd-btn" to="/watchlist">Open Watchlists</Link></div>;
  return (<div className="fd-eq">
    <div className="fd-eqbar">
      <label className="fd-srch"><Icon name="search" size={15} /><span className="fd-sr">Search</span>
        <input type="search" value={f.q} onChange={(e) => setF({ ...f, q: e.target.value })} placeholder={`Search your ${rows.length} ${noun} or an industry`} /></label>
      <select aria-label="Size" value={f.size} onChange={(e) => setF({ ...f, size: e.target.value as EqFilter["size"] })}><option value="">Any size</option>{SIZES.map((s) => <option key={s} value={s}>{s} cap</option>)}</select>
      {prismOn && <select aria-label="FinLit Prism band" value={f.band} onChange={(e) => setF({ ...f, band: e.target.value as EqFilter["band"] })}><option value="">Any FinLit Prism</option>{BANDS.map((b) => <option key={b} value={b}>{b}</option>)}</select>}
      <select aria-label="Peer standing" value={f.peer} onChange={(e) => setF({ ...f, peer: e.target.value as EqFilter["peer"] })}><option value="">Any peer standing</option>{PEERS.map((p) => <option key={p} value={p}>{p}</option>)}</select>
      <span className="fd-sp" />
      <label className="fd-sortsel"><span>Sort</span><select value={SORT_MENU.find((m) => m.sort.key === sort.key && m.sort.dir === sort.dir)?.id ?? ""} onChange={(e) => { const m = SORT_MENU.find((x) => x.id === e.target.value); if (m) setSort(m.sort); }}>
        {!SORT_MENU.some((m) => m.sort.key === sort.key && m.sort.dir === sort.dir) && <option value="">{sortLabel(sort)}</option>}
        {SORT_MENU.filter((m) => prismOn || m.sort.key !== "prism").map((m) => <option key={m.id} value={m.id}>{m.label}</option>)}</select></label>
      <div className="fd-colsw">
        <button type="button" className="fd-btn" aria-haspopup="true" aria-expanded={colsOpen} onClick={() => setColsOpen(!colsOpen)}><Icon name="table" size={15} />Columns</button>
        {colsOpen && <div className="fd-menu fd-colsm" role="group" aria-label="Columns">
          {COLS.map((c) => <label key={c.k} className="fd-chk"><input type="checkbox" checked={cols[c.k]} onChange={() => setCols({ ...cols, [c.k]: !cols[c.k] })} />{c.label}</label>)}
          <button type="button" className="fd-lk" onClick={() => setCols(USUAL_COLS)}>Back to the usual columns</button>
          <button type="button" className="fd-btn" onClick={() => setColsOpen(false)}>Done</button>
        </div>}
      </div>
    </div>
    <p className="fd-cnt" aria-live="polite">{filtered ? `${list.length} of ${rows.length} ${noun} match` : `${rows.length} ${noun}`}
      {filtered && <> · <button type="button" className="fd-lk" onClick={() => setF(NO_FILTER)}>Clear filters</button></>} · {sortLabel(sort).toLowerCase()}</p>
    {list.length === 0 ? <p className="fd-note">No {noun} match these filters.</p> : <div className="fd-eqw">
      <table className="fd-eqt" aria-label={kind === "eq" ? "Your shares" : "Your watchlist"}>
        <thead>
          <tr className="fd-bands">{bands(cols, quarter).map((b) => <th key={b.g} scope="colgroup" colSpan={b.span} className={"g-" + b.g + (b.g === "co" ? " fd-pin" : "")}>{b.title}</th>)}</tr>
          <tr>{head("name", "Stock", "fd-pin")}{on.map((c) => c.k === "alert" ? <th key={c.k} scope="col" className="n">Alert</th> : head(COL_OF[c.k], c.label, ["price", "today", "rev", "prof"].includes(c.k) ? "n g-" + c.group : "g-" + c.group))}</tr>
        </thead>
        <tbody>{shown.map((r) => (
          <tr key={r.sym}>
            <th scope="row" className="fd-pin"><span className="fd-co"><CoLogo symbol={r.sym} name={r.name} size={26} inline /><span><Link to={`/stocks/${encodeURIComponent(r.sym)}`}>{/^\d+$/.test(r.sym) && r.name ? r.name : r.sym}</Link><small>{cols.ind ? (r.name ?? "") : (r.ind ?? r.name ?? "")}</small></span></span></th>
            {on.map((c) => cell(r, c.k))}
          </tr>))}</tbody>
      </table>
    </div>}
    {list.length > n || (all && list.length > (compact ? 6 : 10) && !(filtered && list.length <= 25)) ? <button type="button" className="fd-more" aria-expanded={all} onClick={() => setAll(!all)}>{all ? "Show fewer ▴" : `Show all ${list.length} ${list.length === 1 ? "stock" : "stocks"} ▾`}</button> : null}
  </div>);
}

function MfTab({ d }: { d: MoneyData }) {
  const r = d.classes.rows.find((x) => x.k === "mf")!;
  const types = fundTypes(d.mfHold.map((h) => ({ category: h.category, value: h.current, r1y: h.returns?.r1y ?? null, score: h.score?.final ?? null, locked: !!h.score?.locked })));
  if (d.failed.mf) return <div className="fd-empty"><p>Your mutual funds could not be loaded just now. This tries again by itself every 30 seconds.</p></div>;
  if (!d.mfHold.length) return <div className="fd-empty"><b>No mutual funds added yet</b><p>Add your mutual funds to see their value, 1-year return and Mutual Fund Score here.</p><Link className="fd-btn" to="/mf-portfolio">Add a fund</Link></div>;
  const tv = types.reduce((a, t) => a + (t.value ?? 0), 0);
  return (<>
    <Kpis r={r} />
    <div className="fd-mtw" data-p1-hide=""><table className="fd-mt">
      <thead><tr><th scope="col">Fund type</th><th scope="col">Funds</th><th scope="col">Value</th><th scope="col">1 year</th><th scope="col">Share</th><th scope="col">Mutual Fund Score</th></tr></thead>
      <tbody>{types.map((t) => <tr key={t.key}><td><b>{t.label}</b><small>{t.subs.slice(0, 3).join(", ")}{t.subs.length > 3 ? ` and ${t.subs.length - 3} more` : ""}</small></td><td className="n">{t.n}</td>
        <td className="n">{rs(t.value)}</td><td className={"n " + tone(t.r1y)}>{pc(t.r1y, 1)}</td>
        <td><span className="fd-shr"><span><i className="fd-dot-mf" style={{ width: `${tv ? ((t.value ?? 0) / tv * 100).toFixed(1) : 0}%` }} /></span>{tv && t.value != null ? Math.round(t.value / tv * 100) + "%" : MINUS}</span></td>
        <td>{r.score.locked ? <Link className="fd-lock" to="/plans">See plans</Link> : t.score == null ? <span className="fd-fa" title="Not scored yet">{MINUS}</span> : <FundScoreBadge score={t.score} label={fundWord(t.score) ?? ""} size="sm" />}</td></tr>)}</tbody>
    </table></div>
    <p className="fd-fine">Each fund's score, returns against its category, costs and the overlap between your funds are on MF portfolio. NAVs update after the market closes{d.navOn ? `; these are of ${dayMonth(d.navOn)}` : ""}.</p>
    <div className="fd-ft"><Link to="/mf-portfolio">Open MF portfolio →</Link></div>
  </>);
}

function EtfTab({ d }: { d: MoneyData }) {
  const r = d.classes.rows.find((x) => x.k === "etf")!;
  if (d.failed.etf) return <div className="fd-empty"><p>Your ETFs could not be loaded just now. This tries again by itself every 30 seconds.</p></div>;
  if (!d.etfItems.length) return <div className="fd-empty"><b>No ETFs added yet</b><p>Add the ETFs you hold on the ETF portfolio page to see their value and today's move here.</p><Link className="fd-btn" to="/etf-portfolio">Add your ETFs</Link></div>;
  const tv = d.etfItems.reduce((a, e) => a + (e.value ?? 0), 0);
  return (<>
    <Kpis r={r} />
    <div className="fd-mtw" data-p1-hide=""><table className="fd-mt">
      <thead><tr><th scope="col">ETF</th><th scope="col">Tracks</th><th scope="col">Value</th><th scope="col">Today</th><th scope="col">1 year</th><th scope="col">Share</th></tr></thead>
      <tbody>{d.etfItems.map((e) => <tr key={e.symbol}><td><Link to={`/etfs/${encodeURIComponent(e.symbol)}`}><b>{/^\d+$/.test(e.symbol) && e.name ? e.name : e.symbol}</b></Link><small>{e.name ?? ""}</small></td><td className="fd-tl">{e.tracks?.label ?? MINUS}</td>
        <td className="n">{e.value == null ? <span className="fd-fa" title="Add the quantity to see its value">{MINUS}</span> : rs(e.value)}</td><td className={"n " + tone(e.changePct)}>{pc(e.changePct)}</td><td className={"n " + tone(e.ret1y)} title={e.ret1yWhy ?? undefined}>{pc(e.ret1y, 1)}</td>
        <td><span className="fd-shr"><span><i className="fd-dot-etf" style={{ width: `${tv ? ((e.value ?? 0) / tv * 100).toFixed(1) : 0}%` }} /></span>{tv && e.value != null ? Math.round(e.value / tv * 100) + "%" : MINUS}</span></td></tr>)}</tbody>
    </table></div>
    <p className="fd-fine">Mutual Fund Score is not given for exchange-traded funds; tracking difference and costs are on ETF portfolio.</p>
    <div className="fd-ft"><Link to="/etf-portfolio">Open ETF portfolio →</Link></div>
  </>);
}

/** The line under the section's title, per tab. */
export function moneyNote(tab: MoneyTab, d: MoneyData): string {
  const when = d.priced ? `prices of ${dayMonth(d.priced)}` : null;
  if (tab === "all") return "Shares, funds and ETFs side by side. Open a row for its detail; every holding is on its portfolio page.";
  if (tab === "eq") return [`Equity · ${d.counts.eq} ${d.counts.eq === 1 ? "stock" : "stocks"}`, when, d.quarter ? `latest quarter ${d.quarter}` : null].filter(Boolean).join(" · ");
  if (tab === "watch") return `My watchlist · ${d.counts.watch} ${d.counts.watch === 1 ? "stock" : "stocks"} you follow but don't hold. Every list, with its notes and alerts, is on Watchlists.`;
  return `${CLASS_LABEL[tab]} · ${d.counts[tab]} ${nounOf(tab, d.counts[tab])}. Every holding, with sorts and alerts, is on its portfolio page.`;
}

export function MoneyBody({ d, tab, compact, full = false }: { d: MoneyData; tab: MoneyTab; compact: boolean; full?: boolean }) {
  const [open, setOpen] = useState<ClassKey | null>(null);
  const prismOn = d.model === "prism";
  return (
    <div id="fd-m-panel" role="tabpanel" aria-labelledby={"fd-mt-" + tab} className="fd-m">
      {tab === "all" && <AllTab d={d} open={open} setOpen={setOpen} compact={compact} />}
      {tab === "eq" && <><Kpis r={d.classes.rows[0]} /><EqTable rows={d.eq} kind="eq" compact={compact} quarter={d.quarter} prismOn={prismOn} full={full} /><div className="fd-ft"><Link to="/holdings">Open Equity portfolio →</Link></div></>}
      {tab === "mf" && <MfTab d={d} />}
      {tab === "etf" && <EtfTab d={d} />}
      {tab === "watch" && <><EqTable rows={d.wl} kind="watch" compact={compact} quarter={d.quarter} prismOn={prismOn} full={full} /><div className="fd-ft"><Link to="/watchlist">Open Watchlists: notes and alerts →</Link><Link to="/alerts">Alerts on followed stocks →</Link></div></>}
    </div>
  );
}

/** The expanded view: the same tab, every row and the wider columns, over the page. Esc or Close returns. */
export function MoneyExpanded({ d, tab, onClose }: { d: MoneyData; tab: MoneyTab; onClose: () => void }) {
  const box = useRef<HTMLDivElement>(null);
  useEffect(() => {
    const k = (e: KeyboardEvent) => { if (e.key === "Escape") onClose(); };
    document.addEventListener("keydown", k); box.current?.focus();
    const o = document.body.style.overflow; document.body.style.overflow = "hidden";
    return () => { document.removeEventListener("keydown", k); document.body.style.overflow = o; };
  }, [onClose]);
  return (
    <div className="fd-xv" role="dialog" aria-modal="true" aria-labelledby="fd-xv-h" onClick={(e) => { if (e.target === e.currentTarget) onClose(); }}>
      <div className="fd-xv-in" ref={box} tabIndex={-1}>
        <div className="fd-xv-hd"><h2 id="fd-xv-h" className="fd-serif">Your money · {TABS.find(([k]) => k === tab)?.[1]}</h2><button type="button" className="fd-btn" onClick={onClose}>Close</button></div>
        <p className="fd-note">{moneyNote(tab, d)}</p>
        <MoneyBody d={d} tab={tab} compact={false} full />
      </div>
    </div>
  );
}

