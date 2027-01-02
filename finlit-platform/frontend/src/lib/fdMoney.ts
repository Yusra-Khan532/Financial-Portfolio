// Task #616 (dashboard pack 01, Your money): the figures of the Your money section, as plain functions the card draws and the tests check.
// All: one row per asset class (value, today in ₹ and %, 1 year, share of total, its score, the short- and long-term trend words), a total row and
// the summary bar, the Equity tab's filters and sorts, the signals and "Moved most today" (task #748, pack of 16 Dec 2026). Describes; never advises.
import { SCORE_BANDS } from "./mfScore";
import { coOf } from "./fdNames";   // task #748 (18 Dec): the Stock column sorts by the name it shows

export type ClassKey = "eq" | "mf" | "etf";
export type MoneyTab = "all" | ClassKey | "watch";
export type Periods = { w: number | null; m: number | null; y: number | null; asOf: string | null; why: string | null };

/** The five trend words, weakest first (FinLit Prism's technical reading). */
export const TREND_WORDS = ["Strong downtrend", "Downtrend", "Sideways", "Uptrend", "Strong uptrend"] as const;
export const trendRank = (w: string | null | undefined) => (w ? TREND_WORDS.findIndex((x) => x.toLowerCase() === w.trim().toLowerCase()) : -1);
export const trendTone = (w: string | null | undefined) => { const r = trendRank(w); return r < 0 ? "" : r > 2 ? "up" : r < 2 ? "down" : "flat"; };
export const trendArrow = (w: string | null | undefined) => { const r = trendRank(w); return r === 4 ? "↑" : r === 3 ? "↗" : r === 2 ? "→" : r === 1 ? "↘" : r === 0 ? "↓" : ""; };

/** The word in the middle of the holdings' trend words (the median on the five-step scale); null when none has one. */
export function middleWord(words: readonly (string | null | undefined)[]): string | null {
  const r = words.map(trendRank).filter((x) => x >= 0).sort((a, b) => a - b);
  return r.length ? TREND_WORDS[r[(r.length - 1) >> 1]] : null;
}

/** A value-weighted average of a percentage; items without the figure or a weight are left out. null when nothing is left. */
export function weighted(items: readonly { pct: number | null | undefined; w: number | null | undefined }[]): number | null {
  const ok = items.filter((x): x is { pct: number; w: number } => x.pct != null && Number.isFinite(x.pct) && x.w != null && x.w > 0);
  const tw = ok.reduce((a, x) => a + x.w, 0);
  return tw > 0 ? ok.reduce((a, x) => a + x.pct * x.w, 0) / tw : null;
}

export type ClassScore = { kind: "prism" | "mfs" | "none"; value: number | null; label: string | null; locked: boolean; why: string | null };
export type ClassRow = {
  k: ClassKey; label: string; count: number; noun: string; value: number | null; today: number | null; todayPct: number | null;
  week: number | null; month: number | null; y1: number | null; share: number | null; score: ClassScore; st: string | null; lt: string | null; page: string;
};
export const CLASS_PAGE: Record<ClassKey, string> = { eq: "/holdings", mf: "/mf-portfolio", etf: "/etf-portfolio" };
export const CLASS_LABEL: Record<ClassKey, string> = { eq: "Equity", mf: "Mutual funds", etf: "ETFs" };
const NOUN: Record<ClassKey, [string, string]> = { eq: ["share", "shares"], mf: ["fund", "funds"], etf: ["ETF", "ETFs"] };
export const nounOf = (k: ClassKey, n: number) => NOUN[k][n === 1 ? 0 : 1];

/** One holding of any class, as the section needs it. value: quantity × price (null without a quantity); chg: today's %; prev value is value/(1+chg). */
export type Item = { key: string; value: number | null; chg: number | null; w: number | null; m: number | null; y: number | null };

export function classRow(k: ClassKey, items: readonly Item[], extra: { score: ClassScore; st?: string | null; lt?: string | null; y1?: number | null }): Omit<ClassRow, "share"> {
  const valued = items.filter((i) => i.value != null && i.value > 0);
  const value = valued.length ? valued.reduce((a, i) => a + (i.value as number), 0) : null;
  const withChg = valued.filter((i) => i.chg != null);
  const today = withChg.length ? withChg.reduce((a, i) => a + (i.value as number) - (i.value as number) / (1 + (i.chg as number) / 100), 0) : null;
  const prev = withChg.length ? withChg.reduce((a, i) => a + (i.value as number) / (1 + (i.chg as number) / 100), 0) : 0;
  const wOf = (f: (i: Item) => number | null) => weighted(valued.map((i) => ({ pct: f(i), w: i.value })));
  return { k, label: CLASS_LABEL[k], count: items.length, noun: nounOf(k, items.length), value, today, todayPct: today != null && prev > 0 ? (today / prev) * 100 : null,
    week: wOf((i) => i.w), month: wOf((i) => i.m), y1: extra.y1 !== undefined ? extra.y1 : wOf((i) => i.y), score: extra.score, st: extra.st ?? null, lt: extra.lt ?? null, page: CLASS_PAGE[k] };
}

/** The class rows with each one's share of the total value, and the total row (null figures stay null; the total counts what is known). */
export function withShares(rows: readonly Omit<ClassRow, "share">[]): { rows: ClassRow[]; total: { value: number | null; today: number | null; todayPct: number | null; week: number | null; month: number | null; y1: number | null; count: number } } {
  const tv = rows.reduce((a, r) => a + (r.value ?? 0), 0);
  const out = rows.map((r) => ({ ...r, share: tv > 0 && r.value != null ? (r.value / tv) * 100 : null }));
  const withT = rows.filter((r) => r.today != null && r.value != null);
  const today = withT.length ? withT.reduce((a, r) => a + (r.today as number), 0) : null;
  const prev = withT.reduce((a, r) => a + (r.value as number) - (r.today as number), 0);
  const w = (f: (r: Omit<ClassRow, "share">) => number | null) => weighted(rows.map((r) => ({ pct: f(r), w: r.value })));
  return { rows: out, total: { value: tv > 0 ? tv : null, today, todayPct: today != null && prev > 0 ? (today / prev) * 100 : null, week: w((r) => r.week), month: w((r) => r.month), y1: w((r) => r.y1),
    count: rows.reduce((a, r) => a + r.count, 0) } };
}

/* ---------- the Equity (and Watchlist) holdings table ---------- */
export type Size = "Large" | "Mid" | "Small" | "Micro";
export type PeerWord = "Leader" | "In line" | "Laggard";
export type Yoy = { pct: number | null; text: string | null; why?: string | null };
export type EqRow = {
  sym: string; name: string | null; ind: string | null; size: Size | null; price: number | null; today: number | null;
  prism: number | null; band: string | null; /** why there is no Prism Fundamental score (not rated, not loaded) */ prismWhy?: string | null; st: string | null; lt: string | null; peer: { w: PeerWord; rank: number; of: number } | null;
  rev: Yoy | null; prof: Yoy | null;
  /** task #748 (pack 01 §4): quantity held, its value, today's move in rupees, the sector, FinLit Prism's valuation part, held (Watchlist tab) */
  qty?: number | null; value?: number | null; todayRs?: number | null; sec?: string | null; val?: number | null; held?: boolean;
};
/* ---------- Mutual funds ---------- */
/** The Mutual Fund Score's word for a number (the fund pages' own bands, lib/mfScore.ts SCORE_BANDS). */
export const fundWord = (v: number | null) => (v == null ? null : SCORE_BANDS.find(([, lo, hi]) => v >= lo && (v < hi || hi === 100))?.[0] ?? null);

/* ---------- task #748 (developer pack of 16 Dec 2026, section 01 Your money) ---------- */
/** A move under half a hundredth of a per cent counts as unchanged (the pack's own threshold). */
const EPS = 0.005;
/** How many rose and fell today: "43 up · 71 down" and the split bar. */
export function upDown(chgs: readonly (number | null | undefined)[]): { up: number; dn: number; n: number } {
  const known = chgs.filter((c): c is number => c != null && Number.isFinite(c));
  return { up: known.filter((c) => c > EPS).length, dn: known.filter((c) => c < -EPS).length, n: known.length };
}
/** The holding whose move in rupees today is largest either way (the All table's "Biggest move today"). */
export function biggestMove<T extends { label: string; rs: number | null }>(list: readonly T[]): T | null {
  const ok = list.filter((x) => x.rs != null && x.rs !== 0);
  return ok.length ? ok.reduce((a, x) => (Math.abs(x.rs as number) > Math.abs(a.rs as number) ? x : a)) : null;
}

/** The Equity tab's toolbar: search · All scores · Any trend · All sectors · All / Up today / Down today. */
export const SCORE_FILTERS = ["Strong", "Healthy", "Average", "Weak", "Not rated"] as const;
export type TrendFilter = "" | "up" | "side" | "down";
export type DayFilter = "all" | "up" | "down";
export type EqFilt = { q: string; band: (typeof SCORE_FILTERS)[number] | ""; trend: TrendFilter; sec: string; day: DayFilter };
export const NO_FILT: EqFilt = { q: "", band: "", trend: "", sec: "", day: "all" };
export const isFilt = (f: EqFilt) => !!(f.q.trim() || f.band || f.trend || f.sec || f.day !== "all");
const bandWord = (r: EqRow) => (r.prism == null ? "Not rated" : r.band ?? "Not rated");
export function filterEq(rows: readonly EqRow[], f: EqFilt): EqRow[] {
  const q = f.q.trim().toLowerCase();
  return rows.filter((r) => (!q || [r.sym, r.name, r.ind, r.sec].some((x) => (x ?? "").toLowerCase().includes(q)))
    && (!f.band || bandWord(r).toLowerCase() === f.band.toLowerCase())
    && (!f.trend || trendTone(r.st) === (f.trend === "side" ? "flat" : f.trend))
    && (!f.sec || r.sec === f.sec)
    && (f.day === "all" || (r.today != null && (f.day === "up" ? r.today > EPS : r.today < -EPS))));
}
/** The sectors present in the holdings, A to Z (the "All sectors" list). */
export const sectorsOf = (rows: readonly EqRow[]) => [...new Set(rows.map((r) => r.sec).filter((x): x is string => !!x))].sort((a, b) => a.localeCompare(b));
/** The Equity table's sortable headers. */
export type EqSortKey = "name" | "qty" | "value" | "today" | "prism" | "price";
export function sortEq(rows: readonly EqRow[], key: EqSortKey, dir: 1 | -1): EqRow[] {
  const v = (r: EqRow): number | string | null => key === "name" ? coOf(r.sym, r.name).name : key === "qty" ? r.qty ?? null : key === "value" ? r.value ?? null : key === "today" ? r.today : key === "price" ? r.price : r.prism;
  return [...rows].sort((a, b) => {
    const x = v(a), y = v(b);
    if (x == null && y == null) return a.sym.localeCompare(b.sym);
    if (x == null) return 1;
    if (y == null) return -1;
    return (typeof x === "string" ? x.localeCompare(String(y)) : (x as number) - (y as number)) * dir || a.sym.localeCompare(b.sym);
  });
}
/** The score distribution of a list (the Watchlist bar): Strong · Healthy · Average · Weak · Not rated. */
export function scoreSpread(rows: readonly EqRow[]): Record<(typeof SCORE_FILTERS)[number], number> {
  const c = { Strong: 0, Healthy: 0, Average: 0, Weak: 0, "Not rated": 0 };
  for (const r of rows) { const w = bandWord(r) as keyof typeof c; c[w in c ? w : "Not rated"]++; }
  return c;
}

/** "What your stocks say", chip 1: profit against the same quarter a year earlier, at the shares that have reported it. The rule is the dashboard's own
 *  (lib/dashPack.ts myStockSignals): reported = a figure or words; grew = a rise, "Turned profit" or "Loss narrowed"; every other report fell. */
export const profitReported = (r: EqRow) => !!r.prof && (r.prof.pct != null || r.prof.text != null);
export const profitGrew = (r: EqRow) => profitReported(r) && ((r.prof!.pct != null && r.prof!.pct > 0) || r.prof!.text === "Turned profit" || r.prof!.text === "Loss narrowed");
export function profitSignal(rows: readonly EqRow[]): { grew: number; fell: number; reported: number; waiting: number } {
  const rep = rows.filter(profitReported), grew = rep.filter(profitGrew).length;
  return { grew, fell: rep.length - grew, reported: rep.length, waiting: rows.length - rep.length };
}
/** Chip 2: 12-month price strength against the same peer group (Leader / In line / Laggard). */
export function peerSignal(rows: readonly EqRow[]): { lead: number; inLine: number; lag: number; none: number; n: number } {
  const c = { lead: 0, inLine: 0, lag: 0, none: 0, n: rows.length };
  for (const r of rows) { const w = r.peer?.w; if (w === "Leader") c.lead++; else if (w === "Laggard") c.lag++; else if (w === "In line") c.inLine++; else c.none++; }
  return c;
}
/** The Watchlist strip "Strong on fundamentals and value": followed stocks whose FinLit Prism and its valuation part both read 65 or more (Healthy or
 *  Strong), highest first, at most five. A starting point to read the company report; never a recommendation. */
export const strongValue = (rows: readonly EqRow[], n = 5) =>
  rows.filter((r) => r.prism != null && r.prism >= 65 && r.val != null && r.val >= 65).sort((a, b) => (b.prism as number) - (a.prism as number) || a.sym.localeCompare(b.sym)).slice(0, n);

/** "Moved most today": the 2 biggest gains and the 2 biggest falls (pack 01 §9); when one side has fewer, the other fills in. */
export function moversOf<T extends { today: number | null; sym: string }>(list: readonly T[], n = 4): T[] {
  const ups = list.filter((x) => x.today != null && x.today > EPS).sort((a, b) => (b.today as number) - (a.today as number));
  const dns = list.filter((x) => x.today != null && x.today < -EPS).sort((a, b) => (a.today as number) - (b.today as number));
  const half = n / 2, u = Math.min(ups.length, Math.max(half, n - dns.length)), d = Math.min(dns.length, n - u);
  return [...ups.slice(0, u), ...dns.slice(0, d).reverse()];
}

/** The Nifty 50 over one year, from FinLit's stored closes: the last close against the close on or before the same date a year earlier. */
export function yearReturn(rows: readonly { d: string; c: number }[] | undefined): number | null {
  if (!rows || rows.length < 2) return null;
  const last = rows[rows.length - 1], t = new Date(last.d + "T00:00:00Z"); t.setUTCFullYear(t.getUTCFullYear() - 1);
  const iso = t.toISOString().slice(0, 10);
  if (rows[0].d > iso) return null;   // fewer than 12 months stored
  let base: { d: string; c: number } | null = null;
  for (const r of rows) { if (r.d <= iso) base = r; else break; }
  return base && base.c > 0 ? (last.c / base.c - 1) * 100 : null;
}
