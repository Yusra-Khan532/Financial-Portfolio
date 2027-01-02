// Task #750: the search panel's data. Everything the panel shows comes from these live answers, gathered into the shapes of lib/searchPanel.ts:
//  · companies   /api/stocks/search-index (every NSE and BSE company, its NSE sector and industry, market value) joined to the one live price of
//                /api/search/quotes (the same price the company page shows; the list and the preview never show two figures, pack 05 L-09) and to
//                /api/screener/universe (the preview's figures, and the Prism figures on a plan that has them: null otherwise, never guessed)
//  · funds       /api/mf with inst=fund (ETFs never in Mutual funds, pack 04 §4), one row per scheme (lib/searchPanel onePerFund)
//  · ETFs        /api/etf (search, or the most traded)        · indices  /api/indices (all of them; the main ones are its `key`)
//  · news        /api/feed?kind=news (search, or the latest)   · pages    the site's own menu (lib/navMenu)   · guides  /api/learn/search
//  · held        the visitor's equity portfolio (lib/portfolio), the same list the Dashboard reads: "Yours", "Only mine" and the holdings movers
// Nothing is fetched until the panel opens; the server searches wait for a pause in typing.
import { useEffect, useMemo, useState } from "react";
import { keepPreviousData, useQuery } from "@tanstack/react-query";
import { apiGet, useSearchIndex, useSearchQuotes } from "../../lib/api";
import { etfGet, type EtfItem, type EtfList, type Facet } from "../../lib/etf";
import { mfGet, type FundFilters, type FundList, type FundRow } from "../../lib/mf";
import { useUniverse, type Row } from "../../lib/screener";
import { usePortfolio } from "../../lib/portfolio";
import { heldSymbols } from "../../lib/worldAlerts";
import { amcLogo, quoteMap, type Quotes } from "../../lib/globalSearch";
import { SEARCHABLE, sectionTitle } from "../../lib/navMenu";
import { ALIASES } from "../../lib/nav";
import { capFirst } from "../../lib/dots";
import {
  countBy, norm, onePerFund, parseQuery, scoreState, stocksFromIndex, toneOf, wordsMatch,
  type DocE, type EtfE, type FundE, type IndexE, type Lists, type NewsE, type PageE, type StockE, type StockExtra,
} from "../../lib/searchPanel";

export function useDebounced<T>(v: T, ms: number): T {
  const [d, setD] = useState(v);
  useEffect(() => { const t = window.setTimeout(() => setD(v), ms); return () => window.clearTimeout(t); }, [v, ms]);
  return d;
}

type News = { id: number; title: string; symbol: string | null; company: string | null; source: string | null; link: string | null; date: string; category: string | null; sentiment?: { band: string } | null };
type Doc = { kind: string; title: string; to: string | null; sub: string };
type IndexRow = { code: string; name: string; group: string; exchange: string; close: number | null; changePct: number | null; date: string | null; valDate?: string | null };
export type Indices = { items: IndexRow[]; key: string[]; asOf: string | null; live: boolean; marketOpen: boolean };

/** "Equity Scheme - Flexi Cap Fund" -> "Flexi Cap Fund"; "PPFAS Mutual Fund" -> "PPFAS". */
export const shortCat = (c: string | null | undefined) => capFirst((c || "").replace(/^.*?\s-\s/, ""));
export const shortAmc = (a: string | null | undefined) => (a || "").replace(/\s*Mutual Fund$/i, "").trim();

export function fundE(r: FundRow & { alt?: boolean }, logos: Quotes["amcLogos"] | undefined): FundE {
  const cat = shortCat(r.category), amc = shortAmc(r.amc);
  const name = r.name.replace(/\s*[-–(]\s*(direct|regular)\b.*$/i, "").replace(/\s*-\s*growth.*$/i, "").trim();
  return {
    k: "fund", id: "f:" + r.code, code: r.code, name, amc, cat, plan: r.plan, nav: r.nav, chg: r.change, date: r.navDate,
    r1y: r.r1y, r3y: r.r3y ?? null, r5y: r.r5y, aum: r.aum ?? null, ter: r.ter ?? null, logo: amcLogo(r.amc, logos), alt: !!r.alt, _n: norm(`${name} ${amc} ${cat} ${r.plan}`),
  };
}
export function etfE(r: EtfItem, i: number, logos: Quotes["amcLogos"] | undefined): EtfE {
  const cat = r.categoryLabel || "Other", house = r.fundHouse || "";
  return {
    k: "etf", id: "e:" + r.symbol, sym: r.symbol, name: r.name, house, cat, catKey: r.category || "none", price: r.price, chg: r.changePct, date: r.priceDate,
    r1y: r.ret1y, c3y: r.cagr3y, lo: r.low52, hi: r.high52, turn: r.avgTurnover == null ? null : r.avgTurnover / 1e7, rank: r.rank ?? i, logo: amcLogo(r.fundHouse, logos),
    _n: norm(`${r.name} ${r.symbol} ${cat} ${house}`),
  };
}
/** The index names people type: "banknifty", "nifty fifty", "sensex". */
const IX_ALIAS: Record<string, string> = { "nifty 50": "nifty fifty nifty50", "nifty bank": "banknifty bank nifty", "bse sensex": "sensex", "nifty next 50": "niftynext50 junior nifty", "india vix": "vix volatility", "nifty it": "niftyit", "nifty midcap 100": "midcap", "nifty smallcap 100": "smallcap", "nifty financial services": "finnifty" };
export function indexE(r: IndexRow, main: ReadonlySet<string>): IndexE {
  const n = norm(r.name);
  return { k: "index", id: "i:" + r.code, code: r.code, name: r.name, val: r.close, chg: r.changePct, desc: [r.group, r.exchange].filter(Boolean).join(" · "), date: r.date, main: main.has(r.code), _n: norm(`${r.name} ${IX_ALIAS[n] ?? ""} ${r.exchange}`) };
}
export const newsE = (n: News): NewsE => ({
  k: "news", id: "n:" + n.id, sym: n.symbol, company: n.company || "", name: n.title, date: n.date, cat: n.category || "News", tone: toneOf(n.sentiment?.band),
  href: n.link || (n.symbol ? `/stocks/${encodeURIComponent(n.symbol)}` : "/news"), external: !!n.link, _n: norm(`${n.title} ${n.company || ""} ${n.category || ""}`),
});
export const PAGES_E: PageE[] = SEARCHABLE.filter((p) => !p.action).map((p) => ({
  k: "page", id: "p:" + p.to, name: p.label, area: sectionTitle(p.gid), path: p.to, desc: p.sub, gold: !!p.gold,
  _n: norm(`${p.label} ${(ALIASES[p.to.split(/[?#]/)[0]] ?? []).join(" ")} ${sectionTitle(p.gid)}`),
}));
const docE = (d: Doc): DocE => ({ k: "doc", id: "d:" + d.to, name: d.title, sub: d.sub, path: d.to!, _n: norm(`${d.title} ${d.sub}`) });

/** The figures a stock preview shows beyond the row: from the screener's list (one answer for every company). */
export type UniRow = Row & { ret_6m?: number | null; pct_from_high?: number | null };

export type FundFilter = { cat: string; plan: "" | "Direct" | "Regular" };
export type PanelData = ReturnType<typeof useGspData>;

export function useGspData(open: boolean, q: string, tab: string, fundF: FundFilter, etfCat: string) {
  const idx = useSearchIndex(open);
  const quotes = useSearchQuotes(open);
  const uni = useUniverse(open);
  const pf = usePortfolio();
  const held = useMemo(() => new Set(heldSymbols(pf.holdings)), [pf.holdings]);
  const logos = quotes.data?.amcLogos;
  const uniBy = useMemo(() => new Map((uni.data?.rows || []).map((r) => [r.symbol, r as UniRow] as [string, UniRow])), [uni.data]);
  const qmap = useMemo(() => quoteMap(quotes.data), [quotes.data]);
  const stocks = useMemo<StockE[]>(() => stocksFromIndex(idx.data, (sym): StockExtra => {
    const x = qmap.get(sym), u = uniBy.get(sym);
    const live = x?.price != null;
    return {
      // one price for the row and the preview: the shared live quote; the screener's row only when the quotes feed has none
      price: live ? x!.price : u?.price ?? null, chg: live ? x!.chg : u?.change_pct ?? null, date: live ? x!.date : null, logo: x?.logo ?? null, mc: u?.market_cap ?? null,
      score: scoreState({ data: uni.data, isError: uni.isError }, u), prism: u?.prism_final ?? null, label: u?.prism_label ?? null,
      parts: u && u.prism_final != null ? [u.prism_fundamental ?? null, u.prism_valuation ?? null, u.prism_quality ?? null, u.prism_risk ?? null] : null,
      st: u?.prism_st_score ?? null, lt: u?.prism_lt_score ?? null,
    };
  }, held), [idx.data, qmap, uni.data, uni.isError, uniBy, held]);
  const industries = useMemo(() => countBy(stocks, "industry"), [stocks]);
  const sectors = useMemo(() => countBy(stocks, "sector"), [stocks]);

  const dq = useDebounced(q.trim(), 180);
  const P = parseQuery(dq);
  const core = P.core.join(" ");
  const want = (k: string) => open && (tab === "all" || tab === k);
  // funds: the words without "fund", "mf"...; with only those words, the largest funds
  const fq = core || (P.intent.fund ? "" : dq);
  const fundPath = `/api/mf?inst=fund&option=Growth&size=40${fq ? `&q=${encodeURIComponent(fq)}` : "&sort=aum&dir=desc"}${fundF.cat ? `&category=${encodeURIComponent(fundF.cat)}` : ""}${fundF.plan ? `&plan=${fundF.plan}` : ""}`;
  const fundsQ = useQuery<FundList>({ queryKey: ["gsp", "mf", fundPath], queryFn: () => mfGet(fundPath), enabled: want("fund") && (dq.length >= 2 || tab === "fund"), staleTime: 120_000, placeholderData: keepPreviousData, retry: 0 });
  const etfPath = `/api/etf?limit=60&sort=turnover&order=desc${core ? `&q=${encodeURIComponent(core)}` : ""}${etfCat ? `&category=${encodeURIComponent(etfCat)}` : ""}`;
  const etfsQ = useQuery<EtfList>({ queryKey: ["gsp", "etf", etfPath], queryFn: () => etfGet(etfPath), enabled: want("etf") && (dq.length >= 2 || tab === "etf" || P.intent.etf), staleTime: 120_000, placeholderData: keepPreviousData, retry: 0 });
  const indicesQ = useQuery<Indices>({ queryKey: ["gsp", "indices"], queryFn: () => apiGet("/api/indices"), enabled: open, staleTime: 60_000, retry: 0 });
  const nq = core || dq;
  const newsPath = `/api/feed?kind=news&limit=${tab === "news" ? 30 : 8}${nq.length >= 3 ? `&q=${encodeURIComponent(nq)}` : ""}`;
  const newsQ = useQuery<{ items: News[] }>({ queryKey: ["gsp", "news", newsPath], queryFn: () => apiGet(newsPath), enabled: want("news") && (nq.length >= 3 || tab === "news"), staleTime: 120_000, placeholderData: keepPreviousData, retry: 0 });
  // task #640 (spec 8, E6): the Learn docs sit beside the pages; the server maps plain words to docs ("retail inflation" -> CPI)
  const docQ = useQuery<{ results: Doc[] }>({ queryKey: ["gsp", "learn", dq], queryFn: () => apiGet(`/api/learn/search?q=${encodeURIComponent(dq)}`), enabled: want("learn") && dq.length >= 2, staleTime: 300_000, placeholderData: keepPreviousData, retry: 0 });
  const allDocsQ = useQuery<{ results: Doc[] }>({ queryKey: ["gsp", "learn-all"], queryFn: () => apiGet("/api/learn/search?q=learn"), enabled: open && tab === "learn" && !dq, staleTime: 600_000, retry: 0 });
  const fundCatsQ = useQuery<FundFilters>({ queryKey: ["gsp", "mf-filters"], queryFn: () => mfGet("/api/mf/filters"), enabled: open && tab === "fund", staleTime: 3_600_000, retry: 0 });

  // An earlier answer stays on screen while the next one loads; until then only its rows that the new words start are kept, so a row the
  // server found for other words is never ranked as found for these.
  const now = (stale: boolean, _n: string) => !stale || !P.core.length || wordsMatch(P.core, _n);
  const funds = useMemo(() => onePerFund(fundsQ.data?.items || [], fundF.plan).map((r) => fundE(r, logos)).filter((f) => now(fundsQ.isPlaceholderData, f._n)),
    [fundsQ.data, fundsQ.isPlaceholderData, fundF.plan, logos, core]);   // eslint-disable-line react-hooks/exhaustive-deps
  const etfs = useMemo(() => (etfsQ.data?.items || []).map((r, i) => etfE(r, i, logos)).filter((e) => now(etfsQ.isPlaceholderData, e._n)),
    [etfsQ.data, etfsQ.isPlaceholderData, logos, core]);   // eslint-disable-line react-hooks/exhaustive-deps
  const mainSet = useMemo(() => new Set(indicesQ.data?.key || []), [indicesQ.data]);
  const indices = useMemo(() => (indicesQ.data?.items || []).map((r) => indexE(r, mainSet)), [indicesQ.data, mainSet]);
  const news = useMemo(() => (newsQ.data?.items || []).map(newsE).filter((n) => now(newsQ.isPlaceholderData, n._n)), [newsQ.data, newsQ.isPlaceholderData, core]);   // eslint-disable-line react-hooks/exhaustive-deps
  // a guide kept from the last query while the new one loads stays only if it matches the words typed now (as funds, ETFs and news do):
  // on a slow answer "relaince" listed the guides of the query before it, and Enter would have opened one (task #750)
  const docs = useMemo(() => (dq.length >= 2 ? docQ.data?.results : allDocsQ.data?.results || [])?.filter((d) => d.kind === "doc" && d.to).map(docE)
    .filter((d) => dq.length < 2 || now(docQ.isPlaceholderData, d._n)) ?? [], [docQ.data, docQ.isPlaceholderData, allDocsQ.data, dq, core]);   // eslint-disable-line react-hooks/exhaustive-deps

  const lists: Lists = useMemo(() => ({
    stocks, funds: dq.length >= 2 || P.intent.fund ? funds : [], etfs: core || P.intent.etf ? etfs : [], indices, news: nq.length >= 3 ? news : [], pages: PAGES_E, docs, industries, sectors,
  }), [stocks, funds, etfs, indices, news, docs, industries, sectors, dq, core, nq, P.intent.fund, P.intent.etf]);

  // task #660 (27 Dec 2026, M): the news search can take ten seconds and more; the answer of every other list, "No results" included, does not wait for it
  const newsBusy = want("news") && newsQ.isFetching;
  const busy = q.trim() !== dq || (want("fund") && fundsQ.isFetching) || (want("etf") && etfsQ.isFetching) || (tab === "news" && newsBusy) || (want("learn") && docQ.isFetching);
  return {
    dq, lists, stocks, held, uniBy, industries, sectors, busy, newsBusy,
    ready: !!idx.data, failed: idx.isError,
    fundsTop: funds, fundTotal: fundsQ.data?.total ?? null, fundCats: (fundCatsQ.data?.categories || []).filter((c) => c.active > 0 && !/etf|fund of funds.*overseas/i.test(c.name)).map((c) => c.name),
    etfsTop: etfs, etfFacets: (etfsQ.data?.categories || []) as Facet[],
    indices, mainIndices: indices.filter((x) => x.main), indexAsOf: indicesQ.data?.asOf ?? null, indexLive: !!indicesQ.data?.live,
    newsLatest: news, docs, pricesAt: quotes.data?.builtAt ?? null, listed: uni.data?.listed ?? stocks.length,
  };
}
