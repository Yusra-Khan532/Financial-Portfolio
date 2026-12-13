// Task #616 (pack 04): 04 News, results and IPOs. A switch Your stocks · Whole market and three panels of equal height, each with icon, title, count
// and link: Just reported (profit YoY pill, "profit, YoY"; for the whole market, Results this week: board meetings due and the latest filed),
// IPO open now (board, price band, size; "Closes today/tomorrow" pill; "× subscribed"; never a grey-market premium), Filings (the latest; says when none
// are from the member's stocks). Rows share one minimum height so the panels line up. Phone: a switch Just reported · IPOs · Filings.
import { useEffect, useRef, useState, type ReactNode } from "react";
import { Link } from "react-router";
import { useQueries } from "@tanstack/react-query";
import { type Financials } from "../../../lib/api";
import { useFeed, who } from "../../../lib/feed";
import { useIpos, type Ipo } from "../../../lib/ipo";
import { dedupeFilings, filingLine, istToday, resultLines, titleCase, yoyLabel, type ResultLine } from "../../../lib/dashboard";
import { Icon } from "../../../lib/icons";
import { SentimentChip } from "../../SentimentChip";
import { codeLabel, dm, pill } from "../../../lib/fdWeek";
import { agoWord, closesPill, reportedWord, filingsSub, ipoLine, ipoLists, ipoSub, NEWS_PANELS, NEWS_SHOWN, reported, subscribed, type NewsPanel } from "../../../lib/fdNews";
import type { WeekData } from "./Week";
import { financialsOf } from "../../../lib/finBatch";   // task #660 (A1c): one call for all the companies on the Dashboard
import { Waiting, RetryButton } from "../../LoadState";   // task #660 (SW-28): a wait says when it is slow; a failure offers Retry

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
const More = ({ n, all, onAll }: { n: number; all: boolean; onAll: () => void }) =>
  n > NEWS_SHOWN ? <button type="button" className="fd-more" aria-expanded={all} onClick={onAll}>{all ? "Show fewer ▴" : `Show all ${n} ▾`}</button> : null;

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
      <span className="fd-wn"><b>{s ? codeLabel(s, l.company) : l.company ?? "Company"}</b><small>{reportedWord(l.date, today)} · {l.text.replace(/ filed$/, "")}</small></span>
      {s ? <ProfitPill p={p.get(s)} /> : null}</Link></li>
  );
}

function Reported({ scope, symbols, week, today }: { scope: Scope; symbols: readonly string[]; week: WeekData; today: string }) {
  const [all, setAll] = useState(false);
  const mineQ = useFeed("result", { scoped: true, symbols: scope === "mine" ? [...symbols] : [], limit: 100, from: back(today, 14), to: today, filed: true });
  const mktQ = useFeed("result", { limit: 100, from: back(today, 3), to: today, filed: true });
  const mine = reported(resultLines(mineQ.data || []), today, 14), mkt = reported(resultLines(mktQ.data || []), today, 3);
  const filed = scope === "mine" ? mine : mkt;
  const p = useProfit([...new Set(filed.slice(0, 10).map((l) => l.symbol).filter((s): s is string => !!s))]);
  if (scope === "mine") {
    const rows = all ? mine.slice(0, 10) : mine.slice(0, NEWS_SHOWN);
    return (
      <section className="fd-wp" data-p="rep" aria-label="Just reported">
        <Head icon="calculator" title="Just reported" n={mineQ.isLoading ? null : mine.length} sub="Companies you hold and follow · the last two weeks" link={<Go to="/results">Results</Go>} />
        {mineQ.isLoading ? <Waiting className="fd-wnone">Loading your companies' results…</Waiting>
          : mineQ.isError ? <p className="fd-wnone">Results could not be loaded. <RetryButton /></p>
            : mine.length ? <><ul className="fd-wl">{rows.map((l) => <FiledRow key={l.key} l={l} today={today} p={p} />)}</ul><More n={Math.min(mine.length, 10)} all={all} onAll={() => setAll(!all)} /></>
              : <p className="fd-wnone">None of your companies filed results in the last two weeks.{week.mine.length ? ` Next: ${week.mine[0].name} on ${dm(week.mine[0].date)}.` : ""}</p>}
      </section>
    );
  }
  // board meetings still to come first (today, then the next days), those already held this week after them; then the results filed lately
  const due = week.market.filter((r) => !r.more).map((r) => ({ r, p: pill(r.date, today) })).sort((a, b) => Number(a.p.past) - Number(b.p.past) || a.r.date.localeCompare(b.r.date));
  const dueShown = all ? due : due.slice(0, NEWS_SHOWN - Math.min(1, mkt.length)), filedShown = all ? mkt.slice(0, 10) : mkt.slice(0, NEWS_SHOWN - dueShown.length);
  const n = week.marketN + mkt.length;
  return (
    <section className="fd-wp" data-p="rep" aria-label="Results this week">
      <Head icon="calculator" title="Results this week" n={week.marketState === "ok" && !mktQ.isLoading ? n : null} sub="Board meetings due and the latest filed" link={<Go to="/results">Results</Go>} />
      {week.marketState === "loading" ? <Waiting className="fd-wnone">Loading the results calendar…</Waiting>
        : week.marketState === "failed" ? <p className="fd-wnone">The results calendar could not be loaded just now. This tries again by itself every 30 seconds.</p>
          : !due.length && !mkt.length ? <p className="fd-wnone">No company has a results date this week, and none filed results in the last three days.</p> : <>
            <ul className="fd-wl">
              {dueShown.map(({ r, p: pl }) => (
                <li key={r.key}><Link to="/results"><span className="fd-wn"><b>{r.name}</b><small>{pl.past ? "Board met on results" : "Board meets on results"}</small></span>
                  <em className={"fd-pill" + (pl.hot ? " fd-hot" : "") + (pl.past ? " fd-past" : "")}>{pl.label}</em></Link></li>))}
              {filedShown.map((l) => <FiledRow key={l.key} l={l} today={today} p={p} />)}
            </ul>
            <More n={due.length + Math.min(mkt.length, 10)} all={all} onAll={() => setAll(!all)} />
          </>}
    </section>
  );
}

function IpoRow({ i, today }: { i: Ipo; today: string }) {
  const open = i.status === "open", c = open ? closesPill(i.closeDate, today) : { label: `Opens ${dm(i.openDate)}`, hot: false };
  return (
    <li><Link to="/ipo">
      <span className="fd-wn"><b>{titleCase(i.name)}</b><small>{ipoLine(i)}</small></span>
      <span className="fd-nr"><em className={"fd-pill" + (c.hot ? " fd-hot" : "")}>{c.label}</em>{open && <small>{subscribed(i)}</small>}</span></Link></li>
  );
}

function Ipos({ today }: { today: string }) {
  const [all, setAll] = useState(false);
  const q = useIpos(), { open, next } = ipoLists(q.data || []);
  const list = open.length ? open : next;
  return (
    <section className="fd-wp" data-p="ipo" aria-label="IPO open now">
      <Head icon="rupee" title="IPO open now" n={q.data ? open.length : null} sub={q.data ? ipoSub(next, today) : "Mainboard and SME issues"} link={<Go to="/ipo">IPO calendar</Go>} />
      {q.isLoading ? <Waiting className="fd-wnone">Loading IPO details…</Waiting>
        : q.isError ? <p className="fd-wnone">IPO details could not be loaded. <RetryButton /></p>
          : !list.length ? <p className="fd-wnone">No IPO is open or announced right now.</p> : <>
            {!open.length && <p className="fd-wnone">No IPO is open right now. Opening next:</p>}
            <ul className="fd-wl">{(all ? list : list.slice(0, NEWS_SHOWN)).map((i) => <IpoRow key={i.id} i={i} today={today} />)}</ul>
            <More n={list.length} all={all} onAll={() => setAll(!all)} />
          </>}
      <p className="fd-wfine">The offer document is the final word on every issue.</p>
    </section>
  );
}

function Filings({ scope, symbols, today }: { scope: Scope; symbols: readonly string[]; today: string }) {
  const [all, setAll] = useState(false);
  const mineQ = useFeed("news", { scoped: true, symbols: scope === "mine" ? [...symbols] : [], limit: 20 });
  const mktQ = useFeed("news", { limit: 20 });
  const mine = dedupeFilings(mineQ.data || []), mkt = dedupeFilings(mktQ.data || []);
  const s = filingsSub(scope, mine[0]?.date ?? null, today);
  const q = scope === "mine" && !s.fallBack ? mineQ : mktQ, list = scope === "mine" && !s.fallBack ? mine : mkt;
  const loading = q.isLoading || (scope === "mine" && mineQ.isLoading);
  return (
    <section className="fd-wp" data-p="fil" aria-label="Filings">
      <Head icon="book" title={scope === "mine" ? "Filings" : "Latest filings"} sub={loading ? "Exchange filings" : s.line} link={<Go to="/news">News &amp; filings</Go>} />
      {loading ? <Waiting className="fd-wnone">Loading filings…</Waiting>
        : q.isError ? <p className="fd-wnone">Filings could not be loaded. <RetryButton /></p>
          : !list.length ? <p className="fd-wnone">No new exchange filings yet.</p> : <>
            <ul className="fd-wl">{(all ? list.slice(0, 12) : list.slice(0, NEWS_SHOWN)).map((x) => (
              <li key={x.id}><Link to="/news" title={filingLine(x)}>
                <span className="fd-wn"><b>{who(x) || "Market"}</b><small className="fd-n1">{filingLine(x)}</small></span>
                <span className="fd-nr"><em className="fd-when">{agoWord(x.date, today)}</em>{x.sentiment ? <SentimentChip s={x.sentiment} word={false} /> : null}</span></Link></li>))}</ul>
            <More n={Math.min(list.length, 12)} all={all} onAll={() => setAll(!all)} />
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
