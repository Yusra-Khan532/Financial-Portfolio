// Task #496 (Chinmay Jain, 1 Dec 2026): the company history timeline inside section 01 "Company description" of the company report.
// Structured milestone data the team manages in the Console (lib/milestones.ts, backend finlit/milestones.py), never hard-coded cards and never
// written by a model: a milestone appears only once a person publishes it with at least one source. The cards (year, category, title, the 20 to 35
// word summary, "Explore milestone →") sit above one line with a marker and the year below each; selecting a card opens a large slide-out panel with
// only the report parts that have content, in the task's order, loaded at that moment. On a phone (under 860 px) the timeline runs down the page.
import { useEffect, useRef, useState } from "react";
import { useFocusTrap } from "../lib/focusTrap";
import { dateLine, safeUrl, useMilestone, useMilestones, type MilestoneCard, type MilestoneSection } from "../lib/milestones";
import "../styles/history-496.css";
import { ExtMark } from "../lib/icons";
import { capFirst } from "../lib/dots";

/** "Reliance Industries Limited" -> "Reliance Industries": the heading names the company (the page is FinLit's, not the company's, so not "Our"). */
const shortName = (name: string) => name.replace(/\s+(limited|ltd\.?)$/i, "").trim() || name;

export function HistoryTimeline({ symbol, name }: { symbol: string; name: string }) {
  const q = useMilestones(symbol);
  const [open, setOpen] = useState<number | null>(null);      // the milestone whose report is open
  const [picked, setPicked] = useState<number | null>(null);  // the selected card (stays marked after the panel closes)
  const [all, setAll] = useState(false);                      // "View full history →": every milestone in one list
  const items = q.data?.items ?? [];
  const show = (id: number) => { setAll(false); setPicked(id); setOpen(id); };
  const close = () => { setOpen(null); setAll(false); };
  const co = shortName(name);

  // Task #532 (dev-44c H1): while a company has no milestones (and while they load, or if they fail to), one quiet line in Company description
  // instead of a full card; with milestones, the timeline below.
  if (items.length === 0) return (
    <div className="cht-mini" id="history" aria-busy={q.isLoading || undefined}>
      <span className="cht-mk">Company history</span>
      {q.isLoading ? <span className="cht-mt">Loading the company's history…</span>
        : q.isError ? <span className="cht-mt">It could not be loaded just now. <button type="button" className="cht-retry" onClick={() => q.refetch()}>Try again</button></span>
          : <span className="cht-mt">{EMPTY_LINE}</span>}
    </div>);

  return (
    <div className="card cht" id="history" aria-labelledby="cht-title">
      <div className="cht-head">
        <div>
          {/* dev-44c H2: "Company history", sentence case, one step smaller than the section heading above it; no kicker repeating it */}
          <h3 id="cht-title">Company history</h3>
          <p className="cht-lede">Select any milestone to read the full story.</p>
        </div>
        {items.length > 1 && <button type="button" className="cht-all" onClick={() => { setOpen(null); setAll(true); }}>View full history <span aria-hidden="true">→</span></button>}
      </div>

      {items.length > 0 && (
        <ol className={"cht-track" + (items.length <= 4 ? " fit" : "")} style={{ "--n": items.length } as React.CSSProperties}>
          {items.map((m) => (
            <li key={m.id} className={"cht-item" + (picked === m.id ? " on" : "")}>
              <button type="button" className="cht-card" onClick={() => show(m.id)} aria-haspopup="dialog" aria-current={picked === m.id ? "true" : undefined}
                aria-label={`${m.year}, ${m.category}: ${m.title}. Explore milestone`}>
                <span className="cht-cat">{m.category}</span>
                <span className="cht-t">{m.title}</span>
                <span className="cht-sum">{m.summary}</span>
                <span className="cht-cta">Explore milestone <span aria-hidden="true">→</span></span>
              </button>
              <span className="cht-ptr" aria-hidden="true" />
              <span className="cht-dot" aria-hidden="true" />
              <span className="cht-year">{m.year}</span>
            </li>))}
        </ol>)}

      {items.length > 0 && q.data && <p className="cht-disc">{q.data.disclaimer}</p>}

      {(open != null || all) && (
        <Panel symbol={symbol} co={co} items={items} id={open} all={all} onPick={show} onClose={close} />)}
    </div>);
}

/** dev-44c H1/H2: the line shown while a company has no milestones. Plainer than "…never guessed", saying the same: milestones come only
 *  from named sources. The backend's empty note (finlit/milestones.py EMPTY_NOTE) carries the same words. */
export const EMPTY_LINE = "No milestones yet. They are added only from the company's own reports and other named sources.";

function possessive(co: string) { return /s$/i.test(co) ? `${co}'` : `${co}'s`; }

function Panel({ symbol, co, items, id, all, onPick, onClose }: { symbol: string; co: string; items: MilestoneCard[]; id: number | null; all: boolean;
  onPick: (id: number) => void; onClose: () => void }) {
  const box = useRef<HTMLDivElement>(null);
  const body = useRef<HTMLDivElement>(null);
  const r = useMilestone(symbol, all ? null : id);
  useFocusTrap(box, true);
  useEffect(() => {
    const key = (e: KeyboardEvent) => { if (e.key === "Escape") onClose(); };
    document.addEventListener("keydown", key);
    const was = document.body.style.overflow;
    document.body.style.overflow = "hidden";
    return () => { document.removeEventListener("keydown", key); document.body.style.overflow = was; };
  }, [onClose]);
  useEffect(() => { body.current?.scrollTo?.({ top: 0 }); }, [id, all]);
  const at = id == null ? -1 : items.findIndex((m) => m.id === id);
  const prev = at > 0 ? items[at - 1] : null, next = at >= 0 && at < items.length - 1 ? items[at + 1] : null;
  const card = at >= 0 ? items[at] : null;
  const d = r.data;

  return (
    <div className="cht-veil" onMouseDown={(e) => { if (e.target === e.currentTarget) onClose(); }}>
      <div className="cht-panel" ref={box} role="dialog" aria-modal="true" aria-labelledby="cht-p-title">
        <div className="cht-bar">
          <button type="button" className="cht-back" onClick={onClose}><span aria-hidden="true">←</span> Back to the timeline</button>
          <button type="button" className="cht-x" aria-label="Close" onClick={onClose}>×</button>
        </div>
        <div className="cht-body" ref={body}>
          {all ? (
            <>
              <span className="cht-kicker">Company history</span>
              <h2 id="cht-p-title">{possessive(co)} full history</h2>
              <ol className="cht-list">
                {items.map((m) => (
                  <li key={m.id}><button type="button" onClick={() => onPick(m.id)}>
                    <span className="cht-ly">{m.year}</span>
                    <span><span className="cht-cat">{m.category}</span><b>{m.title}</b><span className="cht-sum">{m.summary}</span></span>
                  </button></li>))}
              </ol>
            </>
          ) : (
            <>
              <span className="cht-kicker">{card?.category ?? d?.category}{(card ?? d) && <> · {capFirst(dateLine((card ?? d)!.date) ?? (card ?? d)!.year)}</>}</span>
              <h2 id="cht-p-title">{card?.title ?? d?.title ?? "Milestone"}</h2>
              {card && <p className="cht-p-sum">{card.summary}</p>}
              {r.isLoading && <div className="cht-wait" aria-busy="true">Loading the full story…</div>}
              {r.isError && <p className="cht-note">{r.error.status === 404 ? "This milestone is no longer published." : "The full story could not be loaded just now."}
                {r.error.status !== 404 && <> <button type="button" className="cht-retry" onClick={() => r.refetch()}>Try again</button></>}</p>}
              {d && d.sections.map((s, i) => <Part key={s.key} s={s} no={i + 1} />)}
              {d && <p className="cht-disc">{d.disclaimer || "History drawn from the sources listed with each milestone; not investment advice."}</p>}
              {(prev || next) && (
                <div className="cht-nav">
                  {prev ? <button type="button" onClick={() => onPick(prev.id)}><span aria-hidden="true">←</span> {prev.year} · {capFirst(prev.title)}</button> : <span />}
                  {next && <button type="button" onClick={() => onPick(next.id)}>{next.year} · {capFirst(next.title)} <span aria-hidden="true">→</span></button>}
                </div>)}
            </>)}
        </div>
      </div>
    </div>);
}

/** One part of the report, numbered in the order shown (only the parts that have content are sent, so the numbers never skip). */
function Part({ s, no }: { s: MilestoneSection; no: number }) {
  return (
    <section className={"cht-part cht-" + s.key}>
      <h3><span className="cht-no">{no}</span>{s.title}</h3>
      {"text" in s && s.text.split(/\n{2,}/).map((t, i) => <p key={i}>{t}</p>)}
      {s.key === "developments" && <ul className="cht-dev">{s.items.map((it, i) => <li key={i}>{it.date && <b>{it.date}</b>}<span>{it.text}</span></li>)}</ul>}
      {s.key === "achievements" && <ul className="cht-ach">{s.items.map((it, i) => <li key={i}>{it}</li>)}</ul>}
      {s.key === "media" && <>
        {s.images.some((im) => safeUrl(im.url)) && <div className="cht-imgs">{s.images.filter((im) => safeUrl(im.url)).map((im, i) => (
          <figure key={i}><img src={safeUrl(im.url)!} alt={im.caption || "Archival image"} loading="lazy" referrerPolicy="no-referrer" />
            {(im.caption || im.credit) && <figcaption>{im.caption}{im.credit && <span> · {capFirst(im.credit)}</span>}</figcaption>}</figure>))}</div>}
        {s.documents.some((dc) => safeUrl(dc.url)) && <ul className="cht-docs">{s.documents.filter((dc) => safeUrl(dc.url)).map((dc, i) => (
          <li key={i}><a href={safeUrl(dc.url)!} target="_blank" rel="noopener noreferrer">{dc.title || hostOf(dc.url)}<ExtMark /></a></li>))}</ul>}
      </>}
      {s.key === "sources" && <ol className="cht-src">{s.items.map((it, i) => {
        const u = safeUrl(it.url), label = it.title || (u ? hostOf(u) : "Source");
        return <li key={i}>{u ? <a href={u} target="_blank" rel="noopener noreferrer">{label}<ExtMark /></a> : <span>{label}</span>}{(it.publisher || it.date) && <span className="cht-src-m"> {[it.publisher, it.date].filter(Boolean).join(", ")}</span>}</li>;
      })}</ol>}
    </section>);
}

function hostOf(u: string) { try { return new URL(u).hostname.replace(/^www\./, ""); } catch { return "Link"; } }
