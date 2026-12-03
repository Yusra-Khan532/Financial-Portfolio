// Company timeline (/timeline, /timeline/<SYMBOL>), task #470 (28 Nov 2026), under Analyse a company: exchange filings, news and investor presentations
// with the filters of the team's picture (Category: Top stories, My watchlist, My portfolio; Duration: Today, 7, 30 or 90 days; Sentiment: Positive,
// Neutral, Negative; Announcement type), and the Sentiment analysis. They were section 16 of the company report, which now has a button to this page.
//   Every company: the feed of exchange news, results filings and documents (GET /api/feed, kind news,result,document), newest first, each with the
//   sentiment of its wording (task #365) and its FinLit topic.
//   One company (picked here, or from the report's button): the report's own section, whole (stock/NewsSection.tsx CompanyFilings: In simple words,
//   the latest in each group, the group chips, routine filings, the Sentiment analysis of the newest presentation, transcript and results filing),
//   narrowed by the same filters, and the company's annual reports and presentations from the feed.
// Nothing here is a new number: every figure comes from the same answers the report and the News & filings page read. Plan: free, as section 16 was.
// Every word describes what was filed; nothing advises. Classes start .ctl- (styles/company-timeline.css).
import { useEffect, useMemo, useState } from "react";
import { Link, useNavigate, useParams } from "react-router";
import { PageHeader } from "../components/PageHeader";
import { CoLogo } from "../components/CoLogo";
import { SentimentChip } from "../components/SentimentChip";
import { useIndexFilter } from "../components/SearchFilters";
import { buttonClass } from "../components/ui/Button";
import { CompanyFilings } from "../stock/NewsSection";
import { canon } from "../lib/aliases";
import { useSearchIndex, useSection, useSummary, type Events } from "../lib/api";
import { FEED_TOPICS, dayLabel, docType, headline, isoMinus, shortName, todayIST, useFeed, useFeedPages, type FeedItem, type FeedTopic } from "../lib/feed";
import { GROUPS, type GroupKey } from "../lib/filings";
import { Icon } from "../lib/icons";
import { safeUrl } from "../lib/safe";
import type { Sentiment } from "../lib/sentiment";
import { useDocTitle } from "../lib/title";
import { usePortfolio } from "../lib/portfolio";
import { useWatchlist } from "../lib/watchlist";
import { coTitle, shortLabel } from "../lib/companyLabel";
import "../styles/company-timeline.css";

type Cat = "top" | "wl" | "pf";
type Dur = "all" | "0" | "7" | "30" | "90";
type SentKey = "pos" | "neu" | "neg" | "rt";
const DUR: [Dur, string][] = [["0", "Today"], ["7", "Last 7 days"], ["30", "Last 30 days"], ["90", "Last 90 days"]];
const SENT: [SentKey, string][] = [["pos", "Positive"], ["neu", "Neutral"], ["neg", "Negative"], ["rt", "Routine or not read yet"]];
const TL: Record<string, string> = Object.fromEntries(FEED_TOPICS);
const PAGE = 60;
const DOCS_FIRST = 6;
const AUTO_ROWS = 20, AUTO_PAGES = 8;   // with a sentiment ticked: load older pages by themselves until 20 items match, at most 8 pages (480 items)
/** The server applies a date window of up to two months (finlit/auth/routes.py feed); 90 days is cut on the page from the newest items down. */
const WINDOW_MAX = 62;
const nf = (n: number) => n.toLocaleString("en-IN");

/** Which of the filter's four sentiment boxes an item falls in: the five bands of task #365 in three words, and routine or not scored yet. */
export const sentKey = (s: Sentiment | null | undefined): SentKey =>
  !s || s.band === "routine" || s.score == null ? "rt" : s.band === "positive" || s.band === "clearly_positive" ? "pos" : s.band === "neutral" ? "neu" : "neg";
/** The first day a duration shows (Today: today; none for every filing held). */
export const fromOf = (d: Dur, today: string): string | undefined => (d === "all" ? undefined : isoMinus(today, +d));

export function CompanyTimelinePage() {
  const { symbol: raw = "" } = useParams();
  const symbol = raw ? canon(raw.toUpperCase()) : "";
  const nav = useNavigate();
  useEffect(() => { if (raw && symbol !== raw) nav(`/timeline/${symbol}`, { replace: true }); }, [raw, symbol]);   // eslint-disable-line react-hooks/exhaustive-deps

  const wl = useWatchlist(), pf = usePortfolio();
  const held = useMemo(() => [...new Set(pf.holdings.filter((h) => h.side !== "sell").map((h) => h.symbol.toUpperCase()))], [pf]);
  const watched = useMemo(() => [...new Set(wl.lists.flatMap((l) => l.symbols.map((s) => s.toUpperCase())))], [wl]);

  const [cat, setCat] = useState<Set<Cat>>(() => new Set(["top"]));
  const [dur, setDur] = useState<Dur | null>(null);   // null: the view's own default (30 days for every company, every filing held for one)
  const [sent, setSent] = useState<Set<SentKey>>(() => new Set());
  const [type, setType] = useState("");                // a FinLit topic (every company) or a filing group (one company); "" all types
  const [open, setOpen] = useState(false);             // the filters on a phone
  useEffect(() => { setType(""); setDur(null); }, [symbol]);

  const one = !!symbol;
  const d: Dur = dur ?? (one ? "all" : "30");
  const today = todayIST();
  const from = fromOf(d, today);
  const keep = sent.size ? (s: Sentiment | null | undefined) => sent.has(sentKey(s)) : undefined;
  const nOn = (cat.has("top") ? 0 : 1) + (dur && dur !== (one ? "all" : "30") ? 1 : 0) + sent.size + (type ? 1 : 0);
  const reset = () => { setCat(new Set(["top"])); setDur(null); setSent(new Set()); setType(""); };

  const idx = useSearchIndex(true);
  const sum = useSummary(symbol, one);
  const name = sum.data?.profile.name ?? idx.data?.rows.find((r) => r[0].toUpperCase() === symbol)?.[1] ?? symbol;
  const co = shortName(name);
  useDocTitle(one ? `${co}: filings, news & sentiment` : "News sentiments",   // task #480 (team, 29 Nov 2026): "rename this as news sentiments"
    one ? `${name}'s exchange filings, news and investor presentations, with filters, and the sentiment of the newest presentation, transcript and results filing.`
      : "Exchange filings, news and investor presentations of listed companies, with filters by date, sentiment and type, and each one's sentiment.");

  const flip = <T,>(set: Set<T>, v: T) => { const n = new Set(set); if (n.has(v)) n.delete(v); else n.add(v); return n; };
  const pickCat = (c: Cat) => {
    if (c === "top") { setCat(new Set(["top"])); return; }
    const n = flip(cat, c); n.delete("top");
    setCat(n.size ? n : new Set(["top"]));
  };

  return (
    <div className="wrap ctl">
      <PageHeader plan="free" title="News sentiments" art="news" links={["/research", "/news", "/documents", "/concalls"]}
        description="Exchange filings, news and investor presentations, with filters by date, sentiment and type, and the sentiment analysis of a company's newest filings." />
      <div className="ctl-grid">
        <button type="button" className={buttonClass("secondary", "md", "ctl-ftog")} aria-expanded={open} aria-controls="ctl-filters" onClick={() => setOpen(!open)}>
          <Icon name="layers" />Filters{nOn ? ` (${nOn} on)` : ""}</button>
        <aside className={"card ctl-side" + (open ? " open" : "")} id="ctl-filters" aria-label="Filters">
          <h2 className="ctl-h">Timeline</h2>
          <p className="ctl-lede">Corporate announcements, company updates and NSE filings, newest first.</p>
          <CompanyPick symbol={symbol} name={co} />
          <fieldset className="ctl-fs" disabled={one}>
            <legend>Category</legend>
            {one && <p className="ctl-note">One company is chosen. <Link to="/timeline">Show every company</Link></p>}
            <Box type="checkbox" on={!one && cat.has("top")} label="Top stories" sub="Every listed company" onChange={() => pickCat("top")} />
            <Box type="checkbox" on={!one && cat.has("wl")} label="My watchlist" sub={watched.length ? `${nf(watched.length)} compan${watched.length === 1 ? "y" : "ies"}` : "No companies yet"} onChange={() => pickCat("wl")} />
            <Box type="checkbox" on={!one && cat.has("pf")} label="My portfolio" sub={held.length ? `${nf(held.length)} compan${held.length === 1 ? "y" : "ies"}` : "No holdings yet"} onChange={() => pickCat("pf")} />
          </fieldset>
          <fieldset className="ctl-fs">
            <legend>Duration</legend>
            {DUR.map(([k, l]) => <Box key={k} type="radio" name="ctl-dur" on={d === k} label={l} onChange={() => setDur(k)} />)}
            {one && <Box type="radio" name="ctl-dur" on={d === "all"} label="Every filing held" onChange={() => setDur("all")} />}
          </fieldset>
          <fieldset className="ctl-fs">
            <legend>Sentiment</legend>
            {SENT.map(([k, l]) => <Box key={k} type="checkbox" on={sent.has(k)} label={l} onChange={() => setSent(flip(sent, k))} />)}
            <p className="ctl-note">None ticked shows every item. Read from the wording by a financial-news language model; it describes the words, not the share.</p>
          </fieldset>
          <label className="ctl-fs ctl-sel"><span className="ctl-legend">Announcement type</span>
            <select value={type} onChange={(e) => setType(e.target.value)} aria-label="Announcement type">
              <option value="">All types</option>
              {one ? GROUPS.map((g) => <option key={g.key} value={g.key}>{g.label}</option>)
                : <>{FEED_TOPICS.map(([k, l]) => <option key={k} value={k}>{l}</option>)}<option value="documents">Annual reports &amp; presentations</option></>}
            </select></label>
          {nOn > 0 && <button type="button" className={buttonClass("quiet", "sm", "ctl-reset")} onClick={reset}>Reset filters</button>}
        </aside>
        <main className="ctl-main" aria-label={one ? `${co}'s timeline` : "Timeline of every company"}>
          {one ? <OneCompany symbol={symbol} name={name} from={from} keep={keep} type={type as GroupKey | ""} setType={setType} ready={!!sum.data} failed={sum.isError} />
            : <EveryCompany cat={cat} held={held} watched={watched} from={from} d={d} keep={keep} topic={type as FeedTopic | ""} />}
        </main>
      </div>
      <p className="muted ctl-disc">Filings and documents as the companies filed them with the exchange; the topic and the sentiment are FinLit's reading of their words. Describes what was filed; not a recommendation. Information only, not investment advice.</p>
    </div>
  );
}

function Box({ type, name, on, label, sub, onChange }: { type: "checkbox" | "radio"; name?: string; on: boolean; label: string; sub?: string; onChange: () => void }) {
  return <label className={"ctl-opt" + (on ? " on" : "")}><input type={type} name={name} checked={on} onChange={onChange} /><span>{label}{sub && <small>{sub}</small>}</span></label>;
}

/** Search a listed company by name or symbol; the chosen one's timeline opens at /timeline/<SYMBOL>. */
function CompanyPick({ symbol, name }: { symbol: string; name: string }) {
  const [q, setQ] = useState("");
  const sf = useIndexFilter(true);
  const nav = useNavigate();
  const hits = useMemo(() => (q.trim() ? sf.search(q, 8) : []), [sf.search, q]);   // eslint-disable-line react-hooks/exhaustive-deps
  const go = (s: string) => { setQ(""); nav(`/timeline/${encodeURIComponent(s)}`); };
  return (
    <div className="ctl-fs ctl-pick">
      <span className="ctl-legend" id="ctl-co">Company</span>
      {symbol && <p className="ctl-chosen"><CoLogo symbol={symbol} name={name} size={20} inline /><b>{name}</b><Link to="/timeline" aria-label="Clear the company: show every company">×</Link></p>}
      <label className="ctl-q"><Icon name="search" /><input type="search" value={q} onChange={(e) => setQ(e.target.value)} aria-labelledby="ctl-co" autoComplete="off" spellCheck={false} maxLength={60}
        placeholder={symbol ? "Change company" : "Name or NSE symbol"} onKeyDown={(e) => { if (e.key === "Enter" && hits[0]) { e.preventDefault(); go(hits[0][0]); } }} /></label>
      {hits.length > 0 && <ul className="ctl-hits" aria-label="Matching companies">{hits.map((h) => <li key={h[0]}><button type="button" onClick={() => go(h[0])}><CoLogo symbol={h[0]} name={h[1]} size={20} inline /><b>{h[1]}</b><span className="mono faint">{h[4] || h[0]}</span></button></li>)}</ul>}
      {q.trim() && sf.idx.data && !hits.length && <p className="ctl-note">No listed company matches “{q.trim()}”.</p>}
    </div>
  );
}

/** One company: the report's section, whole, narrowed by the filters, and its annual reports and presentations. */
function OneCompany({ symbol, name, from, keep, type, setType, ready, failed }: { symbol: string; name: string; from?: string; keep?: (s: Sentiment | null) => boolean;
  type: GroupKey | ""; setType: (t: string) => void; ready: boolean; failed: boolean }) {
  const ev = useSection<Events>(symbol, "events", ready);
  const docs = useFeed("document", { symbols: [symbol], limit: 150 });
  // the feed's "document" kind also holds meeting notices and updates (docType "Other filing"); those are in the filings list above, so only the
  // documents themselves are listed here: annual reports, investor presentations, call transcripts, offer documents and results filings
  const realDocs = useMemo(() => (docs.data ?? []).filter((i) => docType(i) !== "Other filing"), [docs.data]);
  const [allDocs, setAllDocs] = useState(false);
  const matching = realDocs.filter((i) => (!from || i.date >= from) && (!keep || keep(i.sentiment ?? null)));
  const shownDocs = allDocs ? matching : matching.slice(0, DOCS_FIRST);
  const filter = useMemo(() => ({ from, keep }), [from, keep]);
  return (
    <>
      <div className="card ctl-co">
        <CoLogo symbol={symbol} name={name} size={36} />
        <div className="ctl-co-t"><h2>{name}</h2><p className="muted">Exchange filings, news and presentations, newest first, and the sentiment of what they say.</p></div>
        <Link className={buttonClass("secondary", "md", "ctl-co-r")} to={`/stocks/${encodeURIComponent(symbol)}`}>Company report<span aria-hidden="true"> →</span></Link>
      </div>
      {(failed || ev.isError) ? <div className="card ctl-empty"><b>The filings list is not ready for this company yet</b><p>It appears once the company's report is prepared. <Link to={`/stocks/${encodeURIComponent(symbol)}`}>Open the report</Link> to prepare it, then come back.</p></div>
        : !ev.data ? <div className="skeleton" style={{ height: 320 }} aria-busy="true" aria-label="Loading the filings" />
        : <CompanyFilings e={ev.data} name={name} symbol={symbol} filter={filter} group={type || "all"} onGroup={(g) => setType(g === "all" ? "" : g)} />}
      <section className="card ctl-docs" aria-labelledby="ctl-docs-h">
        <div className="card-h"><h3 id="ctl-docs-h"><span className="ci"><Icon name="layers" /></span>Annual reports &amp; presentations</h3>
          <span className="s">{docs.data ? (matching.length === realDocs.length ? `${realDocs.length} document${realDocs.length === 1 ? "" : "s"}` : `${matching.length} of ${realDocs.length} match`) : ""}</span></div>
        {docs.isLoading ? <div className="skeleton" style={{ height: 120 }} />
          : docs.isError ? <p className="muted">The documents could not be loaded just now. Please try again shortly.</p>
          : !realDocs.length ? <p className="muted">No annual report, investor presentation or call transcript of this company in the feed yet.</p>
          : !matching.length ? <p className="muted">No document of this company matches these dates and sentiment.</p>
          : <ul className="ctl-list">{shownDocs.map((i) => <Row key={i.id} i={i} one />)}</ul>}
        {matching.length > DOCS_FIRST && <button type="button" className={buttonClass("secondary", "sm", "ctl-more")} aria-expanded={allDocs} onClick={() => setAllDocs(!allDocs)}>{allDocs ? "Show fewer" : `Show all ${matching.length}`}</button>}
        <p className="faint ctl-src">Source: the companies' filings with the exchange, sorted by FinLit into annual reports, presentations, call transcripts and results filings.</p>
      </section>
    </>
  );
}

/** Every company (or the member's watchlist and portfolio): the feed, newest first, a day at a time. */
function EveryCompany({ cat, held, watched, from, d, keep, topic }: { cat: Set<Cat>; held: string[]; watched: string[]; from?: string; d: Dur; keep?: (s: Sentiment | null) => boolean; topic: FeedTopic | "" }) {
  const mine = cat.has("top") ? [] : [...new Set([...(cat.has("wl") ? watched : []), ...(cat.has("pf") ? held : [])])];
  const scoped = !cat.has("top");
  const today = todayIST();
  const windowed = !!from && +d <= WINDOW_MAX;
  const list = useFeedPages("news,result,document", { scoped, symbols: mine, filed: true, topics: topic ? [topic] : [], limit: PAGE, ...(windowed ? { from, to: today } : {}) });
  const loaded = useMemo(() => (list.data?.pages || []).flat(), [list.data]);
  const inDates = loaded.filter((i) => !from || i.date >= from);
  const rows = inDates.filter((i) => !keep || keep(i.sentiment ?? null));
  const last = loaded[loaded.length - 1];
  const more = list.hasNextPage && (!from || !last || last.date >= from);
  // most filings read neutral, so a sentiment filter can leave few of the 60 loaded: load older pages by itself (up to AUTO_PAGES) until a screenful matches
  const nPages = list.data?.pages.length ?? 0;
  useEffect(() => {
    if (keep && rows.length < AUTO_ROWS && more && !list.isFetchingNextPage && !list.isError && nPages < AUTO_PAGES) list.fetchNextPage();
  }, [keep, rows.length, more, list.isFetchingNextPage, list.isError, nPages]);   // eslint-disable-line react-hooks/exhaustive-deps
  const groups = useMemo(() => { const g: { d: string; r: FeedItem[] }[] = []; rows.forEach((e) => { const l = g[g.length - 1]; if (l && l.d === e.date) l.r.push(e); else g.push({ d: e.date, r: [e] }); }); return g; }, [rows]);
  const who = cat.has("top") ? "every listed company" : [cat.has("wl") && "your watchlist", cat.has("pf") && "your portfolio"].filter(Boolean).join(" and ");
  if (scoped && !mine.length) return <div className="card ctl-empty"><b>No companies here yet</b><p>Add companies to a <Link to="/watchlist">watchlist</Link> or your <Link to="/holdings">portfolio</Link> to follow their filings, or tick Top stories.</p></div>;
  return (
    <>
      <div className="ctl-bar"><span><b>{nf(rows.length)}</b> {rows.length === 1 ? "item" : "items"} {keep && inDates.length !== rows.length ? `of ${nf(inDates.length)} loaded` : more ? "loaded" : "shown"} · {who}</span>
        <span className="ctl-hint">{topic ? (topic === "documents" ? "Annual reports & presentations" : TL[topic]) : "Filings, news and presentations"} · newest first</span></div>
      {list.isError && <div className="formerr">The timeline could not be loaded. Please try again shortly.</div>}
      {list.isLoading && <div className="skeleton" style={{ height: 320 }} aria-busy="true" aria-label="Loading the timeline" />}
      {!list.isLoading && !list.isError && !rows.length && <div className="card ctl-empty"><b>Nothing matches these filters{more ? " in what is loaded" : ""}</b>
        <p>{more ? "Load older items below, or widen the dates, the sentiment or the type." : d === "0" ? "No filing yet today. Try Last 7 days." : "Widen the dates, the sentiment or the type."}</p></div>}
      {groups.map((g) => (
        <section key={g.d} className="ctl-day"><h3>{dayLabel(g.d)}</h3>   {/* task #498: no count after the day; the bar above says how many items are shown */}
          <ul className="card ctl-list">{g.r.map((i) => <Row key={i.id} i={i} />)}</ul></section>))}
      {more && <button type="button" className={buttonClass("secondary", "md", "ctl-more")} disabled={list.isFetchingNextPage} onClick={() => list.fetchNextPage()}>
        {list.isFetchingNextPage ? "Loading…" : "Load older items"}</button>}
    </>
  );
}

/** One item: the company (every-company view), its headline linked to the document, its sentiment, its kind and the exchange's category. */
function Row({ i, one }: { i: FeedItem; one?: boolean }) {
  const href = safeUrl(i.link);
  const kind = i.kind === "document" ? docType(i) : i.topic && TL[i.topic] ? TL[i.topic] : i.kind === "result" ? "Results" : "Filing";
  const text = one ? i.title : headline(i);
  return (
    <li className="ctl-r">
      {!one && (i.symbol ? <Link className="ctl-sym" to={`/timeline/${encodeURIComponent(i.symbol)}`} title={coTitle({ symbol: i.symbol, name: i.company })}><CoLogo symbol={i.symbol} size={18} inline /><span>{shortLabel({ symbol: i.symbol, name: i.company })}</span></Link>
        : <span className="ctl-sym alt">Market</span>)}
      <div className="ctl-rb">
        <p>{!one && i.company ? <b>{shortName(i.company)} </b> : null}{href ? <a href={href} target="_blank" rel="noopener noreferrer" title={i.title}>{text}</a> : text}</p>
        <small><SentimentChip s={i.sentiment} /><span className="ui-chip ctl-k">{kind}</span>{i.category && i.category !== kind ? <span className="ctl-cat">{i.category}</span> : null}{one ? <span className="ctl-cat">{dayLabel(i.date)}</span> : null}
          {!one && i.symbol ? <Link className="ctl-rep" to={`/stocks/${encodeURIComponent(i.symbol)}`}>Report</Link> : null}</small>
      </div>
      {href ? <a className="ctl-open" href={href} target="_blank" rel="noopener noreferrer" aria-label="Open the document">PDF ↗</a> : <span />}
    </li>
  );
}
