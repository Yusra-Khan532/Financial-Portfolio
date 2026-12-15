// Task #727: the Market news desk (pack src/components/MarketNews.jsx): the FinLit News Journal (GET /api/news-journal, task #535). Its empty state
// until the team publishes a post; then the posts as cards, newest first (title, date, sources, a short summary; DATA-CONTRACT §4). The pack's
// "Tell me when it starts" asks a service the site does not have (no sign-up for journal posts exists), so that button opens the News Journal page,
// where the posts will appear, instead of promising an alert nobody would send.
import { Link } from "react-router";
import type { View } from "./NewsFilingsPage";
import { journalDay, journalPath } from "../lib/newsJournal";

export function MarketNews({ v }: { v: View }) {
  const j = v.journal, items = j.data?.items || [];
  if (j.isLoading) return <section className="fn-card" aria-label="Market news"><div className="fn-empty" role="status"><p className="fn-p fn-f13 fn-t2">Loading the News Journal…</p></div></section>;
  if (!items.length) {
    return (
      <section className="fn-card" aria-labelledby="fn-mn-h">
        <div className="fn-empty">
          <span className="fn-tile fn-tile--52">
            <svg width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" aria-hidden="true"><path d="M4 5h13v14H6a2 2 0 0 1-2-2zM17 9h3v8a2 2 0 0 1-2 2M8 9h5M8 13h5" /></svg>
          </span>
          <h2 id="fn-mn-h" className="fn-h2">{j.isError ? "The market news could not be loaded" : "No market news posts yet"}</h2>
          <p className="fn-p fn-f13 fn-t2" style={{ maxWidth: 520 }}>
            {j.isError ? "Please try again shortly. The exchange filings are on the Filings desk."
              : "The FinLit team will write world and market news here, each post with its sources and dates. Until the first one is published, the exchange filings are on the Filings desk."}
          </p>
          <div className="fn-wrapr" style={{ justifyContent: "center" }}>
            <button type="button" className="fn-btn fn-bp" onClick={() => { v.set({ keyOnly: true, hideRtn: true }); v.setDesk("fil"); }}>See this week’s filings worth a look</button>
            <Link className="fn-btn" to="/news/journal">Open the News Journal</Link>
          </div>
        </div>
      </section>
    );
  }
  return (
    <section aria-labelledby="fn-mn-h" className="fn-col" style={{ gap: 16 }}>
      <div className="fn-dhead">
        <div>
          <h2 id="fn-mn-h" className="fn-h2">Market news</h2>
          <p className="fn-sub">World and market news written by the FinLit team, each post with its sources and dates · newest first</p>
        </div>
        <Link className="fn-btn fn-sm" to="/news/journal">All journal posts →</Link>
      </div>
      <div className="fn-jg">
        {items.map((p) => (
          <Link key={p.id} className="fn-card fn-jc" to={journalPath(p.slug)}>
            <span className="fn-lbl">{p.region}</span>
            <b>{p.title}</b>
            {p.summary && <span className="fn-f125 fn-t2">{p.summary}</span>}
            <span className="fn-f11 fn-t3">{[journalDay(p.publishedAt), p.sourceCount ? `${p.sourceCount} ${p.sourceCount === 1 ? "source" : "sources"}` : "Sources on the post", p.author].filter(Boolean).join(" · ")}</span>
          </Link>))}
      </div>
      <p className="fn-note">{j.data?.disclaimer}</p>
    </section>
  );
}
