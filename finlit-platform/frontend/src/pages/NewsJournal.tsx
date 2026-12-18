// Task #535 (5 Dec 2026): the FinLit News Journal. World and market news posts written by the FinLit team (content creation), shown beside the
// site's live exchange feed (active news). /news/journal is the list, /news/journal/:slug one post; the News & filings page shows the newest posts
// at its top (JournalStrip). Posts are written and published in Console > News journal; nothing is seeded, so an empty list says why.
// Backend: finlit/newsjournal.py. Styles: styles/news-journal.css (every class starts with nj-).
import { useState } from "react";
import { Link, useParams } from "react-router";
import { PageHeader } from "../components/PageHeader";
import { CoLogo } from "../components/CoLogo";
import { useFeed, dayLabel, who } from "../lib/feed";
import { filingLine } from "../lib/dashboard";
import { safeUrl } from "../lib/safe";
import sanitize from "../lib/sanitize";
import { useDocTitle } from "../lib/title";
import { hostOf, httpsUrl, journalDay, journalPath, updatedLine, useJournal, useJournalPost, type JournalCard } from "../lib/newsJournal";
import "../styles/news-journal.css";
import { afterDot, capFirst } from "../lib/dots";

export const JOURNAL_LINE = "World and market news written by the FinLit team, each post with its sources and dates, beside the live exchange filings.";
const nf = (n: number) => n.toLocaleString("en-IN");

/** The writer, the day and the reading time of a post, one line. */
function Byline({ p }: { p: JournalCard }) {
  const up = updatedLine(p);
  return <p className="nj-by">{p.author ? <span>By <b>{p.author}</b></span> : null}{p.publishedAt ? <time dateTime={p.publishedAt}>{journalDay(p.publishedAt)}</time> : null}
    {up ? <span>{up}</span> : null}<span>{p.readMinutes} min read</span></p>;
}

function Card({ p }: { p: JournalCard }) {
  return (
    <li className="nj-card">
      <Link to={journalPath(p.slug)} className="nj-card-a">
        <span className="nj-kicker">{p.region}</span>
        <h2 className="nj-card-t">{p.title}</h2>
        <p className="nj-card-s">{p.summary}</p>
      </Link>
      <Byline p={p} />
      {(p.tags.length > 0 || p.sourceCount > 0) && <p className="nj-tags">{p.tags.map((t) => <span key={t} className="nj-tag">{t}</span>)}
        {p.sourceCount > 0 && <span className="nj-srcn">{p.sourceCount} {p.sourceCount === 1 ? "source" : "sources"}</span>}</p>}
    </li>
  );
}

export const LIVE_FIRST = 5;
/** The live exchange feed beside the journal: the newest filings and results filings, each with its company, date and source. */
export function LiveFeed({ limit = 10 }: { limit?: number }) {
  const q = useFeed("news,result", { limit, filed: true });
  const all = q.data || [];
  // task #660 (28-d1): the newest 5 first (the list was 10 rows, about 1,100 px, beside the journal); the rest one tap away
  const [more, setMore] = useState(false);
  const rows = more ? all : all.slice(0, LIVE_FIRST);
  return (
    <section className="card nj-live" aria-labelledby="nj-live-h">
      <div className="nj-live-h"><h2 id="nj-live-h"><span className="nj-dot" aria-hidden="true" />Live from the exchanges</h2>
        <p>Company filings and results as the exchanges publish them, newest first.</p></div>
      {q.isLoading ? <div className="skeleton" style={{ height: 220 }} /> : q.isError ? <p className="nj-note">The live filings could not be loaded. Please try again shortly.</p>
        : !rows.length ? <p className="nj-note">No exchange filings have come in yet today.</p> : (
          <ul className="nj-live-l">{rows.map((x) => {
            const href = safeUrl(x.link);
            const line = filingLine(x);
            return <li key={x.id}>
              <span className="nj-live-co">{x.symbol && !/^\d+$/.test(x.symbol) ? <Link to={`/stocks/${encodeURIComponent(x.symbol)}`}><CoLogo symbol={x.symbol} name={x.company || x.symbol} size={18} inline /><b>{who(x)}</b></Link> : <b>{who(x) || "Market"}</b>}
                <time dateTime={x.date}>{dayLabel(x.date)}</time></span>
              <span className="nj-live-t">{href ? <a href={href} target="_blank" rel="noopener noreferrer" title={x.title}>{line}</a> : line}</span>
              <small>{x.source || "Exchange filing"}</small>
            </li>;
          })}</ul>)}
      {all.length > LIVE_FIRST && <button type="button" className="nj-live-more" aria-expanded={more} onClick={() => setMore((m) => !m)}>{more ? "Show fewer" : `Show ${all.length - LIVE_FIRST} more`}</button>}
      <Link className="nj-more" to="/news">All news &amp; filings →</Link>
    </section>
  );
}

export function NewsJournalPage() {
  useDocTitle("News Journal", JOURNAL_LINE);
  const [region, setRegion] = useState("");
  const all = useJournal("", 1);                       // the region counts, whatever is chosen
  const list = useJournal(region, 30);
  const d = list.data;
  const regions = all.data?.regions || [];
  const total = all.data?.total ?? 0;
  return (
    <div className="wrap nj">
      <PageHeader plan="free" title="News Journal" art="news" description={JOURNAL_LINE} links={["/news", "/results", "/fii-dii", "/macro"]} learn={false} />
      <div className="nj-grid">
        <div className="nj-main">
          {total > 0 && regions.length > 1 && (
            <div className="nj-regions" role="group" aria-label="Region">
              <button type="button" className={"ui-tab chip-b" + (!region ? " on" : "")} aria-pressed={!region} onClick={() => setRegion("")}>All{" "}<span>{nf(total)}</span></button>
              {regions.map(([r, n]) => <button key={r} type="button" className={"ui-tab chip-b" + (region === r ? " on" : "")} aria-pressed={region === r} onClick={() => setRegion(r)}>{r}{" "}<span>{nf(n)}</span></button>)}
            </div>)}
          {list.isLoading ? <div className="skeleton" style={{ height: 260 }} />
            : list.isError ? <div className="formerr" role="alert">The journal could not be loaded. Please try again shortly.</div>
            : !d?.items.length ? (
              <div className="card nj-empty">
                <h2>No journal posts yet</h2>
                <p>The FinLit team writes world and market news here: what happened, where, and what it means for Indian markets. Every post names its writer,
                  the day it was published and the sources it draws on, with their dates.</p>
                <p>Until the first post is published, the live exchange filings are <span className="nj-wide">on the right</span><span className="nj-narrow">below</span>,
                  and every filing is on <Link to="/news">News &amp; filings</Link>.</p>
              </div>)
            : <>
              <p className="nj-count"><b>{nf(d.total)}</b> {d.total === 1 ? "post" : "posts"}{region ? ` · ${capFirst(region)}` : ""} · Newest first</p>
              <ul className="nj-list">{d.items.map((p) => <Card key={p.id} p={p} />)}</ul>
            </>}
          <p className="nj-disc">{d?.disclaimer || all.data?.disclaimer || "Written by the FinLit team from the sources listed with each post. It describes events and markets; it is not a recommendation. Information only, not investment advice."}</p>
        </div>
        <aside className="nj-side"><LiveFeed /></aside>
      </div>
    </div>
  );
}

export function NewsJournalPostPage() {
  const { slug = "" } = useParams();
  const q = useJournalPost(slug);
  const p = q.data;
  const more = useJournal("", 4);
  useDocTitle(p?.title || "News Journal", p?.summary || JOURNAL_LINE);
  const others = (more.data?.items || []).filter((x) => x.slug !== slug).slice(0, 3);
  return (
    <div className="wrap nj nj-post">
      <nav className="nj-crumbs" aria-label="Breadcrumb"><Link to="/news">News</Link><span aria-hidden="true">/</span><Link to="/news/journal">News Journal</Link></nav>
      <div className="nj-grid">
        <div className="nj-main">
          {q.isLoading ? <div className="skeleton" style={{ height: 420 }} />
            : q.isError || !p ? (
              <div className="card nj-empty">
                <h1 className="ui-title">{q.error?.status === 404 ? "This post is not published" : "This post could not be loaded"}</h1>
                <p>{q.error?.status === 404 ? "It may have been taken down for a correction, or the address is not right." : "Please try again shortly."}</p>
                <p><Link to="/news/journal">All News Journal posts →</Link></p>
              </div>)
            : (
              <article className="card nj-art">
                <span className="nj-kicker">{p.region}</span>
                <h1 className="ui-title ui-title--read nj-h1">{p.title}</h1>
                {p.summary && <p className="nj-lede">{p.summary}</p>}
                <Byline p={p} />
                <div className="nj-body" dangerouslySetInnerHTML={{ __html: sanitize(p.bodyHtml || "") }} />
                {p.tags.length > 0 && <p className="nj-tags">{p.tags.map((t) => <span key={t} className="nj-tag">{t}</span>)}</p>}
                <section className="nj-src" aria-labelledby="nj-src-h">
                  <h2 id="nj-src-h">Sources</h2>
                  {p.sources.length ? <ol>{p.sources.map((s, i) => {
                    const href = httpsUrl(s.url);
                    return <li key={i}>{href ? <a href={href} target="_blank" rel="noopener noreferrer nofollow">{s.title}</a> : <span>{s.title}</span>}
                      <small>{[s.publisher, s.date, href ? hostOf(href) : ""].filter(Boolean).map(afterDot).join(" · ")}</small></li>;
                  })}</ol> : <p className="nj-note">No source is listed for this post.</p>}
                </section>
                <p className="nj-disc">{p.disclaimer}</p>
              </article>)}
        </div>
        <aside className="nj-side">
          {others.length > 0 && (
            <section className="card nj-others" aria-labelledby="nj-oth-h">
              <h2 id="nj-oth-h">More from the journal</h2>
              <ul>{others.map((o) => <li key={o.id}><Link to={journalPath(o.slug)}>{o.title}</Link><small>{[o.region, journalDay(o.publishedAt)].filter(Boolean).map(afterDot).join(" · ")}</small></li>)}</ul>
              <Link className="nj-more" to="/news/journal">All journal posts →</Link>
            </section>)}
          <LiveFeed limit={8} />
        </aside>
      </div>
    </div>
  );
}

/** The top of News & filings: the newest journal posts, or one line saying what the journal is while it has none. */
export function JournalStrip() {
  const q = useJournal("", 3);
  if (q.isLoading || q.isError) return null;    // the filings below are the page's main content: the strip never holds them up
  const items = q.data?.items || [];
  if (!items.length) return null;    // task #542 (M5): nothing until the journal has a post (the journal's own page says why it is empty)
  return (
    <section className="card nj-strip" aria-labelledby="nj-strip-h">
      <div className="nj-strip-h"><h2 id="nj-strip-h">From the FinLit News Journal</h2><Link to="/news/journal">All journal posts →</Link></div>
      <ul>{items.map((p) => <li key={p.id}><Link to={journalPath(p.slug)}><span className="nj-kicker">{p.region}</span><b>{p.title}</b><small>{[p.author, journalDay(p.publishedAt)].filter(Boolean).map(afterDot).join(" · ")}</small></Link></li>)}</ul>
    </section>
  );
}
