// Section 18 "News and filings" (task #222, 19 Nov pack S1): what was the third tab of 17 ("Exchange announcements", the latest 6) grown into its own
// section: every NSE filing in the feed, "In simple words", the latest filing in each group, group chips with counts, the list under month headings
// (8 rows first, then "Show all"), and routine filings hidden until asked for (dashed). Rules and words: lib/filings.ts. Basic, as the tab was.
// Task #470 (28 Nov 2026): the filings, their filters and the Sentiment analysis moved to their own page, News sentiments (task #709: under Results, IPO & news;
// newsSentiments/NewsSentimentsPage.tsx, /timeline/<SYMBOL>), which draws CompanyFilings below. The report keeps its section heading (#news) and the card
// #announcements, so old links still land, with a button that opens the timeline for the same company. Every word describes; nothing advises.
import { useMemo, useRef, useState } from "react";
import { Link } from "react-router";
import type { Events } from "../lib/api";
import { Icon, ExtMark } from "../lib/icons";
import { Plain } from "../components/Plain";
import { BseLine, useBseHeld, type BseFilings } from "./BseHeld";
import { ChartHelp } from "../components/ChartHelp";
import { SectionHead } from "./Sections";
import { buttonClass } from "../components/ui/Button";
import { FilingScores } from "./FilingScores";
import "../styles/news-filings.css";
import { SentimentChip } from "../components/SentimentChip";
import { meanSentiment, useSymbolSentiment, type Sentiment } from "../lib/sentiment";
import { GROUP, GROUPS, dayMon, dayNum, filingsPlain, highlights, monShort, monthHead, sortFilings, type Filing, type GroupKey } from "../lib/filings";

const FIRST = 6;   // task #328 (developer file 27, change 7): six shown first (was eight)
const safe = (link: string | null) => (link && /^https?:\/\//.test(link) ? link : null);
const shortName = (n: string) => n.replace(/\s+(Ltd\.?|Limited)$/i, "").trim();

/** The company's filings on News & filings (task #470's Company timeline; task #752: News sentiments merged into /news, the last 90 days of the
 *  company's filings with its own filings section below). */
export const timelineHref = (symbol: string) => `/news?co=${encodeURIComponent(symbol.toUpperCase())}&range=90`;

/** Task #470: the report's News and filings section is now a pointer: how many filings are held and the newest one's date, and a button that opens the
 *  Company timeline for the same company, where the filings, their filters, the presentations and the Sentiment analysis are. */
export function NewsSection({ e, name, symbol, bse }: { e?: Events; name: string; symbol: string; /** task #946: set for a company listed only on BSE (the page reads it) */ bse?: BseFilings | null }) {
  const fs = useMemo(() => sortFilings(e?.announcements ?? []), [e]);
  const co = shortName(name);
  const ex = bse ? "BSE" : "NSE";   // task #946: a company listed only on BSE files with BSE
  const nRoutine = fs.filter((f) => f.routine).length;
  const latest = fs.filter((f) => !f.routine).slice(0, 3);
  return (
    <section className="block nf-block nf-moved">
      {/* task #725 (change 57): the count line is a grey dot at the end of the section description, no longer a two-line note above the list */}
      <SectionHead id="news" no="News & filings" icon="notes" tier="basic" sub="Now on the News & filings page, under Results, IPO & news." noteTitle="What is held"
        note={<>{e ? (fs.length ? <>{fs.length} filing{fs.length === 1 ? "" : "s"} with {ex} in the feed{nRoutine > 0 ? ` (${nRoutine} routine)` : ""}, the newest on {dayMon(fs[0].date)}. </> : "No filings in the feed for this company yet. ") : null}
          The list with its filters, the investor presentations and the Sentiment analysis are on one page.</>} />
      <div className="card nf-go-card" id="announcements">
        <div className="nf-go-t">
          <span className="ci" aria-hidden="true"><Icon name="notes" /></span>
          <div><h3>{co}: filings, news &amp; sentiment</h3></div>
        </div>
        <Link className={buttonClass("primary", "md", "nf-go-btn")} to={timelineHref(symbol)}>Open filings, news &amp; sentiment<span aria-hidden="true"> →</span></Link>
        {/* task #502 (dev-44 R20, "two stubs that point elsewhere"): the three latest filings are shown here, from the feed this section already reads
            (no extra request), each with its date, its group and a link to the filing on NSE; the full list stays on the Company timeline */}
        {latest.length > 0 && (
          <>{/* task #725 (change 38): date, category and title in fixed columns under a header row; the category a small label */}
          <div className="fx-fil-h" aria-hidden="true"><span>Date</span><span>Category</span><span>Filing (opens the document on {ex})</span></div>
          <ol className="nf-latest3 fx-fil" aria-label={`The ${latest.length} latest filings of ${co}`}>
            {latest.map((f) => { const href = safe(f.link); return (
              <li key={f.date + (f.time || "") + f.description.slice(0, 40)}>
                <time dateTime={f.date}>{dayMon(f.date)}</time><span className="nf-l3-g">{GROUP[f.group]?.short ?? GROUP[f.group]?.label}</span>
                <span className="nf-l3-t">{href ? <a href={href} target="_blank" rel="noopener noreferrer" title={`${f.title} (the filing on ${ex})`}>{f.title}<ExtMark /></a> : <span title={f.title}>{f.title}</span>}</span>
              </li>); })}
          </ol></>)}
        {latest.length > 0 && <p className="faint nf-l3-src">Source: the company's filings with {ex}, newest first; routine filings are left out here.</p>}
        <BseLine b={bse} />
      </div>
    </section>
  );
}

/** The Company timeline's filters, applied to one company's filings (task #470): the first day shown (none: every filing held) and the sentiment kept. */
export type FilingFilter = { from?: string; keep?: (s: Sentiment | null) => boolean; /** task #536: one exchange category (the timeline's Subtype) */ cat?: string };

/** The filings of one company with every feature the report's section had (tasks #222, #266, #328, #365): "In simple words", the latest in each group,
 *  the group chips with counts and average sentiment, routine filings on request, "Show all", and the Sentiment analysis. `filter` (the timeline's date
 *  and sentiment filters) narrows the tiles, the chips and the list; `group` with `onGroup` lets the page's Announcement type drive the chips. */
export function CompanyFilings({ e, name, symbol, filter, group, onGroup, Chip = SentimentChip }: { e?: Events; name: string; /** task #266: the three filings scored */ symbol?: string;
  filter?: FilingFilter; group?: GroupKey | "all"; onGroup?: (g: GroupKey | "all") => void;
  /** task #709: the sentiment chip; News sentiments passes its calm three-step chip (never "Clearly positive" on that page) */ Chip?: typeof SentimentChip }) {
  const [gOwn, setGOwn] = useState<GroupKey | "all">("all");
  const g = group ?? gOwn;
  const setG = (x: GroupKey | "all") => { setGOwn(x); onGroup?.(x); };
  const [all, setAll] = useState(false);
  const [routine, setRoutine] = useState(false);
  const [open, setOpen] = useState<Set<string>>(() => new Set());   // the filings whose whole text is open
  const card = useRef<HTMLDivElement>(null);
  const sentOf = useSymbolSentiment(symbol);   // task #365: each filing's sentiment score, matched by its link, else its date and title
  const bse = useBseHeld(symbol);   // task #946
  const held = useMemo(() => sortFilings(e?.announcements ?? []), [e]);
  if (!e) return null;
  // the timeline's filters first; `i` (the first six) is counted again over what is left, so "Show all" opens the rest of the narrowed list
  let k = 0;
  const fs: Filing[] = !filter?.from && !filter?.keep && !filter?.cat ? held
    : held.filter((f) => (!filter.from || f.date >= filter.from) && (!filter.cat || f.category === filter.cat) && (!filter.keep || filter.keep(sentOf(f)))).map((f) => ({ ...f, i: f.routine ? -1 : k++ }));
  const live = fs.filter((f) => !f.routine), nRoutine = fs.length - live.length;
  const counts = Object.fromEntries(GROUPS.map((x) => [x.key, live.filter((f) => f.group === x.key).length])) as Record<GroupKey, number>;
  // task #328 (developer file 27, change 7): one line a filing, six first; "Show all" opens the rest (rendered, marked nf-hid) inside a box that scrolls at 560 px
  const listed = (f: Filing) => (f.routine ? routine && (g === "all" || f.group === g) : g !== "all" ? f.group === g : true);
  const later = (f: Filing) => g === "all" && !f.routine && f.i >= FIRST;   // past the first six of the whole list
  const shown = (f: Filing) => listed(f) && (all || !later(f));
  const rowsAll = fs.filter(listed), rows = rowsAll.filter(shown);
  const months = [...new Set(rowsAll.map((f) => f.date.slice(0, 7)))];
  const keyOf = (f: Filing) => f.date + (f.time || "") + f.description.slice(0, 40);
  const flip = (k: string) => setOpen((o) => { const n = new Set(o); if (n.has(k)) n.delete(k); else n.add(k); return n; });
  const plain = filingsPlain(shortName(name), held, e.actions, !!bse);   // the summary describes every filing held, whatever the filters
  const tiles = highlights(fs, e.actions);
  const nInView = rows.length;   // as the pack: the filings on screen now ("8 filings" before Show all, "9" for Shares & fund raising)
  const toggleAll = () => {
    const on = !all; setAll(on);
    if (!on && card.current && card.current.getBoundingClientRect().top < 0) card.current.scrollIntoView({ block: "start" });   // collapsing from below: back to the card
  };
  return (
    <div className="nf-block nf-body">
      <BseLine b={bse} />
      {plain && <Plain>{plain}</Plain>}
      {tiles.length > 0 && <>
        <p className="nf-cap label">Latest in each group</p>
        <div className="nf-hl">{tiles.map((h) => {
          const link = safe(h.filing.link), Tag = link ? "a" : "div";
          return <Tag key={h.group + h.filing.date + h.filing.i} className="nf-h" style={{ "--gc": GROUP[h.group].colour } as React.CSSProperties} {...(link ? { href: link, target: "_blank", rel: "noopener noreferrer" } : {})}>
            <span className="nf-hk">{GROUP[h.group].label}</span><b>{h.title}</b><Chip s={sentOf(h.filing)} /><span className="nf-hd">{dayNum(h.filing.date)} {monShort(h.filing.date)} {h.filing.date.slice(0, 4)}{link ? <> · PDF <ExtMark /></> : null}</span></Tag>;
        })}</div>
      </>}
      <div className={"card acc acc-key nf-card" + (routine ? " rt" : "") + (all ? " all" : "")} id="filings" ref={card}>
        <div className="card-h"><h3><span className="ci"><Icon name="notes" /></span>All filings<ChartHelp id="news-filings" label="About these filings" /></h3>
          <span className="s nf-s"><span className="nf-n">{g === "all" && nInView < live.length ? `${nInView} of ${live.length} filings shown` : `${nInView} filing${nInView === 1 ? "" : "s"}`}</span>{nRoutine > 0 && <> · <button type="button" className="nf-rtb" aria-pressed={routine} onClick={() => setRoutine(!routine)}>{routine ? "Hide routine filings" : `Show ${nRoutine} routine filing${nRoutine === 1 ? "" : "s"}`}</button></>}</span></div>
        {live.length > 0 && <div className="fchips nf-f" role="group" aria-label="Show filings by group">
          <button type="button" className={"chip-b" + (g === "all" ? " on" : "")} aria-pressed={g === "all"} onClick={() => setG("all")}>All <span>{live.length}</span><Chip s={meanSentiment(live.map(sentOf))} word={false} avg /></button>
          {GROUPS.filter((x) => counts[x.key] > 0 || g === x.key).map((x) => <button key={x.key} type="button" className={"chip-b" + (g === x.key ? " on" : "")} aria-pressed={g === x.key} style={{ "--gc": x.colour } as React.CSSProperties} onClick={() => setG(x.key)}><i aria-hidden="true" />{x.label} <span>{counts[x.key]}</span><Chip s={meanSentiment(live.filter((f) => f.group === x.key).map(sentOf))} word={false} avg /></button>)}
        </div>}
        <div className="nf-list">
          {months.map((m) => { const inMonth = rowsAll.filter((f) => f.date.startsWith(m)), hidMonth = inMonth.every((f) => later(f));
            return <div key={m} className={hidMonth ? "nf-mo nf-hid" : "nf-mo"}><h4 className="nf-m">{monthHead(m)}</h4><ol className="nf-l">{inMonth.map((f) => {
            const link = safe(f.link), Tag = link ? "a" : "div", k = keyOf(f), isOpen = open.has(k);
            return <li key={k} className={"nf-r" + (f.routine ? " nf-rt" : "") + (later(f) ? " nf-hid" : "") + (isOpen ? " open" : "")}>
              <span className="nf-d"><b>{dayNum(f.date)}</b>{monShort(f.date)}{f.time && <small>{f.time}</small>}</span>
              <Tag className="nf-b" style={{ "--gc": GROUP[f.group].colour } as React.CSSProperties} {...(link ? { href: link, target: "_blank", rel: "noopener noreferrer" } : {})}>
                <span className="nf-c" title={GROUP[f.group].label}><span className="nf-cl">{GROUP[f.group].short ?? GROUP[f.group].label}</span></span><span className="nf-t">{f.title}</span><Chip s={sentOf(f)} /><span className="nf-k">NSE category: {f.category}</span>{link && <span className="nf-go" aria-hidden="true">PDF<ExtMark /></span>}
              </Tag>
              <button type="button" className="nf-exp" aria-expanded={isOpen} aria-label={isOpen ? "Show one line" : "Show the whole text"} onClick={() => flip(k)}>▾</button></li>;
          })}</ol></div>; })}
          {!held.length && <p className="muted">No filings in the feed for this company yet.</p>}
          {held.length > 0 && !rowsAll.length && <p className="muted nf-none">No filing of this company matches these filters. Widen the dates, the sentiment or the type{nRoutine > 0 && !routine ? ", or show the routine filings" : ""}.</p>}
        </div>
        {g === "all" && live.length > FIRST && <button type="button" className="nf-all" aria-expanded={all} onClick={toggleAll}>{all ? "Show fewer" : `Show all ${live.length}`}</button>}
        <p className="faint nf-foot">Source: {bse ? "BSE" : "NSE"} corporate announcements, as filed by the company. FinLit sorts them into groups; the exchange's own category is under each title. Times are IST.</p>
      </div>
      {symbol && <FilingScores symbol={symbol} name={shortName(name)} />}
    </div>
  );
}
