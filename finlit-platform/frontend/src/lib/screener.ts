// Shared by the Screener and Company comparison pages: one row per company, filtered and compared in the browser.
import { useMemo } from "react";
import { useQuery } from "@tanstack/react-query";
import { apiGet, apiSend } from "./api";
import { MINUS, cr, nf } from "./format";

/** FinLit Prism figures on a row (Gold; null when locked, not stored yet or not calculated). prism_state "stored" means a rating row exists, "none" that none does, "error" that the ratings could not be read (task #621 rework). */
export type PrismFields = {
  prism_state?: "stored" | "none" | "error" | null; prism_final?: number | null; prism_label?: string | null; prism_status?: string | null; prism_at?: string | null;
  prism_fundamental?: number | null; prism_valuation?: number | null; prism_quality?: number | null; prism_risk?: number | null;
  prism_st?: string | null; prism_lt?: string | null; prism_st_score?: number | null; prism_lt_score?: number | null; prism_tech_at?: string | null;
};
export type PrismCoverage = { rated: number; provisional: number; not_rated: number; stored: number; total: number; as_of?: string | null; per_night?: number };
export type Row = PrismFields & {
  /** the day a listing stopped trading; it stays in the list so its code can be looked up (backend screener/trading.py mark) */ not_trading?: string | null;
  symbol: string; name: string | null; sector: string | null; sample?: boolean; scored?: boolean;
  /** NSE's sector (12) and industry (59), as the Stock screener files a company; null when it is in neither list. */ nse_sector?: string | null; nse_industry?: string | null;
  /** Task #258 (SHARED §1): NSE's macro sector (12), sector (22) and industry (59) from the stored classification; null when not classified. */ cls_macro?: string | null; cls_sector?: string | null; cls_industry?: string | null;
  overall: number | null; band: string | null;
  pillar_quality: number | null; pillar_growth: number | null; pillar_profitability: number | null; pillar_balance: number | null; pillar_technical: number | null;
  price: number | null; market_cap: number | null; pe: number | null; pb: number | null; roe: number | null; roce: number | null;
  dividend_yield: number | null; debt_to_equity: number | null; sales_cagr: number | null; profit_cagr: number | null;
  operating_margin: number | null; change_pct: number | null; return_1m: number | null; return_1y: number | null;
};
/** Fields of the retired overall score that the universe still carries until the data change (task #283): never a filter, a column or a quick screen. */
export type RetiredKey = "overall" | "pillar_quality" | "pillar_growth" | "pillar_profitability" | "pillar_balance" | "pillar_technical";
export type NumKey = Exclude<keyof Row, "symbol" | "not_trading" | "name" | "sector" | "nse_sector" | "nse_industry" | "cls_macro" | "cls_sector" | "cls_industry" | "sample" | "band" | "scored" | RetiredKey | keyof PrismFields>;

export function useUniverse(enabled = true) {
  return useQuery({
    queryKey: ["universe"], staleTime: 300_000, retry: 1, enabled,
    queryFn: async () => {
      const d = await apiGet<{ rows: Row[]; sample?: boolean; as_of?: string | null; prism?: PrismCoverage | null; listed?: number }>("/api/screener/universe");
      const rows: Row[] = d.rows.map((r) => ({ ...r, name: r.name || r.symbol }));
      // listed: how many companies, the screener's own count (task #542: Company report said 5,857 rows where the screener said 5,852 companies)
      return { rows, sample: !!d.sample || rows.some((r) => r.sample), asOf: d.as_of ?? null, prism: d.prism ?? null, listed: d.listed ?? rows.length };
    },
  });
}

/** The same rows for the named companies only (task #929): a page of a member's shares does not wait for the 5 MB list of every company. */
export const ROWS_MAX = 2500;
export async function rowsFor(symbols: string[]): Promise<Row[]> {
  const list = [...new Set(symbols.map((s) => s.toUpperCase()))].sort().slice(0, ROWS_MAX);
  if (!list.length) return [];
  return (await apiSend<{ rows: Row[] }>("POST", "/api/screener/rows", { symbols: list })).rows.map((r) => ({ ...r, name: r.name || r.symbol }));
}
export function useRowsFor(symbols: string[], enabled = true) {
  const key = useMemo(() => [...new Set(symbols)].sort().join(","), [symbols]);
  return useQuery({ queryKey: ["universe-rows", key], staleTime: 300_000, retry: 1, enabled: enabled && !!key, queryFn: () => rowsFor(key.split(",")) });
}

export type Metric = {
  key: NumKey; label: string; short: string; unit: "x" | "%" | "₹" | "Cr" | "pts" | ""; better: "higher" | "lower" | "none";
  say: string; model?: boolean; digits?: number;
};
export const METRICS: Record<NumKey, Metric> = {
  market_cap: { key: "market_cap", label: "Market cap", short: "Mkt cap", unit: "Cr", better: "none", say: "What the whole company is worth on the stock market." },
  price: { key: "price", label: "Share price", short: "Price", unit: "₹", better: "none", say: "Latest traded price of one share." },
  change_pct: { key: "change_pct", label: "1-day change", short: "1D", unit: "%", better: "higher", say: "How the price moved today.", digits: 1 },
  return_1m: { key: "return_1m", label: "1-month return", short: "1M", unit: "%", better: "higher", say: "Price change over the last month.", digits: 1 },
  return_1y: { key: "return_1y", label: "1-year return", short: "1Y", unit: "%", better: "higher", say: "Price change over the last year.", digits: 1 },
  pe: { key: "pe", label: "P/E ratio", short: "P/E", unit: "x", better: "lower", say: "Rupees you pay for each rupee of yearly profit: market value over the last four quarters' net profit attributable to shareholders, consolidated where the company reports it.", digits: 1 },
  pb: { key: "pb", label: "P/B ratio", short: "P/B", unit: "x", better: "lower", say: "Price compared with what the books say the company owns.", digits: 2 },
  dividend_yield: { key: "dividend_yield", label: "Dividend yield", short: "Div. yield", unit: "%", better: "higher", say: "Yearly cash dividend for every ₹100 invested.", digits: 2 },
  roe: { key: "roe", label: "Return on equity", short: "ROE", unit: "%", better: "higher", say: "Profit earned on shareholders' money.", digits: 1 },
  roce: { key: "roce", label: "Return on capital", short: "ROCE", unit: "%", better: "higher", say: "Profit earned on all the money used in the business.", digits: 1 },
  operating_margin: { key: "operating_margin", label: "Operating margin", short: "Op. margin", unit: "%", better: "higher", say: "Profit from the core business out of every ₹100 of sales.", digits: 1 },
  sales_cagr: { key: "sales_cagr", label: "Sales growth (5Y a year)", short: "Sales CAGR", unit: "%", better: "higher", say: "How fast sales have grown each year over five years.", digits: 1 },
  profit_cagr: { key: "profit_cagr", label: "Profit growth (5Y a year)", short: "Profit CAGR", unit: "%", better: "higher", say: "How fast profit has grown each year over five years.", digits: 1 },
  debt_to_equity: { key: "debt_to_equity", label: "Debt to equity", short: "Debt/Equity", unit: "x", better: "lower", say: "Rupees owed for every rupee of owners' money.", digits: 2 },
};

export function fmt(m: Metric, v: number | null | undefined): string {
  if (v == null || Number.isNaN(v)) return "—";
  const d = m.digits ?? 2, sign = v < 0 ? MINUS : "";
  switch (m.unit) {
    case "Cr": return sign + "₹" + cr(Math.abs(v)) + " Cr";
    case "₹": return sign + "₹" + nf(v, 2);
    case "%": return (v > 0 && (m.key === "change_pct" || m.key.startsWith("return")) ? "+" : sign) + nf(v, d) + "%";
    case "x": return sign + nf(v, d) + "×";
    default: return sign + nf(v, d);
  }
}

/* ---------------- filter catalogue ---------------- */
export type FilterDef = { key: NumKey; group: string; step?: number; hint?: string };
export type Group = { id: string; label: string; model?: boolean; filters: FilterDef[] };
export const GROUPS: Group[] = [
  { id: "size", label: "Size & Price", filters: [{ key: "market_cap", group: "size", step: 1000, hint: "₹ Cr" }, { key: "price", group: "size", step: 50, hint: "₹" }] },
  { id: "returns", label: "Returns", filters: [{ key: "change_pct", group: "returns", step: 0.5, hint: "%" }, { key: "return_1m", group: "returns", step: 1, hint: "%" }, { key: "return_1y", group: "returns", step: 5, hint: "%" }] },
  { id: "valuation", label: "Valuation", filters: [{ key: "pe", group: "valuation", step: 1, hint: "×" }, { key: "pb", group: "valuation", step: 0.5, hint: "×" }, { key: "dividend_yield", group: "valuation", step: 0.25, hint: "%" }] },
  { id: "profit", label: "Profitability", filters: [{ key: "roe", group: "profit", step: 1, hint: "%" }, { key: "roce", group: "profit", step: 1, hint: "%" }, { key: "operating_margin", group: "profit", step: 1, hint: "%" }] },
  { id: "growth", label: "Growth", filters: [{ key: "sales_cagr", group: "growth", step: 1, hint: "%" }, { key: "profit_cagr", group: "growth", step: 1, hint: "%" }] },
  { id: "health", label: "Financial Health", filters: [{ key: "debt_to_equity", group: "health", step: 0.1, hint: "×" }] },
  { id: "sector", label: "Sector", filters: [] },
];

export type Range = { min?: number; max?: number };
export type State = { ranges: Partial<Record<NumKey, Range>>; sectors: string[]; bands: string[] };
export const EMPTY: State = { ranges: {}, sectors: [], bands: [] };

export function applyFilters(rows: Row[], f: State): Row[] {
  return rows.filter((r) => {
    for (const k in f.ranges) {
      const rg = f.ranges[k as NumKey]!, v = r[k as NumKey];
      if (rg.min == null && rg.max == null) continue;
      if (v == null) return false;
      if (rg.min != null && v < rg.min) return false;
      if (rg.max != null && v > rg.max) return false;
    }
    if (f.sectors.length && (!r.sector || !f.sectors.includes(r.sector))) return false;
    if (f.bands.length && (!r.band || !f.bands.includes(r.band))) return false;
    return true;
  });
}
export const activeCount = (f: State) => Object.values(f.ranges).filter((r) => r && (r.min != null || r.max != null)).length + (f.sectors.length ? 1 : 0) + (f.bands.length ? 1 : 0);

export type Quick = { id: string; label: string; says: string; model?: boolean; state: State };
const q = (ranges: State["ranges"], extra: Partial<State> = {}): State => ({ ...EMPTY, ranges, ...extra });
export const QUICK: Quick[] = [
  { id: "large", label: "Large, established companies", says: "Market cap above ₹1,00,000 Cr", state: q({ market_cap: { min: 100000 } }) },
  { id: "lowdebt", label: "Low debt", says: "Debt to equity below 0.5×", state: q({ debt_to_equity: { max: 0.5 } }) },
  { id: "div", label: "Dividend payers", says: "Dividend yield above 2%", state: q({ dividend_yield: { min: 2 } }) },
  { id: "value", label: "Value picks", says: "P/E under 15× and P/B under 2×", state: q({ pe: { max: 15 }, pb: { max: 2 } }) },
  { id: "roe", label: "High return on equity", says: "ROE above 15%", state: q({ roe: { min: 15 } }) },
];

/* ---------------- distribution helpers (how a company sits against every other company) ---------------- */
export type Dist = { sorted: number[]; p10: number; p50: number; p90: number; min: number; max: number };
export function distOf(rows: Row[], k: NumKey): Dist | null {
  const sorted = rows.map((r) => r[k]).filter((v): v is number => v != null).sort((a, b) => a - b);
  if (sorted.length < 5) return null;
  const at = (p: number) => sorted[Math.min(sorted.length - 1, Math.floor(p * (sorted.length - 1)))];
  return { sorted, p10: at(0.1), p50: at(0.5), p90: at(0.9), min: sorted[0], max: sorted[sorted.length - 1] };
}
/** 0–100: share of companies this value beats (direction-aware). null where "better" has no meaning. */
export function percentile(d: Dist | null, k: NumKey, v: number | null | undefined): number | null {
  const m = METRICS[k];
  if (!d || v == null || m.better === "none") return null;
  const worse = d.sorted.filter((x) => (m.better === "higher" ? x < v : x > v)).length;
  return Math.round((worse / d.sorted.length) * 100);
}
