// Task #715 (01 §1, §2, §5, §11, §12; d01, d21, p01): the Discover page shell. One title box (eyebrow, Discover, How it works, the dated line, the jump
// search), the 5-figure strip, Your names, the Gold note, the sticky tab box (Themes in its gold featured look), the view, and the bottom (questions,
// Before you act on a theme, How it is built, the footer line). The views keep their addresses (/discover, /changes, /sectors, /companies, /calls).
import { useEffect, useLayoutEffect, useRef, useState, type ReactNode, type RefObject } from "react";
import { Link, Navigate, useLocation, useNavigate } from "react-router";
import { useDsc } from "../../../discovery/ctx";
import { SOURCES, VIEW_PATH, type View } from "../../../discovery/model";
import { EventPage, IndustryPage, MacroPage, ThemePage } from "../../../discovery/Views";
import { BucketPage } from "../../../discovery/Sources";
import { FaqAccordion } from "../../PageFaqs";
import { Icon } from "../../../lib/icons";
import { AllCompanies715 } from "../v715b/AllCompanies715";
import { EarningsCalls715 } from "../v715b/EarningsCalls715";
import { companiesLink, dLong, inGroup, jump, pct as pctFig, plural } from "./figures";
import { FigProvider, useFigs, useFigsMaybe, useOpenTheme } from "./data";
import { RetryButton, Waiting } from "../../LoadState";
import { useKeptText } from "../../KeptText";
import { GoldNote, NamesBar } from "./Names";
import { ThemesView } from "./Themes";
import { ChangesView } from "./Changes";
import { SectorsView } from "./Sectors";
import { usePhone } from "./store";
import { Sheet, Tip, TipCtxC } from "./Tip";
import { BEFORE_YOU_ACT, FAQ_715, FOOTER, HOW_BUILT } from "./tips";
import "../../../styles/discover715.css";

/** The live "What's inside & how to use" text (task #431), opened from "How it works". */
export const HOWTO_WAYS: [string, string][] = [
  ["Themes", "companies grouped by the themes in their own investor presentations, such as AI, defence, solar and data centres."],
  ["What changed", "recent filings by kind: order wins, new capacity, acquisitions, fund raising, ratings and management changes."],
  ["Sectors", "companies by NSE’s sector and industry, with each industry’s place in Sector Rotation."],
  ["All companies", "every company placed in Discover, in one table."],
  ["Earnings calls", "what management says on results calls."],
];
function HowBody() {
  return <div className="d7-how-b">
    <p>Discover places listed companies by what they say they are building, in their own investor presentations and earnings calls.</p>
    <h4>What’s inside</h4>
    <ul>{HOWTO_WAYS.map(([k, v]) => <li key={k}><b>{k}:</b> {v}</li>)}</ul>
    <h4>How to use it</h4>
    <p>Pick a tab and open a card: its panel opens under its row. In All companies, use the filters and sort to narrow the list, and add a company to your watchlist from its row. “Jump to a theme or company” opens one theme or one company. Figures come from filings and prices; it is not a recommendation.</p>
  </div>;
}
function HowItWorks() {
  const [open, setOpen] = useState(false), phone = usePhone(), box = useRef<HTMLDivElement>(null);
  useEffect(() => {
    if (!open || phone) return;
    const key = (e: KeyboardEvent) => { if (e.key === "Escape") setOpen(false); };
    const down = (e: PointerEvent) => { if (!box.current?.contains(e.target as Node)) setOpen(false); };
    document.addEventListener("keydown", key); document.addEventListener("pointerdown", down, true);
    return () => { document.removeEventListener("keydown", key); document.removeEventListener("pointerdown", down, true); };
  }, [open, phone]);
  return <div className="d7-howw" ref={box}>
    <button type="button" className="d7-howl" aria-expanded={open} onClick={() => setOpen(!open)}>How it works</button>
    {open && (phone ? <Sheet title="What’s inside & how to use" onClose={() => setOpen(false)}><HowBody /></Sheet>
      : <div className="d7-howpop" role="dialog" aria-label="What’s inside & how to use"><div className="d7-tip-h"><b>What’s inside &amp; how to use</b><button type="button" className="d7-x" aria-label="Close" onClick={() => setOpen(false)}>×</button></div><HowBody /></div>)}
  </div>;
}

/** "Jump to a theme or company" (d21): up to 3 themes and 5 companies; a theme opens its panel, a company opens All companies with that row open. */
function Jump() {
  const c = useDsc(), f = useFigs(), nav = useNavigate(), openTheme = useOpenTheme();
  const [q, setQ] = useState(""), [act, setAct] = useState(0), box = useRef<HTMLDivElement>(null);
  const hits = jump(q, f.themes, c.d.rows, f.labelOf), all = [...hits.themes, ...hits.cos];
  useEffect(() => { const d = (e: PointerEvent) => { if (!box.current?.contains(e.target as Node)) setQ(""); }; document.addEventListener("pointerdown", d); return () => document.removeEventListener("pointerdown", d); }, []);
  const pick = (i: number) => {
    const h = all[i]; if (!h) return;
    setQ("");
    if (h.kind === "theme") openTheme(h.name); else nav(companiesLink({ open: h.s }));
  };
  const open = q.trim().length > 0;
  let i = -1;
  const opt = (h: (typeof all)[number]) => { i += 1; const k = i;
    return <button key={h.kind + (h.kind === "theme" ? h.name : h.s)} type="button" role="option" aria-selected={k === act} className={"d7-jo" + (k === act ? " on" : "")} onMouseEnter={() => setAct(k)} onClick={() => pick(k)}>
      {h.kind === "theme" ? <><b>{h.label}</b><small>Theme · {plural(h.n, "company", "companies")}</small></> : <><b title={h.full}>{h.n}</b><small>{h.s} · {h.theme}</small></>}</button>; };
  return <div className="d7-jump" ref={box}>
    <label><span aria-hidden="true" className="d7-jump-i"><Icon name="search" size={16} /></span>
      <input type="search" value={q} placeholder="Jump to a theme or company" aria-label="Jump to a theme or company" autoComplete="off" role="combobox" aria-expanded={open} aria-controls="d7-jl"
        onChange={(e) => { setQ(e.target.value); setAct(0); }}
        onKeyDown={(e) => { if (e.key === "Escape") setQ(""); else if (e.key === "ArrowDown") { e.preventDefault(); setAct((a) => Math.min(a + 1, Math.max(0, all.length - 1))); }
          else if (e.key === "ArrowUp") { e.preventDefault(); setAct((a) => Math.max(0, a - 1)); } else if (e.key === "Enter") { e.preventDefault(); pick(act); } }} /></label>
    {open && <div className="d7-jl" id="d7-jl" role="listbox" aria-label="Themes and companies">
      {hits.themes.length > 0 && <><p className="d7-cap">Themes</p>{hits.themes.map(opt)}</>}
      {hits.cos.length > 0 && <><p className="d7-cap">Companies</p>{hits.cos.map(opt)}</>}
      {!all.length && <p className="d7-jnone">No theme or company matches. Try a shorter word.</p>}
    </div>}
  </div>;
}

function TitleBox() {
  const c = useDsc(), b = c.d.board, phone = usePhone(), f = useFigsMaybe();
  const Name = c.route.theme || c.route.macro || c.route.industry || c.route.event || c.route.bucket ? "p" : "h1";   // on a page under a view the heading is its own name (Views.tsx, Sources.tsx); this box looks the same
  const pres = dLong(b?.updated), px = dLong(c.d.pricesAsOf);
  const asOf = pres && px ? (pres === px ? `Presentations and prices to ${pres}` : `Presentations to ${pres}, prices to ${px}`) : pres ? `Presentations to ${pres}` : "";
  return <header className="d7-title" aria-labelledby="d7-h1">
    <div className="d7-title-l">
      <div className="d7-title-r1">{!phone && <span className="d7-eyebrow">Research · Find stocks</span>}<Name id="d7-h1" className="ui-title d7-name">Discover</Name><HowItWorks /></div>
      <p className="d7-title-s">Companies grouped by what they are building, from their newest investor presentations{asOf ? (phone ? " · " + (pres || "") : " · " + asOf) : ""}</p>
      {phone && f && <p className="d7-title-f"><b>{inGroup(f.strip.placed)}</b> placed · <b>{inGroup(f.strip.themes)}</b> themes · <b>{f.events.length}</b> filing groups</p>}
    </div>
    {b && !phone && <Jump />}
  </header>;
}

function Strip() {
  const f = useFigs(), s = f.strip, openTheme = useOpenTheme();
  const go = (t: { name: string; label: string } | null) => t ? <button type="button" className="d7-link d7-sm" onClick={() => openTheme(t.name)}>{t.label} →</button> : <span className="d7-muted">—</span>;
  return <section className="d7-strip" aria-label="Discover in figures">
    <div><span className="d7-sl">Companies placed <Tip k="placed" /></span><p><b>{inGroup(s.placed)}</b><small>of {inGroup(s.read)} read</small></p></div>
    <div><span className="d7-sl">Themes <Tip k="themes" /></span><p><b>{inGroup(s.themes)}</b><small>{s.specific} themes + {s.broad} broad groups</small></p></div>
    <div><span className="d7-sl">Biggest theme</span><p><b>{s.biggest ? inGroup(s.biggest.n) : "—"}</b></p>{go(s.biggest)}</div>
    <div><span className="d7-sl">Best 1-year median <Tip k="best" /></span><p><b className={"d7-v " + (s.best?.m1y == null ? "mut" : s.best.m1y > 0 ? "up" : s.best.m1y < 0 ? "dn" : "mut")}>{s.best ? pctFig(s.best.m1y) : "—"}</b></p>{go(s.best)}</div>
    <div><span className="d7-sl">Most filings, 90 days <Tip k="most" /></span><p><b>{s.most ? inGroup(s.most.fil) : "—"}</b></p>{go(s.most)}</div>
  </section>;
}

/** --dw-top: the site header's height (and the phone's section chips when they stick), so the tab box sticks right under them; --dsc-tabs-h: the tab
 *  box's own height, which the company table's pinned header (All companies) sits under. */
function useTopHeight(ref: RefObject<HTMLDivElement | null>, tabs: RefObject<HTMLDivElement | null>) {
  useLayoutEffect(() => {
    const el = ref.current, top = document.querySelector<HTMLElement>(".top"), root = document.documentElement;
    if (!el) return;
    const put = () => {
      const hub = document.querySelector<HTMLElement>(".ma-hub"), chips = hub && getComputedStyle(hub).position === "sticky" && hub.offsetHeight ? hub.getBoundingClientRect().height : 0;
      el.style.setProperty("--dw-top", `${Math.round((top ? top.getBoundingClientRect().height : 0) + chips)}px`);
      if (tabs.current) root.style.setProperty("--dsc-tabs-h", `${Math.round(tabs.current.getBoundingClientRect().height)}px`);
    };
    put();
    if (typeof ResizeObserver === "undefined") return () => root.style.removeProperty("--dsc-tabs-h");
    const ro = new ResizeObserver(put); if (top) ro.observe(top); if (tabs.current) ro.observe(tabs.current);
    return () => { ro.disconnect(); root.style.removeProperty("--dsc-tabs-h"); };
  }, [ref, tabs]);
}

const TABS: { v: View; l: string; unit?: string }[] = [
  { v: "themes", l: "Themes" }, { v: "what-changed", l: "What changed", unit: "groups" }, { v: "sectors", l: "Sectors" }, { v: "all-companies", l: "All companies" },
];
function TabBox({ box }: { box: RefObject<HTMLDivElement | null> }) {
  const c = useDsc(), f = useFigs(), r = c.route, phone = usePhone(), nav = useRef<HTMLElement>(null);
  const n: Record<string, number> = { themes: f.strip.themes, "what-changed": f.events.length, sectors: f.macros.length, "all-companies": c.d.rows.length };
  useEffect(() => {
    const tb = nav.current, at = tb?.querySelector<HTMLElement>("[aria-current]");
    if (tb && at && tb.scrollWidth > tb.clientWidth) tb.scrollLeft = Math.max(0, at.offsetLeft - 12);
  }, [r.view]);
  const tab = (v: View, l: string, count: number, unit?: string, feat?: boolean) => {
    const on = r.view === v;
    return <Link key={v} to={VIEW_PATH[v]} className={"d7-tab" + (feat ? " d7-feat" : "") + (on ? " on" : "")} aria-current={on ? "page" : undefined}>
      {feat && <Icon name="crown" size={16} className="d7-crown" />}{l} <small>{inGroup(count)}{unit && !phone ? " " + unit : ""}</small></Link>;
  };
  return <div ref={box} className="d7-tabs" data-stuck="">
    <nav ref={nav} aria-label="Discover views">
      {!phone && <span className="d7-tcap">From presentations</span>}
      {TABS.map((t, i) => tab(t.v, t.l, n[t.v], t.unit, i === 0))}
      {!phone && <><span className="d7-tsep" aria-hidden="true" /><span className="d7-tcap">From calls</span></>}
      {tab("calls", SOURCES.calls.label, SOURCES.calls.n, "topics")}
    </nav></div>;
}

function Bottom() {
  const [how, setHow] = useState(false);
  return <>
    <div className="d7-bottom">
      <section className="d7-faq" aria-labelledby="d7-faq-h">
        <header><h2 id="d7-faq-h">Questions about this page</h2><small>{FAQ_715.length} questions</small><Link className="d7-link" to="/faq#discover">All FAQs</Link></header>
        <FaqAccordion faq={{ id: "discover", title: "Discover", section: "Research", routes: [], items: FAQ_715 }} openFirst />
      </section>
      <div className="d7-side">
        <aside className="d7-act"><b>Before you act on a theme</b><p>{BEFORE_YOU_ACT}</p></aside>
        <div className="d7-built"><div className="d7-built-h"><b>How it is built</b><button type="button" className="d7-link" aria-expanded={how} onClick={() => setHow(!how)}>{how ? "Hide" : "Show"}</button></div>
          {how && <p>{HOW_BUILT}</p>}</div>
      </div>
    </div>
    <p className="d7-footer">{FOOTER}</p>
  </>;
}

function Body({ tabs }: { tabs: RefObject<HTMLDivElement | null> }) {
  const c = useDsc(), r = c.route, f = useFigs();
  const detail = !!(r.theme || r.event || r.macro || r.industry || r.bucket);
  const top = useRef<HTMLDivElement>(null), first = useRef(true);
  const where = [r.view, r.theme, r.event, r.macro, r.sector, r.industry, r.bucket].join("|");
  useEffect(() => { if (first.current) { first.current = false; return; } if (detail) top.current?.scrollIntoView?.({ block: "start" }); }, [where]); // eslint-disable-line react-hooks/exhaustive-deps
  if (r.view === "results") return <Navigate to={VIEW_PATH.calls} replace />;
  let view: ReactNode;
  if (r.bucket && (r.view === "calls")) view = <BucketPage key={r.bucket} src="calls" slug={r.bucket} />;
  else if (r.theme) view = <ThemePage key={r.theme} theme={r.theme} />;
  else if (r.event) view = <EventPage key={r.event} k={r.event} />;
  else if (r.industry) view = <IndustryPage key={r.industry} ind={r.industry} />;
  else if (r.macro) view = <MacroPage key={r.macro + (r.sector ?? "")} m={r.macro} sc={r.sector} />;
  else view = r.view === "what-changed" ? <ChangesView /> : r.view === "sectors" ? <SectorsView /> : r.view === "all-companies" ? <AllCompanies715 /> : r.view === "calls" ? <EarningsCalls715 /> : <ThemesView />;
  return <TipCtxC.Provider value={f.tipCtx}>
    <Strip />
    {!detail && <NamesBar />}
    {!detail && <GoldNote />}
    <div ref={top} className="d7-anchor dsc-anchor" />
    <TabBox box={tabs} />
    <div className="d7-view">{view}</div>
    <Bottom />
  </TipCtxC.Provider>;
}

/** The Discover page (task #715); until its board is in, the server's own text where it sent one for this address (task #922). */
export function DiscoverShell() {
  const kept = useKeptText(useDsc().d.boardQuery, "these companies");
  return kept.view ? <>{kept.view}</> : <DiscoverBody />;
}
function DiscoverBody() {
  const c = useDsc(), b = c.d.board, page = useRef<HTMLDivElement>(null), tabs = useRef<HTMLDivElement>(null), { pathname } = useLocation();
  useTopHeight(page, tabs);
  return <FigProvider><div className="wrap dsc-page d715" ref={page} data-path={pathname}>
    <TitleBox />
    {/* task #660 (SW-2): a failed load offers Retry (it said "try again in a moment" with nothing to press) and the site status */}
    {c.d.isError ? <p className="d7-empty" role="alert">Discover could not be loaded just now. <RetryButton /></p>
      : !b ? <Waiting className="d7-empty" aria-busy="true">Loading Discover…</Waiting>
      : <Body tabs={tabs} />}
  </div></FigProvider>;
}
