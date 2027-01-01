// Task #722: the forecast studio's figures, mapped from the site's own answers only. The pack's statistical model (its lib/model.js and sample
// company) is NOT used: every reported figure, estimate, range and method line here comes from GET /api/forecast/{symbol} (the tested models,
// docs/forecast/API.md) and POST /api/outlook/{symbol} (the FinLit growth model, docs/OUTLOOK.md). "Your assumptions" is the reader's own
// arithmetic on the latest reported year. A figure that is not there stays null and carries its reason. Pure functions, tested in data722.test.ts.
import type { FcCheck, FcEpsSeries, FcMethod, FcPastError, FcPoint, FcSeries, Forecast2 } from "../lib/forecast2";
import type { Outlook } from "../lib/outlook";
import { fyNum, type MetricKey } from "./format";

export type Row = {
  y: string; est: boolean; h: number | null;
  rev: number | null; np: number | null; eps: number | null; sh: number | null; mar: number | null;
  revLo: number | null; revHi: number | null; npLo: number | null; npHi: number | null; epsLo: number | null; epsHi: number | null;
  /** why a range is missing (or that it is not yet checked), per measure; null for a reported year */
  revWhy: string | null; npWhy: string | null; epsWhy: string | null;
  revChecked: boolean; npChecked: boolean; epsChecked: boolean;
  /** the range is very wide (its top more than three times its bottom) */
  revWide: boolean; npWide: boolean; epsWide: boolean;
};
/** `inEstimate` per measure: revenue's estimate is the median of drift, damped trend and Theta; net profit's (and EPS's) is revenue x margin since known
 *  issue "cz" (none of the five lines; "Latest year held flat" where the company's estimate falls back to it). */
export type MethodLine = { key: string; label: string; full: string; desc: string; color: string; inEstimate: Record<MetricKey, boolean>; values: Record<MetricKey, (number | null)[]>; reason: string | null };
export type Studio = {
  symbol: string; name: string | null; statement: string; isLender: boolean; fyEnd: number | null;
  latestFY: string | null; history: Row[]; est: Row[];
  /** why there is no estimate of a measure (null when there is one) */
  why: Record<MetricKey, string | null>;
  notes: Record<MetricKey, string | null>; method: Record<MetricKey, string | null>; modelLabel: Record<MetricKey, string | null>;
  methods: MethodLine[];
  check: Record<"rev" | "np", FcCheck[]>;
  /** task #961, fix 11: the past error shown before each middle figure, and the line shown with every estimate */
  past: Record<MetricKey, FcPastError | null>; estimateLine: string;
  eps: FcEpsSeries | null; rev: FcSeries | null; profit: FcSeries | null;
  disclaimer: string; calibratedAt: string | null; sizeBucket: string | null; sizeNote: string | null;
};

/** The pack's five line colours (lib/model.js LINE_COLORS), one per method, in the order below. */
export const LINE_COLORS = ["#8FD9B5", "#E8B65C", "#7FB2F0", "#D99BE8", "#E46C6C"];
/** The five methods drawn side by side: the four tested yearly methods (each also run by the walk-forward test) and the FinLit growth model. */
export const METHOD_INFO: Record<string, { label: string; full: string; desc: string }> = {
  naive: { label: "Latest year held flat", full: "Latest year held flat (naive)", desc: "Repeats the latest reported year's figure for every year ahead. FinLit's tests measure every estimate against it." },
  drift: { label: "Drift", full: "Drift (the past yearly growth, carried on)", desc: "Carries on the average yearly growth of the reported years, from the latest figure." },
  damped_trend: { label: "Damped trend", full: "Holt's damped-trend exponential smoothing", desc: "Follows the recent trend but lets it flatten out over time, so one strong year is not projected forever." },
  theta: { label: "Theta method", full: "Theta method", desc: "Blends a smoothed level with the long-run trend line; a strong performer in forecasting competitions." },
  finlit: { label: "FinLit growth model", full: "FinLit growth model (one yearly growth rate)", desc: "One yearly growth rate from the company's own growth over 1, 3 and 5 years and its sector's, some counted for more than others." },
};
export const METHOD_ORDER = ["naive", "drift", "damped_trend", "theta", "finlit"];
/** More parts of the model, listed by name in the model card (the pack lists seven; the net profit rule of known issue "cz" makes eight). */
export const EXTRA_METHODS = [
  { full: "Revenue estimate x recent net margin", desc: "For net profit (and EPS): each year's revenue estimate times the company's median net margin over its latest three reported years, so profit moves with revenue year by year." },
  { full: "Seasonal naive with growth", desc: "For quarters: the same quarter a year earlier, grown by the change between the last two twelve-month totals. Part of the quarterly revenue estimate." },
  { full: "Measured 80% range", desc: "How far such estimates missed on later results of listed companies (the latest three years of outcomes), sized to the company's own spread where that was checked." },
];

const num = (v: unknown): number | null => (typeof v === "number" && Number.isFinite(v) ? v : null);
const byFY = (a: string, b: string) => (fyNum(a) ?? 0) - (fyNum(b) ?? 0);
const rowOf = (y: string, est: boolean, h: number | null): Row => ({ y, est, h, rev: null, np: null, eps: null, sh: null, mar: null, revLo: null, revHi: null, npLo: null,
  npHi: null, epsLo: null, epsHi: null, revWhy: null, npWhy: null, epsWhy: null, revChecked: false, npChecked: false, epsChecked: false, revWide: false, npWide: false, epsWide: false });
const margin = (r: Row) => (r.rev != null && r.np != null && r.rev > 0 ? r.np / r.rev : null);

function putPoints(rows: Map<string, Row>, pts: FcPoint[] | undefined, k: MetricKey) {
  for (const p of pts ?? []) {
    const r = rows.get(p.period) ?? rowOf(p.period, true, p.h);
    const lo = num(p.lo), hi = num(p.hi), has = lo != null && hi != null;
    r[k] = has ? num(p.value) : null;      // task #961, fix 11: no middle figure without its range
    r[`${k}Lo`] = has ? lo : null; r[`${k}Hi`] = has ? hi : null;
    r[`${k}Why`] = p.rangeReason ?? (has ? null : "No range for this estimate.");
    r[`${k}Checked`] = has && p.rangeChecked !== false;
    r[`${k}Wide`] = has && !!p.rangeWide;
    rows.set(p.period, r);
  }
}

/** Reported years (oldest first) and the estimates (1..5 years ahead) of revenue, net profit and EPS, from one /api/forecast answer.
 *  Estimates are kept only when they continue from a reported latest year, as the chart draws them. */
export function buildStudio(d: Forecast2): Studio {
  const rev = d.kinds?.revenue?.annual ?? null, profit = d.kinds?.profit?.annual ?? null, eps = d.eps?.annual ?? null;
  const hist = new Map<string, Row>();
  const put = (k: MetricKey, period: string, v: number | null) => { const r = hist.get(period) ?? rowOf(period, false, null); r[k] = v; hist.set(period, r); };
  for (const h of rev?.history ?? []) put("rev", h.period, num(h.value));
  for (const h of profit?.history ?? []) put("np", h.period, num(h.value));
  for (const h of eps?.history ?? []) { put("eps", h.period, num(h.value)); const r = hist.get(h.period)!; r.sh = num(h.shares); }
  const history = [...hist.values()].sort((a, b) => byFY(a.y, b.y));
  history.forEach((r) => { r.mar = margin(r); });
  const latestFY = d.asOf?.yearly ?? history[history.length - 1]?.y ?? null;
  const estMap = new Map<string, Row>();
  if (rev?.available) putPoints(estMap, rev.points, "rev");
  if (profit?.available) putPoints(estMap, profit.points, "np");
  if (eps?.available) putPoints(estMap, eps.points, "eps");
  const shares = num(eps?.shares?.value);
  const est = [...estMap.values()].sort((a, b) => byFY(a.y, b.y)).filter((r) => latestFY == null || byFY(r.y, latestFY) > 0).slice(0, 5);
  est.forEach((r, i) => { r.h = r.h ?? i + 1; r.mar = margin(r); r.sh = eps?.available ? shares : null; });
  const why: Record<MetricKey, string | null> = {
    rev: rev?.available ? null : rev?.reason ?? "No revenue estimate is stored for this company.",
    np: profit?.available ? null : profit?.reason ?? "No net profit estimate is stored for this company.",
    eps: eps?.available ? null : eps?.reason ?? "EPS estimates are not in this answer yet.",
  };
  const methods: MethodLine[] = METHOD_ORDER.filter((k) => k !== "finlit").map((k, i) => {
    const pick = (s: { methods?: FcMethod[] } | null) => s?.methods?.find((m) => m.key === k);
    const r = pick(rev), p = pick(profit), e = pick(eps);
    const vals = (m: FcMethod | undefined) => (m?.values ?? []).map(num);
    const reason = [r, p, e].map((m) => m?.reason).find(Boolean) ?? (r || p ? null : "This method's estimates are not in this answer.");
    return { key: k, ...METHOD_INFO[k], color: LINE_COLORS[i], inEstimate: { rev: !!r?.inEstimate, np: !!p?.inEstimate, eps: !!(e ?? p)?.inEstimate }, values: { rev: vals(r), np: vals(p), eps: vals(e) }, reason };
  });
  return {
    symbol: d.symbol, name: d.name, statement: d.statement, isLender: !!d.isLender, fyEnd: d.fyEndMonth ?? null, latestFY, history, est, why,
    notes: { rev: rev?.note ?? null, np: profit?.note ?? null, eps: eps?.note ?? null },
    method: { rev: rev?.method ?? null, np: profit?.method ?? null, eps: eps?.method ?? null },
    modelLabel: { rev: rev?.modelLabel ?? null, np: profit?.modelLabel ?? null, eps: eps?.modelLabel ?? null },
    methods, check: { rev: rev?.check ?? [], np: profit?.check ?? [] }, eps, rev, profit,
    past: { rev: rev?.pastError ?? null, np: profit?.pastError ?? null, eps: eps?.pastError ?? null }, estimateLine: d.estimateLine ?? "An estimate from past figures, not advice.",
    disclaimer: d.disclaimer, calibratedAt: d.calibratedAt, sizeBucket: d.sizeBucket, sizeNote: d.sizeNote ?? null,
  };
}

/** The FinLit growth model as the fifth method line: its revenue and profit years from /api/outlook (the horizon's weights; the reader's own growth
 *  rates when set), EPS = profit / the share count the tested EPS uses. Missing answers leave nulls and a reason. */
export function finlitLine(s: Studio, revenue: Outlook | null | undefined, profit: Outlook | null | undefined, H: number, mine: boolean): MethodLine {
  const yrs = s.est.slice(0, H).map((r) => r.y);
  const pick = (o: Outlook | null | undefined) => yrs.map((y) => (o?.forecast.available ? num(o.forecast.years.find((x) => x.period === y)?.valueCr) : null));
  const rv = pick(revenue), pv = pick(profit), sh = num(s.eps?.shares?.value);
  const reason = !revenue || !profit ? "The FinLit growth model's answer has not loaded." : !revenue.forecast.available ? revenue.forecast.reason : !profit.forecast.available ? profit.forecast.reason : null;
  return { key: "finlit", ...METHOD_INFO.finlit, label: mine ? "FinLit growth model (your rates)" : METHOD_INFO.finlit.label, color: LINE_COLORS[4], inEstimate: { rev: false, np: false, eps: false },
    values: { rev: rv, np: pv, eps: pv.map((v) => (v != null && sh ? v / sh : null)) }, reason };
}

/** One method's value for a measure, h years ahead (1-based); null with the line's reason when it has none. */
export const methodValue = (m: MethodLine, k: MetricKey, h: number): number | null => m.values[k]?.[h - 1] ?? null;

// ---------------------------------------------------------------------------------------------------------- Your assumptions
export type Own = { g: number; m: number; s: number };
/** The input boxes' limits, in percent (the scenario planner's growth limits; margins from a loss to a lender's; share count changes of a year). */
export const OWN_FIELDS = [
  { k: "g" as const, label: "Revenue growth a year", short: "Revenue growth", min: -50, max: 50, step: 0.5 },
  { k: "m" as const, label: "Net profit margin", short: "Net margin", min: -50, max: 60, step: 0.1 },
  { k: "s" as const, label: "Change in diluted shares a year", short: "Share change", min: -10, max: 10, step: 0.1 },
];
export const clampOwn = (k: keyof Own, pct: number) => { const f = OWN_FIELDS.find((x) => x.k === k)!; return Math.max(f.min, Math.min(f.max, pct)) / 100; };
/** The company's own yearly change in diluted shares over its last 3 reported years (pack: "drift by the average yearly change over the last 3 years"). */
export function shareDrift(s: Studio): number | null {
  const sh = s.history.map((r) => r.sh).filter((v): v is number => v != null && v > 0);
  if (sh.length < 4) return null;
  const a = sh[sh.length - 4], b = sh[sh.length - 1];
  return Math.pow(b / a, 1 / 3) - 1;
}
/** Lower / Middle / Higher starting points. Middle: the tested estimate's first-year revenue growth and net margin, and the company's own share drift.
 *  A company whose net profit cannot be forecast (task #961, fix 11: not enough steady history) starts from its latest reported net margin instead.
 *  Lower and Higher move growth by 5 points and the margin by -2 / +1 point, as the scenario planner's cases do (docs/OUTLOOK.md). Null when the
 *  latest reported year or the first estimate is missing a figure (the reason is `ownWhy`). */
export function ownCases(s: Studio): { low: Own; mid: Own; high: Own } | null {
  const last = s.history[s.history.length - 1], e = s.est[0];
  const mar = e ? margin(e) ?? last?.mar ?? null : null;
  if (!last || !e || last.rev == null || last.rev <= 0 || e.rev == null || mar == null || e.rev <= 0) return null;
  const g = e.rev / last.rev - 1, m = mar, sd = shareDrift(s) ?? 0;
  return { low: { g: g - 0.05, m: m - 0.02, s: sd }, mid: { g, m, s: sd }, high: { g: g + 0.05, m: m + 0.01, s: sd } };
}
export function ownWhy(s: Studio): string | null {
  const last = s.history[s.history.length - 1];
  if (!last || last.rev == null) return "Your assumptions start from the latest reported revenue, which is not stored for this company.";
  if (last.rev <= 0) return "Your assumptions need a latest reported revenue above zero.";
  if (!s.est[0] || s.est[0].rev == null || (s.est[0].np == null && last.mar == null)) return "Your assumptions start from the tested estimate's first year, which this company does not have: " + (s.why.rev ?? s.why.np ?? "no estimate.");
  return null;
}
/** Every year from your growth, margin and share change, line by line from the latest reported year: revenue x (1 + g), net profit = revenue x margin,
 *  shares x (1 + s), EPS = net profit / shares. No range: a range comes only from tested estimates. */
export function ownRows(s: Studio, u: Own, H: number): Row[] {
  const last = s.history[s.history.length - 1];
  let rev = last?.rev ?? null, sh = last?.sh ?? null;
  return s.est.slice(0, H).map((e, i) => {
    rev = rev != null ? rev * (1 + u.g) : null; sh = sh != null ? sh * (1 + u.s) : null;
    const np = rev != null ? rev * u.m : null;
    const why = "No range for your own assumptions: a range comes only from tested estimates.";
    return { ...rowOf(e.y, true, i + 1), rev, np, sh, eps: np != null && sh ? np / sh : null, mar: u.m, revWhy: why, npWhy: why, epsWhy: why };
  });
}

// ---------------------------------------------------------------------------------------------------------- the year table as CSV
/** Task #961, fix 11: what the reader sees before a middle figure, h years ahead: this company's own past error (one year ahead) and, further ahead, how far
 *  such estimates missed across listed companies, because a miss grows with the years. Null when the forecast itself is not shown. */
export function missText(s: Studio, k: MetricKey, h: number): { own: string; ahead: string | null } | null {
  const own = s.past[k];
  if (!own) return null;
  const a = (k === "rev" ? s.rev : k === "np" ? s.profit : s.eps)?.accuracy?.find((x) => x.h === h);
  return { own: own.text, ahead: h > 1 && a?.mdape != null ? `That is one year ahead. ${h} years ahead, half of such estimates across listed companies missed by more than ${a.mdape.toFixed(0)}%.` : null };
}
/** "1 January 2027": the day the forecast and its range were worked out (the nightly run), in India. */
export function forecastDate(s: Studio): string | null {
  const t = s.calibratedAt ? Date.parse(s.calibratedAt) : NaN;
  return Number.isFinite(t) ? new Intl.DateTimeFormat("en-IN", { day: "numeric", month: "long", year: "numeric", timeZone: "Asia/Kolkata" }).format(t) : null;
}

export function studioCsv(s: Studio, rows: Row[], label: string): string {
  const q = (v: string | number | null) => (v == null ? "" : typeof v === "number" ? String(Math.round(v * 100) / 100) : /[",\n]/.test(v) ? `"${v.replace(/"/g, '""')}"` : v);
  const head = [`Revenue, net profit and EPS of ${s.symbol}. Rs crore; EPS in Rs per share. Reported years from the company's results; estimates from ${label}. Estimates, not a prediction or advice.`];
  const cols = ["Year", "Type", "Revenue (Rs crore)", "Net margin (%)", "Net profit (Rs crore)", "Diluted shares (crore)", "EPS range low (Rs)", "EPS range high (Rs)", "EPS (Rs)", "Revenue range low (Rs crore)", "Revenue range high (Rs crore)", "Net profit range low (Rs crore)", "Net profit range high (Rs crore)", "Note"];
  const body = [...s.history, ...rows].map((r) => [r.y, r.est ? "Estimate" : "Reported", r.rev, r.mar == null ? null : r.mar * 100, r.np, r.sh, r.epsLo, r.epsHi, r.eps, r.revLo, r.revHi, r.npLo, r.npHi, r.est && r.epsLo == null ? r.epsWhy : null].map(q).join(","));
  return "﻿" + [q(head[0]), cols.join(","), ...body].join("\n");
}
