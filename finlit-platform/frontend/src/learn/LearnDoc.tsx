// Task #640: one FinLit Learn doc (spec 6): /learn/sectors/<sector>[/<industry>[/<sub-industry>]], /learn/sectors/map/<macro>, /learn/economy/<slug>.
// The server sends what this member's plan opens (locked sections arrive as stubs); this page lays it out: breadcrumb, eyebrow and title, the Quick
// view / Full report switch, the meta line (as of, reading time, Answers only, Follow, Ask FinLit AI), the access legend, the section bar (Jump to a
// section on phones), the sections, the grouped locked card, FinLit AI's box, related docs and the disclaimer once. Styles: styles/learn640.css (lk-).
import { useEffect, useMemo, useRef, useState } from "react";
import { Link, Navigate, useLocation, useNavigate } from "react-router";
import { useQueryClient } from "@tanstack/react-query";
import { useDocTitle } from "../lib/title";
import { Icon } from "../lib/icons";
import { useKeptText } from "../components/KeptText";
import { LiveBlock } from "./LiveBlock";
import { PeerFilters } from "./PeerFilters";
import { FigureSources, useFigureNumbers } from "./FigureSources";
import { ReportCharts } from "./ReportCharts";
import { SinceLine } from "./TellMe";
import { HighlightsBox } from "./Highlights";
import { WhatChanged } from "./WhatChanged";
import { OfficialData } from "./OfficialData";
import { TradeNotices } from "./TradeNotices";
import { HUB, PLAN_NAME, askAi, cleanHtml, follow, isGone, runs, sortTable, useLearnDoc, type DocPayload, type DocSection } from "./learnApi";
import "../styles/learn640.css";
import { LevelSwitch, SectionWords, useReaderLevel } from "../components/ReaderWords";
import type { ReaderLevel } from "../lib/readerLevel";
import { SelfCheck, TableExplainers, TermsPanel } from "./Analyst";   // task #795 (D12): from reader to analyst
import { termsOf, type Term } from "./analyst";

// Rework point 2: a held section (a pre-publish check failed) never reaches a member; an administrator receives it in full, tagged "Held".
export const HELD_TAG = "Held";
const Held = () => <span className="lk-acc lk-held" title="Held by a pre-publish check: only administrators see this">{HELD_TAG}</span>;
const WRITING = "This section is being written. It appears here once it has been written and checked; nothing is shown in its place until then.";
// The Full report's "Read as" row (spec 4, T1-D): a reader folds the sections the doc does not tag for them (doc_section.lenses).
export const LENSES: [string, string][] = [["all", "Everyone"], ["long", "Long-term investor"], ["active", "Active investor"], ["analyst", "Research analyst"], ["fund", "Fund manager"], ["new", "New to the industry"]];
export const folds = (s: DocSection, lens: string) => lens !== "all" && !s.locked && (s.lenses?.length ?? 0) > 0 && !s.lenses!.includes(lens);

function Access({ s }: { s: DocSection }) {
  return s.access === "free" ? <span className="lk-acc lk-acc-free">Free</span> : <span className="lk-acc lk-acc-gold">Gold</span>;
}

function Body({ s, doc, terms = [] }: { s: DocSection; doc: DocPayload; terms?: Term[] }) {
  const box = useRef<HTMLDivElement>(null);
  const whole = useRef<HTMLDivElement>(null);           // task #795: the section's text and blocks, for "Explain this table" on every table
  const html = useMemo(() => cleanHtml(s.body_html), [s.body_html]);
  useFigureNumbers(box, html, `src-${s.key}`);          // task #890 (A14, step c): each sourced figure numbered, its source listed below
  useEffect(() => {          // the doc tables' sort buttons (kd-sort): sort in place, a second press reverses
    const el = box.current;
    if (!el) return;
    const on = (e: MouseEvent) => {
      const b = (e.target as HTMLElement).closest<HTMLButtonElement>("button.kd-sort");
      const th = b?.closest("th"), table = b?.closest("table");
      if (!b || !th || !table) return;
      const col = Array.from(th.parentElement!.children).indexOf(th);
      const dir = th.getAttribute("aria-sort") === "descending" ? 1 : -1;
      table.querySelectorAll("th[aria-sort]").forEach((x) => x.removeAttribute("aria-sort"));
      th.setAttribute("aria-sort", dir === 1 ? "ascending" : "descending");
      sortTable(table as HTMLTableElement, col, dir);
    };
    el.addEventListener("click", on);
    return () => el.removeEventListener("click", on);
  }, [html]);
  if (s.locked) return <p className="lk-opens"><Icon name="lock" size={16} /> Opens on {s.opens_on || "Gold"}. <Link to="/plans">See plans</Link></p>;   // Gold and up: one locked section in its own place
  if (s.writing) return <p className="lk-note lk-writing">{WRITING}</p>;
  const peer = doc.view === "full" && s.key === "peer" ? (doc.doc_id.includes("--banks") ? "banks" : /aerospace|construction|electrical|industrial-manufacturing|transport-infrastructure/.test(doc.doc_id) ? "order" : null) : null;
  return (
    <div className="lk-body" ref={whole}>
      <TableExplainers box={whole} html={html + (s.blocks || []).map((b) => b.html || "").join("")} terms={terms} docTitle={doc.title} aiOn={!!doc.ai_on} />
      {peer && html && <PeerFilters kind={peer} box={box} />}
      {s.kind ? <LiveBlock kind={s.kind} data={s.data} level={doc.level} /> : null}
      <ReportCharts charts={s.charts} notes={s.chart_notes} />
      {html && <div ref={box} className="lk-html" dangerouslySetInnerHTML={{ __html: html }} />}
      <FigureSources html={html} id={`src-${s.key}`} />
      {(s.blocks || []).map((b) => (
        <div key={b.id} className={"lk-blk" + (b.locked ? " is-locked" : "")}>
          {b.held ? <><div className="lk-bh"><b>{b.title}</b><Held /></div><div dangerouslySetInnerHTML={{ __html: cleanHtml(b.html) }} /></>
            : b.locked ? <><div className="lk-bh"><b>{b.title}</b><span className="lk-acc lk-acc-plat">Platinum</span></div><p className="lk-opens">Opens on {b.opens_on || "Platinum"}</p></>
              : <div dangerouslySetInnerHTML={{ __html: cleanHtml(b.html) }} />}
        </div>))}
    </div>
  );
}

function Section({ s, n, doc, skim, open, fold, unfold, level = "standard", terms }: { s: DocSection; n: number; doc: DocPayload; skim: boolean; open: (key: string) => void; fold?: string; unfold?: () => void; level?: ReaderLevel; terms?: Term[] }) {
  // task #819 (D8): at the simple level a section shows its one-line answer and its words, the full text one tap away
  const [full, setFull] = useState(false);
  // only a section with written text folds; a locked, unwritten or live-data section shows as it always does
  const short = level === "simple" && !full && !fold && !s.locked && !s.writing && !s.kind && !!s.body_html;
  return (
    <section id={s.key} className={"lk-sec" + (skim ? " is-skim" : "") + (fold ? " is-fold" : "")} aria-labelledby={`lk-h-${s.key}`}>
      <header className="lk-sh">
        <span className="lk-no">{s.no} of {n}{fold && !skim ? ` · folded for ${fold}` : ""}</span>
        <h2 id={`lk-h-${s.key}`}>{skim ? <button type="button" className="lk-open" onClick={() => open(s.key)}>{s.title}</button> : s.title}</h2>
        <Access s={s} />
        {s.held && <Held />}
        {s.ask && doc.ai_on && !skim && <button type="button" className="lk-ask" onClick={() => askAi(`Explain '${s.title}' in plain words`)} title={`Ask FinLit AI about "${s.title}"`}><Icon name="sparkle" size={16} />Ask</button>}
      </header>
      {s.lead && (skim ? <button type="button" className="lk-lead lk-open" onClick={() => open(s.key)}>{plainText(s.lead)}</button>
        : <p className="lk-lead" dangerouslySetInnerHTML={{ __html: cleanHtml(s.lead) }} />)}
      {!skim && !fold && !s.locked && <SectionWords lead={s.lead ?? ""} html={s.body_html ?? ""} level={level} />}
      {!skim && (fold ? <button type="button" className="lk-btn lk-btn-2 lk-unf" onClick={unfold}><Icon name="chevronDown" size={16} />Show this section</button>
        : short ? <p className="rw-more"><button type="button" className="lk-btn lk-btn-2" onClick={() => setFull(true)}><Icon name="chevronDown" size={16} />Read the full section</button></p>
        : <Body s={s} doc={doc} terms={terms} />)}
    </section>
  );
}

function LockGroup({ items, n, signedIn, skim }: { items: DocSection[]; n: number; signedIn: boolean; skim: boolean }) {
  const plan = items.find((s) => s.opens_on)?.opens_on || "Gold";
  return (
    <section className="lk-lockgrp" aria-label={`${items.length} locked sections`}>
      <h2>{items.length === 1 ? "1 more section, with the numbers behind it" : `${items.length} more sections, with the numbers behind each one`}</h2>
      {!skim && <p className="lk-sm">These open on {plan} and up. The title and one-line answer of each are here for every plan.</p>}
      <ol className="lk-lockl">{items.map((s) => (
        <li key={s.key} id={s.key}><span className="lk-no">{s.no} of {n}</span><b>{s.title}</b><Icon name="lock" size={16} />{s.lead && <p>{plainText(s.lead)}</p>}</li>))}</ol>
      {!skim && <p className="lk-acts">{!signedIn && <Link className="lk-btn" to="/login">Sign in</Link>}<Link className="lk-btn lk-btn-2" to="/plans">See plans</Link></p>}
    </section>
  );
}

export function DocView({ doc }: { doc: DocPayload }) {
  const nav = useNavigate();
  const qc = useQueryClient();
  const [skim, setSkim] = useState(false);
  const [level, setLevel] = useReaderLevel();
  const [lens, setLens] = useState("all");
  const [unf, setUnf] = useState<Record<string, true>>({});
  const lensed = doc.view === "full" && doc.sections.some((s) => (s.lenses?.length ?? 0) > 0);
  const reader = LENSES.find((l) => l[0] === lens)?.[1] ?? "";
  const folded = (s: DocSection) => lensed && !unf[s.key] && folds(s, lens);
  const mine = doc.sections.filter((s) => !s.locked && !folds(s, lens));
  const [following, setFollowing] = useState(doc.following);
  const [busy, setBusy] = useState(false);
  useEffect(() => setFollowing(doc.following), [doc.following]);
  const n = doc.sections.length;
  const group = doc.plan === "out" || doc.plan === "free";
  const parts = runs(doc.sections, group);
  const open = (key: string) => { setSkim(false); window.setTimeout(() => document.getElementById(key)?.scrollIntoView({ block: "start" }), 30); };
  const jump = (key: string) => { setUnf((u) => ({ ...u, [key]: true })); const el = document.getElementById(key); if (el) { el.scrollIntoView({ block: "start" }); history.replaceState(null, "", `#${key}`); } };
  const toggleFollow = async () => {
    if (!doc.signed_in) { nav("/login"); return; }
    setBusy(true);
    try { const r = await follow(doc.doc_id, !following); setFollowing(r.following); void qc.invalidateQueries({ queryKey: ["learn", "hub"] }); } catch { /* the button keeps its state */ } finally { setBusy(false); }
  };
  const below = doc.plan === "out" || doc.plan === "free";
  const terms = useMemo(() => termsOf(doc), [doc]);     // task #795 (D12): the doc's own terms
  return (
    <article className="wrap lk lk-doc">
      <nav className="lk-crumb" aria-label="Breadcrumb"><ol>{doc.breadcrumb.map((c, i) => <li key={i}>{c.to ? <Link to={c.to}>{c.name}</Link> : <span>{c.name}</span>}</li>)}<li aria-current="page">{doc.title}</li></ol></nav>
      <p className="lk-eb">{doc.eb}</p>
      <h1 className="lk-title ui-title ui-title--read">{doc.title}</h1>
      {doc.sub && <p className="lk-subt">{doc.sub}</p>}
      {doc.has_full && (
        <div className="lk-dtype" role="group" aria-label="View">
          <Link to={doc.to} aria-pressed={doc.view === "quick"} className="lk-seg" replace>Quick view</Link>
          <Link to={`${doc.to}?view=full`} aria-pressed={doc.view === "full"} className="lk-seg" replace>Full report{below && <span className="lk-acc lk-acc-gold">Gold</span>}</Link>
        </div>)}
      <div className="lk-meta">
        {/* task #723: an economy, index or tool-guide doc names its own release, date and source (the pack's meta line); a sector-family doc shows the
            nightly data date */}
        {doc.meta ? <span className="lk-pmeta" dangerouslySetInnerHTML={{ __html: cleanHtml(doc.meta) }} /> : doc.as_of && <span>Data as of {new Intl.DateTimeFormat("en-IN", { day: "numeric", month: "short", year: "numeric", timeZone: "UTC" }).format(Date.parse(doc.as_of + "T00:00:00Z"))}</span>}
        {doc.refresh && !doc.meta && <span>Updated: {doc.refresh}</span>}
        <span>{doc.reading.minutes} min read · {doc.reading.sections} sections</span>
        <span className="lk-acts">
          <button type="button" className="lk-btn lk-btn-2" aria-pressed={skim} onClick={() => setSkim((x) => !x)} title="Show only the one-line answer that opens each section">Answers only · {doc.reading.answers_minutes} min</button>
          <button type="button" className="lk-btn lk-btn-2" aria-pressed={following} disabled={busy} onClick={toggleFollow} title="Tell me when this doc changes (one bell item a night)"><Icon name="bell" size={16} />{following ? "Following" : "Follow"}</button>
          {doc.ai_on ? <button type="button" className="lk-btn" onClick={() => askAi()}><Icon name="sparkle" size={16} />Ask FinLit AI</button>
            : <Link className="lk-btn lk-btn-2" to="/plans" title="FinLit AI comes with paid plans">FinLit AI comes with paid plans</Link>}
        </span>
      </div>
      <HighlightsBox box={doc.highlights} />
      <LevelSwitch level={level} onChange={setLevel} />
      <SinceLine since={doc.since} jump={jump} />
      <WhatChanged changed={doc.changed} jump={jump} />
      <TermsPanel terms={terms} />
      <p className="lk-legend"><span className="lk-acc lk-acc-free">Free</span> for everyone <span className="lk-acc lk-acc-gold">Gold</span> detail on Gold and up
        <span className="lk-acc lk-acc-plat">Platinum</span> Sector Pulse and Rotation detail <span className="lk-viewas">Viewing as: <b>{PLAN_NAME[doc.plan]}</b></span></p>
      {lensed && <div className="lk-lens" role="group" aria-label="Read as"><span>Read as</span>
        {LENSES.map(([k, name]) => <button key={k} type="button" className="lk-chip" aria-pressed={lens === k} onClick={() => { setLens(k); setUnf({}); }}>{name}</button>)}
        {lens !== "all" && <p className="lk-sm">{reader}: {mine.length} sections open, the other {doc.sections.filter((s) => folds(s, lens)).length} folded. Each folded one keeps its title and one-line answer.</p>}</div>}
      <nav className="lk-bar" aria-label="Sections"><div className="lk-bar-in">{doc.sections.map((s) => (
        <button key={s.key} type="button" onClick={() => jump(s.key)}>{s.no} {s.short || s.title}{s.locked && <Icon name="lock" size={16} />}{s.held && <Held />}</button>))}</div></nav>
      <label className="lk-jump"><span>Jump to a section</span>
        <select value="" onChange={(e) => e.target.value && jump(e.target.value)}><option value="">Choose…</option>{doc.sections.map((s) => <option key={s.key} value={s.key}>{s.no}. {s.title}{s.locked ? " (locked)" : ""}{s.held ? ` (${HELD_TAG})` : ""}</option>)}</select></label>
      <div className={"lk-secs" + (skim ? " is-skim" : "")}>
        {parts.map((p, i) => (p.locked ? <LockGroup key={"g" + i} items={p.items} n={n} signedIn={doc.signed_in} skim={skim} /> : <Section key={p.s.key} s={p.s} n={n} doc={doc} skim={skim} open={open} level={level}
          fold={folded(p.s) ? reader.toLowerCase() : undefined} unfold={() => setUnf((u) => ({ ...u, [p.s.key]: true }))} terms={terms} />))}
      </div>
      {!skim && <SelfCheck doc={doc} terms={terms} />}
      <OfficialData docId={doc.doc_id} />
      <TradeNotices docId={doc.doc_id} />
      <aside className="lk-askbox" aria-label="Ask FinLit AI">
        <h2>Ask FinLit AI about {doc.title}</h2>
        {doc.ai_on ? <ul>{doc.questions.map((q) => <li key={q}><button type="button" className="lk-chip" onClick={() => askAi(q)}>{q}</button></li>)}</ul>
          : <p className="lk-sm">FinLit AI comes with paid plans: Combined, Gold and Platinum. <Link to="/plans">See plans</Link></p>}
      </aside>
      {doc.related.length > 0 && <aside className="lk-related" aria-label="Related docs"><h2>Related docs</h2>
        <ul>{doc.related.map((r) => <li key={r.doc_id}><Link to={r.to}>{r.name}</Link><small>{r.why}</small></li>)}</ul></aside>}
    </article>
  );
}

/** A lead's words where it is shown as text (the page description, the skim view, a locked section's line): the browser's own parser reads the
 *  markup (nothing runs: a parsed document is inert), and only its text is kept. A deep report's leads carry live-figure marks (task #764,
 *  `<span class="lv" title=...>`), which must never show as raw markup. */
export function plainText(html: string | undefined): string | undefined {
  if (!html) return html;
  return (new DOMParser().parseFromString(html, "text/html").body.textContent ?? "").replace(/\s+/g, " ").trim();
}

export function LearnDocPage() {
  const loc = useLocation();
  const path = loc.pathname.replace(/\/+$/, "");
  const view = new URLSearchParams(loc.search).get("view") === "full" ? "full" : "quick";
  const q = useLearnDoc(path, view);
  const d = q.data;
  const doc = d && "sections" in d ? d : null;
  const kept = useKeptText(q, "this topic");   // task #922: the server's own text until the data is in
  useDocTitle(doc ? `${doc.title}: ${doc.eb ?? "FinLit Learn"}` : kept.title ?? "FinLit Learn", plainText(doc?.sections.find((s) => !s.locked && s.lead)?.lead));
  useEffect(() => {          // a link to a section (#key) opens there once the doc is drawn
    if (!doc || !loc.hash) return;
    const t = window.setTimeout(() => document.getElementById(decodeURIComponent(loc.hash.slice(1)))?.scrollIntoView({ block: "start" }), 60);
    return () => window.clearTimeout(t);
  }, [doc, loc.hash]);
  if (d && "redirect" in d) return <Navigate to={d.redirect + loc.search + loc.hash} replace />;
  if (kept.view) return kept.view;
  if (q.isLoading) return <div className="wrap lk lk-doc ll-route" aria-busy="true"><div className="skeleton lk-skel" /></div>;
  if (isGone(q.error)) return (
    <div className="wrap lk lk-doc"><h1 className="lk-title ui-title ui-title--read">There is no doc at this address yet</h1>
      <p>FinLit Learn is publishing its docs in phases. <Link to={HUB}>Open the Learn hub</Link> to see the docs that are out now.</p></div>);
  if (!doc) return <div className="wrap lk lk-doc"><p className="lk-note">This doc could not be loaded. Please try again shortly.</p></div>;
  return <DocView doc={doc} />;
}
