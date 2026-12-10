// Sector Rotation (/sectors/rotation), developer file 31 (task #332, 23 Nov 2026), made simpler by developer file 43 (task #449, 28 Nov 2026). Simple view: the header
// (the yardstick as one line, the wallet key, the ⋯ menu with How to read, What the labels mean and Words on this page), the step bar (1 Today → 2 Your sectors ·
// GO DEEPER · 3 All sectors → 4 What changed → 5 Ranking checks → 6 Inside a sector; one section at a time, or All sections), each step ending with its previous
// and next row. Full table view: one box (1 Ranking · 2 Six months of ranks · 3 12-week change · 4 May change next week). ?show=sectors|industries, ?view=full and
// &tab= (box 1's open tab); each box remembers its tab for the member. Every figure is the server's (GET /api/rotation, /api/sectors, /api/sectors/membership,
// /api/search/quotes, /api/results/quarter?view=industries, /api/sectors/<slug>, /api/prism/scores). Describes how groups have done against the average group;
// never advice.
import { useEffect, useMemo, useRef, useState, type ReactNode } from "react";
import { SectorGoldOnly } from "../components/sectors/SectorGoldOnly";
import { useSearchParams } from "react-router";
import { useQueries, useQuery } from "@tanstack/react-query";
import { useDocTitle } from "../lib/title";
import { useAuth } from "../lib/auth";
import { usePortfolio } from "../lib/portfolio";
import { shortName } from "../lib/companyLabel";
import { useWatchlist } from "../lib/watchlist";
import { ApiError, apiGet, useQuotesFor } from "../lib/api";
import { failureText, useRotationMap } from "../lib/rotation";
import { useSectorBoard, type GroupRow, type IndustryPage } from "../lib/sectors";
import { sectorsIn, short } from "../lib/pulsePack";
import { fullCards, gw, mayMoveRows, movedRows } from "../lib/rotationPack";
import { BOX_TABS, firstVisit, mineOf, openTab, readTab, saveTab, type BoxId, type MemberShares } from "../lib/rotation332";
import { forYou, newSteps, sectorsFact, seenFromPrefs, seenKey, stepsFor, valueBasis, withSeen, type StepId } from "../lib/rotation449";
import { sharesBody } from "../lib/myInvest";
import { prefs, usePrefs } from "../lib/prefs";
import { installEvenGaps } from "../lib/rotationGaps";
import { TOP_BARS, installStickyHeads } from "../lib/stickyHeads";
import { TabGroup } from "../components/TabGroup";
import { FullBar } from "../components/sectors/pack/FullParts";
import { SpxHeads, StepNumber } from "../components/sectors/pack/SecHead";
import { AlertBell } from "../components/sectors/pack/SectorAlert";
import { Blank } from "../components/sectors/Parts";
import { SectorKindWords, Tip } from "../components/sectors/pack/Common";
import { PackHead, type View } from "../components/sectors/pack/PulseHead";
import { RotationGuide } from "../components/sectors/pack/Guide";
import { AheadRot, ChangedRot, FourBoxes, MapRot, MayMoveRot, RankMovesRot, ROT_WORDS } from "../components/rotation/pack/RotationSimple";
import { RankingRot, SixMonthRanks, TwelveWeeks } from "../components/rotation/pack/RotationTable";
import { Inside, PriceResults, TodayNew, WhatNextCards, YourNew, hoverCard } from "../components/rotation/pack/Rotation332";
import { AllAlert, ForYouCard, LabelsCard, MoreMenu, StepBar, StepFoot, TtkPill, Wallet, type ShareInfo } from "../components/rotation/pack/Rotation449";
import type { Step as StepT } from "../lib/rotation449";
import "../styles/sectors.css";
import "../styles/sectors-pack.css";
import "../styles/rotation-pack.css";
import "../styles/sector-pages.css";
import "../styles/rotation-332.css";
import "../styles/rotation-449.css";
import "../styles/sectors-premium.css";   // task #537 (dev-47 4.4): the pages' design system, after every sheet it adjusts
import "../styles/sectors-premium-4.4.2.css";   // task #542 (R10): the team's patch 4.4.2 (pinned Sector and Alert backgrounds, Sector column 200 px, phone cards, Today in one minute under 960 px)
import { showQuery, type Show } from "../lib/sectors";
import { useStuckBand } from "../lib/stuckBand";
import { tw, useShow, useShowWords } from "../lib/groupWords";
import { rw, rwCards } from "../lib/rotationWords";
import { useBaskets } from "../lib/query";
import { dotRadius, dotSub, isSet, listNotes, pageNote, pickFrom, setInsight, setWords, stockAxes, useListSet, useSizeSet, type MapSet, type SetRow } from "../lib/p2rotation";
import { MapNotes, NoStocks, OnMap, type ListOption } from "../components/p2/rotation/OnMap";
import type { MapP2 } from "../components/rotation/pack/RotationSimple";
import type { RotationMap, RotationRow } from "../lib/rotation";

const TITLE = "Sector Rotation";
const DESC = ("Money moves from one industry to another over months. This page shows which industries are leading the market, which are falling behind, and which are changing places.");   // the page's search description
const HEAD_DESC = ("Which industries lead the market, which lag, and which are changing places over the months.");   // the header's one line (founder, 22 Nov 2026)
const WEEKDAY = ["Sun", "Mon", "Tue", "Wed", "Thu", "Fri", "Sat"];

/** The yardstick (fault 2, confirmed in the code): both views measure against the Industries view's average group. Task #449 (01 §2): the side box is one line
 *  under the page's facts; its i keeps the side box's own explanation. */
function YardLine({ n, show, groups }: { n: number; show: Show; groups: number | null }) {
  const text = show === "sectors"
    ? `The yardstick: the average group. The same as in the Industries view: ${groups != null ? `all ${groups} industry groups counted equally` : "the industry groups counted equally"}. Each sector is measured against it, so a sector's figures and an industry's figures can be compared directly. Every figure on this page says how far a sector is ahead of (+) or behind (−) this average.`
    : `The yardstick: the average group. Every group (an NSE industry, or a sector group of small industries) is measured against it: all ${n} groups counted equally, so a large one does not count for more than a small one. Every figure on this page says how far an industry is ahead of (+) or behind (−) this average.`;
  return <p className="r49-ml"><b>The yardstick:</b> The average group<Tip text={text} label="About “The yardstick”" /></p>;
}

/** One box's open tab: the address for box 1 (&tab=), the member's last tab for each box, tab 1 on a first visit. */
function useBoxTab(box: BoxId, params: URLSearchParams, setParams: (p: URLSearchParams, o?: { replace?: boolean }) => void) {
  const [tab, setTab] = useState(() => openTab(box, params.get("tab"), readTab(box)));
  const pick = (t: string) => {
    setTab(t); saveTab(box, t);
    if (box === "all") { const p = new URLSearchParams(params); if (t === BOX_TABS.all[0]) p.delete("tab"); else p.set("tab", t); setParams(p, { replace: true }); }
  };
  return [tab, pick] as const;
}

/** One step of the Simple view: shown alone (one section at a time) or with the others (All sections); its previous and next row at the end. */
function Step({ id, all, cur, steps, go, children }: { id: StepId; all: boolean; cur: StepId; steps: StepT[]; go: (s: StepId) => void; children: ReactNode }) {
  const [el, setEl] = useState<HTMLDivElement | null>(null);
  const n = steps.findIndex((s) => s.id === id) + 1;   // task #537 (J1): the step's number first in its first section's title
  return <div className="r49-step" data-r49-step={id} id={`r49-${id}`} hidden={!all && cur !== id} ref={setEl}>{children}{n > 0 && <StepNumber box={el} n={n} />}{!all && <StepFoot steps={steps} id={id} onGo={go} />}</div>;
}

const ss = { get: (k: string) => { try { return sessionStorage.getItem(k); } catch { return null; } }, set: (k: string, v: string) => { try { sessionStorage.setItem(k, v); } catch { /* private mode */ } } };

/** The page, with the sector pages' note kinds (Heads-up, Worth watching: dev-47 G7, task #537). */
export function SectorRotationPage() {
  return <SectorGoldOnly title={TITLE} description={HEAD_DESC}><SectorKindWords><SectorRotationBody /></SectorKindWords></SectorGoldOnly>;
}
function SectorRotationBody() {
  useDocTitle(TITLE, rw(DESC));
  const [params, setParams] = useSearchParams();
  const view: View = params.get("view") === "full" ? "full" : "simple";
  const setView = (v: View) => { const p = new URLSearchParams(params); if (v === "full") p.set("view", "full"); else p.delete("view"); setParams(p, { replace: true }); };
  const { show, setShow, ready, pending } = useShow();
  useShowWords(show);
  const sectors = show === "sectors";
  const q = useRotationMap(show, ready), bq = useSectorBoard(show, ready);
  const indRot = useRotationMap("industries", ready && sectors);      // the yardstick's own count of industry groups
  const { user } = useAuth();
  const held = usePortfolio().holdings, wl = useWatchlist();
  // the Gold check of 29 Nov 2026: the member's shares (owned not false, as before), less any sold in full, each with its quantity exactly as /my-investments
  // reads it (lib/myInvest sharesBody): what is left of its buys, first in, first out; none for a name added without a quantity (kept as 1 share, not owned)
  const book = useMemo(() => sharesBody(held).shares, [held]);
  const heldSyms = useMemo(() => { const left = new Set(book.map((x) => x.symbol)); return [...new Set(held.filter((x) => x.owned !== false).map((x) => x.symbol.toUpperCase()))].filter((s) => left.has(s)).sort(); }, [held, book]);
  const watchSyms = useMemo(() => [...new Set(wl.lists.flatMap((l) => l.symbols.map((s) => s.toUpperCase())))].sort(), [wl]);
  const key = [...new Set([...heldSyms, ...watchSyms])].sort().join(",");
  const mem = useQuery<{ groups: Record<string, { slug: string }> }, ApiError>({ queryKey: ["sectors", "membership", key, show], queryFn: () => apiGet(`/api/sectors/membership?symbols=${encodeURIComponent(key)}` + showQuery(show, false)), enabled: key.length > 0, staleTime: 3_600_000, retry: false });
  const ms: MemberShares = useMemo(() => {
    const g = mem.data?.groups ?? {}, hm = new Map<string, string[]>(), wm = new Map<string, string[]>();
    const add = (m: Map<string, string[]>, sym: string) => { const s = g[sym]?.slug; if (s) m.set(s, [...(m.get(s) ?? []), sym]); };
    heldSyms.forEach((s) => add(hm, s)); watchSyms.forEach((s) => add(wm, s));
    return { held: hm, watched: wm };
  }, [mem.data, heldSyms, watchSyms]);
  const mine = useMemo(() => mineOf(ms), [ms]);
  const wal = useMemo(() => new Set(ms.held.keys()), [ms]);           // task #449 (04 §1): the wallet marks only the groups the member holds shares in
  const watchedOnly = useMemo(() => new Set([...ms.watched.keys()].filter((s) => !ms.held.has(s))), [ms]);
  const pulse = useMemo(() => new Map<string, GroupRow>((bq.data?.rows ?? []).map((r) => [r.slug, r])), [bq.data]);
  // 06: each share counts as quantity × last close, only with a real quantity and a last close (lib/rotation449 valueBasis); never a made-up 1 share
  const quotes = useQuotesFor(heldSyms);
  const basis = useMemo(() => {
    const price = quotes.data ? new Map((quotes.data.rows ?? []).flatMap((r) => (typeof r[1] === "number" ? [[String(r[0]).toUpperCase(), r[1]] as [string, number]] : []))) : null;
    const g = mem.data ? new Map(Object.entries(mem.data.groups).flatMap(([s, x]) => (x?.slug ? [[s.toUpperCase(), x.slug] as [string, string]] : []))) : null;
    const mineSet = new Set(heldSyms);
    return valueBasis(book.filter((x) => mineSet.has(x.symbol)), g, price);
  }, [quotes.data, book, heldSyms, mem.data]);
  const value = basis.value;
  // 04 §2: the member's shares' peer labels, from each of their groups' stock lists (the same answers Inside a sector reads)
  const slugs = useMemo(() => [...mine].sort(), [mine]);
  const pages = useQueries({ queries: slugs.map((s) => ({ queryKey: ["sector", s, sectors ? "sectors" : "industries"], queryFn: () => apiGet<IndustryPage>(`/api/sectors/${encodeURIComponent(s)}` + showQuery(show)), staleTime: 300_000, retry: false })) });
  const peerSig = pages.map((p) => p.dataUpdatedAt).join(",");
  const peers = useMemo(() => {
    const out = new Map<string, string | null>();
    pages.forEach((p) => (p.data?.stocks ?? []).forEach((s) => out.set(s.symbol.toUpperCase(), s.peer_label ?? null)));
    return out;
  }, [peerSig]);   // eslint-disable-line react-hooks/exhaustive-deps
  // task #537 (J4): your own shares show the ticker only, with the company's short name on hover, from the same stock lists
  const names = useMemo(() => {
    const out = new Map<string, string>();
    pages.forEach((p) => (p.data?.stocks ?? []).forEach((s) => { const n = shortName(s.name); if (n && n.toUpperCase() !== s.symbol.toUpperCase()) out.set(s.symbol.toUpperCase(), n); }));
    return out;
  }, [peerSig]);   // eslint-disable-line react-hooks/exhaustive-deps
  const shareInfo = useMemo(() => new Map([...ms.held].map(([k, v]) => [k, v.map((sym): ShareInfo => ({ sym, peer: peers.get(sym) ?? null }))])), [ms, peers]);
  const [whyOpen] = useState(firstVisit);
  const [allTab, setAllTab] = useBoxTab("all", params, setParams), [chgTab, setChgTab] = useBoxTab("chg", params, setParams);
  const [chkTab, setChkTab] = useBoxTab("chk", params, setParams), [fullTab, setFullTab] = useBoxTab("full", params, setParams);
  // L3: a link to a row of the ranking (an industry chosen in an opened sector) shows the Ranking view
  const openAsked = params.get("open");
  useEffect(() => { if (openAsked && fullTab !== "ranking") setFullTab("ranking"); }, [openAsked]);   // eslint-disable-line react-hooks/exhaustive-deps
  const m = q.data;
  useEffect(() => { document.documentElement.style.setProperty("--pzn-stick", "70px"); }, []);
  // task #449 (03 §1, §4): every table keeps even gaps between its columns, and a long table's header row stays in view under the bars stuck at the top
  // (the site header, the step bar and a box's tab bar), with the company report's mechanism (lib/stickyHeads.ts)
  const pageRef = useRef<HTMLDivElement>(null);
  const ready449 = !!q.data;
  useEffect(() => (ready449 && pageRef.current ? installEvenGaps(pageRef.current, "table:not(.r49-yt)") : undefined), [ready449]);
  useEffect(() => (ready449 && pageRef.current ? installStickyHeads(pageRef.current, "table", `${TOP_BARS}, .r49-barslot, .sx-bar-stick`) : undefined), [ready449]);
  const d = m?.date ? new Date(m.date + "T00:00:00Z") : null;
  const unranked = m?.rows.filter((r) => r.rank == null).map((r) => short(r.name)) ?? [];
  const nRanked = m?.rows.filter((r) => r.rank != null).length ?? 0;
  const nShares = heldSyms.length + watchSyms.length;
  const [ask, setAsk] = useState<string | null>(null);
  // the facts: a fact that comes after an i button starts its own line (01 §2); "22 NSE sectors, 3 too small to rank" from the feed (05 §1)
  const meta = m ? <>
    {/* task #537 (T8): one fact per line, never broken inside; the date is a <time> */}
    <p className="r49-ml">Updated after the weekly close, <time className="spx-date" dateTime={m.date}>{d ? `${WEEKDAY[d.getUTCDay()]} ${m.date_label ?? m.date}` : m.date}</time></p>
    <p className="r49-ml">{sectors ? sectorsFact(nRanked, Math.max(0, sectorsIn(bq.data) - nRanked)) : `${gw(nRanked)} ranked`}<Tip label="About “ranked”" text={rw("Each week every industry with a full year of readings is ranked, 1 the strongest. One with less has a box (it has the 6-month and 1-month readings) but no rank yet.") + (sectors ? " NSE has 22 sectors; the ones with too few actively traded stocks for a steady reading are too small to rank." : "")} /></p>
    {unranked.length > 0 && <p className="r49-ml">{unranked.join(", ")} {unranked.length === 1 ? "has" : "have"} a box but no rank yet: a rank needs a full year of readings.</p>}
    <YardLine n={m.rows.length} show={show} groups={indRot.data?.rows.length ?? null} />
    {wal.size > 0 && <p className="r49-ml r49-key"><Wallet spoken /> marks {sectors ? "a sector" : "a group"} or a stock you hold shares in</p>}
  </> : null;
  const disclaimer = m ? tw(`Describes past prices of NSE industry groups against the average group; not a forecast and not a recommendation to buy, sell or hold any security. NSE daily data, equal-weighted industry groups, the same counted stocks as Sector Pulse. Data as of ${d ? `${WEEKDAY[d.getUTCDay()]} ${m.date_label ?? m.date}` : m.date}, after the close.`) : "";
  const allName = sectors ? "All sectors" : "All groups";                  // 05 §1: never "19 sectors" for NSE's sectors
  const hover = m ? hoverCard(m, pulse, mine, watchedOnly) : undefined;

  // ---------------------------------------------------------------------------------------------- task #632, Phase 2 pack 02: Company size and My stocks on the map
  // The "On the map" row appears only when GET /api/rotation?show=size answers with rows (the p2_rotation_sets switch on); otherwise the map is the live map.
  // Sectors and Industries in it are the header's Show switch (one state, both ways); Company size and My stocks leave the header as it is.
  const [mapSet, setMapSet] = useState<"size" | "list" | null>(null);
  const [pickKey, setPickKey] = useState<string | null>(null);
  const sizeQ = useSizeSet(!!m && view === "simple");
  const setsOn = isSet(sizeQ.data) && sizeQ.data.rows.length > 0;
  const basketsQ = useBaskets(setsOn && !!user && mapSet === "list");
  const lists = wl.lists.filter((l) => l.symbols.length > 0), baskets = basketsQ.data?.baskets ?? [];
  const options: ListOption[] = [{ key: "portfolio:all", label: "Portfolio · All accounts" }, ...wl.lists.map((l) => ({ key: `watchlist:${l.id}`, label: `Watchlist · ${l.name}` })),
    ...baskets.map((b) => ({ key: `basket:${b.id}`, label: `Basket · ${b.name}` }))];
  // Portfolio first (most people ask this first); with no holdings, the first watchlist with stocks, then the first basket
  const pick = pickKey ?? (heldSyms.length ? "portfolio:all" : lists[0] ? `watchlist:${lists[0].id}` : baskets[0] ? `basket:${baskets[0].id}` : "portfolio:all");
  const onlyBaskets = heldSyms.length === 0 && lists.length === 0, nothing = onlyBaskets && baskets.length === 0 && !basketsQ.isLoading;
  const listQ = useListSet(pickFrom(pick), setsOn && !!user && mapSet === "list" && !nothing && !(onlyBaskets && basketsQ.isLoading));   // no holdings or lists: the baskets decide the default first
  const onMapSet = (k: MapSet) => { if (k === "sectors" || k === "industries") { setMapSet(null); if (k !== show) setShow(k); } else setMapSet(k); };
  const onHeaderShow = (s2: Show) => { setMapSet(null); setShow(s2); };
  const asOfOf = (x: { date: string; date_label?: string }) => { const dd = new Date(x.date + "T00:00:00Z"); return `${WEEKDAY[dd.getUTCDay()]} ${x.date_label ?? x.date}`; };
  let p2: MapP2 | undefined, mapOf: RotationMap | undefined = m, setNote: string | null = null;
  if (m && setsOn) {
    const onMap = <OnMap set={mapSet ?? show} onSet={onMapSet} options={user && !nothing ? options : []} pick={pick} onPick={setPickKey} />;   // no lists to choose from: no Show menu, just the one line
    if (mapSet === "size" && isSet(sizeQ.data)) {
      const sm = sizeQ.data, w = setWords("size", false);
      p2 = { onMap, set: { words: w, label: (n) => n, sub: (r) => dotSub(r as SetRow, "size", false), cards: setInsight(sm.rows, "size", (r) => r.name) } };
      mapOf = sm as unknown as RotationMap;
      setNote = pageNote(w, asOfOf(sm));
    } else if (mapSet === "list") {
      const portfolio = pickFrom(pick).kind === "portfolio", w = setWords("list", portfolio);
      const lm = isSet(listQ.data) ? listQ.data : null;
      const label = (n: string) => shortName(n) || n;
      if (!user) p2 = { onMap, empty: { title: w.title, sub: w.sub, help: w.help, body: <NoStocks signedIn={false} /> } };
      else if (nothing) p2 = { onMap, empty: { title: w.title, sub: w.sub, help: w.help, body: <NoStocks signedIn /> } };
      else if (!lm) p2 = { onMap, empty: { title: w.title, sub: w.sub, help: w.help, body: <NoStocks signedIn why={listQ.isError ? "Your stocks could not be read just now. Try again in a minute." : "Working out where your stocks stand…"} /> } };
      else if (!lm.rows.length) p2 = { onMap, empty: { title: w.title, sub: w.sub, help: w.help, body: <><NoStocks signedIn why={lm.list?.companies ? "None of the stocks in this list has enough price history for the map yet. Choose another list in Show." : portfolio ? undefined : "This list has no stocks yet. Choose another list in Show."} /><MapNotes lines={listNotes(lm, portfolio)} /></> } };
      else {
        p2 = { onMap, set: {
          words: w, label, sub: (r) => dotSub(r as SetRow, "list", portfolio), radius: portfolio ? (r) => dotRadius((r as SetRow).weight_pct) : undefined,
          axes: (pts) => stockAxes(pts.flatMap((q) => [q.x, ...q.path.map((z) => z[0])]), pts.flatMap((q) => [q.y, ...q.path.map((z) => z[1])])),
          href: (r: RotationRow) => ((r as SetRow).symbol ? `/stocks/${encodeURIComponent((r as SetRow).symbol!)}` : null),
          cards: setInsight(lm.rows, "list", (r) => label(r.name)), notes: <MapNotes lines={listNotes(lm, portfolio)} />,
        } };
        mapOf = lm as unknown as RotationMap;
      }
      if (lm) setNote = pageNote(w, asOfOf(lm));
    } else p2 = { onMap };
  }
  const mapKey = mapSet ? `${mapSet}:${mapSet === "list" ? pick : ""}` : "live";
  const shownDisclaimer = setNote && allTab === "map" && view === "simple" ? setNote : disclaimer;
  const bell = (r: { slug: string; name: string }) => <AlertBell slug={r.slug} name={short(r.name)} compact />;
  const more = m ? <MoreMenu ask={ask} onAsked={() => setAsk(null)} items={[
    { key: "guide", label: "How to read and use this page", content: <RotationGuide inPanel ranked={nRanked} yardstick={sectors ? indRot.data?.rows.length ?? null : m.rows.length} sectors={sectors} /> },
    { key: "labels", label: "What the labels mean", content: <LabelsCard sectors={sectors} /> },
    { key: "words", label: "Words on this page", content: <dl className="sp-words">{ROT_WORDS.map(([t, x]) => <div key={t}><dt>{rw(t)}.</dt><dd>{rw(x)}</dd></div>)}</dl> },
  ]} /> : null;

  // ---------------------------------------------------------------------------------------------- the steps (01 §1)
  const steps = stepsFor(sectors, nShares > 0);
  const stepKey = `rp449:step:${show}`, allKey = `rp449:all:${show}`;
  const [curRaw, setCur] = useState<StepId>(() => (ss.get(stepKey) as StepId) || "today");
  const [all, setAll] = useState(() => ss.get(allKey) === "1");
  useEffect(() => { setCur((ss.get(stepKey) as StepId) || "today"); setAll(ss.get(allKey) === "1"); }, [show]);   // eslint-disable-line react-hooks/exhaustive-deps
  const cur: StepId = steps.some((s) => s.id === curRaw) ? curRaw : "today";
  // 01 §1, saving it: a member's seen steps are kept in prefs.viewsSeen (their account); a visitor's for the browser session
  const sk = m ? seenKey(sectors, m.date) : "";
  const viewsSeen = usePrefs().viewsSeen;
  const [visitorSeen, setVisitorSeen] = useState<Set<StepId>>(new Set());
  useEffect(() => { setVisitorSeen(new Set(JSON.parse(ss.get(sk) || "[]") as StepId[])); }, [sk]);
  const seen = user && m ? seenFromPrefs(viewsSeen, sectors, m.date) : visitorSeen;
  const markSeen = (ids: StepId[]) => {
    if (!sk || !m) return;
    if (user) { const next = withSeen(prefs.get().viewsSeen, sectors, m.date, ids); if (next.length !== prefs.get().viewsSeen.length || next.some((x, i) => x !== prefs.get().viewsSeen[i])) prefs.set({ viewsSeen: next }); return; }
    const n = new Set([...visitorSeen, ...ids]); setVisitorSeen(n); ss.set(sk, JSON.stringify([...n]));
  };
  const fresh = m ? newSteps(m, wal) : new Set<StepId>();
  const dots = new Set([...fresh].filter((x) => !seen.has(x) && !(x === cur && !all) && steps.some((s) => s.id === x)));
  useEffect(() => { if (m && view === "simple") markSeen(all ? steps.map((s) => s.id) : [cur]); }, [cur, all, sk, view]);   // eslint-disable-line react-hooks/exhaustive-deps
  const bar = useRef<HTMLDivElement>(null);
  useStuckBand(bar, "spx-stuck", [!!m, view]);   // task #625: once stuck under the site header, a solid band fills the gap above the bar and round the pill (the bar comes with the map)
  const go = (id: StepId) => {
    setCur(id); ss.set(stepKey, id);
    requestAnimationFrame(() => {
      if (all) { document.querySelector(`[data-r49-step="${id}"]`)?.scrollIntoView({ block: "start" }); return; }
      const b = bar.current; if (b && b.getBoundingClientRect().top < 0) b.scrollIntoView({ block: "start" });   // back to the bar when the page was below it
    });
  };
  const flipAll = () => { const v = !all; setAll(v); ss.set(allKey, v ? "1" : "0"); };
  const sp = { all, cur, steps, go };

  const f = m ? forYou(m, wal, value) : null;
  // task #537 (T1): For you this week is the left half of Today; with no shares, Today shows the market alone, then one invitation
  const you = m && wal.size > 0 && f ? <ForYouCard f={f} m={m} pulse={pulse} shares={shareInfo} nShares={heldSyms.length} sectors={sectors} basis={basis} onAll={() => go("yours")}
    alert={<AllAlert slugs={[...wal].sort()} signedIn={!!user} sectors={sectors} />} /> : null;

  return (
    <SpxHeads.Provider value={true}><div ref={pageRef} className={"wrap sx sp rp sx-new r49" + (m && view === "full" ? " spx-fullbar-on" : "")} data-testid="sector-rotation">
      <PackHead page="rotation" title={TITLE} desc={rw(HEAD_DESC)} meta={meta} view={view} onView={setView} industries={m?.rows ?? []} show={show} onShow={setsOn ? onHeaderShow : setShow} findHint={sectors ? "A sector, e.g. Healthcare" : "An industry, e.g. Banks"} side={null} more={more} />
      {pending && show === "industries" && <p className="sp-note sp-pending">{pending}</p>}
      {(q.isLoading || !ready) && <div className="sx-skel sp-sec" role="status" aria-label="Loading the rotation readings" />}
      {q.isError && <div className="sp-sec"><Blank title={sectors ? "The Sectors view is not available right now" : "Sector Rotation is not available right now"} reason={failureText(q.error)}>
        <button type="button" className="btn" onClick={() => q.refetch()}>Try again</button>{sectors && <button type="button" className="btn" onClick={() => setShow("industries")}>Show industries</button>}</Blank></div>}
      {m && view === "simple" && <>
        <div ref={bar} className="r49-barslot"><StepBar steps={steps} cur={cur} all={all} dots={dots} onGo={go} onAll={flipAll} /></div>
        <Step {...sp} id="today"><TodayNew m={m} mine={mine} pulse={pulse} you={you} sectors={sectors} noShares={nShares === 0} signedIn={!!user} share={f?.share} onLabels={() => setAsk("labels")} onFour={() => { go("all"); setAllTab("four"); }} /></Step>
        {nShares > 0 && <Step {...sp} id="yours"><YourNew m={m} ms={ms} pulse={pulse} signedIn={!!user} sectors={sectors} whyOpen={whyOpen} peers={peers} share={f?.share ?? new Map()} total={{ held: heldSyms.length, watched: watchSyms.length }} count={{ value, held: ms.held, none: basis.none, peers, basis }} names={names} /></Step>}
        <Step {...sp} id="all"><div className="sx-box" data-box="all" id="sx-all">
          <TabGroup inHead className="sx-bar" title={allName} noun="ways to look" hint="press one" label={allName} next={false} value={allTab} onChange={setAllTab} views={[
            { key: "four", label: "Four boxes", content: <FourBoxes m={m} mine={mine} wal={wal} /> },
            { key: "map", label: "Map", content: p2 ? <MapRot key={mapKey} m={mapOf ?? m} mine={mine} pulse={pulse} watched={watchedOnly} cards={1} hover={hover} p2={p2} /> : <MapRot m={m} mine={mine} pulse={pulse} watched={watchedOnly} cards={1} hover={hover} /> },
            { key: "ahead", label: "Who is ahead", content: <AheadRot m={m} cards={2} wal={wal} /> },
            { key: "moves", label: "Rank moves", content: <RankMovesRot m={m} mine={mine} cards={1} wal={wal} /> },
          ]} />
        </div></Step>
        <Step {...sp} id="chg"><div className="sx-box" data-box="chg" id="sx-chg">
          <TabGroup inHead className="sx-bar" title="What changed" noun="tabs" hint="this week and next · Press one" label="What changed" next={false} value={chgTab} onChange={setChgTab} views={[
            { key: "changed", label: "Changed this week", note: String(movedRows(m).length), content: <ChangedRot m={m} mine={mine} pulse={pulse} wal={wal} sectors={sectors} /> },
            { key: "next", label: "May change next week", note: String(mayMoveRows(m).length), content: <MayMoveRot m={m} mine={mine} pulse={pulse} why={false} wal={wal} sectors={sectors} /> },
          ]} />
        </div></Step>
        <Step {...sp} id="chk"><div className="sx-box" data-box="chk" id="sx-chk">
          <TabGroup inHead className="sx-bar" title="Two checks on the ranking" noun="checks" hint="press one" label="Two checks on the ranking" next={false} value={chkTab} onChange={setChkTab} views={[
            { key: "results", label: "Against results", content: <PriceResults m={m} mine={mine} sectors={sectors} wal={wal} /> },
            { key: "next", label: "What happened next", content: <WhatNextCards m={m} sectors={sectors} /> },
          ]} />
        </div></Step>
        <Step {...sp} id="inside"><Inside m={m} held={[...ms.held.keys()]} watched={[...ms.watched.keys()]} pulse={pulse} sectors={sectors} syms={new Set(heldSyms)} /></Step>
      </>}
      {m && view === "full" && <>
        <div className="r49-fullttk"><TtkPill items={rwCards(fullCards(m).slice(0, 2))} /></div>
        {/* task #537 T (G5): the full table's views as the page's bar, the same bar as the Simple view's; the view tabs leave the section header */}
        <FullBar rot target="sx-full" cur={fullTab} onPick={setFullTab} views={[{ key: "ranking", label: "Ranking" }, { key: "six", label: "Six months of ranks" }, { key: "twelve", label: "12-week change" }, { key: "next", label: "May change next week", count: mayMoveRows(m).length }]} />
        <div className="sx-box sx-box-full" data-box="full" id="sx-full">
          <TabGroup inHead className="sx-bar sx-bar-stick" title={sectors ? "Every ranked sector, every number" : `All ${m.rows.length} groups, every number`} noun="tables" hint="press one" label="Full table" next={false} value={fullTab} onChange={setFullTab} views={[
            { key: "ranking", label: "Ranking", content: <RankingRot m={m} mine={mine} pulse={pulse} bell={bell} wal={wal} /> },
            { key: "six", label: "Six months of ranks", content: <SixMonthRanks m={m} /> },
            { key: "twelve", label: "12-week change", content: <TwelveWeeks m={m} mine={mine} wal={wal} /> },
            { key: "next", label: "May change next week", note: `(${mayMoveRows(m).length})`, content: <MayMoveRot m={m} mine={mine} pulse={pulse} wal={wal} sectors={sectors} why={false} /> },
          ]} />
        </div>
      </>}
      {m && <p className="sp-disclaimer">{shownDisclaimer}</p>}
    </div></SpxHeads.Provider>
  );
}
