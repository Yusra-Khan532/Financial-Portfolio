// Task #752 (Chinmay Jain, 17 Dec 2026): FinLit's News & filings page built from the team's developer pack (docs/design/news-filings-752/pack), one
// page that merges the old News & filings page and News sentiments (/timeline). The pack's three parts, as the task says:
//   extracted/styles.css   used as it is: news-filings-752.css is generated from it (scripts/port-news-pack-css.mjs), scoped to this page;
//   extracted/markup.html  the markup below follows it element by element, class by class (the page's own <main> is a div: the site has one);
//   extracted/logic.js     ported: okF, nOf, impactOf, the chips, the days, the reader, the pulse, the quiz, Surprise me, Catch me up (desk.ts and here).
// Data (A-6, F-3): no sample. GET /api/filings/desk?range= gives every filing of the period as facets in ONE query (finlit/filings_desk.py), so every
// count on the page (chips, quick views, days, routine, the pulse, My names) comes from one list and agrees with the feed; the words of the rows on
// screen come from GET /api/filings/items?ids= (60 at a time). Both are public and the same for every visitor. Saved, read, the names added or
// removed and the quiz's best streak stay in this browser (F-8), as before. The decisions taken for the pack's open points: CHECKLIST.md section F.
// Describes; never advises: impact is a sorting aid from the type of filing; the tone describes the wording, not the share.
import { useCallback, useEffect, useLayoutEffect, useMemo, useRef, useState, type CSSProperties, type ReactNode } from "react";
import { createPortal } from "react-dom";
import { Navigate, useNavigate, useParams, useSearchParams } from "react-router";
import { useQuery } from "@tanstack/react-query";
import { apiGet } from "../lib/api";
import { dealsRedirectTo } from "../lib/deals";
import { shortName, type FeedItem } from "../lib/feed";
import { notScoredShort, notScoredWhy } from "../lib/notScored";
import { usePortfolio } from "../lib/portfolio";
import { safeUrl } from "../lib/safe";
import { useDocTitle } from "../lib/title";
import { useUIMaybe } from "../lib/ui";
import { useWatchlist } from "../lib/watchlist";
import { BseHeld } from "../stock/BseHeld";
import { CompanySection } from "../newsSentiments/CompanySection";
import { fromFeed } from "../newsSentiments/model";
import { filingSummary } from "../newsSentiments/summary";
import { GROUPS, MEANS, QUIZ_BANK, TOPIC_MEANS, TOPICS } from "./content";
import {
  busy, dayInfo, dayName, F0, IMP_BOXES, IMPN, ini, nOf, okF, PRE, preOn, pulse, RANGES, rowsOf, storyIds, TC, TDEF, TL, TONE_BOXES,
  type Ctx, type DayInfo, type DeskData, type F, type Fx, type Range,
} from "./desk";
import { origOf, plainOf, symLabel } from "./model";
import { ToneScale } from "./ToneScale751";
import "./news-filings-752.css";
import "./news-filings-752-site.css";

// ------------------------------------------------------------------------------------------------ words of the pack kept in one place
export const FOOT = "Filings as the companies filed them with the exchange; the topic, plain headline and sorting are FinLit’s. Information only, not investment advice.";
const SUB = "Every exchange filing, read for you: how its wording leans, and how much it usually matters.";
const IMP_FOOT = "Based on the type of filing, not on this company or a price call.";
const TONE_WHY = { neg: "Wording leans slightly negative. It describes the words, not the share.", neu: "Factual or balanced wording. Most filings read this way.", pos: "Wording leans slightly positive. It describes the words, not the share." } as const;
const TONE_CLS = { pos: "t-pos", neu: "t-neu", neg: "t-neg" } as const;
const GPOS = { neg: "17%", neu: "50%", pos: "83%" } as const;
const GCOL = { neg: "var(--neg)", neu: "var(--tx2)", pos: "var(--pos)" } as const;
const MOON = "M21 12.8A9 9 0 1 1 11.2 3a7 7 0 0 0 9.8 9.8z";
const SUN = "M12 4V2m0 20v-2m8-8h2M2 12h2m13.66-5.66 1.41-1.41M4.93 19.07l1.41-1.41m0-11.32L4.93 4.93m14.14 14.14-1.41-1.41M12 7a5 5 0 1 0 0 10 5 5 0 0 0 0-10z";
// The pack's stylesheet is made firm (!important) so the site's own !important rules cannot reach the page (scripts/port-news-pack-css.mjs, 3 and 5);
// an inline style of the markup must still win over the pack's classes, as in the pack: sx() sets the same firm properties of an inline style with
// !important, the rest as a normal inline style.
const FIRM = /^(textAlign|justifyContent|textTransform|letterSpacing|fontSize|fontVariantNumeric|borderRadius|padding\w*|lineHeight)$/;
const kebab = (k: string) => k.replace(/[A-Z]/g, (c) => "-" + c.toLowerCase());
export function sx(o: Record<string, string | number | undefined>): { style: CSSProperties; ref?: (el: Element | null) => (() => void) | void } {
  const style: Record<string, string | number> = {}, firm: [string, string][] = [];
  for (const [k, v] of Object.entries(o)) {
    if (v === undefined) continue;
    if (FIRM.test(k)) firm.push([kebab(k), typeof v === "number" && k !== "lineHeight" ? v + "px" : String(v)]);
    else style[k] = v;
  }
  if (!firm.length) return { style: style as CSSProperties };
  // React 19 calls the cleanup when the element is drawn again or reused without them, so a firm value never stays on an element that lost it
  return { style: style as CSSProperties, ref: (el) => {
    if (!el) return;
    const st = (el as HTMLElement).style;
    for (const [k, v] of firm) st.setProperty(k, v, "important");
    return () => { for (const [k] of firm) st.removeProperty(k); };
  } };
}
const gc = (g: number) => `var(--g${g + 1})`;
const nIN = (n: number) => n.toLocaleString("en-IN");
const ITEMS_MAX = 60;
const MINE_FIRST = 6;
const DAYS_STEP = 7;

// ------------------------------------------------------------------------------------------------ what this browser keeps (as the page before, F-8)
const PREFS = "finlit-news-filings";
type Prefs = { read: number[]; saved: number[]; add: string[]; rm: string[]; qb: number };
const P0: Prefs = { read: [], saved: [], add: [], rm: [], qb: 0 };
export function loadPrefs(): Prefs {
  try {
    const v = JSON.parse(localStorage.getItem(PREFS) || "null");
    if (!v || typeof v !== "object") return P0;
    const nums = (x: unknown) => (Array.isArray(x) ? x.filter((n): n is number => typeof n === "number") : []);
    const strs = (x: unknown) => (Array.isArray(x) ? x.filter((n): n is string => typeof n === "string") : []);
    return { read: nums(v.read), saved: nums(v.saved), add: strs(v.add), rm: strs(v.rm), qb: typeof v.qb === "number" ? v.qb : 0 };
  } catch { return P0; }
}
function savePrefs(p: Prefs) {
  try { localStorage.setItem(PREFS, JSON.stringify({ ...p, read: p.read.slice(-3000), saved: p.saved.slice(-500) })); } catch { /* a private window: the page works without it */ }
}

// ------------------------------------------------------------------------------------------------ the page's own state (pack INIT, without the deleted parts, E-11)
type UI = F & {
  byCo: boolean; dense: boolean; sortKey: "new" | "key"; fOpen: boolean; more: Record<number, number>; open: Record<string, boolean>; sel: number | null;
  story: number; qi: number; qp: number; qr: number; qs: number; qdone: boolean; rolling: boolean; days: number; mineAll: boolean;
};
const UI0: UI = { ...F0, byCo: false, dense: true, sortKey: "new", fOpen: false, more: {}, open: {}, sel: null, story: -1, qi: 0, qp: -1, qr: 0, qs: 0, qdone: false,
  rolling: false, days: DAYS_STEP, mineAll: false };

const reduced = () => typeof window !== "undefined" && !!window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches;
const rangeOf = (v: string | null): Range => (v === "30" ? 30 : v === "90" ? 90 : 7);
const coOf = (v: string | null) => (v && /^[A-Z0-9&.\-_]{1,20}$/i.test(v) ? v.toUpperCase() : null);

/** The words of one filing (the row's text, the reader), from GET /api/filings/items: the plain headline and the exchange's own (model.ts rules). */
export type Words = { t: string; orig: string; link: string | null; co: string; item: FeedItem };
export const wordsOf = (e: FeedItem): Words => { const orig = origOf(e); return { t: plainOf(e, orig), orig, link: e.link || null, co: shortName(e.company || e.symbol || ""), item: e }; };

/** The words of the filings asked for, read 60 at a time and kept for the visit (only ids not held yet are asked for). */
function useWords(want: number[]) {
  const [map, setMap] = useState<ReadonlyMap<number, Words>>(() => new Map());
  const [bad, setBad] = useState<ReadonlySet<number>>(() => new Set());
  const flying = useRef(new Set<number>());
  const key = want.join(",");
  useEffect(() => {
    const miss = [...new Set(want)].filter((id) => !map.has(id) && !bad.has(id) && !flying.current.has(id));
    if (!miss.length) return;
    for (let i = 0; i < miss.length; i += ITEMS_MAX) {
      const ids = miss.slice(i, i + ITEMS_MAX);
      ids.forEach((id) => flying.current.add(id));
      apiGet<{ items: FeedItem[] }>(`/api/filings/items?ids=${ids.join(",")}`)
        .then((r) => {
          const got = new Set<number>();
          setMap((m) => { const n = new Map(m); for (const e of r.items) { n.set(e.id, wordsOf(e)); got.add(e.id); } return n; });
          const gone = ids.filter((id) => !r.items.some((e) => e.id === id));
          if (gone.length) setBad((b) => new Set([...b, ...gone]));
        })
        .catch(() => setBad((b) => new Set([...b, ...ids])))
        .finally(() => ids.forEach((id) => flying.current.delete(id)));
    }
  }, [key, map, bad]);   // eslint-disable-line react-hooks/exhaustive-deps
  const retry = useCallback(() => setBad(new Set()), []);
  return { map, bad, retry };
}

// ================================================================================================ the route
export function NewsFilingsPage() {
  const [sp] = useSearchParams();
  // F-2: the deals and the Market news have their own pages; their old desk addresses lead there
  if (sp.get("desk") === "deals") return <Navigate to={dealsRedirectTo("?" + sp.toString())} replace />;   // task #751 E1: /markets/block-bulk-deals, filters kept
  if (sp.get("desk") === "news") return <Navigate to="/news/journal" replace />;
  return <NewsFilings />;
}

/** /timeline and /timeline/SYMBOL (News sentiments, merged into this page, F-1): /news, filtered to the company when one is named. */
export function TimelineRedirect() {
  const { symbol } = useParams();
  const co = coOf(symbol ?? null);
  return <Navigate to={co ? `/news?co=${encodeURIComponent(co)}&range=90` : "/news"} replace />;
}

function NewsFilings() {
  useDocTitle("News and filings", "Every exchange filing from the companies FinLit covers, with a plain headline, its topic, how much it usually matters and how its wording leans; routine paperwork tucked away.");
  const v = useNewsView();
  const root = useRef<HTMLDivElement>(null);
  // the boxed header sticks under the site's own sticky header, and the day bars and the reader under both (news-filings-752-site.css)
  useLayoutEffect(() => {
    const set = () => { const hd = document.querySelector<HTMLElement>("header.top, header.flh"); const b = hd ? Math.max(0, Math.round(hd.getBoundingClientRect().height)) : 0; root.current?.style.setProperty("--nf-hb", b + "px"); };
    set(); addEventListener("resize", set);
    const hd = document.querySelector("header.top, header.flh"), ro = typeof ResizeObserver !== "undefined" && hd ? new ResizeObserver(set) : null;
    if (ro && hd) ro.observe(hd);
    return () => { removeEventListener("resize", set); ro?.disconnect(); };
  }, []);
  return (
    <>
      <div className="nf752" id="content" ref={root}>
        <Mast v={v} />
        <div className="pmain" {...sx({ maxWidth: 1440, margin: "0 auto", padding: "24px 16px 16px", display: "flex", flexDirection: "column", gap: 32 })}>
          <Top v={v} />
          <ToneScale />{/* task #751 E3: the first block under the title, with Hide */}
          <Filters v={v} />
          <section className="ws2">
            <TheFeed v={v} />
            <Reader v={v} />
          </section>
          <section className="bot3" aria-label="Explore">
            <div className="botc"><Pulse v={v} />{v.drill && <Drill v={v} />}</div>
            <div className="botc"><Quiz v={v} /></div>
            <div className="botc"><MyNames v={v} /></div>
          </section>
          <p className="card" {...sx({ margin: 0, padding: "16px 24px", fontSize: "var(--ui-fs-nf-12)", lineHeight: 1.6, color: "var(--tx3)" })}>{FOOT}</p>
        </div>
      </div>
      {v.ui.coF && <CompanyBelow sym={v.ui.coF} name={v.coName} />}
      <Layer><Story v={v} />{v.toast && <div role="status" className="nftoast" {...sx({ position: "fixed", top: 104, left: "50%", transform: "translateX(-50%)", zIndex: 60, background: "var(--acc)", color: "var(--accTx)", fontSize: "var(--ui-fs-nf-12)", fontWeight: 600, padding: "10px 16px", "--r-ctl": "8px", borderRadius: "var(--r-ctl)", boxShadow: "var(--sh)", animation: "nf752-fd .2s ease", maxWidth: "calc(100vw - 32px)" })}>{v.toast}</div>}</Layer>
    </>
  );
}

/** The windows and the toast live in a layer at the end of <body>, which takes the page's colours and fonts (#nf752-layer in the stylesheet). */
function Layer({ children }: { children: ReactNode }) {
  const [el] = useState(() => { const d = document.createElement("div"); d.id = "nf752-layer"; d.className = "nf752"; return d; });
  useEffect(() => { document.body.appendChild(el); return () => { el.remove(); }; }, [el]);
  return createPortal(children, el);
}

/** A company picked (/news?co=SYMBOL, the old /timeline/SYMBOL): below the page, its own filings section, every filing held, with its annual reports
 *  and presentations (moved from News sentiments with the page, so nothing is lost). */
function CompanyBelow({ sym, name }: { sym: string; name: string }) {
  const [css, setCss] = useState(false);
  useEffect(() => { let on = true; void Promise.all([import("../styles/news-sentiments.css"), import("../styles/sentiments660ab.css")]).then(() => { if (on) setCss(true); }); return () => { on = false; }; }, []);
  const today = new Date().toLocaleDateString("en-CA", { timeZone: "Asia/Kolkata" });
  if (!css) return null;
  return <div className="wrap ns-root nf752-co"><CompanySection symbol={sym} name={name || sym} ready failed={false} today={today} /></div>;
}

// ================================================================================================ the view model (pack common / TI / funVals / moreVals)
export type View = ReturnType<typeof useNewsView>;

export function useNewsView() {
  const nav = useNavigate();
  const [sp, setSp] = useSearchParams();
  const range = rangeOf(sp.get("range"));
  const [ui, setUi] = useState<UI>(() => ({ ...UI0, coF: coOf(sp.get("co")) }));
  const set = useCallback((p: Partial<UI>) => setUi((o) => ({ ...o, ...p })), []);
  const [prefs, setPrefsState] = useState<Prefs>(loadPrefs);
  const setPrefs = useCallback((f: (p: Prefs) => Prefs) => setPrefsState((o) => { const n = f(o); savePrefs(n); return n; }), []);
  const [toast, setToast] = useState("");
  const tt = useRef<number | undefined>(undefined);
  const say = useCallback((m: string) => { window.clearTimeout(tt.current); setToast(m); tt.current = window.setTimeout(() => setToast(""), 2600); }, []);
  useEffect(() => () => window.clearTimeout(tt.current), []);
  const theme = useUIMaybe();

  // the address keeps the period and the company (a shared link opens the same view; /timeline/SYMBOL lands here)
  const setRange = (r: Range) => { const p = new URLSearchParams(sp); if (r === 7) p.delete("range"); else p.set("range", String(r)); setSp(p, { replace: true }); set({ day: -1, more: {}, days: DAYS_STEP }); };
  const setCo = (co: string | null) => { set({ coF: co, more: {} }); const p = new URLSearchParams(sp); if (co) p.set("co", co); else p.delete("co"); setSp(p, { replace: true }); };

  // My names: the member's portfolio and watchlists, plus the names added here, less the ones taken off here (F-8)
  const wl = useWatchlist(), pf = usePortfolio();
  const own = useMemo(() => [...new Set([...pf.holdings.filter((h) => h.side !== "sell").map((h) => h.symbol.toUpperCase()), ...wl.lists.flatMap((l) => l.symbols.map((s) => s.toUpperCase()))])], [pf, wl]);
  const names = useMemo(() => [...new Set([...own, ...prefs.add])].filter((s) => !prefs.rm.includes(s)), [own, prefs.add, prefs.rm]);

  // the search: the server searches the whole period once typing pauses
  const [q, setQ] = useState("");
  const [qd, setQd] = useState("");
  useEffect(() => { const t = window.setTimeout(() => setQd(q.trim().length > 1 ? q.trim() : ""), 300); return () => window.clearTimeout(t); }, [q]);

  // ---------------------------------------------------------------- the one list (F-3); new filings wait behind "Live · N new" (E-9)
  const key = `${range}|${qd.toLowerCase()}`;
  const desk = useQuery({ queryKey: ["filings-desk", range, qd.toLowerCase()], staleTime: 55_000, retry: 1, refetchInterval: 60_000, refetchIntervalInBackground: false,
    placeholderData: (p) => p, queryFn: () => apiGet<DeskData>(`/api/filings/desk?range=${range}${qd ? "&q=" + encodeURIComponent(qd) : ""}`) });
  const [snap, setSnap] = useState<{ key: string; data: DeskData; at: number } | null>(null);
  const fresh = desk.data && !desk.isPlaceholderData ? desk.data : null;
  useEffect(() => { if (fresh && (!snap || snap.key !== key)) setSnap({ key, data: fresh, at: desk.dataUpdatedAt }); }, [fresh, key]);   // eslint-disable-line react-hooks/exhaustive-deps
  const data = snap?.data ?? null;
  const all = useMemo(() => (data ? rowsOf(data) : []), [data]);
  const byId = useMemo(() => new Map(all.map((f) => [f.id, f])), [all]);
  const newIds = useMemo(() => {
    if (!fresh || !snap || snap.key !== key || fresh === snap.data) return [];
    const had = new Set(snap.data.id), top = snap.data.id.length ? Math.max(...snap.data.id) : 0;
    return fresh.id.filter((id) => !had.has(id) && id > top);
  }, [fresh, snap, key]);
  const showNew = () => {
    if (!fresh) return;
    const n = newIds.length;
    setSnap({ key, data: fresh, at: desk.dataUpdatedAt });
    set({ day: ui.day > 0 ? -1 : ui.day, more: {} });
    say(n === 1 ? "1 new filing added at the top of today" : `${n} new filings added at the top of today`);
  };
  const days = useMemo<DayInfo[]>(() => (data ? Array.from({ length: data.range }, (_, d) => dayInfo(data.to, d)) : []), [data]);

  // ---------------------------------------------------------------- the filters and every count (pack okF / nOf)
  const watch = useMemo(() => new Set(names), [names]);
  const saved = useMemo(() => new Set(prefs.saved), [prefs.saved]);
  const read = useMemo(() => new Set(prefs.read), [prefs.read]);
  const ctx: Ctx = useMemo(() => ({ watch, saved }), [watch, saved]);
  const f: F = ui;
  const list = useMemo(() => all.filter((x) => okF(f, x, ctx)), [all, ctx, f.grp, f.day, f.imp, f.tone, f.hideRtn, f.keyOnly, f.mine, f.coF, f.savedOnly]);   // eslint-disable-line react-hooks/exhaustive-deps
  const counts = useMemo(() => {
    const n = (o: Partial<F>) => nOf(all, f, o, ctx);
    return {
      imp: IMP_BOXES.map(([k]) => n({ imp: k })), tone: TONE_BOXES.map(([k]) => n({ tone: k })), grp: [n({ grp: "all" }), ...GROUPS.map((g) => n({ grp: g[0] }))],
      pre: PRE.map(([, , o]) => n({ ...TDEF, ...o })), day: [n({ day: -1 }), ...Array.from({ length: Math.min(7, days.length) }, (_, d) => n({ day: d }))],
      rtn: all.filter((x) => x.lv === "rtn").length, key: all.filter((x) => x.lv === "key" && okF({ ...f, keyOnly: false }, x, ctx)).length,
    };
  }, [all, ctx, days.length, f.grp, f.day, f.imp, f.tone, f.hideRtn, f.keyOnly, f.mine, f.coF, f.savedOnly]);   // eslint-disable-line react-hooks/exhaustive-deps

  // ---------------------------------------------------------------- the days of the feed (pack common: days → company groups → rows)
  const dayTot = useMemo(() => { const t = new Array(days.length).fill(0), mix = days.map(() => GROUPS.map(() => 0)); for (const x of all) if (x.d < days.length) { t[x.d]++; mix[x.d][x.g]++; } return { t, mix }; }, [all, days]);
  const feedDays = useMemo(() => {
    const out: DayRow[] = [];
    const byDay = days.map(() => [] as Fx[]);
    for (const x of list) if (x.d < days.length) byDay[x.d].push(x);
    let shown = 0;
    for (let d = 0; d < days.length; d++) {
      if (ui.day >= 0 && d !== ui.day) continue;
      const it = byDay[d];
      if (!it.length && ui.day < 0) continue;            // a day with no filing that matches is left out (a weekend, or the filters)
      if (ui.day < 0 && d >= ui.days) { shown = -1; break; }
      const groups: Grp[] = [];
      const at = new Map<string, Grp>();
      for (const x of it) { const k = ui.byCo ? x.sym || "c" + x.co : "x" + x.id; let g = at.get(k); if (!g) { g = { k, sym: x.sym, co: x.co, items: [] }; at.set(k, g); groups.push(g); } g.items.push(x); }
      if (ui.sortKey === "key") groups.sort((a, b) => (b.items.some((x) => x.lv === "key") ? 1 : 0) - (a.items.some((x) => x.lv === "key") ? 1 : 0));
      let cap = 6 + (ui.more[d] || 0);
      if (groups.length - cap === 1) cap++;               // never "1 more": the one is shown
      const rtnHid = ui.hideRtn ? all.filter((x) => x.d === d && x.lv === "rtn" && okF({ ...f, hideRtn: false }, x, ctx)).length : 0;
      out.push({ d, info: days[d], it, groups, cap, rtnHid, keyN: it.filter((x) => x.lv === "key").length, allRead: it.length > 0 && it.every((x) => read.has(x.id)) });
      shown++;
    }
    const later = ui.day < 0 ? byDayLeft(byDay, ui.days) : 0;
    return { rows: out, later, laterDays: shown < 0 ? Math.min(DAYS_STEP, days.length - ui.days) : 0 };
  }, [list, days, all, ui.day, ui.days, ui.byCo, ui.sortKey, ui.more, ui.hideRtn, read, ctx]);   // eslint-disable-line react-hooks/exhaustive-deps

  // ---------------------------------------------------------------- the reader (E-8): the first filing worth a look of the latest day
  useEffect(() => { if (ui.sel == null && all.length) { const k = all.find((x) => x.lv === "key" && x.d === 0) || all.find((x) => x.lv === "key") || all[0]; set({ sel: k.id }); } }, [all]);   // eslint-disable-line react-hooks/exhaustive-deps
  const sf = ui.sel != null ? byId.get(ui.sel) ?? null : null;
  const flat = useMemo(() => list.map((x) => x.id), [list]);
  const idx = ui.sel != null ? flat.indexOf(ui.sel) : -1;
  const others = useMemo(() => (sf && sf.sym ? all.filter((x) => x.sym === sf.sym && x.id !== sf.id).slice(0, 5) : []), [sf, all]);
  const othersN = useMemo(() => (sf && sf.sym ? all.filter((x) => x.sym === sf.sym && x.id !== sf.id).length : 0), [sf, all]);

  // ---------------------------------------------------------------- the pulse and its drill-down (E-9), My names, the quiz, Catch me up
  const pl = useMemo(() => (data ? pulse(all, data.to) : null), [all, data]);
  const drill = useMemo(() => {
    if (!pl || ui.day < 0 || ui.day > 6 || ui.grp === "all") return null;
    const gi = GROUPS.findIndex((g) => g[0] === ui.grp), k = 6 - ui.day, n = pl.cell[gi][k], tot = pl.dayN[k], avg = pl.week[gi] / 7;
    const top = all.filter((x) => x.d === ui.day && x.g === gi && okF({ ...f, coF: null, savedOnly: false, mine: false }, x, ctx)).sort((a, b) => (a.lv === "key" ? 0 : 1) - (b.lv === "key" ? 0 : 1)).slice(0, 3);
    const day = days[ui.day];
    return { l: `${day.wd} ${day.dm} · ${GROUPS[gi][1]}`, c: gc(gi), n, share: tot ? `${Math.round((n / tot) * 100)}% of the day’s ${nIN(tot)} filings` : "No filings that day",
      vs: !avg ? "No filings of this topic in the week" : n >= avg ? `${Math.round((n / avg - 1) * 100)}% above its daily average (${avg.toFixed(0)})` : `${Math.round((1 - n / avg) * 100)}% below its daily average (${avg.toFixed(0)})`,
      up: n >= avg && avg > 0 ? "var(--pos)" : "var(--tx2)", top };
  }, [pl, ui.day, ui.grp, all, f, ctx, days]);
  const mine = useMemo(() => names.map((sym) => { const fs = all.filter((x) => x.sym === sym); return { sym, co: fs[0]?.co || "", n: fs.length, first: fs[0]?.id ?? null }; }), [names, all]);
  const sugg = useMemo(() => busy(all, watch, 3), [all, watch]);
  const story = useMemo(() => storyIds(all), [all]);
  const quizPool = useMemo(() => { const out: number[] = []; for (const x of all) { if (out.length >= ITEMS_MAX) break; if (QUIZ_BANK.some((b) => b.fits(x.cat, x.cat)) || /record date|bonus/i.test(x.cat)) out.push(x.id); } return out; }, [all]);

  // ---------------------------------------------------------------- the words: the rows on screen, the reader, the cards
  const tape = useMemo(() => all.slice(0, 120).reverse(), [all]);
  const want = useMemo(() => {
    const w: number[] = [];
    for (const r of feedDays.rows) for (const g of r.groups.slice(0, r.cap)) { const open = g.items.length <= 2 || ui.byCo === false || !!ui.open[g.k]; (open ? g.items : g.items.slice(0, 1)).forEach((x) => w.push(x.id)); }
    if (sf) w.push(sf.id);
    others.forEach((x) => w.push(x.id));
    drill?.top.forEach((x) => w.push(x.id));
    mine.forEach((m) => { if (m.first != null) w.push(m.first); });
    if (ui.story >= 0) story.forEach((id) => w.push(id));
    quizPool.forEach((id) => w.push(id));
    return w;
  }, [feedDays, ui.byCo, ui.open, sf, others, drill, mine, ui.story, story, quizPool]);
  const words = useWords(want);

  const quizRef = useRef<{ key: string; qs: QuizQ[] } | null>(null);
  if ((!quizRef.current || quizRef.current.key !== key) && data && quizPool.every((id) => words.map.has(id) || words.bad.has(id))) quizRef.current = { key, qs: quizOf(quizPool, byId, words.map) };
  const quiz = quizRef.current?.qs ?? null;

  // ---------------------------------------------------------------- actions
  const markRead = (p: Prefs, id: number) => (p.read.includes(id) ? p : { ...p, read: [...p.read, id] });
  const openF = (id: number) => { set({ sel: id }); setPrefs((p) => markRead(p, id)); };
  const coLabel = (x: Fx) => x.co || words.map.get(x.id)?.co || symLabel(x.sym) || "A listed company";
  const toggleSave = (x: Fx) => { const on = saved.has(x.id); setPrefs((p) => ({ ...p, saved: on ? p.saved.filter((y) => y !== x.id) : [...p.saved, x.id] })); say(on ? "Removed from saved" : "Saved for later · " + coLabel(x)); };
  const toggleRead = (x: Fx) => setPrefs((p) => ({ ...p, read: p.read.includes(x.id) ? p.read.filter((y) => y !== x.id) : [...p.read, x.id] }));
  const markDay = (r: DayRow) => { setPrefs((p) => ({ ...p, read: [...new Set([...p.read, ...r.it.map((x) => x.id)])] })); say(`Marked ${r.it.length === 1 ? "1 filing" : nIN(r.it.length) + " filings"} from ${r.info.wd} ${r.info.dm} as read`); };
  const addName = (sym: string, co: string) => { setPrefs((p) => ({ ...p, add: p.add.includes(sym) ? p.add : [...p.add, sym], rm: p.rm.filter((x) => x !== sym) })); say((co || sym) + " added to My names"); };
  const rmName = (sym: string, co: string) => { setPrefs((p) => ({ ...p, rm: p.rm.includes(sym) ? p.rm : [...p.rm, sym], add: p.add.filter((x) => x !== sym) })); if (ui.coF === sym) setCo(null); say((co || sym) + " removed from My names"); };
  const original = (id: number) => { const href = safeUrl(words.map.get(id)?.link); if (href) window.open(href, "_blank", "noopener,noreferrer"); else say(words.map.has(id) ? "The exchange gave no link for this filing" : "The filing is still loading"); };
  const rt = useRef<number | undefined>(undefined);
  useEffect(() => () => window.clearTimeout(rt.current), []);
  const roll = () => {   // Surprise me (E-9): an unread filing worth a look, not the one open, after the dice's 650 ms
    if (ui.rolling) return;
    const keys = all.filter((x) => x.lv === "key").map((x) => x.id);
    if (!keys.length) { say("No filing worth a look in these days"); return; }
    set({ rolling: true });
    window.clearTimeout(rt.current);
    rt.current = window.setTimeout(() => {
      const pool = keys.filter((id) => !read.has(id) && id !== ui.sel), from = pool.length ? pool : keys;
      const pick = from[Math.floor(Math.random() * from.length)];
      set({ rolling: false, sel: pick });
      setPrefs((p) => markRead(p, pick));
    }, reduced() ? 0 : 650);
  };
  const answer = (i: number) => {
    if (!quiz || ui.qp >= 0) return;
    const ok = i === quiz[ui.qi].right, st = ok ? ui.qs + 1 : 0;
    set({ qp: i, qr: ui.qr + (ok ? 1 : 0), qs: st });
    if (st > prefs.qb) setPrefs((p) => ({ ...p, qb: st }));
  };
  const coName = ui.coF ? all.find((x) => x.sym === ui.coF)?.co || "" : "";

  return {
    nav, range, setRange, ui, set, setCo, prefs, say, toast, q, setQ, qd, desk, data, snap, all, byId, list, days, counts, dayTot, feedDays,
    newN: newIds.length, showNew, sf, idx, flat, others, othersN, pl, drill, mine, sugg, story, quiz, words, read, saved, names, tape, ctx,
    openF, toggleSave, toggleRead, markDay, addName, rmName, original, roll, answer, coLabel, coName,
    theme: theme?.theme === "dark" ? "dark" : "light", toggleTheme: theme?.toggleTheme ?? (() => undefined),
    loading: !data && !desk.isError, failed: !data && desk.isError,
  };
}

type Grp = { k: string; sym: string | null; co: string; items: Fx[] };
type DayRow = { d: number; info: DayInfo; it: Fx[]; groups: Grp[]; cap: number; rtnHid: number; keyN: number; allRead: boolean };
function byDayLeft(byDay: Fx[][], upTo: number) { let n = 0; for (let d = upTo; d < byDay.length; d++) n += byDay[d].length; return n; }

/** Decode the filing (pack QUIZ, E-9): the pack's six questions, each asked on the newest filing of its kind in the period (one filing per question);
 *  a kind with no filing in the period is asked on the pack's own filing of that kind, with its date (`on`), so there are always six (02 §9).
 *  The period's own filings come first. */
export type QuizQ = { co: string; h: string; opts: string[]; right: number; why: string; id: number; on?: string };
export function quizOf(pool: number[], byId: ReadonlyMap<number, Fx>, words: ReadonlyMap<number, Words>): QuizQ[] {
  const used = new Set<number>(), out: QuizQ[] = [];
  for (const b of QUIZ_BANK) {
    const id = pool.find((x) => { const f = byId.get(x), w = words.get(x); return !used.has(x) && !!f && !!w && b.fits(f.cat, w.orig); });
    if (id == null) { out.push({ co: b.ex.co, h: b.ex.h, opts: b.opts, right: b.right, why: b.why, id: -1, on: b.ex.on }); continue; }
    used.add(id);
    const f = byId.get(id)!, w = words.get(id)!;
    out.push({ co: f.co || w.co || symLabel(f.sym), h: w.orig, opts: b.opts, right: b.right, why: b.why, id });
  }
  // the period's own filings first, the pack's examples after them (a stable sort keeps the pack's order within each)
  return out.sort((a, b) => Number(!!a.on) - Number(!!b.on));
}

// ================================================================================================ the parts (markup.html, in order)
const Ic = ({ d, w = 16, sw = 2, fill = false }: { d: ReactNode; w?: number; sw?: number; fill?: boolean }) => (
  <svg width={w} height={w} viewBox="0 0 24 24" fill={fill ? "currentColor" : "none"} stroke={fill ? undefined : "currentColor"} strokeWidth={fill ? undefined : sw} aria-hidden="true">{d}</svg>
);
const on = (b: boolean) => (b ? "on" : "");

function Mast({ v }: { v: View }) {
  const at = v.snap ? new Date(v.snap.at) : null;
  const upd = at ? at.toLocaleString("en-IN", { day: "numeric", month: "short", hour: "numeric", minute: "2-digit", timeZone: "Asia/Kolkata" }) : "…";
  const themeLbl = v.theme === "light" ? "Switch to dark" : "Switch to light";
  return (
    <header className="mast">
      <div className="mrow">
        <span className="crumb"><Ic w={14} d={<><rect x="4" y="5" width="16" height="15" rx="3" /><path d="M4 10h16M9 3v4M15 3v4" /></>} />Results, IPO &amp; news<span aria-hidden="true">/</span><b>News &amp; filings</b></span>
        <div {...sx({ marginLeft: "auto", display: "flex", gap: 12, alignItems: "center" })}>
          <span className="upd" title={at ? "When this list was read from the exchange filings FinLit holds" : undefined}><i />Updated · {upd}</span>
          {v.newN > 0 && <button type="button" className="live" onClick={v.showNew}><i /><span className="lv-l">Live ·</span><b className="num">{nIN(v.newN)} new</b></button>}
          <span className="tip"><button type="button" className="ic" aria-label={themeLbl} onClick={v.toggleTheme}><Ic d={<path d={v.theme === "light" ? MOON : SUN} />} /></button><span className="tb rt tl1">{themeLbl}</span></span>
          <button type="button" className="btn bp" aria-label="Play digest" {...sx({ height: 36 })} onClick={() => (v.story.length ? v.set({ story: 0 }) : v.say("No filing worth a look in these days"))}><Ic w={12} fill d={<path d="M7 4l13 8-13 8z" />} /><span className="pdl">Play digest</span></button>
        </div>
      </div>
    </header>
  );
}

function Top({ v }: { v: View }) {
  return (
    <section className="nftop">
      <div className="topl"><h1 className="h1 ui-title">News &amp; filings</h1><p className="sub">{SUB}</p></div>
      <div className="topr">
        <button type="button" className={"sw " + on(v.ui.savedOnly)} {...sx({ height: 35 })} aria-pressed={v.ui.savedOnly} onClick={() => v.set({ savedOnly: !v.ui.savedOnly, more: {} })}><span className="k" />Saved{" "}<span className="c num">{nIN(v.prefs.saved.length)}</span></button>
        <button type="button" className="btn" {...sx({ height: 35 })} onClick={() => v.nav("/alerts")}><Ic w={14} d={<path d="M6 8a6 6 0 1 1 12 0c0 7 3 9 3 9H3s3-2 3-9M10 21h4" />} />Alerts for My names</button>
      </div>
    </section>
  );
}

function Filters({ v }: { v: View }) {
  const { ui, set, counts: c } = v;
  const acts = actives(v);
  const days7 = v.days.slice(0, 7);
  return (
    <section className="card fcard" aria-label="Filters">
      <div className="f1">
        <label {...sx({ flex: "1 1 260px", maxWidth: 360, position: "relative", display: "flex", alignItems: "center" })}>
          <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" {...sx({ position: "absolute", left: 12, color: "var(--tx3)" })} aria-hidden="true"><circle cx="11" cy="11" r="7" /><path d="m20 20-3.5-3.5" /></svg>
          <span {...sx({ position: "absolute", width: 1, height: 1, overflow: "hidden" })}>Search a company or filing</span>
          <input className="inp" placeholder="Search a company or filing" value={v.q} onChange={(e) => { v.setQ(e.target.value); set({ more: {} }); }} />
        </label>
        <div className="fgp"><span className="lbl">Period</span><div className="seg" role="group" aria-label="Period">{RANGES.map((r) => <button type="button" key={r} className={on(v.range === r)} aria-pressed={v.range === r} onClick={() => v.setRange(r)}>{r}D</button>)}</div></div>
        <div className="fgp"><span className="lbl">Order</span><div className="seg" role="group" aria-label="Order">{([["new", "Newest first"], ["key", "Important first"]] as const).map(([k, l]) => <button type="button" key={k} className={on(ui.sortKey === k)} aria-pressed={ui.sortKey === k} onClick={() => set({ sortKey: k })}>{l}</button>)}</div></div>
        <span className="fa-r"><button type="button" className={"btn mf " + on(ui.fOpen)} aria-expanded={ui.fOpen} onClick={() => set({ fOpen: !ui.fOpen })}><Ic w={15} d={<path d="M4 6h16M7 12h10M10 18h4" />} />More{acts.length > 0 && <>{" "}<b className="fcnt num">{acts.length}</b></>}<svg className="fchev" width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.4" aria-hidden="true"><path d="m6 9 6 6 6-6" /></svg></button></span>
      </div>
      <div className="f2">
        <div className="fgp"><span className="lbl">Impact</span><div className="chs" role="group" aria-label="Impact">{IMP_BOXES.map(([k, l, col, bars], i) => (
          <button type="button" key={k} className={`ch ${on(ui.imp === k)} ${bars}`} {...sx({ "--bc": col })} aria-pressed={ui.imp === k} onClick={() => set({ imp: k })}><i className="cd" /><span className="bl">{l}</span>{" "}<b className="num">{nIN(c.imp[i])}</b></button>))}</div></div>
        <span className="vdiv" />
        <div className="fgp"><span className="lbl">Tone of the wording</span><div className="chs" role="group" aria-label="Tone">{TONE_BOXES.map(([k, l, col], i) => (
          <button type="button" key={k} className={"ch " + on(ui.tone === k)} {...sx({ "--bc": col })} aria-pressed={ui.tone === k} onClick={() => set({ tone: k })}><i className="cd" /><span className="bl">{l}</span>{" "}<b className="num">{nIN(c.tone[i])}</b></button>))}</div></div>
      </div>
      <div className="f3"><span className="lbl">Topic</span><div className="tchips scr" {...sx({ display: "flex", gap: 8, flexWrap: "wrap" })} role="group" aria-label="Topic">
        {[{ id: "all" as const, l: "All topics", c: "var(--acc)" }, ...GROUPS.map((g, gi) => ({ id: g[0], l: g[1], c: gc(gi) }))].map((g, i) => (
          <button type="button" key={g.id} className={"gchip " + on(ui.grp === g.id)} {...sx({ "--gc": g.c })} aria-pressed={ui.grp === g.id} onClick={() => set({ grp: g.id, more: {} })}><i {...sx({ background: g.c })} />{g.l}{" "}<span className="c num">{nIN(c.grp[i])}</span></button>))}
      </div></div>
      {ui.fOpen && <div className="fmore">
        <div className="fgp col"><span className="lbl">Quick views</span><div className="qv" role="group" aria-label="Quick views">{PRE.map(([k, l, o, col], i) => { const p = preOn(ui, o); return (
          <button type="button" key={k} className={"qvb " + on(p)} {...sx({ "--qc": col })} aria-pressed={p} onClick={() => set({ ...TDEF, ...o, more: {} })}>{l}{" "}<span className="c num">{nIN(c.pre[i])}</span></button>); })}</div></div>
        <div className="fgp col"><span className="lbl">Day</span><nav aria-label="Jump to a day" className="scr" {...sx({ display: "flex", gap: 8, flexWrap: "wrap" })}>
          {[{ d: -1, l: v.range === 7 ? "Whole week" : `All ${v.range} days` }, ...days7.map((x) => ({ d: x.d, l: `${x.wd} ${x.dm.split(" ")[0]}` }))].map((p, i) => (
            <button type="button" key={p.d} className={"dpill " + on(ui.day === p.d)} aria-pressed={ui.day === p.d} onClick={() => set({ day: p.d, more: {} })}>{p.l}{" "}<span className="c num">{nIN(c.day[i] ?? 0)}</span></button>))}
        </nav></div>
        <div className="fmr">
          <div className="fgp"><span className="lbl">Switches</span><div className="sws">
            <button type="button" className={"sw " + on(ui.hideRtn)} aria-pressed={ui.hideRtn} onClick={() => set({ hideRtn: !ui.hideRtn })}><span className="k" />Hide routine{" "}<span className="c num">{nIN(c.rtn)}</span></button>
            <button type="button" className={"sw " + on(ui.keyOnly)} aria-pressed={ui.keyOnly} onClick={() => set({ keyOnly: !ui.keyOnly })}><span className="k" />Only worth a look{" "}<span className="c num">{nIN(c.key)}</span></button>
            <button type="button" className={"sw " + on(ui.byCo)} aria-pressed={ui.byCo} onClick={() => set({ byCo: !ui.byCo })}><span className="k" />Group by company</button>
            <button type="button" className={"sw " + on(ui.mine)} aria-pressed={ui.mine} onClick={() => set({ mine: !ui.mine })}><span className="k" />My names only</button>
            {ui.coF && <button type="button" className="gchip on" onClick={() => v.setCo(null)} aria-label="Remove company filter">Only {v.coName || symLabel(ui.coF)} <span aria-hidden="true">×</span></button>}
          </div></div>
          <div className="fgp"><span className="lbl">Rows</span><div className="seg" role="group" aria-label="Row size">{([[false, "Comfortable"], [true, "Compact"]] as const).map(([k, l]) => <button type="button" key={l} className={on(ui.dense === k)} aria-pressed={ui.dense === k} onClick={() => set({ dense: k })}>{l}</button>)}</div></div>
          <button type="button" className={"btn dice " + (ui.rolling ? "rolling" : "")} {...sx({ height: 38 })} onClick={v.roll}><Ic d={<><rect x="3" y="3" width="18" height="18" rx="4" /><circle cx="8" cy="8" r="1.3" fill="currentColor" /><circle cx="16" cy="16" r="1.3" fill="currentColor" /><circle cx="12" cy="12" r="1.3" fill="currentColor" /><circle cx="16" cy="8" r="1.3" fill="currentColor" /><circle cx="8" cy="16" r="1.3" fill="currentColor" /></>} />{ui.rolling ? "Rolling…" : "Surprise me"}</button>
        </div>
      </div>}
    </section>
  );
}

/** The actives bar (pack TI A): one removable pill per filter that is on, and Clear all. */
function actives(v: View) {
  const { ui, set } = v, A: { l: string; c: string; x: () => void }[] = [];
  if (ui.imp !== "all") A.push({ l: IMPN[ui.imp][0], c: ui.imp === "hi" ? "var(--impH)" : ui.imp === "md" ? "var(--impM)" : "var(--impL)", x: () => set({ imp: "all" }) });
  if (ui.tone !== "all") A.push({ l: "Tone: " + TL[ui.tone], c: TC[ui.tone], x: () => set({ tone: "all" }) });
  if (ui.grp !== "all") { const gi = GROUPS.findIndex((g) => g[0] === ui.grp); A.push({ l: GROUPS[gi][1], c: gc(gi), x: () => set({ grp: "all" }) }); }
  if (ui.keyOnly) A.push({ l: "Worth a look", c: "var(--warn)", x: () => set({ keyOnly: false }) });
  if (ui.mine) A.push({ l: "My names", c: "var(--warn)", x: () => set({ mine: false }) });
  if (v.q.trim()) A.push({ l: "“" + v.q.trim() + "”", c: "var(--acc)", x: () => v.setQ("") });
  if (ui.coF) A.push({ l: v.coName || symLabel(ui.coF), c: "var(--acc)", x: () => v.setCo(null) });
  if (ui.day >= 0 && v.days[ui.day]) A.push({ l: v.days[ui.day].wd + " " + v.days[ui.day].dm, c: "var(--acc)", x: () => set({ day: -1 }) });
  if (ui.savedOnly) A.push({ l: "Saved", c: "var(--acc)", x: () => set({ savedOnly: false }) });
  return A;
}

function TheFeed({ v }: { v: View }) {
  const { ui, set, feedDays } = v;
  const acts = actives(v);
  const matched = v.list.length;
  const clearAll = () => { set({ ...TDEF, more: {} }); v.setQ(""); if (ui.coF) v.setCo(null); };
  // more days as the reader scrolls (30D and 90D, F-4): the next seven come in when the end of the list is near
  const end = useRef<HTMLDivElement>(null);
  const moreDays = feedDays.laterDays > 0;
  // the Tone column stays away while none of the filings on screen has a reading, or a "Routine" mark, to show in it (task #660, 27 Dec 2026, L)
  const noTone = v.feedDays.rows.length > 0 && !v.feedDays.rows.some((r) => r.groups.slice(0, r.cap).some((g) => g.items.some((x) => !!x.tone || x.lv === "rtn")));
  // the tone tape takes as many of the latest filings as fit (a tick and its gap are 4 px; 120 at most): a phone shows fewer, never wider than the screen
  const tool = useRef<HTMLDivElement>(null);
  const [fit, setFit] = useState(120);
  useLayoutEffect(() => {
    const el = tool.current;
    if (!el) return;
    const m = () => setFit(Math.max(20, Math.min(120, Math.floor((el.clientWidth - 30) / 4))));
    m();
    const ro = typeof ResizeObserver !== "undefined" ? new ResizeObserver(m) : null;
    ro?.observe(el);
    return () => ro?.disconnect();
  }, []);
  const tape = v.tape.length > fit ? v.tape.slice(v.tape.length - fit) : v.tape;
  useEffect(() => {
    const el = end.current;
    if (!el || !moreDays || typeof IntersectionObserver === "undefined") return;
    const io = new IntersectionObserver((es) => { if (es.some((e) => e.isIntersecting)) set({ days: ui.days + DAYS_STEP }); }, { rootMargin: "600px 0px" });
    io.observe(el);
    return () => io.disconnect();
  }, [moreDays, ui.days, set]);
  return (
    <section className={"mid card" + (noTone ? " notone" : "")} aria-labelledby="st-h" aria-busy={v.loading}>
      <div className="mtool" ref={tool}>
        <div {...sx({ display: "flex", gap: 12, alignItems: "baseline", flexWrap: "wrap" })}><h2 id="st-h" className="h2">The feed</h2><span className="num cnt">{v.data ? (matched === 1 ? "1 filing matches" : `${nIN(matched)} filings match`) : ""}</span></div>
        <div className="tapemini"><div className="tape" role="group" aria-label="Tone tape" title={`One tick per filing, the latest ${nIN(tape.length)} of the period, oldest on the left. Taller means further from neutral.`}>
          {tape.map((x, i) => { const k = x.tone || "none", H = { neg: 30, pos: 30, neu: 12, none: 6 }[k]; const lbl = `${v.coLabel(x)} · ${TL[k]} · ${IMPN[x.imp][0]}${v.words.map.get(x.id) ? " · " + v.words.map.get(x.id)!.t : ""}`;
            return <button type="button" key={x.id} className="tnk" title={lbl} aria-label={lbl} {...sx({ "--d": Math.min(i * 5, 650) + "ms", height: H, background: TC[k], opacity: okF(ui, x, v.ctx) ? 1 : 0.16 })} onClick={() => v.openF(x.id)} />; })}
        </div></div>
      </div>
      {acts.length > 0 && <div className="actbar inbar" aria-live="polite"><span className="lbl">Showing</span><b className="num" {...sx({ fontSize: "var(--ui-fs-nf-12)", fontWeight: 600 })}>{nIN(matched)} of {nIN(v.all.length)} filings</b>
        {acts.map((a) => <span key={a.l} className="achip" {...sx({ "--ac": a.c })}>{a.l}<button type="button" aria-label={"Remove filter " + a.l} onClick={a.x}>×</button></span>)}
        <button type="button" className="clr" onClick={clearAll}>Clear all</button></div>}
      {v.newN > 0 && <button type="button" className="newpill" onClick={v.showNew}><Ic w={13} sw={2.4} d={<path d="M12 19V5M5 12l7-7 7 7" />} />{v.newN === 1 ? "1 new filing since you opened" : `${nIN(v.newN)} new filings since you opened`}</button>}
      {v.failed && <div className="card empty" role="alert"><h3 {...sx({ margin: 0, fontSize: "var(--ui-fs-nf-14)", fontWeight: 600 })}>The filings could not be loaded just now</h3><p {...sx({ margin: 0, fontSize: "var(--ui-fs-nf-12-5)", color: "var(--tx2)" })}>Please try again in a minute.</p><button type="button" className="btn" onClick={() => void v.desk.refetch()}>Try again</button></div>}
      {v.loading && <div className="nfskel" role="status" aria-label="Loading the filings">{Array.from({ length: 6 }, (_, i) => <i key={i} />)}</div>}
      {v.data && matched === 0 && <div className="card empty"><h3 {...sx({ margin: 0, fontSize: "var(--ui-fs-nf-14)", fontWeight: 600 })}>No filings match</h3><p {...sx({ margin: 0, fontSize: "var(--ui-fs-nf-12-5)", color: "var(--tx2)" })}>{v.all.length ? "Try another topic or day, or show routine filings." : v.qd ? `No filing in these ${v.range} days matches “${v.qd}”.` : `No filings in these ${v.range} days yet.`}</p>
        <BseHeld symbol={ui.coF} />
        <button type="button" className="btn" onClick={() => { set({ ...TDEF, hideRtn: true, more: {} }); v.setQ(""); if (ui.coF) v.setCo(null); }}>Clear all filters</button></div>}
      {matched > 0 && <div className="colh" aria-hidden="true"><span>Tone</span><span>Company</span><span>Filing</span><span>Impact</span><span>Save</span><span>PDF</span></div>}
      <div className={ui.dense ? "dense" : ""} {...sx({ display: "flex", flexDirection: "column", gap: 8 })}>
        {feedDays.rows.map((r) => <Day key={r.d} v={v} r={r} />)}
        {moreDays && <div ref={end} {...sx({ display: "flex", justifyContent: "center", padding: "8px 0 12px" })}><button type="button" className="btn sm" onClick={() => set({ days: ui.days + DAYS_STEP })}>Show older days · {feedDays.later === 1 ? "1 filing" : `${nIN(feedDays.later)} filings`} left</button></div>}
      </div>
    </section>
  );
}

function Day({ v, r }: { v: View; r: DayRow }) {
  const { ui, set } = v;
  const tot = v.dayTot.t[r.d] || 0;
  const left = r.groups.length - r.cap;
  return (
    <>
      <div id={"day" + r.d} className="dayh">
        <h3 {...sx({ margin: 0, fontSize: "var(--ui-fs-nf-14-5)", fontWeight: 600 })}>{dayName(r.info)}</h3>
        <span className="num" {...sx({ fontSize: "var(--ui-fs-nf-11-5)", color: "var(--tx2)" })}>{tot === 1 ? "1 filing" : `${nIN(tot)} filings`} · {nIN(r.keyN)} worth a look</span>
        <span className="mixb" aria-hidden="true">{GROUPS.map((g, gi) => <i key={g[0]} {...sx({ width: tot ? (v.dayTot.mix[r.d][gi] / tot) * 100 + "%" : "0%", background: gc(gi) })} />)}</span>
        <span {...sx({ marginLeft: "auto", display: "flex", gap: 16, alignItems: "center" })}>
          {r.rtnHid > 0 && <button type="button" className="lnk" {...sx({ color: "var(--tx3)" })} onClick={() => set({ hideRtn: false })}>{nIN(r.rtnHid)} routine hidden · show</button>}
          {r.allRead && <span {...sx({ fontSize: "var(--ui-fs-nf-11)", color: "var(--pos)" })}>✓ All read</span>}
          {r.it.length > 0 && <button type="button" className="lnk" onClick={() => v.markDay(r)}>Mark day read</button>}
        </span>
      </div>
      {r.groups.slice(0, r.cap).map((g) => { const multi = g.items.length > 1, isOpen = !multi || !!ui.open[g.k] || g.items.length === 2;
        return (
          <article key={g.k} className="card cg">
            {multi && <div className="cgh"><span className="tile" {...sx({ width: 30, height: 30, fontSize: "var(--ui-fs-nf-11)" })}>{ini(g.co || g.sym || "")}</span><div {...sx({ minWidth: 0, flex: 1 })}><div {...sx({ fontSize: "var(--ui-fs-nf-13)", fontWeight: 600 })}>{v.coLabel(g.items[0])}</div><div {...sx({ fontSize: "var(--ui-fs-nf-10-5)", color: "var(--tx3)" })}>{symLabel(g.sym)}</div></div><span className="qb num">{nIN(g.items.length)} filings</span>
              {g.items.length > 2 && !!ui.open[g.k] && <button type="button" className="lnk" onClick={() => set({ open: { ...ui.open, [g.k]: false } })}>Fold</button>}</div>}
            {(isOpen ? g.items : g.items.slice(0, 1)).map((x) => <Row key={x.id} v={v} x={x} />)}
            {!isOpen && <button type="button" className="lnk" {...sx({ display: "block", width: "100%", textAlign: "left", padding: "10px 16px", borderTop: "1px dashed var(--line)" })} onClick={() => set({ open: { ...ui.open, [g.k]: true } })}>Show {g.items.length - 1} more from {v.coLabel(g.items[0])} ↓</button>}
          </article>); })}
      {left > 0 && <div {...sx({ display: "flex", gap: 12, alignItems: "center", flexWrap: "wrap", padding: "4px 0 8px" })}>
        <button type="button" className="btn sm" onClick={() => set({ more: { ...ui.more, [r.d]: (ui.more[r.d] || 0) + 10 } })}>{left <= 10 ? `Show the last ${left}` : `Show 10 more · ${nIN(left)} left`}</button>
        {left > 10 && <button type="button" className="lnk" {...sx({ color: "var(--tx3)" })} onClick={() => set({ more: { ...ui.more, [r.d]: (ui.more[r.d] || 0) + 50 } })}>{left > 50 ? `Load the next 50 of ${nIN(left)}` : `Load all ${nIN(left)}`} →</button>}
      </div>}
    </>
  );
}

function ToneCell({ v, x }: { v: View; x: Fx }) {
  if (x.lv === "rtn") return <span className="tone t-rtn">Routine</span>;
  if (x.tone) return <span className={"tone " + TONE_CLS[x.tone]}><i />{TL[x.tone]}</span>;
  const w = v.words.map.get(x.id), why = w ? notScoredShort(w.item.notScored) : "Not scored";
  return <span className="na" title={why} aria-label={"Tone: " + why}>–</span>;
}

function Row({ v, x }: { v: View; x: Fx }) {
  const w = v.words.map.get(x.id), isRead = v.read.has(x.id), sv = v.saved.has(x.id), sel = v.ui.sel === x.id, co = v.coLabel(x);
  const t = w ? w.t : v.words.bad.has(x.id) ? "The words of this filing could not be loaded" : "";
  return (
    <div className={`fx ${isRead ? "rd" : ""} ${sel ? "sel" : ""} ${x.imp === "hi" ? "ih" : ""}`}>
      <div className="fc"><ToneCell v={v} x={x} /></div>
      <div className="fc co1"><span className="cn">{co}</span><span className="cs">{symLabel(x.sym)}</span></div>
      <button type="button" className="fmain" aria-label={`${co}: ${t || "filing"}${isRead ? " (read)" : ""}. Open details`} onClick={() => v.openF(x.id)}>
        <span className="ft">{t || <span className="nfskl" aria-hidden="true" />}</span><span className="fm"><span className="tdot tp"><i {...sx({ background: gc(x.g) })} />{TOPICS[x.tp]}</span></span>
      </button>
      <div className="fc"><span className="imp-t" tabIndex={0}><span className={"imp " + IMPN[x.imp][2]}><span className="bars" aria-hidden="true"><i /><i /><i /></span>{IMPN[x.imp][0].replace(" impact", "")}</span><span className="ptip" role="tooltip"><b>{IMPN[x.imp][0]}</b><span>{IMPN[x.imp][1]}</span><span className="pt3">{IMP_FOOT}</span></span></span></div>
      <div className="fc"><button type="button" className={"ib " + on(sv)} aria-label={sv ? "Remove from saved" : "Save for later"} aria-pressed={sv} title={sv ? "Remove from saved" : "Save for later"} onClick={() => v.toggleSave(x)}><Ic d={<path d="M6 3h12v18l-6-4-6 4z" />} /></button></div>
      <div className="fc"><button type="button" className="pdfb" aria-label="View the filing as PDF" disabled={!!w && !safeUrl(w.link)} onClick={() => v.original(x.id)}><Ic w={13} d={<path d="M7 3h7l5 5v13H7zM14 3v5h5M10 13h6M10 17h6" />} />PDF</button></div>
    </div>
  );
}

function Reader({ v }: { v: View }) {
  const x = v.sf;
  if (!x) return (
    <aside className="rpane card scr" aria-label="Reader"><div {...sx({ padding: "60px 24px", textAlign: "center" })}><div {...sx({ fontSize: "var(--ui-fs-nf-14)", fontWeight: 700 })}>Pick a filing</div><div {...sx({ fontSize: "var(--ui-fs-nf-12-5)", color: "var(--tx2)", marginTop: 4 })}>Select a row to read its tone, impact and plain-words meaning here.</div></div></aside>
  );
  const w = v.words.map.get(x.id), co = v.coLabel(x), day = v.days[x.d];
  const scored = !!x.tone && x.lv !== "rtn", tk = x.tone || "neu";
  // no score: the server's reason (task #736), what the filing is or what it waits for; a filing the level rules call routine says so
  const routineBand = w?.item.sentiment?.band === "routine";
  const gWhy = scored ? TONE_WHY[tk] : w?.item.notScored ? notScoredWhy(w.item.notScored, routineBand) : x.lv === "rtn" ? "Routine filing: by nature it carries no news, so its wording is not scored." : w ? notScoredWhy(null, routineBand) : "";
  const gShort = scored ? TL[tk] : w?.item.notScored ? notScoredShort(w.item.notScored, routineBand) : "Not scored";
  const today = new Date().toLocaleDateString("en-CA", { timeZone: "Asia/Kolkata" });
  const isRead = v.read.has(x.id), sv = v.saved.has(x.id);
  const othersNone = v.range === 7 ? "No other filings this week." : `No other filings in these ${v.range} days.`;
  return (
    <aside className="rpane card scr" aria-label="Reader">
      <div className="rph"><span className="lbl" {...sx({ marginRight: "auto" })}>Reader{v.idx >= 0 ? <> · <span className="num">{nIN(v.idx + 1)} of {nIN(v.flat.length)}</span></> : null}</span>
        <button type="button" className="ic" aria-label="Previous filing" disabled={v.idx <= 0} onClick={() => v.idx > 0 && v.openF(v.flat[v.idx - 1])}><Ic w={15} d={<path d="m15 18-6-6 6-6" />} /></button>
        <button type="button" className="ic" aria-label="Next filing" disabled={v.idx < 0 || v.idx >= v.flat.length - 1} onClick={() => v.idx >= 0 && v.idx < v.flat.length - 1 && v.openF(v.flat[v.idx + 1])}><Ic w={15} d={<path d="m9 18 6-6-6-6" />} /></button>
      </div>
      <div className="rpb">
        <div {...sx({ display: "flex", gap: 12, alignItems: "center" })}><span className="tile" {...sx({ width: 38, height: 38, fontSize: "var(--ui-fs-nf-13)" })}>{ini(co)}</span><div {...sx({ minWidth: 0, flex: 1 })}><div {...sx({ fontSize: "var(--ui-fs-nf-13-5)", fontWeight: 700 })}>{co}</div><div className="num" {...sx({ fontSize: "var(--ui-fs-nf-11)", color: "var(--tx3)" })}>{symLabel(x.sym)}{x.sym ? " · " : ""}{day ? dayName(day) : ""}</div></div></div>
        <h2 id="dr-t" className="rt">{w ? w.t : <span className="nfskl" aria-label="Loading the filing" />}</h2>
        <div {...sx({ display: "flex", gap: 8, flexWrap: "wrap", alignItems: "center" })}><span className="qb tdot"><i {...sx({ background: gc(x.g) })} />{TOPICS[x.tp]}</span><span className={"imp " + IMPN[x.imp][2]}><span className="bars" aria-hidden="true"><i /><i /><i /></span>{IMPN[x.imp][0]}</span></div>
        <div className="gcard">
          <div {...sx({ display: "flex", justifyContent: "space-between", alignItems: "baseline" })}><span className="lbl">Tone of the wording</span><b {...sx({ fontSize: "var(--ui-fs-nf-13)", fontWeight: 700, color: scored ? GCOL[tk] : "var(--tx3)" })} data-testid="nf-tone-l">{scored ? TL[tk] : "Not scored"}</b></div>
          <div className="tgauge" aria-hidden="true"><i /><i /><i />{scored && <span className="mk" {...sx({ left: GPOS[tk] })} />}</div>
          <div {...sx({ display: "flex", justifyContent: "space-between", fontSize: "var(--ui-fs-nf-10-5)", color: "var(--tx3)" })}><span>Neutral–negative</span><span>Neutral</span><span>Neutral–positive</span></div>
          {!scored && gShort !== "Not scored" && <span {...sx({ fontSize: "var(--ui-fs-nf-11-5)", fontWeight: 600, color: "var(--tx2)" })} data-testid="nf-why-short">{gShort}</span>}
          <p {...sx({ margin: 0, fontSize: "var(--ui-fs-nf-12)", lineHeight: 1.6, color: "var(--tx2)" })} data-testid="nf-why">{gWhy}</p>
        </div>
        {/* task #737 (kept from News sentiments): "In brief", written from a fixed template (newsSentiments/summary.ts), never by AI, from the filing's own fields */}
        {w && <section className="gcard nfbrief" aria-labelledby="nf-brief-h" data-testid="nf-brief">
          <div {...sx({ display: "flex", justifyContent: "space-between", alignItems: "baseline", gap: 8 })}><span className="lbl" id="nf-brief-h">In brief</span><span {...sx({ fontSize: "var(--ui-fs-nf-10-5)", color: "var(--tx3)" })}>Fixed template, not AI</span></div>
          <p {...sx({ margin: 0, fontSize: "var(--ui-fs-nf-12-5)", lineHeight: 1.6, color: "var(--tx2)" })}>{filingSummary(fromFeed(w.item), today).join(" ")}</p>
        </section>}
        <div className="gcard"><span className="lbl">In plain words</span><p {...sx({ margin: 0, fontSize: "var(--ui-fs-nf-13)", lineHeight: 1.6, color: "var(--tx2)" })}>{MEANS[x.cat] || TOPIC_MEANS[x.tp]}</p><p {...sx({ margin: "4px 0 0", fontSize: "var(--ui-fs-nf-11-5)", color: "var(--tx3)" })}>{IMPN[x.imp][1]}</p>
          {w && w.orig !== w.t && <p className="nforig" {...sx({ margin: "4px 0 0", fontSize: "var(--ui-fs-nf-11-5)", color: "var(--tx3)" })}>As filed: “{w.orig}”</p>}</div>
        <div><div className="lbl" {...sx({ marginBottom: 2 })}>More from {co}</div>
          {!v.others.length && <p {...sx({ margin: "8px 0 0", fontSize: "var(--ui-fs-nf-12)", color: "var(--tx3)" })}>{othersNone}</p>}
          {v.others.map((o) => { const ow = v.words.map.get(o.id), od = v.days[o.d]; return (
            <button type="button" key={o.id} className="frow" aria-label={`${co}: ${ow?.t || "filing"}. Open details`} onClick={() => v.openF(o.id)} {...sx({ padding: "10px 0" })}><span className="ft">{ow?.t || <span className="nfskl" aria-hidden="true" />}</span><span className="fm"><span className="tdot"><i {...sx({ background: gc(o.g) })} />{TOPICS[o.tp]}</span>· {od ? `${od.wd} ${od.dm}` : ""}</span></button>); })}
          {v.othersN > v.others.length && x.sym && <button type="button" className="lnk" {...sx({ marginTop: 6 })} onClick={() => v.setCo(x.sym)}>All {nIN(v.othersN + 1)} from {co} →</button>}
        </div>
      </div>
      <div className="rpf">
        <button type="button" className="btn bp" disabled={!!w && !safeUrl(w.link)} onClick={() => v.original(x.id)}><Ic w={13} d={<path d="M7 3h7l5 5v13H7zM14 3v5h5M10 13h6M10 17h6" />} />View PDF</button>
        <button type="button" className={"btn " + on(sv)} aria-pressed={sv} onClick={() => v.toggleSave(x)}>{sv ? "Saved" : "Save for later"}</button>
        <button type="button" className="btn" onClick={() => v.toggleRead(x)}>{isRead ? "Mark unread" : "Mark read"}</button>
      </div>
    </aside>
  );
}

function Pulse({ v }: { v: View }) {
  const p = v.pl, { ui, set } = v;
  return (
    <div className="card" {...sx({ padding: "20px 22px", display: "flex", flexDirection: "column", gap: 12 })}>
      <div {...sx({ display: "flex", justifyContent: "space-between", alignItems: "baseline", gap: 12, flexWrap: "wrap" })}><h2 className="h2">Filing pulse</h2><span {...sx({ fontSize: "var(--ui-fs-nf-11)", color: "var(--tx3)" })}>Darker = more filings · <span {...sx({ color: "var(--warn)" })}>ring</span> = busiest · tap a square</span></div>
      {!p ? <div className="nfskel" role="status" aria-label="Loading the filing pulse"><i /><i /><i /></div> : (
        <div className="hm" role="grid" aria-label="Filings by topic and day">
          <span />
          {p.days.map((x, ci) => { const d = x.d; return <button type="button" key={x.iso} className={"hbtn " + on(ui.day === d && ui.grp === "all")} aria-label={`Show all filings on ${x.wd} ${x.dm}`} onClick={() => set({ day: d, grp: "all", more: {} })} {...sx({ textAlign: "center", fontSize: "var(--ui-fs-nf-10-5)", color: "var(--tx3)", lineHeight: 1.4 })}>{x.wd}<br /><b className="num" {...sx({ color: "var(--tx2)", fontWeight: 600 })}>{nIN(p.dayN[ci])}</b></button>; })}
          <span className="wkc" {...sx({ textAlign: "right", fontSize: "var(--ui-fs-nf-10-5)", color: "var(--tx3)" })}>Week</span>
          {GROUPS.map((g, gi) => (
            <PulseRow key={g[0]} v={v} gi={gi} />
          ))}
        </div>)}
    </div>
  );
}

function PulseRow({ v, gi }: { v: View; gi: number }) {
  const p = v.pl!, { ui, set } = v, g = GROUPS[gi];
  return (
    <>
      <button type="button" className={"hl hbtn " + on(ui.grp === g[0] && ui.day < 0)} {...sx({ textAlign: "left" })} aria-label={`Show all ${g[1]} this week`} onClick={() => set({ grp: g[0], day: -1, more: {} })}><i {...sx({ background: gc(gi) })} />{g[1]}</button>
      {p.days.map((x, ci) => { const n = p.cell[gi][ci], tip = `${x.wd} ${x.dm} · ${g[1]}: ${n === 1 ? "1 filing" : nIN(n) + " filings"}`; return (
        <button type="button" key={x.iso} className={`hcell ${p.mx && n / p.mx > 0.55 ? "hi" : ""} ${on(ui.day === x.d && ui.grp === g[0])} ${n === p.mx && n > 0 ? "peak" : ""}`} {...sx({ animationDelay: (gi * 7 + ci) * 22 + "ms" })} aria-label={tip} onClick={() => set({ day: x.d, grp: g[0], more: {} })}>
          <span className="f" {...sx({ background: gc(gi), opacity: n === 0 || !p.mx ? 0.04 : 0.12 + (0.88 * n) / p.mx })} /><span className="n num">{nIN(n)}</span><span className="tb up" role="tooltip">{tip}</span>
        </button>); })}
      <b className="num wkc" {...sx({ textAlign: "right", fontSize: "var(--ui-fs-nf-12)", fontWeight: 600 })}>{nIN(p.week[gi])}</b>
    </>
  );
}

function Drill({ v }: { v: View }) {
  const d = v.drill!;
  return (
    <div className="card drill" aria-live="polite">
      <div {...sx({ display: "flex", flexDirection: "column", gap: 4 })}><span className="lbl tdot"><i {...sx({ background: d.c })} />{d.l}</span><b className="num" {...sx({ fontSize: "var(--ui-fs-nf-27)", fontWeight: 600, lineHeight: 1.2 })}>{nIN(d.n)} <span {...sx({ fontSize: "var(--ui-fs-nf-12)", fontWeight: 500, color: "var(--tx2)" })}>{d.n === 1 ? "filing" : "filings"}</span></b><span {...sx({ fontSize: "var(--ui-fs-nf-11)", color: "var(--tx2)" })}>{d.share}</span><span {...sx({ fontSize: "var(--ui-fs-nf-11)", color: d.up })}>{d.vs}</span><button type="button" className="lnk" {...sx({ alignSelf: "flex-start", marginTop: 4, color: "var(--tx3)" })} onClick={() => v.set({ day: -1, grp: "all" })}>Clear ×</button></div>
      <div {...sx({ display: "flex", flexDirection: "column", gap: 4, minWidth: 0 })}><span className="lbl">Top ones · also in the feed below</span>
        {d.top.map((x) => { const w = v.words.map.get(x.id); return (
          <button type="button" key={x.id} className="mnr" {...sx({ padding: "6px 8px" })} onClick={() => v.openF(x.id)}><span {...sx({ minWidth: 0, flex: 1 })}><b {...sx({ display: "block", fontSize: "var(--ui-fs-nf-12-5)", fontWeight: 500, whiteSpace: "nowrap", overflow: "hidden", textOverflow: "ellipsis" })}>{w?.t || <span className="nfskl" aria-hidden="true" />}</b><span {...sx({ display: "block", fontSize: "var(--ui-fs-nf-10-5)", color: "var(--tx3)" })}>{v.coLabel(x)}</span></span>{x.lv === "key" && <span className="key" title="Worth a look">★</span>}</button>); })}
        {!d.top.length && <span {...sx({ fontSize: "var(--ui-fs-nf-12)", color: "var(--tx3)" })}>None with these filters.</span>}
      </div>
    </div>
  );
}

function Quiz({ v }: { v: View }) {
  const { ui, set, quiz } = v;
  const Q = quiz && quiz.length ? quiz[Math.min(ui.qi, quiz.length - 1)] : null, ans = ui.qp >= 0, N = quiz?.length ?? 0;
  const qMsg = ui.qr === N ? "Perfect. You read filings like a pro." : ui.qr >= Math.ceil(N * 0.66) ? "Nicely done. Most of the jargon is decoded." : "Good start. The feed’s plain headlines will help.";
  return (
    <div className="card" {...sx({ padding: 16, display: "flex", flexDirection: "column", gap: 12 })}>
      <div {...sx({ display: "flex", alignItems: "center", gap: 8 })}><h2 {...sx({ margin: 0, fontSize: "var(--ui-fs-nf-14)", fontWeight: 600, marginRight: "auto" })}>Decode the filing</h2><span className={"streak " + (ui.qs >= 2 ? "hot" : "")} title={`Best streak ${v.prefs.qb}`}><Ic w={11} fill d={<path d="M13 2 4 14h7l-1 8 9-12h-7z" />} /><span className="num">{ui.qs}</span> streak</span></div>
      {!quiz && <div className="nfskel" role="status" aria-label="Loading the quiz"><i /><i /><i /></div>}
      {quiz && !Q && <p {...sx({ margin: 0, fontSize: "var(--ui-fs-nf-12)", color: "var(--tx3)" })}>No filing of the quiz’s kinds in these days yet.</p>}
      {Q && !ui.qdone && <>
        <div {...sx({ display: "flex", flexDirection: "column", gap: 6 })}><span className="lbl">Exchange headline · <span className="num">{ui.qi + 1} of {N}</span></span><p {...sx({ margin: 0, padding: "10px 12px", "--r-ctl": "8px", borderRadius: "var(--r-ctl)", background: "var(--raise)", fontSize: "var(--ui-fs-nf-12)", lineHeight: 1.5, color: "var(--tx)" })}>“{Q.h}”</p><span {...sx({ fontSize: "var(--ui-fs-nf-11)", color: "var(--tx3)" })}>{Q.on ? `An example: filed by ${Q.co} on ${Q.on}.` : `Filed ${v.range === 7 ? "this week" : `in the last ${v.range} days`} by ${Q.co}.`} What does it mean?</span></div>
        <div role="group" aria-label="Pick a meaning" {...sx({ display: "flex", flexDirection: "column", gap: 6 })}>{Q.opts.map((o, i) => (
          <button type="button" key={o} className={"qo " + (!ans ? "" : i === Q.right ? "ok" : i === ui.qp ? "bad" : "dim")} disabled={ans} onClick={() => v.answer(i)}>{o}</button>))}</div>
        {ans && <div aria-live="polite" {...sx({ display: "flex", flexDirection: "column", gap: 8, animation: "nf752-rise .25s ease" })}>
          {ui.qp === Q.right ? <b {...sx({ fontSize: "var(--ui-fs-nf-12-5)", fontWeight: 600, color: "var(--pos)" })}>Correct!</b> : <b {...sx({ fontSize: "var(--ui-fs-nf-12-5)", fontWeight: 600, color: "var(--warn)" })}>Not quite — the green one is right.</b>}
          <span {...sx({ fontSize: "var(--ui-fs-nf-12)", lineHeight: 1.55, color: "var(--tx2)" })}>{Q.why}</span>
          <button type="button" className="btn sm" {...sx({ alignSelf: "flex-start" })} onClick={() => (ui.qi >= N - 1 ? set({ qdone: true }) : set({ qi: ui.qi + 1, qp: -1 }))}>{ui.qi >= N - 1 ? "See my score" : "Next filing →"}</button>
        </div>}
      </>}
      {Q && ui.qdone && <div {...sx({ display: "flex", flexDirection: "column", alignItems: "center", gap: 8, textAlign: "center", padding: "8px 0", animation: "nf752-rise .3s ease" })}><span className="lbl">You decoded</span><b className="num" {...sx({ fontSize: "var(--ui-fs-nf-27)", fontWeight: 600, color: "var(--acc)" })}>{ui.qr} of {N}</b><span {...sx({ fontSize: "var(--ui-fs-nf-12)", color: "var(--tx2)" })}>{qMsg} Best streak <b className="num">{v.prefs.qb}</b>.</span><button type="button" className="btn sm" onClick={() => set({ qi: 0, qp: -1, qr: 0, qs: 0, qdone: false })}>Play again</button></div>}
    </div>
  );
}

function MyNames({ v }: { v: View }) {
  const all = v.mine, shown = v.ui.mineAll || all.length <= MINE_FIRST + 1 ? all : all.slice(0, MINE_FIRST);
  const none = v.range === 7 ? "No filings this week" : `No filings in these ${v.range} days`;
  return (
    <div className="card" {...sx({ padding: 16, display: "flex", flexDirection: "column", gap: 4 })}>
      <div {...sx({ display: "flex", alignItems: "baseline", justifyContent: "space-between", marginBottom: 4 })}><h2 {...sx({ margin: 0, fontSize: "var(--ui-fs-nf-14)", fontWeight: 600 })}>My names</h2><span className="num" {...sx({ fontSize: "var(--ui-fs-nf-11)", color: "var(--tx3)" })}>{all.length === 1 ? "1 company" : `${nIN(all.length)} companies`}</span></div>
      {!all.length && <p {...sx({ margin: "4px 0", fontSize: "var(--ui-fs-nf-12)", color: "var(--tx3)" })}>The companies in your watchlists and portfolio show here. Add one below to follow its filings.</p>}
      {shown.map((m) => { const co = m.co || symLabel(m.sym), last = m.first != null ? v.words.map.get(m.first)?.t : null; return (
        <div key={m.sym} className={"mnx " + on(v.ui.coF === m.sym)}>
          <button type="button" className="mnr" aria-label={`Show only ${co} in the feed`} onClick={() => v.setCo(m.sym)}><span className="tile" {...sx({ width: 30, height: 30, fontSize: "var(--ui-fs-nf-11)" })}>{ini(co)}</span><span {...sx({ minWidth: 0, flex: 1 })}><b {...sx({ display: "block", fontSize: "var(--ui-fs-nf-12)", fontWeight: 600 })}>{co}</b><span {...sx({ display: "block", fontSize: "var(--ui-fs-nf-10-5)", color: "var(--tx3)", whiteSpace: "nowrap", overflow: "hidden", textOverflow: "ellipsis" })}>{m.first == null ? none : last || "…"}</span></span><span className="qb num">{m.n === 1 ? "1 filing" : `${nIN(m.n)} filings`}</span></button>
          <button type="button" className="ib x" aria-label={`Remove ${co} from My names`} onClick={() => v.rmName(m.sym, m.co)}><Ic w={13} d={<path d="M6 6l12 12M18 6 6 18" />} /></button>
        </div>); })}
      {all.length > shown.length && <button type="button" className="lnk" {...sx({ alignSelf: "flex-start", marginTop: 4 })} onClick={() => v.set({ mineAll: true })}>Show all {nIN(all.length)} ↓</button>}
      {v.ui.mineAll && all.length > MINE_FIRST + 1 && <button type="button" className="lnk" {...sx({ alignSelf: "flex-start", marginTop: 4 })} onClick={() => v.set({ mineAll: false })}>Show fewer ↑</button>}
      {v.sugg.length > 0 && <div {...sx({ borderTop: "1px solid var(--line)", marginTop: 8, paddingTop: 12, display: "flex", flexDirection: "column", gap: 8 })}><span className="lbl">Busy {v.range === 7 ? "this week" : "lately"} · add one</span><div {...sx({ display: "flex", gap: 6, flexWrap: "wrap" })}>
        {v.sugg.map((g) => <button type="button" key={g.sym} className="gchip" onClick={() => v.addName(g.sym, g.co)}>+ {g.co || symLabel(g.sym)}</button>)}</div></div>}
    </div>
  );
}

/** Catch me up (Play digest, F-9): the five newest filings worth a look, one per company, one at a time. */
function Story({ v }: { v: View }) {
  const { ui, set } = v, N = v.story.length, st = ui.story;
  const box = useRef<HTMLDivElement>(null), back = useRef<Element | null>(null);
  const open = st >= 0 && N > 0;
  useEffect(() => {
    if (!open) return;
    back.current = document.activeElement;
    box.current?.querySelector<HTMLElement>("button")?.focus();
    return () => { (back.current as HTMLElement | null)?.focus?.(); };
  }, [open]);
  if (!open) return null;
  const end = st >= N, id = end ? null : v.story[st], x = id != null ? v.byId.get(id) : null, w = id != null ? v.words.map.get(id) : null;
  const close = () => set({ story: -1 });
  const kr = v.all.filter((f) => f.lv === "key" && v.read.has(f.id)).length, kt = v.all.filter((f) => f.lv === "key").length;
  const day = x ? v.days[x.d] : null;
  return (
    <>
      <button type="button" className="ov" aria-label="Close catch-up" onClick={close} />
      <div ref={box} className="story" role="dialog" aria-modal="true" aria-labelledby="st-t" onKeyDown={(e) => { if (e.key === "Escape") { e.stopPropagation(); close(); } }}>
        <div {...sx({ padding: "16px 24px 0", display: "flex", flexDirection: "column", gap: 12 })}>
          <div className="segs" aria-hidden="true">{v.story.map((s, i) => <i key={s} className={end || i < st ? "done" : i === st ? "cur" : ""} />)}</div>
          <div {...sx({ display: "flex", alignItems: "center", gap: 8 })}><span className="lbl" {...sx({ color: "var(--acc)" })}>Catch me up</span>{end ? <span className="lbl">· Done</span> : <span className="lbl num">· {st + 1} of {N}</span>}
            <button type="button" className="ic" {...sx({ marginLeft: "auto", width: 30, height: 30 })} aria-label="Close" onClick={close}><Ic w={14} d={<path d="M6 6l12 12M18 6 6 18" />} /></button></div>
        </div>
        {!end && x && <div {...sx({ padding: "16px 24px 24px", display: "flex", flexDirection: "column", gap: 16, animation: "nf752-rise .3s ease" })} key={x.id}>
          <div {...sx({ display: "flex", gap: 12, alignItems: "center" })}><span className="tile" {...sx({ width: 44, height: 44, fontSize: "var(--ui-fs-nf-14)", background: "var(--acc)", color: "var(--accTx)" })}>{ini(v.coLabel(x))}</span><div><div {...sx({ fontSize: "var(--ui-fs-nf-14)", fontWeight: 600 })}>{v.coLabel(x)}</div><div {...sx({ fontSize: "var(--ui-fs-nf-11)", color: "var(--tx3)" })}>{day ? dayName(day) : ""}</div></div></div>
          <h2 id="st-t" {...sx({ margin: 0, fontSize: "var(--ui-fs-nf-22)", fontWeight: 600, lineHeight: 1.3 })}>{w ? w.t : <span className="nfskl" aria-label="Loading the filing" />}</h2>
          <div {...sx({ display: "flex", gap: 8, flexWrap: "wrap" })}><span className="qb tdot"><i {...sx({ background: gc(x.g) })} />{TOPICS[x.tp]}</span>{x.tone && x.lv !== "rtn" && <span className={"tone " + TONE_CLS[x.tone]}><i />{TL[x.tone]}</span>}</div>
          <p {...sx({ margin: 0, fontSize: "var(--ui-fs-nf-13)", lineHeight: 1.6, color: "var(--tx2)" })}>{MEANS[x.cat] || TOPIC_MEANS[x.tp]}</p>
          <div {...sx({ display: "flex", gap: 8, alignItems: "center" })}><button type="button" className="lnk" {...sx({ fontSize: "var(--ui-fs-nf-12)" })} onClick={() => { set({ story: -1 }); v.openF(x.id); }}>Open the filing →</button>
            <span {...sx({ marginLeft: "auto", display: "flex", gap: 8 })}><button type="button" className="btn" disabled={st === 0} onClick={() => set({ story: Math.max(0, st - 1) })}>Back</button>
              <button type="button" className="btn bp" onClick={() => { v.openF(x.id); set({ story: st + 1 }); }}>{st >= N - 1 ? "Finish" : "Next"}</button></span></div>
        </div>}
        {end && <div {...sx({ padding: 24, display: "flex", flexDirection: "column", alignItems: "center", gap: 12, textAlign: "center", animation: "nf752-rise .3s ease" })}>
          <div className="burst" aria-hidden="true">{Array.from({ length: 14 }, (_, i) => <span key={i} {...sx({ transform: `rotate(${(i * 360) / 14}deg)` })}><i {...sx({ background: ["var(--acc)", "var(--warn)", "var(--g2)", "var(--g3)", "var(--g5)"][i % 5], animationDelay: (i % 3) * 60 + "ms" })} /></span>)}
            <span className="tile" {...sx({ width: 64, height: 64, "--r-ctl": "99px", borderRadius: "var(--r-ctl)", background: "var(--acc)", color: "var(--accTx)", position: "relative", animation: "nf752-popin .45s cubic-bezier(.3,1.6,.5,1) both" })}><Ic w={30} sw={2.6} d={<path d="m5 12 5 5 9-10" />} /></span></div>
          <h2 id="st-t" {...sx({ margin: 0, fontSize: "var(--ui-fs-nf-22)", fontWeight: 600 })}>You’re caught up</h2>
          <p {...sx({ margin: 0, maxWidth: 400, fontSize: "var(--ui-fs-nf-13)", lineHeight: 1.6, color: "var(--tx2)" })}>That’s the {N} to know {v.range === 7 ? "this week" : "lately"}. <b className="num" {...sx({ color: "var(--tx)", fontWeight: 600 })}>{nIN(kr)} of {nIN(kt)} worth a look read</b> so far — the rest are one switch away.</p>
          <div {...sx({ display: "flex", gap: 8, flexWrap: "wrap", justifyContent: "center" })}><button type="button" className="btn bp" onClick={() => set({ story: -1, keyOnly: true, hideRtn: true })}>Show all worth a look</button><button type="button" className="btn" onClick={close}>Back to the feed</button></div>
        </div>}
      </div>
    </>
  );
}
