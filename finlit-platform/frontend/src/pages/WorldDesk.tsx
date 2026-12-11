// The Global Desk (/world; Global Desk Part 6, docs/WORLD.md D69-D72, task #591): one dense table of world stories ranked for India, the official
// wire's breaking strip, region tabs, filter chips and the reading pane. Each row: the time of its latest report (IST, and how long ago), its names,
// the lead headline with FinLit's one-line summary where there is one, how many outlets carry it (and the official mark), its driver and its
// importance (v2 since task #646, D111: worked out on the server from India reach, the market move, coverage, recency and an official release that
// reports a market event; the parts show on hover and in the pane). Task #646 (D109): only market-moving world news is listed, each row with the
// Indian sectors and shares it reaches as links (Reaches, components/world/ReadingPane.tsx). Keys: "/" search, j and k move, Enter opens, Alt+Shift+F filters, Esc closes. On a phone the table is one column and the pane a full-screen
// sheet. Behind the world_desk switch for members (403 desk_closed and the "not open yet" card), always open to administrators.
// Data: lib/worldDesk.ts. Styles: styles/world-desk.css (wdk-). Describes; never advises.
import { useCallback, useEffect, useMemo, useRef, useState, type ReactNode } from "react";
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
  AI_NOTE, DESK_LINE, DISCLAIMER, HOURS, IMPORTANCE_NOTE, LIST_KEYS, MEDIA_NOTE, activeCount, ago, apiQuery, deskKey, listOf, toggle, useDeskCounts, useDeskStories,
  type DeskCounts, type DeskStory, type ListKey,
} from "../lib/worldDesk";
import { withFixed } from "../lib/pageDisclaimer";
import "../styles/world-desk.css";

const PHONE = "(max-width: 899px)";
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
      <td className="wdk-c-drv">{s.driver ? <span className="wdk-tag" title={s.driver.name}>{s.driver.name}</span> : <span className="wdk-dash" aria-label="No driver">—</span>}</td>
      <td className="wdk-c-imp"><ImportanceMark s={s} /></td>
    </tr>
  );
}

export function WorldDeskPage() {
  useDocTitle("Global Desk", DESK_LINE);
  const [params, setParams] = useSearchParams();
  const set = useCallback((p: URLSearchParams) => setParams(p, { replace: true }), [setParams]);
  const status = useWorldStatus();
  const auth = useAuthMaybe();
  const signedIn = !!auth?.user;
  const phone = useMedia(PHONE);
  const open = status.isError || !!status.data?.desk;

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

  useEffect(() => {
    if (closed) return;
    const onKey = (e: KeyboardEvent) => {
      const k = deskKey(e);
      if (!k) return;
      if (k === "search") { e.preventDefault(); search.current?.focus(); return; }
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
    addEventListener("keydown", onKey);
    return () => removeEventListener("keydown", onKey);
  }, [closed, stories, cursor, storyId, showFilters, phone, openStory]);

  const setWl = (v: boolean) => patch({ wl: v ? "1" : "", story: "" });
  const setHold = (v: boolean) => patch({ hold: v ? "1" : "", story: "" });
  const setSym = (v: string) => patch({ sym: v, story: "" });
  const totals = list.data?.totals || counts.data?.totals;
  const preview = stories.find((s) => s.id === storyId);
  const nActive = activeCount(params, symbols.length);
  const sheet = phone && !!storyId;

  return (
    <div className={`wrap wdk${sheet ? " wdk-sheet-on" : ""}`}>
      <PageHeader plan="free" title="Global Desk" eyebrow="World news, ranked for India" description={DESK_LINE}
        links={["/world/sources", "/world/drivers", "/world/calendar"]} learn={false} />
      {status.data?.adminOnly && <p className="wdk-admin" role="note">Administrators only: members see the desk once the Global Desk switch is on (Console › Data health › Feature switches).</p>}
      {status.isLoading || (open && list.isLoading && !closed) ? <div className="skeleton" style={{ height: 420 }} />
        : closed ? (
          <section className="card wdk-closed"><h2>The Global Desk is not open yet</h2>
            <p>The desk groups world news into stories and ranks them for India. It opens with the rest of the Global Desk; the sources it will read are listed now.</p>
            <Link className="btn" to="/world/sources">See the Global Desk sources</Link></section>)
        : list.isError && !list.data ? <div className="formerr" role="alert">The Global Desk could not be loaded. Please try again shortly.</div>
        : (<>
          <div className="wdk-bar">
            <p className="wdk-upd">
              {totals?.updatedText && <span className="wdk-upd-t">{totals.updatedText}</span>}
              {totals && <span className="wdk-held-n" title={totals.heldBackText}><b>{totals.heldBack24h}</b> {totals.heldBack24h === 1 ? "tip headline" : "tip headlines"} held back in 24 hours</span>}
              <Link className="wdk-brief" to="/world/brief">India pre-open brief <span aria-hidden="true">→</span></Link>{/* task #641: Part 11 */}
              {signedIn && <Link className="wdk-brief" to="/world/alerts">Alerts and saved feeds <span aria-hidden="true">→</span></Link>}{/* task #648: Part 19 */}
            </p>
            <div className="wdk-tools">
              <label className="wdk-search"><span className="sr-only">Search the stories</span>
                <input ref={search} type="search" value={q} onChange={(e) => setQ(e.target.value)} placeholder="Search stories" aria-keyshortcuts="/" maxLength={80} />
                <kbd aria-hidden="true">/</kbd></label>
              <button type="button" className="btn sm wdk-fbtn" aria-expanded={showFilters} aria-controls="wdk-filters" aria-keyshortcuts="Alt+Shift+F"
                onClick={() => setShowFilters((v) => !v)}>Filters{nActive ? ` (${nActive})` : ""}</button>
              {signedIn && <SaveFeedControl params={params} />}{/* task #648: Part 19, saved feeds */}
            </div>
          </div>
          <Breaking on={open} onOpen={(id) => openStory(id)} />
          <div className="wdk-tabs" role="tablist" aria-label="Region">
            {(counts.data?.tabs || []).map((t) => (
              <button key={t.id} type="button" role="tab" aria-selected={tab === t.id} onClick={() => patch({ tab: t.id === "world" ? "" : t.id, story: "" })}>
                {t.label}<span className="wdk-tab-n">{t.n}</span></button>))}
          </div>
          {showFilters && <Filters params={params} set={set} counts={counts.data} wl={wl} setWl={setWl} signedIn={signedIn} wlSize={wlSyms.length} sym={sym} setSym={setSym}
            hold={hold} setHold={setHold} holdSize={holdSyms.length} />}
          <Active params={params} set={set} counts={counts.data} wl={wl} setWl={setWl} sym={sym} setSym={setSym} clearQ={() => setQ("")} hold={hold} setHold={setHold} />

          <div className={`wdk-grid${storyId ? " wdk-has-pane" : ""}`}>
            <section className="card wdk-feed" aria-labelledby="wdk-feed-h">
              <h2 id="wdk-feed-h" className="sr-only">Stories</h2>
              <p className="wdk-count" aria-live="polite">{list.data ? `${list.data.total} ${list.data.total === 1 ? "story" : "stories"}, most important for India first` : ""}</p>
              {!stories.length ? <p className="wdk-none">{nActive || tab !== "world" ? "No story matches these filters in this time window. Remove a filter or widen the time." : "No stories yet: reports are grouped every ten minutes, and the first stories appear after the next run."}</p> : (
                <table className="wdk-t">
                  <thead><tr><th scope="col" className="fp-l">Time (IST)</th><th scope="col" className="fp-l">Story</th><th scope="col">Outlets</th><th scope="col">Driver</th><th scope="col">Importance</th></tr></thead>
                  <tbody>{stories.map((s, i) => <Row key={s.id} s={s} sel={i === cursor || s.id === storyId} now={now} onOpen={() => { setCursor(i); openStory(s.id); }} />)}</tbody>
                </table>)}
              {list.data && list.data.total > stories.length && <p className="wdk-more">Showing the first {stories.length} of {list.data.total}. Narrow the filters to see the others.</p>}
            </section>
            {sheet ? (
              <div className="wdk-sheet" role="dialog" aria-modal="true" aria-labelledby="wdk-pane-h">
                <ReadingPane id={storyId!} preview={preview} onClose={() => openStory(null)} impact={<ImpactCard storyId={storyId!} heading={3} />} />
              </div>
            ) : !phone && (
              <aside className="card wdk-pane" aria-label="Reading pane">
                {storyId ? <ReadingPane id={storyId} preview={preview} onClose={() => openStory(null)} impact={<ImpactCard storyId={storyId} heading={3} />} />
                  : <p className="wdk-hint">Choose a story to read it here: FinLit's one-line summary, every outlet's report with its link, and the story's timeline.</p>}
              </aside>
            )}
          </div>
          <p className="wdk-keys">Keys: <kbd>/</kbd> search · <kbd>J</kbd> and <kbd>K</kbd> move · <kbd>Enter</kbd> opens · <kbd>Alt</kbd>+<kbd>Shift</kbd>+<kbd>F</kbd> filters · <kbd>Esc</kbd> closes</p>
          <footer className="wdk-foot">
            <p>{MEDIA_NOTE} {list.data?.note}</p>
            <p>{AI_NOTE}</p>
            <p>{IMPORTANCE_NOTE}</p>
            <p className="wdk-disc">{withFixed(DISCLAIMER)}</p>
          </footer>
        </>)}
    </div>
  );
}
