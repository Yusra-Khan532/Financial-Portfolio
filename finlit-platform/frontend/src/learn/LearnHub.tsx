// Task #640: the Learn hub, /learn (spec 7 and 7a). Hero (search, Try chips, the four families), the in-page nav, Today (For you, What changed,
// Coming up), The economy now (8 tiles, the 41 economy docs by the question they answer), Industries (Map, Moving now on Platinum, A to Z, with the
// Sector Pulse dot on every plan), Indices and tools (task #723: the 7 index docs and the 45 tool guides by area, each opening its doc), and one Ask row. Filters run in the browser over what this plan already received and last for
// the visit only. Styles: styles/learn640.css (lk-, kh-).
import { TellMeWhen } from "./TellMe";
import { useEffect, useId, useMemo, useRef, useState, type ReactNode } from "react";
import { Link, useLocation, useNavigate } from "react-router";
import { useDocTitle } from "../lib/title";
import { useUntilFound } from "../lib/untilFound";
import { Icon } from "../lib/icons";
import { CalendarItem, EconTiles, StateDot } from "./LiveBlock";
import { ECON_FILTERS, STATE_CHIPS, askAi, cleanHtml, day, useLearnHub, useLearnSearch, type ChangeRow, type Hub, type HubIndustry, type SearchResult } from "./learnApi";
import { useMedia } from "../components/header/shared";
import "../styles/learn640.css";

const BLOCKS = [["today", "Today"], ["economy", "Economy"], ["industries", "Industries"], ["indices", "Indices and tools"], ["ask-docs", "Ask FinLit AI"]] as const;
const TRY = ["retail inflation", "HDFC Bank", "tariffs", "factory output"];
const narrow = () => typeof window !== "undefined" && typeof window.matchMedia === "function" && window.matchMedia("(max-width: 700px)").matches;

function Chips<T extends string>({ all, on, set, label, locked }: { all: readonly T[]; on: T; set: (v: T) => void; label: string; locked?: (v: T) => boolean }) {
  return <div className="lk-filt" role="group" aria-label={label}>{all.map((v) => (
    <button key={v} type="button" className="lk-chip" aria-pressed={on === v} onClick={() => set(on === v && v !== all[0] ? all[0] : v)} disabled={locked?.(v)}>{v}</button>))}</div>;
}

/** The hub's search (spec 7): docs and companies, ranked by the server; arrow keys move, Enter opens, Esc closes. */
export function HubSearch() {
  const [q, setQ] = useState("");
  const [sel, setSel] = useState(0);
  const [shut, setShut] = useState(false);
  const nav = useNavigate();
  const r = useLearnSearch(q);
  const rows: SearchResult[] = (r.data?.results || []).filter((x) => x.to);
  const coming: SearchResult[] = (r.data?.results || []).filter((x) => !x.to && x.coming);      // rework point 3: listed, never linked
  const phone = useMedia(PHONE);   // task #660 (35-ph3): the long hints were cut at 375 px
  const show = !shut && q.trim().length >= 2;
  useEffect(() => { setSel(0); setShut(false); }, [q]);
  const go = (x?: SearchResult) => { if (x?.to) nav(x.to); };
  const key = (e: React.KeyboardEvent) => {
    if (e.key === "ArrowDown") { e.preventDefault(); setSel((i) => Math.min(rows.length - 1, i + 1)); }
    else if (e.key === "ArrowUp") { e.preventDefault(); setSel((i) => Math.max(0, i - 1)); }
    else if (e.key === "Enter") { e.preventDefault(); go(rows[sel]); }
    else if (e.key === "Escape") setShut(true);
  };
  return (
    <div className="kh-search">
      <label className="kh-sbox"><Icon name="search" size={20} /><span className="lk-sr">Search the docs</span>
        <input type="search" value={q} onChange={(e) => setQ(e.target.value)} onKeyDown={key} placeholder={phone ? PH_SEARCH_PHONE : "An industry, an indicator or a company"} role="combobox"
          aria-expanded={show && rows.length > 0} aria-controls="kh-res" aria-activedescendant={show && rows[sel] ? `kh-r-${sel}` : undefined} autoComplete="off" /></label>
      {show && (
        <ul id="kh-res" className="kh-res" role="listbox">
          {rows.map((x, i) => (
            <li key={x.kind + (x.symbol || x.to)} id={`kh-r-${i}`} role="option" aria-selected={i === sel} onMouseEnter={() => setSel(i)}>
              <Link to={x.to!}><b>{x.title}</b><small>{x.sub}</small><span className="lk-tag">{x.kind === "company" ? "Company" : "Doc"}</span></Link></li>))}
          {coming.map((x) => <li key={"c" + x.kind + (x.symbol || x.title)} className="kh-none"><b>{x.title}</b> <Coming /></li>)}
          {!r.isFetching && rows.length === 0 && coming.length === 0 && <li className="kh-none">No doc or company matches “{q.trim()}”.</li>}
        </ul>)}
      <p className="kh-try">Try {TRY.map((t) => <button key={t} type="button" className="lk-chip" onClick={() => setQ(t)}>{t}</button>)}</p>
    </div>
  );
}

/** Rework point 3: a published doc whose text is not loaded yet is listed by name with this tag, without a link. */
export const Coming = () => <small className="lk-soon lk-coming" title="This doc's text is being loaded; it opens here once it is">Coming</small>;
const Name = ({ to, name, coming }: { to: string | null; name: string; coming?: boolean }) =>
  to ? <Link to={to}>{name}</Link> : <span>{name}{coming && <> <Coming /></>}</span>;

function InPageNav() {
  const [on, setOn] = useState<string>(BLOCKS[0][0]);
  useEffect(() => {
    if (typeof IntersectionObserver === "undefined") return;
    const io = new IntersectionObserver((es) => { const v = es.filter((e) => e.isIntersecting).sort((a, b) => a.boundingClientRect.top - b.boundingClientRect.top)[0]; if (v) setOn(v.target.id); },
      { rootMargin: "-120px 0px -60% 0px" });
    BLOCKS.forEach(([id]) => { const el = document.getElementById(id); if (el) io.observe(el); });
    return () => io.disconnect();
  }, []);
  return <nav className="kh-nav" aria-label="On this page"><div className="kh-nav-in">{BLOCKS.map(([id, label]) => (
    <a key={id} href={`#${id}`} aria-current={on === id ? "true" : undefined} onClick={(e) => { e.preventDefault(); document.getElementById(id)?.scrollIntoView({ block: "start" }); }}>{label}</a>))}</div></nav>;
}

function ChangeList({ rows }: { rows: ChangeRow[] }) {
  return <ul className="lk-chg">{rows.map((r, i) => (
    <li key={i}><time dateTime={r.date}>{day(r.date)}{r.new && <span className="lk-new">New</span>}</time>
      <span><Link to={r.to}>{r.doc}</Link>: <span dangerouslySetInnerHTML={{ __html: cleanHtml(r.html) }} /></span></li>))}</ul>;
}

function Today({ h }: { h: Hub }) {
  const CHG = h.signed_in ? (["All", "Industries", "Economy", "Your docs"] as const) : (["All", "Industries", "Economy"] as const);
  type ChgF = (typeof CHG)[number];
  const [cf, setCf] = useState<ChgF>("All");
  const [all, setAll] = useState(false);
  const [cal, setCal] = useState<"All" | "This week">("All");
  const mine = new Set([...h.for_you.docs.map((d) => d.doc_id), ...h.for_you.followed]);
  const feed = cf === "All" ? h.feed : h.changes.filter((r) => (cf === "Industries" ? r.family === "A" : cf === "Economy" ? r.family === "B" : mine.has(r.doc_id)));
  const shown = cf === "All" && !all ? feed.slice(0, 4) : feed;          // spec 7a: a filtered list shows every match, not only the newest 4
  const week = Date.now() + 7 * 864e5;
  const calRows = h.calendar.rows.filter((r) => cal === "All" || Date.parse(r.date) <= week);
  // task #660 (35-d2): a long column shows its first CAP rows and a "Show all (N)" button, so the three boxes of the row stay close in height
  const [calAll, setCalAll] = useState(false), [mineAll, setMineAll] = useState(false);
  const calShown = calAll ? calRows : calRows.slice(0, CAP), mineShown = mineAll ? h.for_you.docs : h.for_you.docs.slice(0, CAP);
  return (
    <section id="today" className="kh-block" aria-labelledby="today-h">
      <h2 id="today-h">Today</h2>
      <div className="kh-cols3">
        <div className="kh-card">
          <h3>For you</h3>
          {!h.for_you.signed_in ? <><p className="lk-lead">Sign in to see the docs for your holdings and watchlist, with their Pulse state and what is new since your last visit.</p>
            <p><Link className="lk-btn" to="/login">Sign in</Link></p></>
            : h.for_you.docs.length === 0 ? <p className="lk-lead">None of your holdings or watchlist names is in a published doc yet.</p>
              : <><ul className="kh-mine">{mineShown.map((d) => (
                <li key={d.doc_id}><Name to={d.to} name={d.name} coming={d.coming} /><StateDot s={d.state} />{d.rotation && <small>{d.rotation}</small>}{d.new > 0 && <span className="lk-new">{d.new} new</span>}
                  <small>{d.holdings} held · {d.watchlist} watched</small></li>))}</ul>
                <ShowAll n={h.for_you.docs.length} all={mineAll} set={setMineAll} /></>}
          {h.for_you.signed_in && <p className="lk-sm">Economy docs that move them: {h.for_you.economy.map((e, i) => <span key={e.name}>{i > 0 && " · "}{e.to ? <Link to={e.to}>{e.name}</Link> : e.name}</span>)}</p>}
          {h.for_you.signed_in && <TellMeWhen />}
        </div>
        <div className="kh-card">
          <h3>What changed</h3>
          <Chips all={CHG} on={cf} set={(v) => { setCf(v); setAll(false); }} label="Filter what changed" />
          <p className="lk-count">{shown.length} of {feed.length}</p>
          {shown.length ? <ChangeList rows={shown} /> : <p className="lk-empty">Nothing matches. <button type="button" className="lk-clear" onClick={() => setCf("All")}>Clear</button></p>}
          {cf === "All" && feed.length > 4 && <button type="button" className="lk-clear" onClick={() => setAll((x) => !x)}>{all ? "Show the newest 4" : `Show all ${feed.length}`}</button>}
        </div>
        <div className="kh-card">
          <h3>Coming up</h3>
          <Chips all={["All", "This week"] as const} on={cal} set={setCal} label="Filter coming up" />
          <p className="lk-count">{calRows.length} of {h.calendar.rows.length}</p>
          {calRows.length ? <><ul className="lk-cal">{calShown.map((r) => <li key={r.date + r.title}><CalendarItem r={r} /></li>)}</ul>
            <ShowAll n={calRows.length} all={calAll} set={setCalAll} /></>
            : <p className="lk-empty">Nothing dated this week. <button type="button" className="lk-clear" onClick={() => setCal("All")}>Clear</button></p>}
          <p className="lk-sm">{h.calendar.note}</p>
          <p><Link to="/learn/economy/economic-calendar">Full economic calendar</Link></p>
        </div>
      </div>
    </section>
  );
}

/** Task #660 (35-d2): rows a Today box shows before "Show all (N)". */
const CAP = 8;
function ShowAll({ n, all, set }: { n: number; all: boolean; set: (f: (x: boolean) => boolean) => void }) {
  if (n <= CAP) return null;
  return <button type="button" className="lk-clear" aria-expanded={all} onClick={() => set((x) => !x)}>{all ? `Show the first ${CAP}` : `Show all (${n})`}</button>;
}

function Economy({ h }: { h: Hub }) {
  const [f, setF] = useState<(typeof ECON_FILTERS)[number]>("All");
  const [openAll] = useState(() => !narrow());
  const pass = (d: Hub["economy"][number]["docs"][number]) => f === "All" || (f === "Out this week" ? d.this_week : d.freq === f);
  const n = h.economy.reduce((s, g) => s + g.docs.filter(pass).length, 0), total = h.economy.reduce((s, g) => s + g.docs.length, 0);
  return (
    <section id="economy" className="kh-block" aria-labelledby="economy-h">
      <h2 id="economy-h">The economy now</h2>
      {h.tiles_lead && <p className="lk-lead">{h.tiles_lead}</p>}
      {h.tiles ? <EconTiles tiles={h.tiles.tiles} /> : <p className="lk-note">The economy figures have not loaded yet.</p>}
      <details className="kh-dirbox" open={openAll}>
        <summary>All {total} economy docs, by the question they answer</summary>
        <Chips all={ECON_FILTERS} on={f} set={setF} label="Filter the economy docs" />
        <p className="lk-count">{n} of {total}</p>
        {n === 0 ? <p className="lk-empty">No economy doc matches. <button type="button" className="lk-clear" onClick={() => setF("All")}>Clear</button></p> : (
          <div className="kh-dir">{h.economy.map((g) => { const ds = g.docs.filter(pass); return ds.length ? (
            <div key={g.group}><h3>{g.group}</h3><ul>{ds.map((d) => <li key={d.doc_id}>{d.to ? <Link to={d.to}>{d.name}</Link> : <span>{d.name} <small className="lk-soon">Being written</small></span>}<small>{d.freq}</small></li>)}</ul></div>) : null; })}</div>)}
      </details>
    </section>
  );
}

type View = "Map" | "Moving now" | "A to Z";
/** Task #660 (35-d3): the A to Z list opened with all 59 industries (2,479 px at 1440); it shows the first 12 and "Show all (59)". A filter shows every match. */
export const AZ_FIRST = 12;
/** Task #660 (35-ph3): phone hints that fit their boxes at 375 px. */
const PHONE = "(max-width: 640px)";
export const PH_SEARCH_PHONE = "Industry, indicator or company", PH_FILTER_PHONE = "Filter industries";
function Industries({ h }: { h: Hub }) {
  const [view, setView] = useState<View>("Map");
  const [q, setQ] = useState("");
  const [hold, setHold] = useState(false);
  const [big, setBig] = useState(false);
  const [state, setState] = useState<string | null>(null);
  const plat = h.plan === "plat";
  const nav = useNavigate();
  const phone = useMedia(PHONE);
  const [azAll, setAzAll] = useState(false);   // task #660 (35-d3): A to Z lists AZ_FIRST, then "Show all (N)"
  const held = useMemo(() => new Set(h.for_you.docs.map((d) => d.doc_id)), [h.for_you.docs]);
  const words = q.trim().toLowerCase();
  const pass = (i: HubIndustry, sector: string, macro: string) => {
    if (words && ![i.name, sector, macro, ...i.subs.map((s) => s.name)].some((x) => x.toLowerCase().includes(words))) return false;
    if (hold && !(held.has(i.doc_id) || i.subs.some((s) => held.has(s.doc_id)))) return false;
    if (big && i.companies < 20) return false;
    if (state && !(i.state && STATE_CHIPS.find((c) => c.word === state)?.codes.includes(i.state.code))) return false;
    return true;
  };
  const all = h.macros.flatMap((m) => m.sectors.flatMap((s) => s.industries.map((i) => ({ i, s: s.name, m: m.name }))));
  const hits = all.filter((x) => pass(x.i, x.s, x.m));
  const filtering = !!(words || hold || big || state);
  const clear = () => { setQ(""); setHold(false); setBig(false); setState(null); };
  const ind = (i: HubIndustry) => (
    <li key={i.doc_id}><Name to={i.to} name={i.name} coming={i.coming} /><StateDot s={i.state} label={false} /><small>{i.companies} companies</small>
      {i.subs.some((s) => (s.to && s.to !== i.to) || s.coming) && <ul className="kh-subs">{i.subs.filter((s) => (s.to && s.to !== i.to) || s.coming).map((s) => <li key={s.doc_id}><Name to={s.to} name={s.name} coming={s.coming} /></li>)}</ul>}</li>);
  return (
    <section id="industries" className="kh-block" aria-labelledby="industries-h">
      <div className="kh-bhead"><h2 id="industries-h">Industries</h2>
        <div className="lk-filt kh-views" role="group" aria-label="View">{(["Map", "Moving now", "A to Z"] as View[]).map((v) => (
          <button key={v} type="button" className="lk-seg" aria-pressed={view === v} onClick={() => setView(v)}>{v}{v === "Moving now" && !plat && <Icon name="lock" size={16} />}</button>))}</div></div>
      <p className="lk-lead">{h.published.industries} of {h.families.industries} sector and industry docs are out{h.published.coming ? `, ${h.published.coming} more are coming` : ""}; each industry shows its Sector Pulse state{h.pulse_date ? ` as of ${day(h.pulse_date)}` : ""}.</p>
      <p className="kh-legend">{STATE_CHIPS.map((c) => <StateDot key={c.word} s={{ code: c.codes[0], word: c.word }} />)}<StateDot s={{ code: "neutral", word: "No clear signal" }} /></p>
      <div className="lk-filt kh-ifilt" role="group" aria-label="Filter the industries">
        <label className="kh-tf"><span className="lk-sr">Filter by name</span><input type="search" value={q} onChange={(e) => setQ(e.target.value)} placeholder={phone ? PH_FILTER_PHONE : "Type to filter: industry, sector, macro-sector"} /></label>
        <span className="kh-ichips">{/* task #660 (35-ph3): one sideways row on a phone; no box on a wider screen */}
        {h.signed_in && <button type="button" className="lk-chip" aria-pressed={hold} onClick={() => setHold((x) => !x)}>I hold</button>}
        <button type="button" className="lk-chip" aria-pressed={big} onClick={() => setBig((x) => !x)}>20+ companies</button>
        {STATE_CHIPS.map((c) => plat
          ? <button key={c.word} type="button" className="lk-chip" aria-pressed={state === c.word} onClick={() => setState((s) => (s === c.word ? null : c.word))}>{c.word}</button>
          : <button key={c.word} type="button" className="lk-chip is-locked" onClick={() => nav("/plans")} title="State filters open on Platinum. See plans"><Icon name="lock" size={16} />{c.word}</button>)}
        </span>
        <span className="lk-count">{hits.length} of {all.length} industries</span>
        {filtering && <button type="button" className="lk-clear" onClick={clear}>Clear</button>}
      </div>
      {hits.length === 0 && <p className="lk-empty">No industry matches. <button type="button" className="lk-clear" onClick={clear}>Clear</button></p>}
      {view === "Map" && (
        <div className="kh-map">{h.macros.map((m) => {
          const secs = m.sectors.map((s) => ({ s, inds: s.industries.filter((i) => pass(i, s.name, m.name)) })).filter((x) => x.inds.length);
          if (!secs.length) return null;          // a macro card with no match hides
          return (
            <MacroCard key={m.doc_id} m={m} start={filtering || !narrow()} dots={secs.flatMap((x) => x.inds).map((i) => i.state?.code || "none")}>
              {secs.map(({ s, inds }) => <div key={s.doc_id} className="kh-sx"><h4 aria-level={3}><Name to={s.to} name={s.name} coming={s.coming} /></h4><ul>{inds.map(ind)}</ul></div>)}
            </MacroCard>);
        })}</div>)}
      {view === "Moving now" && (h.moving_now.locked ? (
        <div className="kh-card kh-lock"><Icon name="lock" size={20} /><b>Moving now opens on Platinum</b><p>{h.moving_now.line}</p><p><Link className="lk-btn" to="/plans">See plans</Link></p></div>
      ) : (
        <div className="kh-cols3">{h.moving_now.groups.map((g) => {
          const keep = g.industries.filter((x) => hits.some((hh) => hh.i.doc_id === x.doc_id));
          return keep.length ? <div key={g.code} className="kh-card"><h3><StateDot s={{ code: g.code, word: g.word }} /></h3><ul>{keep.map((x) => <li key={x.doc_id}><Name to={x.to} name={x.name} coming={x.coming} /><small>{x.sector}</small></li>)}</ul></div> : null;
        })}</div>))}
      {view === "A to Z" && (() => {
        const az = [...hits].sort((a, b) => a.i.name.localeCompare(b.i.name)), cut = !azAll && !filtering && az.length > AZ_FIRST;
        return <>
          <ul className="kh-az">{(cut ? az.slice(0, AZ_FIRST) : az).map((x) => ind(x.i))}</ul>
          {cut && <p className="kh-azmore"><button type="button" className="lk-clear" onClick={() => setAzAll(true)}>Show all ({az.length})</button></p>}
        </>;
      })()}
    </section>
  );
}

/** One macro-sector of the industry map: its line (name, companies, a dot for each industry) opens and shuts the list under it; open at the start on a
 *  wide screen and while a filter is on. Task #671: the name is a link, so the line is that link and a button side by side, not a <summary>; the button
 *  covers the whole line (styles/learn640.css .kh-mtog), so a click anywhere but the name still opens it, as before. */
function MacroCard({ m, start, dots, children }: { m: Hub["macros"][number]; start: boolean; dots: string[]; children: ReactNode }) {
  const [open, setOpen] = useState(start);
  const [was, setWas] = useState(start);
  if (was !== start) { setWas(start); setOpen(start); }   // a filter set or cleared opens or shuts every card, as the <details open> did
  const id = useId();
  const box = useRef<HTMLDivElement>(null);
  useUntilFound(box, open, setOpen);
  return (
    <div className="kh-mc" data-open={open || undefined}>
      <div className="kh-ml"><span className="kh-mt"><Name to={m.to} name={m.name} coming={m.coming} /></span>
        <button type="button" className="kh-mtog" aria-expanded={open} aria-controls={id} aria-label={`${m.companies} companies in ${m.name}`} onClick={() => setOpen(!open)}>{m.companies} companies</button>
        <span className="kh-dots" aria-hidden="true">{dots.map((c, i) => <i key={i} className={"lk-st-" + c} />)}</span></div>
      <div id={id} ref={box}>{children}</div>
    </div>
  );
}

/** Task #723: the tool guides by their area on the landing page, in the order the server lists them (the pack's D01-D45). */
export function toolAreas(tools: Hub["tools"]): [string, Hub["tools"]][] {
  const out: [string, Hub["tools"]][] = [];
  for (const t of tools) {
    const g = t.group || "Tools";
    const row = out.find((x) => x[0] === g);
    if (row) row[1].push(t); else out.push([g, [t]]);
  }
  return out;
}

function More({ h }: { h: Hub }) {
  const areas = toolAreas(h.tools);
  return (
    <section id="indices" className="kh-block" aria-labelledby="indices-h">
      <h2 id="indices-h">Indices and tools</h2>
      <div className="kh-cols3">
        <div className="kh-card"><h3>Market indices · {h.indices.length} docs</h3>
          <p className="lk-sm">How a stock gets in, the largest companies and weights, and valuation against its own history.</p>
          <ul>{h.indices.map((x) => <li key={x.name}><Name to={x.to} name={x.name} /></li>)}</ul></div>
        <div className="kh-card"><h3>Tool guides · {h.tools.length} docs</h3>
          <p className="lk-sm">What each tool shows, how to read it, and which plan has it. Free for everyone.</p>
          {areas.map(([g, ts]) => (
            <details key={g} className="kh-tg"><summary><span>{g}</span><small>{ts.length}</small></summary>
              <div className="kh-tchips">{ts.map((t) => t.to ? <Link key={t.name} className="lk-chip" to={t.to}>{t.name}</Link> : <span key={t.name} className="lk-chip is-off">{t.name}</span>)}</div></details>))}</div>
        <div className="kh-card"><h3>Also in Learn</h3><ul>{h.also.map((x) => <li key={x.to}><Link to={x.to}>{x.name}</Link></li>)}</ul></div>
      </div>
    </section>
  );
}

/** The Knowledge Centre (docs/finlit-ai/KNOWLEDGE-CENTRE.md): the written K documents by category, shown once the first one is out. */
function Knowledge({ h }: { h: Hub }) {
  const docs = h.knowledge || [];
  if (!docs.length) return null;
  return (
    <section id="knowledge" className="kh-block" aria-labelledby="knowledge-h">
      <h2 id="knowledge-h">Knowledge Centre</h2>
      <div className="kh-card"><h3>Knowledge Centre · {docs.length} docs</h3>
        <p className="lk-sm">Deep guides to how markets, funds and capital raising work in India, with the rules in force and their sources.</p>
        {toolAreas(docs).map(([g, ts]) => (
          <details key={g} className="kh-tg" open><summary><span>{g}</span><small>{ts.length}</small></summary>
            <div className="kh-tchips">{ts.map((t) => t.to ? <Link key={t.name} className="lk-chip" to={t.to}>{t.name}</Link> : <span key={t.name} className="lk-chip is-off">{t.name}</span>)}</div></details>))}</div>
    </section>
  );
}

export function HubView({ h }: { h: Hub }) {
  return (
    <div className="wrap lk kh">
      <header className="kh-hero">
        <div className="kh-hl">
          <h1 className="lk-title ui-title ui-title--read">FinLit Learn</h1>
          <p className="lk-lead">Docs on India's sectors, industries and economy: each section opens with a one-line answer, and every number carries its date and source.</p>
          <HubSearch />
        </div>
        <div className="kh-hr">
          {h.as_of && <p className="lk-sm">Data as of {day(h.as_of)}</p>}
          <div className="kh-fam">{([["Industries", h.families.industries, "industries"], ["Economy", h.families.economy, "economy"], ["Indices", h.families.indices, "indices"], ["Tool guides", h.families.tools, "indices"]] as const).map(([n, c, to]) => (
            <a key={n} href={`#${to}`} onClick={(e) => { e.preventDefault(); document.getElementById(to)?.scrollIntoView({ block: "start" }); }}><b>{c}</b><span>{n}</span></a>))}</div>
          <p className="kh-hacts">{h.signed_in ? <a className="lk-btn lk-btn-2" href="#today"><Icon name="bell" size={16} />Follow docs from each doc's page</a> : <Link className="lk-btn lk-btn-2" to="/login"><Icon name="bell" size={16} />Sign in to follow docs</Link>}
            {h.ai_on ? <button type="button" className="lk-btn" onClick={() => askAi()}><Icon name="sparkle" size={16} />Ask FinLit AI</button> : <Link className="lk-btn lk-btn-2" to="/plans">FinLit AI comes with paid plans</Link>}</p>
        </div>
      </header>
      <InPageNav />
      <Today h={h} />
      <Economy h={h} />
      <Industries h={h} />
      <More h={h} />
      <Knowledge h={h} />
      <section id="ask-docs" className="kh-askrow" aria-label="Ask across all docs">
        <h2>Ask across all docs</h2>
        <div>{h.starters.map((q) => h.ai_on ? <button key={q} type="button" className="lk-chip" onClick={() => askAi(q)}>{q}</button> : <span key={q} className="lk-chip is-off">{q}</span>)}
          {!h.ai_on && <Link to="/plans" className="lk-sm">FinLit AI comes with paid plans</Link>}</div>
      </section>
    </div>
  );
}

export function LearnHubPage() {
  useDocTitle("FinLit Learn: sector, industry and economy docs", "Docs on India's sectors, industries and economy, each section opening with a one-line answer and every number dated and sourced.");
  const q = useLearnHub();
  const top = useRef<HTMLDivElement>(null);
  const { hash } = useLocation();
  useEffect(() => {          // the menus open the hub at a block (/learn#industries, /learn#economy)
    if (!q.data || !hash) return;
    const t = window.setTimeout(() => document.getElementById(decodeURIComponent(hash.slice(1)))?.scrollIntoView({ block: "start" }), 30);
    return () => window.clearTimeout(t);
  }, [q.data, hash]);
  if (q.isLoading) return <div className="wrap lk kh" aria-busy="true" ref={top}><div className="skeleton lk-skel" /></div>;
  if (!q.data) return <div className="wrap lk kh"><h1 className="lk-title ui-title ui-title--read">FinLit Learn</h1><p className="lk-note">The Learn hub could not be loaded. Please try again shortly.</p><p><Link to="/glossary">Glossary</Link></p></div>;
  return <HubView h={q.data} />;
}
