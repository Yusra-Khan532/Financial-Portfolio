// Task #546: every answer the fund report reads, in one hook, from the site's own API (nothing new is invented on the page):
//   /api/mf/<code>                 the scheme, NAV, returns, risk, NAV series, its plans and options (AMFI)
//   /api/mf/<code>/facts           fund size, expense ratios, exit load, benchmark, risk-o-meter, launch, minimum (AMFI)
//   /api/mf/<code>/portfolio       the latest monthly disclosure and the month before (the fund house)
//   /api/mf/<code>/score, /history the Mutual Fund Score and its weekly history (Gold; locked below it, never estimated)
//   /api/mf?…amc&categories        this fund house's rows of the category: each plan's 1/3/5-year return, expense, month-end fall, falls against similar
//                                  funds, and the category medians (peers)
//   lib/mfSimilar useSimilar        the funds of other houses in the category, closest in size first, for the Regular and the Direct plans
//   /api/mf/scores?codes=          the scores of every fund in the compare lists (Gold; locked below it)
import { useQuery } from "@tanstack/react-query";
import type { ApiError } from "../../lib/api";
import { mfGet, useFundDetail, useFundFacts, useFundFilters, useFundPortfolio, type FactVal, type FundDetail, type FundFacts, type FundList, type FundRow, type PeerStats } from "../../lib/mf";
import { useFundScore, useScores, type FundScore, type ScoreItem } from "../../lib/mfScore";
import { useScoreHistory, type CategoryMedian } from "../../lib/mfScoreUp";
import { ownParams, subNames, useSimilar, type SimItem } from "../../lib/mfSimilar";
import { isPortfolio, type Portfolio } from "../../holdings/types";

export type RowX = FundRow & { x?: { risk?: { downCapture?: number | null } | null; rank?: Record<string, { rank: number; of: number } | null> | null; r1m?: number | null; r6m?: number | null; launch?: string | null; ckey?: string | null } | null };
export type Report = {
  d: FundDetail; g: FundDetail | null; facts: FundFacts | null; factsLoading: boolean;
  portfolio: Portfolio | null; portfolioWhy: string | null; portfolioLoading: boolean;
  score: (FundScore & { categoryMedian?: CategoryMedian }) | null; scoreLoading: boolean; scoreLocked: boolean;
  hist: ReturnType<typeof useScoreHistory>;
  own: RowX[]; me: RowX | null; peers: PeerStats | null; peersOther: PeerStats | null; ownLoading: boolean;
  sim: Record<"Regular" | "Direct", { items: SimItem[]; loading: boolean; failed: boolean }>;
  scores: Map<number, ScoreItem>; scoresLocked: boolean;
};

/** A fact's value, or null with its reason. */
export function fact(f: FundFacts | null, k: string): { v: string | number | string[] | null; asOf: string | null; source: string | null; note: string | null; why: string | null } {
  const x = f?.facts[k] as FactVal | undefined;
  if (!x) return { v: null, asOf: null, source: null, note: null, why: f ? "Not in AMFI's files for this scheme." : null };
  if ("unavailable" in x) return { v: null, asOf: null, source: null, note: null, why: x.unavailable };
  return { v: x.value ?? null, asOf: x.asOf ?? null, source: x.source ?? null, note: x.note ?? null, why: x.value == null ? "Not in AMFI's files for this scheme." : null };
}

const growthOf = (d: FundDetail, plan?: string) => d.family.find((f) => f.optionClass === "Growth" && f.plan === (plan || d.plan) && f.active) || null;

export function useReport(code: number) {
  const q = useFundDetail(code);
  const d = q.data && !q.data.etfSymbol ? q.data : undefined;   // an ETF opens /etfs/<symbol> (task #542): nothing else is read for it
  const gCode = d && d.optionClass !== "Growth" ? d.growthReturns?.code ?? growthOf(d)?.code ?? 0 : 0;
  const gq = useQuery<FundDetail, ApiError>({ queryKey: ["mf", "detail", gCode], queryFn: () => mfGet<FundDetail>(`/api/mf/${gCode}`), enabled: gCode > 0, staleTime: 300_000, retry: 1 });
  const facts = useFundFacts(code), pf = useFundPortfolio(code);
  const sq = useFundScore(code);
  const s = sq.data && !sq.data.notOffered ? sq.data : null;
  const hist = useScoreHistory(code, "mf", "", !!s && !s.locked && s.final != null);
  // this fund house's rows of the category (with the category medians)
  const filters = useFundFilters();
  const names = d && (filters.data || filters.isError) ? subNames(filters.data?.categories, d.category) : null;
  const ownKey = d && names ? ownParams(d, names).toString() : "";
  const oq = useQuery<FundList, ApiError>({ queryKey: ["mf", "report-own", ownKey], queryFn: () => mfGet<FundList>(`/api/mf?${ownKey}&page=1&size=100`), enabled: !!ownKey, staleTime: 300_000, retry: 1 });
  const own = (oq.data?.items || []) as RowX[];
  const me = own.find((r) => r.code === code) || null;
  const ckey = me?.x?.ckey || me?.checklist?.peer?.split("|")[0] || null;
  const otherPlan = d?.plan === "Direct" ? "Regular" : "Direct";
  const peers = ckey && d && oq.data?.peers ? oq.data.peers[`${ckey}|${d.plan}`] ?? null : null;
  const peersOther = ckey && d && oq.data?.peers ? oq.data.peers[`${ckey}|${otherPlan}`] ?? null : null;
  // funds of other houses: the Growth option of each plan (returns are for Growth options; Direct with Direct, Regular with Regular)
  const asPlan = (plan: string): FundDetail | undefined => (d ? { ...d, plan, optionClass: "Growth", option: "Growth" } : undefined);
  const reg = useSimilar(asPlan(d?.plan === "Unspecified" ? "Unspecified" : "Regular"), "top");
  const dir = useSimilar(asPlan(d?.plan === "Unspecified" ? "Unspecified" : "Direct"), "top");
  const famCodes = d ? d.family.map((f) => f.code) : [];
  const codes = d ? [d.code, ...famCodes, ...(reg.data?.diff || []).slice(0, 5).map((x) => x.code), ...(dir.data?.diff || []).slice(0, 5).map((x) => x.code)] : [];
  const sc = useScores(codes, !!d);
  const scores = new Map<number, ScoreItem>((sc.data?.items || []).filter((x) => x.code != null).map((x) => [x.code as number, x]));
  const portfolio = pf.data && isPortfolio(pf.data) ? pf.data : null;
  const report: Report | null = d ? {
    d, g: gq.data ?? null, facts: facts.data ?? null, factsLoading: facts.isLoading,
    portfolio, portfolioWhy: pf.data && !isPortfolio(pf.data) ? pf.data.unavailable : pf.isError ? "The portfolio could not be loaded right now." : null, portfolioLoading: pf.isLoading,
    score: s, scoreLoading: sq.isLoading, scoreLocked: !!s?.locked,
    hist, own, me, peers, peersOther, ownLoading: oq.isLoading || (!!d && !names),
    sim: { Regular: { items: reg.data?.diff || [], loading: reg.loading, failed: reg.failed }, Direct: { items: dir.data?.diff || [], loading: dir.loading, failed: dir.failed } },
    scores, scoresLocked: !!sc.data?.locked || (!!s?.locked),
  } : null;
  return { q, report };
}
