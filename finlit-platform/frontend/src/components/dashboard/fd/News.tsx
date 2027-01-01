// Task #748 P3 (the Dashboard developer pack of 16 Dec, 01 spec §04): Results this week (in both scopes; when only one, a quiet note fills the space),
// IPO open now (closing today first, then by subscription), Latest filings (a "Yours" tag, two lines at most, Today / Yesterday); 3 rows each, then
// "See all N →" opens the side panel (grouped by day, or Closes today / later). Phone: tabs Results · IPO · Filings.
// Before: Task #616 (pack 04): 04 News, results and IPOs. A switch Your stocks · Whole market and three panels of equal height, each with icon, title, count
// and link: Just reported (profit YoY pill, "profit, YoY"; for the whole market, Results this week: board meetings due and the latest filed),
// IPO open now (board, price band, size; "Closes today/tomorrow" pill; "× subscribed"; never a grey-market premium), Filings (the latest; says when none
// are from the member's stocks). Rows share one minimum height so the panels line up. Phone: a switch Just reported · IPOs · Filings.
import { useEffect, useRef, useState, type ReactNode } from "react";
import { Link } from "react-router";
import { useQueries } from "@tanstack/react-query";
import { type Financials } from "../../../lib/api";
import { useFeed } from "../../../lib/feed";
import { useIpos, type Ipo } from "../../../lib/ipo";
import { dedupeFilings, filingLine, istToday, resultLines, titleCase, yoyLabel, type ResultLine } from "../../../lib/dashboard";
import { Icon } from "../../../lib/icons";
import { SentimentChip } from "../../SentimentChip";
import { DrawerList, SeeAll, useFdDrawer, type DrawerRow } from "./Kit";
import { dm, pill, type CalRow } from "../../../lib/fdWeek";
import { calCo, noLtd, useCo } from "../../../lib/fdNames";
import { CoName } from "./CoName";   // task #748 (18 Dec): the company name first, the code on the small line, the full name on hover
import { agoWord, closesPill, reportedWord, filingsSub, ipoLine, ipoLists, ipoSub, NEWS_PANELS, NEWS_SHOWN, reported, subscribed, type NewsPanel } from "../../../lib/fdNews";
import type { WeekData } from "./Week";
import { financialsOf } from "../../../lib/finBatch";   // task #660 (A1c): one call for all the companies on the Dashboard
import { Waiting, RetryButton } from "../../LoadState";   // task #660 (SW-28): a wait says when it is slow; a failure offers Retry
import { ReadDrhp } from "../../ipo/ReadDrhp";

type Scope = "mine" | "market";
const DAY = 864e5;
const back = (today: string, n: number) => new Date(Date.parse(today + "T00:00:00Z") - n * DAY).toISOString().slice(0, 10);
const pc1 = (v: number) => `${v > 0 ? "+" : v < 0 ? "−" : ""}${Math.abs(v).toFixed(1)}%`;

/** The header's switch and ⋯ menu. */
export function NewsTools({ scope, onScope, hasStocks, menu }: { scope: Scope; onScope: (s: Scope) => void; hasStocks: boolean; menu: ReactNode }) {
  const [open, setOpen] = useState(false), box = useRef<HTMLDivElement>(null);
  useEffect(() => { if (!open) return; const f = (e: MouseEvent) => { if (!box.current?.contains(e.target as Node)) setOpen(false); }; const k = (e: KeyboardEvent) => { if (e.key === "Escape") setOpen(false); };
    document.addEventListener("mousedown", f); document.addEventListener("keydown", k); return () => { document.removeEventListener("mousedown", f); document.removeEventListener("keydown", k); }; }, [open]);
  return (
    <div className="fd-m-tools fd-n-tools">
      <div className="fd-nseg" role="group" aria-label="Whose news">
        <button type="button" aria-pressed={scope === "mine"} disabled={!hasStocks} title={hasStocks ? undefined : "Add shares or follow companies first"} onClick={() => onScope("mine")}>Your stocks</button>
        <button type="button" aria-pressed={scope === "market"} onClick={() => onScope("market")}>Whole market</button>
      </div>
      <div className="fd-m-more" ref={box}>
        <button type="button" className="fd-ib" aria-label="More for News, results and IPO" aria-haspopup="menu" aria-expanded={open} onClick={() => setOpen(!open)}><Icon name="more" size={16} /></button>
        {open && <div className="fd-menu fd-m-menu" role="menu" onClick={() => setOpen(false)}>{menu}</div>}
      </div>
    </div>
  );
}

function Head({ icon, title, n, sub, link }: { icon: string; title: string; n?: number | null; sub: string; link: ReactNode }) {
  return (
    <header className="fd-wh">
      <span className="fd-wi" aria-hidden="true"><Icon name={icon} size={16} /></span>
      <span className="fd-wt"><b>{title}{n != null && <span className="fd-nn">{n}</span>}</b><small>{sub}</small></span>
      {link}
    </header>
  );
}
const Go = ({ to, children }: { to: string; children: ReactNode }) => <Link className="fd-wgo" to={to}>{children} <span aria-hidden="true">→</span></Link>;
/** "See all N →": the column's every row in the side panel, in groups. */
function More({ n, title, rows }: { n: number; title: string; rows: DrawerRow[] }) {
  const drw = useFdDrawer();
  return n > NEWS_SHOWN ? <SeeAll label={`See all ${n}`} onClick={() => drw.open({ title, body: <DrawerList rows={rows} placeholder={`Search ${title.toLowerCase()}`} noun="rows" /> })} /> : null;
}
const asList = (node: ReactNode) => <ul className="fd-wl">{node}</ul>;
/** The quiet line that fills a column holding a single row (01 §04). */
const Fill = ({ icon, children }: { icon: string; children: ReactNode }) => <div className="fd-nfill"><Icon name={icon} size={16} /><span>{children}</span></div>;

/** Profit YoY of each company's latest quarter, from the same figures as Your money's "Latest quarter" columns (shared cache). */
function useProfit(syms: readonly string[]) {
  const qs = useQueries({ queries: syms.map((s) => ({ queryKey: ["stock", s, "/financials"], queryFn: () => financialsOf<Financials>(s), staleTime: 60_000, retry: false })) });
  const out = new Map<string, { pct: number | null; text: string | null; why: string | null; loading: boolean }>();
  syms.forEach((s, i) => {
    const q = qs[i], pl = q?.data?.quarterly?.pl, y = pl ? yoyLabel(pl.rows.net_profit, pl.periodEnds) : null;
    out.set(s, { pct: y?.pct ?? null, text: y?.text ?? null, why: q?.isError ? "Results not available for this company yet" : y?.reason ?? (q?.isLoading ? null : "No quarterly figures on file yet"), loading: !!q?.isLoading });
  });
  return out;
}

function ProfitPill({ p }: { p?: { pct: number | null; text: string | null; why: string | null; loading: boolean } }) {
  if (!p || p.loading) return <span className="fd-nr"><em className="fd-pill fd-past">…</em><small>profit, YoY</small></span>;
  if (p.pct != null) return <span className="fd-nr"><em className={"fd-pill " + (p.pct > 0 ? "fd-gain" : p.pct < 0 ? "fd-loss" : "")}>{pc1(p.pct)}</em><small>profit, YoY</small></span>;
  if (p.text) return <span className="fd-nr"><em className="fd-pill">{p.text}</em><small>profit, YoY</small></span>;
  return <span className="fd-nr"><em className="fd-pill fd-past" title={p.why ?? undefined}>—</em><small>profit, YoY</small></span>;
}

function FiledRow({ l, today, p }: { l: ResultLine; today: string; p: ReturnType<typeof useProfit> }) {
  const s = l.symbol;
  return (
    <li><Link to={s ? `/stocks/${encodeURIComponent(s)}#quarter` : "/results"}>
      <span className="fd-wn"><CoName sym={s} name={l.company} line={`${reportedWord(l.date, today)} · ${l.text.replace(/ filed$/, "")}`} /></span>
      {s ? <ProfitPill p={p.get(s)} /> : null}</Link></li>
  );
}

function DueRow({ r, today }: { r: CalRow; today: string }) {
  const pl = pill(r.date, today);
  const c = calCo(r.name);
  return <li><Link to="/results"><span className="fd-wn"><CoName sym={c.sym} name={c.name} line={pl.past ? "Board met on results · figures not filed yet" : "Board meets on results"} /></span>
    <em className={"fd-dbox" + (pl.hot ? " fd-hot" : "") + (pl.past ? " fd-past" : "")}>{pl.label}</em></Link></li>;
}

type RepArgs = { scope: Scope; symbols: readonly string[]; week: WeekData; today: string };
/** Results this week, in both scopes: the board meetings still to come first (today, then the next days), those already held this week after them, then
 *  the results filed lately (your stocks: the last two weeks; the whole market: the last three days), each with its profit change. The side panel
 *  reads the same (cached) answers, so a profit figure that arrives after it opened still shows there. */
function useReported({ scope, symbols, week, today }: RepArgs) {
  const mineQ = useFeed("result", { scoped: true, symbols: scope === "mine" ? [...symbols] : [], limit: 100, from: back(today, 14), to: today, filed: true });
  const mktQ = useFeed("result", { limit: 100, from: back(today, 3), to: today, filed: true });
  const co = useCo();
  const mine = reported(resultLines(mineQ.data || []), today, 14), mkt = reported(resultLines(mktQ.data || []), today, 3);
  const isMine = scope === "mine", filed = isMine ? mine : mkt, q = isMine ? mineQ : mktQ;
  const cal = isMine ? week.mine : week.market, calState = isMine ? week.mineState : week.marketState, calN = isMine ? week.mineN : week.marketN;
  const p = useProfit([...new Set(filed.slice(0, 10).map((l) => l.symbol).filter((s): s is string => !!s))]);
  const due = cal.filter((r) => !r.more).map((r) => ({ r, past: pill(r.date, today).past })).sort((a, b) => Number(a.past) - Number(b.past) || a.r.date.localeCompare(b.r.date)).map((x) => x.r);
  const items: { key: string; group: string; search: string; node: ReactNode }[] = [
    ...due.map((r) => ({ key: "d" + r.key, group: dm(r.date), search: `${r.name} ${co(calCo(r.name).sym, calCo(r.name).name).full}`, node: <DueRow key={"d" + r.key} r={r} today={today} /> })),
    ...filed.slice(0, 10).map((l) => ({ key: "f" + l.key, group: reportedWord(l.date, today), search: `${l.symbol ?? ""} ${co(l.symbol, l.company).full}`, node: <FiledRow key={"f" + l.key} l={l} today={today} p={p} /> })),
  ];
  return { items, isMine, q, calState, n: calN + Math.min(filed.length, 10), loading: calState === "loading" || q.isLoading };
}
function ReportedAll(a: RepArgs) {
  const { items } = useReported(a);
  return <DrawerList rows={items.map((x) => ({ key: x.key, group: x.group, search: x.search, node: asList(x.node) }))} placeholder="Search results this week" noun="rows" />;
}

function Reported(a: RepArgs) {
  const { symbols } = a, { items, isMine, q, calState, n, loading } = useReported(a), drw = useFdDrawer();
  return (
    <section className="fd-wp" data-p="rep" aria-label="Results this week">
      <Head icon="calculator" title="Results this week" n={loading ? null : n} sub={isMine ? "Your companies: board meetings due and results filed in the last two weeks" : "Board meetings due and the latest filed"} link={<Go to="/results">Results</Go>} />
      {isMine && !symbols.length ? <p className="fd-wnone">Add shares or follow companies to see their results here.</p>
        : loading ? <Waiting className="fd-wnone">Loading results…</Waiting>
          : calState === "failed" && q.isError ? <p className="fd-wnone">Results could not be loaded just now. <RetryButton /></p>
            : !items.length ? <div className="fd-wempty"><span className="fd-wi" aria-hidden="true"><Icon name="calendar" size={18} /></span><b>{isMine ? "Nothing from your companies" : "No results this week"}</b>
              <span>{isMine ? "None of your companies reported or meets on results this week." : "No company has a results date this week, and none filed results in the last three days."}</span></div> : <>
              {asList(items.slice(0, NEWS_SHOWN).map((x) => x.node))}
              {items.length === 1 && <Fill icon="calendar">{isMine ? "No other results from your companies this week. New dates show here as they file them." : "No other board meetings on results this week. New dates show here as companies file them."}</Fill>}
              {n > NEWS_SHOWN && <SeeAll label={`See all ${n}`} onClick={() => drw.open({ title: "Results this week", body: <ReportedAll {...a} /> })} />}
            </>}
    </section>
  );
}

function IpoRow({ i, today }: { i: Ipo; today: string }) {
  const open = i.status === "open", c = open ? closesPill(i.closeDate, today) : { label: `Opens ${dm(i.openDate)}`, hot: false };
  return (
    <li className="fd-ipoli"><Link to="/ipo">
      <span className="fd-wn"><b title={titleCase(i.name)}>{noLtd(titleCase(i.name))}</b><small>{ipoLine(i)}</small></span>
      <span className="fd-nr"><em className={"fd-pill" + (c.hot ? " fd-hot" : "")}>{c.label}</em>{open && <small>{subscribed(i)}</small>}</span></Link><ReadDrhp id={i.recordId} name={i.name} /></li>
  );
}

function Ipos({ today }: { today: string }) {
  const q = useIpos(), { open, next } = ipoLists(q.data || [], today);
  const list = open.length ? open : next;
  const group = (i: Ipo) => (i.status !== "open" ? "Opening next" : i.closeDate <= today ? "Closes today" : "Closes later");
  return (
    <section className="fd-wp" data-p="ipo" aria-label="IPO open now">
      <Head icon="rupee" title="IPO open now" n={q.data ? open.length : null} sub={q.data ? ipoSub(next, today) : "Mainboard and SME issues"} link={<Go to="/ipo">IPO calendar</Go>} />
      {q.isLoading ? <Waiting className="fd-wnone">Loading IPO details…</Waiting>
        : q.isError ? <p className="fd-wnone">IPO details could not be loaded. <RetryButton /></p>
          : !list.length ? <div className="fd-wempty"><span className="fd-wi" aria-hidden="true"><Icon name="rupee" size={18} /></span><b>No IPO open</b><span>No IPO is open or announced right now.</span></div> : <>
            {!open.length && <p className="fd-wnone">No IPO is open right now. Opening next:</p>}
            {asList(list.slice(0, NEWS_SHOWN).map((i) => <IpoRow key={i.id} i={i} today={today} />))}
            <More n={list.length} title="IPO open now" rows={list.map((i) => ({ key: String(i.id), group: group(i), search: `${i.name} ${i.kind}`, node: asList(<IpoRow i={i} today={today} />) }))} />
          </>}
      <p className="fd-wfine">The offer document is the final word on every issue.</p>
    </section>
  );
}

function Filings({ scope, symbols, today }: { scope: Scope; symbols: readonly string[]; today: string }) {
  const mineQ = useFeed("news", { scoped: true, symbols: scope === "mine" ? [...symbols] : [], limit: 20 });
  const mktQ = useFeed("news", { limit: 20 });
  const co = useCo();
  const mine = dedupeFilings(mineQ.data || []), mkt = dedupeFilings(mktQ.data || []);
  const s = filingsSub(scope, mine[0]?.date ?? null, today);
  const q = scope === "mine" && !s.fallBack ? mineQ : mktQ, list = (scope === "mine" && !s.fallBack ? mine : mkt).slice(0, 12);
  const loading = q.isLoading || (scope === "mine" && mineQ.isLoading);
  const yours = new Set(symbols.map((x) => x.toUpperCase()));
  const row = (x: (typeof list)[number]) => (
    <li key={x.id}><Link to="/news" title={filingLine(x)}>
      <span className="fd-wn">{x.symbol || x.company ? <CoName sym={x.symbol} name={x.company} tag={x.symbol && yours.has(x.symbol.toUpperCase()) ? <span className="fd-tag">Yours</span> : null} line={filingLine(x)} lineClass="fd-n2" />
        : <><b>Market</b><small className="fd-n2">{filingLine(x)}</small></>}</span>
      <span className="fd-nr"><em className="fd-when">{agoWord(x.date, today)}</em>{x.sentiment ? <SentimentChip s={x.sentiment} word={false} /> : null}</span></Link></li>);
  return (
    <section className="fd-wp" data-p="fil" aria-label="Latest filings">
      <Head icon="book" title="Latest filings" n={loading ? null : list.length} sub={loading ? "Exchange filings" : s.line} link={<Go to="/news">News &amp; filings</Go>} />
      {loading ? <Waiting className="fd-wnone">Loading filings…</Waiting>
        : q.isError ? <p className="fd-wnone">Filings could not be loaded. <RetryButton /></p>
          : !list.length ? <div className="fd-wempty"><span className="fd-wi" aria-hidden="true"><Icon name="book" size={18} /></span><b>No new filings</b><span>No new exchange filings yet.</span></div> : <>
            {asList(list.slice(0, NEWS_SHOWN).map(row))}
            <More n={list.length} title="Latest filings" rows={list.map((x) => ({ key: String(x.id), group: agoWord(x.date, today), search: `${x.symbol ?? ""} ${co(x.symbol, x.company).full} ${filingLine(x)}`, node: asList(row(x)) }))} />
          </>}
    </section>
  );
}

/** The three panels; on a phone the switch shows one at a time. */
export function NewsBody({ scope, symbols, week }: { scope: Scope; symbols: readonly string[]; week: WeekData }) {
  const [ph, setPh] = useState<NewsPanel>("rep");
  const today = istToday();
  return (
    <>
      <div className="fd-m-tabs fd-wsw" role="tablist" aria-label="Which part of News, results and IPO">
        {NEWS_PANELS.map(([k, l]) => <button key={k} type="button" role="tab" aria-selected={ph === k} onClick={() => setPh(k)}>{l}</button>)}
      </div>
      <div className="fd-nw" data-ph={ph}>
        <Reported scope={scope} symbols={symbols} week={week} today={today} />
        <Ipos today={today} />
        <Filings scope={scope} symbols={symbols} today={today} />
      </div>
    </>
  );
}
