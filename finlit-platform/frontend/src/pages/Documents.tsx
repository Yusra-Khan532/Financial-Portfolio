import { PageHeader } from "../components/PageHeader";
import { CoLogo } from "../components/CoLogo";
import { SentimentChip } from "../components/SentimentChip";
import { useMemo, useState } from "react";
import { Link } from "react-router";
import { Icon } from "../lib/icons";
import { useDocTitle } from "../lib/title";
import { dayLabel, docType, useFeed } from "../lib/feed";
import { useWatchlist } from "../lib/watchlist";
import { coTitle, subLine, titleOf } from "../lib/companyLabel";
import { capFirst } from "../lib/dots";

/** Task #542, item 22 (M22): the page opens on what its name promises, annual reports and investor presentations; the routine filings (call transcripts,
 *  offer documents, results filings and the rest) are behind the type filter, and "All filings" shows every one. Cards come 24 at a time (221 cards made the
 *  page 16,900 px tall). */
const MAIN = "Annual reports & presentations";
const MAIN_TYPES = new Set(["Annual report", "Investor presentation"]);
const TYPES = [MAIN, "Annual report", "Investor presentation", "Call transcript", "Offer document", "Results filing", "Other filing", "All filings"];
const PAGE = 24;
const typeMatches = (pick: string, t: string) => (pick === "All filings" ? true : pick === MAIN ? MAIN_TYPES.has(t) : t === pick);
const COLOUR: Record<string, string> = { "Annual report": "var(--k1)", "Investor presentation": "var(--k2)", "Call transcript": "var(--k3)", "Offer document": "var(--k7)", "Results filing": "var(--k5)", "Other filing": "var(--k4)" };

export function DocumentsPage() {
  useDocTitle("Annual reports & presentations", "Annual reports, investor presentations, call transcripts and filings for the companies you follow, in one place.");
  const wl = useWatchlist();
  const mine = useMemo(() => [...new Set(wl.lists.flatMap((l) => l.symbols))], [wl]);
  const [onlyMine, setOnlyMine] = useState(false);
  const [type, setType] = useState(MAIN);
  const [q, setQ] = useState("");
  const [n, setN] = useState(PAGE);   // how many cards are drawn; a new filter or search starts again at 24
  const docs = useFeed("document", { scoped: onlyMine, symbols: onlyMine ? mine : [], q: q.trim().length > 1 ? q.trim() : "", limit: 150 });
  const res = useFeed("result", { scoped: onlyMine, symbols: onlyMine ? mine : [], q: q.trim().length > 1 ? q.trim() : "", limit: 100 });
  const all = useMemo(() => [...(docs.data || []), ...(res.data || []).filter((r) => r.link)].sort((a, b) => b.date.localeCompare(a.date)), [docs.data, res.data]);
  const matching = all.filter((i) => typeMatches(type, docType(i)));
  const shown = matching.slice(0, n);
  const loading = docs.isLoading || res.isLoading;
  return (
    <div className="wrap ipo">
      <PageHeader plan="free" title="Annual reports & presentations" art="report" links={["/news", "/results", "/research"]} actions={<label className="sw"><input type="checkbox" checked={onlyMine} onChange={(e) => { setOnlyMine(e.target.checked); setN(PAGE); }} /><span aria-hidden="true" /><b>Only my watchlist{mine.length ? ` (${mine.length})` : ""}</b></label>}
        description="Annual reports, presentations, transcripts and results filings, linked to the exchange." />
      <div className="ipo-bar2"><input className="cs-in" aria-label="Search documents" placeholder="Search company or title" value={q} onChange={(e) => { setQ(e.target.value); setN(PAGE); }} style={{ minWidth: 260 }} />
        <div className="fchips" role="group" aria-label="Type">{TYPES.map((t) => <button key={t} className={"chip-b" + (type === t ? " on" : "")} aria-pressed={type === t} onClick={() => { setType(t); setN(PAGE); }}>{t}</button>)}</div></div>
      {loading && <div className="skeleton" style={{ height: 220 }} />}
      {!loading && !shown.length && <div className="card dw-empty"><span className="dw-ei"><Icon name="book" /></span><b>{type === MAIN ? "No annual reports or presentations yet" : "No documents yet"}</b><p>Filings appear as companies are loaded.</p>
        {type !== "All filings" && all.length > 0 && <button type="button" className="btn sm" onClick={() => { setType("All filings"); setN(PAGE); }}>Show all filings ({all.length})</button>}</div>}
      <div className="doc-grid">{shown.map((i) => { const t = docType(i); return (
        <article key={i.id} className="card ui-card ui-card--sm doc-c" style={{ "--tc": COLOUR[t] } as React.CSSProperties}>
          <span className="doc-th"><span className="doc-t"><i />{t}</span><SentimentChip s={i.sentiment} /></span><h3>{i.link ? <a href={i.link} target="_blank" rel="noopener noreferrer">{i.title}</a> : i.title}</h3>
          <p>{i.symbol ? <Link to={`/stocks/${i.symbol}`}><CoLogo symbol={i.symbol} name={i.company} size={20} inline /><b title={coTitle({ symbol: i.symbol, name: i.company })}>{titleOf({ symbol: i.symbol, name: i.company })}</b></Link> : null}{i.symbol && i.company ? ((s) => (s ? ` ${s}` : ""))(subLine({ symbol: i.symbol, name: i.company }, i.company)) : i.company ? ` ${i.company}` : ""} · {capFirst(dayLabel(i.date))}</p></article>); })}</div>
      {!loading && matching.length > 0 && <div className="doc-more">
        <p className="muted" aria-live="polite">Showing {shown.length} of {matching.length}{type === MAIN ? " annual reports and presentations" : ""}{type === MAIN && all.length > matching.length ? `; ${all.length - matching.length} routine filings are under the type filter` : ""}.</p>
        {matching.length > shown.length && <button type="button" className="btn" onClick={() => setN((x) => x + PAGE)}>Show {Math.min(PAGE, matching.length - shown.length)} more</button>}
      </div>}
    </div>
  );
}
