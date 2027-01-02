// Task #750 (Global search panel rework; the team's developer pack of 16 Dec 2026, reference/preview/index.html is the exact design): the search
// panel that opens from the header on every page (Ctrl K or "/", Ctrl / on Learn & pages). One box over companies (NSE and BSE), mutual funds,
// ETFs, indices, news, the site's pages and the Learn guides; tabs with counts, filters, the table of figures, and a preview of the highlighted
// result (a details sheet on a phone). The ranking is lib/searchPanel.ts (pack 04); the data is ./gspData.ts. Layout follows the panel's own width
// (container queries in styles/gsp750.css), so it fits any box. Information only: every word describes, none advises.
import { useCallback, useEffect, useLayoutEffect, useMemo, useRef, useState, useSyncExternalStore } from "react";
import { useNavigate } from "react-router";
import { useQueries } from "@tanstack/react-query";
import { useGold } from "../../lib/premium";
import { useAuthMaybe } from "../../lib/auth";
import { useUIMaybe } from "../../lib/ui";
import { mayWatch, watchOpen } from "../../lib/watchGate";
import { watch, useWatchlist } from "../../lib/watchlist";
import { useFundWishlist, useWishRows } from "../../lib/fundWishlist";
import { visits, type Visit } from "../../lib/recentVisits";
import { etfGet, type EtfList } from "../../lib/etf";
import { todayIST } from "../../lib/globalSearch";
import {
  CAP_OPTIONS, GROUP_NAME, NO_SCORE, NO_STOCK_FILTER, RATING_WORD, SORTS, TABS, ago, didYouMean, emptyLine, fmtCount, groupsOf, lastSession, movingMost, moversTitle, norm, passesStock,
  ratingKey, remember, runSearch, sortStocks, statusLine, stockFilterCount, toneWord, tries, type Ent, type FundE, type LearnE,
  type RatingKey, type StockFilter, type StockSort, type TabKey,
} from "../../lib/searchPanel";
import { scoreBand, trendAlignment } from "../../lib/prismTechnical";
import { useScores, type ScoreItem } from "../../lib/mfScore";
import { etfE, fundE, PAGES_E, useGspData, type FundFilter } from "./gspData";
import { cardFor, useIndexGuide, type Act, type PreviewCtx } from "./gspPreview";
import {
  BackSvg, Chev, ClockSvg, FilterSvg, IconTile, Logo, RowStar, ScoreCell, SearchSvg, TableHead, TrendCell, XSvg, Ring, dir, inr, num, pct,
  RATING_CLASS, trendCls, trendWord, type Locked,
} from "./gspParts";
import "../../styles/gsp750.css";

const PAGE = 40;
const RECENT_KEY = "flsearch-recentq";
const readRecent = (): string[] => { try { const v = JSON.parse(localStorage.getItem(RECENT_KEY) || "[]"); return Array.isArray(v) ? v.filter((x) => typeof x === "string").slice(0, 6) : []; } catch { return []; } };
const saveRecent = (v: string[]) => { try { localStorage.setItem(RECENT_KEY, JSON.stringify(v)); } catch { /* storage unavailable: not remembered */ } };
const JUMP = ["/advanced-score-screener", "/sectors", "/results", "/holdings"];
const ALIGN_OPTIONS = (trendAlignment(30, 30)?.cells ?? []).map((c) => [c.code, c.label] as [string, string]);

/** The words of the query that start a word of the text, marked (as the pack's hl()). */
function Hl({ text, toks }: { text: string; toks: readonly string[] }) {
  if (!toks.length) return <>{text}</>;
  const parts = text.split(/(\s+|[()&,.-])/);
  return <>{parts.map((p, i) => {
    const n = norm(p);
    const t = n && toks.find((x) => n.startsWith(x));
    if (!t) return <span key={i}>{p}</span>;
    const L = Math.min(p.length, t.length);
    return <span key={i}><mark>{p.slice(0, L)}</mark>{p.slice(L)}</span>;
  })}</>;
}
const HlSym = ({ sym, toks }: { sym: string; toks: readonly string[] }) => {
  const qc = toks.join("");
  return qc && sym.toLowerCase().startsWith(qc) ? <><mark>{sym.slice(0, qc.length)}</mark>{sym.slice(qc.length)}</> : <>{sym}</>;
};

type Sec = { id: string; title: React.ReactNode; aria: string; items: Ent[]; head?: "stock" | "fund" | "etf" | null; tiles?: boolean; more?: { tab: TabKey; n: number }; right?: React.ReactNode; cls?: string };
const kindOf = (a: Ent[]) => (a.length && a.every((o) => o.k === a[0].k) && (a[0].k === "stock" || a[0].k === "fund" || a[0].k === "etf") ? a[0].k : null);
const KIND_WORD: Partial<Record<Ent["k"], string>> = { stock: "Stock", fund: "Fund", etf: "ETF", index: "Index" };

export function SearchOverlay({ open, onClose, startTab = "all", req = 0 }: { open: boolean; onClose: () => void; startTab?: "all" | "pages"; req?: number }) {
  const first: TabKey = startTab === "pages" ? "learn" : "all";
  const [q, setQ] = useState("");
  const [tab, setTab] = useState<TabKey>(first);
  const [act, setAct] = useState(0);
  const [limit, setLimit] = useState(PAGE);
  const [sort, setSort] = useState<StockSort>("mc");
  const [f, setF] = useState<StockFilter>(NO_STOCK_FILTER);
  const [fundF, setFundF] = useState<FundFilter>({ cat: "", plan: "" });
  const [etfCat, setEtfCat] = useState("");
  const [recent, setRecent] = useState<string[]>(readRecent);
  const [sheet, setSheet] = useState<string | null>(null);   // the id of the result shown in the details sheet
  const [fsheet, setFsheet] = useState(false);
  const [toast, setToast] = useState("");
  const [narrow, setNarrow] = useState(false);              // the panel is too narrow for the preview pane: a row opens the details sheet
  const [detail, setDetail] = useState<string | null>(null); // the highlighted row whose company file may load (after a short pause on it)
  const input = useRef<HTMLInputElement>(null);
  const box = useRef<HTMLDivElement>(null);
  const list = useRef<HTMLDivElement>(null);
  const back = useRef<HTMLElement | null>(null);
  const nav = useNavigate();
  const today = todayIST();
  const gold = useGold();
  const auth = useAuthMaybe();
  const ui = useUIMaybe();
  const locked: Locked = gold ? null : auth?.user ? "member" : "visitor";
  const free = auth?.showcase, lockOf = (sym: string): Locked => (locked === "member" && free?.includes(sym) ? null : locked);   // task #879: the example company's score is open to every signed-in member
  const D = useGspData(open, q, tab, fundF, etfCat);
  const wl = useWatchlist();
  const fw = useFundWishlist();
  const seenRaw = useSyncExternalStore(visits.subscribe, () => JSON.stringify(visits.get()), () => "[]");

  /* ---------------- open, close, the shortcuts */
  useEffect(() => {
    if (!open) return;
    back.current = document.activeElement as HTMLElement | null;
    setQ(""); setAct(0); setTab(first); setLimit(PAGE); setSheet(null); setFsheet(false);
    const t = window.setTimeout(() => input.current?.focus(), 20);
    const prev = document.body.style.overflow;
    document.body.style.overflow = "hidden";
    document.documentElement.setAttribute("data-gsp-open", "");   // the phone's header, bottom bar and floating buttons step aside (gsp750.css)
    return () => { window.clearTimeout(t); document.body.style.overflow = prev; document.documentElement.removeAttribute("data-gsp-open"); back.current?.focus?.(); };
  }, [open]);   // eslint-disable-line react-hooks/exhaustive-deps
  useEffect(() => { if (open && req) { setTab(first); input.current?.focus(); } }, [req]);   // eslint-disable-line react-hooks/exhaustive-deps
  useLayoutEffect(() => {
    const el = box.current;
    if (!open || !el || typeof ResizeObserver === "undefined") return;
    const ro = new ResizeObserver(() => setNarrow(el.clientWidth <= 900));
    ro.observe(el);
    return () => ro.disconnect();
  }, [open]);
  useEffect(() => { if (!toast) return; const t = window.setTimeout(() => setToast(""), 2200); return () => window.clearTimeout(t); }, [toast]);

  /* ---------------- the search */
  const R = useMemo(() => runSearch(D.lists, q), [D.lists, q]);
  const toks = R.query.core.length ? R.query.core : R.query.toks;
  const empty = !R.query.toks.length;
  const stocksF = useMemo(() => (empty ? D.stocks : R.stock.map((x) => x.o)).filter((s) => passesStock(s, f)), [empty, D.stocks, R.stock, f]);
  const fundsF = useMemo(() => R.fund.map((x) => x.o), [R.fund]);
  const nF = stockFilterCount(f);
  const filtersOn = tab === "stock" ? nF > 0 : tab === "fund" ? !!(fundF.cat || fundF.plan) : tab === "etf" ? !!etfCat : false;
  const counts = { stock: stocksF.length, fund: fundsF.length, etf: R.etf.length, index: R.index.length, news: R.news.length, learn: R.learn.length };

  /* recently viewed: the visitor's own visits (newest first, ten), with today's figures */
  const seen = useMemo(() => JSON.parse(seenRaw) as Visit[], [seenRaw]);
  const fundCodes = useMemo(() => seen.filter((v) => v.k === "mf").map((v) => Number(v.id)).filter((n) => n > 0).slice(0, 10), [seen]);
  const fundRows = useWishRows(fundCodes, open && tab === "all" && empty && fundCodes.length > 0);
  const etfSyms = useMemo(() => seen.filter((v) => v.k === "etf").map((v) => v.id).slice(0, 10), [seen]);
  const etfQs = useQueries({ queries: etfSyms.map((s) => ({ queryKey: ["gsp", "etf-one", s], queryFn: () => etfGet<EtfList>(`/api/etf?q=${encodeURIComponent(s)}&limit=3`), enabled: open && tab === "all" && empty, staleTime: 300_000, retry: 0 })) });
  const bySym = useMemo(() => new Map(D.stocks.map((s) => [s.sym, s])), [D.stocks]);
  const seenItems = useMemo(() => {
    const out: { o: Ent; at: number }[] = [];
    for (const v of seen) {
      if (out.length >= 10) break;
      if (v.k === "stock") { const s = bySym.get(v.id); if (s) out.push({ o: s, at: v.at }); }
      else if (v.k === "mf") { const r = fundRows.data?.items.find((x) => String(x.code) === v.id); if (r) out.push({ o: fundE(r, undefined), at: v.at }); }
      else { const i = etfSyms.indexOf(v.id), r = i >= 0 ? etfQs[i]?.data?.items.find((x) => x.symbol === v.id) : undefined; if (r) out.push({ o: etfE(r, 0, undefined), at: v.at }); }
    }
    return out;
  }, [seen, bySym, fundRows.data, etfQs, etfSyms]);
  const seenAt = useMemo(() => new Map(seenItems.map((x) => [x.o.id, x.at])), [seenItems]);

  const sections = useMemo<Sec[]>(() => {
    const out: Sec[] = [];
    if (empty) {
      if (tab === "all") {
        if (seenItems.length) out.push({ id: "seen", title: <>Recently viewed <em className="rvn">{seenItems.length}</em></>, aria: "Recently viewed", items: seenItems.map((x) => x.o), tiles: true });
        const day = lastSession(D.stocks);   // the last session, so the two lists stay before the open, at weekends and on holidays
        const mine = movingMost(D.stocks.filter((s) => s.held && (!day || s.date === day)));
        const tMine = moversTitle("Your holdings", day, today), tBig = moversTitle("Large companies", day, today);
        if (mine.length) out.push({ id: "mine", title: tMine, aria: tMine, items: mine, head: "stock" });
        const big = day ? movingMost(D.stocks.filter((s) => s.rank <= 200 && s.date === day)) : [];
        if (big.length) out.push({ id: "big", title: tBig, aria: tBig, items: big, head: "stock" });
        out.push({ id: "jump", title: "Jump to a page", aria: "Jump to a page", items: JUMP.map((p) => PAGES_E.find((x) => x.path === p)).filter((x): x is (typeof PAGES_E)[number] => !!x) });
      } else if (tab === "stock") {
        const arr = sortStocks(stocksF, sort);
        out.push({ id: "stocks", title: <>{arr.length.toLocaleString("en-IN")} companies{filtersOn ? " match your filters" : ""}</>, aria: "Companies", items: arr.slice(0, limit), head: "stock", more: arr.length > limit ? { tab: "stock", n: arr.length - limit } : undefined });
      } else if (tab === "fund") out.push({ id: "funds", title: "Largest funds", aria: "Largest funds", items: D.fundsTop, head: "fund" });
      else if (tab === "etf") out.push({ id: "etfs", title: "Most traded ETFs", aria: "Most traded ETFs", items: D.etfsTop, head: "etf" });
      else if (tab === "index") out.push({ id: "ix", title: <>Main indices{D.indexAsOf ? ` · ${new Date(D.indexAsOf + "T00:00:00+05:30").toLocaleDateString("en-IN", { day: "numeric", month: "short" })}` : ""}</>, aria: "Main indices", items: D.mainIndices });
      else if (tab === "news") out.push({ id: "news", title: "Latest company news", aria: "Latest company news", items: D.newsLatest });
      else if (tab === "learn") {
        const areas = [...new Set(PAGES_E.map((p) => p.area))];
        for (const a of areas) out.push({ id: "a:" + a, title: a, aria: a, items: PAGES_E.filter((p) => p.area === a) });
        if (D.docs.length) out.push({ id: "guides", title: "Guides in Learn", aria: "Guides in Learn", items: D.docs });
      }
      return out.filter((s) => s.items.length || s.id === "stocks");
    }
    if (tab === "all") {
      for (const g of groupsOf(R, stocksF)) {
        const total = g.key === "stock" ? stocksF.length : g.items.length;
        out.push({ id: g.key, title: GROUP_NAME[g.key], aria: GROUP_NAME[g.key], items: g.items.slice(0, g.limit), head: kindOf(g.items.slice(0, g.limit)), more: total > g.limit ? { tab: g.key, n: total } : undefined });
      }
      return out;
    }
    let arr: Ent[] = [];
    if (tab === "stock") arr = stocksF;
    else if (tab === "fund") arr = fundsF;
    else if (tab === "etf") arr = R.etf.map((x) => x.o);
    else arr = (R[tab] as { o: Ent }[]).map((x) => x.o);
    if (arr.length) out.push({ id: tab, title: `${arr.length.toLocaleString("en-IN")} ${GROUP_NAME[tab as Exclude<TabKey, "all">].toLowerCase()}`, aria: GROUP_NAME[tab as Exclude<TabKey, "all">], items: arr.slice(0, limit), head: kindOf(arr), more: arr.length > limit ? { tab, n: arr.length - limit } : undefined });
    return out;
  }, [empty, tab, seenItems, D.stocks, D.fundsTop, D.etfsTop, D.mainIndices, D.indexAsOf, D.newsLatest, D.docs, stocksF, sort, limit, filtersOn, R, fundsF, today]);

  const items = useMemo(() => sections.flatMap((s) => s.items), [sections]);
  const fundCodesOn = useMemo(() => items.filter((o): o is FundE => o.k === "fund").map((o) => o.code), [items]);
  const fsQ = useScores(fundCodesOn, open && !locked && fundCodesOn.length > 0);
  const fScore = useMemo(() => new Map((fsQ.data?.items || []).filter((it) => it.code != null).map((it) => [it.code as number, it])), [fsQ.data]);
  const cur = items[Math.min(act, items.length - 1)] ?? null;
  const noResults = !empty && !items.length && !D.busy;
  // task #660 (27 Dec 2026, M): a misspelt company is known from the list in hand, so "Did you mean" shows at once, while the other lists are still asked
  const asking = !empty && !items.length && D.busy && D.ready && !filtersOn && (tab === "all" || tab === "stock");
  const near = useMemo(() => ((noResults && !filtersOn) || asking ? didYouMean(D.stocks, q) : []), [noResults, filtersOn, asking, D.stocks, q]);
  useEffect(() => { setAct(0); setLimit(PAGE); list.current?.scrollTo?.({ top: 0 }); }, [q, tab, f, fundF, etfCat, sort]);
  // the highlighted company's file loads only after it has stayed highlighted for a moment (pack 05 L-12: no requests for rows passed over)
  useEffect(() => { setDetail(null); if (!cur) return; const t = window.setTimeout(() => setDetail(cur.id), 150); return () => window.clearTimeout(t); }, [cur]);

  /* ---------------- actions */
  const starred = useCallback((id: string): boolean | null => {
    if (id.startsWith("s:")) return wl.lists.some((l) => l.symbols.includes(id.slice(2)));
    if (id.startsWith("f:")) return fw.has(Number(id.slice(2)));
    return null;   // the site has no ETF watchlist: no star on an ETF (asked on the task)
  }, [wl, fw]);
  const nameOf = (id: string) => items.find((o) => o.id === id)?.name ?? seenItems.find((x) => x.o.id === id)?.o.name ?? "It";
  const onStar = (id: string) => {
    const name = nameOf(id);
    if (id.startsWith("s:")) {
      const sym = id.slice(2), on = !!starred(id);
      // task #702: the plan is asked first, as on the company report. The panel closes when the answer is another page (sign in, the plans)
      if (ui && !watchOpen(ui)) { onClose(); return; }
      if (ui && !on && !mayWatch(ui, watch.get(), sym)) { if (!ui.has("gold")) onClose(); return; }
      if (on) watch.remove(sym); else watch.add(sym, undefined, bySym.get(sym)?.price ?? null);
      setToast(on ? `${name} removed from your watchlist` : `${name} added to your watchlist`);
    } else if (id.startsWith("f:")) {
      const r = fw.toggle(Number(id.slice(2)));
      setToast(r === "added" ? `${name} added to your funds wishlist` : r === "removed" ? `${name} removed from your funds wishlist` : r === "full" ? "Your funds wishlist holds 100 funds: remove one first" : "Sign in to keep a funds wishlist");
    }
  };
  const guide = useIndexGuide(cur?.k === "index" && detail === cur.id ? cur.name : null);
  const pathOf = (o: Ent, what: Act): { to: string; ext?: boolean } | null => {
    switch (o.k) {
      case "stock": return { to: what === "prism" ? `/prism/${encodeURIComponent(o.sym)}` : what === "compare" ? `/compare?c=${encodeURIComponent(o.sym)}` : `/stocks/${encodeURIComponent(o.sym)}` };
      case "fund": return { to: what === "compare" ? `/funds/compare?ids=${o.code}` : `/funds/${o.code}` };
      case "etf": return { to: what === "compare" ? `/etfs/compare?symbols=${encodeURIComponent(o.sym)}` : `/etfs/${encodeURIComponent(o.sym)}` };
      case "index": {
        if (what === "guide") { const g = guide.data?.results.find((r) => r.kind === "doc" && r.to && norm(r.title) === norm(o.name)); return { to: g?.to || "/learn" }; }
        return { to: gold ? "/premium/markets#valuations" : "/markets" };
      }
      case "news": return what === "company" && o.sym ? { to: `/stocks/${encodeURIComponent(o.sym)}` } : { to: o.href, ext: o.external };
      default: return { to: o.path };
    }
  };
  const go = (o: Ent | null, what: Act = "report", newTab = false) => {
    if (!o) return;
    const p = pathOf(o, what);
    if (!p) return;
    if (q.trim()) { const next = remember(recent, q.trim()); setRecent(next); saveRecent(next); }
    if (o.k === "fund") visits.add({ k: "mf", id: String(o.code), name: o.name, sub: o.amc });
    if (o.k === "etf") visits.add({ k: "etf", id: o.sym, name: o.name, sub: o.house || undefined });
    if (p.ext || newTab) { window.open(p.to, "_blank", "noopener,noreferrer"); if (!newTab) onClose(); return; }
    onClose(); nav(p.to);
  };
  const fill = (t: string) => { setQ(t); setTab("all"); setSheet(null); input.current?.focus(); };
  const switchTab = (k: TabKey) => { setTab(k); setLimit(PAGE); };
  const moveTab = (d: number) => { const i = TABS.findIndex((t) => t[0] === tab); switchTab(TABS[(i + d + TABS.length) % TABS.length][0]); };
  const browse = (type: "industry" | "sector", name: string) => {
    setF({ ...NO_STOCK_FILTER, [type]: name }); setQ(""); switchTab("stock");
    setToast(`Showing ${name} companies — clear the filter to see all`);
  };
  const clearFilters = () => { setF(NO_STOCK_FILTER); setFundF({ cat: "", plan: "" }); setEtfCat(""); };
  const onKey = (e: React.KeyboardEvent) => {
    const n = items.length;
    if (e.key === "ArrowDown") { e.preventDefault(); if (n) setAct((a) => (a + 1) % n); }
    else if (e.key === "ArrowUp") { e.preventDefault(); if (n) setAct((a) => (a - 1 + n) % n); }
    else if (e.key === "Enter") { e.preventDefault(); if (cur) go(cur, "report", e.ctrlKey || e.metaKey); }
    else if (e.key === "Tab" && !e.altKey) { e.preventDefault(); moveTab(e.shiftKey ? -1 : 1); }
    else if (e.key === "Escape") { e.preventDefault(); if (sheet) setSheet(null); else if (q) setQ(""); else onClose(); }
  };
  useEffect(() => { list.current?.querySelector<HTMLElement>(`[data-i="${act}"]`)?.scrollIntoView?.({ block: "nearest" }); }, [act]);
  const onScroll = () => {
    const l = list.current, m = sections.find((s) => s.more && s.id !== "all");
    if (l && m && tab !== "all" && l.scrollTop + l.clientHeight > l.scrollHeight - 160) setLimit((x) => (x >= items.length ? x + PAGE : x));
  };

  if (!open) return null;

  /* ---------------- the pieces */
  const ctx: PreviewCtx = {
    today, pricesAt: D.pricesAt, locked, lockOf, detail: !!cur && detail === cur.id, uni: (s) => D.uniBy.get(s), stock: (s) => bySym.get(s), starred, onStar, onFill: fill,
    indices: D.indices, news: R.news.length ? R.news.map((x) => x.o) : D.newsLatest, pages: PAGES_E, docs: D.docs,
  };
  let i = -1;
  const rowProps = (o: Ent) => {
    const idx = ++i;
    const isAct = idx === act;
    return {
      idx, isAct,
      attrs: {
        role: "option", id: `gsp-o-${idx}`, "data-i": idx, "aria-selected": isAct,
        onMouseMove: () => { if (!narrow && idx !== act) setAct(idx); },
        onClick: (e: React.MouseEvent) => { setAct(idx); if (narrow) setSheet(o.id); else if (e.detail >= 2) go(o); },
        onDoubleClick: () => { if (!narrow) go(o); },
      },
    };
  };
  const star = (o: Ent) => { const on = starred(o.id); return on == null ? <span className="gsp-rstar-x" /> : <RowStar on={on} name={o.name} onToggle={() => onStar(o.id)} />; };
  const row = (o: Ent) => {
    const { idx, isAct, attrs } = rowProps(o);
    const base = `gsp-row${isAct ? " act" : ""}`;
    if (o.k === "stock") {
      const locked = lockOf(o.sym), al = !locked && o.st != null ? `, short-term ${trendWord(o.st)}, long-term ${trendWord(o.lt)}` : "";
      const rk = ratingKey(o.prism, o.label);
      const label = `${o.name}, ${inr(o.price)}, ${pct(o.chg)} today${!locked && o.prism != null && rk ? `, Prism Fundamental ${Math.round(o.prism)} ${RATING_WORD[rk]}` : ""}${o.held ? ", you own it" : ""}${al}`;
      return (
        <div key={o.id + idx} className={`${base} gsp-tbl t-stock${o.held ? " is-own" : ""}`} {...attrs} aria-label={label}>
          <Logo name={o.name} src={o.logo} />
          <span className="gsp-m"><span className="gsp-t"><span className="nm" title={o.name}><Hl text={o.name} toks={toks} /></span>{o.held && <span className="mine">Yours</span>}</span>
            <span className="gsp-s gsp-s1">{o.industry || o.sector || "—"} · {o.bse ? "BSE" : <HlSym sym={o.sym} toks={toks} />}</span></span>
          <span className="gsp-px num"><b>{inr(o.price)}</b><span className={dir(o.chg)}>{pct(o.chg)}</span></span>
          <ScoreCell v={o.prism} label={o.label} none={NO_SCORE[o.score === "rated" ? "error" : o.score].cell} locked={locked} />
          <TrendCell v={o.st} which="st" locked={locked} />
          <TrendCell v={o.lt} which="lt" locked={locked} />
          {star(o)}
          {!locked && o.st != null && <span className="gsp-s2"><i>ST</i> <b className={trendCls(scoreBand(o.st))}>{trendWord(o.st)}</b> · <i>LT</i> <b className={o.lt == null ? "flat" : trendCls(scoreBand(o.lt))}>{trendWord(o.lt)}</b></span>}
          {(locked || o.st == null) && <span className="gsp-s2">{o.industry || o.sector || "—"} · {o.bse ? "BSE" : o.sym}</span>}
        </div>
      );
    }
    if (o.k === "fund") return (
      <div key={o.id + idx} className={`${base} gsp-tbl t-fund`} {...attrs} aria-label={`${o.name}, ${o.amc}, ${o.cat}, ${o.plan} plan`}>
        <Logo name={o.amc} src={o.logo} round />
        <span className="gsp-m"><span className="gsp-t"><span className="nm" title={o.name}><Hl text={o.name} toks={toks} /></span></span><span className="gsp-s">{o.amc} · {o.cat} · {o.plan}{o.alt && o.plan === "Direct" ? " (regular also)" : ""}</span></span>
        <span className="gsp-px num"><b>{inr(o.nav, o.nav != null && o.nav < 100 ? 4 : 2)}</b><span className={dir(o.chg)}>{pct(o.chg)}</span></span>
        <FundScore it={fScore.get(o.code)} loaded={!!fsQ.data} locked={locked} />
        <span className={`c-n num ${dir(o.r1y)}`}>{pct(o.r1y, 1)}</span>
        <span className={`c-n num ${dir(o.r3y)}`}>{pct(o.r3y, 1)}</span>
        {star(o)}
      </div>
    );
    if (o.k === "etf") return (
      <div key={o.id + idx} className={`${base} gsp-tbl t-etf`} {...attrs} aria-label={`${o.name}, ${inr(o.price)}, ${pct(o.chg)} today`}>
        <Logo name={o.house || o.name} src={o.logo} round />
        <span className="gsp-m"><span className="gsp-t"><span className="nm" title={o.name}><Hl text={o.name} toks={toks} /></span></span><span className="gsp-s">{o.cat} · {o.house} · <HlSym sym={o.sym} toks={toks} /></span></span>
        <span className="gsp-px num"><b>{inr(o.price)}</b><span className={dir(o.chg)}>{pct(o.chg)}</span></span>
        <span className={`c-n num ${dir(o.r1y)}`}>{pct(o.r1y, 1)}</span>
        <span className={`c-n num ${dir(o.c3y)}`}>{pct(o.c3y, 1)}</span>
        <span className="c-n num">{o.turn == null ? "—" : `₹${num(o.turn, o.turn < 10 ? 1 : 0)} Cr`}</span>
        {star(o)}
      </div>
    );
    if (o.k === "index") return (
      <div key={o.id + idx} className={base} {...attrs} aria-label={`${o.name}, ${num(o.val, 2)}, ${pct(o.chg)} today`}>
        <IconTile kind="index" />
        <span className="gsp-m"><span className="gsp-t"><span className="nm"><Hl text={o.name} toks={toks} /></span><span className="tagk">Index</span></span><span className="gsp-s">{o.desc}</span></span>
        <span className="gsp-px num"><b>{num(o.val, 2)}</b><span className={dir(o.chg)}>{pct(o.chg)}</span></span>
        <span className="nr" />
      </div>
    );
    if (o.k === "news") { const s = o.sym ? bySym.get(o.sym) : undefined; return (
      <div key={o.id + idx} className={base} {...attrs} aria-label={`${o.name}, ${o.company}`}>
        {s ? <Logo name={s.name} src={s.logo} /> : <IconTile kind="news" />}
        <span className="gsp-m"><span className="gsp-t"><span className="nm"><Hl text={o.name} toks={toks} /></span></span><span className="gsp-s">{o.company} · {new Date(o.date + "T00:00:00+05:30").toLocaleDateString("en-IN", { day: "numeric", month: "short" })} · {o.cat}</span></span>
        <span className="nr">{o.tone && <span className={`tone ${o.tone}`}>{toneWord(o.tone)}</span>}</span>
      </div>
    ); }
    const l = o as LearnE;
    return (
      <div key={o.id + idx} className={base} {...attrs} aria-label={l.name}>
        <IconTile kind={l.k} />
        <span className="gsp-m"><span className="gsp-t"><span className="nm"><Hl text={l.name} toks={toks} /></span></span><span className="gsp-s">{l.k === "page" ? `${l.area} · ${l.desc}` : l.sub}</span></span>
        <span className="nr">{l.k === "page" ? "Page" : "Guide"}</span>
      </div>
    );
  };
  const tile = (o: Ent) => {
    const { isAct, attrs } = rowProps(o);
    const at = seenAt.get(o.id);
    let lg: React.ReactNode, sub = "", px = "", chg: number | null = null, mid: React.ReactNode = null, score: React.ReactNode = null;
    if (o.k === "stock") {
      const u = D.uniBy.get(o.sym), locked = lockOf(o.sym);
      lg = <Logo name={o.name} src={o.logo} size="sm" />; sub = o.industry || o.sector; px = inr(o.price); chg = o.chg;
      mid = !locked && o.st != null ? <><span className="rv-r">ST <b className={trendCls(scoreBand(o.st))}>{trendWord(o.st)}</b></span><span className="rv-r">LT <b className={o.lt == null ? "flat" : trendCls(scoreBand(o.lt))}>{trendWord(o.lt)}</b></span></>
        : <span className="rv-r">1Y <b className={dir(u?.return_1y)}>{pct(u?.return_1y, 1)}</b></span>;
      const rk = ratingKey(o.prism, o.label);
      if (!locked && o.prism != null && rk) score = <><Ring v={o.prism} rk={rk} size={20} w={2.5} /><span className={RATING_CLASS[rk]}>{RATING_WORD[rk]}</span></>;
    } else if (o.k === "fund") {
      lg = <Logo name={o.amc} src={o.logo} round size="sm" />; sub = o.cat; px = inr(o.nav, o.nav != null && o.nav < 100 ? 4 : 2); chg = o.chg;
      mid = <><span className="rv-r">1Y <b className={dir(o.r1y)}>{pct(o.r1y, 1)}</b></span><span className="rv-r">3Y <b className={dir(o.r3y)}>{pct(o.r3y, 1)}</b> a yr</span></>;
    } else if (o.k === "etf") {
      lg = <Logo name={o.house || o.name} src={o.logo} round size="sm" />; sub = o.cat + " ETF"; px = inr(o.price); chg = o.chg;
      mid = <><span className="rv-r">1Y <b className={dir(o.r1y)}>{pct(o.r1y, 1)}</b></span><span className="rv-r">3Y <b className={dir(o.c3y)}>{pct(o.c3y, 1)}</b> a yr</span></>;
      score = <span className="rv-tag">{o.turn == null ? "" : `₹${num(o.turn, 0)} Cr a day`}</span>;
    }
    const kw = KIND_WORD[o.k] ?? "";
    const on = starred(o.id);
    return (
      <div key={"t" + o.id} className={`gsp-row rv-tile k-${o.k}${isAct ? " act" : ""}${o.k === "stock" && o.held ? " is-own" : ""}${on ? " st-on" : ""}`} {...attrs} aria-label={`${o.name}, ${kw}, ${px}, ${pct(chg)} today, viewed ${ago(at)}`}>
        <div className="rv-top">{lg}<div className="rv-id"><b title={o.name}>{o.name}</b><span>{kw} · {sub}</span></div>{on != null && <RowStar on={on} name={o.name} onToggle={() => onStar(o.id)} />}</div>
        <div className="rv-px num"><b>{px}</b><span className={`rv-chg ${dir(chg)}`}>{pct(chg)}</span></div>
        <div className="rv-mid num">{mid}</div>
        <div className="rv-foot"><span className="rv-sc">{score}</span><span className="rv-ago">{ago(at)}</span></div>
      </div>
    );
  };

  const recentRow = tab === "all" && empty && (
    <div className="gsp-start">
      <div className="qrow">
        {recent.length > 0 && <><span className="ql">Recent searches</span>{recent.slice(0, 5).map((r) => <button key={r} type="button" className="gsp-chip c-sm" onClick={() => fill(r)}><ClockSvg />{r}</button>)}
          <button type="button" className="qclear" aria-label="Clear recent searches" onClick={() => { setRecent([]); saveRecent([]); }}>Clear</button><span className="qsep" aria-hidden="true" /></>}
        <span className="ql">Try</span>{tries(recent).map((r) => <button key={r} type="button" className="gsp-chip c-sm ghost" onClick={() => fill(r)}>{r}</button>)}
      </div>
    </div>
  );
  const BrowseChip = R.browse && !filtersOn && (tab === "all" || tab === "stock") && !empty
    ? <div className="gsp-intent">Browse <button type="button" className="gsp-chip" onClick={() => browse(R.browse!.type, R.browse!.name)}><b>{R.browse.name}</b> · {R.browse.n.toLocaleString("en-IN")} companies →</button></div> : null;
  const intentNote = tab === "all" && !empty && (R.query.intent.etf ? <div className="gsp-intent">Showing ETFs first because you typed “etf”.</div>
    : R.query.intent.fund && groupsOf(R, stocksF)[0]?.key !== "learn" ? <div className="gsp-intent">Showing mutual funds first because you typed “{R.query.fundWord}”.</div> : null);
  const noRes = noResults && (filtersOn ? (
    <div className="gsp-empty"><h3>Nothing matches these filters</h3><p>{empty ? "Try fewer filters." : `“${q.trim()}” has results without them.`}</p><div className="gsp-chips"><button type="button" className="gsp-chip" onClick={clearFilters}>Clear filters</button></div></div>
  ) : (
    <div className="gsp-empty"><h3>No results for “{q.trim()}”</h3><p>Check the spelling, or search by company name, ticker, fund house or page.{D.newsBusy ? " The news is still being searched." : ""}</p>
      {near.length ? <><p className="dym">Did you mean</p><div className="gsp-chips">{near.map((s) => <button key={s.id} type="button" className="gsp-chip" onClick={() => fill(s.name)}>{s.name}</button>)}</div></>
        : <div className="gsp-chips">{["reliance", "sbi", "gold etf", "nifty 50"].map((r) => <button key={r} type="button" className="gsp-chip" onClick={() => fill(r)}>{r}</button>)}</div>}
    </div>
  ));
  const early = asking && near.length > 0 && (
    <div className="gsp-empty"><p className="dym">Did you mean</p><div className="gsp-chips">{near.map((s) => <button key={s.id} type="button" className="gsp-chip" onClick={() => fill(s.name)}>{s.name}</button>)}</div>
      <p role="status">Still looking in funds, ETFs, guides and news…</p></div>
  );
  const emptyFiltered = empty && tab === "stock" && !stocksF.length && filtersOn && (
    <div className="gsp-empty"><h3>Nothing matches these filters</h3><p>Try fewer filters.</p><div className="gsp-chips"><button type="button" className="gsp-chip" onClick={clearFilters}>Clear filters</button></div></div>
  );

  const stat = !D.ready ? (D.failed ? "The company list could not be loaded just now." : "Loading the company list…")
    : empty ? (tab === "all" ? emptyLine(D.listed, D.indices.length || 0) : tab === "stock" ? `${Math.min(limit, stocksF.length).toLocaleString("en-IN")} of ${stocksF.length.toLocaleString("en-IN")} shown` : `${items.length} shown`)
    : D.busy && !items.length ? "Searching…" : statusLine(counts);
  const sortedSecs = sections;
  const cardOf = cur ? cardFor(cur, ctx) : null;
  const sheetItem = sheet ? items.find((o) => o.id === sheet) ?? null : null;
  const sheetCard = sheetItem ? cardFor(sheetItem, { ...ctx, detail: true }) : null;
  const pv = !narrow && items.length > 0;

  return (
    <div className="gsp" role="dialog" aria-modal="true" aria-label="Search FinLit">
      <div className="gsp-scrim" onClick={onClose} />
      <div className="gsp-box" ref={box}>
        <div className="gsp-top">
          <button type="button" className="gsp-back" aria-label="Close search" onClick={onClose}><BackSvg /></button>
          <label className={`gsp-field${q ? " has" : ""}`}>
            <SearchSvg />
            <span className="gsp-sr">Search</span>
            <input ref={input} className="gsp-q" type="search" value={q} placeholder="Company, ticker, fund, ETF, index or page" autoComplete="off" autoCorrect="off" spellCheck={false} enterKeyHint="search"
              role="combobox" aria-expanded={items.length > 0} aria-controls={items.length ? sections.filter((s) => s.items.length).map((s) => listId(s.id)).join(" ") : "gspList"} aria-autocomplete="list" aria-activedescendant={cur ? `gsp-o-${Math.min(act, items.length - 1)}` : undefined}
              onChange={(e) => setQ(e.target.value)} onKeyDown={onKey} />
            {(D.busy || D.newsBusy) && q && <span className="gsp-spin" aria-hidden="true" />}
            <button type="button" className="gsp-clear" aria-label="Clear search" onClick={() => { setQ(""); input.current?.focus(); }}><XSvg /></button>
          </label>
          <button type="button" className="gsp-esc" aria-label="Close search" onClick={onClose}>Esc</button>
        </div>
        <div className="gsp-tabs" role="tablist" aria-label="Result type">
          {TABS.map(([k, l]) => {
            const n = k === "all" ? (empty ? null : Object.values(counts).reduce((a, b) => a + b, 0)) : counts[k];
            return (
              <button key={k} type="button" role="tab" id={`gsp-tab-${k}`} aria-selected={tab === k} aria-controls="gspList" tabIndex={-1} className={`gsp-tab${!empty && n === 0 ? " zero" : ""}`}
                onClick={() => { switchTab(k); if (!narrow) input.current?.focus(); }}>
                {l}{!empty && n != null && <span className="c">{fmtCount(n)}</span>}
              </button>
            );
          })}
          <button type="button" role="tab" aria-selected={false} tabIndex={-1} className="gsp-tab t-gl" disabled title="Global markets search is coming soon">Global <span className="t-soon">Soon</span></button>
        </div>
        {(tab === "stock" || tab === "fund" || tab === "etf") && (
          <div className="gsp-filters">
            {tab === "stock" && <>
              <Sel on={!!f.sector} label="Sector" value={f.sector} onChange={(v) => setF({ ...f, sector: v })} all="All sectors"
                options={Object.keys(D.sectors).sort().map((s) => [s, `${s} · ${D.sectors[s].toLocaleString("en-IN")}`])} />
              <Sel on={!!f.industry} label="Industry" value={f.industry} onChange={(v) => setF({ ...f, industry: v })} all="All industries"
                options={Object.keys(D.industries).sort().map((s) => [s, `${s} · ${D.industries[s]}`])} />
              <Sel on={!!f.cap} label="Company size" value={f.cap} onChange={(v) => setF({ ...f, cap: v as StockFilter["cap"] })} all="Any size" options={CAP_OPTIONS} />
              {!locked && <Sel on={!!f.band} label="Prism Fundamental" value={f.band} onChange={(v) => setF({ ...f, band: v as RatingKey | "" })} all="Any Prism Fundamental"
                options={(["S", "H", "A", "W", "P"] as RatingKey[]).map((k) => [k, "Prism Fundamental: " + RATING_WORD[k]])} />}
              {!locked && <Sel on={!!f.trend} label="Trend alignment" value={f.trend} onChange={(v) => setF({ ...f, trend: v })} all="Any trend alignment" options={ALIGN_OPTIONS} />}
              <button type="button" className="ftog" aria-pressed={f.mine} onClick={() => setF({ ...f, mine: !f.mine })}>Only mine</button>
              <button type="button" className="ftog fmob" aria-pressed={nF > 0} onClick={() => setFsheet(true)}><FilterSvg />Filters{nF ? ` · ${nF}` : ""}</button>
              {nF > 0 && <button type="button" className="fclear" onClick={() => setF(NO_STOCK_FILTER)}>Clear</button>}
            </>}
            {tab === "fund" && <>
              <Sel on={!!fundF.cat} label="Fund category" value={fundF.cat} onChange={(v) => setFundF({ ...fundF, cat: v })} all="All categories" options={D.fundCats.map((c) => [c, c.replace(/^.*?\s-\s/, "")])} keep />
              <Sel on={!!fundF.plan} label="Plan" value={fundF.plan} onChange={(v) => setFundF({ ...fundF, plan: v as FundFilter["plan"] })} all="Direct and regular" options={[["Direct", "Direct plans"], ["Regular", "Regular plans"]]} keep />
              {(fundF.cat || fundF.plan) && <button type="button" className="fclear" onClick={() => setFundF({ cat: "", plan: "" })}>Clear</button>}
            </>}
            {tab === "etf" && <>
              <Sel on={!!etfCat} label="ETF category" value={etfCat} onChange={setEtfCat} all="All ETF types" options={D.etfFacets.filter((c) => c.count > 0).map((c) => [c.key, c.label])} keep />
              {etfCat && <button type="button" className="fclear" onClick={() => setEtfCat("")}>Clear</button>}
            </>}
          </div>
        )}
        <div className={`gsp-body${pv ? "" : " nopv"}`}>
          {/* the choices are the rows alone: each section's rows are a listbox of their own, its heading and buttons stand beside it */}
          <div className="gsp-list" id="gspList" role="group" aria-label="Search results" tabIndex={tab === "learn" || tab === "news" || tab === "index" ? 0 : undefined /* no button in it: the keyboard scrolls the list itself */} ref={list} onScroll={onScroll}>
            {recentRow}
            {BrowseChip}
            {intentNote}
            {tab === "stock" && empty && (
              <div className="sortbar">Sort <span className="gsp-seg" role="group" aria-label="Sort companies">{SORTS.filter(([k]) => !(locked && k === "prism")).map(([k, l]) => <button key={k} type="button" aria-pressed={sort === k} onClick={() => setSort(k)}>{l}</button>)}</span></div>
            )}
            {sortedSecs.map((s) => (
              <section key={s.id} className={`gsp-sec${s.tiles ? " is-rv" : ""}`} aria-label={s.aria}>
                <div className="gsp-h"><span>{s.title}</span>
                  {s.tiles ? <RvControls n={s.items.length} onClear={() => visits.clear()} />
                    : s.more && tab === "all" ? <button type="button" className="gsp-more" onClick={() => switchTab(s.more!.tab)}>See all {s.more.n.toLocaleString("en-IN")} →</button> : null}
                </div>
                {s.tiles ? <RvStrip id={listId(s.id)} label={s.aria} many={s.items.length > 4}>{s.items.map(tile)}</RvStrip>
                  : <>{s.head && <TableHead kind={s.head} />}{s.items.length > 0 && <div className={`gsp-opts${s.more && tab !== "all" ? " has-more" : ""}`} role="listbox" id={listId(s.id)} aria-label={s.aria}>{s.items.map(row)}</div>}</>}
                {s.more && tab !== "all" && <div className="loadmore"><button type="button" onClick={() => setLimit((x) => x + PAGE)}>Show 40 more · {s.more.n.toLocaleString("en-IN")} left</button></div>}
              </section>
            ))}
            {tab === "index" && empty && D.indices.length > 0 && <div className="listnote">Search any of the {D.indices.length.toLocaleString("en-IN")} NSE and BSE indices by name.</div>}
            {noRes}{early}
            {emptyFiltered}
          </div>
          {pv && (
            <aside className="gsp-pre" aria-label="Preview">
              {cardOf ? <><div className="pv" aria-live="polite">{cardOf.body}</div>
                <div className="pv-act">{cardOf.actions.map((a) => <button key={a.what} type="button" className={`gsp-btn${a.pri ? " pri" : ""}`} onClick={() => go(cur, a.what)}>{a.label}</button>)}</div></>
                : <div className="pv-empty">Move through the list to preview a result here.</div>}
            </aside>
          )}
        </div>
        <div className="gsp-foot">
          <span className="keys"><span><span className="gsp-kbd">↑</span><span className="gsp-kbd">↓</span> move</span><span><span className="gsp-kbd">Enter</span> open</span><span><span className="gsp-kbd">Tab</span> next type</span><span><span className="gsp-kbd">Esc</span> clear · close</span></span>
          <span className="gsp-stat" aria-live="polite" title={typeof stat === "string" ? stat : undefined}>{stat}</span><span className="gsp-disc">Information only, not advice.</span>
        </div>
      </div>
      {sheetItem && sheetCard && (
        <div className="gsp-sheet open" role="dialog" aria-modal="true" aria-label="Result details">
          <div className="gsp-sc" onClick={() => setSheet(null)} />
          <div className="gsp-sp" tabIndex={-1} ref={(el) => el?.focus({ preventScroll: true })} onKeyDown={(e) => { if (e.key === "Escape") { e.stopPropagation(); setSheet(null); } }}>
            <div className="grab" />
            <button type="button" className="gsp-sx" aria-label="Close details" onClick={() => setSheet(null)}><XSvg /></button>
            <div className="pv">{sheetCard.body}</div>
            <div className="pv-act">{sheetCard.actions.map((a) => <button key={a.what} type="button" className={`gsp-btn${a.pri ? " pri" : ""}`} onClick={() => go(sheetItem, a.what)}>{a.label}</button>)}</div>
            <div className="sp-disc">Information only, not advice.</div>
          </div>
        </div>
      )}
      {fsheet && <FilterSheet f={f} locked={locked} sectors={D.sectors} industries={D.industries} onClose={() => setFsheet(false)} onApply={(x) => { setF(x); setFsheet(false); }} />}
      <div className={`gsp-toast${toast ? " on" : ""}`} role="status">{toast}</div>
    </div>
  );
}

/** The id of a section's listbox, named by the search box as what it controls. */
const listId = (id: string) => "gsp-l-" + id.toLowerCase().replace(/[^a-z0-9]+/g, "-");

/** A filter drop-down as a pill; gold when set. `keep` shows it on a phone too (funds and ETFs have no Filters sheet). */
function Sel({ on, label, value, onChange, all, options, keep }: { on: boolean; label: string; value: string; onChange: (v: string) => void; all: string; options: readonly (readonly [string, string])[]; keep?: boolean }) {
  return (
    <span className={`fsel${on ? " on" : ""}${keep ? " keep" : ""}`}>
      <select aria-label={label} value={value} onChange={(e) => onChange(e.target.value)}>
        <option value="">{all}</option>
        {options.map(([v, l]) => <option key={v} value={v}>{l}</option>)}
      </select>
    </span>
  );
}

/** The fund score column: the ring and its word (Gold), a lock otherwise. */
function FundScore({ it, loaded, locked }: { it: ScoreItem | undefined; loaded: boolean; locked: Locked }) {
  if (locked) return <ScoreCell v={null} label={null} locked={locked} what="The Fund score" />;
  return <ScoreCell v={it?.final ?? null} label={it?.label ?? null} none={loaded ? "Not rated" : "…"} />;
}

/** Recently viewed: ‹ › when more than four, and Clear. */
function RvControls({ n, onClear }: { n: number; onClear: () => void }) {
  return (
    <span className="rv-ctl">
      {n > 4 && <>
        <button type="button" className="rv-nav" data-rvnav="-1" aria-label="Show earlier items" onClick={(e) => scrollStrip(e, -1)}><Chev d={-1} /></button>
        <button type="button" className="rv-nav" data-rvnav="1" aria-label="Show more recently viewed" onClick={(e) => scrollStrip(e, 1)}><Chev d={1} /></button>
      </>}
      <button type="button" className="gsp-more" onClick={onClear}>Clear</button>
    </span>
  );
}
function scrollStrip(e: React.MouseEvent, d: number) {
  const st = (e.currentTarget as HTMLElement).closest(".gsp-sec")?.querySelector<HTMLElement>(".rv-strip");
  st?.scrollBy?.({ left: d * st.clientWidth * 0.9, behavior: "smooth" });
}
function RvStrip({ id, label, many, children }: { id: string; label: string; many: boolean; children: React.ReactNode }) {
  const ref = useRef<HTMLDivElement>(null);
  const [edge, setEdge] = useState({ start: true, end: false });
  useEffect(() => {
    const st = ref.current;
    if (!st) return;
    const upd = () => {
      const max = st.scrollWidth - st.clientWidth - 2;
      setEdge({ start: st.scrollLeft <= 14, end: st.scrollLeft >= max - 12 });
      const sec = st.closest(".gsp-sec");
      const l = sec?.querySelector<HTMLButtonElement>('[data-rvnav="-1"]'), r = sec?.querySelector<HTMLButtonElement>('[data-rvnav="1"]');
      if (l) l.disabled = st.scrollLeft <= 14;
      if (r) r.disabled = st.scrollLeft >= max - 12;
    };
    upd();
    st.addEventListener("scroll", upd, { passive: true });
    return () => st.removeEventListener("scroll", upd);
  }, [children]);
  return <div className={`rv-wrap${many ? " many" : ""}${edge.start ? " at-start" : ""}${edge.end ? " at-end" : ""}`}><div className="rv-strip" role="listbox" aria-orientation="horizontal" id={id} aria-label={label} ref={ref}>{children}</div></div>;
}

/** The phone's filter sheet: every company filter in one place, applied together. */
function FilterSheet({ f, locked, sectors, industries, onClose, onApply }: { f: StockFilter; locked: Locked; sectors: Record<string, number>; industries: Record<string, number>; onClose: () => void; onApply: (f: StockFilter) => void }) {
  const [x, setX] = useState(f);
  const opt = (o: Record<string, number>) => Object.keys(o).sort().map((s) => <option key={s} value={s}>{s} · {o[s].toLocaleString("en-IN")}</option>);
  return (
    <div className="gsp-sheet fsheet open" role="dialog" aria-modal="true" aria-label="Filters">
      <div className="gsp-sc" onClick={onClose} />
      <div className="gsp-sp">
        <div className="grab" />
        <button type="button" className="gsp-sx" aria-label="Close filters" onClick={onClose}><XSvg /></button>
        <div className="fs-body">
          <h4>Filter companies</h4>
          <label>Sector<select value={x.sector} onChange={(e) => setX({ ...x, sector: e.target.value })}><option value="">All sectors</option>{opt(sectors)}</select></label>
          <label>Industry<select value={x.industry} onChange={(e) => setX({ ...x, industry: e.target.value })}><option value="">All industries</option>{opt(industries)}</select></label>
          <label>Company size<select value={x.cap} onChange={(e) => setX({ ...x, cap: e.target.value as StockFilter["cap"] })}><option value="">Any size</option>{CAP_OPTIONS.map(([k, l]) => <option key={k} value={k}>{l}</option>)}</select></label>
          {!locked && <label>Prism Fundamental<select value={x.band} onChange={(e) => setX({ ...x, band: e.target.value as RatingKey | "" })}><option value="">Any</option>{(["S", "H", "A", "W", "P"] as RatingKey[]).map((k) => <option key={k} value={k}>{RATING_WORD[k]}</option>)}</select></label>}
          {!locked && <label>Trend alignment<select value={x.trend} onChange={(e) => setX({ ...x, trend: e.target.value })}><option value="">Any</option>{ALIGN_OPTIONS.map(([k, l]) => <option key={k} value={k}>{l}</option>)}</select></label>}
          <label className="chk"><input type="checkbox" checked={x.mine} onChange={(e) => setX({ ...x, mine: e.target.checked })} /> Only companies I own</label>
          <div className="fs-row"><button type="button" className="gsp-btn" onClick={() => onApply(NO_STOCK_FILTER)}>Clear all</button><button type="button" className="gsp-btn pri" onClick={() => onApply(x)}>Show results</button></div>
        </div>
      </div>
    </div>
  );
}

