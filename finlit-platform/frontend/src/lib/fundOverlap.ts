// Task #491: Portfolio Overlap & Diversification on the mutual fund compare page (/funds/compare?ids=...). Pure: no React, no DOM (fundOverlap491.test.ts).
//
// Input: each chosen scheme's latest disclosed monthly portfolio, exactly as its own page reads it (GET /api/mf/{code}/portfolio, finlit.portfolios).
// The maths is the team's brief:
//   overlap of funds A and B   O_AB = Σ_i min(w_Ai, w_Bi)   (a stock a fund does not hold weighs 0 in that fund)
//   average overlap            O_avg = Σ_{A<B} O_AB ÷ C(K, 2)   over the K funds whose holdings are known
//   diversification score      D = 100 − O_avg
// The weights (the reading recorded in the PR and the (i)): every share line keeps the weight its fund discloses, as a percent of the fund's whole NAV.
// Cash, debt, REITs, fund units, derivatives and other non-equity lines are left out of the stock-to-stock sums, and the share weights are NOT scaled up to
// 100% of the equity part: scaling up would make a fund with 60% in shares look as if it had 100% there, which is the inflation the brief rules out.
// Stocks are matched by ISIN. An Indian ordinary share is keyed by its issuer (ISIN characters 4-7), so a company's fully paid and partly paid shares
// (INE397D01024 and IN9397D01014) count as one stock; a share listed abroad is keyed by its own ISIN; two lines of one security in one fund are added
// together. A share line with no ISIN is never matched by name: it stays the fund's own and is reported. A fund whose holdings are not available is left
// out of every figure (never counted as zero overlap) and the score is then marked partial, never shown as complete.
import { holdingName, holdingShort } from "./holdingName";
import { isPortfolio, type Holding, type PortfolioResult } from "../holdings/types";

/** The brief's descriptive bands of overlap (not regulatory classes): below 30% low, 30% to 60% moderate, above 60% high. */
export const BAND_LOW_BELOW = 30;
export const BAND_HIGH_ABOVE = 60;
export type Band = "Low" | "Moderate" | "High";
/** The band of an overlap in percent, read on the figure as shown (one decimal), so the word always matches the number on the page. */
export function overlapBand(pct: number): Band {
  const v = Math.round(pct * 10) / 10;
  return v < BAND_LOW_BELOW ? "Low" : v <= BAND_HIGH_ABOVE ? "Moderate" : "High";
}

const r4 = (x: number) => Math.round(x * 1e4) / 1e4;
/** Derivative lines a fund file may still list among its shares (the backend's own pattern, disclosure_parsers/model.py DERIVATIVE). */
const DERIVATIVE = /\b(futures?|fut|options?|swaps?|irs|fra|short)\b/i;

export type FundIn = {
  code: number; name: string;
  /** the portfolio answer; undefined while it loads */
  portfolio: PortfolioResult | undefined | null;
  /** set when the request failed */
  error?: string | null;
};

/** Why a share line was keyed the way it was, for the advanced details. */
export type Combined = { key: string; name: string; lines: number; isins: string[] };
export type FundEq = {
  code: number; name: string; index: number;
  state: "ok" | "loading" | "missing";
  /** the reason when state is missing */
  why: string | null;
  asOf: string | null; source: string | null; sourceUrl: string | null;
  /** key -> weight, percent of the fund's NAV */
  w: Map<string, number>;
  /** share weight counted (percent of NAV) and lines */
  equityPct: number; equityLines: number;
  /** non-equity lines left out of the stock sums and their weight (percent of NAV) */
  excludedLines: number; excludedPct: number;
  /** share lines with no usable ISIN: kept as this fund's own, never matched by name */
  noIsinLines: number; noIsinPct: number;
  /** share lines the fund lists with no weight: the overlap cannot be complete */
  noWeightLines: number;
  /** two or more lines that are one stock (share classes, a security listed twice) */
  combined: Combined[];
};
export type StockInfo = { key: string; name: string; short: string; symbol: string | null; isin: string | null };

/** Above this share of a fund's share part without a usable ISIN, the fund is left out of the overlap (backend spread.NO_ISIN_MAX: the same). */
export const NO_ISIN_MAX = 0.05;
export const noIsinWhy = (share: number) => `${Math.round(share * 100)}% of its shares have no ISIN in the file, so FinLit can't match them yet.`;
/** The share (0 to 1) of a fund's share part whose lines carry no usable ISIN, by weight (backend spread.no_isin_weight: the same). */
export function noIsinShare(holdings: Pick<Holding, "isin" | "assetClass" | "name" | "pct">[], fundCode: number): number {
  let total = 0, without = 0;
  for (const h of holdings) {
    const k = stockKey(h, fundCode);
    if (!k || h.pct == null || h.pct <= 0) continue;
    total += h.pct;
    if (!k.byIsin) without += h.pct;
  }
  return total > 0 ? without / total : 0;
}

/** The key one share line is matched on, or null when the line is not a share (non-equity). */
export function stockKey(h: Pick<Holding, "isin" | "assetClass" | "name" | "pct">, fundCode: number): { key: string; byIsin: boolean } | null {
  if (h.assetClass !== "equity") return null;
  if (DERIVATIVE.test(h.name || "")) return null;
  const isin = (h.isin || "").trim().toUpperCase();
  if (/^[A-Z]{2}[A-Z0-9]{9}\d$/.test(isin)) {
    if (isin.startsWith("IN")) {
      // Indian ISIN: IN + issuer type (E company, 9 partly paid) + 4-character issuer + 2-digit security type (01 = equity share) + serial + check
      if ((isin[2] === "E" || isin[2] === "9") && isin.slice(7, 9) === "01") return { key: "IN:" + isin.slice(3, 7), byIsin: true };
      return null;   // a bond, paper, preference share, fund unit or government security filed among the shares: not a stock
    }
    return { key: isin, byIsin: true };   // listed abroad
  }
  return { key: `noisin:${fundCode}:${(h.name || "").trim().toLowerCase()}`, byIsin: false };
}

/** One fund's share weights, keyed for matching, with what was left out and why. */
export function readFund(f: FundIn, index: number, info: Map<string, StockInfo>): FundEq {
  const base: FundEq = { code: f.code, name: f.name, index, state: "ok", why: null, asOf: null, source: null, sourceUrl: null, w: new Map(), equityPct: 0, equityLines: 0,
    excludedLines: 0, excludedPct: 0, noIsinLines: 0, noIsinPct: 0, noWeightLines: 0, combined: [] };
  if (f.error) return { ...base, state: "missing", why: f.error };
  if (f.portfolio === undefined) return { ...base, state: "loading" };
  if (!isPortfolio(f.portfolio)) return { ...base, state: "missing", why: (f.portfolio && "unavailable" in f.portfolio ? f.portfolio.unavailable : null) || "No portfolio is published for this scheme in the sources loaded." };
  const p = f.portfolio;
  const out: FundEq = { ...base, asOf: p.asOf, source: p.source, sourceUrl: p.sourceUrl };
  const lines = new Map<string, { n: number; isins: Set<string>; names: string[] }>();
  for (const h of p.holdings) {
    const k = stockKey(h, f.code);
    if (!k) { out.excludedLines++; out.excludedPct += h.pct ?? 0; continue; }
    if (h.pct == null) { out.noWeightLines++; continue; }
    if (h.pct <= 0) { out.excludedLines++; continue; }   // a short leg or a negative line is not a holding of the stock
    out.equityLines++;
    out.equityPct += h.pct;
    if (!k.byIsin) { out.noIsinLines++; out.noIsinPct += h.pct; }
    out.w.set(k.key, (out.w.get(k.key) ?? 0) + h.pct);
    const l = lines.get(k.key) ?? { n: 0, isins: new Set<string>(), names: [] };
    l.n++; if (h.isin) l.isins.add(h.isin.toUpperCase()); l.names.push(h.name);
    lines.set(k.key, l);
    // the name shown: an ordinary (INE...01) line with a listed symbol is preferred over a partly paid or unmatched one
    const cur = info.get(k.key);
    const ordinary = !!h.isin && /^INE/i.test(h.isin);
    if (!cur || (!cur.symbol && h.stockSymbol) || (ordinary && cur.isin && !/^INE/i.test(cur.isin))) {
      info.set(k.key, { key: k.key, name: holdingName(h.name) || h.name, short: holdingShort(h.name, h.stockSymbol || "") || h.name, symbol: h.stockSymbol || cur?.symbol || null, isin: h.isin || cur?.isin || null });
    }
  }
  for (const [key, l] of lines) if (l.n > 1) out.combined.push({ key, name: info.get(key)?.name ?? l.names[0], lines: l.n, isins: [...l.isins] });
  for (const [k, v] of out.w) out.w.set(k, r4(v));
  out.equityPct = r4(out.equityPct); out.excludedPct = r4(out.excludedPct); out.noIsinPct = r4(out.noIsinPct);
  // 27 Dec 2026 (the coordinator, the same rule as My mutual funds): share lines without a usable ISIN above 5% of the fund's share part would understate
  // every overlap, so the fund is left out of every figure and named with that weight; at 5% or less they stay the fund's own lines
  const without = out.equityPct > 0 ? out.noIsinPct / out.equityPct : 0;
  if (without > NO_ISIN_MAX) return { ...out, state: "missing", why: noIsinWhy(without) };
  return out;
}

export type Pair = { a: number; b: number; pct: number; common: number; drivers: { key: string; w: number }[] };
/** O_AB = Σ min(w_A, w_B): the stocks both hold, each counted at its smaller weight. Drivers: the largest of those terms. */
export function pairOverlap(A: FundEq, B: FundEq): Pair {
  let pct = 0, common = 0;
  const terms: { key: string; w: number }[] = [];
  const [small, big] = A.w.size <= B.w.size ? [A.w, B.w] : [B.w, A.w];
  for (const [k, v] of small) {
    const u = big.get(k);
    if (u == null) continue;
    const m = Math.min(v, u);
    pct += m; common++; terms.push({ key: k, w: m });
  }
  terms.sort((x, y) => y.w - x.w || x.key.localeCompare(y.key));
  return { a: A.index, b: B.index, pct: r4(pct), common, drivers: terms.slice(0, 5) };
}

export type StockRow = StockInfo & {
  /** weight in each chosen fund, by position; 0 = the fund's holdings are known and it does not hold the stock; null = that fund's holdings are not known */
  weights: (number | null)[];
  holders: number;
  /** the stock's part of the average overlap: Σ over pairs of min(w_A, w_B) ÷ number of pairs; the column adds up to O_avg */
  contribution: number;
  /** its largest single weight among the funds */
  maxWeight: number;
};
export type UniqueRow = { index: number; count: number; pct: number; sharedPct: number; stocks: { key: string; name: string; symbol: string | null; isin: string | null; w: number }[] };

export type Overlap = {
  funds: FundEq[];
  /** every scheme's portfolio has answered */
  settled: boolean;
  /** the funds whose holdings are known (positions in `funds`) */
  known: number[];
  /** every fund known and every share line has a weight: only then is the score complete */
  complete: boolean;
  /** why the score is not complete (one line per reason) */
  gaps: string[];
  pairs: Pair[];
  /** O_avg and D over the known funds; null with fewer than two known */
  avg: number | null; score: number | null; band: Band | null;
  stocks: StockRow[];
  common: StockRow[]; unique: StockRow[];
  perFund: UniqueRow[];
  /** score with each fund left out (three or more known funds), by position; null where it cannot be worked out */
  without: (number | null)[];
  dates: { distinct: string[]; differ: boolean };
  info: Map<string, StockInfo>;
};

const choose2 = (k: number) => (k * (k - 1)) / 2;

/** The whole section's figures from the chosen schemes' portfolios. */
export function computeOverlap(input: FundIn[]): Overlap {
  const info = new Map<string, StockInfo>();
  const funds = input.map((f, i) => readFund(f, i, info));
  const settled = funds.every((f) => f.state !== "loading");
  const known = funds.filter((f) => f.state === "ok").map((f) => f.index);
  const gaps: string[] = [];
  for (const f of funds) {
    if (f.state === "missing") gaps.push(`${f.name}: holdings not available (${(f.why || "").replace(/\.\s*$/, "")}). It is left out of every figure, not counted as zero overlap.`);
    else if (f.state === "ok" && f.noWeightLines > 0) gaps.push(`${f.name}: ${f.noWeightLines} share line${f.noWeightLines === 1 ? "" : "s"} listed with no weight, so its overlap may be understated.`);
  }
  const complete = settled && known.length === funds.length && funds.every((f) => f.noWeightLines === 0);
  const pairs: Pair[] = [];
  for (let i = 0; i < known.length; i++) for (let j = i + 1; j < known.length; j++) pairs.push(pairOverlap(funds[known[i]], funds[known[j]]));
  const avgOf = (ps: Pair[]) => (ps.length ? r4(ps.reduce((a, p) => a + p.pct, 0) / ps.length) : null);
  const avg = known.length >= 2 ? avgOf(pairs) : null;
  const score = avg == null ? null : r4(100 - avg);

  // every stock: its weights, how many known funds hold it, its part of the average overlap
  const keys = new Set<string>();
  for (const i of known) for (const k of funds[i].w.keys()) keys.add(k);
  const nPairs = choose2(known.length);
  const stocks: StockRow[] = [...keys].map((k) => {
    const weights = funds.map((f) => (f.state === "ok" ? f.w.get(k) ?? 0 : null));
    const held = known.map((i) => weights[i] as number);
    let sum = 0;
    for (let a = 0; a < held.length; a++) for (let b = a + 1; b < held.length; b++) sum += Math.min(held[a], held[b]);
    const inf = info.get(k)!;
    return { ...inf, weights, holders: held.filter((x) => x > 0).length, contribution: nPairs ? r4(sum / nPairs) : 0, maxWeight: Math.max(0, ...held) };
  });
  const common = stocks.filter((s) => s.holders >= 2);
  const unique = stocks.filter((s) => s.holders === 1);
  const perFund: UniqueRow[] = known.map((i) => {
    const own = unique.filter((s) => (s.weights[i] ?? 0) > 0).map((s) => ({ key: s.key, name: s.name, symbol: s.symbol, isin: s.isin, w: s.weights[i] as number })).sort((x, y) => y.w - x.w || x.name.localeCompare(y.name));
    const pct = r4(own.reduce((a, s) => a + s.w, 0));
    return { index: i, count: own.length, pct, sharedPct: r4(funds[i].equityPct - pct), stocks: own };
  });
  const without = funds.map((f) => {
    if (known.length < 3 || f.state !== "ok") return null;
    const a = avgOf(pairs.filter((p) => p.a !== f.index && p.b !== f.index));
    return a == null ? null : r4(100 - a);
  });
  const distinct = [...new Set(known.map((i) => funds[i].asOf).filter((d): d is string => !!d))].sort();
  return { funds, settled, known, complete, gaps, pairs, avg, score, band: avg == null ? null : overlapBand(avg), stocks, common, unique, perFund, without,
    dates: { distinct, differ: distinct.length > 1 || known.some((i) => !funds[i].asOf) }, info };
}

export type SortBy = "overlap" | "holders" | "weight";
export const SORT_LABELS: Record<SortBy, string> = { overlap: "Highest overlap contribution", holders: "Number of funds holding it", weight: "Highest single allocation" };
/** The three orders of the common stocks table the brief asks for; ties fall back to the other two figures, then the name. */
export function sortStocks(rows: StockRow[], by: SortBy): StockRow[] {
  const f: Record<SortBy, (s: StockRow) => number> = { overlap: (s) => s.contribution, holders: (s) => s.holders, weight: (s) => s.maxWeight };
  const order: SortBy[] = [by, ...(["overlap", "holders", "weight"] as SortBy[]).filter((x) => x !== by)];
  return [...rows].sort((a, b) => { for (const k of order) { const d = f[k](b) - f[k](a); if (Math.abs(d) > 1e-9) return d; } return a.name.localeCompare(b.name); });
}

const pctT = (v: number, d = 1) => `${(Math.round(v * 10 ** d) / 10 ** d).toFixed(d)}%`;
const listAnd = (xs: string[]) => (xs.length <= 1 ? xs.join("") : `${xs.slice(0, -1).join(", ")} and ${xs[xs.length - 1]}`);
const listOr = (xs: string[]) => (xs.length <= 1 ? xs.join("") : `${xs.slice(0, -1).join(", ")} or ${xs[xs.length - 1]}`);

/** Short observations, each worked out from the figures above (never stock text). Describes; never advises. */
export function insights(o: Overlap, short: (i: number) => string): string[] {
  const out: string[] = [];
  if (o.known.length < 2 || o.avg == null) return out;
  const nm = (k: string) => o.info.get(k)?.short ?? k;
  const sorted = [...o.pairs].sort((a, b) => b.pct - a.pct);
  const top = sorted[0];
  if (top.pct > 0) {
    const d = top.drivers.slice(0, 3).map((x) => nm(x.key));
    out.push(`${short(top.a)} and ${short(top.b)} have ${pctT(top.pct)} portfolio overlap (${top.common} stock${top.common === 1 ? "" : "s"} in common), driven mainly by ${listAnd(d)}.`);
  } else out.push("None of the selected funds holds a stock that another selected fund holds.");
  if (o.pairs.length >= 3) {
    const low = sorted[sorted.length - 1];
    if (low !== top) out.push(`The least alike pair is ${short(low.a)} and ${short(low.b)}: ${pctT(low.pct)} overlap.`);
  }
  const all = o.common.filter((s) => s.holders === o.known.length);
  if (o.known.length >= 3 && all.length) {
    const lead = sortStocks(all, "overlap").slice(0, 3).map((s) => s.short);
    out.push(`${all.length} stock${all.length === 1 ? " is" : "s are"} held by all ${o.known.length} funds, led by ${listAnd(lead)}.`);
  }
  const most = [...o.perFund].sort((a, b) => b.pct - a.pct || b.count - a.count)[0];
  if (most && most.count > 0) out.push(`${short(most.index)} introduces ${most.count} stock${most.count === 1 ? "" : "s"} not held by the other selected funds: ${pctT(most.pct)} of its portfolio.`);
  const none = o.perFund.filter((u) => u.count === 0 && o.funds[u.index].equityLines > 0);
  const least = [...o.perFund].sort((a, b) => a.pct - b.pct || a.count - b.count)[0];
  if (none.length) out.push(`Every stock ${listAnd(none.map((u) => short(u.index)))} hold${none.length === 1 ? "s" : ""} is also held by at least one other selected fund.`);
  else if (least && most && least.index !== most.index) {
    out.push(`${short(least.index)} adds the least of its own: ${least.count} stock${least.count === 1 ? "" : "s"}, ${pctT(least.pct)} of its portfolio; ${pctT(least.sharedPct)} of it is in stocks another selected fund also holds.`);
  }
  // the brief's third question ("is adding another fund improving diversification?"): the score of the others with each fund left out
  if (o.complete && o.known.length >= 3 && o.score != null) {
    const D = Math.round(o.score), n = o.known.length - 1;
    const w = o.known.map((i) => ({ i, s: Math.round(o.without[i] as number) }));
    const lo = Math.min(...w.map((x) => x.s)), hi = Math.max(...w.map((x) => x.s));
    const at = (v: number) => w.filter((x) => x.s === v).map((x) => short(x.i));
    if (lo < D) { const who = at(lo); out.push(`${listAnd(who)} add${who.length === 1 ? "s" : ""} the most to the score: without ${who.length === 1 ? "it" : "either one"}, the other ${n} funds score ${lo}/100, against ${D}/100 with all ${o.known.length}.`); }
    if (hi > D) { const who = at(hi); out.push(`Without ${listOr(who)}, the other ${n} funds score ${hi}/100: higher than with all ${o.known.length}, because ${who.length === 1 ? "its" : "each one's"} average overlap with the others is above the average pair's.`); }
  }
  for (const i of o.known) if (o.funds[i].equityLines === 0) out.push(`${short(i)} holds no shares in its latest disclosure (only debt, cash or other instruments), so it has no stock overlap with the others.`);
  const band = o.band!;
  out.push(band === "Low"
    ? `Across the ${o.known.length} schemes, an average pair has ${pctT(o.avg)} of its money in the same stocks: low overlap by the bands used here.`
    : `Although ${o.known.length} different schemes are compared, an average pair has ${pctT(o.avg)} of its money in the same companies: ${band.toLowerCase()} overlap by the bands used here.`);
  return out;
}
