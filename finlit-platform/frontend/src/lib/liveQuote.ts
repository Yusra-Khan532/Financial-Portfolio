// Task #338 (23 Nov 2026): Bank of Maharashtra showed ₹98.07 on one computer and ₹97.7 on another (Google: 97.87), all with the same previous close: each
// was a real quote from a different moment. The company page took its price from the report when it opened and never asked again (no refetch, and
// returning to the tab did nothing), while the watchlist and search list read another copy. Now every page reads the one latest quote per company the
// server keeps (backend finlit/livequote.py): the company page asks for it every 30 seconds while the market is open and when its tab comes back into
// view, lays it over the report's price when it is newer, and shows the trade time beside the price.
import { useMemo } from "react";
import { useQuery } from "@tanstack/react-query";
import { apiGet, type Quote, type Summary } from "./api";
import { fmtDateTime, fmtTime } from "./format";

export type LiveQuote = Partial<Pick<Quote, "price" | "change" | "changePct" | "previousClose" | "open" | "high" | "low" | "volume" | "upperCircuit" | "lowerCircuit" | "asOf" | "changeNote" | "official">>;

const IST_MIN = 330;
/** True on a weekday between 09:00 (pre-open) and 15:45 IST, when prices move (exchange holidays are not known here: a holiday only asks more often). */
export function marketOpen(now = new Date()): boolean {
  const t = new Date(now.getTime() + IST_MIN * 60_000), d = t.getUTCDay(), m = t.getUTCHours() * 60 + t.getUTCMinutes();
  return d >= 1 && d <= 5 && m >= 9 * 60 && m <= 15 * 60 + 45;
}

const time = (s?: string | null) => { const v = s ? Date.parse(s) : NaN; return Number.isNaN(v) ? null : v; };

const istDay = (t: number) => new Date(t).toLocaleDateString("en-CA", { timeZone: "Asia/Kolkata" });

/** Same rule as the server (livequote.newer + dhan.plausible): newer by trade time, and a previous close within 25% of the price held. */
export function isNewer(live: LiveQuote | null | undefined, base: Partial<Quote> | null | undefined): boolean {
  if (!live?.price) return false;
  if (!base?.price) return true;
  const a = time(live.asOf), b = time(base.asOf);
  // task #942, the server's rule (finlit/officialclose.py): the exchange's close of a day takes the place of any price of that day, and gives way to a later day's
  const onDay = (t: number | null) => (t == null ? null : istDay(t));
  if (live.official || base.official) {
    const d = onDay(a), h = onDay(b);
    if (live.official) {
      if (h != null && (d == null || d < h)) return false;
      if (d === h && base.price && Math.abs(live.price / base.price - 1) > 0.25) return false;       // the two exchanges really differ, or not the same share
    } else if (d == null || h == null || d <= h) return false;
  } else if (b != null && (a == null || a < b)) return false;
  const cur = live.previousClose || live.price;   // against the held previous close or the held price (task #935: the day after a bonus)
  const now = live.previousClose && capJump(live.price / live.previousClose) ? [cur, live.price] : [cur];   // on the day of the bonus itself, price against price
  return !cur || [base.previousClose, base.price].some((ref) => !!ref && now.some((n) => Math.abs(n / ref - 1) <= 0.25));
}

/** A price this far from the one before it is a bonus, a split or a consolidation: 30% down, or 43% up. */
export const capJump = (ratio: number) => ratio <= 0.7 || ratio >= 1 / 0.7;
const CAP_WAIT = "Not available, being checked.";

/** `base` with the latest quote laid over it (market cap moves with the price; the 52-week range widens; an older price band is dropped), or `base`. */
export function withLatest(base: Quote, live: LiveQuote | null | undefined): Quote {
  if (!live || !isNewer(live, base)) return base;
  const q: Quote = { ...base };
  for (const [k, v] of Object.entries(live)) if (v != null) (q as Record<string, unknown>)[k] = v;
  if (!live.official) delete q.official;
  else if (live.changePct == null) Object.assign(q, { change: null, changePct: null, previousClose: null });       // never a change against the other exchange's close
  // task #935: over a bonus or a split (the server's rule, finlit/capmove.py) the value is held back, never moved with the price
  if (base.marketCapCr && base.price && live.price && capJump(live.price / base.price)) q.marketCapCr = null;
  else if (base.marketCapCr && base.price && live.price) q.marketCapCr = Math.round((base.marketCapCr * live.price / base.price) * 100) / 100;
  if (base.high52 && live.high && live.high > base.high52) q.high52 = live.high;
  if (base.low52 && live.low && live.low < base.low52) q.low52 = live.low;
  // and the day's change over such a day is left out: the exchanges give the previous close unadjusted, so a 2:1 bonus would read as a fall of 67%
  const day = time(live.asOf) == null ? null : istDay(time(live.asOf) as number);
  const why = live.changeNote ?? (day && base.actionDays?.includes(day) ? "Day change not shown: a bonus, split or consolidation of shares took effect on this day." : null);
  if (why) Object.assign(q, { change: null, changePct: null, previousClose: null, changeNote: why });
  else if (live.changePct != null) delete q.changeNote;
  if (live.upperCircuit == null) delete q.upperCircuit;
  if (live.lowerCircuit == null) delete q.lowerCircuit;
  return q;
}

export const LIVE_EVERY_MS = 30_000;
export function useLiveQuote(symbol: string | undefined) {
  const sym = (symbol ?? "").toUpperCase();
  return useQuery<{ quotes: Record<string, LiveQuote> }, unknown, LiveQuote | null>({
    queryKey: ["live-quote", sym], queryFn: () => apiGet(`/api/search/live?symbols=${encodeURIComponent(sym)}`), enabled: !!sym,
    select: (d) => d.quotes?.[sym] ?? null, staleTime: 15_000, retry: 1,
    refetchInterval: () => (marketOpen() ? LIVE_EVERY_MS : false), refetchOnWindowFocus: true,
  });
}

/** The report with the latest quote laid over its price (and the profile's market cap, which the page shows from the quote's day). */
export function useWithLatest(s: Summary | undefined): Summary | undefined {
  const live = useLiveQuote(s?.profile.symbol).data;
  return useMemo(() => {
    if (!s || !live) return s;
    const quote = withLatest(s.quote, live);
    if (quote === s.quote) return s;
    if (s.quote.marketCapCr != null && quote.marketCapCr == null) return { ...s, quote, profile: { ...s.profile, marketCapCr: null, marketCapNote: CAP_WAIT } };
    return { ...s, quote, profile: quote.marketCapCr != null && s.profile.marketCapCr != null ? { ...s.profile, marketCapCr: quote.marketCapCr } : s.profile };
  }, [s, live]);
}

/** "10:47 am IST" for a trade today, "21 Nov, 3:29 pm IST" for an earlier day (task #542: the house time, as Trading details writes it); null without a time. */
export function tradeTime(asOf: string | null | undefined, now = new Date()): string | null {
  const v = time(asOf);
  if (v == null) return null;
  const at = new Date(v);
  const day = (d: Date) => d.toLocaleDateString("en-CA", { timeZone: "Asia/Kolkata" });
  return day(at) === day(now) ? fmtTime(at) : fmtDateTime(at, { year: false });
}
