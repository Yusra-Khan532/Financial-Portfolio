// Task #616 (dashboard pack 01, Your money): section 01 of the dashboard. Tabs All · Equity · Mutual funds · ETFs · Watchlist with counts, the eye
// (Hide amounts, Alt+H), the expanded view and ⋯. All: one row per asset class (value, today in ₹ and %, 1 year, share of total, its score, the trend
// words), the total row and "Moved most today". Equity and Watchlist: the holdings table with search, filters, Sort, Columns and group bands. Mutual
// funds and ETFs: the figures and a row per fund type / per ETF. Every rupee amount of the member's money sits inside data-p1-hide (masked by the eye);
// prices, percentages, counts and scores stay. Every blank says why. Describes; never advises.
import { useEffect, useMemo, useRef, useState, type ReactNode } from "react";
import { Link } from "react-router";
import { useQueries, useQuery } from "@tanstack/react-query";
import { apiSend, useQuotesFor, type Financials } from "../../../lib/api";
import { quoteMap } from "../../../lib/globalSearch";
import { useMfPortfolio } from "../../../lib/mfPortfolio";
import { useEtfPortfolio } from "../../../lib/etfPortfolio";
import { usePlanModel, usePlanPrism, scoreView } from "../../../lib/planScore";
import { capBucket } from "../../../lib/capBuckets";
import { useLeadershipList } from "../../../lib/leadership";
import { isLive, niftyOf, useIndices } from "../../../lib/indices";
import { useIndexCloses } from "../../../lib/fdMarket";
import { yoyLabel, quarterEndLabel, dayMonth } from "../../../lib/dashboard";
import { aggOf } from "../../../lib/ledger";
import type { DashPick } from "../../../lib/dashPick";
import type { Row } from "../../../lib/screener";
import { MINUS, nf } from "../../../lib/format";
import { Icon } from "../../../lib/icons";
import { coOf } from "../../../lib/fdNames";
import { MY_REPORT_PATH, useMyReport } from "../../../lib/myReport";
import { prismWord5 } from "../../../lib/equityTop";
import { FundScoreBadge } from "../../ScoreBadge";
import { prismWordBand } from "../../../lib/scoreBands";
import { HideAmountsButton } from "../../../p1/hide/HideAmounts";
import {
  CLASS_LABEL, NO_FILT, SCORE_FILTERS, biggestMove, classRow, filterEq, fundWord, isFilt, middleWord, moversOf, nounOf, peerSignal, profitSignal, scoreSpread,
  profitGrew, profitReported, sectorsOf, sortEq, strongValue, trendArrow, trendTone, upDown, withShares, yearReturn,
  type ClassKey, type ClassRow, type DayFilter, type EqFilt, type EqRow, type EqSortKey, type Item, type MoneyTab, type Periods, type Size, type TrendFilter,
} from "../../../lib/fdMoney";
import type { Resolved } from "../../../lib/dashPick";
import { DrawerList, FdInfo, SeeAll, useFdDrawer } from "./Kit";
import { financialsOf } from "../../../lib/finBatch";   // task #660 (A1c): one call for all the companies on the Dashboard
import { revenueForRatios } from "../../../stock/sanityNotes789";   // task #940: no growth to or from a zero revenue

const sign = (v: number) => (v > 0 ? "+" : v < 0 ? MINUS : "");
const pc = (v: number | null | undefined, d = 2) => (v == null ? MINUS : sign(v) + nf(Math.abs(v), d) + "%");
const rs = (v: number | null | undefined, signed = false) => (v == null ? MINUS : (signed ? sign(v) : "") + "₹" + Math.round(Math.abs(v)).toLocaleString("en-IN"));
const tone = (v: number | null | undefined) => (v == null || Math.abs(v) < 0.005 ? "fd-fa" : v > 0 ? "fd-up" : "fd-dn");
const PEER_WORD = { leader: "Leader", in_line: "In line", laggard: "Laggard" } as const;
const CLASS_DOT: Record<ClassKey, string> = { eq: "fd-dot-eq", mf: "fd-dot-mf", etf: "fd-dot-etf" };

export type MoneyIn = { pick: DashPick; held: ReadonlySet<string>; followed: { symbol: string; name: string | null }[]; watch: ReadonlySet<string>; rows: Row[]; funds: boolean };

/** Task #748 (pack 01 §2): which portfolio the picker reads: "all", one portfolio's id, or "many" (chosen per kind under "Choose for each kind"). */
export function pickSel(pick: DashPick): string {
  const one = (r: Resolved) => (r === "all" ? null : r.length === 1 ? r[0] : "many");
  const e = one(pick.choice.equity), t = one(pick.choice.etf);
  if (e == null && t == null) return "all";
  if (e === "many" || t === "many" || (e && t && e !== t)) return "many";
  return (e ?? t) as string;
}
/** What a picked portfolio holds: its shares and ETFs only; mutual funds keep their own fund books, so they count under All portfolios. */
export function pickHas(pick: DashPick): Record<ClassKey, boolean> {
  const sel = pickSel(pick);
  if (sel === "all" || sel === "many") return { eq: true, mf: true, etf: true };
  return { eq: pick.accounts.equity.some((a) => a.id === sel), mf: false, etf: pick.accounts.etf.some((a) => a.id === sel) };
}

/** Every figure of the section, asked for once (the tabs share it). */
export function useMoney({ pick, held, followed, watch, rows, funds: fundsOn }: MoneyIn) {
  const model = usePlanModel();
  const has = pickHas(pick);
  const heldSyms = useMemo(() => (has.eq ? [...held].sort() : []), [held, has.eq]);
  const watchSyms = useMemo(() => followed.map((f) => f.symbol).filter((s) => watch.has(s) && !held.has(s)), [followed, watch, held]);
  const allSyms = useMemo(() => [...heldSyms, ...watchSyms], [heldSyms, watchSyms]);
  const quotes = useQuotesFor(allSyms), qm = quoteMap(quotes.data);
  const mf = useMfPortfolio(fundsOn, pick.param.mf), etf = useEtfPortfolio(fundsOn, pick.param.etf);
  const mfHold = has.mf ? (mf.data?.holdings ?? []).filter((h) => (h.units ?? 0) > 0 || h.current != null) : [];
  const etfItems = has.etf ? (etf.data?.items ?? []).filter((e) => !e.gone) : [];
  const codes = mfHold.map((h) => h.code), etfSyms = etfItems.map((e) => e.symbol);
  const per = useQuery({
    queryKey: ["money-periods", heldSyms.join(","), codes.join(","), etfSyms.join(",")],
    queryFn: () => apiSend<{ today: string; shares: Record<string, Periods>; funds: Record<string, Periods>; etfs: Record<string, Periods> }>("POST", "/api/me/money-periods", { shares: heldSyms, funds: codes, etfs: etfSyms }),
    enabled: heldSyms.length + codes.length + etfSyms.length > 0, staleTime: 10 * 60_000, retry: false,
  });
  const pm = usePlanPrism(allSyms, model);
  const bySym = useMemo(() => new Map(rows.map((r) => [r.symbol, r])), [rows]);
  // Task #748 rework (17 Dec 2026): the first load sent ~460 requests, one /api/stocks/{symbol}/leadership per company and one /financials per ETF
  // (the batch has none for an ETF, so each fell back to the single route). The peer labels now come in one /api/leadership/list call (300 a piece,
  // as the Watchlists page), and results are asked only for companies (in the price universe, or a BSE code): an ETF has no results to read.
  const isCo = (s: string) => /^\d+$/.test(s) || bySym.has(s);
  const fins = useQueries({ queries: allSyms.map((s) => ({ queryKey: ["stock", s, "/financials"], queryFn: () => financialsOf<Financials>(s), staleTime: 60_000, retry: false, enabled: isCo(s) })) });
  const leadList = useLeadershipList(allSyms), leadRows = leadList.data?.available ? leadList.data.rows : null;
  const nameOf = new Map(followed.map((f) => [f.symbol, f.name]));

  const eqRow = (s: string, i: number): EqRow => {
    const q = qm.get(s), r = bySym.get(s), v = scoreView(pm[s]), p = pm[s] && pm[s] !== "error" ? pm[s] : null;
    const score = v.score != null && p?.final != null ? prism1(p.final) : null;   // the stored score to one decimal (scoreView rounds it to a whole number)
    const pl = fins[i]?.data?.quarterly?.pl, l = leadRows?.[s];
    const rev = pl ? yoyLabel(revenueForRatios(pl.rows.revenue || []), pl.periodEnds) : null, np = pl ? yoyLabel(pl.rows.net_profit, pl.periodEnds) : null;
    const finWhy = fins[i]?.isError ? "Results not available for this company yet" : null;
    return {
      sym: s, name: nameOf.get(s) ?? r?.name ?? null, ind: r?.cls_industry ?? r?.nse_industry ?? null, size: (capBucket(r?.market_cap ?? null)?.short as Size | undefined) ?? null,
      price: q?.price ?? r?.price ?? null, today: q?.chg ?? r?.change_pct ?? null, prism: model === "prism" ? score : null, band: model === "prism" ? scoreWord({ score, word: v.word }) : null, prismWhy: v.pending ? "Loading" : v.why,
      st: p?.shortTerm?.word ?? null, lt: p?.longTerm?.word ?? null,
      peer: l && l.available ? { w: PEER_WORD[l.label], rank: l.rank, of: l.ranked } : null,
      rev: rev ? { pct: rev.pct, text: rev.text, why: finWhy ?? rev.reason } : finWhy ? { pct: null, text: null, why: finWhy } : null,
      prof: np ? { pct: np.pct, text: np.text, why: finWhy ?? np.reason } : finWhy ? { pct: null, text: null, why: finWhy } : null,
    };
  };
  const eq = heldSyms.map((s, i) => {   // task #748 (pack 01 §4): quantity, value and today's move in rupees for each share held
    const r = eqRow(s, i), qty = aggOf(pick.holdings, s, "all")?.qty ?? null, value = qty != null && r.price != null ? qty * r.price : null;
    return { ...r, held: true, qty, value, todayRs: value != null && r.today != null ? value - value / (1 + r.today / 100) : null };
  });
  const wl = watchSyms.map((s, i) => ({ ...eqRow(s, heldSyms.length + i), held: false }));
  const P = per.data;
  const eqItems: Item[] = heldSyms.map((s, i) => {
    const qty = aggOf(pick.holdings, s, "all")?.qty ?? null, price = eq[i].price;
    return { key: s, value: qty != null && price != null ? qty * price : null, chg: eq[i].today, w: P?.shares[s]?.w ?? null, m: P?.shares[s]?.m ?? null, y: P?.shares[s]?.y ?? bySym.get(s)?.return_1y ?? null };
  });
  const mfItems: Item[] = mfHold.map((h) => ({ key: String(h.code), value: h.current, chg: h.change?.pct ?? null, w: P?.funds[String(h.code)]?.w ?? null, m: P?.funds[String(h.code)]?.m ?? null, y: h.returns?.r1y ?? null }));
  const etfIt: Item[] = etfItems.map((e) => ({ key: e.symbol, value: e.value ?? null, chg: e.changePct ?? null, w: P?.etfs[e.symbol]?.w ?? null, m: P?.etfs[e.symbol]?.m ?? null, y: e.ret1y ?? null }));
  const scored = eq.filter((r) => r.prism != null);
  const avgPrism = scored.length ? prism1(scored.reduce((a, r) => a + (r.prism as number), 0) / scored.length) : null;
  const sum = mf.data?.summary;
  // task #748 (pack 01 §5, §6): one row per fund (a second folio of the same scheme says so) and per ETF (a followed one, with no quantity, says "Followed")
  const seen = new Map<number, number>();
  const mfRows = mfHold.map((h) => { const k = (seen.get(h.code) ?? 0) + 1; seen.set(h.code, k);
    const v = h.current ?? null, c = h.change?.pct ?? null;
    return { code: h.code, key: h.id, name: h.name ?? `Scheme ${h.code}`, cat: h.categoryLabel ?? h.category ?? null, folio2: k > 1, value: v, chg: c,
      rs: v != null && c != null ? v - v / (1 + c / 100) : null, y1: h.returns?.r1y ?? null, score: h.score?.final ?? null, locked: !!h.score?.locked }; });
  // task 748 D-06: the server's held flag; units above zero when an older answer lacks it
  const etfRows = etfItems.map((e) => { const held = e.held ?? (e.qty ?? 0) > 0, v = held ? e.value ?? null : null, c = e.changePct ?? null;
    return { sym: e.symbol, name: e.name ?? null, tracks: e.tracks?.label ?? null, held, value: v, chg: c, rs: v != null && c != null ? v - v / (1 + c / 100) : null, y1: e.ret1y ?? null, y1Why: e.ret1yWhy ?? null }; });
  const classes = withShares([
    classRow("eq", eqItems, { score: model === "prism" ? { kind: "prism", value: avgPrism, label: avgPrism == null ? null : prismWord5(avgPrism), locked: false,
      why: avgPrism == null ? (!heldSyms.length ? "No shares added yet." : eq.some((r) => /could not be loaded/.test(r.prismWhy ?? "")) ? "The Prism Fundamental scores could not be loaded. Try again in a moment." : eq.some((r) => r.prismWhy === "Loading") ? "Loading" : "FinLit Prism has not rated your shares yet.") : `Average of your ${scored.length} rated ${scored.length === 1 ? "share" : "shares"}` }
      : { kind: "prism", value: null, label: null, locked: true, why: "FinLit Prism comes with a plan that has it." },
      st: middleWord(eq.map((r) => r.st)), lt: middleWord(eq.map((r) => r.lt)) }),
    classRow("mf", mfItems, { score: { kind: "mfs", value: sum?.score?.value != null ? Math.round(sum.score.value) : null, label: sum?.score?.label ?? fundWord(sum?.score?.value ?? null), locked: !!sum?.score?.locked,
      why: sum?.score?.locked ? "The Mutual Fund Score comes with Gold." : sum?.score?.why ?? (mfItems.length ? `Average of your ${mfItems.length} ${nounOf("mf", mfItems.length)}` : mf.isError && !mf.data ? "Your mutual funds could not be loaded just now." : "No mutual funds added yet.") } }),
    classRow("etf", etfIt, { score: { kind: "none", value: null, label: null, locked: false, why: "ETFs get no Mutual Fund Score" } }),
  ]);
  const idx = useIndices();   // the market's last close, when the quotes carry no date of their own
  const priced = [...qm.values()].map((q) => q.date).filter((d): d is string => !!d).sort().pop() ?? (idx.data?.asOf ? idx.data.asOf.slice(0, 10) : null);
  const navOn = mf.data?.dataDate ?? null;
  // task #748 rework (17 Dec 2026): mid-session the Total row said "Prices at the 17 Dec close"; while today's levels are live it says "Live 10:25 IST"
  const liveAt = isLive(idx.data, niftyOf(idx.data)) ? new Date().toLocaleTimeString("en-GB", { hour: "2-digit", minute: "2-digit", hour12: false, timeZone: "Asia/Kolkata" }) : null;
  const quarter = fins.map((f) => f.data?.quarterly?.pl?.periodEnds?.slice(-1)[0]).filter((x): x is string => !!x).sort().pop() ?? null;
  const loading = (allSyms.length > 0 && quotes.isPending) || pick.holdings === undefined;   // pending, not loading: in a background tab the second try waits until the tab is shown
  const pricesFailed = quotes.isError && !quotes.data;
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
  // Task #660 (W1, 29 Dec 2026): the total, its percentage, Dragging and Lifting stood on the page before the ETFs were in, so a day's gain could read as a
  // loss for some seconds. Until every kind of holding the plan has is in (or has failed, which `missing` says), nothing is added up: "Adding up…".
  const adding = !missing && (loading || (fundsOn && has.mf && mf.isPending) || (fundsOn && has.etf && etf.isPending));
  const shown = missing || adding ? { rows: classes.rows.map((r) => ({ ...r, share: null })), total: { ...classes.total, value: null, today: null, todayPct: null, week: null, month: null, y1: null } } : classes;
  const etfHeld = etfRows.filter((e) => e.held).length;
  const closes = useIndexCloses("NIF50");   // task #748 rework: the chart's own query, asked once for the page (lib/fdMarket)
  const ud = { eq: upDown(eq.map((r) => r.today)), mf: upDown(mfRows.map((f) => f.chg)), etf: upDown(etfRows.filter((e) => e.held).map((e) => e.chg)) };
  return { model, eq, wl, watch, mfRows, etfRows, ud, nifty1y: yearReturn(closes.data), classes: shown, failed, missing, adding, sharesOnly: !fundsOn, mfHold, etfItems, periods: P, priced, liveAt, navOn, quarter: quarter ? quarterEndLabel(quarter) : null, loading, pricesFailed, fundsLoading: mf.isLoading || etf.isLoading,
    /** task #660 (01-ph5): a fund or ETF book still on its way (its count is not known yet, so it is never shown as 0) */ booksLoading: { mf: has.mf && mf.isLoading, etf: has.etf && etf.isLoading },
    counts: { all: heldSyms.length + mfHold.length + etfHeld, eq: heldSyms.length, mf: mfHold.length, etf: etfItems.length, watch: watch.size, etfHeld } as Record<MoneyTab | "etfHeld", number> };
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

/* ================================================================================================================================================
 * Task #748 (developer pack of 16 Dec 2026, 01 Your money §1 to §10): the summary bar, the tab row with the portfolio picker and Hide amounts right
 * above the table, the All table (no score or trend columns), the Equity tab (search and four filters, 6 rows, See all), Mutual funds (the week's
 * checks strip and a row per fund), ETFs, Watchlist, "What your stocks say" (two chips), "Moved most today" (4 cards) and the links.
 * Every rupee amount of the member's money sits inside data-p1-hide (masked by Hide amounts); prices, percentages, counts and scores stay.
 * ============================================================================================================================================== */
type Tab5 = { k: MoneyTab; label: ReactNode; n: number };
// Task #748 (team, 18 Dec 2026, point 3): a share is named, never coded: the name without "Ltd" first, the code on the small line, the full name on hover
// (U-08 kept: a BSE code is never shown as a name)
const lab = (sym: string, name: string | null | undefined) => coOf(sym, name).name;
const codeOf = (sym: string, name: string | null | undefined) => coOf(sym, name).code;
const fullOf = (sym: string, name: string | null | undefined) => coOf(sym, name).full;
const shortFund = (n: string) => n.replace(/\s*-\s*(Direct|Regular).*$/i, "").replace(/ Fund\b.*$/i, "");

/** The section head's own tool: expand (desktop), per the pack. */
export function MoneyTools({ onExpand }: { onExpand: () => void }) {
  return <button type="button" className="fd-ib fd-hs" aria-label="Expand Your money" title="Expand" onClick={onExpand}><Icon name="expand" size={16} /></button>;
}

/** The portfolio picker: All portfolios, then each Equity and ETF portfolio (mutual funds keep their own fund books, so they stay under All). */
export function PfPicker({ pick, onKinds }: { pick: DashPick; onKinds?: () => void }) {
  const [open, setOpen] = useState(false), box = useRef<HTMLDivElement>(null);
  useEffect(() => { if (!open) return; const f = (e: MouseEvent) => { if (!box.current?.contains(e.target as Node)) setOpen(false); }; const k = (e: KeyboardEvent) => { if (e.key === "Escape") setOpen(false); };
    document.addEventListener("mousedown", f); document.addEventListener("keydown", k); return () => { document.removeEventListener("mousedown", f); document.removeEventListener("keydown", k); }; }, [open]);
  const ids = [...new Set([...pick.accounts.equity.map((a) => a.id), ...pick.accounts.etf.map((a) => a.id)])];
  const acc = (id: string) => { const e = pick.accounts.equity.find((a) => a.id === id), t = pick.accounts.etf.find((a) => a.id === id); return { name: (e ?? t)!.name, from: (e ?? t)!.from, eq: e?.n ?? 0, etf: t?.n ?? 0 }; };
  const cur = pickSel(pick);
  const label = cur === "all" ? "All portfolios" : cur === "many" ? "Some portfolios" : acc(cur).name;
  const choose = (id: string) => { const c = id === "all" ? "all" : [id]; pick.set("equity", c); pick.set("etf", c); if (id === "all") pick.set("mf", "all"); setOpen(false); };
  const sub = (a: { eq: number; etf: number }) => [a.eq && `${a.eq} ${a.eq === 1 ? "share" : "shares"}`, a.etf && `${a.etf} ${a.etf === 1 ? "ETF" : "ETFs"}`].filter(Boolean).join(" · ") || "Nothing added yet";
  return (
    <div className="fd-pf" ref={box}>
      <button type="button" className="fd-pfb" aria-haspopup="menu" aria-expanded={open} onClick={() => setOpen(!open)}><Icon name="wallet" size={15} /><span>{label}</span><Icon name="chevronDown" size={13} /></button>
      {open && <div className="fd-pfm" role="menu" aria-label="Which portfolios">
        <button type="button" role="menuitemradio" aria-checked={cur === "all"} className={cur === "all" ? "on" : ""} onClick={() => choose("all")}><span>All portfolios</span><small>Shares, funds and ETFs</small></button>
        {ids.length > 0 && <><div className="sep" /><div className="grp">Equity and ETF portfolios</div></>}
        {ids.map((id) => { const a = acc(id); return <button key={id} type="button" role="menuitemradio" aria-checked={cur === id} className={cur === id ? "on" : ""} onClick={() => choose(id)}><span>{a.name}<small> · {a.from}</small></span><small>{sub(a)}</small></button>; })}
        <div className="sep" />
        {onKinds && <button type="button" role="menuitem" onClick={() => { setOpen(false); onKinds(); }}><span>Choose for each kind</span><small>→</small></button>}
        <Link role="menuitem" to="/my-investments" onClick={() => setOpen(false)}><span>Manage portfolios</span><small>→</small></Link>
      </div>}
    </div>);
}

function UdCell({ u }: { u: { up: number; dn: number; n: number } }) {
  if (!u.n) return <span className="fd-fa" title="No move known yet">{MINUS}</span>;
  return <div className="fd-udc"><span className="fd-udb" aria-hidden="true"><i className="u" style={{ width: `${(u.up / u.n) * 100}%` }} /><i className="d" style={{ width: `${(u.dn / u.n) * 100}%` }} /></span>
    <span className="fd-udt"><span><b className="fd-up">{u.up}</b> up</span> · <span><b className="fd-dn">{u.dn}</b> down</span></span></div>;
}

/** §1 The summary bar: Value · Today · 1 year · Holdings (held ETFs only; a followed ETF is not a holding). Phone: 2 × 2. */
export function SumBar({ d, pickName }: { d: MoneyData; pickName: string }) {
  const t = d.classes.total, all = d.ud.eq.up + d.ud.mf.up + d.ud.etf.up, alldn = d.ud.eq.dn + d.ud.mf.dn + d.ud.etf.dn;
  return (
    <div className="fd-sumbar">
      <div className="fd-sumc fd-sumc1"><span className="k">Value</span>{d.adding ? <b className="fd-adding" role="status">Adding up…</b> : <b data-p1-hide="">{rs(t.value)}</b>}<small>{pickName}</small></div>
      <div className="fd-sumc"><span className="k">Today</span><b className={tone(t.today)} data-p1-hide="">{t.today == null ? MINUS : rs(t.today, true)}</b>
        <small><span className={tone(t.todayPct)}>{pc(t.todayPct)}</span> · <span className="fd-up">{all} up</span> · <span className="fd-dn">{alldn} down</span></small></div>
      <div className="fd-sumc"><span className="k">1 year</span><b className={tone(t.y1)}>{pc(t.y1, 1)}</b><small>{d.nifty1y == null ? "Nifty 50 needs a year of stored closes" : <>Nifty 50 <span className={tone(d.nifty1y)}>{pc(d.nifty1y, 1)}</span></>}</small></div>
      <div className="fd-sumc"><span className="k">Holdings</span><b>{d.counts.all}</b><small>{d.counts.eq} {d.counts.eq === 1 ? "share" : "shares"} · {d.counts.mf} {d.counts.mf === 1 ? "fund" : "funds"} · {d.counts.etfHeld} {d.counts.etfHeld === 1 ? "ETF" : "ETFs"}</small></div>
    </div>);
}

/** Task #660 (01-ph4): the line under a name (company · industry) stays one line with "…" in the table, so it carries its full words as a title. */
const NameLine = ({ t }: { t: string }) => <small title={t || undefined}>{t}</small>;

/** §2 The tab row: tabs on the left; the portfolio picker and Hide amounts on the right, directly above the table. */
function TabRow({ d, tab, onTab, pick, onKinds }: { d: MoneyData; tab: MoneyTab; onTab: (t: MoneyTab) => void; pick?: DashPick; onKinds?: () => void }) {
  const tabs: Tab5[] = [{ k: "all", label: "All", n: d.counts.all }, { k: "eq", label: "Equity", n: d.counts.eq },
    { k: "mf", label: <><span className="fd-hs">Mutual funds</span><span className="fd-ss">Funds</span></>, n: d.counts.mf }, { k: "etf", label: "ETFs", n: d.counts.etf }, { k: "watch", label: "Watchlist", n: d.counts.watch }];
  // task #660 (01-ph5): while the fund or ETF book loads, its tab (and All, which counts it) shows no count and says it is loading (aria-busy);
  // "None added yet" only once the answer says none
  const busy = (k: MoneyTab) => (k === "mf" ? d.booksLoading.mf : k === "etf" ? d.booksLoading.etf : k === "all" ? d.booksLoading.mf || d.booksLoading.etf : false);
  const usable = (t: Tab5) => t.k === "all" || t.k === "watch" || t.n > 0 || busy(t.k);
  const keyNav = (e: React.KeyboardEvent) => {
    if (e.key !== "ArrowRight" && e.key !== "ArrowLeft") return;
    const on = tabs.filter(usable), i = on.findIndex((t) => t.k === tab), n = on[(i + (e.key === "ArrowRight" ? 1 : on.length - 1)) % on.length].k;
    onTab(n); requestAnimationFrame(() => document.getElementById("fd-mt-" + n)?.focus());
  };
  return (
    <div className="fd-tabrow">
      <div className="fd-seg fd-mtabs" role="tablist" aria-label="Which investments" onKeyDown={keyNav}>
        {tabs.map((t) => <button key={t.k} id={"fd-mt-" + t.k} type="button" role="tab" aria-selected={tab === t.k} aria-controls="fd-m-panel" tabIndex={tab === t.k ? 0 : -1}
          className={tab === t.k ? "on" : ""} disabled={!usable(t)} title={busy(t.k) ? "Loading" : usable(t) ? undefined : "None added yet"} aria-busy={busy(t.k) || undefined} onClick={() => onTab(t.k)}>
          {t.label} {busy(t.k) ? <><small className="fd-tbusy" aria-hidden="true">…</small><span className="fd-vh">loading</span></> : <small>{t.n}</small>}</button>)}
      </div>
      <div className="fd-pfctl">{pick && <PfPicker pick={pick} onKinds={onKinds} />}<HideAmountsButton className="fd-m-eye" /></div>
    </div>);
}

/** §3 The All table: Investments | Value | Today | Up or down today | Biggest move today | 1 year | Share of total | ›. A row opens its tab. */
function AllTab({ d, onTab, picked }: { d: MoneyData; onTab: (t: MoneyTab) => void; picked: boolean }) {
  const { rows, total } = d.classes;
  const big: Record<ClassKey, { label: string; rs: number | null } | null> = {
    eq: biggestMove(d.eq.map((r) => ({ label: lab(r.sym, r.name), rs: r.todayRs ?? null }))),
    mf: biggestMove(d.mfRows.map((f) => ({ label: shortFund(f.name), rs: f.rs }))),
    etf: biggestMove(d.etfRows.filter((e) => e.held).map((e) => ({ label: lab(e.sym, e.name), rs: e.rs }))),
  };
  const subOf = (k: ClassKey, r: ClassRow) => d.failed[k] ? "Could not be loaded" : k === "mf" ? `${r.count} ${r.noun}${d.navOn ? ` · NAV ${dayMonth(d.navOn)}` : ""}` : k === "etf" ? `${d.counts.etfHeld} held${d.counts.etf > d.counts.etfHeld ? ` · ${d.counts.etf - d.counts.etfHeld} followed` : ""}` : `${r.count} ${r.noun}`;
  const U = { up: d.ud.eq.up + d.ud.mf.up + d.ud.etf.up, dn: d.ud.eq.dn + d.ud.mf.dn + d.ud.etf.dn, n: d.ud.eq.n + d.ud.mf.n + d.ud.etf.n };
  const when = d.liveAt ? `Live ${d.liveAt} IST` : d.priced ? `Prices at the ${dayMonth(d.priced)} close` : "Prices at the last close";
  const shown = rows.filter((r) => r.k === "eq" || r.count > 0);
  return (<>
    {d.missing && <p className="fd-wnone" role="status">{d.missing}</p>}
    <div className="fd-tbl fd-atbl" data-p1-hide="">
      <table>
        <thead><tr><th scope="col" className="l">Investments</th><th scope="col">Value<span className="fd-ss"> and today</span></th><th scope="col" className="fd-hs">Today</th><th scope="col" className="fd-hs">Up or down today</th>
          <th scope="col" className="fd-hs">Biggest move today</th><th scope="col" className="fd-hs">1 year</th><th scope="col" className="fd-hs fd-shc">Share of total</th><th scope="col" className="fd-hs"><span className="fd-vh">Open</span></th></tr></thead>
        <tbody>{shown.map((r) => (
          <tr key={r.k} className="fd-click" tabIndex={0} aria-label={`Open the ${r.label} tab`} onClick={() => onTab(r.k)} onKeyDown={(e) => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); onTab(r.k); } }}>
            <td className="l"><span className="fd-an"><i className={CLASS_DOT[r.k]} aria-hidden="true" /><span><b>{r.label}</b><small>{subOf(r.k, r)}</small><small className="fd-ss fd-udt"><span>{d.ud[r.k].up} up</span> · <span>{d.ud[r.k].dn} down today</span></small></span></span></td>
            <td>{r.value == null ? <span className="fd-fa" title={d.failed[r.k] ? "This list could not be loaded just now" : r.count ? "No quantity or price yet" : "None added yet"}>{MINUS}</span> : rs(r.value)}
              <span className={"s2 fd-ss " + tone(r.today)}>{r.today == null ? MINUS : rs(r.today, true)} · {pc(r.todayPct)}</span></td>
            <td className={"fd-hs " + tone(r.today)}>{r.today == null ? MINUS : rs(r.today, true)}<span className="s2">{pc(r.todayPct)}</span></td>
            <td className="fd-hs"><UdCell u={d.ud[r.k]} /></td>
            <td className="fd-hs">{big[r.k] ? <span className="fd-bigm"><b>{big[r.k]!.label}</b><span className={tone(big[r.k]!.rs)}>{rs(big[r.k]!.rs, true)}</span></span> : <span className="fd-fa">{MINUS}</span>}</td>
            <td className={"fd-hs " + tone(r.y1)}>{pc(r.y1, 1)}</td>
            <td className="fd-hs fd-shc"><span className="fd-share"><span><i className={CLASS_DOT[r.k]} style={{ width: `${(r.share ?? 0).toFixed(1)}%` }} /></span>{r.share == null ? MINUS : Math.max(1, Math.round(r.share)) + "%"}</span></td>
            <td className="fd-hs fd-gocell" aria-hidden="true">›</td>
          </tr>))}
          <tr className="fd-total"><td className="l">Total</td><td>{d.adding ? "Adding up…" : rs(total.value)}<span className={"s2 fd-ss " + tone(total.today)}>{total.today == null ? MINUS : rs(total.today, true)} · {pc(total.todayPct)}</span></td>
            <td className={"fd-hs " + tone(total.today)}>{total.today == null ? MINUS : rs(total.today, true)}<span className="s2">{pc(total.todayPct)}</span></td>
            <td className="fd-hs"><UdCell u={U} /></td><td className="fd-hs fd-fa fd-tnote">{when}</td><td className={"fd-hs " + tone(total.y1)}>{pc(total.y1, 1)}</td><td className="fd-hs fd-shc">{total.value ? "100%" : MINUS}</td><td className="fd-hs" /></tr>
        </tbody>
      </table>
    </div>
    {picked && <p className="fd-fine">Mutual funds are kept in their own fund books, so they show under All portfolios.</p>}
  </>);
}

function Pill({ r, on }: { r: EqRow; on: boolean }) {
  if (!on) return <Link className="fd-lock" to="/plans" title="FinLit Prism comes with a plan that has it">See plans</Link>;
  if (r.prism == null) return <span className="fd-fa" title={r.prismWhy ?? "FinLit Prism has not rated this company yet"}>Not rated</span>;
  return <PrismOne score={r.prism} />;
}
function Trend({ w, why }: { w: string | null; why: string }) {
  return w ? <span className={"fd-tr " + trendTone(w)}><span aria-hidden="true">{trendArrow(w)}</span> {w}</span> : <span className="fd-fa" title={why}>{MINUS}<span className="fd-vh">{why}</span></span>;
}
function SortTh({ k, label, st, set, cls = "" }: { k: EqSortKey; label: string; st: [EqSortKey, 1 | -1]; set: (s: [EqSortKey, 1 | -1]) => void; cls?: string }) {
  const on = st[0] === k;
  return <th scope="col" className={cls} aria-sort={on ? (st[1] === 1 ? "ascending" : "descending") : "none"}>
    <button type="button" className="fd-sortb" onClick={() => set(on ? [k, st[1] === 1 ? -1 : 1] : [k, k === "name" ? 1 : -1])}>{label}<span className="ar" aria-hidden="true">{on ? (st[1] < 0 ? "▼" : "▲") : "↕"}</span></button></th>;
}

/** §4 The Equity tab: search (name, symbol or industry, live) · All scores · Any trend · All sectors · All / Up today / Down today, the counter
 *  "7 of 114 · Clear"; Stock | Qty | Value | Today (% and ₹) | Fundamental score | Short-term | Long-term, sortable; 6 rows, then See all. */
export function EqTab({ d, full = false, onAll }: { d: MoneyData; full?: boolean; onAll?: () => void }) {
  const [f, setF] = useState<EqFilt>(NO_FILT), [st, setSt] = useState<[EqSortKey, 1 | -1]>(["value", -1]);
  const prismOn = d.model === "prism", secs = sectorsOf(d.eq);
  const list = sortEq(filterEq(d.eq, f), st[0], st[1]), on = isFilt(f);
  const rows = full ? list : list.slice(0, 6);
  if (!d.eq.length) return <div className="fd-empty"><b>No shares in this portfolio yet</b><p>Add the shares you hold, by name or from your broker's file, to see them here.</p><Link className="fd-btn" to="/holdings">Add your shares</Link></div>;
  const sel = (label: string, v: string, opts: [string, string][], set: (v: string) => void) =>
    <label className={"fd-fsel" + (v ? " on" : "")}><span className="fd-vh">{label}</span><select aria-label={label} value={v} onChange={(e) => set(e.target.value)}>{opts.map(([k, l]) => <option key={k} value={k}>{l}</option>)}</select></label>;
  return (<div className="fd-eq">
    <div className="fd-tbar">
      <label className="fd-srch"><Icon name="search" size={15} /><span className="fd-vh">Search your shares</span>
        <input type="search" value={f.q} onChange={(e) => setF({ ...f, q: e.target.value })} placeholder="Search name, symbol or industry" autoComplete="off" /></label>
      <div className="fd-fsels">
        {prismOn && sel("Fundamental score", f.band, [["", "All scores"], ...SCORE_FILTERS.map((b) => [b, b] as [string, string])], (v) => setF({ ...f, band: v as EqFilt["band"] }))}
        {prismOn && sel("Short-term trend", f.trend, [["", "Any trend"], ["up", "Short-term rising"], ["side", "Short-term sideways"], ["down", "Short-term falling"]], (v) => setF({ ...f, trend: v as TrendFilter }))}
        {secs.length > 1 && sel("Sector", f.sec, [["", "All sectors"], ...secs.map((x) => [x, x] as [string, string])], (v) => setF({ ...f, sec: v }))}
        <div className="fd-seg fd-sm" role="group" aria-label="Today's move">{([["all", "All"], ["up", "Up today"], ["down", "Down today"]] as [DayFilter, string][]).map(([k, l]) =>
          <button key={k} type="button" className={f.day === k ? "on" : ""} aria-pressed={f.day === k} onClick={() => setF({ ...f, day: k })}>{l}</button>)}</div>
      </div>
      <span className="fd-tcount" aria-live="polite">{on ? <><b>{list.length}</b> of {d.eq.length} <button type="button" className="fd-lk" onClick={() => setF(NO_FILT)}>Clear</button></> : `${d.eq.length} ${d.eq.length === 1 ? "share" : "shares"}`}</span>
    </div>
    <div className="fd-tbl" data-p1-hide="">
      <table aria-label="Your shares">
        <thead><tr><SortTh k="name" label="Stock" st={st} set={setSt} cls="l" /><SortTh k="qty" label="Qty" st={st} set={setSt} cls="fd-hs" /><SortTh k="value" label="Value" st={st} set={setSt} />
          <SortTh k="today" label="Today" st={st} set={setSt} /><SortTh k="prism" label="Fundamental score" st={st} set={setSt} cls="fd-hs fd-grp" /><th scope="col" className="fd-hs">Short-term</th><th scope="col" className="fd-hs">Long-term</th></tr></thead>
        <tbody>{rows.length ? rows.map((r) => (
          <tr key={r.sym}>
            <td className="l"><span className="fd-nm"><Link to={`/stocks/${encodeURIComponent(r.sym)}`} title={fullOf(r.sym, r.name)}>{lab(r.sym, r.name)}</Link><NameLine t={[codeOf(r.sym, r.name), r.ind].filter(Boolean).join(" · ")} /></span><span className="fd-ss fd-pill2"><Pill r={r} on={prismOn} /></span></td>
            <td className="fd-hs">{r.qty == null ? <span className="fd-fa" title="No quantity added">{MINUS}</span> : r.qty.toLocaleString("en-IN")}</td>
            <td>{rs(r.value)}</td>
            <td className={tone(r.today)}>{pc(r.today)}<span className="s2">{r.todayRs == null ? MINUS : rs(r.todayRs, true)}</span></td>
            <td className="fd-hs fd-grp"><Pill r={r} on={prismOn} /></td>
            <td className="fd-hs"><Trend w={r.st} why={prismOn ? "No trend reading yet" : "Trend words come with FinLit Prism"} /></td>
            <td className="fd-hs"><Trend w={r.lt} why={prismOn ? "No trend reading yet" : "Trend words come with FinLit Prism"} /></td>
          </tr>)) : <tr><td colSpan={7} className="fd-fa fd-none">No share matches these filters.</td></tr>}</tbody>
      </table>
    </div>
    {!full && <div className="fd-morerow">{list.length > 6 && onAll && <SeeAll label={`See all ${list.length} ${list.length === 1 ? "share" : "shares"}`} onClick={onAll} />}<Link to="/holdings">Open Equity portfolio →</Link></div>}
  </div>);
}

/** §5 Mutual funds: the week's checks strip (from the page), then Fund (category; "2nd folio") | Value | Today | 1 year | Share | Mutual Fund Score. */
function MfTab({ d, strip }: { d: MoneyData; strip?: ReactNode }) {
  if (d.failed.mf) return <div className="fd-empty"><p>Your mutual funds could not be loaded just now. This tries again by itself every 30 seconds.</p></div>;
  if (!d.mfRows.length) return <div className="fd-empty"><b>No mutual funds added yet</b><p>Add your mutual funds to see their value, 1-year return and Mutual Fund Score here.</p><Link className="fd-btn" to="/mf-portfolio">Add a fund</Link></div>;
  const tv = d.mfRows.reduce((a, f) => a + (f.value ?? 0), 0);
  const pill = (f: MoneyData["mfRows"][number]) => f.locked ? <Link className="fd-lock" to="/plans">See plans</Link> : f.score == null ? <span className="fd-fa" title="Not scored yet">{MINUS}</span> : <FundScoreBadge score={Math.round(f.score)} label={fundWord(f.score) ?? ""} size="sm" />;
  return (<>
    {strip}
    <div className="fd-tbl fd-ftbl" data-p1-hide=""><table aria-label="Your mutual funds">
      <thead><tr><th scope="col" className="l">Fund</th><th scope="col">Value</th><th scope="col">Today</th><th scope="col" className="fd-hs">1 year</th><th scope="col" className="fd-hs">Share</th><th scope="col" className="fd-hs fd-grp">Mutual Fund Score</th></tr></thead>
      <tbody>{d.mfRows.map((f) => <tr key={f.key}>
        <td className="l"><span className="fd-nm"><Link to={`/funds/${f.code}`}>{shortFund(f.name)}</Link><NameLine t={[f.cat, f.folio2 && "2nd folio"].filter(Boolean).join(" · ")} /></span><span className="fd-ss fd-pill2">{pill(f)}</span></td>
        <td>{f.value == null ? <span className="fd-fa" title="Add the units to see its value">{MINUS}</span> : rs(f.value)}</td>
        <td className={tone(f.chg)}>{pc(f.chg)}</td>
        <td className={"fd-hs " + (f.y1 == null ? "fd-fa" : tone(f.y1))} title={f.y1 == null ? "Less than a year of NAVs" : undefined}>{f.y1 == null ? "New" : pc(f.y1, 1)}</td>
        <td className="fd-hs fd-fa">{tv && f.value != null ? Math.round((f.value / tv) * 100) + "%" : MINUS}</td>
        <td className="fd-hs fd-grp">{pill(f)}</td></tr>)}</tbody>
    </table></div>
    <p className="fd-fine">NAVs update after the market closes{d.navOn ? `; these are of ${dayMonth(d.navOn)}` : ""}.</p>
  </>);
}

/** §6 ETFs: ETF | Tracks | Value (or "Followed") | Today | 1 year | Share. */
function EtfTab({ d }: { d: MoneyData }) {
  if (d.failed.etf) return <div className="fd-empty"><p>Your ETFs could not be loaded just now. This tries again by itself every 30 seconds.</p></div>;
  if (!d.etfRows.length) return <div className="fd-empty"><b>No ETFs added yet</b><p>Add the ETFs you hold on the ETF portfolio page to see their value and today's move here.</p><Link className="fd-btn" to="/etf-portfolio">Add your ETFs</Link></div>;
  const tv = d.etfRows.reduce((a, e) => a + (e.value ?? 0), 0);
  return (<div className="fd-tbl" data-p1-hide=""><table aria-label="Your ETFs">
    <thead><tr><th scope="col" className="l">ETF</th><th scope="col" className="fd-hs">Tracks</th><th scope="col">Value</th><th scope="col">Today</th><th scope="col" className="fd-hs">1 year</th><th scope="col" className="fd-hs">Share</th></tr></thead>
    <tbody>{d.etfRows.map((e) => <tr key={e.sym}>
      <td className="l"><span className="fd-nm"><Link to={`/etfs/${encodeURIComponent(e.sym)}`} title={fullOf(e.sym, e.name)}>{lab(e.sym, e.name)}</Link><NameLine t={codeOf(e.sym, e.name) ?? ""} /></span></td>
      <td className="fd-hs">{e.tracks ?? MINUS}</td>
      <td>{e.held ? (e.value == null ? <span className="fd-fa" title="Add the quantity to see its value">{MINUS}</span> : rs(e.value)) : <span className="fd-fa">Followed</span>}</td>
      <td className={tone(e.chg)}>{pc(e.chg)}</td><td className={"fd-hs " + tone(e.y1)} title={e.y1Why ?? undefined}>{pc(e.y1, 1)}</td>
      <td className="fd-hs">{e.held && tv && e.value != null ? Math.round((e.value / tv) * 100) + "%" : MINUS}</td></tr>)}</tbody>
  </table></div>);
}

const SPREAD_CLS: Record<(typeof SCORE_FILTERS)[number], string> = { Strong: "s1", Healthy: "s2", Average: "s3", Weak: "s4", "Not rated": "s5" };

function WlTable({ rows, prismOn }: { rows: readonly EqRow[]; prismOn: boolean }) {
  return (<div className="fd-tbl"><table aria-label="Your watchlist">
    <thead><tr><th scope="col" className="l">Stock</th><th scope="col" className="fd-hs">Price</th><th scope="col">Today</th><th scope="col" className="fd-hs fd-grp">Fundamental score</th><th scope="col" className="fd-hs">Short-term</th><th scope="col" className="fd-hs">Long-term</th>
      <th scope="col" className="fd-hs">Peer label <FdInfo about="Peer label" text="Leader, In line or Laggard: 12-month price strength against the same peer group. Describes the past only." /></th></tr></thead>
    <tbody>{rows.map((r) => <tr key={r.sym}>
      <td className="l"><span className="fd-nm"><Link to={`/stocks/${encodeURIComponent(r.sym)}`} title={fullOf(r.sym, r.name)}>{lab(r.sym, r.name)}</Link>{r.held && <span className="fd-tag">Held</span>}<NameLine t={[codeOf(r.sym, r.name), r.ind].filter(Boolean).join(" · ")} /></span><span className="fd-ss fd-pill2"><Pill r={r} on={prismOn} /></span></td>
      <td className="fd-hs" data-p1-keep="">{r.price == null ? <span className="fd-fa" title="No traded price held yet">{MINUS}</span> : "₹" + nf(r.price, 2)}</td>
      <td className={tone(r.today)}>{pc(r.today)}</td>
      <td className="fd-hs fd-grp"><Pill r={r} on={prismOn} /></td>
      <td className="fd-hs"><Trend w={r.st} why="No trend reading yet" /></td><td className="fd-hs"><Trend w={r.lt} why="No trend reading yet" /></td>
      <td className="fd-hs">{r.peer ? <span className={"fd-tag " + (r.peer.w === "Leader" ? "g" : r.peer.w === "Laggard" ? "r" : "")}>{r.peer.w}</span> : <span className="fd-fa" title="Not ranked among its peers">{MINUS}</span>}</td></tr>)}</tbody>
  </table></div>);
}

/** §7 Watchlist: search · My watchlist n / With holdings N · + Add a stock; the score spread; the table (6 rows + See all); "Strong on fundamentals
 *  and value" + Open in screener. */
function WatchTab({ d }: { d: MoneyData }) {
  const [mine, setMine] = useState(true), [q, setQ] = useState("");
  const drw = useFdDrawer(), prismOn = d.model === "prism";
  const myWl = [...d.eq.filter((r) => d.watch.has(r.sym)), ...d.wl], withHold = [...d.eq, ...d.wl];
  const list = mine ? myWl : withHold, ql = q.trim().toLowerCase();
  const rows = [...list].filter((r) => !ql || [r.sym, r.name, r.ind].some((x) => (x ?? "").toLowerCase().includes(ql))).sort((a, b) => (b.prism ?? -1) - (a.prism ?? -1) || a.sym.localeCompare(b.sym));
  const sp = scoreSpread(list), n = list.length, u = upDown(list.map((r) => r.today)), sv = strongValue(withHold);
  const all = () => drw.open({ title: `${mine ? "My watchlist" : "With holdings"} · ${rows.length}`, body: <DrawerList noun="stocks" placeholder="Search name, symbol or industry"
    rows={rows.map((r) => ({ key: r.sym, search: [r.sym, r.name, r.ind].join(" "), group: r.held ? "You hold" : "You follow", node: <Link className="fd-dl-a" to={`/stocks/${encodeURIComponent(r.sym)}`}>
      <span><b title={fullOf(r.sym, r.name)}>{lab(r.sym, r.name)}</b><small>{[codeOf(r.sym, r.name), r.ind].filter(Boolean).join(" · ")}</small></span><span className={tone(r.today)}>{pc(r.today)}</span></Link> }))} /> });
  return (<div className="fd-wlt">
    <div className="fd-tbar">
      <label className="fd-srch"><Icon name="search" size={15} /><span className="fd-vh">Search the stocks you follow</span>
        <input type="search" value={q} onChange={(e) => setQ(e.target.value)} placeholder={`Search ${list.length} stocks you follow`} autoComplete="off" /></label>
      <div className="fd-seg fd-sm" role="group" aria-label="Which list">
        <button type="button" className={mine ? "on" : ""} aria-pressed={mine} onClick={() => setMine(true)}><span className="fd-hs">My watchlist</span><span className="fd-ss">Watchlist</span> · {myWl.length}</button>
        <button type="button" className={!mine ? "on" : ""} aria-pressed={!mine} onClick={() => setMine(false)}>With holdings · {withHold.length}</button></div>
      <Link className="fd-btn fd-sm fd-wl-add" to="/watchlist">+ Add<span className="fd-hs"> a stock</span></Link>
    </div>
    {n === 0 ? <div className="fd-empty"><b>Nothing on your watchlist yet</b><p>Follow a few stocks to see their price, score and trend here.</p><Link className="fd-btn" to="/watchlist">Open Watchlists</Link></div> : <>
      {prismOn && <div className="fd-spread">
        <div className="fd-spread-h"><span className="fd-lbl">Fundamental score of {n} {n === 1 ? "stock" : "stocks"}</span><span className="fd-fa">{u.up} up · {u.dn} down today</span></div>
        <div className="fd-split" aria-hidden="true">{SCORE_FILTERS.map((k) => sp[k] ? <i key={k} className={SPREAD_CLS[k]} style={{ width: `${(sp[k] / n) * 100}%` }} title={`${sp[k]} ${k}`} /> : null)}</div>
        <div className="fd-legend">{SCORE_FILTERS.filter((k) => sp[k]).map((k) => <span key={k}><i className={SPREAD_CLS[k]} />{sp[k]} {k}</span>)}</div>
      </div>}
      <WlTable rows={rows.slice(0, 6)} prismOn={prismOn} />
      {rows.length > 6 && <div className="fd-morerow"><SeeAll label={`See all ${rows.length}`} onClick={all} /></div>}
    </>}
    {prismOn && sv.length > 0 && <>
      <div className="fd-lblrow"><span className="fd-lbl">Strong on fundamentals and value <FdInfo about="Strong on fundamentals and value" text="Stocks you follow whose fundamental score and price check both read well today. A starting point to read the company report, not a recommendation." /></span>
        <Link className="fd-go" to="/screener">Open in screener →</Link></div>
      <div className="fd-strip">{sv.map((r) => <Link key={r.sym} className="fd-mvk" to={`/stocks/${encodeURIComponent(r.sym)}`}><span className="fd-kt"><span title={fullOf(r.sym, r.name)}>{lab(r.sym, r.name)}</span><PrismOne score={r.prism as number} /></span><span className="fd-ki">{codeOf(r.sym, r.name) ?? ""}</span></Link>)}</div>
    </>}
    <div className="fd-links"><Link to="/watchlist">Open Watchlists →</Link></div>
  </div>);
}

/** One signal chip: hover or focus opens its popover on a desktop, a tap on a phone; a tap outside or Escape closes it. */
function SigChip({ tone: t, title, children }: { tone: "good" | "info"; title: string; children: ReactNode }) {
  const [open, setOpen] = useState(false), box = useRef<HTMLSpanElement>(null), id = "fd-sig-" + title.replace(/\W+/g, "").slice(0, 24);
  useEffect(() => { if (!open) return; const f = (e: PointerEvent) => { if (!box.current?.contains(e.target as Node)) setOpen(false); }; const k = (e: KeyboardEvent) => { if (e.key === "Escape") setOpen(false); };
    document.addEventListener("pointerdown", f); document.addEventListener("keydown", k); return () => { document.removeEventListener("pointerdown", f); document.removeEventListener("keydown", k); }; }, [open]);
  const hover = typeof window !== "undefined" && window.matchMedia?.("(hover: hover)").matches;
  return (
    <span className={"fd-sigchip fd-sg-" + t} ref={box} onMouseEnter={hover ? () => setOpen(true) : undefined} onMouseLeave={hover ? () => setOpen(false) : undefined}>
      <button type="button" aria-expanded={open} aria-controls={id} onClick={() => setOpen(!open)}><i aria-hidden="true" /><b>{title}</b><span className="chev" aria-hidden="true">ⓘ</span></button>
      <span className="fd-sigpop" id={id} role="tooltip" hidden={!open}>{children}</span>
    </span>);
}

/** §8 What your stocks say: profit against a year earlier, and peer standing, as two chips with popovers. */
function Signals({ d }: { d: MoneyData }) {
  const drw = useFdDrawer(), P = profitSignal(d.eq), R = peerSignal(d.eq);
  if (!d.eq.length) return null;
  const list = (title: string, rows: EqRow[], right: (r: EqRow) => ReactNode) => drw.open({ title, body: <DrawerList noun="shares" placeholder="Search name, symbol or industry"
    rows={rows.map((r) => ({ key: r.sym, search: [r.sym, r.name, r.ind].join(" "), group: r.ind ?? "Industry not filed", node: <Link className="fd-dl-a" to={`/stocks/${encodeURIComponent(r.sym)}`}><span><b title={fullOf(r.sym, r.name)}>{lab(r.sym, r.name)}</b><small>{[codeOf(r.sym, r.name), r.ind].filter(Boolean).join(" · ")}</small></span>{right(r)}</Link> }))} /> });
  const fell = d.eq.filter((r) => profitReported(r) && !profitGrew(r));
  const ranked = d.eq.filter((r) => r.peer);
  const w = (n: number, of: number) => `${of ? (n / of) * 100 : 0}%`;
  return (
    <div className="fd-sigline"><span className="fd-lbl">What your stocks say</span>
      {P.reported > 0 && <SigChip tone="good" title={`Profit grew at ${P.grew} of ${P.reported}`}>
        <span className="fd-tag g">{P.grew >= P.fell ? "Good sign" : "Worth a look"}</span><b className="fd-kt">Profit grew at {P.grew} of {P.reported}</b>
        <span className="d">Shares that have reported their latest quarter{d.quarter ? ` (${d.quarter})` : ""}, compared with the same quarter a year earlier.</span>
        <span className="fd-split"><i className="u" style={{ width: w(P.grew, P.reported) }} /><i className="d" style={{ width: w(P.fell, P.reported) }} /></span>
        <span className="fd-legend"><span><i className="u" />{P.grew} grew</span><span><i className="d" />{P.fell} fell</span>{P.waiting > 0 && <span className="fd-fa">{P.waiting} not reported yet</span>}</span>
        {P.fell > 0 && <button type="button" className="fd-btn fd-sm" onClick={() => list(`Profit fell at ${P.fell}`, fell, (r) => <span className="fd-dn">{r.prof?.pct != null ? pc(r.prof.pct, 1) : r.prof?.text ?? ""}</span>)}>See the {P.fell} that fell →</button>}
      </SigChip>}
      {ranked.length > 0 && <SigChip tone="info" title={`${R.lead} lead their peers, ${R.lag} lag`}>
        <span className="fd-tag b">Insight</span><b className="fd-kt">{R.lead} lead their peers, {R.lag} lag</b>
        <span className="d">Price strength over 12 months, against companies in the same peer group.{R.inLine ? ` ${R.inLine} are in line.` : ""}{R.none ? ` ${R.none} have no ranked peer group.` : ""}</span>
        <span className="fd-split"><i className="u" style={{ width: w(R.lead, R.n) }} /><i className="d" style={{ width: w(R.lag, R.n) }} /><i className="n" style={{ width: w(R.inLine, R.n) }} /></span>
        <span className="fd-legend"><span><i className="u" />{R.lead} lead</span><span><i className="d" />{R.lag} lag</span>{R.inLine > 0 && <span><i className="n" />{R.inLine} in line</span>}{R.none > 0 && <span className="fd-fa">{R.none} no peer group</span>}</span>
        <button type="button" className="fd-btn fd-sm" onClick={() => list("Your shares against their peers", ranked, (r) => <span className={"fd-tag " + (r.peer!.w === "Leader" ? "g" : r.peer!.w === "Laggard" ? "r" : "")}>{r.peer!.w}</span>)}>See the names →</button>
      </SigChip>}
    </div>);
}

/** The owner's answer of 18 Dec 2026 on task #748 (small point 2), the site rule of #659: FinLit Prism is shown to one decimal and its word is the word
 *  of that shown number (Strong 80+, Healthy 65 to 79.9, Average 50 to 64.9, Weak 35 to 49.9, Poor below 35), so 79.6 reads "79.6 Healthy", never
 *  "80 Strong". The shared lib/planScore.ts and PrismBadge still show a whole number (#659 and #660 are changing them); the Dashboard reads the stored
 *  score itself. No score keeps its own word ("Not rated"). */
export const prism1 = (v: number): number => Math.round(v * 10) / 10;
export const scoreWord = (v: { score: number | null; word: string | null }): string | null => (v.score != null ? prismWord5(prism1(v.score)) : v.word);
/** FinLit Prism's badge on the Dashboard: the shared badge's look (.sbx, coloured by its word), the number to one decimal, the word of that number. */
export function PrismOne({ score }: { score: number }) {
  const n = prism1(score), word = prismWord5(n), text = `Prism Fundamental ${n.toFixed(1)} out of 100: ${word}`;
  return <span className="sbx sbx-sm" data-band={prismWordBand(n, word)} role="img" aria-label={text} title={text}><b className="sbx-n">{n.toFixed(1)}</b><span className="sbx-w">{word}</span></span>;
}

/** §9 Moved most today: the 2 biggest gains and the 2 biggest falls of the shares in the chosen portfolios. */
function Movers({ d, pickName }: { d: MoneyData; pickName: string | null }) {
  const mv = moversOf(d.eq);
  if (!mv.length) return null;
  return (<>
    <div className="fd-lblrow"><span className="fd-lbl">Moved most today{pickName ? ` · ${pickName}` : ""}</span><span className="fd-fa fd-small">S = short-term trend · L = long-term trend</span></div>
    <div className="fd-movers">{mv.map((h) => (
      <Link key={h.sym} className="fd-mvk" to={`/stocks/${encodeURIComponent(h.sym)}`} title={[fullOf(h.sym, h.name), h.ind].filter(Boolean).join(" · ")}>
        {/* #748 rework (17 Dec, points 10 and 16): short names without "Ltd" on one line (the full name on hover); each trend label kept with its reading */}
        <span className="fd-kt"><span className="fd-kn">{lab(h.sym, h.name)}</span><span className={tone(h.today)}>{pc(h.today)}</span></span>
        {/* #660 01-ph4 (live check 18 Dec): this line keeps its cut ("SUNPHARMA · Pharmaceuticals & Biotechnology"), so it carries its full words */}
        <span className="fd-ki" title={[codeOf(h.sym, h.name), h.ind].filter(Boolean).join(" · ") || undefined}>{[codeOf(h.sym, h.name), h.ind].filter(Boolean).join(" · ")}</span>
        <span className="tr"><span className="fd-trp"><span>S</span><Trend w={h.st} why="No trend reading yet" /></span><span className="fd-trp"><span>L</span><Trend w={h.lt} why="No trend reading yet" /></span></span>
      </Link>))}</div>
  </>);
}

/** The line under the section's title, per tab (and the folded section's summary). */
export function moneyNote(tab: MoneyTab, d: MoneyData): string {
  const when = d.priced ? `prices of ${dayMonth(d.priced)}` : null;
  if (tab === "all") return [`${d.counts.all} holdings`, d.classes.total.todayPct != null ? `${pc(d.classes.total.todayPct)} today` : null, when].filter(Boolean).join(" · ");
  if (tab === "eq") return [`Equity · ${d.counts.eq} ${d.counts.eq === 1 ? "stock" : "stocks"}`, when, d.quarter ? `latest quarter ${d.quarter}` : null].filter(Boolean).join(" · ");
  if (tab === "watch") return `My watchlist · ${d.counts.watch} ${d.counts.watch === 1 ? "stock" : "stocks"}`;
  return `${CLASS_LABEL[tab]} · ${d.counts[tab]} ${nounOf(tab, d.counts[tab])}`;
}

/** Section 01's body. `pick` gives the portfolio picker; `strip` is the Mutual funds tab's weekly checks; `onAll` opens the expanded table. */
export function MoneyBody({ d, tab, onTab, compact, full = false, pick, onKinds, strip, onAll }: {
  d: MoneyData; tab: MoneyTab; onTab: (t: MoneyTab) => void; compact: boolean; full?: boolean; pick?: DashPick; onKinds?: () => void; strip?: ReactNode; onAll?: () => void }) {
  const report = useMyReport();   // task #957
  const sel = pick ? pickSel(pick) : "all";
  const emptyTab = sel !== "all" && (tab === "eq" || tab === "mf" || tab === "etf") && d.counts[tab] === 0;
  useEffect(() => { if (emptyTab) onTab("all"); }, [emptyTab, onTab]);   // a picked portfolio with none of that kind goes back to All
  const pickName = sel === "all" ? "All portfolios" : sel === "many" ? "Some portfolios" : [...pick!.accounts.equity, ...pick!.accounts.etf].find((x) => x.id === sel)?.name ?? "Some portfolios";
  return (
    <div className="fd-m">
      <SumBar d={d} pickName={pickName} />
      {d.sharesOnly && d.counts.eq > 0 && <p className="fd-note">These totals are your shares. Mutual fund and ETF portfolios are part of the Mutual Fund + ETF, combined, Gold and Platinum plans. <Link to="/plans">See plans</Link></p>}
      <TabRow d={d} tab={tab} onTab={onTab} pick={pick} onKinds={onKinds} />
      <div id="fd-m-panel" role="tabpanel" aria-labelledby={"fd-mt-" + tab}>
        {tab === "all" && <AllTab d={d} onTab={onTab} picked={sel !== "all"} />}
        {tab === "eq" && <EqTab d={d} full={full} onAll={onAll} />}
        {tab === "mf" && <MfTab d={d} strip={strip} />}
        {tab === "etf" && <EtfTab d={d} />}
        {tab === "watch" && <WatchTab d={d} />}
      </div>
      {tab !== "watch" && !full && <>
        <Signals d={d} />
        {!compact && <Movers d={d} pickName={pickName === "All portfolios" ? null : pickName} />}
        <div className="fd-links"><Link to="/my-investments">All my investments →</Link><Link to="/holdings">Equity portfolio →</Link><Link to="/mf-portfolio">MF portfolio →</Link><Link to="/etf-portfolio">ETF portfolio →</Link>{report && d.counts.all >= 5 && <Link to={MY_REPORT_PATH}>Read the full report →</Link>}</div>
      </>}
    </div>);
}

/** The expanded view (the head's expand, and "See all N shares"): the Equity table with every row, over the page. Esc or Close returns. */
export function MoneyExpanded({ d, onClose }: { d: MoneyData; onClose: () => void }) {
  const box = useRef<HTMLDivElement>(null);
  useEffect(() => {
    const k = (e: KeyboardEvent) => { if (e.key === "Escape") onClose(); };
    document.addEventListener("keydown", k); box.current?.focus();
    const o = document.body.style.overflow; document.body.style.overflow = "hidden";
    return () => { document.removeEventListener("keydown", k); document.body.style.overflow = o; };
  }, [onClose]);
  return (
    <div className="fd-tok fd-xv" role="dialog" aria-modal="true" aria-labelledby="fd-xv-h" onClick={(e) => { if (e.target === e.currentTarget) onClose(); }}>
      <div className="fd-xv-in" ref={box} tabIndex={-1}>
        <div className="fd-xv-hd"><h2 id="fd-xv-h" className="fd-serif">Your shares · {d.counts.eq}</h2><button type="button" className="fd-btn" onClick={onClose}>Close <span aria-hidden="true">✕</span></button></div>
        <EqTab d={d} full />
      </div>
    </div>
  );
}
