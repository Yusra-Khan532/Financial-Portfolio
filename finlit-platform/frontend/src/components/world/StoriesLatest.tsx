// Global Desk Part 4 (task #587, docs/WORLD.md): "Stories in the news", the desk's stories on the sources page: one story per event, grouped by
// FinLit from the official wire and the press (backend finlit/world/cluster.py; data finlit/world/stories_view.py through lib/world.ts). Small on
// purpose, like WireLatest: the real desk is /world (Part 6, task #591), linked below. Shown only while the desk is open to the reader (the world_desk switch; administrators
// always, marked "Administrators only" while the switch is off); the route answers 403 desk_closed to anyone else (Part 6), so nothing is asked for them.
// Each story: the lead headline linked to its publisher (the official release where one anchors the story), the lead's outlet, how many outlets carry
// it and when it was first reported, FinLit's one-line summary with its label where the AI router gave one, otherwise the line of facts, and how many
// tip or brokerage-call headlines in it were held back. "Show the reports" lists each outlet's headline, link and time (never an article's text); a
// headline found through GDELT's machine translation says so. Styles: wd-story-* in styles/world.css.
// Part 10 (task #592): "How this reaches India" under each story opens the story impact card (components/world/ImpactCard.tsx), asked only when
// opened; one card open at a time.
import { useState } from "react";
import { safeUrl } from "../../lib/safe";
import { Link } from "react-router";
import { ImpactCard } from "./ImpactCard";
import { useWorldStatus, useWorldStories, useWorldStory, type Story, type StoryReport } from "../../lib/world";

function Report({ r }: { r: StoryReport }) {
  const href = safeUrl(r.url);
  return (
    <li className="wd-story-rep">
      <p className="wd-story-meta">
        <span className="wd-story-src">{r.outlet}</span>
        <span aria-hidden="true">·</span>
        <time dateTime={r.publishedAt}>{r.when}</time>
        {r.kind === "official" && <span className="wd-story-pill">{r.kindLabel}</span>}
      </p>
      <p className="wd-story-rh">
        {href ? <a href={href} target="_blank" rel="noopener noreferrer" lang={r.language}>{r.title}<span className="sr-only"> (opens the outlet's page)</span></a>
          : <span lang={r.language}>{r.title}</span>}
      </p>
      {r.translation && <p className="wd-story-mt">{r.translation}</p>}
    </li>
  );
}

function Reports({ id }: { id: number }) {
  const q = useWorldStory(id);
  const reports = q.data?.stories[0]?.reports;
  if (q.isLoading) return <div className="skeleton" style={{ height: 80 }} />;
  if (q.isError || !reports) return <p className="wd-none" role="alert">The reports could not be loaded. Please try again shortly.</p>;
  return <ol className="wd-story-reps" aria-label="Reports of this story">{reports.map((r) => <Report key={r.id} r={r} />)}</ol>;
}

function StoryRow({ s, open, onToggle, impact, onImpact }: { s: Story; open: boolean; onToggle: () => void; impact: boolean; onImpact: () => void }) {
  const href = safeUrl(s.lead.url);
  const panel = `wd-story-${s.id}`;
  const card = `wd-story-impact-${s.id}`;
  return (
    <li className="wd-story-item">
      <p className="wd-story-meta">
        <span className="wd-story-src">{s.lead.outlet}</span>
        <span aria-hidden="true">·</span>
        <span>{s.outletsText}</span>
        {s.official && <span className="wd-story-pill">Official release</span>}
      </p>
      <h3 className="wd-story-h">
        {href ? <a href={href} target="_blank" rel="noopener noreferrer" lang={s.lead.language}>{s.title}<span className="sr-only"> (opens the publisher's page)</span></a>
          : s.title}
      </h3>
      {s.lead.translation && <p className="wd-story-mt">{s.lead.translation}</p>}
      {s.summary
        ? <p className="wd-story-sum">{s.summary.text} <span className="wd-story-label">{s.summary.label}</span></p>
        : <p className="wd-story-facts">{s.facts}</p>}
      {s.hiddenText && <p className="wd-story-held">{s.hiddenText}.</p>}
      <div className="wd-story-acts">
        <button type="button" className="wd-story-more" aria-expanded={impact} aria-controls={card} onClick={onImpact}>
          {impact ? "Hide how this reaches India" : "How this reaches India"}
        </button>
        {s.items > 1 && (
          <button type="button" className="wd-story-more" aria-expanded={open} aria-controls={panel} onClick={onToggle}>
            {open ? "Hide the reports" : `Show the ${s.items} reports`}
          </button>
        )}
      </div>
      {impact && <div id={card} className="wd-story-impact"><ImpactCard storyId={s.id} heading={4} /></div>}
      {open && <div id={panel}><Reports id={s.id} /></div>}
    </li>
  );
}

export function StoriesLatest() {
  const st = useWorldStatus();
  const desk = !!st.data?.desk;
  const q = useWorldStories(desk);
  const [open, setOpen] = useState<number | null>(null);
  const [impact, setImpact] = useState<number | null>(null);
  if (!desk) return null;
  const d = q.data;
  return (
    <section className="card wd-story" aria-labelledby="wd-story-h">
      <div className="wd-story-head">
        <h2 id="wd-story-h">Stories in the news</h2>
        {st.data?.adminOnly && <span className="wd-wire-admin">Administrators only</span>}
      </div>
      <p className="wd-story-line">
        One story per event, from the official wire and the press, the most important for India first.
        {d ? ` ${d.totals.mediaItems24h} reports from ${d.totals.outlets24h} outlets in the last day.` : ""}
      </p>
      {q.isLoading ? <div className="skeleton" style={{ height: 200 }} />
        : q.isError ? <p className="wd-none" role="alert">The stories could not be loaded. Please try again shortly.</p>
        : !d?.stories.length ? <p className="wd-none">No stories yet: reports are grouped every ten minutes, and the first stories appear after the next run.</p>
        : <ol className="wd-story-list">{d.stories.map((s) => (
            <StoryRow key={s.id} s={s} open={open === s.id} onToggle={() => setOpen(open === s.id ? null : s.id)}
              impact={impact === s.id} onImpact={() => setImpact(impact === s.id ? null : s.id)} />))}</ol>}
      <p className="wd-story-more"><Link to="/world">Open the Global Desk</Link> to filter every story by region, market, driver and sector.</p>
      {d?.note && <p className="wd-disc">{d.note}</p>}
    </section>
  );
}
