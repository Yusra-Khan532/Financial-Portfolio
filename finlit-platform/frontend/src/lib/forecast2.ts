// Forecasting v2, part 4: "Statistical models (tested)" on /outlook/:symbol. The response types of GET /api/forecast/{symbol}
// (docs/forecast/API.md, the contract), the hook, and the pure parts the chart and tables use: the series with its range, the band runs,
// the accuracy sentences, the table rows and the CSV. lib/forecast.ts is a different thing (the company report's forecast card).
// Describes past tests and estimates only; never advice.
import { useQuery } from "@tanstack/react-query";
import { apiGet, type ApiError } from "./api";
import { MINUS, nf } from "./format";
import { csvRow } from "./graphData";
import { fmtCr } from "./outlookChart";
import { KIND_LABEL, type Kind } from "./outlook";

export type Freq = "annual" | "quarterly";
export type Statement = "consolidated" | "standalone";
export type FcHistory = { period: string; value: number | null };
export type FcPoint = { period: string; value: number; lo: number | null; hi: number | null; rangeChecked: boolean };
export type FcAccuracy = { h: number; n: number; mdape: number | null; coverage: number | null; beatsNaivePct: number | null };
export type FcSeries = {
  available: boolean; reason: string | null;
  model?: string | null; modelLabel?: string | null; method?: string | null; unit?: string;
  history?: FcHistory[]; points?: FcPoint[]; rangeLevel?: number | null; accuracy?: FcAccuracy[]; note?: string | null;
};
export type Forecast2 = {
  symbol: string; name: string | null; statement: Statement; isLender: boolean; sizeBucket: string | null;
  asOf: { yearly: string | null; quarterly: string | null };
  calibratedAt: string | null;
  kinds: Record<Kind, Record<Freq, FcSeries>>;
  disclaimer: string;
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
export type StPoint = { period: string; value: number | null; status: "actual" | "estimate"; lo: number | null; hi: number | null; checked: boolean; h: number | null };
export type StSeries = { points: StPoint[]; lastActual: number; firstEstimate: number; freq: Freq };

/** Reported periods (oldest first; the last 12 for quarterly) then the estimates. The estimate continues only from a reported latest period.
 *  `maxH` keeps the first estimates only (the page's forecast period for yearly figures). */
export function stSeries(s: FcSeries | null | undefined, freq: Freq, maxH?: number): StSeries {
  const hist = (s?.history ?? []).slice(freq === "quarterly" ? -QUARTERS_SHOWN : 0);
  const points: StPoint[] = hist.map((h) => ({ period: h.period, value: h.value, status: "actual", lo: null, hi: null, checked: true, h: null }));
  let lastActual = -1;
  points.forEach((p, i) => { if (p.value != null) lastActual = i; });
  const est = s?.available && lastActual >= 0 && lastActual === points.length - 1 ? (s.points ?? []).slice(0, maxH ?? undefined) : [];
  est.forEach((p, k) => {
    const ok = p.lo != null && p.hi != null && Number.isFinite(p.lo) && Number.isFinite(p.hi);
    points.push({ period: p.period, value: p.value, status: "estimate", lo: ok ? p.lo : null, hi: ok ? p.hi : null, checked: ok ? p.rangeChecked !== false : true, h: k + 1 });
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
  return `${p.period}, ${p.status === "actual" ? "reported" : "estimate"} ${fmtCr(p.value)}${ch ? `, ${fmtCh(ch)} on the ${stepWord(s.freq)} before` : ""}${r ? `; range ${r}${p.checked ? "" : " (not yet checked on later results)"}` : ""}`;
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
  return s.points.map((p) => [p.period, p.value == null ? "Not reported" : p.status === "actual" ? "Reported" : "Estimate", fmtCr(p.value), p.status === "actual" ? "—" : rangeText(p) ?? "—",
    p.status === "actual" || p.lo == null ? "—" : p.checked ? "Yes" : "Not yet"]);
}

export function stCsv(kind: Kind, symbol: string, s: StSeries, label: string): string {
  const rows: (string | number | null)[][] = [
    [`${KIND_LABEL[kind]} of ${symbol}, Rs crore, ${s.freq === "annual" ? "yearly" : "quarterly"}. Reported periods are from the company's results; estimates from ${label}, with ranges from how far such estimates missed in past tests. Not a prediction or advice.`],
    ["Period", "Type", "Value (Rs crore)", "Range low (Rs crore)", "Range high (Rs crore)", "Range checked on later results"],
  ];
  s.points.forEach((p) => rows.push([p.period, p.value == null ? "Not reported" : p.status === "actual" ? "Reported" : "Estimate", p.value, p.lo, p.hi, p.status === "actual" || p.lo == null ? "" : p.checked ? "Yes" : "Not yet"]));
  return "﻿" + rows.map(csvRow).join("\n");
}

// ---------------------------------------------------------------------------------------------------------- accuracy, in words
const WORDS = ["", "one", "two", "three", "four", "five"];
export const aheadText = (h: number, f: Freq) => `${WORDS[h] ?? h} ${stepWord(f)}${h === 1 ? "" : "s"} ahead`;
const pc = (v: number) => `${nf(v, 1)}%`;

/** One plain sentence per tested horizon, from the measured accuracy. Describes the past tests only. */
export function accuracyLines(s: FcSeries | null | undefined, f: Freq, maxH?: number): string[] {
  return (s?.accuracy ?? []).filter((a) => a.h >= 1 && (maxH == null || a.h <= maxH) && a.n > 0).sort((a, b) => a.h - b.h).map((a) => {
    const parts: string[] = [];
    if (a.mdape != null) parts.push(`half the estimates ${aheadText(a.h, f)} were within ${pc(a.mdape)} of the reported figure`);
    if (a.coverage != null) parts.push(`${pc(a.coverage)} of reported figures fell inside the range`);
    const head = `In past tests (${nf(a.n, 0)} estimates checked against later results)`;
    const body = parts.length ? `${head}, ${parts.join(", and ")}.` : `${head} for ${aheadText(a.h, f)}, no error figure is stored.`;
    return a.beatsNaivePct != null && s?.model !== "naive" ? `${body} This method came closer than the latest figure held flat in ${pc(a.beatsNaivePct)} of them.` : body;
  });
}

/** True when the reader should be told why there is no range yet (before the first accuracy test). */
export const rangeMissing = (d: Forecast2 | null | undefined, s: StSeries) => !!d && d.calibratedAt == null && s.points.some((p) => p.status === "estimate") && !s.points.some((p) => p.lo != null);
