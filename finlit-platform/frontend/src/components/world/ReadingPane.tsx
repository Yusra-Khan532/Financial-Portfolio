// The Global Desk's reading pane (Global Desk Part 6, docs/WORLD.md D69-D72, task #591): one story, shown beside the desk's table on a computer,
// as a full-screen sheet on a phone, and as the body of the story page (/world/story/:id). In the zero-budget design's order: FinLit's one-line
// summary on top (labelled "AI-assisted · not reviewed" when FinLit's AI writing help wrote it, otherwise the line of facts FinLit holds), the lead
// headline with its source, time and "Read at publisher", the names, driver and sectors, an official release's details, then every outlet's report
// (its own headline as a link, its name and time; never an article's text, never a publisher's picture) and the story's timeline.
// No NewsArticle markup: a story is grouped by FinLit from many outlets, so it carries no author's article data.
// Part 10 (impact cards, task #592): the pages pass "How this reaches India" (components/world/ImpactCard.tsx) into the one marked place below through the `impact` prop. Styles: styles/world-desk.css (wdk-).
// Task #646 (D109): "Reaches in India": the Indian sectors (each to its Sector Pulse page, or the desk filtered on it) and listed shares (each to its
// company page) the story reaches, with how, and the market gate's reason for keeping it; the same links, shorter, sit under each row's headline.
import type { ReactNode } from "react";
import { Link } from "react-router";
import { afterDot } from "../../lib/dots";
import { safeUrl } from "../../lib/safe";
import {
  AI_NOTE, DISCLAIMER, DOTS, MEDIA_NOTE, ago, importanceText, partsText, reachWhy, reasonText, sectorHref, shareHref, useDeskStory, type DeskReport, type DeskStory,
  type Market,
} from "../../lib/worldDesk";
import { withFixed } from "../../lib/pageDisclaimer";
import { AskAboutStory } from "./AskWorld";   // Global Desk Part 20 (task #649): FinLit AI about this story

/** The sectors and shares a story reaches, as links: `max` of each in a feed row (with "+N more"), all of them in the pane. */
export function Reaches({ m, max, why = false }: { m?: Market; max?: number; why?: boolean }) {
  if (!m || !m.kept || (!m.sectors.length && !m.shares.length)) return null;
  const secs = max ? m.sectors.slice(0, max) : m.sectors;
  const shares = max ? m.shares.slice(0, max) : m.shares;
  const more = (m.sectors.length - secs.length) + (m.shares.length - shares.length);
  const stop = (e: { stopPropagation: () => void }) => e.stopPropagation();
  return (
    <ul className={`wdk-reach${why ? " wdk-reach-full" : ""}`} aria-label="Indian sectors and shares this story reaches">
      {secs.map((x) => (
        <li key={x.code} className="wdk-reach-sec"><Link to={sectorHref(x)} onClick={stop} title={reachWhy(x)}>{x.name}</Link>
          {why && <span className="wdk-reach-why">{reachWhy(x)}</span>}</li>))}
      {shares.map((x) => (
        <li key={x.symbol} className="wdk-reach-shr"><Link to={shareHref(x)} onClick={stop} title={x.name}>{x.symbol}</Link>
          {why && <span className="wdk-reach-why">{x.via === "named" ? `${x.name}${x.sector ? `, ${x.sector}` : ""}` : `${x.via}${x.sector ? `, ${x.sector}` : ""}`}</span>}</li>))}
      {more > 0 && <li className="wdk-reach-more">+{more} more</li>}
    </ul>
  );
}

export function ImportanceMark({ s }: { s: Pick<DeskStory, "importance"> }) {
  const i = s.importance;
  return (
    <span className={`wdk-imp wdk-imp-${i.level}`} title={partsText(i)} aria-label={importanceText(i)}>
      <span className="wdk-dots" aria-hidden="true">{[1, 2, 3].map((n) => <i key={n} className={n <= DOTS[i.level] ? "on" : ""} />)}</span>
      <span aria-hidden="true">{i.label}</span>
    </span>
  );
}

function Report({ r }: { r: DeskReport }) {
  const href = safeUrl(r.url);
  return (
    <li className="wdk-rep">
      <p className="wdk-rep-meta">
        <b>{r.outlet}</b><span aria-hidden="true">·</span><time dateTime={r.publishedAt}>{r.when}</time>
        {r.kind !== "media" && <span className="wdk-pill">{r.kindLabel}</span>}
      </p>
      <p className="wdk-rep-h">
        {href ? <a href={href} target="_blank" rel="noopener noreferrer nofollow" lang={r.language}>{r.title}<span className="sr-only"> (read at {r.outlet}, opens a new tab)</span></a>
          : <span lang={r.language}>{r.title}</span>}
      </p>
      {r.translation && <p className="wdk-mt">{r.translation}</p>}
      {r.detail && r.detail.length > 0 && <ul className="wdk-detail">{r.detail.map((d) => <li key={d}>{d}</li>)}</ul>}
    </li>
  );
}

export interface ReadingPaneProps {
  id: number;
  /** The story as the table already holds it, shown at once while its reports load. */
  preview?: DeskStory;
  /** The pane's own close button (the phone sheet and the desk's pane); the story page has none. */
  onClose?: () => void;
  /** Part 10 (impact cards, components/world/ImpactCard.tsx): the "How this reaches India" card for this story, passed in by the desk and the story page. */
  impact?: ReactNode;
  /** The story page: a level-one heading and no "Open the story page" link. */
  page?: boolean;
  headingId?: string;
}

export function ReadingPane({ id, preview, onClose, impact, page = false, headingId = "wdk-pane-h" }: ReadingPaneProps) {
  const q = useDeskStory(id);
  const s: DeskStory | undefined = q.data?.stories[0] || preview;
  if (!s) {
    if (q.isLoading) return <div className="skeleton" style={{ height: 320 }} />;
    return <p className="wdk-none" role="alert">{q.error?.status === 404 ? "This story is no longer on the desk." : "This story could not be loaded. Please try again shortly."}</p>;
  }
  const H = page ? "h1" : "h2";
  const lead = safeUrl(s.lead.url);
  const reports = q.data?.stories[0]?.reports;
  const timeline = q.data?.stories[0]?.timeline;
  const official = reports?.filter((r) => r.kind !== "media") ?? [];
  return (
    <article className="wdk-read" aria-labelledby={headingId}>
      <div className="wdk-read-top">
        <p className="wdk-read-meta">
          <ImportanceMark s={s} />
          {s.official && <span className="wdk-pill wdk-pill-off">Official release</span>}
          <span>{s.outletsText}</span>
        </p>
        {onClose && <button type="button" className="wdk-x" onClick={onClose} aria-label="Close the story (Esc)">✕</button>}
      </div>

      {s.summary
        ? <p className="wdk-sum">{s.summary.text} <span className="wdk-label">{s.summary.label}</span></p>
        : <p className="wdk-facts">{s.facts} <span className="wdk-label">Facts only</span></p>}

      <H id={headingId} className={page ? "wdk-read-h ui-title ui-title--read" : "wdk-read-h"} lang={s.lead.language}>{s.title}</H>
      <p className="wdk-read-src">
        {[s.lead.outlet, s.lead.kindLabel, `Latest report ${s.lastSeenFull}`, ago(s.lastSeen)].filter(Boolean).map(afterDot).join(" · ")}
      </p>
      {s.lead.translation && <p className="wdk-mt">{s.lead.translation}</p>}
      {lead && <p><a className="btn wdk-go" href={lead} target="_blank" rel="noopener noreferrer nofollow">Read at {s.lead.outlet || "the publisher"}<span className="sr-only"> (opens a new tab)</span></a></p>}

      {(s.entities.length > 0 || s.driver || s.sectors.length > 0) && (
        <ul className="wdk-chips" aria-label="Names, driver and sectors in this story">
          {s.entities.map((e) => <li key={e.id} className="wdk-chip">{e.name}</li>)}
          {s.drivers.slice(0, 3).map((d) => <li key={d.code} className="wdk-chip wdk-chip-drv"><Link to={`/world/drivers/${encodeURIComponent(d.code)}`}>{d.name}</Link></li>)}
          {s.sectors.map((x) => <li key={x.code} className="wdk-chip wdk-chip-sec">{x.name}</li>)}
        </ul>
      )}
      {s.hiddenText && <p className="wdk-held">{s.hiddenText}.</p>}

      {s.market && s.market.kept && (s.market.sectors.length > 0 || s.market.shares.length > 0) && (
        <section className="wdk-reaches" aria-labelledby={`${headingId}-reach`}>
          <h3 id={`${headingId}-reach`}>Reaches in India</h3>
          <Reaches m={s.market} why />
          <p className="wdk-reach-reason"><span className="wdk-label">Why it is on the desk</span> {reasonText(s.market)}.</p>
        </section>
      )}
      {s.market && !s.market.kept && (
        <p className="wdk-reach-reason wdk-reach-out" role="note"><span className="wdk-label">Not on the desk's feed</span> {reasonText(s.market)}.</p>
      )}

      {official.length > 0 && (
        <section className="wdk-off" aria-labelledby={`${headingId}-off`}>
          <h3 id={`${headingId}-off`}>Official release</h3>
          {official.map((r) => (
            <div key={r.id} className="wdk-off-one">
              <p className="wdk-off-h">{r.title}</p>
              <p className="wdk-off-m">{[r.outlet, r.kindLabel, r.when].map(afterDot).join(" · ")}</p>
              {r.detail && r.detail.length > 0 && <ul className="wdk-detail">{r.detail.map((d) => <li key={d}>{d}</li>)}</ul>}
              <p className="wdk-off-note">FinLit keeps each release's headline, time and address; its full text is on {r.outlet}'s own page.{" "}
                {safeUrl(r.url) && <a href={safeUrl(r.url)!} target="_blank" rel="noopener noreferrer nofollow">Read the full release at {r.outlet}<span className="sr-only"> (opens a new tab)</span></a>}</p>
            </div>
          ))}
        </section>
      )}

      {/* Part 10: How this reaches India (components/world/ImpactCard.tsx, passed in as `impact` by pages/WorldDesk.tsx and pages/WorldStory.tsx) */}
      {impact}

      {/* Part 20: the story's pre-answered questions and "Ask your own question", opening FinLit AI about this story */}
      <AskAboutStory id={s.id} title={s.title} />

      <section className="wdk-cov" aria-labelledby={`${headingId}-cov`}>
        <h3 id={`${headingId}-cov`}>Coverage{reports ? ` · ${reports.length} report${reports.length === 1 ? "" : "s"}` : ""}</h3>
        {q.isLoading ? <div className="skeleton" style={{ height: 120 }} />
          : !reports ? <p className="wdk-none" role="alert">The reports could not be loaded. Please try again shortly.</p>
          : <ol className="wdk-reps" aria-label="Reports of this story">{reports.map((r) => <Report key={r.id} r={r} />)}</ol>}
      </section>

      {timeline && timeline.steps.length > 0 && (
        <section className="wdk-tl" aria-labelledby={`${headingId}-tl`}>
          <h3 id={`${headingId}-tl`}>Story timeline</h3>
          <ol className="wdk-tl-list">{timeline.steps.map((t) => (
            <li key={t.reportId} className={t.kind !== "media" ? "wdk-tl-off" : ""}><time dateTime={t.at}>{t.when}</time><span>{t.text}</span></li>))}</ol>
          {timeline.moreText && <p className="wdk-tl-more">{timeline.moreText}.</p>}
        </section>
      )}

      {!page && <p className="wdk-open"><Link to={`/world/story/${s.id}`}>Open the story page</Link></p>}
      <footer className="wdk-read-foot">
        <p>{MEDIA_NOTE}</p>
        {s.summary && <p>{AI_NOTE}</p>}
        <p className="wdk-disc">{withFixed(DISCLAIMER)}</p>
      </footer>
    </article>
  );
}
