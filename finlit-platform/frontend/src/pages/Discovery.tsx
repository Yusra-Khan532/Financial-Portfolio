// Discover (task #241: its own page under Find stocks; task #251: the 19 Nov pack; task #260: the 20 Nov pack, which this page follows).
//   §1 the page head of the screeners (eyebrow "Research · Find stocks", "Discover" with a New tag, the as-of pill, two links into "Questions about this
//      page"), the count chips and "Jump to any company in Discover" (task #505: the page search says what it does)
//   §2 "Your names in Discover" · §3 the four views in the site's "ways to look" strip · §4–§10 the views, the pages and the company table
//   §14 one real path per view (/discover, /discover/themes/<slug>, /discover/changes, /discover/sectors/<macro>[/<sector>], /discover/industries/<i>,
//      /discover/companies), the table's filters in the query string; /discovery and its old #theme-... addresses land on the same pages.
// Task #303 (developer file 15, the whole section): one line of figures with the company finder under the head (.dw-head), the names card on the landing
//   views, and ONE sticky tab bar for the six ways to look (.dw-tabsbox > nav.dw-tabs) in place of the two "Explore Discover" strips; same links, same URLs.
// Data: GET /api/discovery/board plus FinLit's readings per plan (discovery/model.ts). Describes what companies say and file; never a pick.
// Styles: discovery/discover.css (class prefix dsc-), on the page head of styles/sectors-pack.css and styles/screeners243.css (xsh-).
// Task #505 (the team's pack of 3 Dec 2026, dev-46): the view tabs compact once they stick and tell the page their height (D7); picking a view keeps
//   your place (D2, with the app's route scroll, lib/keepPlace.ts); one two-sentence caution at the end (D11); the page search's words (D12).
import { useEffect, useLayoutEffect, useMemo, useRef, useState, type RefObject } from "react";
import { Waiting } from "../components/LoadState";   // task #660 (SW-28): a wait says when it is slow, with Retry
import { Link, Navigate, useLocation } from "react-router";
import { useDocTitle } from "../lib/title";
import { keepPlaceFor, keepPlacePending } from "../lib/keepPlace";
import { Icon } from "../lib/icons";
import { Ico } from "../discovery/Toolbar";
import { faqAnchor } from "../components/PageFaqs";
import { DISCOVER_FAQ } from "../content/discoverFaqs";
import { DiscoverProvider, useDsc } from "../discovery/ctx";
import { I, RotDate } from "../discovery/Info";
import { BASE, EVENTS, SOURCES, VIEW_PATH, fmtDate, isSource, legacyPath, short, themePath, useDiscover, useSources, type View } from "../discovery/model";
import { AllView, EventPage, EventsView, IndustryPage, MacroPage, SectorsView, ThemePage, ThemesView, YourNames } from "../discovery/Views";
import { BucketPage, SourcesView } from "../discovery/Sources";

/** Task #505 (D11): the caution at the end of every view, in two sentences ("not a recommendation" was said twice and "not investment advice" once in
 *  four lines); Earnings calls speaks of calls and filings. The disclaimer's last words stay: information only, not investment advice. */
export const DSC_CAUTION = "A keyword mention alone does not prove real business in a theme: check the figures, orders, capacity and status in the presentation itself. What the company says about itself, and its financial health from filings and prices: information only, not investment advice.";
export const CALLS_CAUTION = "A topic on a call is not proof of business: check the figures in the call or filing itself. What the company said, and its financial health from filings and prices: information only, not investment advice.";
import "../styles/sectors-pack.css";
import "../styles/screeners243.css";
import "../discovery/discover.css";
import { newSince } from "../lib/nav";
import { afterDot } from "../lib/dots";

/** /discovery (task #241's address) and its hash routes open the same page on /discover. */
export function DiscoveryRedirect() {
  const { hash, search } = useLocation();
  return <Navigate to={legacyPath(hash) + search} replace />;
}

export function DiscoveryPage() {
  useDocTitle("Discover", "Companies grouped by what they are building: the themes their own investor presentations talk about (AI, defence, solar, batteries, data centres, EVs and more), with the stage, recent filings, NSE sectors and industries, Sector Rotation, Sector Pulse and FinLit's readings. Information only, not advice.");
  const d = useDiscover();
  return <DiscoverProvider d={d}><RotDate.Provider value={d.rotLabel ?? (fmtDate(d.rotDate) || "the latest week")}><Page /></RotDate.Provider></DiscoverProvider>;
}

const qAnchor = (q: string) => faqAnchor(DISCOVER_FAQ.id, DISCOVER_FAQ.items.findIndex((x) => x.q === q));
export const Q_PLACED = "How is a company placed in a theme?";
export const Q_BUY = "Does Discover tell me what to buy?";

const DISCOVER_ADDED = "2026-11-20";   // the day Discover was added (lib/nav)
function Head() {
  const c = useDsc(), b = c.d.board, { pathname, search } = useLocation();
  const asOf = [b?.updated ? `Presentations to ${fmtDate(b.updated)}` : null, c.d.pricesAsOf ? `prices and scores: ${fmtDate(c.d.pricesAsOf)} close` : null].filter(Boolean).map(afterDot).join(" · ");
  return <header className="sp sp-head xsh dsc-head card" aria-labelledby="dsc-h1">
    <p className="sp-eyebrow">Research · Find stocks</p>
    <div className="xsh-h1"><h1 id="dsc-h1" className="ui-title">Discover</h1>{/* task #542 item 17: NEW for 14 days from the day added (lib/nav newSince); it sits next to the title (item 38) */}{newSince(DISCOVER_ADDED) && <span className="dsc-new">New</span>}</div>
    <p className="sp-desc">Companies grouped by what they are building, from their newest investor presentations.</p>
    <div className="sp-head-bar xsh-bar">
      {asOf && <span className="xsh-date"><i aria-hidden="true" />{asOf}</span>}
      <Link className="sp-link xsh-link" to={{ pathname, search, hash: qAnchor(Q_PLACED) }}>How is a company placed? →</Link>
      <Link className="sp-link xsh-link" to={{ pathname, search, hash: qAnchor(Q_BUY) }}>Does Discover tell me what to buy? →</Link>
    </div>
  </header>;
}

/** Task #431 (team, 27 Nov 2026): "What’s Inside & How to Use?" as a drop-down at the start of the page, below the header, closed at first. The team's
 *  text, worded to the page as it is: the six tabs by their real names, what a card shows, and how to narrow the list. It describes; it never points at a pick. */
export const HOWTO_WAYS: [string, string][] = [
  ["Themes", "companies grouped by the themes in their own investor presentations, such as AI, defence, solar and data centres."],
  ["What changed", "recent filings by kind: order wins, new capacity, acquisitions, fund raising, ratings and management changes."],
  ["Sectors", "companies by NSE’s sector and industry, with each industry’s place in Sector Rotation."],
  ["All companies", "every company placed in Discover, in one table."],
  ["Earnings calls", "what management says on results calls."],
];
/** Task #431 rework (team, 28 Nov 2026: "darken the headings and reduce the content a bit and why so much space on the right side cover that up"):
 *  headings in the text colour, shorter lines, and the body across the full width in two columns (what's inside | each card and how to use it). */
export function HowTo() {
  return <details className="dsc-howto" id="dsc-howto">
    <summary><span className="dsc-howto-tx"><b id="dsc-howto-t">What’s inside &amp; how to use</b><small>The ways to look at companies here, and how to narrow them</small></span>
      <span className="dsc-howto-show" aria-hidden="true"><span className="dsc-howto-s">Show</span><span className="dsc-howto-h">Hide</span><i className="dsc-howto-chev" /></span></summary>
    <div className="dsc-howto-b" aria-labelledby="dsc-howto-t" role="region">
      <p className="dsc-howto-lead">Discover places listed companies by what they say they are building, in their own investor presentations and earnings calls.</p>
      <div className="dsc-howto-col">
        <h3>What’s inside</h3>
        <ul className="dsc-howto-ways">{HOWTO_WAYS.map(([k, v]) => <li key={k}><b>{k}:</b> {v}</li>)}</ul>
      </div>
      <div className="dsc-howto-col">
        <h3>What each card shows</h3>
        <p>A theme card shows how many companies it holds, their stages, the median price move over 3 months and 1 year and their filings in the last 90 days. With FinLit Prism it adds how many are in a long-term uptrend and the names with the highest Prism reading.</p>
        <h3>How to use it</h3>
        <p>Pick a tab and open a card. In the company table, use the filters and sort to narrow the list, and add a company to your watchlist from its row. “Jump to any company in Discover” opens one name. Figures come from filings and prices; it is not a recommendation.</p>
      </div>
    </div>
  </details>;
}

/** --dw-top: the height of the site header, so the tab bar sticks right under it. Task #505: on a phone the app's section chips (.ma-hub) stick
 *  right under the header too, and the tab bar slid under them (hidden once compact); it sits under them, as the other pages' bars do
 *  (StepsBar, portfolio/pack/PageTop headerBottom). */
function useTopHeight(ref: React.RefObject<HTMLDivElement | null>) {
  useLayoutEffect(() => {
    const top = document.querySelector<HTMLElement>(".top"), el = ref.current;
    if (!el) return;
    const hub = () => document.querySelector<HTMLElement>(".ma-hub");
    const put = () => {
      const x = hub(), chips = x && getComputedStyle(x).position === "sticky" && x.offsetHeight ? x.getBoundingClientRect().height : 0;
      el.style.setProperty("--dw-top", `${Math.round((top ? top.getBoundingClientRect().height : 0) + chips)}px`);
    };
    put();
    if (typeof ResizeObserver === "undefined") return;
    const ro = new ResizeObserver(put); if (top) ro.observe(top); const x = hub(); if (x) ro.observe(x);
    return () => ro.disconnect();
  }, [ref]);
}

function Page() {
  const c = useDsc(), b = c.d.board;
  const page = useRef<HTMLDivElement>(null);
  useTopHeight(page);
  return <div className="wrap dsc-page" ref={page}>
    <Head />
    <HowTo />
    {b && <div className="dw-head">
      <p className="dw-meta">
        <span><b>{b.companies.toLocaleString("en-IN")}</b> companies placed<I k="placed" /></span>
        <span><b>{new Set(c.d.rows.map((r) => r.th)).size}</b> themes</span>
        <span>Filings of the last <b>{b.days}</b> days</span>
      </p>
      <div className="dw-hb"><Find /></div>
    </div>}
    {c.d.isError ? <p className="dsc-empty" role="alert">Discover could not be loaded just now. Please try again in a moment.</p>
      : !b ? <Waiting className="dsc-empty" aria-busy="true">Loading Discover…</Waiting>
      : <Body />}
  </div>;
}

/** Task #303: the ways to look in one tab bar. Founder, 25 Nov 2026: Results filings is gone (its addresses open Earnings calls); each group has
 *  its own label above its tabs, "From investor presentations" and "From earnings calls", and every tab is a button that reads as one to press. */
/** Task #505 (D7): the tabs stick under the site header; once they do (the anchor just above them has passed under it) they get .is-stuck, which
 *  hides the group names (87 → 55 px at 1440), and the page's root gets --dsc-tabs-h, the bar's height now, which the company table's pinned header
 *  sits under. On the root, not on .dsc-page: useTopHeight rewrites that element's --dw-top. A scroll listener, not an IntersectionObserver: a jump
 *  from below the window to above it (a search result, a link) crosses no threshold. */
function useStuckTabs(anchor: RefObject<HTMLDivElement | null>, box: RefObject<HTMLDivElement | null>): boolean {
  const [stuck, setStuck] = useState(false);
  useEffect(() => {
    const bx = box.current, a = anchor.current, root = document.documentElement;
    if (!bx || !a) return;
    const height = () => root.style.setProperty("--dsc-tabs-h", `${Math.round(bx.getBoundingClientRect().height)}px`);
    // from the layout (pageTop), not the screen: right after a view change the page slides in, and a picked view places the anchor exactly on
    // the line, which counts as stuck (the tabs sit there).
    // The compact tabs are shorter, so everything under them moves up; the browser's scroll anchoring would answer by scrolling the page by the
    // same amount, which unsticks the tabs, which grow, and so on (the bar flickers on the line). It stands aside from the change until the
    // next scroll (which picks a fresh anchor).
    let was = false, held = false;      // as rendered first (not stuck): a page that opens scrolled past the line changes too
    const mark = () => {
      const now = pageTop(a) - window.scrollY <= (parseFloat(getComputedStyle(bx).top) || 0) + 1;
      if (now !== was) {
        root.style.overflowAnchor = "none"; held = true;
        was = now; setStuck(now);
      } else if (held) { root.style.removeProperty("overflow-anchor"); held = false; }
      height();
    };
    const ro = typeof ResizeObserver !== "undefined" ? new ResizeObserver(height) : null;
    ro?.observe(bx);
    mark();
    window.addEventListener("scroll", mark, { passive: true });
    window.addEventListener("resize", mark);
    return () => { ro?.disconnect(); window.removeEventListener("scroll", mark); window.removeEventListener("resize", mark); root.style.removeProperty("--dsc-tabs-h"); root.style.removeProperty("overflow-anchor"); };
  }, [anchor, box]);
  return stuck;
}

/** An element's place in the page from the layout, not from the screen: a new page slides in (a short transform), and a measurement taken during it
 *  would be off by the slide. */
function pageTop(el: HTMLElement): number {
  let y = 0;
  for (let e: HTMLElement | null = el; e; e = e.offsetParent as HTMLElement | null) y += e.offsetTop;
  return y;
}

function Tabs({ anchor }: { anchor: RefObject<HTMLDivElement | null> }) {
  const c = useDsc(), r = c.route, nav = useRef<HTMLElement>(null), box = useRef<HTMLDivElement>(null), { pathname } = useLocation();
  const stuck = useStuckTabs(anchor, box);
  /** Task #505 (D2): picking a view keeps your place. Picked while the tabs are stuck at the top, the new view opens with them there; picked from
   *  higher up, the page stays where it is (the app's route scroll used to put every view at the very top, the tabs four screens below).
   *  The new view is a new page (the app remounts the page on every address), so its anchor is looked up when the placing runs, by its place
   *  in the layout (the new page is still sliding in).
   *  window.scrollTo, not scrollIntoView: <html> has scroll-padding-top, which would leave the tabs that much lower. */
  const keep = (to: string) => {
    const a = anchor.current, bx = box.current;
    if (!a || !bx || to === pathname) return;
    const top = parseFloat(getComputedStyle(bx).top) || 0;
    const atTop = pageTop(a) - window.scrollY <= top + 2;     // from the layout, as useStuckTabs (a click during a slide-in reads the same)
    // placed again two frames later, should the new page's first layout still have moved it (its tabs compact as they render stuck)
    const place = (again: boolean) => {
      const an = document.querySelector<HTMLElement>(".dsc-page .dsc-anchor");
      if (!an) return;
      const y = pageTop(an) - top;
      if (Math.abs(window.scrollY - y) > 1) window.scrollTo(0, y);
      if (again && typeof requestAnimationFrame === "function") requestAnimationFrame(() => requestAnimationFrame(() => place(false)));
    };
    keepPlaceFor(to, atTop ? () => place(true) : undefined);
  };
  const four: [View, string, number][] = [
    ["themes", "Themes", new Set(c.d.rows.map((x) => x.th)).size],
    ["what-changed", "What changed", EVENTS.length],
    ["sectors", "Sectors", c.sectors.length],
    ["all-companies", "All companies", c.d.rows.length],
  ];
  const calls: [View, string, number][] = [["calls", SOURCES.calls.label, SOURCES.calls.n]];
  // the tab of this page in view when the bar scrolls sideways (phones)
  useEffect(() => {
    const tb = nav.current, at = tb?.querySelector<HTMLElement>("[data-on]");
    if (tb && at && (at.offsetLeft < tb.scrollLeft || at.offsetLeft + at.offsetWidth > tb.scrollLeft + tb.clientWidth)) tb.scrollLeft = Math.max(0, at.offsetLeft - 12);
  }, [r.view]);
  const tab = ([k, l, n]: [View, string, number]) => {
    const on = r.view === k, here = on && !r.theme && !r.event && !r.macro && !r.industry && !r.bucket;
    return <Link key={k} to={VIEW_PATH[k]} className="dw-tab" aria-current={here ? "page" : undefined} data-on={on || undefined} onClick={() => keep(VIEW_PATH[k])}>{l}{" "}<span>{n.toLocaleString("en-IN")}</span></Link>;
  };
  const group = (id: string, label: string, tabs: [View, string, number][]) =>
    <div className="dw-grp" role="group" aria-labelledby={id}><span className="dw-glab" id={id}>{label}</span><div className="dw-gb">{tabs.map(tab)}</div></div>;
  // data-stuck: the company table's pinned header (lib/pinnedHead.ts) reads this bar's bottom edge while it is stuck
  return <div ref={box} className={"dw-tabsbox" + (stuck ? " is-stuck" : "")} data-stuck=""><nav ref={nav} className="dw-tabs" aria-label="Discover views">
    {group("dw-g-pres", "From investor presentations", four)}<span className="dw-tsep" aria-hidden="true" />{group("dw-g-calls", "From earnings calls", calls)}</nav></div>;
}

function Body() {
  const c = useDsc(), r = c.route, b = c.d.board!;
  const detail = !!(r.theme || r.event || r.macro || r.industry || r.bucket);
  const src = isSource(r.view) && r.view !== "results" ? r.view : null, sd = useSources(src).data;     // task #267: the calls view's own method (task #505: its caution is CALLS_CAUTION)
  const top = useRef<HTMLDivElement>(null), first = useRef(true), { pathname } = useLocation();
  const where = [r.view, r.theme, r.event, r.macro, r.sector, r.industry, r.bucket].join("|");
  // a page change scrolls to the tabs, unless a view tab asked to keep the place (task #505, D2)
  useEffect(() => { if (first.current) { first.current = false; return; } if (!keepPlacePending(pathname)) top.current?.scrollIntoView?.({ block: "start" }); }, [where]); // eslint-disable-line react-hooks/exhaustive-deps
  if (r.view === "results") return <Navigate to={VIEW_PATH.calls} replace />;   // Results filings is no longer a view (founder, 25 Nov 2026): old links open Earnings calls
  return <>
    {!detail && <YourNames />}
    <div ref={top} className="dsc-anchor" />
    <Tabs anchor={top} />
    <div className="dsc-view">
      {src ? (r.bucket ? <BucketPage key={src + r.bucket} src={src} slug={r.bucket} /> : <SourcesView key={src} src={src} />)
        : r.theme ? <ThemePage key={r.theme} theme={r.theme} />
        : r.event ? <EventPage key={r.event} k={r.event} />
        : r.industry ? <IndustryPage key={r.industry} ind={r.industry} />
        : r.macro ? <MacroPage key={r.macro + (r.sector ?? "")} m={r.macro} sc={r.sector} />
        : r.view === "what-changed" ? <EventsView /> : r.view === "sectors" ? <SectorsView /> : r.view === "all-companies" ? <AllView /> : <ThemesView />}
    </div>
    <p className="dsc-caution"><Icon name="info" /> {src ? CALLS_CAUTION : DSC_CAUTION}</p>
    <details className="dsc-how" id="dsc-how"><summary>How it is built</summary><p>{src ? sd?.method ?? SOURCES[src].line : b.method}</p>
      <p>FinLit Prism, the two technical views, prices and market value come from FinLit’s own nightly figures, as your plan shows them. Sector Rotation is read weekly and Sector Pulse daily; each reading shows its date.</p></details>
  </>;
}

/** "Jump to any company in Discover" (task #505, D12: it jumps to a company anywhere in Discover; the tables' own search filters them): Enter opens the first; picking one opens that company in its theme's table, details open. Names of yours that are not placed say so. */
function Find() {
  const c = useDsc();
  const [q, setQ] = useState(""), [act, setAct] = useState(0);
  const box = useRef<HTMLDivElement>(null);
  const hits = useMemo(() => {
    const s = q.trim().toLowerCase();
    if (!s) return { hits: [], mine: [] as string[] };
    const hits = c.d.rows.filter((r) => r.n.toLowerCase().includes(s) || r.s.toLowerCase().includes(s))
      .sort((a, b) => Number(!a.s.toLowerCase().startsWith(s) && !a.n.toLowerCase().startsWith(s)) - Number(!b.s.toLowerCase().startsWith(s) && !b.n.toLowerCase().startsWith(s))).slice(0, 8);
    const mine = [...c.held, ...c.watched].filter((x, i, a) => a.indexOf(x) === i && !c.by.has(x) && (x.toLowerCase().includes(s) || (c.d.uni.get(x)?.name ?? "").toLowerCase().includes(s)));
    return { hits, mine };
  }, [q, c]);
  useEffect(() => { const f = (e: MouseEvent) => { if (!box.current?.contains(e.target as Node)) setQ(""); }; document.addEventListener("mousedown", f); return () => document.removeEventListener("mousedown", f); }, []);
  const pick = (s: string) => {
    const r = c.by.get(s); if (!r) return;
    c.toggleOpen(s, true); setQ("");
    c.go(themePath(r.th), { q: r.n });
    setTimeout(() => document.getElementById("dsc-tbl-top")?.scrollIntoView?.({ block: "start" }), 80);
  };
  const open = q.trim().length > 0;
  return <div className="dw-gs" ref={box}>
    <label className="dbx-q">{Ico.search}
      <input id="dsc-gq" type="search" placeholder="Jump to any company in Discover" aria-label="Jump to any company in Discover" autoComplete="off" role="combobox" aria-expanded={open} aria-controls="dsc-sugg" value={q}
        onChange={(e) => { setQ(e.target.value); setAct(0); }}
        onKeyDown={(e) => { if (e.key === "Escape") setQ(""); else if (e.key === "ArrowDown") { e.preventDefault(); setAct((a) => Math.min(a + 1, Math.max(0, hits.hits.length - 1))); }
          else if (e.key === "ArrowUp") { e.preventDefault(); setAct((a) => Math.max(0, a - 1)); } else if (e.key === "Enter" && hits.hits[act]) { e.preventDefault(); pick(hits.hits[act].s); } }} /></label>
    {open && <div className="dbx-pop wide" id="dsc-sugg" role="listbox" aria-label="Companies in Discover">
      {hits.hits.map((r, i) => <button key={r.s} type="button" role="option" className="dbx-opt" aria-selected={i === act} onClick={() => pick(r.s)}>
        <span className="dbx-ot"><b>{short(r.n)}</b> <small className="dw-na">{/^\d{6}$/.test(r.s) ? "BSE " + r.s : r.s}</small></span><span className="dbx-oc">{c.d.board?.themes.find((t) => t.name === r.th)?.short ?? r.th}</span></button>)}
      {hits.mine.map((s) => <button key={s} type="button" role="option" className="dbx-opt" aria-selected={false} disabled><span className="dbx-ot"><b>{short(c.d.uni.get(s)?.name ?? s)}</b> <small className="dw-na">{s}</small></span><span className="dbx-oc">not placed in a theme</span></button>)}
      {!hits.hits.length && !hits.mine.length && <p className="dbx-none">No company in Discover matches.</p>}
    </div>}
  </div>;
}
export { BASE };
