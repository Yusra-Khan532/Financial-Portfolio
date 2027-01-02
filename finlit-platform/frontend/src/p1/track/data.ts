// Task #621, pack 01 (Screen track record and Changes): the answers the two views read, and the small pure helpers behind their words and figures.
// Every figure comes from GET /api/screener/presets/{id}/record (backend/finlit/presets/record.py), worked out from the lists FinLit saves after
// every close; nothing here is estimated.
import { keepPreviousData, useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { ApiError, apiGet, apiSend } from "../../lib/api";
import { MINUS, nf } from "../../lib/format";
import { useAuthMaybe } from "../../lib/auth";

export type Scope = "all" | "top10" | "stock";
export type RecPoint = { date: string; list_index: number; bench_index: number | null; whole_index?: number; count: number; rules: number; held: number; priced: number };
export type RecSegment = { from: string; to: string; lists: number; list_pct: number | null; bench_pct: number | null; bench_to: string | null };
export type RecSummary = {
  list_pct: number | null; bench_pct: number | null; gap: number | null; to: string | null; list_to: string | null; list_pct_latest: number | null; sessions: number;
  compared: number; beat: number; dip_list: number | null; dip_bench: number | null; joins: number; leaves: number; per_close: number | null; rule_changes: number; whole_pct?: number | null;
};
export type LeftLine = { symbol: string; added_on: string | null; lists_on: number; change_pct: number | null; change_note?: string; reason: string | null };
export type RecDay = { date: string; count: number | null; joined: string[]; left: LeftLine[]; rulesUpdated: boolean; first: boolean; saved: boolean };
export type RecMember = {
  symbol: string; name: string | null; position: number | null; added_on: string | null; lists_on: number; first: boolean; since_added_pct: number | null; since_added_note?: string;
  bench_since_added_pct: number | null; bench_to: string | null; prism_final?: number; prism_label?: string; prism_status?: string; prism_fundamental?: number;
  prism_valuation?: number; prism_quality?: number; prism_risk?: number; prism_st_score?: number; prism_lt_score?: number;
};
export type TrackRec = {
  id: string; name: string; scope: "all" | "top10"; top10: boolean; first: string | null; latest: string | null; bench_last: string | null; points: RecPoint[];
  segments: RecSegment[]; summary: RecSummary | null; changes: RecDay[]; members: RecMember[]; names: { [sym: string]: string };
};
export type AlertState = { id: string; on: boolean; used: number; limit: number };

const qs = (chips: string[], extra: string[] = []) => [...chips.map((c) => "chip=" + encodeURIComponent(c)), ...extra].join("&");

export function useRecord(id: string | null, chips: string[], scope: "all" | "top10", enabled: boolean) {
  return useQuery<TrackRec, ApiError>({
    queryKey: ["p1-record", id, [...chips].sort().join(","), scope], enabled: enabled && !!id, staleTime: 10 * 60_000, retry: false, placeholderData: keepPreviousData,
    queryFn: () => apiGet<TrackRec>(`/api/screener/presets/${encodeURIComponent(id!)}/record?${qs(chips, scope === "top10" ? ["scope=top10"] : [])}`),
  });
}

export function useListAlert(id: string | null, chips: string[], enabled: boolean) {
  const client = useQueryClient();
  const key = ["p1-list-alert", id, [...chips].sort().join(",")];
  const q = useQuery<AlertState, ApiError>({ queryKey: key, enabled: enabled && !!id, staleTime: 60_000, retry: false,
    queryFn: () => apiGet<AlertState>(`/api/screener/presets/${encodeURIComponent(id!)}/alert?${qs(chips)}`) });
  const m = useMutation<AlertState, ApiError, boolean>({
    mutationFn: (on) => apiSend<AlertState>(on ? "PUT" : "DELETE", `/api/screener/presets/${encodeURIComponent(id!)}/alert?${qs(chips)}`),
    onSuccess: (st) => client.setQueryData(key, st),
  });
  return { q, m };
}

/** Whether a member is signed in (null outside the sign-in provider, as in a test that draws the view alone). */
export const useSignedIn = (): boolean => !!useAuthMaybe()?.user;

/** The member's previous visit to this list's Changes (the visit before this one; null on a first visit or signed out). Asked once per page load. */
export function usePrevVisit(page: string, enabled: boolean): string | null {
  const q = useQuery({ queryKey: ["visit", page], enabled, staleTime: Infinity, gcTime: Infinity, retry: 0, refetchOnWindowFocus: false,
    queryFn: () => apiSend<{ previous: string | null }>("POST", `/api/visits/${page}`).then((r) => r.previous) });
  return q.data ?? null;
}

/** The page name for the member's previous visit (POST /api/visits/<page>, lowercase letters, digits and dashes, at most 32): one per list and options. */
export function visitPage(id: string, chips: string[]): string {
  let h = 0x811c9dc5;
  for (const ch of `${id}|${[...chips].sort().join(",")}`) { h ^= ch.charCodeAt(0); h = Math.imul(h, 0x01000193) >>> 0; }
  return "p1t-" + h.toString(16).padStart(8, "0");
}

// ---------- words and figures ----------
const MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
/** "7 Dec" from "2026-12-07". */
export const dd = (iso: string | null | undefined): string => { const m = /^(\d{4})-(\d{2})-(\d{2})/.exec(iso ?? ""); return m ? `${Number(m[3])} ${MONTHS[Number(m[2]) - 1]}` : ""; };
/** Task #659 (N11): a day that never breaks from its month ("16\u00a0Nov", never "Nov" alone on a line). */
export const ddn = (iso: string | null | undefined): string => dd(iso).replace(" ", "\u00a0");
/** Task #659 (N11): near-same reasons read as one (the old "rating" wording and "its Prism score weakened"). */
const RATING_WORDS = new RegExp("\\bPrism " + "rating\\b", "gi");     // the old word, read from saved lists
export const sameReason = (r: string): string => r.replace(RATING_WORDS, "Prism Fundamental");
/** Task #659 (fault 46): a gap worked out from the figures as shown (one decimal), so "+1.5% vs +0.9%" reads "+0.6 pts". */
export const shownGap = (a: number | null | undefined, b: number | null | undefined): number | null => (a == null || b == null ? null : Math.round(a * 10) / 10 - Math.round(b * 10) / 10);
const sign = (v: number) => (v > 0 ? "+" : v < 0 ? MINUS : "");
/** "+2.3%" / "−1.2%" with a true minus; a missing figure is a dash. A value that rounds to zero has no sign. */
export const pct = (v: number | null | undefined, d = 1): string => (v == null || !Number.isFinite(v) ? "—" : `${Math.abs(v) < 0.5 * 10 ** -d ? "" : sign(v)}${nf(Math.abs(v), d)}%`);
/** "+1.0 pts" / "−0.2 pts". */
export const pts = (v: number | null | undefined): string => (v == null || !Number.isFinite(v) ? "—" : `${Math.abs(v) < 0.05 ? "" : sign(v)}${nf(Math.abs(v), 1)} pts`);
/** The colour class of a move: up, down, or none for zero or a missing figure. */
export const tone = (v: number | null | undefined): string => (v == null || Math.abs(v) < 0.05 ? "" : v > 0 ? "p1m-up" : "p1m-dn");

/** Change in percent between two index levels. */
export const ch = (a: number | null | undefined, b: number | null | undefined): number | null => (a == null || b == null || a <= 0 ? null : (b / a - 1) * 100);

/** About 60 closes (3 months) make a fair read; until then the record is early days. */
export const FAIR = 60;

/** The changes per company: how often it joined and left, and its path (oldest first), from the saved closes. */
export type Move = { in: number; out: number; ev: { date: string; kind: "in" | "out"; reason: string | null; change: number | null; since: string | null }[] };
export function movesOf(days: RecDay[]): Map<string, Move> {
  const out = new Map<string, Move>();
  const get = (s: string) => { let m = out.get(s); if (!m) { m = { in: 0, out: 0, ev: [] }; out.set(s, m); } return m; };
  for (const d of days) {
    if (!d.saved || d.first) continue;
    for (const s of d.joined) { const m = get(s); m.in++; m.ev.push({ date: d.date, kind: "in", reason: null, change: null, since: null }); }
    for (const l of d.left) { const m = get(l.symbol); m.out++; m.ev.push({ date: d.date, kind: "out", reason: l.reason, change: l.change_pct, since: l.added_on }); }
  }
  return out;
}

/** The reasons companies left, most common first, with a fixed word for a leave whose reason was not recorded. */
export const NO_REASON = "reason not recorded";
export function reasonsOf(days: RecDay[]): [string, number][] {
  const n = new Map<string, number>();
  for (const d of days) for (const l of d.left) { const r = sameReason(l.reason || NO_REASON); n.set(r, (n.get(r) ?? 0) + 1); }
  return [...n.entries()].sort((a, b) => b[1] - a[1] || a[0].localeCompare(b[0]));
}
export const capFirst = (s: string) => (s ? s[0].toUpperCase() + s.slice(1) : s);

/** Monday of the week a day falls in (ISO date), for the timeline's weeks. */
export function weekOf(iso: string): string {
  const d = new Date(`${iso.slice(0, 10)}T00:00:00Z`);
  const back = (d.getUTCDay() + 6) % 7;
  d.setUTCDate(d.getUTCDate() - back);
  return d.toISOString().slice(0, 10);
}

/** A company search: letters, digits, spaces and a few symbol characters, at most 40 (no pattern is run on what was typed). */
export const cleanQuery = (q: string): string => q.slice(0, 40).trim().toUpperCase();
