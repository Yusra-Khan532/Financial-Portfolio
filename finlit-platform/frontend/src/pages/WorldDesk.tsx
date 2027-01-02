// The Global Desk (/world; Global Desk Part 6, docs/WORLD.md D69-D72, task #591): one dense table of world stories ranked for India, the official
// wire's breaking strip, region tabs, filter chips and the reading pane. Each row: the time of its latest report (IST, and how long ago), its names,
// the lead headline with FinLit's one-line summary where there is one, how many outlets carry it (and the official mark), its driver and its
// importance (v2 since task #646, D111: worked out on the server from India reach, the market move, coverage, recency and an official release that
// reports a market event; the parts show on hover and in the pane). Task #646 (D109): only market-moving world news is listed, each row with the
// Indian sectors and shares it reaches as links (Reaches, components/world/ReadingPane.tsx). Keys: "/" search, j and k move, Enter opens, Alt+Shift+F filters, Esc closes. On a phone the table is one column and the pane a full-screen
// sheet. Behind the world_desk switch for members (403 desk_closed and the "not open yet" card), always open to administrators.
// Data: lib/worldDesk.ts. Styles: styles/world-desk.css (wdk-). Describes; never advises.
import { HeadFigures, useHeadWide } from "../components/HeadFigures";
import { useGlobalMarkets } from "../components/world/LiveFallback";
import { worldFigures } from "../lib/headFigures";
import { Suspense, useCallback, useEffect, useMemo, useRef, useState, type CSSProperties, type ReactNode } from "react";
import { Link, useSearchParams } from "react-router";
import { PageHeader } from "../components/PageHeader";
import { ImpactCard } from "../components/world/ImpactCard";
import { ImportanceMark, Reaches, ReadingPane } from "../components/world/ReadingPane";
import { useMedia } from "../components/header/shared";
import { useAuthMaybe } from "../lib/auth";
import { useDocTitle } from "../lib/title";
import { watch } from "../lib/watchlist";
import { portfolio } from "../lib/portfolio";
import { SaveFeedControl } from "../components/world/SavedFeeds";
import { heldSymbols } from "../lib/worldAlerts";
import { useWorldStatus, useWorldWire, type WireItem } from "../lib/world";
import {
  AI_NOTE, DESK_HEAD, DESK_LINE, DISCLAIMER, HOURS, IMPORTANCE_NOTE, LIST_KEYS, MEDIA_NOTE, activeCount, ago, apiQuery, deskKey, goPanel, listOf, toggle, useDeskCounts,
  useDeskStories, type DeskCounts, type DeskStory, type GoPanel, type ListKey,
} from "../lib/worldDesk";
import { WorldTContext, makeT, useI18n, useWorldLang, useWorldT } from "../lib/worldI18n";
import {
  HubTabs, KeysDialog, LIMITS, Panels, Splitter, WhenVisible, WorkspaceBar, hubTab, useDensity, useSizes, type HubTab,
} from "../components/world/Workspace";
import { withFixed } from "../lib/pageDisclaimer";
import "../styles/world-desk.css";

const PHONE = "(max-width: 899px)";
const HUB = "(max-width: 768px)";        // Part 21 (task #650, D126): the World hub with bottom tabs
const SYMBOL = /^[A-Z0-9][A-Z0-9&_.-]{0,19}$/;
const GROUP_LABEL: Record<ListKey, string> = { market: "Market", corporate: "Corporate activity", country: "Country", outlet: "Provider", driver: "Driver",
  sector: "Indian sector", lang: "Language", tagged: "Matched driver", reach: "Sector reached" };

function Breaking({ on, onOpen }: { on: boolean; onOpen: (id: number) => void }) {
  const q = useWorldWire(on, 6);
  const items = q.data?.items || [];
  if (!on || q.isError || (!q.isLoading && !items.length)) return null;
  return (
    <section className="wdk-brk" aria-labelledby="wdk-brk-h">
      <h2 id="wdk-brk-h" className="wdk-brk-h">Breaking<span>Official releases</span></h2>
      {q.isLoading ? <div className="skeleton" style={{ height: 40 }} /> : (
        <ol className="wdk-brk-list">{items.map((it: WireItem) => (
          <li key={it.id}>
            <time dateTime={it.publishedAt}>{it.dateOnly ? it.when : ago(it.publishedAt)}</time>
            <b>{it.source.name}</b>
            {it.storyId ? <button type="button" onClick={() => onOpen(it.storyId!)}>{it.title}</button>
              : <a href={it.url} target="_blank" rel="noopener noreferrer nofollow">{it.title}<span className="sr-only"> (opens the source's page)</span></a>}
          </li>))}</ol>)}
    </section>
  );
}

function ChipButton({ on, n, label, onClick }: { on: boolean; n?: number; label: string; onClick: () => void }) {
  return (
    <button type="button" className="wdk-fchip" aria-pressed={on} onClick={onClick} disabled={!on && n === 0}>
      {label}{n != null && <span className="wdk-fchip-n">{n}</span>}
    </button>
  );
}

function Filters({ params, set, counts, wl, setWl, signedIn, wlSize, sym, setSym, hold, setHold, holdSize }: {
  params: URLSearchParams; set: (p: URLSearchParams) => void; counts?: DeskCounts; wl: boolean; setWl: (v: boolean) => void; signedIn: boolean;
  wlSize: number; sym: string; setSym: (v: string) => void; hold: boolean; setHold: (v: boolean) => void; holdSize: number;
}) {
  const [draft, setDraft] = useState(sym);
  useEffect(() => setDraft(sym), [sym]);
  const has = (k: ListKey, v: string) => listOf(params, k).includes(v);
  const flip = (k: ListKey, v: string) => set(toggle(params, k, v));
  const one = (k: string, v: string) => { const n = new URLSearchParams(params); if (params.get(k) === v || !v) n.delete(k); else n.set(k, v); n.delete("story"); set(n); };
  const c = counts;
  const group = (k: ListKey, items: { v: string; label: string; n: number }[], extra?: ReactNode) => (
    <div className="wdk-fg" role="group" aria-label={GROUP_LABEL[k]}>
      <span className="wdk-fg-l">{GROUP_LABEL[k]}</span>
      <div className="wdk-fg-chips">{extra}{items.length ? items.map((x) => <ChipButton key={x.v} on={has(k, x.v)} n={x.n} label={x.label} onClick={() => flip(k, x.v)} />)
        : <span className="wdk-fg-none">None in these stories</span>}</div>
    </div>
  );
  return (
    <section id="wdk-filters" className="card wdk-filters" aria-label="Filters">
      {c ? (<>
        {group("market", c.markets.map((x) => ({ v: x.id, label: x.label, n: x.n })))}
        {group("corporate", c.corporate.map((x) => ({ v: x.id, label: x.label, n: x.n })))}
        {group("country", c.countries.slice(0, 24).map((x) => ({ v: x.code, label: x.name, n: x.n })),
          <ChipButton on={has("country", "TOP20")} n={c.top20} label="Top 20 economies" onClick={() => flip("country", "TOP20")} />)}
        {group("outlet", c.outlets.slice(0, 24).map((x) => ({ v: x.name, label: x.name, n: x.n })))}
        {group("driver", c.drivers.map((x) => ({ v: x.code, label: x.name, n: x.n })))}
        {group("sector", c.sectors.map((x) => ({ v: x.code, label: x.name, n: x.n })))}
        <div className="wdk-fg" role="group" aria-label="Importance">
          <span className="wdk-fg-l">Importance</span>
          <div className="wdk-fg-chips">{c.importance.map((x) => <ChipButton key={x.id} on={params.get("importance") === x.id} n={x.n} label={x.label} onClick={() => one("importance", x.id)} />)}</div>
        </div>
        <div className="wdk-fg" role="group" aria-label="Official only">
          <span className="wdk-fg-l">Official only</span>
          <div className="wdk-fg-chips"><ChipButton on={params.get("official") === "1"} n={c.official} label="Official releases only" onClick={() => one("official", "1")} /></div>
        </div>
        {group("lang", c.languages.map((x) => ({ v: x.code, label: x.name, n: x.n })))}
      </>) : <div className="skeleton" style={{ height: 160 }} />}
      <div className="wdk-fg" role="group" aria-label="Watchlist">
        <span className="wdk-fg-l">Watchlist</span>
        <div className="wdk-fg-chips">
          {signedIn ? (<>
            {wlSize ? <ChipButton on={wl} label={`My watchlists (${wlSize} ${wlSize === 1 ? "stock" : "stocks"})`} onClick={() => setWl(!wl)} />
              : <span className="wdk-fg-none">Your watchlists are empty. <Link to="/watchlist">Add stocks to a watchlist</Link></span>}
            {holdSize ? <ChipButton on={hold} label={`My holdings (${holdSize} ${holdSize === 1 ? "stock" : "stocks"})`} onClick={() => setHold(!hold)} />
              : <span className="wdk-fg-none">No shares in your <Link to="/holdings">equity portfolio</Link> yet.</span>}{/* task #648: Part 19 */}
          </>) : <span className="wdk-fg-none"><Link to="/login?next=%2Fworld">Sign in</Link> to see stories about the stocks on your watchlists and holdings.</span>}
        </div>
      </div>
      <form className="wdk-fg" role="group" aria-label="Instrument" onSubmit={(e) => { e.preventDefault(); const v = draft.trim().toUpperCase(); setSym(SYMBOL.test(v) ? v : ""); }}>
        <label className="wdk-fg-l" htmlFor="wdk-sym">Instrument</label>
        <div className="wdk-fg-chips">
          <input id="wdk-sym" className="wdk-sym" value={draft} onChange={(e) => setDraft(e.target.value)} placeholder="NSE symbol, e.g. RELIANCE" maxLength={20} autoComplete="off" />
          <button type="submit" className="btn sm">Show</button>
          {sym && <button type="button" className="btn sm" onClick={() => setSym("")}>Clear</button>}
        </div>
      </form>
      <div className="wdk-fg" role="group" aria-label="Time window">
        <span className="wdk-fg-l">Time</span>
        <div className="wdk-fg-chips">{HOURS.map((h) => <ChipButton key={h} on={(params.get("hours") || "48") === String(h)} label={`Last ${h} hours`}
          onClick={() => { const n = new URLSearchParams(params); if (h === 48) n.delete("hours"); else n.set("hours", String(h)); set(n); }} />)}</div>
      </div>
    </section>
  );
}

function Active({ params, set, counts, wl, setWl, sym, setSym, clearQ, hold, setHold }: {
  params: URLSearchParams; set: (p: URLSearchParams) => void; counts?: DeskCounts; wl: boolean; setWl: (v: boolean) => void; sym: string; setSym: (v: string) => void;
  clearQ: () => void; hold: boolean; setHold: (v: boolean) => void;
}) {
  const names = useMemo(() => {
    const m = new Map<string, string>([["country:TOP20", "Top 20 economies"]]);
    counts?.markets.forEach((x) => m.set(`market:${x.id}`, x.label));
    counts?.corporate.forEach((x) => m.set(`corporate:${x.id}`, x.label));
    counts?.countries.forEach((x) => m.set(`country:${x.code}`, x.name));
    counts?.drivers.forEach((x) => m.set(`driver:${x.code}`, x.name));
    counts?.sectors.forEach((x) => m.set(`sector:${x.code}`, x.name));
    counts?.languages.forEach((x) => m.set(`lang:${x.code}`, x.name));
    counts?.tagged?.forEach((x) => m.set(`tagged:${x.code}`, `Matched: ${x.name}`));
    counts?.reach?.forEach((x) => m.set(`reach:${x.code}`, `Reaches: ${x.name}`));
    return m;
  }, [counts]);
  const chips: { key: string; label: string; drop: () => void }[] = [];
  for (const k of LIST_KEYS) for (const v of listOf(params, k)) chips.push({ key: `${k}:${v}`, label: names.get(`${k}:${v}`) || v, drop: () => set(toggle(params, k, v)) });
  const drop = (k: string) => () => { const n = new URLSearchParams(params); n.delete(k); set(n); };
  if (params.get("importance")) chips.push({ key: "imp", label: params.get("importance") === "high" ? "High importance" : "Medium importance and above", drop: drop("importance") });
  if (params.get("official")) chips.push({ key: "off", label: "Official releases only", drop: drop("official") });
  if (params.get("q")) chips.push({ key: "q", label: `"${params.get("q")}"`, drop: () => { clearQ(); drop("q")(); } });
  if (wl) chips.push({ key: "wl", label: "My watchlists", drop: () => setWl(false) });
  if (hold) chips.push({ key: "hold", label: "My holdings", drop: () => setHold(false) });
  if (sym) chips.push({ key: "sym", label: sym, drop: () => setSym("") });
  if (!chips.length) return null;
  return (
    <ul className="wdk-active" aria-label="Filters in use">
      {chips.map((c) => <li key={c.key}><button type="button" onClick={c.drop} aria-label={`Remove the filter ${c.label}`}>{c.label}<span aria-hidden="true"> ✕</span></button></li>)}
      <li><button type="button" className="wdk-clear" onClick={() => { const n = new URLSearchParams(); if (params.get("tab")) n.set("tab", params.get("tab")!); clearQ(); set(n); }}>Clear all</button></li>
    </ul>
  );
}

function Row({ s, sel, onOpen, now }: { s: DeskStory; sel: boolean; onOpen: () => void; now: number }) {
  const t = useWorldT();
  const drv = s.driver ? t.driver(s.driver.code, s.driver.name) : "";
  return (
    <tr className={`wdk-row${sel ? " wdk-on" : ""}`} aria-selected={sel} data-id={s.id} onClick={onOpen}>
      <td className="wdk-c-time fp-l"><time dateTime={s.lastSeen} title={s.lastSeenFull}>{s.lastSeenText}</time><span>{ago(s.lastSeen, now)}</span></td>
      <td className="wdk-c-story fp-l">
        {s.entities.length > 0 && <ul className="wdk-ents" aria-label="Names">{s.entities.slice(0, 4).map((e) => <li key={e.id}>{e.name}</li>)}</ul>}
        <button type="button" className="wdk-h" onClick={(e) => { e.stopPropagation(); onOpen(); }} lang={s.lead.language}>{s.title}</button>
        {s.summary && <p className="wdk-line">{s.summary.text}</p>}
        <Reaches m={s.market} max={3} />
        <p className="wdk-src">{s.lead.outlet}</p>
      </td>
      <td className="wdk-c-out"><b>{s.outlets}</b><span>{s.outlets === 1 ? "outlet" : "outlets"}</span>{s.official && <span className="wdk-pill wdk-pill-off">Official</span>}</td>
      <td className="wdk-c-drv">{s.driver ? <span className="wdk-tag" title={drv} lang={drv !== s.driver.name ? "hi" : undefined}>{drv}</span> : <span className="wdk-dash" aria-label="No driver">—</span>}</td>
      <td className="wdk-c-imp"><ImportanceMark s={s} /></td>
    </tr>
  );
}

/** Task #660 (G4): the three largest markets in the title card, from the figures the desk's own parts read. */
function Markets() { return <HeadFigures items={worldFigures(useGlobalMarkets())} />; }

export function WorldDeskPage() {
  useDocTitle("Global Desk", DESK_LINE);
  const [params, setParams] = useSearchParams();
  const set = useCallback((p: URLSearchParams) => setParams(p, { replace: true }), [setParams]);
  const status = useWorldStatus();
  const auth = useAuthMaybe();
  const signedIn = !!auth?.user;
  const wide = useHeadWide();
  const phone = useMedia(PHONE);
  const hub = useMedia(HUB);
  const open = status.isError || !!status.data?.desk;
  // Part 21 (task #650): the workspace's choices (density, panel sizes, language), the keys list and the phone hub's tab
  const [lang, setLang] = useWorldLang();
  const i18n = useI18n(lang, !!status.data?.desk);
  const T = useMemo(() => makeT(lang === "hi" ? i18n.data : null), [lang, i18n.data]);
  const [density, setDensity] = useDensity();
  const [sizes, setSize, resetSizes] = useSizes();
  const [keysOpen, setKeysOpen] = useState(false);
  const closeKeys = useCallback(() => setKeysOpen(false), []);
  const gAt = useRef<number | null>(null);
  const panel: HubTab = hub ? hubTab(params.get("panel")) : "desk";

  const wl = params.get("wl") === "1" && signedIn;
  const sym = SYMBOL.test(params.get("sym") || "") ? params.get("sym")! : "";
  const wlSyms = useMemo(() => [...new Set(watch.get().lists.flatMap((l) => l.symbols))], []);
  const hold = params.get("hold") === "1" && signedIn;            // task #648 (Part 19): "My holdings", the shares still held in the equity portfolio
  const holdSyms = useMemo(() => heldSymbols(portfolio.get().holdings), []);
  const symbols = sym ? [sym] : [...new Set([...(wl ? wlSyms : []), ...(hold ? holdSyms : [])])];
  const qs = apiQuery(params, symbols);
  const list = useDeskStories(open, qs);
  const counts = useDeskCounts(open, qs);
  const closed = (!!status.data && !status.data.desk) || list.error?.status === 403;

  const tab = params.get("tab") || "world";
  const storyId = Number(params.get("story")) || null;
  const stories = useMemo(() => list.data?.stories || [], [list.data]);
  const [cursor, setCursor] = useState(0);
  useEffect(() => {        // a story opened from the address, the breaking strip or Back: the cursor follows it when it is in the table
    const i = storyId ? stories.findIndex((s) => s.id === storyId) : -1;
    if (i >= 0) setCursor(i);
  }, [storyId, stories]);
  const [showFilters, setShowFilters] = useState(false);
  const [q, setQ] = useState(params.get("q") || "");
  const search = useRef<HTMLInputElement>(null);
  const [now, setNow] = useState(() => Date.now());
  useEffect(() => { const t = setInterval(() => setNow(Date.now()), 60_000); return () => clearInterval(t); }, []);
  useEffect(() => { setCursor(0); }, [qs]);

  const patch = useCallback((kv: Record<string, string>) => {
    const n = new URLSearchParams(params);
    for (const [k, v] of Object.entries(kv)) { if (v) n.set(k, v); else n.delete(k); }
    set(n);
  }, [params, set]);
  const openStory = useCallback((id: number | null) => patch({ story: id ? String(id) : "" }), [patch]);

  useEffect(() => {        // the search box sends its words a moment after typing stops
    const t = setTimeout(() => { if ((params.get("q") || "") !== q.trim()) patch({ q: q.trim(), story: "" }); }, 350);
    return () => clearTimeout(t);
  }, [q]); // eslint-disable-line react-hooks/exhaustive-deps

  const setPanel = useCallback((p: HubTab) => patch({ panel: p === "desk" ? "" : p }), [patch]);
  const go = useCallback((p: GoPanel) => {            // "g" then m, c, d or b: the hub's tab on a phone, the panel's box on a computer
    if (hub) { setPanel(p); return; }
    const el = p === "desk" ? (document.querySelector<HTMLElement>(".wdk-row.wdk-on .wdk-h") || document.getElementById("wdk-feed"))
      : document.getElementById(`wsx-p-${p}`);
    el?.scrollIntoView?.({ block: "nearest" });
    el?.focus?.({ preventScroll: true });
  }, [hub, setPanel]);

  useEffect(() => {
    if (closed) return;
    const onKey = (e: KeyboardEvent) => {
      if (keysOpen) return;                             // the keys list answers its own Esc
      const el = e.target as HTMLElement | null;
      const typing = /^(input|textarea|select)$/i.test(el?.tagName || "") || !!el?.isContentEditable;
      if (gAt.current != null && !typing && !e.ctrlKey && !e.metaKey && !e.altKey && e.key !== "Shift") {
        const p = goPanel(gAt.current, Date.now(), e.key);
        gAt.current = null;
        if (p) { e.preventDefault(); go(p); return; }
      }
      const k = deskKey(e);
      if (!k) return;
      if (k === "go") { gAt.current = Date.now(); return; }
      if (k === "help") { e.preventDefault(); setKeysOpen(true); return; }
      // "/" belongs to the desk's own search here: the site's search (Layout.tsx, "/" anywhere else; Ctrl K still opens it) does not open too
      if (k === "search") { e.preventDefault(); e.stopImmediatePropagation(); search.current?.focus(); return; }
      if (k === "filters") { e.preventDefault(); setShowFilters((v) => !v); return; }
      if (k === "close") {
        if (storyId) openStory(null);
        else if (showFilters) setShowFilters(false);
        else if (document.activeElement === search.current) search.current?.blur();
        return;
      }
      if (!stories.length) return;
      if (k === "next" || k === "prev") {
        e.preventDefault();
        const i = Math.max(0, Math.min(stories.length - 1, cursor + (k === "next" ? 1 : -1)));
        setCursor(i);
        document.querySelector(`.wdk-row[data-id="${stories[i].id}"]`)?.scrollIntoView?.({ block: "nearest" });
        if (!phone && storyId) openStory(stories[i].id);           // on a computer an open pane follows the cursor
        return;
      }
      if (k === "open") { e.preventDefault(); openStory(stories[cursor]?.id ?? null); }
    };
    addEventListener("keydown", onKey, true);           // first, before the site's own keys (Part 21, D127)
    return () => removeEventListener("keydown", onKey, true);
  }, [closed, stories, cursor, storyId, showFilters, phone, openStory, keysOpen, go]);

  const setWl = (v: boolean) => patch({ wl: v ? "1" : "", story: "" });
  const setHold = (v: boolean) => patch({ hold: v ? "1" : "", story: "" });
  const setSym = (v: string) => patch({ sym: v, story: "" });
  const totals = list.data?.totals || counts.data?.totals;
  const preview = stories.find((s) => s.id === storyId);
  const nActive = activeCount(params, symbols.length);
  const sheet = phone && !!storyId;
  const t = T.t;
  const cols = { "--wsx-feed": `${sizes.feed}px`, "--wsx-rail": `${sizes.rail}px` } as CSSProperties;
  const ready = !(status.isLoading || (open && list.isLoading && !closed)) && !closed && !(list.isError && !list.data);

  const desk = status.isLoading || (open && list.isLoading && !closed) ? <div className="skeleton" style={{ height: 420 }} />
    : closed ? (
      <section className="card wdk-closed"><h2>The Global Desk is not open yet</h2>
        <p>The desk groups world news into stories and ranks them for India. It opens with the rest of the Global Desk; the sources it will read are listed now.</p>
        <Link className="btn" to="/world/sources">See the Global Desk sources</Link></section>)
    : list.isError && !list.data ? <div className="formerr" role="alert">The Global Desk could not be loaded. Please try again shortly.</div>
    : (<>
      {!hub && (
        <section id="wsx-p-markets" tabIndex={-1} className="wsx-strip" aria-label={t("panel.markets")}>{/* Part 21: the markets strip (Part 7, public) */}
          <Suspense fallback={<div className="skeleton wsx-skel" aria-hidden="true" />}><Panels which="markets" open={open} /></Suspense>
        </section>)}
      <div className="wdk-bar">
        <p className="wdk-upd">
          {totals?.updatedText && <span className="wdk-upd-t">{totals.updatedText}</span>}
          {totals && <span className="wdk-held-n" title={totals.heldBackText}><b>{totals.heldBack24h}</b> {totals.heldBack24h === 1 ? "tip headline" : "tip headlines"} held back in 24 hours</span>}
          <Link className="wdk-brief" to="/world/brief">India pre-open brief <span aria-hidden="true">→</span></Link>{/* task #641: Part 11 */}
          {signedIn && <Link className="wdk-brief" to="/world/alerts">Alerts and saved feeds <span aria-hidden="true">→</span></Link>}{/* task #648: Part 19 */}
        </p>
        <div className="wdk-tools">
          <label className="wdk-search"><span className="sr-only">Search the stories</span>
            <input ref={search} type="search" value={q} onChange={(e) => setQ(e.target.value)} placeholder={t("feed.search")} aria-keyshortcuts="/" maxLength={80} />
            <kbd aria-hidden="true">/</kbd></label>
          <button type="button" className="btn sm wdk-fbtn" aria-expanded={showFilters} aria-controls="wdk-filters" aria-keyshortcuts="Alt+Shift+F"
            onClick={() => setShowFilters((v) => !v)}>{t("feed.filters")}{nActive ? ` (${nActive})` : ""}</button>
          {signedIn && <SaveFeedControl params={params} />}{/* task #648: Part 19, saved feeds */}
        </div>
      </div>
      <Breaking on={open} onOpen={(id) => openStory(id)} />
      <div className="wdk-tabs" role="tablist" aria-label="Region">
        {(counts.data?.tabs || []).map((tb) => (
          <button key={tb.id} type="button" role="tab" aria-selected={tab === tb.id} onClick={() => patch({ tab: tb.id === "world" ? "" : tb.id, story: "" })}>
            {tb.label}<span className="wdk-tab-n">{tb.n}</span></button>))}
      </div>
      {showFilters && <Filters params={params} set={set} counts={counts.data} wl={wl} setWl={setWl} signedIn={signedIn} wlSize={wlSyms.length} sym={sym} setSym={setSym}
        hold={hold} setHold={setHold} holdSize={holdSyms.length} />}
      <Active params={params} set={set} counts={counts.data} wl={wl} setWl={setWl} sym={sym} setSym={setSym} clearQ={() => setQ("")} hold={hold} setHold={setHold} />

      <div className={`wdk-grid wsx-cols${storyId ? " wdk-has-pane" : ""}`} style={cols}>
        <section id="wdk-feed" tabIndex={-1} className="card wdk-feed" aria-labelledby="wdk-feed-h">
          <h2 id="wdk-feed-h" className="sr-only">{t("panel.feed")}</h2>
          <p className="wdk-count" aria-live="polite">{list.data ? `${list.data.total} ${list.data.total === 1 ? "story" : "stories"}, most important for India first` : ""}</p>
          {!stories.length ? <p className="wdk-none">{nActive || tab !== "world" ? "No story matches these filters in this time window. Remove a filter or widen the time." : "No stories yet: reports are grouped every ten minutes, and the first stories appear after the next run."}</p> : (
            <table className="wdk-t">
              <thead><tr><th scope="col" className="fp-l">{t("feed.time")}</th><th scope="col" className="fp-l">{t("feed.story")}</th><th scope="col">{t("feed.outlets")}</th><th scope="col">{t("feed.driver")}</th><th scope="col">{t("feed.importance")}</th></tr></thead>
              <tbody>{stories.map((s, i) => <Row key={s.id} s={s} sel={i === cursor || s.id === storyId} now={now} onOpen={() => { setCursor(i); openStory(s.id); }} />)}</tbody>
            </table>)}
          {list.data && list.data.total > stories.length && <p className="wdk-more">Showing the first {stories.length} of {list.data.total}. Narrow the filters to see the others.</p>}
        </section>
        {!phone && <Splitter label={`${t("panel.feed")}: ${t("desk.resize")}`} value={sizes.feed} limits={LIMITS.feed} side="before" onChange={(v) => setSize("feed", v)} onReset={resetSizes} />}
        {sheet ? (
          <div className="wdk-sheet" role="dialog" aria-modal="true" aria-labelledby="wdk-pane-h">
            <ReadingPane id={storyId!} preview={preview} onClose={() => openStory(null)} impact={<ImpactCard storyId={storyId!} heading={3} />} />
          </div>
        ) : !phone && (
          <aside className="card wdk-pane" aria-label={t("panel.pane")}>
            {storyId ? <ReadingPane id={storyId} preview={preview} onClose={() => openStory(null)} impact={<ImpactCard storyId={storyId} heading={3} />} />
              : <p className="wdk-hint">{t("feed.hint")}</p>}
          </aside>
        )}
        {!phone && <Splitter label={`${t("desk.workspace")}: ${t("desk.resize")}`} value={sizes.rail} limits={LIMITS.rail} side="after" onChange={(v) => setSize("rail", v)} onReset={resetSizes} />}
        {!hub && (
          <div className="wsx-rail">{/* Part 21: each panel loads when it comes into view, and asks its own route */}
            <WhenVisible id="wsx-p-calendar" title={t("panel.calendar")}><Panels which="calendar" open={open} /></WhenVisible>
            <WhenVisible id="wsx-p-heat" title={t("panel.heat")}><Panels which="heat" open={open} /></WhenVisible>
            <WhenVisible id="wsx-p-tone" title={t("panel.tone")}><Panels which="tone" open={open} /></WhenVisible>
            <WhenVisible id="wsx-p-brief" title={t("panel.brief")}><Panels which="brief" open={open} /></WhenVisible>
          </div>)}
      </div>
      {!hub && <p className="wdk-keys">Keys: <kbd>/</kbd> search · <kbd>J</kbd> and <kbd>K</kbd> move · <kbd>O</kbd> or <kbd>Enter</kbd> opens · <kbd>G</kbd> then <kbd>M</kbd>, <kbd>C</kbd>, <kbd>D</kbd> or <kbd>B</kbd> goes to a panel · <kbd>Alt</kbd>+<kbd>Shift</kbd>+<kbd>F</kbd> filters · <kbd>Esc</kbd> closes · <kbd>?</kbd> every key</p>}
      <footer className="wdk-foot">
        <p>{MEDIA_NOTE} {list.data?.note}</p>
        <p>{AI_NOTE}</p>
        <p>{IMPORTANCE_NOTE}</p>
        <p className="wdk-disc">{withFixed(DISCLAIMER)}</p>
      </footer>
    </>);

  const hubPanel = panel === "desk" ? desk : (
    <section id="wsx-hub-panel" role="tabpanel" aria-labelledby={`wsx-tab-${panel}`} className="wsx-hubp">
      <Suspense fallback={<div className="skeleton wsx-skel" aria-label={t("panel.loading")} />}>
        {panel === "markets" ? <Panels which="markets" open={open} stack />
          : panel === "drivers" ? (<>
            <Panels which="drivers" open={open} />
            <h2 className="wsx-panel-h">{t("panel.heat")}</h2><Panels which="heat" open={open} />
            <h2 className="wsx-panel-h">{t("panel.tone")}</h2><Panels which="tone" open={open} />
          </>)
          : <Panels which={panel} open={open} />}
      </Suspense>
      <p className="wdk-disc wsx-disc">{withFixed(DISCLAIMER)}</p>
    </section>);

  return (
    <WorldTContext.Provider value={T}>
      <div className={`wrap wdk wsx${sheet ? " wdk-sheet-on" : ""}${density === "compact" ? " wsx-compact" : ""}${hub ? " wsx-hub" : ""}`}>
        <PageHeader plan="free" title="Global Desk" eyebrow="World news, ranked for India" description={DESK_HEAD}
          links={["/world/sources", "/world/drivers", "/world/calendar"]} learn={false} figures={wide && open && !closed ? <Markets /> : undefined} />
        {status.data?.adminOnly && <p className="wdk-admin" role="note">Administrators only: members see the desk once the Global Desk switch is on (Console › Data health › Feature switches).</p>}
        {(ready || hub) && <WorkspaceBar density={density} setDensity={setDensity} lang={lang} setLang={setLang} onKeys={() => setKeysOpen(true)} onReset={resetSizes} hub={hub} />}
        {T.lang === "hi" && <p className="wsx-langnote" lang="hi">{t("desk.langNote")}</p>}
        {hub ? (<>
          {panel === "desk" ? <div id="wsx-hub-panel" role="tabpanel" aria-labelledby="wsx-tab-desk">{desk}</div> : hubPanel}
          <HubTabs tab={panel} onTab={setPanel} />
        </>) : desk}
        <KeysDialog open={keysOpen} onClose={closeKeys} />
      </div>
    </WorldTContext.Provider>
  );
}
