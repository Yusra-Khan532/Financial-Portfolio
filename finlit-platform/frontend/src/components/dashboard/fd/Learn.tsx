// Task #616 (pack 13): 13 Learn (half) and 14 Shortcuts. Learn: the term of the day from the glossary (the header's Word of the Day: India calendar day,
// no repeat within a cycle), its meaning, its formula, where to find it on FinLit, the next thing to learn for the persona, "Explain the numbers on every
// card", and the member's bookmarked words (task #315). Shortcuts, off by default: six tiles, each also in the top menu. Describes; never advice.
import { Suspense, lazy, useEffect, useRef, useState, useSyncExternalStore, type ReactNode } from "react";
import { Link } from "react-router";
import { Icon } from "../../../lib/icons";
import type { Term } from "../../../lib/glossary";
import { visits } from "../../../lib/recentVisits";
import { lastCompany } from "../../../p1/gloss/GlossParts";
import { YourBookmarks } from "../NewsBlocks";
import { capFirst, nextFor, tiles } from "../../../lib/fdLearn";
import { Waiting, RetryButton } from "../../LoadState";   // task #660 (SW-28): a wait says when it is slow; a failure offers Retry

const FormulaBox = lazy(() => import("../../WordOfDayPanel").then((m) => ({ default: m.FormulaBox })));   // the Word of the Day panel's own formula layout

export type Gloss = { term: Term | null; terms: readonly Term[]; failed: boolean };
/** Today's term and the glossary (loaded only while Learn or Shortcuts is on: it is 300 KB). */
export function useGlossary(on: boolean): Gloss {
  const [g, setG] = useState<typeof import("../../../lib/glossary") | null>(null), [failed, setFailed] = useState(false);
  useEffect(() => { if (on && !g) import("../../../lib/glossary").then(setG, () => setFailed(true)); }, [on, g]);
  return { term: g?.termOfTheDay() ?? null, terms: g?.TERMS ?? [], failed };
}
export const learnNote = (t: Term | null) => (t ? `Term of the day · ${capFirst(t.topic)}` : "Term of the day");

/** The header's ⋯ menu. */
export function MenuTools({ label, menu }: { label: string; menu: ReactNode }) {
  const [open, setOpen] = useState(false), box = useRef<HTMLDivElement>(null);
  useEffect(() => { if (!open) return; const f = (e: MouseEvent) => { if (!box.current?.contains(e.target as Node)) setOpen(false); }; const k = (e: KeyboardEvent) => { if (e.key === "Escape") setOpen(false); };
    document.addEventListener("mousedown", f); document.addEventListener("keydown", k); return () => { document.removeEventListener("mousedown", f); document.removeEventListener("keydown", k); }; }, [open]);
  return (
    <div className="fd-m-tools fd-w-tools">
      <div className="fd-m-more" ref={box}>
        <button type="button" className="fd-ib" aria-label={`More for ${label}`} aria-haspopup="menu" aria-expanded={open} onClick={() => setOpen(!open)}><Icon name="more" size={16} /></button>
        {open && <div className="fd-menu fd-m-menu" role="menu" onClick={() => setOpen(false)}>{menu}</div>}
      </div>
    </div>
  );
}

const snap = () => JSON.stringify(lastCompany());
/** Where to find it on FinLit: the term's own places (a company report opens the company the reader opened last); a term with none says so. */
function Where({ t }: { t: Term }) {
  const co = JSON.parse(useSyncExternalStore(visits.subscribe, snap, snap)) as { symbol: string; name: string };
  if (!t.where?.length) return <p className="fd-fp fd-lr-w"><span className="fd-wsh">Where to find it</span>{t.finlit ? <>How FinLit measures it: {t.finlit}</> : "It has no page of its own on FinLit; its glossary card explains it in full."}</p>;
  return (
    <div className="fd-lr-w"><span className="fd-wsh">Where to find it</span>
      <ul className="fd-lr-wl">{t.where.map((w) => { const report = w.href.includes("{company}");
        return <li key={w.label + w.href}><b>{w.label}:</b> {w.code ? <>type <code className="fd-lr-code">{w.code}</code> to {w.text.replace(/^type it to /, "")}</> : w.text} <Link to={w.href.replace("{company}", encodeURIComponent(co.symbol))}>{report ? `Open ${co.name}` : "Open"} →</Link></li>; })}</ul>
    </div>
  );
}

/** The Learn card's body. */
export function LearnBody({ g, person, explain, onExplain }: { g: Gloss; person: string; explain: boolean; onExplain: (v: boolean) => void }) {
  const t = g.term, nx = nextFor(person);
  if (g.failed) return <><p className="fd-wnone">The glossary could not be loaded. <RetryButton /></p><div className="fd-ft"><Link to="/glossary">Open the glossary →</Link></div></>;
  if (!t) return <Waiting className="fd-wnone">Loading today's term…</Waiting>;
  return (
    <div className="fd-lr">
      <h3 className="fd-lr-t"><Link to={`/glossary/${encodeURIComponent(t.id)}`} title="Open this term in the glossary">{t.term}</Link></h3>
      <p className="fd-fp">{t.meaning}</p>
      {t.formula && <div className="fd-lr-f"><span className="fd-wsh">Formula</span><Suspense fallback={<code className="fd-lr-fc">{t.formula}</code>}><FormulaBox formula={t.formula} /></Suspense></div>}
      <Where t={t} />
      <div className="fd-lr-nx"><span className="fd-wsh">Next to learn</span><Link to={nx.href}>{nx.label} →</Link></div>
      <div className="fd-lr-ex"><span id="fd-lr-exl">Explain the numbers on every card</span>
        <button type="button" className="fd-sw" role="switch" aria-checked={explain} aria-labelledby="fd-lr-exl" onClick={() => onExplain(!explain)} /></div>
      <YourBookmarks terms={g.terms} />
      <div className="fd-ft"><Link to="/glossary">Open the glossary →</Link></div>
    </div>
  );
}

/** Shortcuts: six tiles, each also in the top menu. */
export function ShortcutsBody({ alerts, companies, terms }: { alerts: number | null; companies: number | null; terms: number | null }) {
  return (
    <>
      <div className="fd-sk">{tiles({ alerts, companies, terms }).map((x) => (
        <Link key={x.href} to={x.href} className="fd-sk-t"><span className="fd-sk-i" aria-hidden="true"><Icon name={x.icon} size={16} /></span><span className="fd-sk-n"><b>{x.name}</b><small>{x.line}</small></span></Link>))}</div>
      <p className="fd-wfine">Every shortcut is also in the top menu.</p>
    </>
  );
}
