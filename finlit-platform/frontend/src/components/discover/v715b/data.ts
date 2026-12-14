// Task #715 part B: what All companies and Earnings calls read, with the site's own shared hooks (each is cached by react-query, so the page shell
// reading the same answers costs nothing more):
//   GET /api/discovery/board          the placed companies, the themes (full names) and the latest filing per company
//   GET /api/screener/universe        prices, size, P/E, ROCE and, as the plan allows, FinLit Prism and the two trends (the server gates them)
//   GET /api/rotation, /api/sectors   the industry's Sector Rotation box and Sector Pulse state (latest weekly reading)
//   GET /api/leadership/list          the peer label of every company (Against peers, the Leader view)
//   GET /api/discovery/company        the open row's passages, words and PDFs
//   GET /api/discovery/sources?source=calls[&bucket=]   the 8 earnings-call topics, and one topic's companies
import { useEffect, useMemo, useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { apiGet } from "../../../lib/api";
import { useUniverse } from "../../../lib/screener";
import { useRotationMap } from "../../../lib/rotation";
import { useSectorBoard, stateWord } from "../../../lib/sectors";
import { useLeadershipList } from "../../../lib/leadership";
import { useAuth } from "../../../lib/auth";
import { useUI } from "../../../lib/ui";
import { usePortfolio } from "../../../lib/portfolio";
import { useWatchlist } from "../../../lib/watchlist";
import { joinRows, type Board, type LeadRow, type UniRow } from "./companies";
import { dLong } from "./format";

const PULSE_CODE_WORD: Record<string, string> = { thrust_cap: "Bouncing back after a deep fall", thrust_c: "Bouncing back", confirmed: "Rising together", fading: "Losing steam", washout: "Below trend", neutral: "No clear signal" };
export const pulseWord = (state: string | null | undefined, code?: string | null) => (code && PULSE_CODE_WORD[code]) || stateWord(state) || null;

export const useBoard715 = () => useQuery({ queryKey: ["discovery", "board"], queryFn: () => apiGet<Board>("/api/discovery/board"), staleTime: 10 * 60_000, retry: 1 });

export function useCompanies715() {
  const b = useBoard715(), u = useUniverse(), ro = useRotationMap(), se = useSectorBoard();
  const syms = useMemo(() => (b.data?.rows ?? []).map((r) => r.s), [b.data]);
  const le = useLeadershipList(syms, syms.length > 0);
  const lead = le.data && le.data.available ? (le.data.rows as unknown as Record<string, LeadRow>) : null;
  const rows = useMemo(() => (b.data ? joinRows(b.data, u.data?.rows as unknown as UniRow[] | undefined, ro.data?.rows, se.data?.rows, lead, pulseWord) : []),
    [b.data, u.data, ro.data, se.data, lead]);
  const rotRows = ro.data?.rows?.length ?? 0;
  return {
    board: b.data ?? null, rows, isError: b.isError, loading: b.isLoading,
    /** the Sector Rotation reading's date ("13 Dec 2026"), or null while there is no reading */
    reading: rotRows > 0 ? (ro.data as { date_label?: string } | undefined)?.date_label ?? dLong(ro.data?.date) ?? null : null,
    pricesAsOf: u.data?.asOf ?? null,
  };
}

/** The member: plan (Gold sees Prism and the trends), id (the Columns choice is kept per member), and the names of the portfolio and the watchlist. */
export function useMember() {
  const { user } = useAuth();
  const { has } = useUI();
  const pf = usePortfolio(), wl = useWatchlist();
  const signedIn = !!user;
  const portfolio = useMemo(() => (signedIn ? new Set(pf.holdings.filter((h) => h.owned !== false && h.side !== "sell").map((h) => h.symbol)) : new Set<string>()), [pf, signedIn]);
  const watchlist = useMemo(() => (signedIn ? new Set(wl.lists.flatMap((l) => l.symbols)) : new Set<string>()), [wl, signedIn]);
  return { signedIn, gold: has("gold"), uid: (user as { id?: string | number } | null)?.id ?? null, portfolio, watchlist };
}

export type Passage = { t: string; kind?: "sentence" | "slide"; names?: boolean; page?: number | null };
export type CompanyDetail = { symbol: string; words: string[]; passages: Passage[];
  document: { title: string | null; date: string | null; pages: number | null; link: string | null } | null;
  filings: { d: string; e: string; el: string; t: string; l: string | null }[] };
export const useCompanyDetail = (symbol: string, enabled: boolean) => useQuery({
  queryKey: ["discovery", "company", symbol], enabled: enabled && !!symbol, staleTime: 10 * 60_000, retry: 1,
  queryFn: () => apiGet<CompanyDetail>(`/api/discovery/company?symbol=${encodeURIComponent(symbol)}`),
});

export type CallCompany = { symbol: string; company: string; score: number | null; distinct: number | null; mentions: number | null; keywords: string[]; evidence: string[];
  document: { title: string | null; date: string | null; link: string | null; pages: number | null }; tone: { score: number | null; label: string | null } };
export type CallTopic = { name: string; label: string; keywords: string[]; companies: number; withEvidence: number; verify: string[]; reason: string | null;
  preview?: string[]; list?: CallCompany[]; tones?: Record<string, number> };
export type CallsData = { buckets: CallTopic[]; read: number; companies: number; days: number; newest: string | null; updated: string | null; caution: string; method: string };
export const useCalls = () => useQuery({ queryKey: ["discovery", "sources", "calls", null], staleTime: 10 * 60_000, retry: 1,
  queryFn: () => apiGet<CallsData>("/api/discovery/sources?source=calls") });
export const useCallTopic = (bucket: string | null) => useQuery({ queryKey: ["discovery", "sources", "calls", bucket], enabled: !!bucket, staleTime: 10 * 60_000, retry: 1,
  queryFn: () => apiGet<CallsData>(`/api/discovery/sources?source=calls&bucket=${encodeURIComponent(bucket ?? "")}`) });

/** True on a phone (the pack's phone layout: under 761 px). */
export function usePhone(q = "(max-width: 760px)"): boolean {
  const get = () => typeof window !== "undefined" && typeof window.matchMedia === "function" && window.matchMedia(q).matches;
  const [on, setOn] = useState(get);
  useEffect(() => {
    if (typeof window === "undefined" || typeof window.matchMedia !== "function") return;
    const m = window.matchMedia(q), f = () => setOn(m.matches);
    f(); m.addEventListener?.("change", f);
    return () => m.removeEventListener?.("change", f);
  }, [q]);
  return on;
}
