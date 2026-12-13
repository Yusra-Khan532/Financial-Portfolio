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
// Task #536 (4 Dec 2026): the Announcement type has a dependent Subtype: picking a type lists only its subtypes, the exchange's own categories (as
// filed on NSE and BSE) with how many filings each holds for the dates chosen; the "documents" type is named for what it holds (investor meets and
// call updates, presentations, reports), which the old name "Annual reports & presentations" hid.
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
import { FEED_TOPICS, dayLabel, docType, headline, isoMinus, tidyTitle, shortName, todayIST, useFeed, useFeedCounts, useFeedPages, type FeedItem, type FeedTopic } from "../lib/feed";
import { GROUP, GROUPS, sortFilings, type GroupKey } from "../lib/filings";
import { Icon, ExtMark } from "../lib/icons";
import { safeUrl } from "../lib/safe";
import type { Sentiment } from "../lib/sentiment";
import { useDocTitle } from "../lib/title";
import { usePortfolio } from "../lib/portfolio";
import { useWatchlist } from "../lib/watchlist";
import { coTitle, shortLabel } from "../lib/companyLabel";
import "../styles/company-timeline.css";
import { capFirst } from "../lib/dots";

type Cat = "top" | "wl" | "pf";
type Dur = "all" | "0" | "7" | "30" | "90";
type SentKey = "pos" | "neu" | "neg" | "rt";
const DUR: [Dur, string][] = [["0", "Today"], ["7", "Last 7 days"], ["30", "Last 30 days"], ["90", "Last 90 days"]];
const SENT: [SentKey, string][] = [["pos", "Positive"], ["neu", "Neutral"], ["neg", "Negative"], ["rt", "Routine or not read yet"]];
/** The "documents" topic: investor meets and call updates (the most filed category of all), presentations, transcripts and reports. */
export const DOCS_LABEL = "Investor meets, presentations & reports";
const TL: Record<string, string> = { ...Object.fromEntries(FEED_TOPICS), documents: DOCS_LABEL };
const PAGE = 60;
const DOCS_FIRST = 6;
const DAY_FIRST = 10;   // task #660 J (15-d2: "lists of 44 items (3,947 px) and 16 items with no Show more"): a day shows its first 10, then "Show all N"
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
  const [type, setTypeOnly] = useState("");            // a FinLit topic (every company) or a filing group (one company); "" all types
  const [sub, setSub] = useState("");                  // task #536: one exchange category within the type; "" every subtype of it
  const setType = (t: string) => { setTypeOnly(t); setSub(""); };   // a new type starts with every one of its subtypes
  const [open, setOpen] = useState(false);             // the filters on a phone
  useEffect(() => { setTypeOnly(""); setSub(""); setDur(null); }, [symbol]);

  const one = !!symbol;
  const d: Dur = dur ?? (one ? "all" : "30");
  const today = todayIST();
  const from = fromOf(d, today);
  const keep = sent.size ? (s: Sentiment | null | undefined) => sent.has(sentKey(s)) : undefined;
  const nOn = (cat.has("top") ? 0 : 1) + (dur && dur !== (one ? "all" : "30") ? 1 : 0) + sent.size + (type ? 1 : 0) + (sub ? 1 : 0);
  const reset = () => { setCat(new Set(["top"])); setDur(null); setSent(new Set()); setType(""); };
  const mine = mineOf(cat, watched, held);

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
        description="Filings, news and investor presentations, with filters and filing sentiment." />
      <div className="ctl-grid">
        <button type="button" className={buttonClass("secondary", "md", "ctl-ftog")} aria-expanded={open} aria-controls="ctl-filters" onClick={() => setOpen(!open)}>
          <Icon name="layers" />Filters{nOn ? ` (${nOn} on)` : ""}</button>
        <aside className={"card ctl-side" + (open ? " open" : "")} id="ctl-filters" aria-label="Filters">
          <h2 className="ctl-h">News sentiments</h2>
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
                : <>{FEED_TOPICS.map(([k, l]) => <option key={k} value={k}>{l}</option>)}<option value="documents">{DOCS_LABEL}</option></>}
            </select></label>
          {type && (one ? <OneSubtypes symbol={symbol} ready={!!sum.data} group={type as GroupKey} from={from} sub={sub} setSub={setSub} />
            : <FeedSubtypes topic={type as FeedTopic} scoped={!cat.has("top")} symbols={mine} d={d} today={today} sub={sub} setSub={setSub} />)}
          {nOn > 0 && <button type="button" className={buttonClass("quiet", "sm", "ctl-reset")} onClick={reset}>Reset filters</button>}
        </aside>
        <main className="ctl-main" aria-label={one ? `News sentiments: ${co}` : "News sentiments: every company"}>
          {one ? <OneCompany symbol={symbol} name={name} from={from} keep={keep} type={type as GroupKey | ""} setType={setType} sub={sub} ready={!!sum.data} failed={sum.isError} />
            : <EveryCompany cat={cat} mine={mine} from={from} d={d} keep={keep} topic={type as FeedTopic | ""} sub={sub} />}
        </main>
      </div>
      <p className="muted ctl-disc">Filings and documents as the companies filed them with the exchange; the topic and the sentiment are FinLit's reading of their words. Describes what was filed; not a recommendation. Information only, not investment advice.</p>
    </div>
  );
}

function Box({ type, name, on, label, sub, onChange }: { type: "checkbox" | "radio"; name?: string; on: boolean; label: string; sub?: string; onChange: () => void }) {
  return <label className={"ctl-opt" + (on ? " on" : "")}><input type={type} name={name} checked={on} onChange={onChange} /><span>{label}{sub && <small>{sub}</small>}</span></label>;
}

/** The companies of the ticked Category boxes (none for Top stories: every company). */
const mineOf = (cat: Set<Cat>, watched: string[], held: string[]) => (cat.has("top") ? [] : [...new Set([...(cat.has("wl") ? watched : []), ...(cat.has("pf") ? held : [])])]);

/** Task #536: the Subtype dropdown under the Announcement type, listing only the chosen type's subtypes, most filed first. */
function SubtypeSelect({ label, opts, sub, setSub, note, busy }: { label: string; opts: [string, number][]; sub: string; setSub: (s: string) => void; note: string; busy?: boolean }) {
  const list = sub && !opts.some(([c]) => c === sub) ? [...opts, [sub, 0] as [string, number]] : opts;   // the picked one stays listed while the dates change
  const total = opts.reduce((a, [, n]) => a + n, 0);
  return (
    <label className="ctl-fs ctl-sel ctl-sub"><span className="ctl-legend">Subtype</span>
      <select value={sub} onChange={(e) => setSub(e.target.value)} aria-label="Announcement subtype" disabled={busy || !list.length}>
        {busy ? <option value="">Loading the subtypes…</option>
          : !list.length ? <option value="">No {label} filing in these dates</option>
          : <><option value="">All subtypes ({nf(total)})</option>{list.map(([c, n]) => <option key={c} value={c}>{c} ({nf(n)})</option>)}</>}
      </select>
      <span className="ctl-note">{note}</span></label>
  );
}

/** Every company: the chosen topic's exchange categories, counted by the server for the dates chosen (GET /api/feed/counts, at most two months). */
function FeedSubtypes({ topic, scoped, symbols, d, today, sub, setSub }: { topic: FeedTopic; scoped: boolean; symbols: string[]; d: Dur; today: string; sub: string; setSub: (s: string) => void }) {
  const days = d === "all" ? WINDOW_MAX : Math.min(+d, WINDOW_MAX);
  const c = useFeedCounts("news,result,document", { scoped, symbols, filed: true, topics: [topic], from: isoMinus(today, days), to: today });
  const label = TL[topic] ?? topic;
  return <SubtypeSelect label={label} opts={(c.data?.categories ?? []) as [string, number][]} sub={sub} setSub={setSub} busy={c.isLoading}
    note={`The exchange's own categories (NSE, BSE) within ${label}, most filed first${days < +d ? `, counted over the last ${days} days` : ""}.`} />;
}

/** One company: the categories of its filings in the chosen group, from the same filings the list below shows. */
function OneSubtypes({ symbol, ready, group, from, sub, setSub }: { symbol: string; ready: boolean; group: GroupKey; from?: string; sub: string; setSub: (s: string) => void }) {
  const ev = useSection<Events>(symbol, "events", ready);
  const opts = useMemo(() => {
    const n = new Map<string, number>();
    sortFilings(ev.data?.announcements ?? []).forEach((f) => { if (f.group === group && f.category && (!from || f.date >= from)) n.set(f.category, (n.get(f.category) ?? 0) + 1); });
    return [...n.entries()].sort((a, b) => b[1] - a[1] || a[0].localeCompare(b[0]));
  }, [ev.data, group, from]);
  const label = GROUP[group]?.label ?? "this type";
  return <SubtypeSelect label={label} opts={opts} sub={sub} setSub={setSub} busy={!ev.data && !ev.isError}
    note={`The exchange's own categories (NSE, BSE) of this company's ${label.toLowerCase()} filings, most filed first.`} />;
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
function OneCompany({ symbol, name, from, keep, type, setType, sub, ready, failed }: { symbol: string; name: string; from?: string; keep?: (s: Sentiment | null) => boolean;
  type: GroupKey | ""; setType: (t: string) => void; sub: string; ready: boolean; failed: boolean }) {
  const ev = useSection<Events>(symbol, "events", ready);
  const docs = useFeed("document", { symbols: [symbol], limit: 150 });
  // the feed's "document" kind also holds meeting notices and updates (docType "Other filing"); those are in the filings list above, so only the
  // documents themselves are listed here: annual reports, investor presentations, call transcripts, offer documents and results filings
  const realDocs = useMemo(() => (docs.data ?? []).filter((i) => docType(i) !== "Other filing"), [docs.data]);
  const [allDocs, setAllDocs] = useState(false);
  const matching = realDocs.filter((i) => (!from || i.date >= from) && (!keep || keep(i.sentiment ?? null)));
  const shownDocs = allDocs ? matching : matching.slice(0, DOCS_FIRST);
  const filter = useMemo(() => ({ from, keep, cat: sub || undefined }), [from, keep, sub]);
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

/** One day of the feed: its first DAY_FIRST items, and "Show all N" for the rest (task #660 J, 15-d2). */
function DayGroup({ d, r }: { d: string; r: FeedItem[] }) {
  const [all, setAll] = useState(false);
  const shown = all ? r : r.slice(0, DAY_FIRST);
  return (
    <section className="ctl-day"><h3>{dayLabel(d)}</h3>   {/* task #498: no count after the day; the bar above says how many items are shown */}
      <ul className="card ctl-list">{shown.map((i) => <Row key={i.id} i={i} />)}</ul>
      {r.length > DAY_FIRST && <button type="button" className={buttonClass("secondary", "sm", "ctl-more")} aria-expanded={all} onClick={() => setAll(!all)}>{all ? "Show fewer" : `Show all ${r.length}`}</button>}
    </section>
  );
}

/** Every company (or the member's watchlist and portfolio): the feed, newest first, a day at a time. */
function EveryCompany({ cat, mine, from, d, keep, topic, sub }: { cat: Set<Cat>; mine: string[]; from?: string; d: Dur; keep?: (s: Sentiment | null) => boolean; topic: FeedTopic | ""; sub: string }) {
  const scoped = !cat.has("top");
  const today = todayIST();
  const windowed = !!from && +d <= WINDOW_MAX;
  const list = useFeedPages("news,result,document", { scoped, symbols: mine, filed: true, topics: topic ? [topic] : [], category: topic && sub ? sub : undefined, limit: PAGE, ...(windowed ? { from, to: today } : {}) });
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
      <div className="ctl-bar"><span><b>{nf(rows.length)}</b> {rows.length === 1 ? "item" : "items"} {keep && inDates.length !== rows.length ? `of ${nf(inDates.length)} loaded` : more ? "loaded" : "shown"} · {capFirst(who)}</span>
        <span className="ctl-hint">{topic ? `${TL[topic]}${sub ? ` · ${capFirst(sub)}` : ""}` : "Filings, news and presentations"} · Newest first</span></div>
      {list.isError && <div className="formerr">The timeline could not be loaded. Please try again shortly.</div>}
      {list.isLoading && <div className="skeleton" style={{ height: 320 }} aria-busy="true" aria-label="Loading the timeline" />}
      {!list.isLoading && !list.isError && !rows.length && <div className="card ctl-empty"><b>Nothing matches these filters{more ? " in what is loaded" : ""}</b>
        <p>{more ? "Load older items below, or widen the dates, the sentiment or the type." : d === "0" ? "No filing yet today. Try Last 7 days." : "Widen the dates, the sentiment or the type."}</p></div>}
      {groups.map((g) => <DayGroup key={g.d} d={g.d} r={g.r} />)}
      {more && <button type="button" className={buttonClass("secondary", "md", "ctl-more")} disabled={list.isFetchingNextPage} onClick={() => list.fetchNextPage()}>
        {list.isFetchingNextPage ? "Loading…" : "Load older items"}</button>}
    </>
  );
}

/** One item: the company (every-company view), its headline linked to the document, its sentiment, its kind and the exchange's category. */
function Row({ i, one }: { i: FeedItem; one?: boolean }) {
  const href = safeUrl(i.link);
  const kind = i.kind === "document" ? docType(i) : i.topic && TL[i.topic] ? TL[i.topic] : i.kind === "result" ? "Results" : "Filing";
  const text = one ? tidyTitle(i.title) : headline(i);
  return (
    <li className="ctl-r">
      {!one && (i.symbol ? <Link className="ctl-sym" to={`/timeline/${encodeURIComponent(i.symbol)}`} title={coTitle({ symbol: i.symbol, name: i.company })}><CoLogo symbol={i.symbol} size={18} inline /><span>{shortLabel({ symbol: i.symbol, name: i.company })}</span></Link>
        : <span className="ctl-sym alt">Market</span>)}
      <div className="ctl-rb">
        <p>{!one && i.company ? <b>{shortName(i.company)} </b> : null}{href ? <a href={href} target="_blank" rel="noopener noreferrer" title={i.title}>{text}</a> : text}</p>
        <small><SentimentChip s={i.sentiment} /><span className="ui-chip ctl-k">{kind}</span>{i.category && i.category !== kind ? <span className="ctl-cat">{i.category}</span> : null}{one ? <span className="ctl-cat">{dayLabel(i.date)}</span> : null}
          {!one && i.symbol ? <Link className="ctl-rep" to={`/stocks/${encodeURIComponent(i.symbol)}`}>Report</Link> : null}</small>
      </div>
      {href ? <a className="ctl-open" href={href} target="_blank" rel="noopener noreferrer" aria-label="Open the document">PDF<ExtMark /></a> : <span />}
    </li>
  );
}
