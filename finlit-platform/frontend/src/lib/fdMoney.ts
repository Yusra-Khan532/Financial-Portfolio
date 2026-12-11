// Task #616 (dashboard pack 01, Your money): the figures of the Your money section, as plain functions the card draws and the tests check.
// All: one row per asset class (value, today in ₹ and %, 1 year, share of total, its score, the short- and long-term trend words), a total row and
// "Moved most today". Equity: the holdings table's search, filters, sorts and columns. Mutual funds: a row per fund type. Describes; never advises.
import { classify } from "./mfCategories";
import { SCORE_BANDS } from "./mfScore";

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

/** "Moved most today": the three biggest rises and the biggest fall (the pack's four chips); with no fall, the four biggest moves either way. */
export function movedMost<T extends { chg: number | null }>(list: readonly T[], n = 4): T[] {
  const moved = list.filter((x) => x.chg != null && x.chg !== 0);
  const ups = moved.filter((x) => (x.chg as number) > 0).sort((a, b) => (b.chg as number) - (a.chg as number));
  const downs = moved.filter((x) => (x.chg as number) < 0).sort((a, b) => (a.chg as number) - (b.chg as number));
  if (!downs.length || !ups.length) return [...moved].sort((a, b) => Math.abs(b.chg as number) - Math.abs(a.chg as number)).slice(0, n);
  const out = [...ups.slice(0, n - 1), downs[0]];
  const rest = [...ups.slice(n - 1), ...downs.slice(1)].sort((a, b) => Math.abs(b.chg as number) - Math.abs(a.chg as number));
  return [...out, ...rest].slice(0, n);
}

/* ---------- the Equity (and Watchlist) holdings table ---------- */
export type Size = "Large" | "Mid" | "Small" | "Micro";
export type PeerWord = "Leader" | "In line" | "Laggard";
export type Yoy = { pct: number | null; text: string | null; why?: string | null };
export type EqRow = {
  sym: string; name: string | null; ind: string | null; size: Size | null; price: number | null; today: number | null;
  prism: number | null; band: string | null; /** why there is no Prism score (not rated, not loaded) */ prismWhy?: string | null; st: string | null; lt: string | null; peer: { w: PeerWord; rank: number; of: number } | null;
  rev: Yoy | null; prof: Yoy | null;
};
export const BANDS = ["Strong", "Healthy", "Average", "Weak"] as const;   // FinLit Prism's four bands (lib/planScore.tsx)
export const SIZES: Size[] = ["Large", "Mid", "Small", "Micro"];
export const PEERS: PeerWord[] = ["Leader", "In line", "Laggard"];
export type EqFilter = { q: string; size: Size | ""; band: (typeof BANDS)[number] | ""; peer: PeerWord | "" };
export const NO_FILTER: EqFilter = { q: "", size: "", band: "", peer: "" };
export type SortKey = "move" | "name" | "size" | "price" | "today" | "prism" | "peer" | "rev" | "prof" | "st" | "lt" | "ind";
export type Sort = { key: SortKey; dir: 1 | -1 };
/** The Sort menu: Biggest move first, Today high/low, Prism high/low, Revenue YoY, Profit YoY, Peer standing, Name A–Z. */
export const SORT_MENU: { id: string; label: string; sort: Sort }[] = [
  { id: "move", label: "Biggest move first", sort: { key: "move", dir: -1 } },
  { id: "today-hi", label: "Today, high to low", sort: { key: "today", dir: -1 } }, { id: "today-lo", label: "Today, low to high", sort: { key: "today", dir: 1 } },
  { id: "prism-hi", label: "FinLit Prism, high to low", sort: { key: "prism", dir: -1 } }, { id: "prism-lo", label: "FinLit Prism, low to high", sort: { key: "prism", dir: 1 } },
  { id: "rev", label: "Revenue YoY, high to low", sort: { key: "rev", dir: -1 } }, { id: "prof", label: "Profit YoY, high to low", sort: { key: "prof", dir: -1 } },
  { id: "peer", label: "Peer standing, leaders first", sort: { key: "peer", dir: -1 } }, { id: "name", label: "Name A–Z", sort: { key: "name", dir: 1 } },
];
export const sortLabel = (s: Sort) => SORT_MENU.find((m) => m.sort.key === s.key && m.sort.dir === s.dir)?.label
  ?? `${COL_LABEL[s.key as ColKey] ?? (s.key === "name" ? "Name" : s.key)}, ${s.dir === -1 ? "high to low" : "low to high"}`;

/** Words for a YoY with no number: a profit after a loss sorts above every growth, a loss that widened below every fall. */
export function yoyValue(y: Yoy | null | undefined): number | null {
  if (!y) return null;
  if (y.pct != null) return y.pct;
  const t = (y.text || "").toLowerCase();
  return /turned profit/.test(t) ? 1e6 : /narrowed/.test(t) ? -1e5 : /widened|turned loss|turned to loss/.test(t) ? -1e6 : null;
}
const SIZE_ORDER: Record<Size, number> = { Large: 4, Mid: 3, Small: 2, Micro: 1 };
const PEER_ORDER: Record<PeerWord, number> = { Leader: 3, "In line": 2, Laggard: 1 };
export function sortValue(r: EqRow, k: SortKey): number | string | null {
  switch (k) {
    case "move": return r.today == null ? null : Math.abs(r.today);
    case "name": return r.sym;
    case "ind": return r.ind;
    case "size": return r.size ? SIZE_ORDER[r.size] : null;
    case "price": return r.price;
    case "today": return r.today;
    case "prism": return r.prism;
    case "peer": return r.peer ? PEER_ORDER[r.peer.w] * 1000 - r.peer.rank / Math.max(1, r.peer.of) : null;
    case "rev": return yoyValue(r.rev);
    case "prof": return yoyValue(r.prof);
    case "st": { const x = trendRank(r.st); return x < 0 ? null : x; }
    case "lt": { const x = trendRank(r.lt); return x < 0 ? null : x; }
  }
}
/** Sorted rows; a row without the figure always goes last, whichever the direction. */
export function sortRows(rows: readonly EqRow[], s: Sort): EqRow[] {
  return [...rows].sort((a, b) => {
    const x = sortValue(a, s.key), y = sortValue(b, s.key);
    if (x == null && y == null) return a.sym.localeCompare(b.sym);
    if (x == null) return 1;
    if (y == null) return -1;
    const c = typeof x === "string" ? x.localeCompare(String(y)) : (x as number) - (y as number);
    return c * s.dir || a.sym.localeCompare(b.sym);
  });
}
export function filterRows(rows: readonly EqRow[], f: EqFilter): EqRow[] {
  const q = f.q.trim().toLowerCase();
  return rows.filter((r) => (!q || r.sym.toLowerCase().includes(q) || (r.name ?? "").toLowerCase().includes(q) || (r.ind ?? "").toLowerCase().includes(q))
    && (!f.size || r.size === f.size) && (!f.band || (r.band ?? "").toLowerCase() === f.band.toLowerCase()) && (!f.peer || r.peer?.w === f.peer));
}
export const isFiltered = (f: EqFilter) => !!(f.q.trim() || f.size || f.band || f.peer);
/** How many rows show before "Show all": 10 (6 in Compact); a filtered list of 25 or fewer shows in full. */
export const rowsToShow = (n: number, filtered: boolean, compact: boolean, all: boolean) => (all || (filtered && n <= 25) ? n : Math.min(n, compact ? 6 : 10));

export type ColKey = "ind" | "size" | "price" | "today" | "prism" | "peer" | "st" | "lt" | "rev" | "prof" | "alert";
export type Group = "co" | "px" | "fl" | "qt" | "al";
export const COLS: { k: ColKey; label: string; group: Group; tip: string }[] = [
  { k: "ind", label: "Industry", group: "px", tip: "The company's industry" },
  { k: "size", label: "Size", group: "px", tip: "Large, mid, small or micro cap" },
  { k: "price", label: "Price", group: "px", tip: "The last price" },
  { k: "today", label: "Today", group: "px", tip: "The share price move on the latest trading day" },
  { k: "prism", label: "FinLit Prism", group: "fl", tip: "Financial health from 0 to 100" },
  { k: "peer", label: "Vs its peers", group: "fl", tip: "The share price over the last year against companies in the same peer group" },
  { k: "st", label: "Short-term trend", group: "fl", tip: "The price trend over weeks, in words" },
  { k: "lt", label: "Long-term trend", group: "fl", tip: "The price trend over months, in words" },
  { k: "rev", label: "Revenue YoY", group: "qt", tip: "The latest quarter's revenue against the same quarter a year earlier" },
  { k: "prof", label: "Profit YoY", group: "qt", tip: "The latest quarter's net profit against the same quarter a year earlier" },
  { k: "alert", label: "Alert", group: "al", tip: "Your price alerts on the share" },
];
export const COL_LABEL = Object.fromEntries(COLS.map((c) => [c.k, c.label])) as Record<ColKey, string>;
export type Cols = Record<ColKey, boolean>;
export const USUAL_COLS: Cols = { ind: false, size: true, price: true, today: true, prism: true, peer: true, st: false, lt: false, rev: true, prof: true, alert: true };
/** The group bands over the columns on: [group, title, how many columns]; a group with no column on is left out. */
export function bands(cols: Cols, quarter: string | null): { g: Group; title: string; span: number }[] {
  const on = COLS.filter((c) => cols[c.k]);
  const title = (g: Group) => g === "co" ? "Company" : g === "px" ? (cols.ind ? "Industry, size & price" : "Size & price") : g === "fl" ? "FinLit reading" : g === "qt" ? `Latest quarter${quarter ? ` · ${quarter}` : ""}` : "";
  const out: { g: Group; title: string; span: number }[] = [{ g: "co", title: title("co"), span: 1 }];
  for (const g of ["px", "fl", "qt", "al"] as Group[]) { const n = on.filter((c) => c.group === g).length; if (n) out.push({ g, title: title(g), span: n }); }
  return out;
}

/* ---------- Mutual funds: one row per fund type ---------- */
export type FundLike = { category: string | null; value: number | null; r1y: number | null; score: number | null; locked: boolean };
const TYPE_WORD: Record<string, string> = { equity: "Equity funds", hybrid: "Hybrid funds", debt: "Debt funds", solution: "Solution-oriented funds", index: "Index funds", other: "Other funds" };
export function fundTypeOf(category: string | null): { key: string; label: string; sub: string | null } {
  if (!category) return { key: "other", label: TYPE_WORD.other, sub: null };
  const c = classify(category);
  const key = c.tab === "other" && /^index-/.test(c.key) ? "index" : c.tab;
  return { key, label: TYPE_WORD[key] ?? TYPE_WORD.other, sub: c.label };
}
export function fundTypes(funds: readonly FundLike[]): { key: string; label: string; subs: string[]; n: number; value: number | null; r1y: number | null; score: number | null; scored: number }[] {
  const order = ["equity", "hybrid", "index", "debt", "solution", "other"];
  const by = new Map<string, FundLike[]>();
  for (const f of funds) { const k = fundTypeOf(f.category).key; by.set(k, [...(by.get(k) ?? []), f]); }
  return order.filter((k) => by.has(k)).map((k) => {
    const list = by.get(k)!, valued = list.filter((f) => f.value != null && f.value > 0);
    const subs = [...new Set(list.map((f) => fundTypeOf(f.category).sub).filter((x): x is string => !!x))];
    const scored = list.filter((f) => !f.locked && f.score != null);
    const sc = weighted(scored.map((f) => ({ pct: f.score, w: f.value ?? 1 })));
    return { key: k, label: TYPE_WORD[k], subs, n: list.length, value: valued.length ? valued.reduce((a, f) => a + (f.value as number), 0) : null,
      r1y: weighted(list.map((f) => ({ pct: f.r1y, w: f.value }))), score: sc == null ? null : Math.round(sc), scored: scored.length };
  });
}
/** The Mutual Fund Score's word for a number (the fund pages' own bands, lib/mfScore.ts SCORE_BANDS). */
export const fundWord = (v: number | null) => (v == null ? null : SCORE_BANDS.find(([, lo, hi]) => v >= lo && (v < hi || hi === 100))?.[0] ?? null);
