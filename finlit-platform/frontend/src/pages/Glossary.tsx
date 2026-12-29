// The Glossary as the "FinLit final pages" pack draws it (board 02, 13 Nov 2026): Learn › Glossary, the header panel with three links, the search box
// (Ctrl K), four tiles, the three views (Browse A to Z, FinLit words, New and updated), the topic list on the left, the letters, one letter's terms as
// rows that open (Why it matters, How to use it, the formula and How FinLit measures it), Other letters, the page's questions and the note under it.
// Board 03's change list is in the data: the `change` mark and the rewritten entries. Words: lib/glossaryPack.ts. Styles: styles/glossary-pack.css.
import { useEffect, useMemo, useRef, useState } from "react";
import { Link, useNavigate, useParams, useSearchParams } from "react-router";
import { PageFaqs } from "../components/PageFaqs";
import { Icon } from "../lib/icons";
import type { Term } from "../lib/glossary";
import { loadWhole, termInPart, useWhole } from "../lib/glossaryStore";
import { COUNTS as C, TOPICS } from "virtual:glossary-summary";
import { preloadWhenIdle } from "../lib/idle";
import { usePrefs } from "../lib/prefs";
import { Waiting } from "../components/LoadState";
import { DESC, EDU, FINLIT_WORDS, FOOT, LETTERS, SEARCH_HINT, badge, fmtCount, countLine, firstLetter, letterCounts, pick, tabs, tiles, type Tab } from "../lib/glossaryPack";
import { useDocTitle } from "../lib/title";
import { GlossParts } from "../p1/gloss/GlossParts";
import { EXAMPLE_TERMS, GlossExamples } from "../p1/gloss/GlossExamples";
import { YourBookmarks } from "../components/dashboard/NewsBlocks";
import { PathsStrip, pathOf } from "../learnpaths/paths";
import "../styles/sectors-pack.css";
import "../styles/glossary-pack.css";

const NONE: Term[] = [];   // until the whole Glossary is in (S6, task #666: a term's own page draws from the term's small part, lib/glossaryStore)

/** One term as a row that opens: the name, its topic, New or Updated, and the meaning; open, the other parts. */
function Row({ t, open, onToggle, solo }: { t: Term; open: boolean; onToggle: () => void; solo?: boolean }) {
  // task #542 item 17: no "New" on a row (hundreds of terms are new; the New and updated view lists them); "Updated" stays
  const b = t.change === "new" ? null : badge(t), body = `gp-b-${t.id}`;
  return (
    <li className={"gp-row" + (open ? " open" : "")} id={t.id}>
      {/* task #918: on the term's own page the header has said its name and its meaning, so the row starts with what is new, and it has nothing to fold */}
      {solo ? <p className="gp-solo"><span className="gp-topic">{t.topic}</span>{b && <span className={"gp-badge " + t.change}>{b}</span>}</p> : <button type="button" className="gp-rh" aria-expanded={open} aria-controls={body} onClick={onToggle}>
        <span className="gp-rt"><b>{t.term}</b><span className="gp-topic">{t.topic}</span>{b && <span className={"gp-badge " + t.change}>{b}</span>}</span>
        <span className="gp-rm">{t.meaning}</span>
        <span className="gp-car" aria-hidden="true">▾</span>
      </button>}
      {open && (
        <div className="gp-rb" id={body}>
          <div className="gp-two"><div><span className="gp-k">Why it matters</span><p>{t.why}</p></div><div><span className="gp-k">How to use it</span><p>{t.how}</p></div></div>
          {t.formula && <div className="gp-f"><span className="gp-k">Formula</span><code>{t.formula}</code></div>}
          {t.finlit && <div className="gp-n"><span className="gp-k">How FinLit measures it</span><p>{t.finlit}</p></div>}
          <GlossParts t={t} />{/* task #621 (pack 06): Where to find it on FinLit and Worked example, after How FinLit measures it */}
          {solo && EXAMPLE_TERMS.has(t.id) && <GlossExamples id={t.id} />}{/* task #786: the formula on two listed companies' stored figures, on the term's own page */}
          {!solo && <Link className="gp-own" to={`/glossary/${t.id}`}>Open “{t.term}” on its own page</Link>}
        </div>)}
    </li>
  );
}

/** Task #660 (35-d4): terms a view draws before "Show more": 50 in New and updated (it drew all 874 at once, an 83,448 px page), 25 in a letter
 *  or topic view (so the page opens under 6,000 px tall); a search shows 50 too. */
const PAGE = 50, PAGE_AZ = 25;
/** Task #660 (35-d5): FinLit words drew all 35 entries (3,519 px at 1440, 4,806 px at 375); it shows 12 at a time. */
export const PAGE_FW = 12;

/** Task #660 (35-1): on a term's own page the term is the page's h1 (it was "Glossary", with the term in this h2); the section heading says what follows. */
const ONE_HEAD = "Why it matters and how to use it";   // task #918: the meaning is in the header, right under the name (this said "What it means")

export function GlossaryPage() {
  const { id } = useParams();                                   // /glossary/<term>: one term on its own address (searchable and shareable)
  const whole = useWhole(), TERMS = whole?.TERMS ?? NONE;
  const one = id ? TERMS.find((t) => t.id === id) ?? termInPart(id) : undefined;
  // the whole Glossary: at once where the page lists terms or a bookmark needs its name; on a term's own page once someone is there
  const marked = usePrefs().wordBookmarks.length > 0, want = !whole && (!one || marked);
  useEffect(() => {
    if (whole) return;
    if (want) { void loadWhole().catch(() => {}); return; }
    return preloadWhenIdle(() => import("../lib/glossary"), 0);   // ahead of need: a failure here is silent, the page asks again when it needs it
  }, [whole, want]);
  const inPath = one ? pathOf(one.id) : null;   // task #786: the learning path this term is a step of
  useDocTitle(one ? `${one.term}: meaning and formula` : "Glossary", one ? one.meaning.slice(0, 155) : `FinLit Glossary: ${fmtCount(C.terms)} investing terms in plain words, from A to Z, with formulas and how FinLit measures them.`);
  const nav = useNavigate();
  const [tab, setTab] = useState<Tab>("az"), [q, setQ] = useState(""), [topic, setTopic] = useState(""), [changed, setChanged] = useState(false);
  const counted = useMemo(() => letterCounts(TERMS, LETTERS, { topic, changed }), [TERMS, topic, changed]);
  // task #660 (35-g1): the chosen letter is kept in the address (?l=C), so a reload or a shared link opens on it; the pack opens on A (0–9 holds one term)
  const [params, setParams] = useSearchParams();
  const [letter, setLetter] = useState(() => { const l = (params.get("l") || "").toUpperCase(); return LETTERS.includes(l) ? l : "A"; });
  const pickLetter = (l: string) => { setLetter(l); setParams((p) => { const n = new URLSearchParams(p); if (l === "A") n.delete("l"); else n.set("l", l); return n; }, { replace: true }); };
  const [opened, setOpened] = useState<Set<string> | null>(null);   // null: the first row of the view is open, as in the pack
  // task #660 (35-d4): a view draws PAGE terms, then "Show more"; the New and updated view has its own letter bar ("" = every letter)
  const [pages, setPages] = useState(1), [nuLetter, setNuLetter] = useState("");
  const box = useRef<HTMLInputElement>(null);
  useEffect(() => { if (whole && !counted[letter]) setLetter(firstLetter(counted, LETTERS)); }, [whole, counted, letter]);
  useEffect(() => {   // Ctrl K (or Cmd K) puts the cursor in the search box
    const k = (e: KeyboardEvent) => { if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "k") { e.preventDefault(); box.current?.focus(); } };
    addEventListener("keydown", k); return () => removeEventListener("keydown", k);
  }, []);
  useEffect(() => {   // a deep link #term-id opens that term at its letter
    const h = decodeURIComponent(location.hash.slice(1)), t = TERMS.find((x) => x.id === h);
    if (h === "your-bookmarks") setTimeout(() => document.getElementById(h)?.scrollIntoView?.({ block: "start" }), 60);
    if (t) { setLetter(t.letter); setOpened(new Set([t.id])); setPages(TERMS.length); setTimeout(() => document.getElementById(t.id)?.scrollIntoView?.({ block: "start" }), 60); }
  }, [TERMS]);

  const query = q.trim();
  const list = useMemo(() => {
    if (one) return [one];
    if (query) return !whole ? NONE : whole.search(query, TERMS.filter((t) => (!topic || t.topic === topic) && (tab !== "nu" || !!t.change)));   // in New and updated, the search looks in that list
    if (tab === "fw") return pick(TERMS, { topic: FINLIT_WORDS });
    if (tab === "nu") { const ch = pick(TERMS, { changed: true }).filter((t) => !nuLetter || t.letter === nuLetter); return [...ch.filter((t) => t.change === "new"), ...ch.filter((t) => t.change === "updated")]; }
    return pick(TERMS, { letter, topic, changed });
  }, [whole, TERMS, one, query, tab, topic, letter, changed, nuLetter]);
  const nuCounts = useMemo(() => letterCounts(TERMS, LETTERS, { changed: true }), [TERMS]);
  const size = tab === "az" && !query ? PAGE_AZ : tab === "fw" && !query ? PAGE_FW : PAGE, shown = one ? list : list.slice(0, pages * size);
  const shownOpen = opened ?? new Set(list[0] && !query ? [list[0].id] : []);
  const isOpen = (t: Term) => !!one || shownOpen.has(t.id);
  const toggle = (t: Term) => { const n = new Set(shownOpen); if (n.has(t.id)) n.delete(t.id); else n.add(t.id); setOpened(n); };
  const fresh = () => { setOpened(null); setPages(1); };
  const heading = one ? one.term : query ? `Results for “${query}”${tab === "nu" ? " in New and updated" : ""}` : tab === "fw" ? FINLIT_WORDS : tab === "nu" ? `New and updated${nuLetter ? `: ${nuLetter}` : ""}` : letter;
  const sub = !whole ? "" : query ? `${list.length} term${list.length === 1 ? "" : "s"} match` : countLine(list.length);

  // task #918: a term's own page answers what the visitor searched for on the first screen: the meaning under the name, then the term itself. The
  // glossary's counts are the glossary's page only; its views and topics come after the term (on a computer the topics keep their column on the left)
  const views = (
      <div className="gp-tabs" role="group" aria-label="Views">
        {tabs(C).map((t) => <button key={t.id} type="button" className="gp-tab" aria-pressed={!one && !query && tab === t.id} onClick={() => { setTab(t.id); setQ(""); setNuLetter(""); fresh(); if (one) nav("/glossary"); }}><b>{t.title}</b><small>{t.sub}</small></button>)}
      </div>
  );
  const side = (
        <aside className="gp-side" aria-label="Topics">
          <p className="gp-k">Topic</p>
          <label className="gp-topsel"><span className="sr-only">Topic</span><select value={topic} onChange={(e) => { setTopic(e.target.value); setTab("az"); fresh(); if (one) nav("/glossary"); }}>
            <option value="">All topics ({fmtCount(C.terms)})</option>{TOPICS.map(({ name: tp, count }) => <option key={tp} value={tp}>{tp} ({count})</option>)}</select></label>
          <ul>
            <li><button type="button" aria-pressed={!topic} onClick={() => { setTopic(""); setTab("az"); fresh(); if (one) nav("/glossary"); }}><span>All topics</span><b>{fmtCount(C.terms)}</b></button></li>
            {TOPICS.map(({ name: tp, count }) => <li key={tp}><button type="button" aria-pressed={topic === tp} onClick={() => { setTopic(tp); setTab("az"); fresh(); if (one) nav("/glossary"); }}><span>{tp}</span><b>{count}</b></button></li>)}
          </ul>
          {/* task #748: "Your bookmark" (task #315) moved here from the dashboard's old Learn section, which the 16 Dec pack removed; the Word of the Day link opens it */}
          <div id="your-bookmarks" className="gp-bms"><YourBookmarks terms={TERMS} /></div>
        </aside>
  );
  const main = (
        <section className="gp-main" aria-labelledby="gp-h">
          {one ? <p className="gp-back"><Link to="/glossary">All {fmtCount(C.terms)} glossary terms</Link>{inPath && <span className="lpath-in"> · Learning path: <Link to={`/learn/paths/${inPath.path.slug}`}>{inPath.path.title}</Link>, step {inPath.step} of {inPath.of}</span>}</p> : tab === "az" && !query && (<>
            <div className="gp-letters" role="group" aria-label="Letters">{LETTERS.map((l) => <button key={l} type="button" aria-pressed={letter === l} disabled={!counted[l]} onClick={() => { pickLetter(l); fresh(); }}>{l}</button>)}</div>
            <div className="gp-chips" role="group" aria-label="Show">
              <button type="button" className="gp-chip" aria-pressed={!changed} onClick={() => { setChanged(false); fresh(); }}>All terms</button>
              <button type="button" className="gp-chip" aria-pressed={changed} onClick={() => { setChanged(true); fresh(); }}>New and updated</button>
            </div></>)}
          {!one && tab === "nu" && !query && (
            <div className="gp-letters" role="group" aria-label="Jump to a letter in New and updated">
              <button type="button" aria-pressed={!nuLetter} onClick={() => { setNuLetter(""); fresh(); }}>All</button>
              {LETTERS.map((l) => <button key={l} type="button" aria-pressed={nuLetter === l} disabled={!nuCounts[l]} onClick={() => { setNuLetter(l); fresh(); }}>{l}</button>)}
            </div>)}
          <div className="gp-lh"><h2 id="gp-h">{one ? ONE_HEAD : heading}</h2>{!one && <span>{sub}</span>}</div>
          {list.length ? <ul className="gp-list">{shown.map((t) => <Row key={t.id} t={t} open={isOpen(t)} onToggle={() => toggle(t)} solo={!!one} />)}</ul>
            : !whole ? <Waiting className="gp-empty" role="status">Loading the terms…</Waiting>
            : <p className="gp-empty">No matching terms. Try a different word, or choose All topics.</p>}
          {shown.length < list.length && (
            <p className="gp-more"><span>Showing {fmtCount(shown.length)} of {fmtCount(list.length)}</span>
              <button type="button" className="gp-chip" onClick={() => setPages((n) => n + 1)}>Show {fmtCount(Math.min(size, list.length - shown.length))} more</button></p>)}
          {!one && tab === "az" && !query && (
            <div className="gp-other"><p className="gp-k">Other letters</p>
              <div>{LETTERS.filter((l) => l !== letter && counted[l]).map((l) => <button key={l} type="button" onClick={() => { pickLetter(l); fresh(); document.getElementById("gp-h")?.scrollIntoView?.({ block: "start", behavior: "smooth" }); }}><b>{l}</b> {counted[l]}</button>)}</div>
            </div>)}
        </section>
  );

  return (
    <div className={"wrap gp sp" + (one ? " gp-one" : "")}>
      <nav className="gp-crumb" aria-label="Breadcrumb"><span>Learn</span><span aria-hidden="true">›</span><span aria-current="page">Glossary</span></nav>
      <header className="gp-head card" aria-labelledby="gp-title">
        <div className="gp-head-top">
          <div><p className="gp-eyebrow">{one ? "Learn · Glossary" : "Learn"}</p><h1 id="gp-title" className="ui-title ui-title--read">{one ? one.term : "Glossary"}</h1><p className="gp-desc">{one ? one.meaning : DESC(C.terms)}</p></div>
          <nav className="gp-links" aria-label="Related pages"><Link to="/blog">Insights &amp; blog →</Link><Link to="/faq">FAQs →</Link><Link to="/learn/paths">Learning paths →</Link><Link to="/stocks/RELIANCE">Company report →</Link></nav>
        </div>
        <label className="gp-search"><Icon name="search" /><input ref={box} type="search" value={q} onChange={(e) => { setQ(e.target.value); fresh(); if (one) nav("/glossary"); }} placeholder={SEARCH_HINT(C.terms)} aria-label="Search the glossary" /><kbd>Ctrl K</kbd></label>
        {!one && <div className="gp-tiles">{tiles(C).map((x) => <div key={x.k} className="gp-tile"><span>{x.k}</span><b>{fmtCount(x.v)}</b><small>{x.s}</small></div>)}</div>}
        <p className="gp-edu">{EDU}</p>
      </header>

      {!one && views}

      <div className="gp-cols">
        {one ? <>{main}{side}</> : <>{side}{main}</>}
      </div>

      {one && views}
      {!one && <PathsStrip />}{/* task #786: the five learning paths, linked from /glossary */}
      <PageFaqs inline />
      <p className="gp-foot">{FOOT}</p>
    </div>
  );
}
