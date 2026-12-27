// Task #546: the mutual fund scheme report (the team's "FinLit-MF-Report" pack, 6 Dec 2026), the page every fund opens at from the Mutual Funds list
// and the MF screener (/funds/<code>). Everything pure lives here so it is tested without the page (mfReport546.test.ts): the holdings model (kinds,
// counts and totals worked out from the disclosure, never typed), the month's moves, the exit-load steps read from AMFI's own wording, the at-a-glance
// points, the risk-o-meter level, the compare lists' ranking and the names as they are shown.
// It describes; it never advises: no buy, sell, hold, switch, target or "best" anywhere in this file.
import { displayName } from "./displayName";
import { nf } from "./format";
import type { Holding, Portfolio } from "../holdings/types";/** Task #624 (MF-21): the least gap, in percentage points, between a fund's biggest fall and its similar funds' median for either to be flagged. */
export const FALL_GAP_PP = 0.5;


// ------------------------------------------------------------------------------------------------ numbers as text

export const MINUS = "−";
/** "+1.23%", "−0.96%", "—" when there is no figure. */
export const pctS = (v: number | null | undefined, d = 2) => (v == null || !Number.isFinite(v) ? "—" : (v > 0 ? "+" : v < 0 ? MINUS : "") + nf(Math.abs(v), d) + "%");
/** "1.29%" (no sign), "—" when there is none. */
export const pctU = (v: number | null | undefined, d = 2) => (v == null || !Number.isFinite(v) ? "—" : (v < 0 ? MINUS : "") + nf(Math.abs(v), d) + "%");
/** "+0.52", "−2.83" (percentage points), "—". */
export const ptsS = (v: number | null | undefined, d = 2) => (v == null || !Number.isFinite(v) ? "—" : (v > 0 ? "+" : v < 0 ? MINUS : "") + nf(Math.abs(v), d));
export const toneOf = (v: number | null | undefined) => (v == null || v === 0 ? "" : v > 0 ? "up" : "down");
/** "₹1,47,064" for a crore figure (the "Cr" is set separately, smaller). */
export const croreText = (v: number | null | undefined) => (v == null ? "—" : "₹" + nf(v, v >= 100 ? 0 : 2));
export const ordinal = (n: number) => { const t = n % 100, u = n % 10; return `${n}${t >= 11 && t <= 13 ? "th" : u === 1 ? "st" : u === 2 ? "nd" : u === 3 ? "rd" : "th"}`; };
/** A crore figure from the facts text ("₹1,47,064 crore"), when the list row has none. */
export function croreOfText(s: string | null | undefined): number | null {
  const m = /([\d,]+(?:\.\d+)?)\s*(?:crore|cr)\b/i.exec(String(s ?? ""));
  return m ? Number(m[1].replace(/,/g, "")) : null;
}
/** A percent figure from the facts text ("1.29% a year"). */
export function pctOfText(s: string | null | undefined): number | null {
  const m = /(-?\d+(?:\.\d+)?)\s*%/.exec(String(s ?? ""));
  return m ? Number(m[1]) : null;
}

// ------------------------------------------------------------------------------------------------ names

/** A holding's name as shown: the publisher's capitals in name case, without "Limited" / "Ltd", and the fund house's codes in words
 *  (PPFAS lists its tri-party repo as "TRP_021126": task #635's PDF names it "Tri-party repo (TREPS)", the clearing system's own name; the line as
 *  published stays in its tip). */
export function holdingName(raw: string | null | undefined): string {
  const n = String(raw ?? "").trim();
  if (/^TRP_\d{6}$/i.test(n) || /^(treps|tri-?party repo)\b/i.test(n)) return "Tri-party repo (TREPS)";
  if (/^net receivables?\s*\/\s*\(?payables?\)?$/i.test(n)) return "Net receivables / (payables)";
  return displayName(n).replace(/\s+(Limited|Ltd\.?)(?=\s|$|\))/gi, "").replace(/\s{2,}/g, " ").trim();
}
/** A short name for the boxes of the 10 largest: also without "Inc", "Corp", "Registered Shares", a share class letter and "Corporation of India". */
export function shortHolding(raw: string | null | undefined): string {
  return holdingName(raw).replace(/\s+(Registered Shares( [A-Z])?|Inc\.?( [A-Z])?|Corp\.?|Co\.?|plc)$/i, "").replace(/\s+Corporation of India$/i, "").replace(/\s+[A-Z]$/, "").trim();
}

/** A fund's short name in the compare lists: without the plan and option part, " - " joins and a trailing "Fund" ("UTI - Flexi Cap Fund." → "UTI Flexi Cap"). */
export function fundShort(raw: string | null | undefined): string {
  return displayName(String(raw ?? "")).replace(/\s*[-–(]\s*(direct|regular|growth|idcw|dividend)\b.*$/i, "").replace(/\s+[-–]\s+/g, " ").replace(/[.\s]+$/, "")
    .replace(/\s+Fund$/i, "").replace(/\s{2,}/g, " ").trim();
}

/** Task #162: the full NAV history is kept from AMFI's first day (1 April 2006). "Since launch" is only true for a fund whose NAVs start later. */
export const maxLabel = (first?: string) => (first && first > "2006-04-15" ? "Since launch" : "Since 2006");

// ------------------------------------------------------------------------------------------------ holdings

export type Kind = "india" | "abroad" | "other" | "debt" | "cash";
export const KINDS: Kind[] = ["india", "abroad", "other", "debt", "cash"];
export const KIND_NAME: Record<Kind, string> = { india: "Indian shares", abroad: "Shares listed abroad", other: "REITs, InvITs and fund units", debt: "Debt", cash: "Cash and receivables" };
export const KIND_SHORT: Record<Kind, string> = { india: "Indian shares", abroad: "Listed abroad", other: "REITs, funds", debt: "Debt", cash: "Cash" };

/** What a line is: shares listed in India or abroad (an ISIN outside India, or NSE's "Listed abroad"), REITs / InvITs / fund units, debt or cash. */
export function kindOf(h: Pick<Holding, "assetClass" | "isin" | "industry">): Kind {
  const a = (h.assetClass || "").toLowerCase();
  if (a === "debt") return "debt";
  if (a === "cash") return "cash";
  if (a === "other") return "other";
  if (h.industry === "Listed abroad" || (h.isin && !/^IN/i.test(h.isin))) return "abroad";
  return "india";
}

export type HRow = { i: number; rank: number; name: string; short: string; raw: string; industry: string | null; sector: string | null; isin: string | null; pct: number; valueLakh: number | null; kind: Kind; symbol: string | null };
export type HoldingsModel = {
  rows: HRow[]; top: HRow[]; rest: HRow[]; count: number; top10: number; big: number; small: number; smallPct: number; totalPct: number;
  /** cash and similar lines (TREPS, net receivables): never among the 10 largest, said in plain words (27 Dec 2026) */
  cash: { n: number; pct: number };
  kinds: { kind: Kind; n: number; pct: number }[]; equity: { n: number; pct: number };
  industries: { name: string; pct: number; holdings: HRow[] }[];
};
const sum = (xs: number[]) => xs.reduce((a, b) => a + b, 0);
const r2 = (v: number) => Math.round(v * 100) / 100;

/** Every count and total of section 06, from the disclosure itself (the pack: "computed from data, never typed"). */
export function holdingsModel(p: Pick<Portfolio, "holdings" | "summary">): HoldingsModel {
  const rows: HRow[] = p.holdings.filter((h) => h.pct != null && Number.isFinite(h.pct))
    .map((h, i) => ({ i, rank: 0, raw: h.name, name: holdingName(h.name), short: shortHolding(h.name), industry: h.industry && h.industry !== "Not classified" ? h.industry : null, sector: h.sector || null, isin: h.isin || null,
      pct: h.pct as number, valueLakh: h.valueLakh ?? null, kind: kindOf(h), symbol: h.stockSymbol || null }))
    .sort((a, b) => b.pct - a.pct || a.name.localeCompare(b.name));
  // 27 Dec 2026 (the coordinator's ruling): "holdings" are securities, without cash, everywhere (as the screener counts them). The size rank,
  // the count and the 1% figures follow that set; a cash line keeps rank 0 and is shown in the full list, marked as cash
  const sec = rows.filter((r) => r.kind !== "cash");
  sec.forEach((r, k) => { r.rank = k + 1; });
  // 27 Dec 2026 (the coordinator, KC-2's checker): the 10 largest are the 10 largest holdings that are NOT cash, the basis of the backend's
  // summary.top10Pct and of the similar-fund median printed beside it; cash lines stay in the full list (rest) and in By asset type
  const top = sec.slice(0, 10), inTop = new Set(top), rest = rows.filter((r) => !inTop.has(r));
  const cashRows = rows.filter((r) => r.kind === "cash");
  const small = sec.filter((r) => r.pct < 1);
  const kinds = KINDS.map((kind) => { const a = rows.filter((r) => r.kind === kind); return { kind, n: a.length, pct: r2(sum(a.map((r) => r.pct))) }; }).filter((k) => k.n > 0);
  const eq = rows.filter((r) => r.kind === "india" || r.kind === "abroad");
  const byInd = new Map<string, HRow[]>();
  for (const r of rows) { const k = r.kind === "abroad" ? "Listed abroad" : r.industry; if (k) byInd.set(k, [...(byInd.get(k) || []), r]); }
  const inds = (p.summary?.industries?.length ? p.summary.industries.map((x) => ({ name: x.industry, pct: x.pct }))
    : [...byInd.entries()].map(([name, hs]) => ({ name, pct: r2(sum(hs.map((h) => h.pct))) })).sort((a, b) => b.pct - a.pct))
    .filter((x) => x.name && x.name !== "Not classified");
  return {
    rows, top, rest, count: sec.length, top10: r2(sum(top.map((r) => r.pct))), big: sec.length - small.length, small: small.length, smallPct: r2(sum(small.map((r) => r.pct))),
    totalPct: r2(sum(rows.map((r) => r.pct))), kinds, equity: { n: eq.length, pct: r2(sum(eq.map((r) => r.pct))) },
    cash: { n: cashRows.length, pct: r2(sum(cashRows.map((r) => r.pct))) },
    industries: inds.map((x) => ({ ...x, holdings: byInd.get(x.name) || [] })),
  };
}

// ------------------------------------------------------------------------------------------------ this month's moves

export type MoveKind = "New" | "Exited" | "Increased" | "Decreased";
export type Move = { name: string; kind: MoveKind; now: number; before: number | null; change: number; hkind: Kind; symbol: string | null };
/** One line per holding that came in, went out or changed share against the previous month's disclosure (an unchanged line is not a move). */
export function movesOf(p: Pick<Portfolio, "holdings" | "exited">): Move[] {
  const out: Move[] = [];
  for (const h of p.holdings) {
    if (h.pct == null) continue;
    const ch = String(h.change ?? "").toLowerCase(), before = h.prevPct ?? null;
    const kind: MoveKind | null = ch === "new" ? "New" : ch === "increased" ? "Increased" : ch === "decreased" ? "Decreased" : null;
    if (!kind) continue;
    out.push({ name: holdingName(h.name), kind, now: h.pct, before: kind === "New" ? null : before, change: r2(h.pct - (kind === "New" ? 0 : before ?? 0)), hkind: kindOf(h), symbol: h.stockSymbol || null });
  }
  for (const e of p.exited || []) {
    if (e.prevPct == null) continue;
    out.push({ name: holdingName(e.name), kind: "Exited", now: 0, before: e.prevPct, change: r2(-e.prevPct), hkind: kindOf({ assetClass: e.assetClass ?? null, isin: e.isin ?? null, industry: e.industry ?? null }), symbol: e.stockSymbol || null });
  }
  return out.sort((a, b) => Math.abs(b.change) - Math.abs(a.change) || a.name.localeCompare(b.name));
}
/** The five largest added and cut among shares, REITs and fund units (debt and cash lines move every month and are in the full list). */
export function topMoves(ms: Move[], n = 5) {
  const eq = ms.filter((m) => m.hkind !== "debt" && m.hkind !== "cash");
  return { added: eq.filter((m) => m.change > 0).sort((a, b) => b.change - a.change).slice(0, n), cut: eq.filter((m) => m.change < 0).sort((a, b) => a.change - b.change).slice(0, n) };
}
export const moveCounts = (ms: Move[]) => ({ New: ms.filter((m) => m.kind === "New").length, Exited: ms.filter((m) => m.kind === "Exited").length,
  Increased: ms.filter((m) => m.kind === "Increased").length, Decreased: ms.filter((m) => m.kind === "Decreased").length, All: ms.length });

// ------------------------------------------------------------------------------------------------ exit load

export type ExitStep = { from: number; to: number | null; pct: number };
export type ExitLoad = { steps: ExitStep[]; freePct: number | null };
/** The exit-load steps read from AMFI's own wording ("2.00 % if ... on or before 365 days ...; 1.00 % if ... after 365 days but on or before 730 days;
 *  No Exit Load ... after 730 days"). Null when the wording is not one this reader understands: the page then shows the wording alone, never a guess. */
export function parseExitLoad(text: string | null | undefined): ExitLoad | null {
  const t = String(text ?? "").replace(/\s+/g, " ").trim();
  if (!t) return null;
  const free = /(\d+(?:\.\d+)?)\s*%\s*of the (?:units|investment)[^.]*?without (?:any )?exit load/i.exec(t);
  const freePct = free ? Number(free[1]) : null;
  if (/^(nil|none|no exit load)\.?$/i.test(t) || /^nil\b/i.test(t)) return { steps: [{ from: 0, to: null, pct: 0 }], freePct };
  const steps: ExitStep[] = [];
  const days = (n: string, unit: string) => (/year/i.test(unit) ? Number(n) * 365 : /month/i.test(unit) ? Math.round(Number(n) * 30.4) : Number(n));
  // "1.00 % if redeemed after 365 days but on or before 730 days"
  for (const m of t.matchAll(/(\d+(?:\.\d+)?)\s*%[^%]*?after (\d+) (days?|months?|years?)[^%]*?(?:on or before|within|up to|upto|before) (\d+) (days?|months?|years?)/gi))
    steps.push({ from: days(m[2], m[3]), to: days(m[4], m[5]), pct: Number(m[1]) });
  // "2.00 % if redeemed on or before 365 days" / "1% if redeemed within 1 year" (a step that does not start with "after")
  for (const m of t.matchAll(/(\d+(?:\.\d+)?)\s*%\s*(?:if|for|of the applicable nav,? if)?[^%]*?(?:on or before|within|up to|upto|before|less than) (\d+) (days?|months?|years?)/gi)) {
    const to = days(m[2], m[3]);
    if (/after \d+/i.test(m[0])) continue;
    if (!steps.some((s) => s.to === to)) steps.push({ from: 0, to, pct: Number(m[1]) });
  }
  if (!steps.length) return null;
  steps.sort((a, b) => (a.to ?? Infinity) - (b.to ?? Infinity));
  // each step starts where the one before ends
  for (let k = 1; k < steps.length; k++) steps[k].from = steps[k - 1].to ?? steps[k].from;
  const last = steps[steps.length - 1].to;
  if (last != null) steps.push({ from: last, to: null, pct: 0 });
  return { steps, freePct };
}
/** "in the first year", "between 365 and 730 days", "after 730 days". */
export function stepText(s: ExitStep): string {
  if (s.to == null) return s.from === 0 ? "at any time" : s.from % 365 === 0 ? `after ${s.from / 365 === 1 ? "one year" : s.from / 365 === 2 ? "two years" : `${s.from / 365} years`}` : `after ${s.from} days`;
  if (s.from === 0) return s.to === 365 ? "in the first year" : s.to % 365 === 0 ? `in the first ${s.to / 365} years` : `in the first ${s.to} days`;
  if (s.from === 365 && s.to === 730) return "in the second year";
  return `from day ${s.from} to day ${s.to}`;
}

// ------------------------------------------------------------------------------------------------ risk-o-meter

export const ROM_LEVELS = ["Low", "Low to Moderate", "Moderate", "Moderately High", "High", "Very High"] as const;
/** The SEBI risk-o-meter level, 1 to 6, from AMFI's words; null when the words are not one of the six. */
export function romLevel(word: string | null | undefined): number | null {
  const w = String(word ?? "").toLowerCase().replace(/[^a-z ]/g, " ").replace(/\s+/g, " ").trim();
  const k = ROM_LEVELS.findIndex((x) => x.toLowerCase() === w);
  return k < 0 ? null : k + 1;
}

// ------------------------------------------------------------------------------------------------ compare lists

export type CmpItem = { key: string; code: number; name: string; sub: string; r1: number | null; r3: number | null; sc: number | null; scLabel: string | null; me?: boolean; locked?: boolean; aum?: number | null };
export type RankKey = "r3" | "r1" | "sc";
/** A list ranked by one figure; a row without that figure keeps no rank and sits at the end. Ties fall back to the 3-year figure. */
export function ranked<T extends CmpItem>(list: T[], key: RankKey): (T & { rk: number | null })[] {
  const v = (x: T) => (x[key] ?? -Infinity) as number;
  const sorted = [...list].sort((a, b) => v(b) - v(a) || (b.r3 ?? -Infinity) - (a.r3 ?? -Infinity) || a.name.localeCompare(b.name));
  let n = 0;
  return sorted.map((x) => ({ ...x, rk: x[key] == null ? null : ++n }));
}

// ------------------------------------------------------------------------------------------------ at a glance

export type GlancePoint = { go: string; tone: "good" | "watch"; title: string; text: string; weight: number };
export type GlanceIn = {
  downCapture?: number | null;            // % of similar funds' fall in their falling months
  ter?: number | null; terMedian?: number | null; terN?: number | null; plan?: string;
  fall?: number | null; fallMedian?: number | null;   // biggest month-end fall, last 3 years, negative numbers
  r3?: number | null; r3Median?: number | null; r5?: number | null; r5Median?: number | null;
  r1?: number | null; r1Peers?: (number | null)[];      // the 1-year return of the closest-sized funds
  top10?: number | null;
};
/** Up to two points where the fund reads better than similar funds and one where it reads worse, from figures the page shows, each with the section it
 *  opens. Plain description: "Fell less", "Costs less", never a verdict. */
export function glancePoints(g: GlanceIn): GlancePoint[] {
  const good: GlancePoint[] = [], watch: GlancePoint[] = [];
  if (g.downCapture != null) {
    if (g.downCapture < 90) good.push({ go: "risk", tone: "good", title: "Falls less", text: `${nf(g.downCapture, 0)}% as much as similar funds in their falling months`, weight: (100 - g.downCapture) / 10 });
    else if (g.downCapture > 110) watch.push({ go: "risk", tone: "watch", title: "Fell more", text: `${nf(g.downCapture, 0)}% of similar funds' fall in their falling months`, weight: (g.downCapture - 100) / 10 });
  }
  if (g.ter != null && g.terMedian != null && g.terMedian > 0) {
    const rel = (g.terMedian - g.ter) / g.terMedian;
    const plan = g.plan === "Direct" || g.plan === "Regular" ? `${g.plan} plans` : "similar funds";
    if (rel > 0.1) good.push({ go: "cost", tone: "good", title: "Costs less", text: `${nf(g.ter, 2)}% a year, median of similar ${plan} ${nf(g.terMedian, 2)}%`, weight: rel * 10 });
    else if (rel < -0.1) watch.push({ go: "cost", tone: "watch", title: "Costs more", text: `${nf(g.ter, 2)}% a year, median of similar ${plan} ${nf(g.terMedian, 2)}%`, weight: -rel * 10 });
  }
  if (g.fall != null && g.fallMedian != null && g.fallMedian < 0 && g.downCapture == null) {
    // task #624 (the Mutual funds QA audit, MF-21): a fall is "deeper" or "smaller" only when it differs by at least half a percentage point as well as
    // by a fifth (an arbitrage fund's -0.13% against a median -0.08% is 1.6 times but no real difference, and both read "-0.1%"); when one decimal
    // would show the two as equal, two are shown
    const rel = g.fall / g.fallMedian, gap = Math.abs(g.fall - g.fallMedian) >= FALL_GAP_PP;
    const dp = pctU(g.fall, 1) === pctU(g.fallMedian, 1) ? 2 : 1;
    const text = `Biggest month-end fall ${pctU(g.fall, dp)}, similar median ${pctU(g.fallMedian, dp)}`;
    if (rel < 0.8 && gap) good.push({ go: "risk", tone: "good", title: "Smaller falls", text, weight: (1 - rel) * 10 });
    else if (rel > 1.2 && gap) watch.push({ go: "risk", tone: "watch", title: "Deeper falls", text, weight: (rel - 1) * 10 });
  }
  const long = g.r5 != null && g.r5Median != null ? { v: g.r5, m: g.r5Median, y: 5 } : g.r3 != null && g.r3Median != null ? { v: g.r3, m: g.r3Median, y: 3 } : null;
  if (long) {
    const d = long.v - long.m;
    if (d > 1) good.push({ go: "returns", tone: "good", title: `Ahead over ${long.y} years`, text: `${pctS(long.v)} a year, category median ${pctS(long.m)}`, weight: d });
    else if (d < -1) watch.push({ go: "returns", tone: "watch", title: `Behind over ${long.y} years`, text: `${pctS(long.v)} a year, category median ${pctS(long.m)}`, weight: -d });
  }
  const peers = (g.r1Peers || []).filter((x): x is number => x != null);
  if (g.r1 != null && peers.length >= 3) {
    const below = peers.filter((x) => x > g.r1!).length;
    if (below === peers.length) watch.push({ go: "returns", tone: "watch", title: "Last year trailed", text: `${pctS(g.r1)}, below all ${peers.length} similar-size funds`, weight: 3 });
    else if (below === 0) good.push({ go: "returns", tone: "good", title: "Last year led", text: `${pctS(g.r1)}, above all ${peers.length} similar-size funds`, weight: 3 });
  }
  good.sort((a, b) => b.weight - a.weight); watch.sort((a, b) => b.weight - a.weight);
  return [...good.slice(0, 2), ...watch.slice(0, 1)];
}

// ------------------------------------------------------------------------------------------------ the 10 largest as boxes

export type Box<T> = { item: T; x: number; y: number; w: number; h: number };
/** A squarified treemap (Bruls, Huizing, van Wijk): boxes close to square, area by value, largest first. */
export function squarify<T>(items: { v: number; item: T }[], x: number, y: number, w: number, h: number): Box<T>[] {
  const out: Box<T>[] = [];
  const total = sum(items.map((i) => i.v));
  if (!total || w <= 0 || h <= 0) return out;
  const sc = (w * h) / total;
  let row: { a: number; item: T }[] = [];
  const worst = (rw: { a: number }[], side: number) => { const s = sum(rw.map((r) => r.a)), mx = Math.max(...rw.map((r) => r.a)), mn = Math.min(...rw.map((r) => r.a)); return Math.max((side * side * mx) / (s * s), (s * s) / (side * side * mn)); };
  const flush = () => {
    const s = sum(row.map((r) => r.a));
    if (w >= h) { const cw = s / h; let cy = y; for (const r of row) { out.push({ item: r.item, x, y: cy, w: cw, h: r.a / cw }); cy += r.a / cw; } x += cw; w -= cw; }
    else { const rh = s / w; let cx = x; for (const r of row) { out.push({ item: r.item, x: cx, y, w: r.a / rh, h: rh }); cx += r.a / rh; } y += rh; h -= rh; }
    row = [];
  };
  for (const it of items) { const r = { a: it.v * sc, item: it.item }, side = Math.min(w, h); if (row.length && worst([...row, r], side) > worst(row, side)) flush(); row.push(r); }
  if (row.length) flush();
  return out;
}
/** The shade of a box, one hue from the smallest share (t = 0) to the largest (t = 1). */
export const boxShade = (t: number) => "rgb(" + [[44, 189], [150, 240], [116, 214]].map(([a, b]) => Math.round(a + (b - a) * Math.max(0, Math.min(1, t)))).join(",") + ")";

/** How many lines a name needs in a box of this width; 0 when a word would have to be broken. `measure` is the browser's text width (canvas), or an
 *  estimate where there is none (tests). */
export function linesFor(text: string, width: number, measure: (s: string) => number): number {
  let line = "", lines = 1;
  for (const word of text.split(" ")) {
    if (measure(word) > width) return 0;
    const next = line ? line + " " + word : word;
    if (measure(next) > width) { lines++; line = word; } else line = next;
  }
  return lines;
}
