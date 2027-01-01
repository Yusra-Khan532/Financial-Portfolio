// The Results calendar (/results) after the 15 Nov pack (task #193): the calendar's days from the server's one source (GET /api/results/calendar, the same rows
// as each day's list), the four calendar tiles, the day picker and the week ahead. Pure helpers here; the page and its parts are in pages/Results.tsx and
// components/results/pack/ResultsPack.tsx. Counts and words only; every figure is the server's. Never advice.
import { useQuery } from "@tanstack/react-query";
import { ApiError, apiGet, apiSend } from "./api";
import { addDays } from "./qresults";
import { dayShort, sp, type Verdict, VERDICTS } from "./resultsPack";
import { afterDot, capFirst } from "./dots";

/** Task #710: each day also says how many companies have their figures in (`declared`), held the meeting but have no figures yet (`awaiting`) and
 *  are still to come (`dueN`). Optional: an older server answer has `due` only (then a passed day counts as declared, see `dayCounts` in v710b). */
export type CalDayOut = { date: string; n: number; names: string[]; /** the same companies by name (task #660, P18) */ companies?: string[]; due: boolean; quarter: string | null; declared?: number; awaiting?: number; dueN?: number };
export type CalResp = { today: string; from: string; to: string; days: CalDayOut[]; meaning?: string };

/** The calendar's days from `from` to `to`; `symbols` (the member's or visitor's own watchlist) keeps only those companies. */
/** Task #616 rework (11 Dec 2026): how long a results request may take before the page says it could not be loaded (the live check saw one hang 40 s+). */
export const WAIT_MS = 20_000;
export const RETRY_MS = 30_000;
/** Task #616 rework 2 (live check of 12 Dec): a request that ran out of time or found the server busy (503) is not asked again at once: that kept
 *  the panel on "Loading…" for 40 s (two 20 s waits). It says it could not be loaded and is asked again after RETRY_MS. A quick failure (a dropped
 *  connection, a gateway error) is asked again once at once. */
export const retryQuick = (n: number, e: unknown): boolean => n < 1 && e instanceof ApiError && e.status !== 503 && e.status !== 429 && e.status < 600 && e.status >= 500;
export const againOnError = (q: { state: { status: string } }): number | false => (q.state.status === "error" ? RETRY_MS : false);
/** Task #710 (live bug C8; pack 04 §8): a member's own list never goes into an address (the page sent 114 holdings as `symbols=` in the URL, into server and CDN
 *  logs). With `symbols` the list goes in the body of a POST; with `scope: "mine"` the server reads the signed-in member's watchlist and holdings itself. The
 *  plain calendar (no list) stays a GET, so it can still be cached. */
export const calendarRequest = (from: string, to: string, symbols: string[] | null, scope: "all" | "mine" = "all"): { method: "GET" | "POST"; path: string; body?: { from: string; to: string; scope: string; symbols: string[] } } =>
  symbols || scope === "mine" ? { method: "POST", path: "/api/results/calendar", body: { from, to, scope, symbols: symbols ? [...symbols].sort() : [] } }
    : { method: "GET", path: `/api/results/calendar?from=${from}&to=${to}` };
export const useResultsCalendar = (from: string, to: string, symbols: string[] | null = null, enabled = true, scope: "all" | "mine" = "all") => {
  const only = symbols ? [...symbols].sort().join(",") : "";
  return useQuery({
    queryKey: ["results-calendar", from, to, only, scope], staleTime: 60_000, enabled: enabled && !!from && !!to && !(symbols && !symbols.length), retry: retryQuick,
    // A busy answer (503 while the server prepares a quarter after an update) or a timeout is asked again by itself every RETRY_MS, so the page fills in
    // without a reload.
    refetchInterval: againOnError,
    queryFn: () => {
      const r = calendarRequest(from, to, symbols, scope);
      return r.method === "GET" ? apiGet<CalResp>(r.path, { signal: AbortSignal.timeout(WAIT_MS) }) : apiSend<CalResp>("POST", r.path, r.body, { timeoutMs: WAIT_MS });
    },
  });
};

/** Task #710 (pack 05 C8): "Only my watchlist" without the member's companies in any address. POST /api/results/calendar with the range in the body and
 *  either `scope` ("mine" = watchlist and holdings, "watchlist", read from the session on the server) or the visitor's own `symbols` (a visitor who is not
 *  signed in keeps the watchlist in this browser). Same answer and the same waiting rules as useResultsCalendar. */
export type CalScope = { scope: "mine" | "watchlist" | "portfolio" } | { symbols: string[] };
export const calendarBody = (from: string, to: string, who: CalScope): { from: string; to: string; scope?: string; symbols?: string[] } =>
  ("scope" in who ? { from, to, scope: who.scope } : { from, to, symbols: [...new Set(who.symbols)].sort() });
export const useResultsCalendarMine = (from: string, to: string, who: CalScope, enabled = true) => {
  const body = calendarBody(from, to, who);
  return useQuery({
    queryKey: ["results-calendar-mine", JSON.stringify(body)], staleTime: 60_000, retry: retryQuick, refetchInterval: againOnError,
    enabled: enabled && !!from && !!to && !(body.symbols && !body.symbols.length),
    queryFn: () => apiSend<CalResp>("POST", "/api/results/calendar", body, { timeoutMs: WAIT_MS }),
  });
};

/** Task #542 (M21): "results due this week" has one meaning and one source on every page (Results, Market events & index): the companies our results
 *  calendar has due from tomorrow to seven days ahead. Market events counted the data provider's own list from today to six days ahead, so it
 *  said 2 while Results said 0. `later` is those due after the week. */
export const AHEAD_DAYS = 60;
export function dueThisWeek(days: readonly CalDayOut[], today: string): { week: number; later: number } {
  const tomorrow = addDays(today, 1), end = addDays(today, 7);
  let week = 0, later = 0;
  for (const d of days) { if (!d.due || d.date < tomorrow) continue; if (d.date <= end) week += d.n; else later += d.n; }
  return { week, later };
}
/** The calendar from tomorrow to AHEAD_DAYS ahead: the one range both pages ask useResultsCalendar for, so they share one query and its cache. */
export const aheadRange = (today: string): [string, string] => [addDays(today, 1), addDays(today, AHEAD_DAYS)];

const n0 = (v: number) => v.toLocaleString("en-IN");
const MON = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
const dm = (d: string) => `${+d.slice(8, 10)} ${MON[+d.slice(5, 7) - 1]}`;

/** Monday of the week that holds `iso` (YYYY-MM-DD, read as a plain date). */
export const mondayOf = (iso: string) => addDays(iso, -((new Date(iso + "T00:00:00Z").getUTCDay() + 6) % 7));

/** The "by week" table of the Declared tile: this week so far, the two weeks before it, then everything earlier. Counts every company whose date has passed. */
export function declaredByWeek(days: { date: string; n: number }[], today: string): { label: string; n: number }[] {
  const past = days.filter((d) => d.date <= today);
  const w0 = mondayOf(today), starts = [w0, addDays(w0, -7), addDays(w0, -14)];
  const sum = (lo: string, hi: string) => past.filter((d) => d.date >= lo && d.date <= hi).reduce((a, d) => a + d.n, 0);
  const out = starts.map((s, i) => { const end = i === 0 ? today : addDays(s, 6); return { label: s === end ? dm(s) : `${dm(s)} to ${dm(end)}`, n: sum(s, end) }; });
  out.push({ label: `Before ${dm(starts[2])}`, n: past.filter((d) => d.date < starts[2]).reduce((a, d) => a + d.n, 0) });
  return out;
}

/** The days still to come between `from` and `to` (both included), soonest first. */
export const dueDays = (days: CalDayOut[], from: string, to: string) => days.filter((d) => d.due && d.date >= from && d.date <= to).sort((a, b) => a.date.localeCompare(b.date));
/** "Mon 16 Nov · 2, Tue 17 Nov · 2, Wed 18 Nov · 3" */
export const byDayLine = (days: { date: string; n: number }[]) => days.map((d) => `${dayShort(d.date)} · ${capFirst(n0(d.n))}`).join(", ");

/** The day picker's list: every day of the quarter with companies on it, up to today, newest first: "Sat 14 Nov · 687 declared". */
export function pickerDays(days: CalDayOut[], today: string): { date: string; label: string }[] {
  return days.filter((d) => d.date <= today).sort((a, b) => b.date.localeCompare(a.date)).map((d) => ({ date: d.date, label: `${dayShort(d.date)} · ${capFirst(n0(d.n))} declared` }));
}

/** The typical profit growth chip (Coming up): green above +0.5%, red below −0.5%, grey between. */
export const growthTone = (v: number) => (v > 0.5 ? "up" : v < -0.5 ? "down" : "flat");

/** The industry cell of Coming up: an NSE industry or Sector Pulse group as it is; a company with only a higher level known, or none, is "Industry not set"
 *  with that level (or "No NSE classification") underneath (pack: "Industry cells that were "X (broad group)" say "Industry not set""). */
export function industryLines(industry: string | null | undefined): { main: string; under: string | null; set: boolean } {
  if (!industry) return { main: "Industry not set", under: "No NSE classification", set: false };
  if (/^(Sector|Macro sector): /.test(industry)) return { main: "Industry not set", under: industry, set: false };
  return { main: industry, under: null, set: true };
}

/** The one line under the tiles that keeps the quarter in view (the quarter's figures are on Latest results). Basic sees the counts and which plan opens the rest. */
export function quarterLine(fiscal: string, t: { declared: number; companies: number; medianRevenueYoY: number | null; medianProfitYoY: number | null; beatShare?: number | null }, locked: boolean): string {
  if (locked || t.medianRevenueYoY == null) return `Quarter so far, ${fiscal}: ${n0(t.declared)} of ${n0(t.companies)} companies declared${locked ? " · The growth figures open on a paid plan" : ""}.`;
  const beat = t.beatShare == null ? "" : ` · ${capFirst(Math.round(t.beatShare))}% beat their industry`;
  return `Quarter so far, ${fiscal}: typical revenue ${sp(t.medianRevenueYoY)} · Typical profit ${sp(t.medianProfitYoY)}${beat}.`;
}

/** The Last full day tile's sub-line and bar: "92 Strong or Good · 187 Poor or loss · 355 without figures yet". */
export function lastDayLine(verdicts: Record<Verdict, number> | null | undefined, total: number, withNumbers: number): { sub: string; parts: { k: Verdict; n: number }[] } | null {
  if (!verdicts) return null;
  const good = verdicts.Strong + verdicts.Good, bad = verdicts.Poor + verdicts.Loss, none = Math.max(0, total - withNumbers);
  return { sub: `${n0(good)} Strong or Good · ${capFirst(n0(bad))} Poor or loss · ${capFirst(n0(none))} without figures yet`, parts: VERDICTS.map((k) => ({ k, n: verdicts[k] })) };
}

/** The Your companies tile: how many of the member's companies (held or followed) have reported this quarter, and how many are due this week.
 *  Task #631 RS2: while their dates are being read, or when they could not be read, or when none of them has a date this quarter, the tile says
 *  so; it never reads "0 of 0 reported" above "5 you hold · 2 you follow". */
export type DatesState = "ready" | "loading" | "error";
export function yoursTile(held: number, followed: number, reported: number, inQuarter: number, dueThisWeek: number, state: DatesState = "ready"): { value: string; unit: string; sub: string; tone: "good" | "mixed" | "plain" } {
  const total = held + followed;
  if (!total) return { value: "None", unit: "added yet", sub: "Add shares to your portfolio or a watchlist to follow their dates here.", tone: "plain" };
  const due = dueThisWeek ? `${n0(dueThisWeek)} due this week` : "none due this week";
  const who = [held ? `${n0(held)} you hold` : "", followed ? `${n0(followed)} you follow` : ""].filter(Boolean).map(afterDot).join(" · ");
  if (state === "loading") return { value: "…", unit: "reading dates", sub: `${who} · Reading their result dates…`, tone: "plain" };
  if (state === "error") return { value: "–", unit: "dates not read", sub: `${who} · Their result dates could not be read just now`, tone: "plain" };
  if (!inQuarter) return { value: "No dates", unit: "this quarter yet", sub: `${who} · None has a results date announced for this quarter yet`, tone: "plain" };
  const all = inQuarter > 0 && reported >= inQuarter;
  return { value: all ? `All ${n0(inQuarter)}` : `${n0(reported)} of ${n0(inQuarter)}`, unit: "reported", sub: `${who} · ${capFirst(due)}`, tone: all ? "good" : reported ? "mixed" : "plain" };
}
