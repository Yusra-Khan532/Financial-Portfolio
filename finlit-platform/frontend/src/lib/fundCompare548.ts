// Task #548 (the team's design pack "FinLit-MF-Compare", design C, 6 Dec 2026): the pure readings behind /funds/compare?ids=. No React, no DOM
// (lib/fundCompare548.test.ts). Every figure comes from the live API (/api/mf/compare, /api/mf/scores, /api/mf/scores/history, /api/mf/{code}/facts,
// /api/mf/{code}/portfolio); this file only ranks, counts, subtracts and rebases them, exactly as the pack's docs/DATA_SPEC.md says, and never types a number.
// A figure the API does not have stays empty with the API's own reason. Describe, never advise: "leads" and the quick take describe past figures only.
import { GROWTH_RETURNS_LABEL, type CompareFund, type FactVal, type FundFacts, type Points } from "./mf";
import type { ScoreItem } from "./mfScore";
import { MINUS, dateIN, nf } from "./format";
import { displayName } from "./displayName";
import { FUND_SLOT_COLOURS } from "./palettes";
import { computeOverlap, overlapBand, type Band, type FundIn, type Overlap } from "./fundOverlap";
import { categoryShort, navText } from "./mf";
import { isPortfolio } from "../holdings/types";

// ------------------------------------------------------------------------------------------------ fund identity (design-tokens.json fund_identity)

export type Shape = "o" | "s" | "t" | "d";
/** One colour AND one marker shape per pick slot, never by rank: circle, square, triangle, diamond. */
export const SLOTS: { color: string; shape: Shape; shapeName: string }[] = [
  { color: FUND_SLOT_COLOURS[0], shape: "o", shapeName: "circle" },
  { color: FUND_SLOT_COLOURS[1], shape: "s", shapeName: "square" },
  { color: FUND_SLOT_COLOURS[2], shape: "t", shapeName: "triangle" },
  { color: FUND_SLOT_COLOURS[3], shape: "d", shapeName: "diamond" },
];

/** A short name for chips and column heads: the display name without "Fund", a bracketed note or a plan / option tail. The full name stays in titles. */
export function shortName(raw: string): string {
  let s = displayName(raw).replace(/\s*\([^)]*\)\s*/g, " ");
  s = s.replace(/\s*[-–]\s*(direct|regular)\b.*$/i, "").replace(/\s+(direct|regular)\s+plan\b.*$/i, "").replace(/\s*[-–]?\s*growth(\s+option)?\s*$/i, "");
  s = s.replace(/\s+fund\s*$/i, "").replace(/\s+/g, " ").trim();
  return s || displayName(raw);
}
export const amcShort = (a: string) => a.replace(/\s*mutual fund\s*$/i, "").trim();
const ETF_CATEGORY = /\bETFs?\b|exchange\s+traded/i;
/** "Direct", "Regular", or "ETF" for an exchange-traded fund (AMFI files ETFs with no plan; the same rule as mf/Bits planLabel). */
export const planWord = (plan: string, category?: string | null) => (plan === "Unspecified" ? (ETF_CATEGORY.test(category ?? "") ? "ETF" : "Plan not stated") : plan);

// ------------------------------------------------------------------------------------------------ number text

export const sgn = (v: number, d = 2, unit = "%") => (v < 0 ? MINUS : v > 0 ? "+" : "") + nf(Math.abs(v), d) + unit;
export const pctPlain = (v: number, d = 2) => (v < 0 ? MINUS : "") + nf(Math.abs(v), d) + "%";
export const inr = (v: number, d = 0) => "₹" + nf(v, d);
const round = (v: number, d: number) => Math.round(v * 10 ** d) / 10 ** d;

/** The number in an AMFI fact sent as text: "1.29% a year" → 1.29, "₹1,47,064 crore" → 147064. Null when the text holds no number. */
export function factNumber(f: FactVal | null | undefined): number | null {
  if (!f || "unavailable" in f) return null;
  if (typeof f.value === "number") return f.value;
  if (typeof f.value !== "string") return null;
  const m = f.value.replace(/,/g, "").match(/-?\d+(?:\.\d+)?/);
  return m ? Number(m[0]) : null;
}

// ------------------------------------------------------------------------------------------------ the compared fund, as the page reads it

/** A figure with the reason it is missing and, for facts, its date and source. */
export type Val<T = number> = { v: T | null; why: string | null; asOf?: string | null; source?: string | null; note?: string | null };
export type ScoreState = "ok" | "locked" | "loading" | "none";
export type Fund = {
  code: number; name: string; short: string; amc: string; plan: string; option: string; category: string;
  slot: number; color: string; shape: Shape;
  nav: number | null; navDate: string | null; retDate: string | null;
  ret: Record<"1m" | "6m" | "1y" | "3y" | "5y", Val & { from: string | null }>;
  vol1y: Val; vol3y: Val; dd: Val & { peak: string | null; trough: string | null; since: string | null };
  score: { state: ScoreState; v: number | null; label: string | null; why: string | null; parts: { k: string; name: string; v: number | null; word: string | null }[]; rank: number | null; rankOf: number | null };
  facts: "loading" | "error" | "ok";
  terReg: Val; terDir: Val; terOwn: Val & { plan: string }; exit: Val<string>; aum: Val;
  hold: { state: "loading" | "missing" | "ok"; why: string | null; asOf: string | null; source: string | null };
  ov: Val & { partner: string | null; band: Band | null; pairs: { name: string; pct: number }[] };
  uq: Val & { n: number | null };
  /** the 1-year growth of ₹100 series for the column head's sparkline */
  spark: number[] | null;
  /** task #751 B1 (Chinmay Jain's change spec: "category, ... NAV, ... manager, top holdings"): the fund page's own figures, read only */
  mgr: Val<string>; top: Val<string> & { list: { name: string; pct: number }[] };
};
/** Task #751 B1: how many of the largest holdings the "Top holdings" row lists. */
export const TOP_N = 5;

export const PARTS = [["performance", "Performance"], ["risk", "Risk"], ["cost", "Cost"], ["quality", "Quality"]] as const;
export const PART_MEANS: Record<string, string> = { performance: "Did better than similar funds", risk: "A calmer ride, smaller falls", cost: "Lower costs", quality: "Proven, large enough, soundly built" };

/** Why a scheme has no score, in words (never a zero). */
export function scoreWhy(s: (ScoreItem & { notOffered?: boolean }) | undefined | null): string {
  if (!s) return "No score is stored for this scheme.";
  if (s.notOffered) return "The score is not given for exchange-traded funds.";
  if (s.reason) return s.reason;
  if (s.status === "NOT SCORED" || s.status === "NOT RATED") return "Not scored: too little data against funds of the same category and plan.";
  return "No score is stored for this scheme yet.";
}

const FACTS_ERR = "The fund facts could not be loaded right now.";
function factVal(f: FactVal | null | undefined, state: Fund["facts"], what: string): Val {
  if (state === "loading") return { v: null, why: "Loading." };
  if (state === "error") return { v: null, why: FACTS_ERR };
  if (!f) return { v: null, why: `${what} is not published in the sources loaded for this scheme.` };
  if ("unavailable" in f) return { v: null, why: f.unavailable };
  const v = factNumber(f);
  return { v, why: v == null ? "The source gives no figure." : null, asOf: f.asOf ?? null, source: f.source ?? null, note: f.note ?? null };
}

export type Inputs = {
  funds: CompareFund[];
  /** the 1-year chart (growth of ₹100) for the sparklines; null while it loads */
  spark: { series: ({ code: number } & Points)[] } | null;
  scores: ScoreItem[] | null; scoresLoading: boolean; locked: boolean;
  facts: (FundFacts | undefined)[]; factsState: Fund["facts"][];
  portfolios: FundIn["portfolio"][]; portfolioErrors: (string | null)[];
};

/** The page's model of each compared fund (in the order of `funds`, which is the URL's order: slot i = colour i). Overlap is over these funds only. */
export function buildFunds(inp: Inputs, picked?: number[]): { funds: Fund[]; overlap: Overlap; at: (i: number) => number } {
  // overlap counts the picked funds only ("stocks no other picked fund holds"); a fund out of the table keeps its colour (slot) but no overlap figure
  const pick = inp.funds.map((_, i) => i).filter((i) => !picked || picked.includes(inp.funds[i].code));
  const overlap = computeOverlap(pick.map((i) => ({ code: inp.funds[i].code, name: inp.funds[i].name, portfolio: inp.portfolios[i], error: inp.portfolioErrors[i] })));
  const at = (i: number) => pick.indexOf(i);
  const byScore = new Map((inp.scores || []).map((s) => [s.code, s]));
  const shorts = inp.funds.map((f) => shortName(f.name));
  const funds = inp.funds.map((f, i): Fund => {
    const slot = SLOTS[i % SLOTS.length];
    const R = f.returns;
    // an IDCW option has no returns of its own (payouts lower the NAV) and is not ranked; its blank names the same plan's Growth option figure (task #281)
    const g = f.growthReturns, gk: Record<string, "r1y" | "r3y" | "r5y"> = { "1y": "r1y", "3y": "r3y", "5y": "r5y" };
    const gWhy = (p: string) => { const k = gk[p]; const v = k && g ? g[k] : null; return v != null && g ? ` ${GROWTH_RETURNS_LABEL}: ${sgn(v)} (${displayName(g.name)}).` : ""; };
    const ret = Object.fromEntries((["1m", "6m", "1y", "3y", "5y"] as const).map((p) => [p, { v: R[p]?.value ?? null, why: R[p]?.value == null ? (R[p]?.why || (f.optionClass !== "Growth" ? "Returns are worked out for Growth options only." : "No figure on file.")) + gWhy(p) : null, from: R[p]?.from ?? null }])) as Fund["ret"];
    const s = byScore.get(f.code) as (ScoreItem & { notOffered?: boolean }) | undefined;
    const sstate: ScoreState = inp.locked ? "locked" : inp.scoresLoading && !inp.scores ? "loading" : s?.final != null ? "ok" : "none";
    const swhy = sstate === "locked" ? "The Mutual Fund Score is part of the Gold plan." : sstate === "loading" ? "Loading the scores." : sstate === "none" ? scoreWhy(s) : null;
    const parts = PARTS.map(([k, name]) => ({ k, name, v: sstate === "ok" ? s?.pillarScores?.[k] ?? null : null, word: sstate === "ok" ? s?.pillars?.[k] ?? null : null }));
    const fs = inp.factsState[i] ?? "loading", fx = inp.facts[i]?.facts ?? {};
    const terReg = factVal(fx.terRegular, fs, "The Regular plan's expense ratio"), terDir = factVal(fx.terDirect, fs, "The Direct plan's expense ratio");
    const pw = planWord(f.plan, f.category);
    // the plan's own expense ratio: Direct for a Direct plan, Regular for a Regular plan, and for an ETF (no Direct or Regular plan) the one AMFI lists
    const own = pw === "Direct" ? terDir : pw === "Regular" ? terReg : terReg.v != null ? terReg : terDir.v != null ? terDir : terReg;
    const ex = fx.exitLoad;
    const exit: Val<string> = fs !== "ok" ? { v: null, why: fs === "error" ? FACTS_ERR : "Loading." }
      : !ex ? { v: null, why: "The exit load is not published in the sources loaded for this scheme." }
      : "unavailable" in ex ? { v: null, why: ex.unavailable }
      : { v: typeof ex.value === "string" ? ex.value : Array.isArray(ex.value) ? ex.value.join(", ") : ex.value == null ? null : String(ex.value), why: null, asOf: ex.asOf ?? null, source: ex.source ?? null };
    const oi = at(i), fe = oi >= 0 ? overlap.funds[oi] : { state: "loading" as const, why: null, asOf: null, source: null };
    const hold: Fund["hold"] = { state: fe.state, why: fe.why, asOf: fe.asOf, source: fe.source };
    const pairs = oi < 0 ? [] : overlap.pairs.filter((p) => p.a === oi || p.b === oi).map((p) => ({ name: shorts[pick[p.a === oi ? p.b : p.a]], pct: p.pct })).sort((a, b) => b.pct - a.pct);
    const others = oi < 0 ? [] : overlap.known.filter((k) => k !== oi);
    const noPair = fe.state === "loading" ? "Loading the holdings." : fe.state === "missing" ? `Holdings not loaded: ${fe.why ?? "no portfolio on file."}`
      : !others.length ? "No other compared scheme has holdings loaded, so there is nothing to match against." : null;
    const ov = pairs.length ? { v: pairs[0].pct, why: null, partner: pairs[0].name, band: overlapBand(pairs[0].pct), pairs } : { v: null, why: noPair, partner: null, band: null, pairs: [] };
    const pf = oi < 0 ? undefined : overlap.perFund.find((u) => u.index === oi);
    const uq = pf && others.length ? { v: pf.pct, why: null, n: pf.count } : { v: null, why: noPair, n: null };
    const sp = inp.spark?.series.find((x) => x.code === f.code);
    // task #751 B1: the manager as the fund page's 09 Facts shows it (or its reason), and the largest holdings of the same disclosure the overlap reads
    const mg = fx.managers;
    const mgr: Val<string> = fs !== "ok" ? { v: null, why: fs === "error" ? FACTS_ERR : "Loading." }
      : !mg ? { v: null, why: "The fund manager is not published in the sources loaded for this scheme." }
      : "unavailable" in mg ? { v: null, why: mg.unavailable }
      : { v: Array.isArray(mg.value) ? mg.value.join(", ") : mg.value == null ? null : String(mg.value), why: mg.value == null || (Array.isArray(mg.value) && !mg.value.length) ? "The source names no manager." : null, asOf: mg.asOf ?? null, source: mg.source ?? null };
    const pf0 = inp.portfolios[i];
    const list = isPortfolio(pf0) ? [...pf0.holdings].filter((h) => h.pct != null).sort((a, b) => b.pct! - a.pct!).slice(0, TOP_N).map((h) => ({ name: h.name, pct: h.pct! })) : [];
    const top: Fund["top"] = pf0 === undefined ? { v: null, why: "Loading the holdings.", list }
      : !isPortfolio(pf0) ? { v: null, why: (pf0 && "unavailable" in pf0 ? pf0.unavailable : null) || "No portfolio is published for this scheme in the sources loaded.", list }
      : !list.length ? { v: null, why: "The disclosure lists no holding with a weight.", list }
      : { v: list.map((h) => `${h.name} ${pctPlain(h.pct)}`).join(", "), why: null, asOf: pf0.asOf, source: pf0.source, list };
    return {
      code: f.code, name: displayName(f.name), short: shorts[i], amc: amcShort(f.amc), plan: pw, option: f.option, category: f.category,
      slot: i, color: slot.color, shape: slot.shape, nav: f.nav, navDate: f.navDate, retDate: f.retDate ?? f.navDate,
      ret, vol1y: { v: f.risk.vol1y.value, why: f.risk.vol1y.value == null ? f.risk.vol1y.why || "No figure on file." : null },
      vol3y: { v: f.risk.vol3y.value, why: f.risk.vol3y.value == null ? f.risk.vol3y.why || "No figure on file." : null },
      dd: { v: f.risk.maxDrawdown.value, why: f.risk.maxDrawdown.value == null ? f.risk.maxDrawdown.why || "No figure on file." : null, peak: f.risk.maxDrawdown.peak, trough: f.risk.maxDrawdown.trough, since: f.risk.maxDrawdown.since },
      score: { state: sstate, v: sstate === "ok" ? s!.final : null, label: sstate === "ok" ? s!.label : null, why: swhy, parts, rank: sstate === "ok" ? s!.rank ?? null : null, rankOf: sstate === "ok" ? s!.rankOf ?? null : null },
      facts: fs, terReg, terDir, terOwn: { ...own, plan: pw }, exit, aum: factVal(fx.aum, fs, "Fund size"), hold, ov, uq,
      spark: sp && sp.v.length > 1 ? sp.v : null, mgr, top,
    };
  });
  return { funds, overlap, at };
}

// ------------------------------------------------------------------------------------------------ the measures (the pack's GROUPS), each with a direction

export type Dir = "hi" | "lo" | "abslo" | null;
export type Viz = "ret" | "risk" | "dd" | "score" | "part" | "cost" | "hold" | "about";
export type Row = {
  k: string; g: GroupKey; l: string; rd?: string; dir: Dir; dp: number; unit: "%" | "" | "₹" | "rank";
  get: (f: Fund) => Val<number | string>; fmt: (v: number | string, f?: Fund) => string; viz: Viz; bar?: boolean; signed?: boolean; info?: string; part?: number;
};
export type GroupKey = "returns" | "risk" | "score" | "cost" | "hold" | "about";
export type Group = { k: GroupKey; t: string; tab: string; sub: string; rows: Row[] };

const num = (v: number | string) => (typeof v === "number" ? v : Number(v));
const RET = (k: "1m" | "6m" | "1y" | "3y" | "5y", l: string, rd: string, info?: string): Row =>
  ({ k, g: "returns", l, rd, dir: "hi", dp: 2, unit: "%", get: (f) => f.ret[k], fmt: (v) => sgn(num(v)), viz: "ret", bar: true, signed: true, info });
const partRow = (pi: number): Row => ({
  k: "p" + pi, g: "score", l: PARTS[pi][1], rd: `${PARTS[pi][1]} part score`, dir: "hi", dp: 1, unit: "", part: pi, info: pi === 0 ? "parts" : undefined,
  get: (f) => (f.score.state === "ok" ? (f.score.parts[pi].v != null ? { v: f.score.parts[pi].v, why: null } : { v: null, why: "This part has no figure in the stored score." }) : { v: null, why: f.score.why }),
  fmt: (v) => nf(num(v), 1), viz: "part", bar: true,
});
const ownTer = (f: Fund) => f.terOwn;
export const GROUPS: Group[] = [
  { k: "returns", t: "Returns", tab: "Returns", sub: "How much your money grew", rows: [
    RET("1m", "1 month", "1-month return"), RET("6m", "6 months", "6-month return"), RET("1y", "1 year", "1-year return", "ret"),
    RET("3y", "3 years, a year", "3-year return"), RET("5y", "5 years, a year", "5-year return")] },
  { k: "risk", t: "Risk", tab: "Risk", sub: "How bumpy the ride was", rows: [
    { k: "vol1y", g: "risk", l: "Volatility, 1 year", rd: "volatility over 1 year", dir: "lo", dp: 2, unit: "%", get: (f) => f.vol1y, fmt: (v) => pctPlain(num(v)), viz: "risk", bar: true, info: "vol" },
    { k: "vol3y", g: "risk", l: "Volatility, 3 years", rd: "volatility over 3 years", dir: "lo", dp: 2, unit: "%", get: (f) => f.vol3y, fmt: (v) => pctPlain(num(v)), viz: "risk", bar: true },
    { k: "rpr", g: "risk", l: "Return per 1% of swing", rd: "return per 1% of swing", dir: "hi", dp: 2, unit: "", info: "rpr", viz: "risk", bar: true, fmt: (v) => (num(v) < 0 ? MINUS : "") + nf(Math.abs(num(v)), 2),
      get: (f) => (f.ret["3y"].v != null && f.vol3y.v ? { v: f.ret["3y"].v / f.vol3y.v, why: null } : { v: null, why: f.ret["3y"].v == null ? `No 3-year return: ${f.ret["3y"].why}` : `No 3-year volatility: ${f.vol3y.why}` }) },
    { k: "dd", g: "risk", l: "Largest fall", dir: "abslo", dp: 2, unit: "%", get: (f) => f.dd, fmt: (v) => sgn(num(v)), viz: "dd", bar: true, signed: true, info: "dd" }] },
  { k: "score", t: "Mutual Fund Score", tab: "Score", sub: "FinLit’s 0 to 100 health check", rows: [
    { k: "score", g: "score", l: "Score", rd: "score", dir: "hi", dp: 1, unit: "", info: "score", viz: "score", bar: true, get: (f) => ({ v: f.score.v, why: f.score.why }), fmt: (v) => nf(num(v), 1) },
    partRow(0), partRow(1), partRow(2), partRow(3),
    { k: "rank", g: "score", l: "Rank in its group", dir: "lo", dp: 0, unit: "rank", viz: "score",
      get: (f) => (f.score.state !== "ok" ? { v: null, why: f.score.why } : f.score.rank != null ? { v: f.score.rank, why: null } : { v: null, why: "No rank is stored with this score." }),
      fmt: (v, f) => `${ordinal(num(v))}${f?.score.rankOf ? ` of ${f.score.rankOf}` : ""}` }] },
  { k: "cost", t: "Cost and size", tab: "Cost", sub: "What you pay to stay invested", rows: [
    { k: "ter", g: "cost", l: "Expense ratio, Regular", rd: "Regular expense ratio", dir: "lo", dp: 2, unit: "%", info: "cost", get: (f) => f.terReg, fmt: (v) => pctPlain(num(v)), viz: "cost", bar: true },
    { k: "terD", g: "cost", l: "Expense ratio, Direct", rd: "Direct expense ratio", dir: "lo", dp: 2, unit: "%", get: (f) => f.terDir, fmt: (v) => pctPlain(num(v)), viz: "cost", bar: true },
    { k: "rs", g: "cost", l: "Yearly cost on ₹1 lakh", rd: "yearly cost on ₹1 lakh", dir: "lo", dp: 0, unit: "₹", info: "rs", viz: "cost", bar: true, fmt: (v) => inr(num(v)),
      get: (f) => { const t = ownTer(f); return t.v != null ? { v: t.v * 1000, why: null, asOf: t.asOf, source: t.source } : { v: null, why: t.why }; } },
    { k: "exit", g: "cost", l: "Exit load", dir: null, dp: 0, unit: "", get: (f) => f.exit, fmt: (v) => String(v), viz: "cost" },
    { k: "aum", g: "cost", l: "Fund size", rd: "fund size", dir: null, dp: 0, unit: "₹", info: "aum", get: (f) => f.aum, fmt: (v) => `₹${nf(num(v), 0)} Cr`, viz: "cost", bar: true }] },
  { k: "hold", t: "Holdings", tab: "Holdings", sub: "What the funds own", rows: [
    { k: "hdate", g: "hold", l: "Holdings disclosed", dir: null, dp: 0, unit: "", info: "overlap", viz: "hold",
      get: (f) => (f.hold.state === "ok" ? { v: f.hold.asOf ? dateIN(f.hold.asOf) : "Date not stated", why: null, source: f.hold.source } : { v: null, why: f.hold.state === "loading" ? "Loading." : `Not loaded yet: ${f.hold.why ?? "no portfolio on file."}` }), fmt: (v) => String(v) },
    { k: "ov", g: "hold", l: "Overlap with the others", dir: null, dp: 1, unit: "%", viz: "hold", get: (f) => f.ov, fmt: (v, f) => `${nf(num(v), 1)}%${f?.ov.band ? `, ${f.ov.band.toLowerCase()}` : ""}` },
    { k: "uq", g: "hold", l: "In stocks only it holds", dir: null, dp: 2, unit: "%", info: "unique", viz: "hold", bar: true, get: (f) => f.uq, fmt: (v) => pctPlain(num(v)) },
    // task #751 B1: the largest holdings, by weight, from the same monthly disclosure
    { k: "top", g: "hold", l: `Top ${TOP_N} holdings`, dir: null, dp: 0, unit: "", viz: "hold", get: (f) => f.top, fmt: (v) => String(v) }] },
  // task #751 B1 (the change spec's rows the pack's table did not have): what the scheme is, its latest NAV and who manages it, as on its own page.
  // Facts only: no direction, so they are never ranked or counted in "Leads on".
  { k: "about", t: "Fund details", tab: "Details", sub: "Category, NAV and manager", rows: [
    { k: "cat", g: "about", l: "Category", dir: null, dp: 0, unit: "", viz: "about", get: (f) => ({ v: f.category ? categoryShort(f.category) : null, why: f.category ? null : "AMFI gives no category for this scheme.", note: f.category || null }), fmt: (v) => String(v) },
    { k: "nav", g: "about", l: "NAV", dir: null, dp: 4, unit: "₹", viz: "about", get: (f) => ({ v: f.nav, why: f.nav == null ? "AMFI has no NAV on file for this scheme." : null, asOf: f.navDate }), fmt: (v) => navText(num(v)) },
    { k: "mgr", g: "about", l: "Fund manager", dir: null, dp: 0, unit: "", viz: "about", get: (f) => f.mgr, fmt: (v) => String(v) }] },
];
export const ROWS: Row[] = GROUPS.flatMap((g) => g.rows);
export const rowOf = (k: string) => ROWS.find((r) => r.k === k) ?? ROWS[2];
export const groupOf = (k: GroupKey) => GROUPS.find((g) => g.k === k)!;
export const ordinal = (n: number) => { const t = n % 100, u = n % 10; return `${n}${t >= 11 && t <= 13 ? "th" : u === 1 ? "st" : u === 2 ? "nd" : u === 3 ? "rd" : "th"}`; };

/** A number the row ranks on (rounded to the decimals it is shown with, so two figures that read the same tie), or null. */
export function numOf(r: Row, f: Fund): number | null {
  const v = r.get(f).v;
  return typeof v === "number" && Number.isFinite(v) ? round(v, r.dp) : null;
}
export const better = (dir: Dir, a: number, b: number) => (dir === "hi" ? a > b : dir === "lo" ? a < b : dir === "abslo" ? Math.abs(a) < Math.abs(b) : false);
/** Rank of `f` in the row among `among` (only funds with a figure count); ties share a rank. Null when the row has no direction or f has no figure. */
export function rankIn(r: Row, among: Fund[], f: Fund): number | null {
  const v = numOf(r, f);
  if (!r.dir || v == null) return null;
  return 1 + among.filter((x) => { const w = numOf(r, x); return w != null && better(r.dir, w, v); }).length;
}
/** "Leads on": per fund, the rows (with a direction) it ranks 1 on, out of the rows where every counted fund has a figure. */
export function leads(among: Fund[], rows: Row[] = ROWS): { c: Record<number, number>; n: number } {
  const c: Record<number, number> = Object.fromEntries(among.map((f) => [f.code, 0]));
  let n = 0;
  for (const r of rows) {
    if (!r.dir || among.length < 2 || among.some((f) => numOf(r, f) == null)) continue;
    n++;
    for (const f of among) if (rankIn(r, among, f) === 1) c[f.code]++;
  }
  return { c, n };
}
/** Who counts for ranks: every picked fund, or only the ticked ones when two or more are ticked in "Compare against". */
export const counted = (picked: Fund[], hl: number[]) => (hl.length > 1 ? picked.filter((f) => hl.includes(f.code)) : picked);

/** One ticked fund: the difference of `f` from the base on a row, and whether it is better by the row's direction. */
export function diffFrom(r: Row, f: Fund, base: Fund): { d: number; text: string; tone: "g" | "w" | "same" } | null {
  const v = numOf(r, f), b = numOf(r, base);
  if (!r.dir || v == null || b == null) return null;
  const d = round(v - b, r.dp);
  if (d === 0) return { d, text: "same", tone: "same" };
  const unit = r.unit === "%" ? " pts" : r.unit === "₹" ? "" : "";
  const body = r.unit === "₹" ? inr(Math.abs(d)) : r.unit === "rank" ? String(Math.abs(d)) : nf(Math.abs(d), r.dp);
  return { d, text: `${d > 0 ? "+" : MINUS}${body}${unit}`, tone: better(r.dir, v, b) ? "g" : "w" };
}

/** The one-line plain reading above a chart: who has the highest and the lowest figure (or the smallest and largest fall). */
export function reading(r: Row, picked: Fund[]): { top: Fund; bot: Fund; a: string; z: string; text: string } | null {
  const have = picked.filter((f) => numOf(r, f) != null);
  if (have.length < 2) return null;
  const dir: Dir = r.dir ?? (r.k === "aum" || r.k === "uq" || r.k === "ov" ? "hi" : null);
  if (!dir) return null;
  const sorted = [...have].sort((a, b) => (better(dir, numOf(r, a)!, numOf(r, b)!) ? -1 : better(dir, numOf(r, b)!, numOf(r, a)!) ? 1 : a.slot - b.slot));
  const top = sorted[0], bot = sorted[sorted.length - 1];
  if (numOf(r, top) === numOf(r, bot)) return null;
  const a = r.fmt(r.get(top).v as number, top), z = r.fmt(r.get(bot).v as number, bot);
  let text: string;
  if (dir === "abslo") text = `${top.short} fell the least (${a}); ${bot.short} fell the most (${z}).`;
  else if (r.k === "rank") text = `${top.short} ranks highest in its group (${a}); ${bot.short} lowest (${z}). Each rank is within the scheme's own category and plan.`;
  else if (r.k === "aum") text = `${top.short} is the largest (${a}); ${bot.short} the smallest (${z}).`;
  else if (r.k === "ov") text = `${top.short} overlaps most with another compared scheme (${a}); ${bot.short} least (${z}).`;
  else if (r.k === "uq") text = `${top.short} has the most in stocks no other compared scheme holds (${a}); ${bot.short} the least (${z}).`;
  else { const w = dir === "hi" ? ["highest", "lowest"] : ["lowest", "highest"]; text = `${top.short} has the ${w[0]} ${r.rd || r.l.toLowerCase()} (${a}); ${bot.short} the ${w[1]} (${z}).`; }
  return { top, bot, a, z, text };
}

// ------------------------------------------------------------------------------------------------ the quick take (five plain-word cards)

export type Quick = { key: string; icon: string; title: string; row: string; leaders: Fund[]; text: string; order: { f: Fund; text: string }[]; missing: { f: Fund; why: string }[]; locked?: boolean };
export function quickTake(picked: Fund[]): Quick[] {
  const card = (key: string, icon: string, title: string, row: string, get: (f: Fund) => Val, low: boolean, fmt: (v: number) => string, cmpDp = 2): Quick => {
    const have = picked.filter((f) => get(f).v != null), missing = picked.filter((f) => get(f).v == null).map((f) => ({ f, why: get(f).why || "No figure on file." }));
    const key2 = (f: Fund) => round(get(f).v as number, cmpDp);
    const order = [...have].sort((a, b) => (low ? key2(a) - key2(b) : key2(b) - key2(a)) || a.slot - b.slot);
    const leaders = order.filter((f) => order.length && key2(f) === key2(order[0]));
    return { key, icon, title, row, leaders, text: leaders.length ? fmt(get(leaders[0]).v as number) : "—", order: order.map((f) => ({ f, text: fmt(get(f).v as number) })), missing };
  };
  const out = [
    card("grew", "up", "Grew the most in a year", "1y", (f) => f.ret["1y"], false, (v) => sgn(v)),
    card("smooth", "wave", "Smoothest ride", "vol3y", (f) => f.vol3y, true, (v) => `${nf(v, 2)}% swing a year (3 years)`),
    card("fell", "shield", "Fell the least in a crash", "dd", (f) => ({ ...f.dd, v: f.dd.v == null ? null : Math.abs(f.dd.v) }), true, (v) => `${MINUS}${nf(v, 2)}%`),
    card("cheap", "coin", "Cheapest to hold", "rs", (f) => f.terOwn, true, (v) => `${inr(v * 1000)} a year on ₹1 lakh`),
    card("score", "star", "Highest health score", "score", (f) => ({ v: f.score.v, why: f.score.why }), false, (v) => `${nf(v, 1)} of 100`, 1),
  ];
  if (picked.some((f) => f.score.state === "locked")) out[4] = { ...out[4], locked: true, leaders: [], text: "Gold plan", order: [], missing: [] };
  return out;
}

// ------------------------------------------------------------------------------------------------ growth of ₹100, with the zoom window

export const RANGES = ["6M", "1Y", "3Y", "5Y"] as const;
export type GRange = (typeof RANGES)[number];
export const RANGE_NAME: Record<GRange, string> = { "6M": "6 months", "1Y": "1 year", "3Y": "3 years", "5Y": "5 years" };
export const dayNum = (iso: string) => Date.UTC(+iso.slice(0, 4), +iso.slice(5, 7) - 1, +iso.slice(8, 10)) / 86_400_000;
export const dayIso = (d: number) => new Date(d * 86_400_000).toISOString().slice(0, 10);
export type GSeries = { code: number; t: number[]; v: number[] };
export const toSeries = (s: { code: number; t: string[]; v: number[] }): GSeries => ({ code: s.code, t: s.t.map(dayNum), v: s.v });
/** Index of the last point on or before day d (or the first point). */
export function atOrBefore(t: number[], d: number): number {
  let lo = 0, hi = t.length - 1;
  if (d <= t[0]) return 0;
  if (d >= t[hi]) return hi;
  while (hi - lo > 1) { const m = (lo + hi) >> 1; if (t[m] <= d) lo = m; else hi = m; }
  return lo;
}
/** Index of the first point on or after day d. */
export function atOrAfter(t: number[], d: number): number { const i = atOrBefore(t, d); return t[i] >= d ? i : Math.min(t.length - 1, i + 1); }
/** The window [a, b] in days: whole range when not zoomed. */
export type Win = { a: number; b: number };
export function fullWindow(series: GSeries[]): Win | null {
  const ts = series.filter((s) => s.t.length > 1);
  if (!ts.length) return null;
  return { a: Math.min(...ts.map((s) => s.t[0])), b: Math.max(...ts.map((s) => s.t[s.t.length - 1])) };
}
/** One series inside the window, rebased to ₹100 at the window's first point when zoomed (DATA_SPEC: value(end) ÷ value(start of window) × 100). */
export function windowed(s: GSeries, w: Win, rebase: boolean): { t: number[]; v: number[] } {
  const i = atOrAfter(s.t, w.a), j = atOrBefore(s.t, w.b);
  if (j < i) return { t: [], v: [] };
  const base = s.v[i];
  return { t: s.t.slice(i, j + 1), v: s.v.slice(i, j + 1).map((x) => (rebase ? (x / base) * 100 : x)) };
}
/** What ₹100 at the window's start became at its end, per series. */
export function worth(s: GSeries, w: Win): number | null {
  const x = windowed(s, w, true);
  return x.v.length ? x.v[x.v.length - 1] : null;
}
/** Zoom in or out around a centre day: half or double the window, never under about an eighth of the range (at least 6 points' worth of days). */
export function zoom(full: Win, cur: Win, how: "in" | "out" | "reset", centre?: number): Win {
  if (how === "reset") return full;
  const span = cur.b - cur.a, fullSpan = full.b - full.a, minSpan = Math.max(8, Math.round(fullSpan / 8));
  const ns = how === "in" ? Math.max(minSpan, Math.round(span / 2)) : Math.min(fullSpan, span * 2);
  if (ns >= fullSpan) return full;
  const c = centre ?? (cur.a + cur.b) / 2;
  let a = Math.round(c - ns / 2);
  a = Math.max(full.a, Math.min(full.b - ns, a));
  return { a, b: a + ns };
}
export const isZoomed = (full: Win, w: Win) => w.a > full.a || w.b < full.b;
export function periodLabel(range: GRange, full: Win, w: Win): string {
  const d = (x: number) => dateIN(dayIso(x));
  return isZoomed(full, w) ? `Zoomed in: ${d(w.a)} to ${d(w.b)}` : `${RANGE_NAME[range]}: ${d(w.a)} to ${d(w.b)}`;
}

// ------------------------------------------------------------------------------------------------ words the page never writes

/** Advice words (describe, never advise). "Leads" describes past figures; the page never says best, buy, sell, hold or switch. */
export const ADVICE_WORDS = /\b(buy|sell|hold on|hold it|keep holding|switch to|target|best|winner|wins|top pick|recommended|recommend|should invest|you should|go for|multibagger|accumulate)\b/i;
