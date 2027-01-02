// Task #724 (Chinmay Jain, 14 Dec 2026): "The revenue forecasting being done with new models shall be reflected on the revenue profit and eps
// forecasting in company report section financials". The company report's forecast card (stock/ForecastCard.tsx) shows the Forecast studio's own
// "Our statistical model" figures: the same GET /api/forecast/{symbol} answer, read through the studio's buildStudio() and formatted with the studio's
// own helpers, so a figure on the report is the figure on /outlook for the same company and year. Pure functions, tested in reportCard724.test.ts.
// Describes estimates only; never advice.
import type { ApiError } from "../lib/api";
import { FOLLOWS } from "./Estimate";
import { forecastDate, missText, type Studio } from "./data";
import { cagr, fySpan, metricsFor, METRIC_KEYS, pc, type MetricKey } from "./format";

/** The report card keeps its own spans (task #215: 1, 3 and 5 years ahead); the studio offers every year from 1 to 5. */
export const CARD_SPANS = [1, 3, 5] as const;
export type CardSpan = (typeof CARD_SPANS)[number];

/** One measure of the card for one span, as the studio's metric tile shows it: the estimate, its yearly rate from the latest reported year, its range. */
export type CardFigure = {
  k: MetricKey; label: string; h: number;
  /** the estimate year (FY29) and its months (Apr 2028 – Mar 2029); null when there is no estimate that far ahead */
  year: string | null; months: string | null;
  value: number | null; text: string;
  /** the latest reported figure and its year, the rate's starting point */
  from: string; fromYear: string | null;
  /** yearly rate (a fraction) from the latest reported year; null for a loss or zero at one end */
  rate: number | null; rateText: string;
  /** the tested range (formatted), or null with `rangeWhy` */
  range: { lo: string; hi: string; checked: boolean; wide: boolean } | null; rangeWhy: string | null; level: number | null;
  /** task #961, fix 11: this company's own past error, said before the middle figure; what the figure follows (null for revenue, which has its own rate) */
  past: string | null; follows: string | null;
  /** why there is no estimate (null when there is one) */
  why: string | null;
};

/** The figures of revenue, net profit and EPS h years ahead, from the studio's own model of one /api/forecast answer. */
export function cardFigures(s: Studio, h: number): Record<MetricKey, CardFigure> {
  const M = metricsFor(s.isLender), latest = s.history[s.history.length - 1], row = s.est[h - 1];
  const level = (k: MetricKey) => (k === "rev" ? s.rev : k === "np" ? s.profit : s.eps)?.rangeLevel ?? null;
  const out = {} as Record<MetricKey, CardFigure>;
  for (const k of METRIC_KEYS) {
    const X = M[k], v = row?.[k] ?? null, a = latest?.[k] ?? null;
    const lo = row?.[`${k}Lo` as const] ?? null, hi = row?.[`${k}Hi` as const] ?? null;
    const rate = v != null ? cagr(a, v, h) : null;
    out[k] = {
      // a bank or lender: the studio's "Revenue" is its total income, which the report's own Revenue line (key figures) is not, so the card names it
      k, label: k === "rev" && s.isLender ? "Total income" : X.label, h, year: row?.y ?? null, months: row ? fySpan(row.y, s.fyEnd) : null,
      value: v, text: X.fmt(v), from: X.fmt(a), fromYear: latest?.y ?? null,
      rate, rateText: pc(rate),
      range: v != null && lo != null && hi != null ? { lo: X.fmt(lo), hi: X.fmt(hi), checked: !!row?.[`${k}Checked` as const], wide: !!row?.[`${k}Wide` as const] } : null,
      rangeWhy: v != null && (lo == null || hi == null) ? row?.[`${k}Why` as const] ?? "No range for this estimate." : null,
      level: level(k), past: v != null ? missText(s, k, h)?.own ?? null : null, follows: FOLLOWS[k],
      why: v != null ? null : s.why[k] ?? (row ? row[`${k}Why` as const] : null) ?? `No estimate ${h} ${h === 1 ? "year" : "years"} ahead is stored for this company.`,
    };
  }
  return out;
}

/** How the EPS estimate is made (the studio's rule, docs/forecast/API.md): the net profit estimate divided by the latest diluted share count; its range
 *  is the net profit range divided the same way and is not tested on EPS itself. Null when there is no EPS estimate (the card then gives its reason). */
export function epsCaveat(s: Studio): string | null {
  const sh = s.eps?.available ? s.eps.shares : null;
  if (!sh || !(sh.value > 0)) return null;
  return `EPS = net profit estimate ÷ ${sh.period} diluted shares (${sh.value.toFixed(2)} Cr). Its range is the net profit range divided the same way; it is not tested on EPS.`;
}

/** The card's (i): what "Our statistical model" is for each measure, in the API's own words, and how to read the range. */
export function modelInfo(s: Studio): { what: string; read: string } {
  const M = metricsFor(s.isLender);
  const part = (k: MetricKey, t: string | null) => (t ? `${k === "np" ? "Net profit" : M[k].label}: ${t}` : null);
  const what = ["Our statistical model: the same estimates as the Forecast studio, from the company's own reported years"
    + ` (${s.statement} accounts).`, s.isLender ? `Revenue here is ${M.rev.what.charAt(0).toLowerCase()}${M.rev.what.slice(1)}` : null,
  part("rev", s.method.rev), part("np", s.notes.np ?? s.method.np), part("eps", s.notes.eps ?? s.method.eps)].filter(Boolean).join(" ");
  const win = (s.rev ?? s.profit)?.rangeWindow?.text;
  const read = [win, "The 80% range is how far such estimates missed on later results of listed companies; a year without a range has no figure either, and the card says why.",
    s.disclaimer, "Information only, not investment advice."].filter(Boolean).join(" ");
  return { what, read };
}

/** "Forecast worked out on 1 January 2027. An estimate from past figures, not advice." */
export const cardLine = (s: Studio) => { const on = forecastDate(s); return `${on ? `Forecast worked out on ${on}. ` : ""}${s.estimateLine}`; };

/** Why the estimate could not be loaded: the studio's wording for each answer (404 not stored yet, a refused plan, anything else). */
export function loadError(e: ApiError | null | undefined): string {
  if (e?.status === 404) return "This company's report is not stored yet. Open its page once (it is prepared in about a minute), then come back.";
  return (e?.body?.detail as string) || (e?.status === 403 ? "Forecasting is not part of your plan." : "Could not load the estimate. Try again in a minute.");
}
