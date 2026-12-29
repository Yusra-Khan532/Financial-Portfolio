// Task #787: FinLit's monthly data stories. /research/data is the list, /research/data/:slug one story: the figures answer first, the sector and
// size tables (a bar per row shows the share), the method, the sources, the CSV and Markdown copies and the disclaimer. The same words as the
// crawler page (backend seo.render_data_story), all from GET /api/data-stories/<slug>. Styles: styles/data-story.css (every class starts dst-).
import { Link, useParams } from "react-router";
import { useDocTitle } from "../lib/title";
import { NOT_CLASSIFIED, STORIES_HOW, STORIES_LINE, STORIES_OPENING, num, pct, storyDay, useStories, useStory, type SectorRow } from "./api";
import "../styles/data-story.css";

function Bar({ share }: { share: number | null }) {
  const w = Math.max(0, Math.min(100, share ?? 0));
  return <span className="dst-bar" aria-hidden="true"><span style={{ width: `${w}%` }} /></span>;
}

function SectorTable({ rows, counted, debtFree, share, small }: { rows: SectorRow[]; counted: number; debtFree: number; share: number | null; small: number }) {
  // task #671: on a phone the table scrolls sideways inside its box, so the box can take focus and be scrolled from a keyboard (the site's pattern)
  return (
    <div className="dst-scroll" role="region" aria-label="Table: debt-free companies by sector" tabIndex={0}>
      <table className="dst-table">
        <caption className="dst-cap">Debt-free companies by NSE macro sector, largest share first</caption>
        <thead><tr><th scope="col">Sector</th><th scope="col" className="dst-n">Companies counted</th><th scope="col" className="dst-n">Debt-free</th><th scope="col">Share debt-free</th></tr></thead>
        <tbody>
          {rows.map((r) => (
            <tr key={r.sector} className={r.sector === NOT_CLASSIFIED ? "dst-muted" : undefined}>
              <th scope="row">{r.sector}{r.small && <small className="dst-small"> fewer than {small} companies</small>}</th>
              <td className="dst-n">{num(r.companies)}</td><td className="dst-n">{num(r.debtFree)}</td>
              <td><span className="dst-share"><Bar share={r.share} /><b>{pct(r.share)}</b></span></td>
            </tr>))}
        </tbody>
        <tfoot><tr><th scope="row">All sectors</th><td className="dst-n">{num(counted)}</td><td className="dst-n">{num(debtFree)}</td><td><span className="dst-share"><Bar share={share} /><b>{pct(share)}</b></span></td></tr></tfoot>
      </table>
    </div>
  );
}

export function DataStoryPage() {
  const { slug = "" } = useParams();
  const q = useStory(slug);
  const s = q.data;
  useDocTitle(s?.title || "Data stories", s?.description || STORIES_LINE);
  const status = q.error?.status;
  return (
    <div className="wrap dst">
      <nav className="dst-crumbs" aria-label="Breadcrumb"><Link to="/research">Research</Link><span aria-hidden="true">/</span><Link to="/research/data">Data stories</Link></nav>
      {q.isLoading ? <div className="skeleton" style={{ height: 520, minHeight: "100vh" }} />
        : q.isError || !s ? (
          <div className="card dst-empty">
            <h1 className="ui-title">{status === 404 ? "There is no data story at this address" : status === 503 ? "The figures are being prepared" : "This data story could not be loaded"}</h1>
            <p>{status === 404 ? "The address may be mistyped." : status === 503 ? "FinLit reads them once from its stored filings; please try again in a few minutes." : "Please try again shortly."}</p>
            <p><Link to="/research/data">All data stories →</Link></p>
          </div>)
        : (
          <article className="card dst-art">
            <span className="dst-kicker">Data story · {s.monthText}</span>
            <h1 className="ui-title ui-title--read dst-h1">{s.title}</h1>
            <p className="dst-lede">{s.dek}</p>
            <p className="dst-by">By <b>{s.author}</b><span>Figures read on <time dateTime={s.readOn}>{storyDay(s.readOn)}</time></span></p>
            <section aria-labelledby="dst-fig-h">
              <h2 id="dst-fig-h">The figures</h2>
              <div className="dst-kpis">
                <div className="dst-kpi"><span>Companies counted</span><b>{num(s.figures.counted)}</b></div>
                <div className="dst-kpi"><span>Debt-free</span><b>{num(s.figures.debtFree)}</b></div>
                <div className="dst-kpi"><span>Share debt-free</span><b>{pct(s.figures.share)}</b></div>
              </div>
              {s.lead.map((x, i) => <p key={i}>{x}</p>)}
            </section>
            <section aria-labelledby="dst-sec-h">
              <h2 id="dst-sec-h">By sector</h2>
              <SectorTable rows={s.figures.sectors} counted={s.figures.counted} debtFree={s.figures.debtFree} share={s.figures.share} small={20} />
            </section>
            <section aria-labelledby="dst-size-h">
              <h2 id="dst-size-h">By company size</h2>
              <div className="dst-scroll" role="region" aria-label="Table: debt-free companies by size" tabIndex={0}>
                <table className="dst-table">
                  <thead><tr><th scope="col">Size</th><th scope="col">Market value</th><th scope="col" className="dst-n">Companies counted</th><th scope="col" className="dst-n">Debt-free</th><th scope="col">Share debt-free</th></tr></thead>
                  <tbody>{s.figures.sizes.map((r) => (
                    <tr key={r.size}><th scope="row">{r.size}</th><td>{r.range}</td><td className="dst-n">{num(r.companies)}</td><td className="dst-n">{num(r.debtFree)}</td>
                      <td><span className="dst-share"><Bar share={r.share} /><b>{pct(r.share)}</b></span></td></tr>))}</tbody>
                </table>
              </div>
            </section>
            <section aria-labelledby="dst-m-h">
              <h2 id="dst-m-h">Method</h2>
              {s.method.map((x, i) => <p key={i}>{x}</p>)}
            </section>
            <section aria-labelledby="dst-src-h">
              <h2 id="dst-src-h">Sources</h2>
              <ol className="dst-src">{s.sources.map((x) => <li key={x.url}><a href={x.url} target="_blank" rel="noopener noreferrer">{x.title}</a></li>)}</ol>
            </section>
            <section aria-labelledby="dst-dl-h" className="dst-dl">
              <h2 id="dst-dl-h">Download and reuse</h2>
              <p className="dst-links"><a className="btn" href={s.csv} download rel="nofollow">Download the table (CSV)</a><a href={s.markdown}>Read as Markdown</a><Link to="/research/data">All data stories</Link></p>
              <p>Free to quote with a link to this page, citing FinLit Ventures and the date the figures were read.</p>
              <p>Terms used: <Link to="/glossary/debt-to-equity-ratio-d-e">Debt-to-equity ratio (D/E)</Link>, <Link to="/glossary/borrowings-total-debt">Borrowings (total debt)</Link>, <Link to="/glossary/market-capitalisation-market-cap">Market capitalisation</Link>.</p>
            </section>
            <p className="dst-disc">{s.disclaimer}</p>
          </article>)}
    </div>
  );
}

export function DataStoriesPage() {
  const q = useStories();
  useDocTitle("Data stories", STORIES_LINE);
  const rows = q.data?.stories || [];
  return (
    <div className="wrap dst">
      <nav className="dst-crumbs" aria-label="Breadcrumb"><Link to="/research">Research</Link></nav>
      <div className="card dst-art">
        <span className="dst-kicker">Research</span>
        <h1 className="ui-title dst-h1">FinLit data stories</h1>
        <p className="dst-lede">{STORIES_OPENING}</p>
        {q.isLoading ? <div className="skeleton" style={{ height: 120 }} />
          : q.isError ? <p className="dst-note">The list could not be loaded. Please try again shortly.</p>
          : !rows.length ? <p className="dst-note">No data story is published yet.</p>
          : <ul className="dst-list">{rows.map((r) => (
            <li key={r.slug}><Link to={r.path} className="dst-card">
              <span className="dst-kicker">{r.monthText}</span><b>{r.title}</b><span>{r.dek}</span>
              {r.readOn && <small>Figures read on {storyDay(r.readOn)}</small>}
            </Link></li>))}</ul>}
        <section aria-labelledby="dst-how-h">
          <h2 id="dst-how-h">How a story is made</h2>
          {STORIES_HOW.map((x) => <p key={x}>{x}</p>)}
        </section>
        <p className="dst-disc">Information only, not investment advice. FinLit Ventures is not registered with SEBI or AMFI.</p>
      </div>
    </div>
  );
}
