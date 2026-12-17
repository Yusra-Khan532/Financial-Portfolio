// Task #709: /timeline/:symbol keeps the company's own section below the workspace, so nothing the old page offered is lost (task #470): the report's
// filings section, whole (stock/NewsSection.tsx CompanyFilings: In simple words, the latest in each group, the group chips, routine filings, the
// Sentiment analysis of the newest presentation, transcript and results filing), and the company's annual reports and presentations from the feed.
// Its sentiment chips use this page's calm scale (CalmChip), so no "Clearly positive" or plain Positive / Negative appears on the page.
import { useMemo, useState } from "react";
import { Link } from "react-router";
import { CoLogo } from "../components/CoLogo";
import { useSection, type Events } from "../lib/api";
import { docType, useFeed } from "../lib/feed";
import { ExtMark } from "../lib/icons";
import { ROUTINE_HELP, type Average, type Sentiment } from "../lib/sentiment";
import { CompanyFilings } from "../stock/NewsSection";
import { dayLabel, fromFeed } from "./model";
import { ToneMeter } from "./primitives";
import { TONES, formatScore, toneKey } from "./tone";

const DOCS_FIRST = 6;

/** A filing's sentiment on the calm scale: the score and Neutral–negative / Neutral / Neutral–positive; "Routine filing" without a score. */
export function CalmChip({ s, word = true, avg = false }: { s?: Sentiment | Average | null; word?: boolean; avg?: boolean }) {
  if (!s) return null;
  if (s.band === "routine" || s.score == null) {
    if (avg) return null;
    return <span className="ns-chip ns-chip--none" title={"Routine filing. " + ROUTINE_HELP}>Routine filing</span>;
  }
  const t = TONES[toneKey(s.score)];
  const n = "n" in s ? s.n : null;
  const label = `${avg ? "Average tone" : "Tone"} ${formatScore(s.score)}${n != null ? ` of ${n} read` : ""}: ${t.label}. ${t.desc} Describes the wording, not the share.`;
  return (
    <span className={"ns-chip ns-chip--" + t.key} title={label} aria-label={label}>
      <ToneMeter tone={t.key} animate={false} /><b className="ns-num">{formatScore(s.score)}</b>{n != null && <span>· {n} read</span>}{word && <span>{t.label}</span>}
    </span>
  );
}

export function CompanySection({ symbol, name, ready, failed, today }: { symbol: string; name: string; ready: boolean; failed: boolean; today: string }) {
  const ev = useSection<Events>(symbol, "events", ready);
  const docs = useFeed("document", { symbols: [symbol], limit: 150 });
  // the feed's "document" kind also holds meeting notices and updates (docType "Other filing"); those are in the filings list, so only the documents
  // themselves are listed here: annual reports, investor presentations, call transcripts, offer documents and results filings
  const realDocs = useMemo(() => (docs.data ?? []).filter((i) => docType(i) !== "Other filing"), [docs.data]);
  const [all, setAll] = useState(false);
  const shown = all ? realDocs : realDocs.slice(0, DOCS_FIRST);
  const report = `/stocks/${encodeURIComponent(symbol)}`;
  return (
    <section className="ns-company" aria-labelledby="ns-co-h">
      <div className="ns-card ns-company__head">
        <CoLogo symbol={symbol} name={name} size={36} />
        <div className="ns-grow ns-minw0"><h2 className="ns-h2" id="ns-co-h">{name}: everything filed</h2>
          <p className="ns-intro">The company's own filings section from its report, every filing held, and its annual reports and presentations.</p></div>
        <Link className="ns-btn ns-btn--primary" to={report}>Company report →</Link>
      </div>
      {(failed || ev.isError)
        ? <div className="ns-card ns-empty"><div className="ns-empty__title">The filings list is not ready for this company yet</div>
          <div className="ns-empty__text">It appears once the company's report is prepared. <Link to={report}>Open the report</Link> to prepare it, then come back.</div></div>
        : !ev.data ? <div className="ns-card ns-skel" aria-busy="true" aria-label="Loading the company's filings"><i /><i /><i /></div>
        : <div className="ns-company__filings"><CompanyFilings e={ev.data} name={name} symbol={symbol} Chip={CalmChip} /></div>}
      <div className="ns-card ns-company__docs" aria-labelledby="ns-docs-h">
        <div className="ns-company__docs-h"><h3 className="ns-filters__title" id="ns-docs-h">Annual reports &amp; presentations</h3>
          <span className="ns-note ns-num">{docs.data ? `${realDocs.length} document${realDocs.length === 1 ? "" : "s"}` : ""}</span></div>
        {docs.isLoading ? <div className="ns-skel" aria-busy="true"><i /><i /></div>
          : docs.isError ? <p className="ns-empty__text">The documents could not be loaded just now. Please try again shortly.</p>
          : !realDocs.length ? <p className="ns-empty__text">No annual report, investor presentation or call transcript of this company in the feed yet.</p>
          : <ul className="ns-doclist">{shown.map((d) => {
            const it = fromFeed(d);
            return <li key={it.id}>
              <span className="ns-tag">{docType(d)}</span>
              <span className="ns-doclist__t">{it.pdfUrl ? <a href={it.pdfUrl} target="_blank" rel="noopener noreferrer">{it.headline}<ExtMark /></a> : it.headline}</span>
              <span className="ns-cell-sub ns-num">{dayLabel(it.date, today)}</span>
            </li>;
          })}</ul>}
        {realDocs.length > DOCS_FIRST && <button type="button" className="ns-more" aria-expanded={all} onClick={() => setAll(!all)}>{all ? "Show fewer ↑" : `Show all ${realDocs.length} ↓`}</button>}
        <p className="ns-note">Source: the companies' filings with the exchange, sorted by FinLit into annual reports, presentations, call transcripts and results filings.</p>
      </div>
    </section>
  );
}
