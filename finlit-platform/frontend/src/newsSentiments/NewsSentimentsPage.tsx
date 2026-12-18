// Task #709 (Chinmay Jain, 13 Dec 2026): "make these Ui changes and remove it from analyse a company section and add it to the news section in the
// menu". News sentiments (/timeline, /timeline/<SYMBOL>) rebuilt to the team's V3 "Filing desk" pack (finlit-news-sentiments: DESIGN-SPEC.md,
// UI-AUDIT.md, DATA-CONTRACT.md, src/), and listed under Results, IPO & news (lib/nav.ts).
//   Data: the real feed (GET /api/feed, kind news,result,document, filings only), 60 at a time, newest first. Duration, scope (Top stories, My
//   watchlist, My portfolio), search and announcement type go to the server, and the type counts come from GET /api/feed/counts (exact). The tone is
//   read from the filings loaded so far (a few older pages load by themselves when a tone is picked), and every such count says so in plain words.
//   One company (/timeline/<SYMBOL>, or the reader's "Show only SYMBOL"): the same workspace filtered to it, and below it the company's own section
//   from its report (CompanySection), as the page had before.
// Every word describes what was filed; nothing advises. Classes start ns- and live under .ns-root (styles/news-sentiments.css).
import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { useNavigate, useParams } from "react-router";
import { canon } from "../lib/aliases";
import { useSearchIndex, useSummary } from "../lib/api";
import { isoMinus, shortName, todayIST, useFeed, useFeedCounts, useFeedPages } from "../lib/feed";
import { usePortfolio } from "../lib/portfolio";
import { useDocTitle } from "../lib/title";
import { useWatchlist, watch } from "../lib/watchlist";
import "../styles/news-sentiments.css";
import "../styles/sentiments660ab.css";
import "../styles/news-sentiments751.css";   // task #751 E3: the tone scale card at the top, with Hide
import { CompanySection } from "./CompanySection";
import { Feed, type Token } from "./Feed";
import { FilterPanel, FilterRail } from "./FilterPanel";
import { HelpSection, ToneScaleCard } from "./HelpSection";
import { Masthead } from "./Masthead";
import { AUTO_PAGES, AUTO_ROWS, DEFAULT_FILTERS, DIGEST_SECONDS, DURATIONS, KIND, PAGE, QUICK_VIEWS, WINDOW_MAX, byTone, countByTone, countByType, emptyText, feedCountText, fromFeed, fromOf, notScoredNote,
  groupByDay, loadedLine, spanWords, tickerOf, typeCountsOf, typeLabel, viewOn, windowDays, type Filters } from "./model";
import { Toast } from "./primitives";
import { Reader } from "./Reader";
import { TONES, type ToneKey } from "./tone";
import { TopBar } from "./TopBar";
import { useDigest } from "./useDigest";

const OPEN_KEY = "finlit:ns:filters-open";
const nf = (n: number) => n.toLocaleString("en-IN");
const reduceMotion = () => typeof window !== "undefined" && !!window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches;

/** The filter panel starts hidden below 1100px (pack §5.5); Hide or Show is kept for the session. */
function firstOpen(): boolean {
  try { const v = sessionStorage.getItem(OPEN_KEY); if (v === "1" || v === "0") return v === "1"; } catch { /* storage blocked: the width decides */ }
  return typeof window === "undefined" || window.innerWidth > 1100;
}

function useDebounced<T>(v: T, ms: number): T {
  const [d, setD] = useState(v);
  useEffect(() => { const t = setTimeout(() => setD(v), ms); return () => clearTimeout(t); }, [v, ms]);
  return d;
}

export function NewsSentimentsPage() {
  const { symbol: raw = "" } = useParams();
  const symbol = raw ? canon(raw.toUpperCase()) : "";
  const nav = useNavigate();
  useEffect(() => { if (raw && symbol !== raw) nav(`/timeline/${symbol}`, { replace: true }); }, [raw, symbol]);   // eslint-disable-line react-hooks/exhaustive-deps

  const wl = useWatchlist(), pf = usePortfolio();
  const held = useMemo(() => [...new Set(pf.holdings.filter((h) => h.side !== "sell").map((h) => h.symbol.toUpperCase()))], [pf]);
  const watched = useMemo(() => [...new Set(wl.lists.flatMap((l) => l.symbols.map((s) => s.toUpperCase())))], [wl]);

  // one company: the last 90 days by default (a company files far fewer than the market); every company: the last 30 (the pack's default)
  const base: Filters = useMemo(() => ({ ...DEFAULT_FILTERS, duration: symbol ? "90" : "30" }), [symbol]);
  const [filters, setFilters] = useState<Filters>(base);
  const [filtersOpen, setOpenState] = useState(firstOpen);
  const setFiltersOpen = (v: boolean) => { setOpenState(v); try { sessionStorage.setItem(OPEN_KEY, v ? "1" : "0"); } catch { /* the choice lasts for this view */ } };
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [toast, setToast] = useState("");
  const toastTimer = useRef<ReturnType<typeof setTimeout> | undefined>(undefined);
  const say = useCallback((m: string) => { clearTimeout(toastTimer.current); setToast(m); toastTimer.current = setTimeout(() => setToast(""), 2400); }, []);
  useEffect(() => () => clearTimeout(toastTimer.current), []);

  // the search: an NSE symbol typed whole asks for that company; anything else is matched by the server in the company name and the title
  const q = useDebounced(filters.query.trim(), 300);
  const idx = useSearchIndex(true);
  const qSym = useMemo(() => { const u = q.toUpperCase(); return u && idx.data?.rows.some((r) => r[0].toUpperCase() === u) ? canon(u) : ""; }, [q, idx.data]);
  const scopeList = filters.scope === "watch" ? watched : filters.scope === "portfolio" ? held : null;
  let syms: string[] | null = scopeList;
  for (const p of [symbol, qSym].filter(Boolean)) syms = syms ? (syms.includes(p) ? [p] : []) : [p];
  const scoped = syms !== null, symbols = syms ?? [];
  const qText = qSym ? "" : q;

  const today = todayIST();
  const from = fromOf(filters.duration, today);
  const windowed = DURATIONS.find((d) => d.id === filters.duration)!.days <= WINDOW_MAX;
  const category = filters.types.length && filters.sub ? filters.sub : undefined;
  const list = useFeedPages(KIND, { scoped, symbols, q: qText, filed: true, topics: filters.types, category, limit: PAGE, ...(windowed ? { from, to: today } : {}) });
  const countOpts = { scoped, symbols, q: qText, filed: true, from: isoMinus(today, windowDays(filters.duration)), to: today };
  const counts = useFeedCounts(KIND, { ...countOpts, category });
  // the Subtype list (task #536): the categories within the ticked types; with none ticked it is the same question as above (one request)
  const subCounts = useFeedCounts(KIND, filters.types.length ? { ...countOpts, topics: filters.types } : { ...countOpts, category });
  const newest = useFeed(KIND, { filed: true, limit: 1 });
  const idxName = idx.data?.rows.find((r) => r[0].toUpperCase() === symbol)?.[1];
  const sum = useSummary(symbol, !!symbol);
  const name = sum.data?.profile.name ?? idxName ?? symbol;
  const co = symbol ? shortName(name) : "";
  useDocTitle(symbol ? `${co}: filings, news & sentiment` : "News sentiments",
    symbol ? `${name}'s exchange filings, news and investor presentations, each with the tone of its wording, and the company's own filings section.`
      : "Every exchange filing, newest first, with the tone of its wording on a calm three-step scale, and filters by date, scope, type and tone.");

  const loaded = useMemo(() => (list.data?.pages || []).flat().map(fromFeed), [list.data]);
  const inDates = useMemo(() => loaded.filter((i) => i.date >= from), [loaded, from]);
  const last = loaded[loaded.length - 1];
  const more = !!list.hasNextPage && (!last || last.date >= from);
  const visible = useMemo(() => byTone(inDates, filters.tones), [inDates, filters.tones]);
  const toneCounts = useMemo(() => countByTone(inDates), [inDates]);   // facet: every filter but the tone itself
  const noneNote = useMemo(() => notScoredNote(inDates), [inDates]);   // task #736: why the loaded Not scored filings have no score
  // the type counts: the server's (exact, over at most 62 days); when the whole view is loaded and no type is ticked, the loaded filings' own counts,
  // exact for every duration (90 days included) and the same filings the tone counts read
  const allLoaded = !list.isLoading && !list.isError && !more && !filters.types.length && !category;
  const typeCounts = allLoaded ? countByType(inDates) : typeCountsOf(counts.data);
  const filtered = scoped || !!qText || !!filters.types.length || !!category;
  const filed = allLoaded ? inDates.length : counts.data ? (filters.types.length && typeCounts ? filters.types.reduce((a, t) => a + (typeCounts[t] ?? 0), 0) : counts.data.total) : null;
  const allFiled = allLoaded ? inDates.length : counts.data && !filters.types.length ? counts.data.total : null;
  const countSpan = allLoaded ? (filters.duration === "today" ? "today" : `in the last ${DURATIONS.find((d) => d.id === filters.duration)!.days} days`) : spanWords(filters.duration);

  // most filings read Neutral, so a tone can leave few of the 60 loaded: older pages load by themselves until a screenful matches (at most 8 pages)
  const nPages = list.data?.pages.length ?? 0;
  useEffect(() => {
    if (filters.tones.length && visible.length < AUTO_ROWS && more && !list.isFetchingNextPage && !list.isError && nPages < AUTO_PAGES) list.fetchNextPage();
  }, [filters.tones.length, visible.length, more, list.isFetchingNextPage, list.isError, nPages]);   // eslint-disable-line react-hooks/exhaustive-deps

  const visIds = useMemo(() => visible.map((i) => i.id), [visible]);
  const current = selectedId && visIds.includes(selectedId) ? selectedId : (visible.find((i) => i.tone === "pos" || i.tone === "neg") ?? visible[0])?.id ?? null;
  const at = current ? visIds.indexOf(current) : -1;
  const item = at >= 0 ? visible[at] : null;
  const related = item && item.symbol ? visible.filter((i) => i.symbol === item.symbol && i.id !== item.id) : [];

  const step = useCallback((dir: number) => {
    const n = at + dir;
    if (n < 0 || n >= visIds.length) return false;
    setSelectedId(visIds[n]);
    return true;
  }, [at, visIds]);
  const digest = useDigest({ seconds: DIGEST_SECONDS, advance: () => step(1),
    onEnd: () => say(more ? "That was the last filing loaded. Load older filings to go on." : "That was the last filing in this view") });
  const select = (id: string) => { setSelectedId(id); digest.restart(); };

  // keep the filing in the reader in sight in the feed while the digest plays (the feed scrolls on its own, never the page)
  useEffect(() => {
    if (!digest.playing || !current) return;
    const box = document.getElementById("ns-feed-scroll"), row = box?.querySelector<HTMLElement>(`tr[data-id="${current}"]`);
    if (box && row && (row.offsetTop < box.scrollTop || row.offsetTop + row.offsetHeight > box.scrollTop + box.clientHeight)) box.scrollTo?.({ top: Math.max(0, row.offsetTop - 80), behavior: reduceMotion() ? "auto" : "smooth" });
  }, [current, digest.playing]);

  const goSymbol = (s: string) => nav(s ? `/timeline/${encodeURIComponent(s)}` : "/timeline");
  const reset = () => { setFilters(base); if (symbol) goSymbol(""); };
  const toggleTone = (k: ToneKey) => setFilters((f) => ({ ...f, tones: f.tones.includes(k) ? f.tones.filter((x) => x !== k) : f.tones.concat(k) }));
  const toggleWatch = (s: string) => {
    const on = watched.includes(s);
    if (on) watch.remove(s); else watch.add(s);
    say(on ? `Removed ${s} from your watchlist` : `Added ${s} to your watchlist`);
  };
  const jumpDay = (date: string) => {
    const box = document.getElementById("ns-feed-scroll"), el = document.getElementById("ns-day-" + date);
    if (!box || !el) return;
    const behavior = reduceMotion() ? "auto" : "smooth";
    box.scrollTo?.({ top: el.offsetTop, behavior });
    box.closest(".ns-feed")?.scrollIntoView?.({ block: "nearest", behavior });
  };

  // the active filters as removable tokens
  const tokens: Token[] = [];
  if (filters.query.trim()) tokens.push({ key: "q", label: "“" + filters.query.trim() + "”", remove: () => setFilters((f) => ({ ...f, query: "" })) });
  if (symbol) tokens.push({ key: "sym", label: symbol, remove: () => goSymbol("") });
  if (filters.scope !== "top") tokens.push({ key: "scope", label: filters.scope === "watch" ? "My watchlist" : "My portfolio", remove: () => setFilters((f) => ({ ...f, scope: "top" })) });
  if (filters.duration !== base.duration) tokens.push({ key: "dur", label: DURATIONS.find((d) => d.id === filters.duration)!.full, remove: () => setFilters((f) => ({ ...f, duration: base.duration })) });
  filters.tones.forEach((k) => tokens.push({ key: "t-" + k, label: TONES[k].label, remove: () => setFilters((f) => ({ ...f, tones: f.tones.filter((x) => x !== k) })) }));
  filters.types.forEach((t) => tokens.push({ key: "y-" + t, label: typeLabel(t), remove: () => setFilters((f) => ({ ...f, sub: "", types: f.types.filter((x) => x !== t) })) }));
  if (category) tokens.push({ key: "sub", label: category, remove: () => setFilters((f) => ({ ...f, sub: "" })) });

  const ticker = useMemo(() => tickerOf(inDates), [inDates]);
  const groups = useMemo(() => groupByDay(visible), [visible]);
  const state: "loading" | "error" | "ready" = list.isLoading ? "loading" : list.isError && !loaded.length ? "error" : "ready";
  const nScope = filters.scope === "watch" ? watched.length : filters.scope === "portfolio" ? held.length : 1;
  const newestDate = newest.data?.[0]?.date ?? null;
  const updated = newestDate ? new Date(newestDate + "T00:00:00Z").toLocaleDateString("en-GB", { day: "numeric", month: "short", timeZone: "UTC" }) : null;
  const lean = toneCounts.pos + toneCounts.neg;
  const subs = filters.types.length ? { busy: subCounts.isLoading, list: (subCounts.data?.categories ?? []) as [string, number][] } : null;

  return (
    <div className="wrap ns-root">
      <TopBar query={filters.query} onQuery={(v) => setFilters((f) => ({ ...f, query: v }))} digest={digest} updated={updated}
        updatedTitle={newestDate ? `The newest filing held is dated ${updated} ${newestDate.slice(0, 4)}` : undefined}
        tickerItems={ticker} onTickerOpen={(it) => { setFilters((f) => ({ ...f, tones: [] })); select(it.id); }} />

      <div className="ns-main">
        <Masthead counts={toneCounts} noneNote={noneNote} activeTones={filters.tones} onToggleTone={toggleTone} tape={visible} selectedId={current} onSelect={select} onJumpDay={jumpDay} today={today}
          countsNote={state === "ready" ? loadedLine(inDates.length, filed, filters.duration, more, filtered) : state === "loading" ? "Loading the filings…" : "The filings could not be loaded just now."} />

        <ToneScaleCard />{/* task #751 E3: the tone scale, the first block under the page's header, with Hide */}

        <div className="ns-stack-12">
          <div className="ns-quick" role="group" aria-label="Quick views">
            <span className="ns-label">Quick views</span>
            {QUICK_VIEWS.map((v) => {
              const on = viewOn(v, filters);
              const n = v.id === "all" ? (allFiled ?? null) : v.id === "lean" ? null : typeCounts ? v.types.reduce((a, t) => a + (typeCounts[t] ?? 0), 0) : null;
              return (
                <button key={v.id} type="button" className={"ns-pill" + (on ? " is-on" : "")} aria-pressed={on}
                  onClick={() => setFilters((f) => ({ ...f, sub: "", tones: v.tones.slice(), types: v.types.slice() }))}>
                  {v.label}<span className="ns-pill__count ns-num">{v.id === "lean" ? (state === "ready" ? `${nf(lean)} of ${nf(inDates.length)} loaded` : "…") : n === null ? "…" : nf(n)}</span>
                </button>
              );
            })}
          </div>

          <div className={"ns-workspace" + (filtersOpen ? "" : " is-railed")}>
            {filtersOpen ? (
              <FilterPanel filters={filters} setFilters={setFilters} typeCounts={typeCounts} subs={subs}
                typesNote={!allLoaded && counts.isError ? "The type counts could not be loaded just now." : `Counts: every filing of each type ${countSpan}, of any tone.`}
                watchCount={watched.length} portfolioCount={held.length} activeCount={tokens.length} onHide={() => setFiltersOpen(false)} onReset={reset}
                onPortfolioEmpty={() => say("Add holdings in My portfolio to see their filings here")} />
            ) : (
              <FilterRail activeCount={tokens.length} onShow={() => setFiltersOpen(true)} />
            )}
            <Feed groups={groups} selectedId={current} onSelect={select} today={today} filtersOpen={filtersOpen} onToggleFilters={() => setFiltersOpen(!filtersOpen)}
              activeCount={tokens.length} countText={feedCountText(visible.length, inDates.length, filed, more, filters.tones.length > 0)} tokens={tokens} state={state}
              emptyText={emptyText({ duration: filters.duration, scope: filters.scope, nScope, newest: newestDate, today, more, toneOn: filters.tones.length > 0,
                filtered: filtered || filters.tones.length > 0 })}
              onReset={reset} more={more} loadingMore={list.isFetchingNextPage} onLoadMore={() => list.fetchNextPage()} onRetry={() => list.refetch()} />
            <Reader item={item} related={related} position={at >= 0 ? `${at + 1} of ${visIds.length}${more ? " loaded" : ""}` : ""} onPrev={() => { step(-1); digest.restart(); }}
              onNext={() => { step(1); digest.restart(); }} canPrev={at > 0} canNext={at >= 0 && at < visIds.length - 1} digest={digest} today={today}
              watched={!!item && watched.includes(item.symbol)} onToggleWatch={() => item && toggleWatch(item.symbol)} onlySymbol={symbol}
              onOnlySymbol={goSymbol} onSelect={select} />
          </div>
        </div>

        {symbol && <CompanySection symbol={symbol} name={name} ready={!!sum.data} failed={sum.isError} today={today} />}

        <HelpSection />
      </div>
      <Toast message={toast} />
    </div>
  );
}
