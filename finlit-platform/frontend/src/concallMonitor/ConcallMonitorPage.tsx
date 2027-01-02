// Task #714 (Chinmay Jain, 13 Dec 2026: "these are the changes need to be done in concall monitor", with the "Deck wall" design pack): /concalls rebuilt
// to the pack, section by section: the page bar (section links and the call search), the intro, Ready to read, All calls (Latest / Upcoming, Sort,
// the pill filters, day groups with "Show only this day", the slide-shaped cards, Show more), the help and source cards, and the call window.
// The page sits in the site's layout, whose header already has the site search, the theme switch and Sign in: the pack's logo, theme button and Sign
// in are not drawn again, and its colours follow the site's theme (deckwall.css maps the pack's dark and light tokens onto :root[data-theme]).
// Data: the site's own API only (GET /api/concalls through lib/concalls useCalls; the AI summary, its plan limits and PDF through lib/concalls and
// lib/summaryPdf), mapped to the pack's DATA-CONTRACT in calls.ts. No sample data. Everything the page had before stays: AI summaries and their plan
// limits, the PDF download, upcoming result meets, the server-side filters over every call (type, deck, AI summary, quarter, your portfolio or
// watchlist) with their counts, search, three sorts, Show more by 30, the presentation shown in place.
import { HeadFigures } from "../components/HeadFigures";
import { count } from "../lib/headFigures";
import { useEffect, useMemo, useRef, useState } from "react";
import { Link, useSearchParams } from "react-router";
import { useAuth } from "../lib/auth";
import { useDocTitle } from "../lib/title";
import { dateFormat } from "../lib/format";
import { Icon } from "../lib/icons";
import { useCalls, type CallList, type Has, type Scope, type Sort, type Tab } from "../lib/concalls";
import { FRESH_TIP, LEAD, NAV, SCOPES, SEARCH_PLACEHOLDER, SEARCH_PLACEHOLDER_PHONE, SORTS, UPCOMING_EMPTY } from "./content";
import { dayLabel, dayMissing, filterLocal, isFiltered, toDeckCall, type DeckCall, type Filters } from "./calls";
import { Tip, useNarrow } from "./parts";
import { ReadyToRead } from "./ReadyToRead";
import { CallsHeader, FilterBar } from "./FilterBar";
import { DeckWall } from "./DeckWall";
import { FilterBar as PhoneBar } from "../components/filterbar/FilterBar";
import { ListHead, SortList } from "../components/listpage/ListPage";
import { CallWindow } from "./CallWindow";
import { HelpSection } from "./HelpSection";
import "./deckwall.css";

/** The page's search description (the menu line, lib/nav.ts, says the same). */
export const SUBTITLE = "Earnings call investor presentations and AI summaries, and upcoming result meets.";
const SERVER_HAS: Has[] = ["ppt", "summary"];
const nf = (n: number) => n.toLocaleString("en-IN");
const readText = (iso: string | null | undefined) => (iso ? dateFormat({ day: "numeric", month: "short", hour: "numeric", minute: "2-digit" }).format(new Date(iso)) : null);

export function ConcallMonitorPage() {
  useDocTitle("Concall monitor", SUBTITLE);
  const { user } = useAuth();
  const [sp, setSp] = useSearchParams();
  const scope = (SCOPES.some(([k]) => k === sp.get("scope")) ? sp.get("scope") : "all") as Scope;
  const tab: Tab = sp.get("tab") === "upcoming" ? "upcoming" : "latest";
  const has = useMemo(() => (sp.get("has") || "").split(",").filter((h): h is Has => SERVER_HAS.includes(h as Has)), [sp]);
  const quarter = sp.get("quarter") || "", kind = sp.get("kind") || "";
  const sort = (SORTS.some(([k]) => k === sp.get("sort")) ? sp.get("sort") : "new") as Sort;
  const time = sp.get("time") === "1";
  const day = /^\d{4}-\d{2}-\d{2}$/.test(sp.get("day") || "") ? sp.get("day") : null;
  const [typed, setTyped] = useState(sp.get("q") || "");
  // below 761px the field is 16px (the site's no-zoom rule) and the pack's placeholder was cut ("…NSE syn"): a shorter one fits whole
  const phone = useNarrow(760);
  const [q, setQ] = useState(typed);

  const setParams = (patch: Record<string, string | null>) => {
    const n = new URLSearchParams(sp);
    for (const [k, v] of Object.entries(patch)) { if (v) n.set(k, v); else n.delete(k); }
    setSp(n, { replace: true });
  };
  const f: Filters = { q, kind, has, quarter, scope, time, day };
  const set = (p: Partial<Filters>) => {
    const out: Record<string, string | null> = {};
    if ("kind" in p) out.kind = p.kind || null;
    if ("has" in p) out.has = p.has && p.has.length ? SERVER_HAS.filter((k) => p.has!.includes(k)).join(",") : null;
    if ("quarter" in p) out.quarter = p.quarter || null;
    if ("scope" in p) out.scope = p.scope && p.scope !== "all" ? p.scope : null;
    if ("time" in p) out.time = p.time ? "1" : null;
    if ("day" in p) out.day = p.day || null;
    setParams(out);
  };
  const reset = () => { setTyped(""); setQ(""); setParams({ q: null, kind: null, has: null, quarter: null, scope: null, time: null, day: null }); };
  const first = useRef(true);
  useEffect(() => {
    if (first.current) { first.current = false; return; }
    const t = setTimeout(() => { setQ(typed); setParams({ q: typed.trim() || null }); }, 250);
    return () => clearTimeout(t);
  }, [typed]); // eslint-disable-line react-hooks/exhaustive-deps

  const r = useCalls({ scope, tab, q, has, quarter, kind, sort });
  const ready = useCalls({ scope: "all", tab: "latest", q: "", has: ["ppt", "summary"], quarter: "", kind: "", sort: "new" });
  const pages = useMemo(() => r.data?.pages ?? [], [r.data]);
  const d: CallList | undefined = pages[0];
  const items = useMemo(() => { const seen = new Set<string>(); return pages.flatMap((p) => p.items).filter((c) => !seen.has(c.id) && !!seen.add(c.id)).map(toDeckCall); }, [pages]);
  const readyCalls = useMemo(() => (ready.data?.pages[0]?.items ?? []).map(toDeckCall), [ready.data]);
  const visible = useMemo(() => filterLocal(items, { time, day }), [items, time, day]);
  const total = d?.total ?? 0;

  // "Show only this day" shows the whole day: the next pages load until every call of that day (the server's count) is on the page
  // (a day far down the list, from a shared address, is not chased page after page: past 8 pages Show more stays for the member to press)
  const missing = day && sort !== "az" ? dayMissing(day, items, d?.days) : 0;
  const autoLoad = missing > 0 && !!r.hasNextPage && (items.some((c) => c.date === day) || pages.length < 8);
  useEffect(() => {
    if (autoLoad && !r.isFetchingNextPage && !r.isFetchNextPageError) void r.fetchNextPage();
  }, [autoLoad, r.isFetchingNextPage, r.isFetchNextPageError]); // eslint-disable-line react-hooks/exhaustive-deps

  // the call window: the calls shown are its ← → order; a Ready to read call or another call of the company opens on its own
  const [selId, setSelId] = useState<string | null>(null);
  const [extra, setExtra] = useState<Record<string, DeckCall>>({});
  const opener = useRef<HTMLElement | null>(null);
  const ids = visible.map((c) => c.id);
  const idx = selId ? ids.indexOf(selId) : -1;
  const sel = selId ? visible.find((c) => c.id === selId) ?? readyCalls.find((c) => c.id === selId) ?? extra[selId] ?? null : null;
  const openCall = (id: string, el?: HTMLElement) => { if (el) opener.current = el; setSelId(id); };
  const close = () => {
    setSelId(null);
    const el = opener.current;
    // focus goes back to the card that opened the window (or the same call's card, if the list was drawn again meanwhile)
    if (el) setTimeout(() => { (el.isConnected ? el : [...document.querySelectorAll<HTMLElement>("[data-call]")].find((x) => x.dataset.call === el.dataset.call))?.focus(); }, 0);
  };
  const go = (step: number) => { const n = idx + step; if (idx >= 0 && n >= 0 && n < ids.length) setSelId(ids[n]); };
  useEffect(() => { setSelId(null); }, [tab]);

  const filtered = isFiltered(f);
  const counts = d && !d.signIn ? d.counts : null;
  const timeCount = items.filter((c) => !!c.time).length;
  const readAt = readText(d?.readAt ?? ready.data?.pages[0]?.readAt);
  const left = Math.max(0, total - items.length);
  const moreWord = sort === "az" ? "more" : tab === "upcoming" ? (sort === "old" ? "sooner" : "later") : sort === "old" ? "newer" : "older";

  let body;
  if (r.isPending) body = <div className="cdw-card cdw-empty" role="status">Loading the calls…</div>;
  else if (r.isError && !d) body = <div className="cdw-card cdw-empty" role="alert">The calls could not be loaded just now ({r.error.message}). <button type="button" className="cdw-link cdw-link--body" onClick={() => r.refetch()}>Try again</button></div>;
  else if (d?.signIn) body = <div className="cdw-card cdw-empty">{d.scopeNote} <Link className="cdw-link cdw-link--body" to="/login">Sign in</Link></div>;
  else if (d && tab === "upcoming" && !items.length && !filtered) body = (
    <div className="cdw-card cdw-empty">
      <strong>{UPCOMING_EMPTY.title}</strong>
      <span className="cdw-empty__text">{UPCOMING_EMPTY.text}</span>
      <button type="button" className="cdw-btn cdw-btn--sm cdw-btn--primary" onClick={() => setParams({ tab: null })}>{UPCOMING_EMPTY.action}</button>
    </div>);
  else if (d && !items.length) body = (
    <div className="cdw-card cdw-empty">{d.scopeNote || (q.trim() ? `No ${tab} call matches “${q.trim()}”.` : filtered ? "No calls match these filters." : "No calls in the filings of the last four months.")}
      {filtered ? <> <button type="button" className="cdw-link cdw-link--body" onClick={reset}>Clear filters</button></> : null}</div>);
  else if (d) body = (
    <>
      {!visible.length && (
        <div className="cdw-card cdw-empty">No call among the {nf(items.length)} loaded matches these filters{r.hasNextPage && !day ? "; Show more loads the next 30" : ""}.
          {" "}<button type="button" className="cdw-link cdw-link--body" onClick={reset}>Clear filters</button></div>
      )}
      <DeckWall calls={visible} selectedId={selId} onOpen={openCall} onOnlyDay={(k) => set({ day: k })} dayFiltered={!!day} days={time ? undefined : d.days} flat={sort === "az"} />
      {autoLoad && <p className="cdw-why" role="status">Loading the rest of this day’s calls…</p>}
      {(!day || (missing > 0 && !autoLoad)) && r.hasNextPage && (
        <div className="cdw-more">
          <button type="button" className="cdw-btn" onClick={() => r.fetchNextPage()} disabled={r.isFetchingNextPage}>
            {r.isFetchingNextPage ? "Loading…" : `Show more · ${nf(left)} ${moreWord} ${left === 1 ? "call" : "calls"}`}</button>
        </div>
      )}
      {r.isFetchNextPageError && <p className="cdw-why" role="alert">The next calls could not be loaded just now. The ones above stay; press Show more again.</p>}
    </>);

  // task #660 (F1): on a phone the first call comes on the first screen: title and count, one bar that stays, the calls; Ready to read follows them
  const list = useNarrow(720);
  const search = <div className="cdw-search" role="search" aria-label="Search calls">
          <Icon name="search" size={16} />
          <input id="cdw-q" className="cdw-input" type="search" aria-label="Search calls by company" placeholder={phone ? SEARCH_PLACEHOLDER_PHONE : SEARCH_PLACEHOLDER} value={typed} autoComplete="off"
            onChange={(e) => setTyped(e.target.value)} onKeyDown={(e) => { if (e.key === "Escape") setTyped(""); }} />
        </div>;
  const header = <CallsHeader tab={tab} onTab={(k) => setParams({ tab: k === "latest" ? null : k })} counts={counts} sort={sort} onSort={(s) => setParams({ sort: s === "new" ? null : s })}
            shown={items.length} total={d && !d.signIn ? total : 0} filtered={!!(q.trim() || kind || has.length || quarter || scope !== "all")}
            note={!d || d.signIn || !items.length ? null : day ? `Showing ${missing > 0 ? "" : "all "}${nf(visible.length)} ${visible.length === 1 ? "call" : "calls"} of ${dayLabel(day)}`
              : time ? `Showing the ${nf(visible.length)} of the ${nf(items.length)} loaded calls whose filing states a time` : null} />;
  const filters = <FilterBar f={f} facets={d?.facets} timeCount={timeCount} set={set} reset={reset} signedIn={!!user} />;
  const nOn = (q.trim() ? 1 : 0) + (kind ? 1 : 0) + has.length + (quarter ? 1 : 0) + (scope !== "all" ? 1 : 0) + (time ? 1 : 0) + (day ? 1 : 0);
  const callWindow = sel && (
        <CallWindow call={sel} position={idx >= 0 ? idx + 1 : 1} total={idx >= 0 ? ids.length : 1} onPrev={() => go(-1)} onNext={() => go(1)} onClose={close}
          onOpenOther={(o) => { setExtra((x) => ({ ...x, [o.id]: o })); setSelId(o.id); }} />
      );
  if (list) return (
    <div className="page ccm ui-page cdw">
      <div className="cdw-main lp660-calls">
        <ListHead title="Concall monitor" about={`${LEAD} ${FRESH_TIP}`} line={<span role="status">{d && !d.signIn ? `${nf(day || time ? visible.length : total)} ${tab === "upcoming" ? "upcoming " : ""}calls` : "The calls"} · {SORTS.find(([k]) => k === sort)![1].toLowerCase()}{readAt ? ` · read ${readAt}` : ""}</span>} />
        <PhoneBar id="calls" nOn={nOn} pills={[]} canReset={nOn > 0} onReset={reset} row={<div className="cdw lp660-in">{search}{header}{filters}</div>}
          list={{ show: d && !d.signIn ? `Show ${nf(total)} calls` : "Show the calls", sort: <SortList plain value={sort} dir="desc" onPick={(v) => setParams({ sort: v === "new" ? null : v })} items={SORTS.map(([v, label]) => ({ v, label }))} /> }} />
        {body}
        <ReadyToRead calls={readyCalls} onOpen={openCall} />
        <HelpSection readAt={readAt} source={d?.source ?? null} disclaimer={d?.disclaimer ?? null} />
      </div>
      {callWindow}
    </div>);

  return (
    <div className="page ccm ui-page cdw">
      <div className="cdw-island">
        <nav className="cdw-nav" aria-label="Results and news">
          {NAV.map(([l, to]) => {
            const on = to === "/concalls";
            return on ? <span key={to} className="cdw-nav__link is-on" aria-current="page">{l}</span> : <Link key={to} className="cdw-nav__link" to={to}>{l}</Link>;
          })}
        </nav>
        {search}
      </div>

      <div className="cdw-main">
        <section className="cdw-intro">
          <Tip focusable text={FRESH_TIP}>
            <span className="cdw-fresh"><span className="cdw-live" aria-hidden="true" /><span className="cdw-num">Read from NSE filings · {readAt ?? "time of reading not recorded"}</span></span>
          </Tip>
          <h1 className="ui-title cdw-h1">Concall monitor</h1>
          <p className="cdw-lead">{LEAD}</p>
          <HeadFigures items={[{ label: "Calls read", value: count(ready, (x) => x.pages[0]?.counts?.latest) }, { label: "Upcoming", value: count(ready, (x) => x.pages[0]?.counts?.upcoming) }]} />{/* task #660 (G4): every call, whatever the search under it says */}
        </section>

        <ReadyToRead calls={readyCalls} onOpen={openCall} />

        <section aria-labelledby="cdw-wall-h">
          {header}
          {filters}
          {body}
        </section>

        <HelpSection readAt={readAt} source={d?.source ?? null} disclaimer={d?.disclaimer ?? null} />
      </div>

      {callWindow}
    </div>
  );
}
