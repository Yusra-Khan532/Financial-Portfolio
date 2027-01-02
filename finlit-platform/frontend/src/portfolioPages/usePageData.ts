// Task #929: everything one of the four portfolio pages is drawn from: the member's list, the server's answers (first what the page opens with, then the
// rest), and the state of each part. At most 12 requests a page, none for a single holding.
import { useCallback, useMemo, useRef, useState } from "react";
import { keepPreviousData, useQuery, useQueryClient } from "@tanstack/react-query";
import { useBoardFor } from "../discovery/model";
import { apiGet, useSearchIndex, type ApiError } from "../lib/api";
import { useAuth } from "../lib/auth";
import { marketOpen } from "../lib/liveQuote";
import { usePortfolio } from "../lib/portfolio";
import { rowsFor, useRowsFor } from "../lib/screener";
import { useChanges } from "../lib/whatChanged";
import { useWatchlist } from "../lib/watchlist";
import { BENCHMARKS, GOALS, HORIZONS, RISKS, loadChoices, saveChoices, type Choices } from "../portfolio/useScore";
import { readGoal, saveGoal, updatedText, useSwot, type Goal, type SwotKind } from "../swot/api";
import type { Kind } from "./books";
import { equityData, type EqFirst, type EqLeaders, type EqRest } from "./equity";
import { etfData, etfRows, type EtfFirst, type EtfRest } from "./etfs";
import { allData, type AllFirst, type AllRest } from "./everything";
import type { Known } from "./files";
import { fundRows, mfData, type MfFirst, type MfRest } from "./funds";
import { equityList, etfList, fundList, storedOf } from "./lists";
import { asOfLine, filings, istDay, namesOf, onDay, stateOf, type Answer, type State, type WcRow } from "./shared";
import { emptyData, type PageData, type PageKey } from "./types";

const ROOT_KEY = "portfolio-pages";
const why = (e: ApiError | null | undefined): string | null => {
  if (!e) return null;
  const d = (e.body as { detail?: { detail?: unknown } | string } | undefined)?.detail, t = typeof d === "string" ? d : d?.detail;
  return typeof t === "string" && t ? t : "It could not be loaded just now.";
};

/** When to read an answer again by itself: a share just added is still being read by the server; a part that did not come because the server was busy is
 *  asked for again a few times, so the page fills in without the member doing anything (task #929). Null: no reason to. */
export function askAgain(a: Answer<unknown> | undefined, times: number): number | null {
  if ((a?.parts as Partial<EqFirst> | undefined)?.overview?.holdings?.some((h) => h.status === "preparing")) return 20_000;
  return times <= 5 && Object.values(a?.failed ?? {}).some((f) => f.status === "error") ? 20_000 : null;
}

/** One answer of the pages' route. While a changed list is read again, the figures on screen stay. */
function useAnswer<P>(page: PageKey, part: "first" | "rest" | "leaders", enabled: boolean, sig = "", query = "", every: number | false = false) {
  return useQuery<Answer<P>, ApiError>({
    queryKey: [ROOT_KEY, page, part, sig, query], enabled, placeholderData: keepPreviousData, staleTime: part === "first" ? 30_000 : 5 * 60_000, retry: (n, e) => n < 1 && (e.status ?? 500) >= 500,
    queryFn: () => apiGet<Answer<P>>(`/api/me/portfolio-pages/${page}?part=${part}${query}`),     // a share just added is still being read by the server: ask for it again in a while
    refetchInterval: (q) => askAgain(q.state.data, q.state.dataUpdateCount) ?? every,
  });
}

/** The page's four answers to "What the score reads for you", as places in its lists; and back. */
const LISTS = [HORIZONS, RISKS, GOALS, BENCHMARKS] as const, FIELDS = ["horizon", "risk", "goal", "benchmark"] as const;
export const placesOf = (c: Choices) => FIELDS.map((f, i) => Math.max(0, LISTS[i].findIndex((x) => x[0] === c[f])));
export const choicesOf = (a: number[]): Choices => Object.fromEntries(FIELDS.map((f, i) => [f, (LISTS[i][a[i]] ?? LISTS[i][0])[0]])) as Choices;

const KINDS_OF: Record<PageKey, Kind[]> = { all: ["eq", "mf", "etf"], equity: ["eq"], mf: ["mf"], etf: ["etf"] };
const SWOT: Record<SwotKind, PageKey> = { combined: "all", eq: "equity", mf: "mf", etf: "etf" };
const NO_SYMBOLS: string[] = [], NONE: Kind[] = [];

export function usePageData(page: PageKey) {
  const { limits } = useAuth(), qc = useQueryClient(), state = usePortfolio(), idx = useSearchIndex(true), names = useMemo(() => namesOf(idx.data), [idx.data]);
  const eqOn = page === "equity" || page === "all", mfOn = page === "mf" || page === "all", etfOn = page === "etf" || page === "all", nameOf = useCallback((s: string) => names(s)?.n ?? s, [names]);
  const eqL = useMemo(() => equityList(state, nameOf), [state, nameOf]), symbols = useMemo(() => (eqOn ? eqL.eq.map((h) => h.s) : NO_SYMBOLS), [eqOn, eqL]), sig = useMemo(() => [...symbols].sort().join(","), [symbols]);
  const [choices, setChoices] = useState<Choices>(loadChoices), [goal, setGoalState] = useState<Goal>(readGoal), [asked, setAsked] = useState<SwotKind[]>([]), [saving, setSaving] = useState(false);
  const [need, setNeed] = useState<Kind[]>(NONE);                       // lists of another kind, read when a file names something of that kind
  const live = marketOpen(), every = live && page !== "mf" ? 60_000 : false;

  // what the page opens with
  const eq1 = useAnswer<EqFirst>("equity", "first", page === "equity" && symbols.length > 0, sig, "", every), mf1 = useAnswer<MfFirst>("mf", "first", mfOn || need.includes("mf")), etf1 = useAnswer<EtfFirst>("etf", "first", etfOn || need.includes("etf"), "", "", page === "etf" ? every : false);
  const all1 = useAnswer<AllFirst>("all", "first", page === "all", sig, "", every);
  const opened = page === "equity" ? eq1.isFetched : page === "mf" ? mf1.isFetched : page === "etf" ? etf1.isFetched : all1.isFetched && mf1.isFetched && etf1.isFetched;
  // then the rest
  const c = `&horizon=${choices.horizon}&risk=${choices.risk}&goal=${choices.goal}&benchmark=${choices.benchmark}`;
  const eq2 = useAnswer<EqRest>("equity", "rest", page === "equity" && opened && symbols.length > 0, sig, c), mf2 = useAnswer<MfRest>("mf", "rest", mfOn && opened && !!mf1.data?.parts.portfolio?.holdings.length);
  const etf2 = useAnswer<EtfRest>("etf", "rest", etfOn && opened && !!etf1.data?.parts.portfolio?.items.length), all2 = useAnswer<AllRest>("all", "rest", page === "all" && opened, sig);
  const later = page === "equity" && eq2.isFetched, eq3 = useAnswer<EqLeaders>("equity", "leaders", later && symbols.length > 0, sig);
  const board = useBoardFor(symbols, later && symbols.length > 0), themed = useMemo(() => (board.data?.rows ?? []).map((r) => r.s), [board.data]), uni = useRowsFor(themed, page === "equity");      // the companies of your themes, never the whole list
  const watchState = useWatchlist(), watch = useMemo(() => (page === "equity" ? [...new Set(watchState.lists.flatMap((l) => l.symbols))].slice(0, 300) : NO_SYMBOLS), [page, watchState]);
  const through = all1.data?.parts.all?.changes, allSyms = useMemo(() => (page === "all" && through ? [...new Set([...through.direct, ...through.through])] : NO_SYMBOLS), [page, through]);
  const wq = useChanges(later ? watch : NO_SYMBOLS), aq = useChanges(allSyms);

  // the AI summaries, asked for when the member opens one
  const want = (k: SwotKind) => asked.includes(k), ai = { combined: useSwot("combined", goal, want("combined")), eq: useSwot("eq", goal, want("eq")), mf: useSwot("mf", goal, want("mf")), etf: useSwot("etf", goal, want("etf")) };
  const aiRef = useRef(ai); aiRef.current = ai;

  const mfP = mf1.data?.parts.portfolio, etfP = etf1.data?.parts.portfolio, etfB = etf1.data?.parts.book;
  const mfL = useMemo(() => {
    if (!mfP) return undefined;
    const nm = new Map([...mfP.holdings, ...(mfP.sold ?? [])].map((h) => [h.id, h.name ?? `Fund ${h.code}`]));
    return fundList(mfP, mf1.data?.parts.book?.portfolios?.[0]?.id ?? "main", (id) => nm.get(id) ?? id);
  }, [mfP, mf1.data]);
  const etfL = useMemo(() => { if (!etfP || !etfB) return undefined; const nm = new Map(etfP.items.map((e) => [e.symbol, e.name ?? e.symbol])); return etfList(etfP, etfB, (s) => nm.get(s) ?? s); }, [etfP, etfB]);
  const stored = useMemo(() => storedOf(eqL, mfL, etfL), [eqL, mfL, etfL]);

  const now = Math.floor(Date.now() / 60_000), today = istDay();
  const busy = saving, rev = useRef(0);
  // when what a page opens with did not come, the parts that wait for it say the same
  const restErr = (first: { isFetched: boolean; data?: Answer<unknown>; error: ApiError | null }, rest: { error: ApiError | null }, name: string) => why(rest.error) ?? (first.isFetched && !(name in (first.data?.parts ?? {})) ? why(first.error) ?? first.data?.failed[name]?.why ?? "It could not be loaded just now." : null);
  const data = useMemo((): PageData => {
    const base = emptyData(today), e = { first: why(eq1.error), rest: why(eq2.error), leaders: why(eq3.error), themes: board.error ? "The themes could not be loaded just now." : null };
    let part: Partial<PageData>;
    if (page === "equity") {
      part = equityData({ symbols, names, first: eq1.data, rest: eq2.data, leaders: eq3.data, err: e, board: board.data, universe: uni.data });
      part.asOf = asOfLine([part.priceDate && `Prices: close of ${onDay(part.priceDate)}`, `Filings: last ${part.wcDays ?? 90} days`, part.to && `Risk figures: weekly closes to ${onDay(part.to)}`]);
      part.watch = watch; part.watchRows = filings(wq.data);
    } else if (page === "mf") part = mfData({ first: mf1.data, rest: mf2.data, list: mfL ?? null, err: { first: why(mf1.error), rest: restErr(mf1, mf2, "portfolio") } });
    else if (page === "etf") part = etfData({ first: etf1.data, rest: etf2.data, list: etfL ?? null, err: { first: why(etf1.error), rest: restErr(etf1, etf2, "portfolio") } });
    else {
      part = allData({ symbols, names, first: all1.data, rest: all2.data, inside: { spread: mf2.data?.parts.spread, etfs: etf2.data?.parts.inside }, err: { first: why(all1.error), rest: why(all2.error) } });
      Object.assign(part, throughRows(aq.data, all1.data?.parts.all, part.all));
      const changes: State = !all1.data ? part.st!.all : aq.data || !allSyms.length ? { s: "ok" } : aq.error ? { s: "fail", why: "The filings could not be loaded just now." } : { s: "wait" };
      const off = [!mfL && !!(mf1.error || mf1.data) && "mutual funds", !etfL && !!(etf1.error || etf1.data) && "ETFs"].filter(Boolean);
      if (off.length) part.note = `Your ${off.join(" and ")} could not be loaded just now, so they are missing from this page and its totals. Nothing in your list has changed.`;
      part.st = { ...part.st, changes, mfList: stateOf(mf1.data, "portfolio", why(mf1.error)), etfList: stateOf(etf1.data, "portfolio", why(etf1.error)) };
    }
    // no share has a price because the prices did not come: the totals leave the shares out, and the page says so
    const src = page === "equity" ? { q: eq1, got: !!eq1.data?.parts.overview } : page === "all" ? { q: all1, got: !!all1.data?.parts.all } : null;
    if (src && (src.q.error || src.q.data) && !src.got && symbols.length) part.note = [`The prices of your shares could not be loaded just now, so your shares are missing from ${page === "all" ? "this page's totals" : "the figures below"}. Nothing in your list has changed.`, part.note].filter(Boolean).join(" ");
    const at = part.navDate && page === "mf" ? `NAVs of ${onDay(part.navDate).slice(0, -5)}` : part.priceDate ? `Prices at the close of ${onDay(part.priceDate).slice(0, -5)}` : "";
    const isLive = live && page !== "mf" && !!part.priceDate && istDay(part.priceDate) === today, t = new Date(now * 60_000 + 330 * 60_000).toISOString().slice(11, 16);
    const sums = Object.fromEntries((Object.keys(ai) as SwotKind[]).filter((k) => asked.includes(k)).flatMap((k): [PageKey, unknown][] => {
      const q = ai[k], plan = q.error && [402, 403].includes(q.error.status ?? 0);
      return q.data ? [[SWOT[k], { data: q.data, at: updatedText(q.data.updatedAt) }]] : q.error && !q.isFetching ? [[SWOT[k], { err: why(q.error), ...(plan ? { plan: true } : {}) }]] : [];
    }));
    return {
      ...base, ...part, today, live: isLive, at: isLive ? `Live ${t} IST` : at, ys: placesOf(choices), ai: sums, has: (page === "equity" ? eq1 : page === "mf" ? mf1 : page === "etf" ? etf1 : all1).data?.parts.kinds ?? null, busy, rev: ++rev.current, odd: (eqOn ? eqL.odd : 0) + (mfOn ? mfL?.odd ?? 0 : 0) + (etfOn ? etfL?.odd ?? 0 : 0), loaded: { eq: true, mf: !!mfL, etf: !!etfL },
      list: { eq: eqL.eq, mf: fundRows(mfP, mfL ?? null, mf2.data?.parts.risk), etf: etfRows(etfP, etfL ?? null, etf2.data?.parts.risk), sx: [...(eqL.sx), ...(mfL?.sx ?? []), ...(etfL?.sx ?? [])], acc: eqL.acc },
      limits: { eq: limits?.holdings ?? null, mf: mfP?.limit ?? limits?.mf_holdings ?? null, etf: etfP?.limit ?? limits?.etf_holdings ?? null },
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps -- drawn again when an answer, the list or a choice changes, not on every render
  }, [page, symbols, names, eqL, mfL, etfL, eq1.data, eq1.error, eq2.data, eq2.error, eq3.data, eq3.error, mf1.data, mf1.error, mf2.data, mf2.error, etf1.data, etf1.error, etf2.data, etf2.error, all1.data, all1.error, all2.data, all2.error,
    board.data, board.error, uni.data, wq.data, watch, aq.data, aq.error, allSyms, choices, busy, asked, today, live, limits, ...(Object.values(ai).flatMap((q) => [q.data, q.error, q.isFetching]))]);

  /** The lists are here (the money and the table can be drawn). */
  const ready = (!mfOn || !!mfL || mf1.isError) && (!etfOn || !!etfL || etf1.isError);
  const again = useCallback((kinds: Kind[]) => {
    const pages: PageKey[] = [...new Set<PageKey>([page, "all", ...kinds.map((k): PageKey => (k === "eq" ? "equity" : k))])];
    void qc.invalidateQueries({ queryKey: ["portfolio-summary"] });
    for (const k of kinds) for (const key of k === "mf" ? [["mf-portfolio"]] : k === "etf" ? [["etf-portfolio"]] : []) void qc.invalidateQueries({ queryKey: key });
    void qc.invalidateQueries({ queryKey: ["my-investments"] });
    return Promise.all(pages.map((p) => qc.invalidateQueries({ queryKey: [ROOT_KEY, p] }, { throwOnError: true })));
  }, [qc, page]);
  const dataRef = useRef(data); dataRef.current = data;
  const errRef = useRef({ mf: mf1.error, etf: etf1.error }); errRef.current = { mf: mf1.error, etf: etf1.error };
  const partRef = useRef({ mf: mf1.data, etf: etf1.data } as Record<"mf" | "etf", Answer<unknown> | undefined>); partRef.current = { mf: mf1.data, etf: etf1.data };
  const asks = useRef({ mf: mf1, etf: etf1 }); asks.current = { mf: mf1, etf: etf1 };
  /** Read the lists of these kinds as well (a file on this page names something of another kind), and give the page's data once they are here. */
  const lists = useCallback(async (kinds: Kind[]) => {
    setNeed((n) => [...new Set([...n, ...kinds])]);
    const q = asks.current; await Promise.all([kinds.includes("mf") && q.mf.isError && q.mf.refetch(), kinds.includes("etf") && q.etf.isError && q.etf.refetch()]);
    const left = () => kinds.filter((k) => !dataRef.current.loaded[k]), failed = (k: Kind) => k !== "eq" && (errRef.current[k] ?? partRef.current[k]?.failed.portfolio ?? partRef.current[k]?.failed.book);
    for (let i = 0; i < 400 && left().some((k) => !failed(k)); i++) await new Promise((z) => setTimeout(z, 50));
    const say = (k: Kind) => (k === "eq" ? null : why(errRef.current[k]) ?? partRef.current[k]?.failed.portfolio?.why ?? partRef.current[k]?.failed.book?.why) ?? "That list could not be loaded just now.";
    return { data: dataRef.current, why: Object.fromEntries(left().map((k) => [k, say(k)])) as Partial<Record<Kind, string>> };
  }, []);
  const retry = useCallback((key: string) => {
    if (key === "leaders") { void eq3.refetch(); if (eq1.isError) void eq1.refetch(); return; }
    if (key === "themes") { void board.refetch(); return; }
    if (key === "changes" && page === "all") { void aq.refetch(); return; }
    const first = [eq1, mf1, etf1, all1], rest = [eq2, mf2, etf2, all2], i = page === "equity" ? 0 : page === "mf" ? 1 : page === "etf" ? 2 : 3;
    if (page === "all" && key === "all") { first.slice(1).forEach((q) => void q.refetch()); return; }
    void (key === "all" || key === "facts" || key === "trends" || key === "peers" ? first : rest)[i].refetch();
  }, [aq, board, eq1, eq2, eq3, mf1, mf2, etf1, etf2, all1, all2, page]);
  const askAi = useCallback((k: SwotKind, shown: boolean) => {
    if (shown) return;
    const q = aiRef.current[k];
    if (q.isError && !q.isFetching) void q.refetch(); else setAsked((a) => (a.includes(k) ? a : [...a, k]));
  }, []);
  const answers = useCallback((a: number[]) => { const c = choicesOf(a); saveChoices(c); setChoices(c); }, []);
  const setGoal = useCallback((g: Goal) => { saveGoal(g); setGoalState(g); }, []);
  // the price and market value of companies named in a file or a search: asked for by name when they are needed, kept while the page is open
  const prices = useRef(new Map<string, { price: number | null; cap: number | null }>());
  const known: Known = useMemo(() => ({ index: idx.data, priceOf: (s) => prices.current.get(s), look: async (list) => {
    const need = list.filter((s) => !prices.current.has(s)); if (!need.length) return;
    for (const r of await rowsFor(need)) prices.current.set(r.symbol, { price: r.price ?? null, cap: r.market_cap ?? null });
  } }), [idx.data]);
  return { data, stored, ready, state, idx: idx.data, known, kinds: KINDS_OF[page], again, lists, retry, askAi, answers, goal, setGoal, setSaving };
}

/** What changed, on All my investments: the member's own companies first, then those that are 0.1% or more of the money through funds and ETFs. */
export function throughRows(x: Parameters<typeof filings>[0], a: AllFirst["all"] | undefined, all: PageData["all"] | undefined): Pick<PageData, "wc" | "inw" | "wcn" | "wcDays"> {
  const direct = new Set(a?.changes?.direct ?? []), by = new Map((all?.comp ?? []).filter((c) => c.s).map((c) => [c.s, c])), rows = filings(x);
  const inside = (r: WcRow): WcRow => {
    const c = by.get(r.s), t = c ? c.d + c.m + c.e : null;
    return { ...r, w: t == null ? "" : `${t.toFixed(2)}% of your money`, wt: c?.via ? `Held ${c.via.replace(/^Through/, "through")}` : "" };
  };
  return { wc: rows.filter((r) => direct.has(r.s)), inw: rows.filter((r) => !direct.has(r.s)).map(inside), wcn: new Set([...direct, ...(a?.changes?.through ?? [])]).size, wcDays: x?.days ?? 90 };
}
