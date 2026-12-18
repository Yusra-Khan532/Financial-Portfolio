// Task #727 (Chinmay Jain, 14 Dec 2026, word for word: "make these UI changes in news filing section / we need to add bear and bull in this and
// remove it from IPO section and add here", with the team's "News & filings" pack, finlit-news-filings-handoff.zip): /news rebuilt to the pack's
// "A · Briefing" design, and the IPO section's "Bulk & block deals" (the team's "bear and bull": the pack moves exactly that view off /ipo, DATA-CONTRACT §3
// "Remove that tab from /ipo") moved here as the pack's Bulk & block deals desk.
//   Desks (the address keeps the desk: /news, /news?desk=news): Filings · Market news. Task #751 E1 (Chinmay Jain, 16 Dec 2026, the change spec:
//   "Move bulk and block deals out of News and filings into a new Markets page"): the Bulk & block deals desk and its rail card are on the Markets
//   page /markets/block-bulk-deals (pages/BlockBulkDeals.tsx); /news?desk=deals leads there with its filters, and the desk switch's "Bulk & block
//   deals" (with its count) and This week's "see deals" open it.
//   Filings: the intro (breadcrumb, title, read ring, Saved, Catch me up, Alerts for My names), This week in filings and the Filing pulse with its
//   drill-down, the feed (search, Surprise me, order, row size, topic chips, switches, day pills, days → companies → filings, quick look, save, read,
//   paging) and the rail (Decode the filing, the deals snapshot, My names, How the feed is sorted); the filing drawer and Catch me up.
// The page sits in the site's layout: its header already has the logo, the site search, the theme switch and Sign in, so the pack's top bar keeps
// only its desk switch, the Live chip and the LATEST ticker, under the site header. Colours follow the site's theme (news-filings.css).
// Data: the site's own API only, never sample data: the filings GET /api/feed (kind news,result, filings only; 50 a day, then 50 more) and their
// counts GET /api/feed/counts; the deals GET /api/deals and /api/deals/summary (lib/deals.ts); the News Journal GET /api/news-journal. The plain
// headline, the level and the tone are the pack's rules (model.ts) on the fields the API sends. Read, saved, My names added or removed here and the
// quiz's best streak stay in this browser (localStorage), as the pack's guest rule says. A blank says why.
import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { Navigate, useLocation, useNavigate, useSearchParams } from "react-router";
import { useQueries, useQuery, useQueryClient } from "@tanstack/react-query";
import { apiGet } from "../lib/api";
import { feedUrl, todayIST, useFeedCounts, type FeedCounts, type FeedItem } from "../lib/feed";
import { NO_FILTERS, dealsRedirectTo, useDealSummary } from "../lib/deals";
import { useJournal } from "../lib/newsJournal";
import { useWatchlist } from "../lib/watchlist";
import { usePortfolio } from "../lib/portfolio";
import { useDocTitle } from "../lib/title";
import { safeUrl } from "../lib/safe";
import { GROUPS } from "./content";
import {
  exchangesOf, filingOf, GROUP_CAP, groupColor, KIND, levelLabel, PER_DAY, quizOf, storyOf, weekDays, weekLabel, type Filing, type QuizQ,
} from "./model";
import { DeskBar } from "./DeskBar";
import { WeekOverview, Drill } from "./WeekOverview";
import { Feed } from "./Feed";
import { Rail } from "./Rail";
import { MarketNews } from "./MarketNews";
import { CatchUp, FilingDrawer, Layer } from "./Overlays";
import { DISCLAIMER } from "./content";
import "./news-filings.css";
import "../styles/news660ab.css";

export type Desk = "fil" | "deals" | "news";
export const deskOf = (p: URLSearchParams): Desk => (p.get("desk") === "deals" ? "deals" : p.get("desk") === "news" ? "news" : "fil");

// ------------------------------------------------------------------------------------------------ what this browser keeps
const PREFS = "finlit-news-filings";
type Prefs = { read: number[]; saved: number[]; add: string[]; rm: string[]; qb: number };
const P0: Prefs = { read: [], saved: [], add: [], rm: [], qb: 0 };
function loadPrefs(): Prefs {
  try {
    const v = JSON.parse(localStorage.getItem(PREFS) || "null");
    if (!v || typeof v !== "object") return P0;
    const nums = (x: unknown) => (Array.isArray(x) ? x.filter((n) => typeof n === "number") : []);
    const strs = (x: unknown) => (Array.isArray(x) ? x.filter((n) => typeof n === "string") : []);
    return { read: nums(v.read), saved: nums(v.saved), add: strs(v.add), rm: strs(v.rm), qb: typeof v.qb === "number" ? v.qb : 0 };
  } catch { return P0; }
}
function savePrefs(p: Prefs) {
  try { localStorage.setItem(PREFS, JSON.stringify({ ...p, read: p.read.slice(-3000), saved: p.saved.slice(-500) })); } catch { /* private window: the page works without it */ }
}

type UI = {
  q: string; grp: string; day: number; hideRtn: boolean; keyOnly: boolean; byCo: boolean; dense: boolean; mine: boolean; more: Record<number, number>;
  open: Record<string, boolean>; sel: number | null; story: number; peek: number | null; coF: string | null; savedOnly: boolean; sortKey: "new" | "key";
  tkPause: boolean; qi: number; qp: number; qr: number; qs: number; qdone: boolean; rolling: boolean;
};
const UI0: UI = { q: "", grp: "all", day: -1, hideRtn: true, keyOnly: false, byCo: true, dense: false, mine: false, more: {}, open: {}, sel: null, story: -1, peek: null,
  coF: null, savedOnly: false, sortKey: "new", tkPause: false, qi: 0, qp: -1, qr: 0, qs: 0, qdone: false, rolling: false };

const reduced = () => typeof window !== "undefined" && !!window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches;

export function NewsFilingsPage() {
  // task #751 E1: the deals desk's old address opens the Block and Bulk Deals page, its filters kept
  const loc = useLocation();
  if (new URLSearchParams(loc.search).get("desk") === "deals") return <Navigate to={dealsRedirectTo(loc.search)} replace />;
  return <NewsFilings />;
}

function NewsFilings() {
  useDocTitle("News and filings", "Every exchange filing from the companies FinLit covers, sorted into plain topics, with routine paperwork tucked away; the FinLit News Journal.");
  const v = useNewsView();
  const root = useRef<HTMLDivElement>(null);
  // the sticky desk bar sits under the site's sticky header, and the day headers and the rail under both: measure them
  useEffect(() => {
    const el = root.current;
    if (!el || typeof ResizeObserver === "undefined") return;
    const hdr = document.querySelector<HTMLElement>("header.flh, header.top");
    const bar = el.querySelector<HTMLElement>(".fn-mast");
    const set = () => {
      if (hdr) el.style.setProperty("--fn-hdr", hdr.offsetHeight + "px");
      if (bar) el.style.setProperty("--fn-bar", bar.offsetHeight + "px");
    };
    set();
    const ro = new ResizeObserver(set);
    if (hdr) ro.observe(hdr);
    if (bar) ro.observe(bar);
    return () => ro.disconnect();
  }, []);
  return (
    <div ref={root} className="wrap fn-root fn-page">
      <DeskBar v={v} />
      <main className="fn-main" id="fn-main">
        <Intro v={v} />
        {v.desk === "fil" && <>
          <WeekOverview v={v} />
          {v.drill && <Drill v={v} />}
          <div className="fn-ab"><Feed v={v} /><Rail v={v} /></div>
        </>}
        {v.desk === "news" && <MarketNews v={v} />}
        <p className="fn-card fn-disc">{DISCLAIMER}</p>
      </main>
      <FilingDrawer v={v} />
      <CatchUp v={v} />
      {v.toast && <Layer><div className="fn-toast" role="status">{v.toast}</div></Layer>}
    </div>
  );
}

function Intro({ v }: { v: View }) {
  return (
    <section className="fn-intro">
      <div className="fn-intro__l">
        <nav aria-label="Breadcrumb" className="fn-crumbs"><a href="/" onClick={(e) => { e.preventDefault(); v.go("/"); }}>Home</a><span aria-hidden="true">›</span><span>Results &amp; news</span><span aria-hidden="true">›</span><span className="fn-here">News &amp; filings</span></nav>
        <h1 className="ui-title fn-h1">News &amp; filings</h1>
        <p className="fn-lead">Every exchange filing from the companies FinLit covers, sorted into plain topics, with routine paperwork tucked away.</p>
      </div>
      <div className="fn-acts">
        <span className={"fn-ring" + (v.readT > 0 && v.readN === v.readT ? " fn-done" : "")} role="status" aria-label={v.readL}>
          <svg width="26" height="26" viewBox="0 0 36 36" aria-hidden="true">
            <circle cx="18" cy="18" r="15" fill="none" stroke="var(--fn-line2)" strokeWidth="4" />
            <circle cx="18" cy="18" r="15" fill="none" stroke="var(--fn-acc)" strokeWidth="4" strokeLinecap="round" pathLength={100} strokeDasharray={v.ringDash} />
          </svg>
          <span><b className="fn-num">{v.readN}</b><span className="fn-num"> of {v.readT}</span> worth a look read</span>
        </span>
        <button type="button" className={"fn-sw fn-h35" + (v.ui.savedOnly ? " fn-on" : "")} aria-pressed={v.ui.savedOnly} onClick={v.togSaved}><span className="fn-k" />Saved{" "}<span className="fn-c fn-num">{v.prefs.saved.length}</span></button>
        <button type="button" className="fn-btn fn-bp fn-h35" onClick={v.openStory} disabled={!v.story.length} title={v.story.length ? undefined : "No filing worth a look is loaded yet"}>
          <svg width="14" height="14" viewBox="0 0 24 24" fill="currentColor" aria-hidden="true"><path d="M7 4l13 8-13 8z" /></svg>
          Catch me up · {v.story.length || 5} to know
        </button>
        <button type="button" className="fn-btn fn-h35" onClick={() => v.go("/alerts")}>
          <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" aria-hidden="true"><path d="M6 8a6 6 0 1 1 12 0c0 7 3 9 3 9H3s3-2 3-9M10 21h4" /></svg>
          Alerts for My names
        </button>
      </div>
    </section>
  );
}

// ------------------------------------------------------------------------------------------------ the view model (pack buildView)
export type DayView = { d: number; iso: string; name: string; total: number | null; items: Filing[]; groups: { k: string; sym: string | null; co: string; items: Filing[] }[];
  cap: number; rtnHid: number; loaded: number; loading: boolean; failed: boolean; mix: { w: string; c: string; l: string }[] };
export type View = ReturnType<typeof useNewsView>;

export function useNewsView() {
  const [sp, setSp] = useSearchParams();
  const desk = deskOf(sp);
  const nav = useNavigate();
  const qc = useQueryClient();
  const [ui, setUi] = useState<UI>(UI0);
  const set = useCallback((p: Partial<UI>) => setUi((o) => ({ ...o, ...p })), []);
  const [prefs, setPrefsState] = useState<Prefs>(loadPrefs);
  const setPrefs = useCallback((f: (p: Prefs) => Prefs) => setPrefsState((o) => { const n = f(o); savePrefs(n); return n; }), []);
  const [toast, setToast] = useState("");
  const tt = useRef<number | undefined>(undefined);
  const say = useCallback((m: string) => { window.clearTimeout(tt.current); setToast(m); tt.current = window.setTimeout(() => setToast(""), 2600); }, []);
  useEffect(() => () => window.clearTimeout(tt.current), []);

  const today = todayIST();
  const days = useMemo(() => weekDays(today), [today]);
  const from = days[6].iso, to = days[0].iso;

  // My names: the member's portfolio and watchlists (as the page before), plus the names added here, less the ones taken off here
  const wl = useWatchlist(), pf = usePortfolio();
  const own = useMemo(() => [...new Set([...pf.holdings.filter((h) => h.side !== "sell").map((h) => h.symbol.toUpperCase()), ...wl.lists.flatMap((l) => l.symbols.map((s) => s.toUpperCase()))])], [pf, wl]);
  const names = useMemo(() => [...new Set([...own, ...prefs.add])].filter((s) => !prefs.rm.includes(s)), [own, prefs.add, prefs.rm]);

  // the search waits for a pause in typing, then the server searches the whole week
  const [qd, setQd] = useState("");
  useEffect(() => { const t = window.setTimeout(() => setQd(ui.q.trim().length > 1 ? ui.q.trim() : ""), 300); return () => window.clearTimeout(t); }, [ui.q]);
  const gi = GROUPS.findIndex((g) => g[0] === ui.grp);
  const topics = gi >= 0 ? GROUPS[gi][2] : [];
  const symbols = ui.coF ? [ui.coF] : ui.mine ? names : [];
  const scoped = !!ui.coF || ui.mine;
  const srv = { filed: true, q: qd, topics, symbols, scoped };

  const week = useFeedCounts(KIND, { filed: true, from, to });                  // the whole week, no filter: the numbers and the pulse
  const counts = useFeedCounts(KIND, { ...srv, from, to });                     // with the feed's filters: the chips and the day pills
  const pickIso = ui.day >= 0 ? days[ui.day].iso : null;                        // a day picked: its own topic counts for the chips (the same request as above when none is)
  const dayCounts = useFeedCounts(KIND, { ...srv, from: pickIso ?? from, to: pickIso ?? to });
  const fallback = useQueries({ queries: days.map((x) => ({   // a server before #727 sends no day_topics: the pulse asks each day's topic counts
    queryKey: ["fn-daytopics", x.iso], staleTime: 60_000, retry: 1, enabled: !!week.data && !week.data.day_topics,
    queryFn: () => apiGet<FeedCounts>(`/api/feed/counts?kind=${KIND}&filed=true&from_date=${x.iso}&to_date=${x.iso}`),
  })) });
  const dayTopic = useMemo(() => {
    const m: Record<string, number> = {};
    if (week.data?.day_topics) for (const [d, t, n] of week.data.day_topics) m[d + ":" + t] = (m[d + ":" + t] || 0) + n;
    else if (fallback.every((f) => f.data)) fallback.forEach((f, i) => f.data!.topics.forEach(([t, , n]) => { m[days[i].iso + ":" + t] = n; }));
    else return null;
    return m;
  }, [week.data, fallback, days]);

  // the filings: one list per day of the week, 50 at a time
  const [limits, setLimits] = useState<number[]>(() => days.map(() => PER_DAY));
  useEffect(() => { setLimits(days.map(() => PER_DAY)); }, [qd, ui.grp, ui.coF, ui.mine, days]);
  const symKey = symbols.slice(0, 60).join(",");
  const lists = useQueries({ queries: days.map((x, i) => ({
    queryKey: ["fn-day", x.iso, qd, topics.join(","), scoped ? symKey || "(none)" : "", limits[i]], staleTime: 60_000, retry: 1,
    enabled: ui.day < 0 || ui.day === i,
    placeholderData: (prev: FeedItem[] | undefined) => prev,
    queryFn: () => (scoped && !symKey ? Promise.resolve<FeedItem[]>([]) : apiGet<{ items: FeedItem[] }>(feedUrl(KIND, { filed: true, q: qd, topics, from: x.iso, to: x.iso, limit: limits[i] }, symKey)).then((r) => r.items)),
  })) });
  const all = useMemo(() => {
    const out: Filing[] = [];
    lists.forEach((l) => (l.data || []).forEach((e) => { const f = filingOf(e, days); if (f) out.push(f); }));
    return out;
  }, [lists, days]);
  const byId = useMemo(() => new Map(all.map((f) => [f.id, f])), [all]);

  // live: today's newest filings, asked again every minute; new ones wait behind the chip and the pill (pack rule 5)
  const live = useQuery({ queryKey: ["fn-live", today], staleTime: 0, retry: 0, refetchInterval: 60_000, refetchIntervalInBackground: false,
    queryFn: () => apiGet<{ items: FeedItem[] }>(feedUrl(KIND, { filed: true, from: today, to: today, limit: 50 }, ""), { cache: "reload" }).then((r) => r.items) });
  const base = useRef<number | null>(null);
  const liveMax = live.data?.length ? Math.max(...live.data.map((x) => x.id)) : null;
  if (base.current == null && live.data) base.current = liveMax ?? 0;
  const newN = live.data && base.current != null ? live.data.filter((x) => x.id > base.current!).length : 0;
  const showNew = () => {
    base.current = liveMax ?? base.current;
    void qc.invalidateQueries({ queryKey: ["fn-day", today] });
    void qc.invalidateQueries({ queryKey: ["feed-counts"] });
    set({ day: ui.day > 0 ? -1 : ui.day, more: {} });
    say(newN === 1 ? "1 new filing added at the top of today" : `${newN} new filings added at the top of today`);
  };

  const dealSum = useDealSummary(NO_FILTERS);
  const journal = useJournal("", 12);

  // ---------------------------------------------------------------- client-side filters on the loaded filings (pack okF)
  const ok = useCallback((f: Filing, o: Partial<UI> = {}) => {
    const s = { ...ui, ...o };
    if (s.day >= 0 && f.d !== s.day) return false;
    if (s.hideRtn && f.lv === "rtn") return false;
    if (s.keyOnly && f.lv !== "key") return false;
    if (s.savedOnly && !prefs.saved.includes(f.id)) return false;
    return true;
  }, [ui, prefs.saved]);
  const list = useMemo(() => all.filter((f) => ok(f)), [all, ok]);

  const dayCount = useMemo(() => Object.fromEntries((counts.data?.days || []).map(([d, n]) => [d, n])), [counts.data]);
  const weekDayCount = useMemo(() => Object.fromEntries((week.data?.days || []).map(([d, n]) => [d, n])), [week.data]);
  const dayViews: DayView[] = days.map((x, d) => {
    const items = list.filter((f) => f.d === d);
    const groups: DayView["groups"] = [];
    items.forEach((f) => { const k = ui.byCo ? f.sym || f.co : "x" + f.id; let g = groups.find((y) => y.k === k); if (!g) { g = { k, sym: f.sym, co: f.co, items: [] }; groups.push(g); } g.items.push(f); });
    if (ui.sortKey === "key") groups.sort((a, b) => (b.items.some((f) => f.lv === "key") ? 1 : 0) - (a.items.some((f) => f.lv === "key") ? 1 : 0));
    const loaded = (lists[d].data || []).length;
    const rtnHid = ui.hideRtn ? all.filter((f) => f.d === d && f.lv === "rtn" && ok(f, { hideRtn: false })).length : 0;
    const tot = weekDayCount[x.iso] || 0;
    const mix = GROUPS.map((g, gix) => { const n = dayTopic ? g[2].reduce((a, t) => a + (dayTopic[x.iso + ":" + t] || 0), 0) : 0; return { w: tot ? (n / tot) * 100 + "%" : "0%", c: g[4], l: `${g[1]}: ${n}`, gix }; });
    return { d, iso: x.iso, name: (x.tag ? x.tag + " · " : "") + x.wd + ", " + x.dm, total: counts.data ? dayCount[x.iso] || 0 : null, items, groups, cap: GROUP_CAP + (ui.more[d] || 0),
      rtnHid, loaded, loading: lists[d].isLoading, failed: lists[d].isError, mix };
  });

  // ---------------------------------------------------------------- numbers
  const kr = all.filter((f) => f.lv === "key" && prefs.read.includes(f.id)).length, kt = all.filter((f) => f.lv === "key").length;
  const [cu, setCu] = useState(1);
  const counted = useRef(false);
  useEffect(() => {
    if (!week.data || counted.current) return;
    counted.current = true;
    if (reduced()) return;
    const t0 = Date.now();
    setCu(0);
    const id = window.setInterval(() => { const k = Math.min(1, (Date.now() - t0) / 900); setCu(k); if (k >= 1) window.clearInterval(id); }, 40);
    return () => { window.clearInterval(id); setCu(1); };
  }, [week.data]);
  const ease = 1 - Math.pow(1 - cu, 3);
  const cuN = (n: number) => Math.round(n * ease).toLocaleString("en-IN");

  // ---------------------------------------------------------------- the quiz and the catch-up, from the filings loaded
  const quizRef = useRef<QuizQ[] | null>(null);
  if (!quizRef.current && all.length && lists.every((l) => !l.isLoading)) quizRef.current = quizOf(all);
  const quiz = quizRef.current || [];
  const story = useMemo(() => storyOf(all), [all]);

  // ---------------------------------------------------------------- the drill-down (a day and a topic picked in the pulse)
  const drill = (() => {
    if (ui.day < 0 || gi < 0 || !dayTopic) return null;
    const x = days[ui.day], g = GROUPS[gi];
    const n = g[2].reduce((a, t) => a + (dayTopic[x.iso + ":" + t] || 0), 0), tot = weekDayCount[x.iso] || 0;
    const wk = days.reduce((a, y) => a + g[2].reduce((b, t) => b + (dayTopic[y.iso + ":" + t] || 0), 0), 0), avg = wk / 7;
    const top = all.filter((f) => f.d === ui.day && f.g === gi && ok(f, { savedOnly: false })).sort((a, b) => (a.lv === "key" ? 0 : 1) - (b.lv === "key" ? 0 : 1)).slice(0, 3);
    return { l: `${x.wd} ${x.dm} · ${g[1]}`, c: g[4], n, share: tot ? `${Math.round((n / tot) * 100)}% of the day’s ${tot} filings` : "The day has no filings",
      vs: !avg ? "The topic has no filings this week" : n >= avg ? `${Math.round((n / avg - 1) * 100)}% above its daily average (${avg.toFixed(0)})` : `${Math.round((1 - n / avg) * 100)}% below its daily average (${avg.toFixed(0)})`,
      up: n >= avg && avg > 0, top, none: top.length === 0 };
  })();

  // ---------------------------------------------------------------- actions
  const markRead = (p: Prefs, id: number) => (p.read.includes(id) ? p : { ...p, read: [...p.read, id] });
  const openF = (id: number) => { set({ sel: id }); setPrefs((p) => markRead(p, id)); };
  const toggleSave = (f: Filing) => { const on = prefs.saved.includes(f.id); setPrefs((p) => ({ ...p, saved: on ? p.saved.filter((x) => x !== f.id) : [...p.saved, f.id] })); say(on ? "Removed from saved" : "Saved for later · " + f.co); };
  const toggleRead = (f: Filing) => setPrefs((p) => ({ ...p, read: p.read.includes(f.id) ? p.read.filter((x) => x !== f.id) : [...p.read, f.id] }));
  const markDay = (dv: DayView) => { setPrefs((p) => ({ ...p, read: [...new Set([...p.read, ...dv.items.map((f) => f.id)])] })); say(`Marked ${dv.items.length} filings from ${days[dv.d].wd} ${days[dv.d].dm} as read`); };
  const addName = (sym: string, co: string) => { setPrefs((p) => ({ ...p, add: p.add.includes(sym) ? p.add : [...p.add, sym], rm: p.rm.filter((x) => x !== sym) })); say(co + " added to My names"); };
  const rmName = (sym: string, co: string) => { setPrefs((p) => ({ ...p, rm: p.rm.includes(sym) ? p.rm : [...p.rm, sym], add: p.add.filter((x) => x !== sym) })); if (ui.coF === sym) set({ coF: null }); say(co + " removed from My names"); };
  const original = (f: Filing) => { const href = safeUrl(f.link); if (href) window.open(href, "_blank", "noopener,noreferrer"); else say("The exchange gave no link for this filing"); };
  const rt = useRef<number | undefined>(undefined);
  useEffect(() => () => window.clearTimeout(rt.current), []);
  const roll = () => {
    if (ui.rolling) return;
    const keys = all.filter((f) => f.lv === "key").map((f) => f.id);
    if (!keys.length) { say("No filing worth a look is loaded yet"); return; }
    set({ rolling: true });
    window.clearTimeout(rt.current);
    rt.current = window.setTimeout(() => {
      const pool = keys.filter((id) => !prefs.read.includes(id) && id !== ui.sel), from_ = pool.length ? pool : keys;
      const pick = from_[Math.floor(Math.random() * from_.length)];
      set({ rolling: false, sel: pick });
      setPrefs((p) => markRead(p, pick));
    }, reduced() ? 0 : 650);
  };
  const setDesk = (d: Desk) => { const n = new URLSearchParams(d === "fil" ? {} : { desk: d }); setSp(n, { replace: false }); };
  const loadMore = (d: number) => setLimits((l) => l.map((x, i) => (i === d ? x + PER_DAY : x)));

  // Escape closes the drawer, then the catch-up window
  const esc = useRef({ sel: ui.sel, story: ui.story });
  esc.current = { sel: ui.sel, story: ui.story };
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => { if (e.key !== "Escape") return; if (esc.current.sel != null) set({ sel: null }); else if (esc.current.story >= 0) set({ story: -1 }); };
    document.addEventListener("keydown", onKey);
    return () => document.removeEventListener("keydown", onKey);
  }, [set]);

  const flat = list.map((f) => f.id), idx = ui.sel != null ? flat.indexOf(ui.sel) : -1;
  const exch = exchangesOf(all.map((f) => f.link));

  return {
    desk, setDesk, ui, set, prefs, setPrefs, say, toast, go: (to: string) => nav(to), days, from, to, weekLabel: weekLabel(days), exch,
    week, counts, dayCounts, dayTopic, limits, pulseFailed: week.isError || (!!week.data && !week.data.day_topics && fallback.some((f) => f.isError)),
    lists, all, byId, list, dayViews, names, own, newN, showNew, liveOk: !!live.data, liveFailed: live.isError,
    dealSum, journal, quiz, story, drill, gi,
    readN: kr, readT: kt, readL: `${kr} of ${kt} worth a look read`, ringDash: `${kt ? ((kr / kt) * 100).toFixed(1) : 0} 100`, cuN,
    openF, toggleSave, toggleRead, markDay, addName, rmName, original, roll, loadMore,
    togSaved: () => set({ savedOnly: !ui.savedOnly, more: {} }),
    openStory: () => set({ story: 0 }),
    pos: idx >= 0 ? `${idx + 1} of ${flat.length}` : "", prevF: () => idx > 0 && set({ sel: flat[idx - 1] }), nextF: () => idx >= 0 && idx < flat.length - 1 && set({ sel: flat[idx + 1] }),
    noPrev: idx <= 0, noNext: idx < 0 || idx >= flat.length - 1,
    loading: lists.some((l) => l.isLoading) || counts.isLoading, failed: lists.every((l, i) => !(ui.day < 0 || ui.day === i) || l.isError) && lists.some((l) => l.isError),
    ok, levelLabel, groupColor,
  };
}
