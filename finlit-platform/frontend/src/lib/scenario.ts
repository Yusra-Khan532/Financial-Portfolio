// Scenario planner (forecasting v2, part 5): a driver-based "what if" on the company's yearly profit and loss.
// Pure arithmetic, no React. The idea of a driver-based planner with three preset cases is adapted from an open scenario dashboard;
// everything here is written fresh for an Indian listed company's annual P&L, on the site's own definitions (normalize/statements.py):
//   Operating profit  = revenue - operating costs, before interest, depreciation and other income (the EBITDA)
//   Profit before tax = operating profit + other income - finance costs - depreciation + exceptional items
//   Net profit        = the part that belongs to the company's shareholders (after minorities)
// Each future year:  revenue = last year x (1 + growth); operating profit = revenue x margin; other income and depreciation keep the
// latest year's share of revenue; finance costs change by a set percent a year; no exceptional items; tax on a profit only;
// net profit = profit after tax x (1 - the minorities' share). "If these assumptions held", never a prediction.
import { project, type Projection } from "./forecast";
import type { Table } from "./api";
import { MINUS, nf } from "./format";

export type CaseKey = "lower" | "middle" | "higher";
export const CASES: { key: CaseKey; label: string; text: string }[] = [
  { key: "lower", label: "Lower case", text: "Growth 5 points lower, margin 2 points lower, finance costs up 10% a year" },
  { key: "middle", label: "Middle case", text: "The company's own latest figures" },
  { key: "higher", label: "Higher case", text: "Growth 5 points higher, margin 1 point higher, finance costs down 5% a year" },
];

/** The four drivers a reader can move, all in percent. */
export type Drivers = { growthPct: number; marginPct: number; financeChangePct: number; taxPct: number };
export type DriverKey = keyof Drivers;

/** Slider limits per driver. A margin outside the usual range widens its own slider so the company's figure always fits. */
export const LIMITS: Record<DriverKey, { min: number; max: number; step: number }> = {
  growthPct: { min: -50, max: 50, step: 0.5 },
  marginPct: { min: -50, max: 80, step: 0.5 },
  financeChangePct: { min: -50, max: 100, step: 1 },
  taxPct: { min: 0, max: 40, step: 0.5 },
};
export const GROWTH_CAP = 50;    // the starting growth rate is kept within -50% to +50% a year
export const TAX_MAX = 35;       // the starting tax rate is kept within 0% to 35%
export const TAX_LOSS = 25;      // used when the latest year had no profit before tax to measure a rate on
export const MINORITY_MAX = 50;  // the minorities' share is kept within 0% to 50%
export const RECONCILE_TOL = 5;  // percent: a larger miss is scaled to the reported net profit
export const YEARS = 5;

export type Reconcile = { computed: number; reported: number; diffPct: number; scale: number };
export type GrowthBasis = { span: 1 | 3 | null; from: string | null; to: string | null; rawPct: number | null; capped: boolean; text: string };
export type HistoryRow = { period: string; revenue: number | null; netProfit: number | null };

export type Start = {
  available: true;
  latest: string;                    // the latest reported financial year, e.g. FY26
  future: string[];                  // the five years after it
  base: { revenue: number; operatingProfit: number; otherIncome: number; financeCosts: number; depreciation: number; exceptional: number | null; pbt: number; tax: number | null; netProfit: number };
  otherIncomePct: number;            // share of revenue, held constant
  depreciationPct: number;           // share of revenue, held constant
  minorityPct: number;               // share of profit after tax that belongs to minority shareholders, held constant
  drivers: Drivers;                  // the company's own figures: the Middle case
  financeChangeLastPct: number | null;   // the latest year's own change in finance costs, shown for reference
  growth: GrowthBasis;
  taxNote: string | null;
  reconcile: Reconcile | null;       // set when the components miss the reported net profit by more than RECONCILE_TOL
  notes: string[];                   // every figure taken as zero or bounded, in words
  history: HistoryRow[];
};
export type Unavailable = { available: false; reason: string };

export type YearOut = { period: string; revenue: number; operatingProfit: number; otherIncome: number; depreciation: number; financeCosts: number; pbt: number; tax: number; netProfit: number };

const clamp = (v: number, lo: number, hi: number) => Math.min(hi, Math.max(lo, v));
const num = (v: unknown): number | null => (typeof v === "number" && Number.isFinite(v) ? v : null);
const pts = (v: number) => `${v < 0 ? MINUS : ""}${nf(Math.abs(v), 1)}%`;
const cr = (v: number) => `${v < 0 ? MINUS : ""}₹${nf(Math.abs(v), 0)} Cr`;
const fyNum = (p: string): number | null => { const m = /^FY(\d{2})$/.exec(p); return m ? Number(m[1]) : null; };

/** The five financial-year labels after `latest` (FY26 -> FY27..FY31); "Year 1".. when the label is not a financial year. */
export function futureYears(latest: string, n = YEARS): string[] {
  const y = fyNum(latest);
  return Array.from({ length: n }, (_, k) => (y == null ? `Year ${k + 1}` : `FY${String((y + k + 1) % 100).padStart(2, "0")}`));
}

/** Tax applies to a profit only: a year with a loss before tax is shown with no tax charge or credit. */
const afterTax = (pbt: number, taxPct: number) => (pbt > 0 ? pbt * (1 - taxPct / 100) : pbt);

/** Words for a P&L row that is blank in the latest year. */
const ROW_WORDS: Record<string, string> = { revenue: "revenue", operating_profit: "operating profit", profit_before_tax: "profit before tax", net_profit: "net profit" };

/** The starting point from the company's yearly P&L table (oldest first), or the reason there is none.
 *  `lender`: the site's lender flag (dataQuality.isBank, the one the outlook model reads). `name` is used only to recognise an insurer. */
export function scenarioStart(pl: Table | null | undefined, opts: { lender?: boolean; name?: string | null } = {}): Start | Unavailable {
  if (opts.lender) return { available: false, reason: "This is a bank or lender. Its income is mostly interest and its costs are mostly interest paid, so an operating margin, finance costs and depreciation do not describe it the way they describe other companies. The planner is not shown for lenders." };
  if (opts.name && /\b(insurance|assurance)\b/i.test(opts.name)) return { available: false, reason: "This is an insurer. Its income is premiums and investment income and its costs are mostly claims, so an operating margin, finance costs and depreciation do not describe it the way they describe other companies. The planner is not shown for insurers." };
  const periods = pl?.periods ?? [], rows = pl?.rows ?? {};
  const col = (k: string) => (rows[k] ?? []).map(num);
  const rev = col("revenue"), np = col("net_profit");
  const reported = periods.filter((_, i) => rev[i] != null);
  if (reported.length < 2) return { available: false, reason: reported.length ? `Only one reported year (${reported[0]}) is stored for this company. The planner needs at least two.` : "No reported yearly results are stored for this company yet." };

  const i = periods.length - 1, latest = periods[i];
  const at = (k: string) => col(k)[i] ?? null;
  for (const k of ["revenue", "operating_profit", "profit_before_tax", "net_profit"]) {
    if (at(k) == null) return { available: false, reason: `The ${ROW_WORDS[k]} for ${latest}, the latest reported year, is not stored, so the planner has no starting point.` };
  }
  const revenue = at("revenue") as number, operatingProfit = at("operating_profit") as number, pbt = at("profit_before_tax") as number, netProfit = at("net_profit") as number;
  if (revenue <= 0) return { available: false, reason: `Revenue for ${latest} was ${revenue === 0 ? "zero" : "below zero"}, so shares of revenue and a growth rate cannot be worked out.` };

  const notes: string[] = [];
  const orZero = (k: string, words: string) => { const v = at(k); if (v == null) { notes.push(`${words} is not reported for ${latest}; it is taken as zero.`); return 0; } return v; };
  const otherIncome = orZero("other_income", "Other income"), financeCosts = orZero("finance_costs", "Finance costs"), depreciation = orZero("depreciation", "Depreciation");
  const tax = at("tax"), exceptional = at("exceptional_items");

  // Revenue growth: the 3-year compound rate, else the latest year's change.
  const g3: Projection = project(pl ?? undefined, "revenue", 3), g1: Projection = project(pl ?? undefined, "revenue", 1);
  const g = g3.ok ? g3 : g1.ok ? g1 : null;
  let growth: GrowthBasis;
  if (g && g.ok) {
    const capped = Math.abs(g.rate) > GROWTH_CAP, rate = clamp(g.rate, -GROWTH_CAP, GROWTH_CAP);
    const what = g.span === 3 ? `3-year compound growth, ${g.from} to ${g.to}` : `1-year growth, ${g.from} to ${g.to}${g3.ok ? "" : " (3 years of figures are not available)"}`;
    growth = { span: g.span as 1 | 3, from: g.from, to: g.to, rawPct: g.rate, capped, text: `${what}: ${pts(rate)} a year${capped ? `, limited from ${pts(g.rate)}` : ""}` };
  } else {
    const why = !g1.ok ? g1.why : "";
    growth = { span: null, from: null, to: null, rawPct: null, capped: false, text: `No growth rate could be worked out (${why.replace(/\.$/, "")}); the planner starts at 0% a year.` };
  }
  const growthPct = growth.rawPct == null ? 0 : clamp(growth.rawPct, -GROWTH_CAP, GROWTH_CAP);

  // Tax rate on profit before tax.
  let taxPct: number, taxNote: string | null = null;
  if (pbt <= 0) { taxPct = TAX_LOSS; taxNote = `${latest} had ${pbt < 0 ? "a loss" : "no profit"} before tax, so no tax rate can be measured; ${TAX_LOSS}% is used, close to the usual Indian company rate.`; }
  else if (tax == null) { taxPct = TAX_LOSS; taxNote = `Tax is not reported for ${latest}; ${TAX_LOSS}% is used, close to the usual Indian company rate.`; }
  else {
    const raw = (tax / pbt) * 100;
    taxPct = clamp(raw, 0, TAX_MAX);
    if (raw !== taxPct) taxNote = `The ${latest} tax rate works out to ${pts(raw)}; it is kept within 0% to ${TAX_MAX}%, so ${pts(taxPct)} is used.`;
  }

  // Minority shareholders' share of profit after tax, held constant.
  let minorityPct = 0;
  const pat = tax == null ? null : pbt - tax;
  if (pat != null && pat !== 0 && Math.sign(pat) === Math.sign(netProfit)) {
    const raw = (1 - netProfit / pat) * 100;
    minorityPct = clamp(raw, 0, MINORITY_MAX);
    if (raw > MINORITY_MAX) notes.push(`The minorities' share works out to ${pts(raw)} of profit after tax; it is kept at ${MINORITY_MAX}%.`);
  }

  const otherIncomePct = (otherIncome / revenue) * 100, depreciationPct = (depreciation / revenue) * 100, marginPct = (operatingProfit / revenue) * 100;

  // Reconcile: the same formula on the latest year's own parts, against the reported net profit.
  const pbtParts = operatingProfit + otherIncome - financeCosts - depreciation;
  const computed = afterTax(pbtParts, taxPct) * (1 - minorityPct / 100);
  let reconcile: Reconcile | null = null;
  const diffPct = netProfit !== 0 ? ((computed - netProfit) / Math.abs(netProfit)) * 100 : computed === 0 ? 0 : Infinity;
  if (Math.abs(diffPct) > RECONCILE_TOL) {
    if (computed === 0 || netProfit === 0 || Math.sign(computed) !== Math.sign(netProfit)) {
      return { available: false, reason: `For ${latest} the company's parts (operating profit, other income, finance costs, depreciation, tax) add up to a net profit of ${cr(computed)}, but the reported net profit is ${cr(netProfit)}. One is a profit and the other a loss (or zero), so a planner built from these parts would not start from the company's figure.` };
    }
    reconcile = { computed, reported: netProfit, diffPct, scale: netProfit / computed };
  }

  const fc = project(pl ?? undefined, "finance_costs", 1);
  return {
    available: true, latest, future: futureYears(latest),
    base: { revenue, operatingProfit, otherIncome, financeCosts, depreciation, exceptional, pbt, tax, netProfit },
    otherIncomePct, depreciationPct, minorityPct,
    drivers: { growthPct, marginPct, financeChangePct: 0, taxPct },
    financeChangeLastPct: fc.ok ? fc.rate : null,
    growth, taxNote, reconcile, notes,
    history: periods.map((p, k) => ({ period: p, revenue: rev[k], netProfit: np[k] })),
  };
}

/** Keep a driver inside its slider; the margin's slider widens to the company's own figure. */
export function limitsFor(k: DriverKey, start?: Drivers): { min: number; max: number; step: number } {
  const l = LIMITS[k];
  if (k !== "marginPct" || !start) return l;
  return { ...l, min: Math.min(l.min, Math.floor(start.marginPct)), max: Math.max(l.max, Math.ceil(start.marginPct)) };
}
export const clampDriver = (k: DriverKey, v: number, start?: Drivers) => { const l = limitsFor(k, start); return clamp(v, l.min, l.max); };

/** The three cases. Middle is the company's own figures; Lower and Higher move growth, margin and finance costs the same way for every company
 *  (the preset idea of the scenario dashboard, adapted: there revenue growth and a cost ratio moved; here growth, operating margin and finance costs). */
export function presets(d: Drivers): Record<CaseKey, Drivers> {
  const c = (x: Drivers): Drivers => ({ growthPct: clampDriver("growthPct", x.growthPct, d), marginPct: clampDriver("marginPct", x.marginPct, d), financeChangePct: clampDriver("financeChangePct", x.financeChangePct, d), taxPct: clampDriver("taxPct", x.taxPct, d) });
  return {
    lower: c({ ...d, growthPct: d.growthPct - 5, marginPct: d.marginPct - 2, financeChangePct: d.financeChangePct + 10 }),
    middle: c(d),
    higher: c({ ...d, growthPct: d.growthPct + 5, marginPct: d.marginPct + 1, financeChangePct: d.financeChangePct - 5 }),
  };
}

/** Years 1..5 for one set of drivers. Net profit is multiplied by the reconcile scale when the parts missed the reported figure. */
export function projectCase(s: Start, d: Drivers): YearOut[] {
  const out: YearOut[] = [];
  let revenue = s.base.revenue, financeCosts = s.base.financeCosts;
  const scale = s.reconcile?.scale ?? 1;
  for (const period of s.future) {
    revenue = revenue * (1 + d.growthPct / 100);
    financeCosts = financeCosts * (1 + d.financeChangePct / 100);
    const operatingProfit = revenue * (d.marginPct / 100), otherIncome = revenue * (s.otherIncomePct / 100), depreciation = revenue * (s.depreciationPct / 100);
    const pbt = operatingProfit + otherIncome - financeCosts - depreciation;
    const tax = pbt > 0 ? pbt * (d.taxPct / 100) : 0;
    const netProfit = (pbt - tax) * (1 - s.minorityPct / 100) * scale;
    out.push({ period, revenue, operatingProfit, otherIncome, depreciation, financeCosts, pbt, tax, netProfit });
  }
  return out;
}

/** True when a case's drivers differ from where it started. */
export const edited = (a: Drivers, b: Drivers) => (Object.keys(a) as DriverKey[]).some((k) => Math.abs(a[k] - b[k]) > 1e-9);

/** The reconcile message, word for word. */
export const reconcileText = (r: Reconcile) =>
  `These components add up to ${cr(r.computed)}; the reported net profit is ${cr(r.reported)} (difference ${pts(r.diffPct)}), so the starting point is scaled to the reported figure.`;
