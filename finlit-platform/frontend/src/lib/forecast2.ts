// Forecasting v2, part 4: "Statistical models (tested)" on /outlook/:symbol. The response types of GET /api/forecast/{symbol}
// (docs/forecast/API.md, the contract), the hook, and the pure parts the chart and tables use: the series with its range, the band runs,
// the accuracy sentences, the table rows and the CSV. lib/forecast.ts is a different thing (the company report's forecast card).
// Describes past tests and estimates only; never advice.
import { useQuery } from "@tanstack/react-query";
import { apiGet, type ApiError } from "./api";
import { MINUS, nf } from "./format";
import { csvRow } from "./graphData";
import { fmtCr, niceTicks } from "./outlookChart";
import { KIND_LABEL, type Kind } from "./outlook";

export type Freq = "annual" | "quarterly";
export type Statement = "consolidated" | "standalone";
export type FcHistory = { period: string; value: number | null };
export type FcWindow = { from: string; to: string };
/** One estimate. No range (lo/hi null) always carries `rangeReason`; a range not yet checked on later results carries it too. */
export type FcPoint = {
  period: string; h: number; value: number | null; lo: number | null; hi: number | null; percentiles: number[] | null;
  rangeMethod: "scaled" | "pooled" | null; rangeChecked: boolean; rangeReason: string | null;
  /** task #961, fix 11: the range's top is more than three times its bottom (shown, and called very wide) */
  rangeWide?: boolean;
};
/** Task #961, fix 11: this company's own past error. Each past period estimated from the ones before it only, one period ahead; `avgMissPct` is the
 *  average of the misses in `rows`, `text` says it in one sentence. */
export type FcPastError = { periods: number; from: string; to: string; avgMissPct: number; text: string; rows: { period: string; estimate: number; reported: number; missPct: number }[] };
/** Measured accuracy of one horizon, from the row the range used (`reason` explains each null). */
export type FcAccuracy = {
  h: number; n: number | null; companies: number | null; sizeUsed: string | null; method: "scaled" | "pooled" | null; window: FcWindow | null;
  scaledFrom: number | null; mdape: number | null; coverage: number | null; beatsNaivePct: number | null; rangeChecked: boolean; reason: string | null;
};
export type FcSpread = { used: number | null; own: number | null; floor: number | null; typical: number | null; basis: "own" | "floor" | "typical"; text: string };
/** Task #722: one tested yearly method's own estimate for 1..5 years ahead (`values` null with `reason` when it cannot run); `inEstimate` marks the
 *  methods the shown estimate is made of. */
export type FcMethod = { key: string; label: string; values: (number | null)[] | null; reason: string | null; inEstimate: boolean };
/** Task #722: this company's own check, one latest reported year estimated one year ahead from the years before it. */
export type FcCheck = { period: string; estimate: number | null; reported: number | null; missPct: number | null; reason: string | null };
export type FcSeries = {
  available: boolean; reason: string | null;
  methods?: FcMethod[]; check?: FcCheck[];
  model?: string | null; modelLabel?: string | null; method?: string | null; basis?: string | null; unit?: string;
  history?: FcHistory[]; points?: FcPoint[]; rangeLevel?: number | null;
  rangeWindow?: (FcWindow & { text: string }) | null; spread?: FcSpread | null;
  accuracy?: FcAccuracy[]; note?: string | null;
  /** Known issue "cz" (15 Dec 2026): yearly net profit only, why its estimate holds the latest year flat (revenue x margin could not be used); null otherwise. */
  heldFlat?: string | null;
  /** Task #961, fix 11: the past error that goes with the estimate, how wide the last year's range is ((high - low) / middle), and the figure this one is
   *  worked out from (net profit from revenue, EPS from net profit), so it has no growth rate of its own. */
  pastError?: FcPastError | null; rangeWidth?: number | null; follows?: "revenue" | "profit" | null;
};
export type Forecast2 = {
  symbol: string; name: string | null; statement: Statement; isLender: boolean; sizeBucket: string | null; sizeNote?: string | null;
  asOf: { yearly: string | null; quarterly: string | null };
  calibratedAt: string | null;
  kinds: Record<Kind, Record<Freq, FcSeries>>;
  /** Task #722: diluted EPS by year (reported, and the profit estimate divided by the latest diluted share count); no quarterly EPS. */
  eps?: { annual: FcEpsSeries; quarterly: FcSeries };
  /** Task #722: the month the company's financial year ends in (3 = March); null when not stored. */
  fyEndMonth?: number | null;
  disclaimer: string;
  /** Task #961, fix 11: the line shown with every estimate. */
  estimateLine?: string;
};
export type FcEpsHistory = FcHistory & { shares: number | null; netProfit: number | null };
export type FcEpsSeries = Omit<FcSeries, "history"> & {
  history?: FcEpsHistory[]; shares?: { period: string; value: number } | null;
  latest?: { period: string; reportedEps: number | null; shares: number | null; netProfit: number | null; profitPerShare: number | null } | null;
};

export const FREQS: { key: Freq; label: string }[] = [{ key: "annual", label: "Yearly" }, { key: "quarterly", label: "Quarterly" }];
/** Quarterly: the last 12 reported quarters are drawn (API.md, Page). */
export const QUARTERS_SHOWN = 12;
/** Dotted estimate line: short dashes with round ends read as dots (the owner's rule: continuous for reported, dotted for estimates). */
export const DOT_DASH = "2 5";
export const NO_RANGE_YET = "The range appears after tonight's accuracy test has run.";

/** The tested estimates of one company, both kinds and both frequencies, in one answer. Gold only, like useOutlook. `statement` null: the
 *  company's default statement, the same one /api/outlook uses when the page sends none. */
export function useForecast(symbol: string | undefined, statement: Statement | null | undefined, enabled: boolean) {
  return useQuery<Forecast2, ApiError>({
    queryKey: ["forecast2", symbol, statement ?? "default"],
    queryFn: () => apiGet<Forecast2>(`/api/forecast/${encodeURIComponent(symbol as string)}${statement ? `?statement=${statement}` : ""}`),
    enabled: enabled && !!symbol, retry: false, staleTime: 300_000,
  });
}

// ---------------------------------------------------------------------------------------------------------- series
export type StPoint = { period: string; value: number | null; status: "actual" | "estimate"; lo: number | null; hi: number | null; checked: boolean; h: number | null;
  scaled: boolean; reason: string | null };
export type StSeries = { points: StPoint[]; lastActual: number; firstEstimate: number; freq: Freq };

/** Reported periods (oldest first; the last 12 for quarterly) then the estimates. The estimate continues only from a reported latest period.
 *  `maxH` keeps the first estimates only (the page's forecast period for yearly figures). */
export function stSeries(s: FcSeries | null | undefined, freq: Freq, maxH?: number): StSeries {
  const hist = (s?.history ?? []).slice(freq === "quarterly" ? -QUARTERS_SHOWN : 0);
  const points: StPoint[] = hist.map((h) => ({ period: h.period, value: h.value, status: "actual", lo: null, hi: null, checked: true, h: null, scaled: false, reason: null }));
  let lastActual = -1;
  points.forEach((p, i) => { if (p.value != null) lastActual = i; });
  const est = s?.available && lastActual >= 0 && lastActual === points.length - 1 ? (s.points ?? []).slice(0, maxH ?? undefined) : [];
  est.forEach((p, k) => {
    const ok = p.lo != null && p.hi != null && Number.isFinite(p.lo) && Number.isFinite(p.hi);
    points.push({ period: p.period, value: p.value, status: "estimate", lo: ok ? p.lo : null, hi: ok ? p.hi : null, checked: ok ? p.rangeChecked !== false : true, h: p.h ?? k + 1,
      scaled: ok && p.rangeMethod === "scaled", reason: p.rangeReason ?? null });
  });
  return { points, lastActual, firstEstimate: est.length ? points.length - est.length : -1, freq };
}

/** The band in runs of the same kind (checked or not yet checked), each as the indices it spans. A run that starts at the first estimate starts at the
 *  latest reported period (a zero-width start), so the band opens out of the solid line. Points without lo/hi break the band. */
export function bandRuns(s: StSeries): { idx: number[]; checked: boolean }[] {
  const has = (i: number) => (i === s.lastActual && s.firstEstimate === i + 1) || (s.points[i]?.status === "estimate" && s.points[i].lo != null && s.points[i].hi != null);
  const runs: { idx: number[]; checked: boolean }[] = [];
  for (let i = Math.max(0, s.lastActual); i < s.points.length - 1; i++) {
    if (!has(i) || !has(i + 1)) continue;
    const checked = s.points[i + 1].checked, r = runs[runs.length - 1];
    if (r && r.checked === checked && r.idx[r.idx.length - 1] === i) r.idx.push(i + 1); else runs.push({ idx: [i, i + 1], checked });
  }
  return runs;
}
/** Axis top: at most this many times the largest reported or estimated value (the band never sets the axis; it is clipped at the plot edge). */
export const AXIS_HEADROOM = 1.35;
/** The y-axis from the reported figures and the estimates only (chartDomain's rule: from zero, or from a rounded floor when every value is far above
 *  zero), with more, finer ticks when the rounded top would go past AXIS_HEADROOM x the largest value. */
export function stDomain(values: number[]): { min: number; max: number; step: number; ticks: number[] } {
  if (!values.length) return niceTicks(0, 1);
  const lo = Math.min(...values), hi = Math.max(...values);
  const at = (t: number) => (lo < 0 ? niceTicks(lo, Math.max(hi, 0), t) : hi > 0 && lo >= 0.6 * hi ? niceTicks(lo - (hi - lo) * 0.5, hi + (hi - lo) * 0.1 || hi * 0.05, t) : niceTicks(0, hi, t));
  let d = at(5);
  for (let t = 6; hi > 0 && d.max > AXIS_HEADROOM * hi && t <= 9; t++) d = at(t);
  return d;
}
/** Estimates whose range goes past the axis (above its top or below its bottom): their band is clipped at the plot edge, with a marker and a note. */
export const clippedPeriods = (s: StSeries, dom: { min: number; max: number }) =>
  s.points.filter((p) => p.status === "estimate" && p.lo != null && p.hi != null && (p.hi > dom.max || p.lo < dom.min)).map((p) => p.period);

/** lo / hi of a point for the band: the reported value at the joint. */
export const bandLo = (p: StPoint) => (p.status === "actual" ? (p.value as number) : (p.lo as number));
export const bandHi = (p: StPoint) => (p.status === "actual" ? (p.value as number) : (p.hi as number));

export const stepWord = (f: Freq) => (f === "annual" ? "year" : "quarter");
/** Change against the period before (the quarter before for quarterly figures). */
export function stChange(points: StPoint[], i: number): { abs: number; pct: number | null } | null {
  const a = points[i]?.value, b = points[i - 1]?.value;
  if (a == null || b == null) return null;
  return { abs: a - b, pct: b > 0 ? (a / b - 1) * 100 : null };
}
const fmtCh = (c: { abs: number; pct: number | null }) => `${c.abs >= 0 ? "up" : "down"} ${fmtCr(Math.abs(c.abs))}${c.pct == null ? "" : ` (${c.pct >= 0 ? "+" : MINUS}${nf(Math.abs(c.pct), 1)}%)`}`;
export const rangeText = (p: StPoint) => (p.lo == null || p.hi == null ? null : `${fmtCr(p.lo)} to ${fmtCr(p.hi)}`);

export function stTooltip(s: StSeries, i: number): string {
  const p = s.points[i];
  if (!p) return "";
  if (p.value == null) return `${p.period}: not reported.`;
  const ch = stChange(s.points, i), r = rangeText(p);
  const why = p.status === "estimate" && !r && p.reason ? `; no range: ${p.reason}` : "";
  return `${p.period}, ${p.status === "actual" ? "reported" : "estimate"} ${fmtCr(p.value)}${ch ? `, ${fmtCh(ch)} on the ${stepWord(s.freq)} before` : ""}${r ? `; range ${r}${p.checked ? "" : " (not yet checked on later results)"}` : why}`;
}

export function stSummary(kind: Kind, s: StSeries, label: string): string {
  const name = KIND_LABEL[kind], act = s.points.filter((p) => p.status === "actual" && p.value != null), est = s.points.filter((p) => p.status === "estimate");
  if (!act.length) return `${name}: no reported figures are stored for this company.`;
  const l = act[act.length - 1];
  let t = `${name}: reported ${fmtCr(l.value)} in ${l.period}; ${act.length} reported ${stepWord(s.freq)}s from ${act[0].period}.`;
  if (est.length) t += ` Estimate (${label}): ${est.map((p) => `${fmtCr(p.value)} for ${p.period}${rangeText(p) ? ` (range ${rangeText(p)})` : ""}`).join(", ")}. From the company's own reported history, not a prediction.`;
  else t += " No estimate is shown.";
  return t;
}

/** Rows of the chart's own table: period, type, value, range, range checked. */
export function stTableRows(s: StSeries): string[][] {
  return s.points.map((p) => [p.period, p.value == null ? "Not reported" : p.status === "actual" ? "Reported" : "Estimate", fmtCr(p.value), p.status === "actual" ? "—" : rangeText(p) ?? `No range${p.reason ? `: ${p.reason}` : ""}`,
    p.status === "actual" || p.lo == null ? "—" : p.checked ? "Yes" : "Not yet"]);
}

export function stCsv(kind: Kind, symbol: string, s: StSeries, label: string): string {
  const rows: (string | number | null)[][] = [
    [`${KIND_LABEL[kind]} of ${symbol}, Rs crore, ${s.freq === "annual" ? "yearly" : "quarterly"}. Reported periods are from the company's results; estimates from ${label}, with ranges from how far such estimates missed in past tests. Not a prediction or advice.`],
    ["Period", "Type", "Value (Rs crore)", "Range low (Rs crore)", "Range high (Rs crore)", "Range checked on later results", "Note"],
  ];
  s.points.forEach((p) => rows.push([p.period, p.value == null ? "Not reported" : p.status === "actual" ? "Reported" : "Estimate", p.value, p.lo, p.hi,
    p.status === "actual" || p.lo == null ? "" : p.checked ? "Yes" : "Not yet", p.status === "estimate" ? p.reason ?? "" : ""]));
  return "﻿" + rows.map(csvRow).join("\n");
}

// ---------------------------------------------------------------------------------------------------------- accuracy, in words
const WORDS = ["", "one", "two", "three", "four", "five"];
export const aheadText = (h: number, f: Freq) => `${WORDS[h] ?? h} ${stepWord(f)}${h === 1 ? "" : "s"} ahead`;
const pc = (v: number) => `${nf(v, 1)}%`;

const SIZE_WORD: Record<string, string> = { Large: "large ", Mid: "mid-sized ", Small: "small " };
/** One short line per tested horizon (under about 30 words), from the measured accuracy: how many estimates from how many companies, half within
 *  what miss, and the share inside the range. `shown` is the series on screen: a horizon drawn without a range says so instead of a coverage figure. */
export function accuracyLines(s: FcSeries | null | undefined, f: Freq, maxH?: number, shown?: StSeries): string[] {
  return (s?.accuracy ?? []).filter((a) => a.h >= 1 && (maxH == null || a.h <= maxH) && a.n != null && a.n > 0).sort((a, b) => a.h - b.h).map((a) => {
    const pt = shown?.points.find((p) => p.status === "estimate" && p.h === a.h);
    const who = `${nf(a.n as number, 0)} estimates${a.companies != null ? ` from ${nf(a.companies, 0)} ${SIZE_WORD[a.sizeUsed ?? ""] ?? ""}companies` : ""}`;
    const head = `${capWord(aheadText(a.h, f))}: in past tests on ${who}, `;
    const miss = a.mdape != null ? `half were within ${pc(a.mdape)} of the reported figure` : "the miss was not measured";
    const range = pt && pt.lo == null ? "; no range is shown this far ahead" : a.coverage != null ? ` and ${pc(a.coverage)} fell inside the range` : "; the range is not yet checked on later results";
    return `${head}${miss}${range}.`;
  });
}
const capWord = (t: string) => t.charAt(0).toUpperCase() + t.slice(1);

/** The estimates drawn without a range, grouped by their reason ("FY30 and FY31: Past estimates this far ahead missed by too much..."). */
export function noRangeNotes(s: StSeries): { periods: string[]; reason: string }[] {
  const out: { periods: string[]; reason: string }[] = [];
  for (const p of s.points) {
    if (p.status !== "estimate" || p.lo != null || !p.reason) continue;
    const g = out.find((o) => o.reason === p.reason);
    if (g) g.periods.push(p.period); else out.push({ periods: [p.period], reason: p.reason });
  }
  return out;
}
export const listPeriods = (ps: string[]) => (ps.length < 2 ? ps.join("") : `${ps.slice(0, -1).join(", ")} and ${ps[ps.length - 1]}`);

/** True when the reader should be told why there is no range yet (before the first accuracy test). */
export const rangeMissing = (d: Forecast2 | null | undefined, s: StSeries) => !!d && d.calibratedAt == null && s.points.some((p) => p.status === "estimate")
  && !s.points.some((p) => p.lo != null || p.reason);   // a fallback: the server gives each such point its own reason
