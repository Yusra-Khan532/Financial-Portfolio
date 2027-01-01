// The Silver/Gold screener: types, URL state, ready-made screens and number formatting. Filtering itself happens on the server.
import { keepPreviousData, useQuery } from "@tanstack/react-query";
import { apiGet, apiSend, type ApiError } from "./api";
import { MINUS, cr, dateIN, nf } from "./format";
import type { Plan } from "./ui";
import { migrateSmall } from "./sizeMigration";
import { afterDot } from "./dots";

export type MetricInfo = { key: string; label: string; unit: string; better: "higher" | "lower" | "none"; tier: Plan; say: string; digits: number; locked: boolean;
  /** A score's fixed scale (task #144): 0 to 100, or -100 to +100 for the two technical views; the From and To boxes stay inside it. */ scale?: [number, number] | null;
  /** Custom ratio (task #64, CR-2): whether the figure may be divided, and its unit family. */ ratioable?: boolean; family?: "cr" | "per_share" | "shares" | "people" | null;
  stats: { min: number; p10: number; p50: number; p90: number; max: number; n: number; lo?: number; hi?: number; hist?: number[];
    // the Stock screener's rule cards (task #64, file 04): quartiles, and 30 bars from the 5th to the 95th percentile, on a log scale for long-tailed figures
    p5?: number; p25?: number; p75?: number; p95?: number; scale?: "log" | "linear"; hist30?: number[] } | null;
  hidden?: boolean; variants?: Record<string, string> | null;
  /** Phase 2 pack 05 (switch p2_checks): one of the three accounting checks (shown in Columns, though `hidden` from the filter lists). */ p2?: boolean };
export type GroupInfo = { id: string; label: string; tier: Plan; metrics: MetricInfo[] };
export type Catalog = {
  plan: Plan; total: number; withReport: number; updatedAt: string; pricesAt?: string | null; scoresAt?: string | null; groups: GroupInfo[]; sectors: { name: string; n: number }[]; industries: { name: string; sector: string | null; nseSector?: string | null; n: number }[];
  /** Task #259 (pack 03 §3): NSE's 12 macro sectors and 22 sectors, for the linked Macro sector · Sector · Industry lists. */
  macros?: { name: string; n: number }[]; nseSectors?: { name: string; macro: string | null; n: number }[];
  indices: { code: string; label: string; n: number }[]; caps: { name: string; n: number }[]; bands: { key: string; label: string; locked: boolean; n?: number }[];
  limits: { rows: number | null; export: boolean }; defaultColumns: string[];
  bandModel?: "prism";   // the rating chips are on FinLit Prism (task #283: the only company score; locked below Gold)
  standardColumns?: string[];   // the columns the Stock screener opens with, only those the visitor's plan shows: price, 1-day change, market cap, P/E, ROE and 1-year return, and for Gold the two technical views (tasks #660, #141)
  /** Phase 2 pack 05: true when the accounting checks are shown to this reader (the switch is on, or an administrator). */
  p2Checks?: boolean;
};
export type Range = { min?: number; max?: number };
export type PState = {
  ranges: Record<string, Range>; sectors: string[]; industries: string[]; indices: string[]; caps: string[]; bands: string[];
  /** Task #259: NSE macro sectors (12) and sectors (22) picked; AND across the levels with `industries`, OR inside each list. */
  macros?: string[]; nsectors?: string[];
  sort?: string; dir?: "asc" | "desc"; cols?: string[];
  model?: string;   // (older links) one ready-made screen on FinLit Prism: read as `on: [model]`
  on?: string[];    // the ready-made screens that are on (task #64 P-4): they stack, each adding its rules to the reader's; a company must pass all of them
  mine?: string[];  // filters a screen set that the reader then changed: they are the reader's own, and no screen touches them any more
};
export const EMPTY: PState = { ranges: {}, sectors: [], industries: [], indices: [], caps: [], bands: [], macros: [], nsectors: [] };
export type ResultRow = { symbol: string; name: string; sector: string | null; cap: string | null; band: string | null; pband?: string | null; full?: boolean; v: Record<string, number | null>; r?: Record<string, number | null> };
export type FunnelStep = { key: string; before: number; after: number; missing: number };
/** Task #259 (SHARED §1): companies per option under every other filter set (the option's own level left out). */
export type Facets = { macro: Record<string, number>; nsector: Record<string, number>; industry: Record<string, number> };
export type Result = { total: number; offset: number; limit: number; capped: boolean; columns: string[]; rows: ResultRow[]; took: number; funnel?: FunnelStep[]; facets?: Facets };

export const norm = (s: Partial<PState> | undefined): PState => {
  const out: PState = { ...EMPTY, ...(s || {}), ranges: { ...(s?.ranges || {}) }, macros: [...(s?.macros ?? [])], nsectors: [...(s?.nsectors ?? [])] };
  if (out.model) { out.on = [...new Set([...(out.on ?? []), out.model])]; delete out.model; }
  return out;
};
export const activeCount = (s: PState) => (s.on?.length ?? 0) + (s.model ? 1 : 0) + Object.values(s.ranges).filter((r) => r && (r.min != null || r.max != null)).length + (s.sectors.length || s.industries.length ? 1 : 0)   // one Industry filter (the industry list; a sector picked from an older link is part of it, task #74)
  + (s.macros?.length ? 1 : 0) + (s.nsectors?.length ? 1 : 0)   // task #259: Macro sector and Sector are a rule each, like Industry
  + (s.indices.length ? 1 : 0) + (s.caps.length ? 1 : 0) + (s.bands.length ? 1 : 0);

/** A ratio the member builds from two screener figures (task #61): `num` divided by `den`, optionally limited to a range. Kept in this browser; the server works it out per company. */
export type CustomRatio = { id: string; name: string; num: string; den: string; op: "gt" | "lt" | "between" | "none"; a?: number; b?: number;
  /** Shown as a percentage (the value x 100, a range in percent) or as times (task #64, CR-3). An older ratio without it is times. */ show?: "pct" | "times" };
export const MAX_RATIOS = 3;
export const ratioRange = (r: CustomRatio): Range => (r.op === "gt" && r.a != null ? { min: r.a } : r.op === "lt" && r.a != null ? { max: r.a } : r.op === "between" && r.a != null && r.b != null ? { min: Math.min(r.a, r.b), max: Math.max(r.a, r.b) } : {});
export const ratioLabel = (r: CustomRatio): string => r.name.trim() || "Custom ratio";
const RKEY = "finlit.screener.ratios";
export const loadRatios = (): CustomRatio[] => { try { const v = JSON.parse(localStorage.getItem(RKEY) || "[]"); return Array.isArray(v) ? v.filter((x) => x && /^r[0-9]$/.test(x.id) && typeof x.num === "string" && typeof x.den === "string").slice(0, MAX_RATIOS) : []; } catch { return []; } };
export const saveRatios = (v: CustomRatio[]) => { try { localStorage.setItem(RKEY, JSON.stringify(v)); } catch { /* private window: lasts for this visit */ } };

/** The ratios in the page address (`cr`): a compact JSON list. Null when absent or unreadable (the page then uses the ones kept in this browser). */
export const encodeRatios = (v: CustomRatio[]): string => JSON.stringify(v.map((r) => [r.id, r.num, r.den, r.show ?? "times", r.op, r.a ?? null, r.b ?? null, r.name]));
export function decodeRatios(s: string | null): CustomRatio[] | null {
  if (!s) return null;
  try {
    const v = JSON.parse(s);
    if (!Array.isArray(v)) return null;
    return v.filter((x) => Array.isArray(x) && /^r[0-9]$/.test(x[0]) && typeof x[1] === "string" && typeof x[2] === "string" && ["gt", "lt", "between", "none"].includes(x[4])).slice(0, MAX_RATIOS)
      .map((x) => ({ id: x[0], num: x[1], den: x[2], show: x[3] === "pct" ? "pct" : "times", op: x[4], ...(typeof x[5] === "number" ? { a: x[5] } : {}), ...(typeof x[6] === "number" ? { b: x[6] } : {}), name: String(x[7] ?? "").slice(0, 40) }));
  } catch { return null; }
}

/** Ratios the member saved by name (task #61, "Save ratio" / "Saved ratios"): kept in this browser, at most 20, each without an id (an id is given when it is added to the screen). */
export type SavedRatio = Omit<CustomRatio, "id">;
const SKEY = "finlit.screener.savedRatios";
export const MAX_SAVED = 20;
export const loadSavedRatios = (): SavedRatio[] => { try { const v = JSON.parse(localStorage.getItem(SKEY) || "[]"); return Array.isArray(v) ? v.filter((x) => x && typeof x.num === "string" && typeof x.den === "string" && ["gt", "lt", "between", "none"].includes(x.op)).slice(0, MAX_SAVED) : []; } catch { return []; } };
export const storeSavedRatios = (v: SavedRatio[]) => { try { localStorage.setItem(SKEY, JSON.stringify(v.slice(0, MAX_SAVED))); } catch { /* private window: lasts for this visit */ } };

export const toBody = (s: PState & { models?: string[] }, sort: { key: string; dir: "asc" | "desc" }, columns: string[], q: string, offset: number, limit: number, ratios: CustomRatio[] = []) => ({
  ...(ratios.length ? { ratios: ratios.map((r) => ({ id: r.id, num: r.num, den: r.den, show: r.show ?? "times", name: r.name.slice(0, 40), ...ratioRange(r) })) } : {}),
  filters: Object.fromEntries(Object.entries(s.ranges).filter(([, r]) => r && (r.min != null || r.max != null))),
  cats: { sector: s.sectors, macro: s.macros ?? [], nsector: s.nsectors ?? [], industry: s.industries, index: s.indices, cap: s.caps, band: s.bands }, q, sort, columns, offset, limit, funnel: true,
  ...(s.models?.length ? { model_screens: s.models } : s.model ? { model_screens: [s.model] } : {}),
});

/** The screen that runs: the reader's own rules with every ready-made screen that is on stacked on top (task #64 P-4). Where two set the same filter, the
 *  stricter range applies (the overlap); a screen never loosens a reader's rule; a filter the reader took over (`mine`) is left to the reader. Sizes and rating
 *  words narrow the same way (a company must pass all). Screens on the plan's score go to the server by id, their cut-offs never reach the page. */
export type Stacked = PState & { models: string[]; setBy: Record<string, string[]> };
export function stack(s: PState, screens: ReadyScreen[] | undefined): Stacked {
  const on = (s.on ?? []).map((id) => screens?.find((x) => x.id === id)).filter((x): x is ReadyScreen => !!x);
  const ranges: Record<string, Range> = { ...s.ranges }, setBy: Record<string, string[]> = {}, mine = new Set(s.mine ?? []);
  let caps = s.caps, bands = s.bands;
  const models: string[] = [];
  const meet = (a: string[], b: string[]) => (!a.length ? b : !b.length ? a : a.filter((x) => b.includes(x)));
  for (const sc of on) {
    if (!sc.state) { models.push(sc.id); continue; }
    for (const [k, r] of Object.entries(sc.state.ranges ?? {})) {
      if (mine.has(k)) continue;
      const cur = ranges[k];
      const lo = [cur?.min, r.min].filter((x): x is number => x != null), hi = [cur?.max, r.max].filter((x): x is number => x != null);
      ranges[k] = { ...(lo.length ? { min: Math.max(...lo) } : {}), ...(hi.length ? { max: Math.min(...hi) } : {}) };
      (setBy[k] ??= []).push(sc.label);
    }
    if (sc.state.caps?.length) caps = meet(caps, sc.state.caps);
    if (sc.state.bands?.length) bands = meet(bands, sc.state.bands);
  }
  return { ...s, ranges, caps, bands, models, setBy };
}

/** Shareable link: the whole screen packed into one `s=` parameter. */
export const encodeState = (s: PState, sort: string, dir: string): string => {
  const o: Record<string, unknown> = {};
  if (Object.keys(s.ranges).length) o.r = s.ranges;
  (["sectors", "industries", "indices", "caps", "bands"] as const).forEach((k) => s[k].length && (o[k[0] + (k === "industries" ? "n" : k === "indices" ? "x" : "")] = s[k]));
  if (s.macros?.length) o.ma = s.macros;     // task #259: kept in the link, so a screen can be saved and shared
  if (s.nsectors?.length) o.ns = s.nsectors;
  if (s.on?.length) o.on = s.on;
  if (s.mine?.length) o.mn = s.mine;
  if (s.caps.includes("Small")) o.z = 4;   // task #262: a "Small" written under the four sizes; without the marker a link's Small is an old one (now Micro)
  if (sort !== "market_cap" || dir !== "desc") o.o = [sort, dir];
  return Object.keys(o).length ? btoa(unescape(encodeURIComponent(JSON.stringify(o)))).replace(/\+/g, "-").replace(/\//g, "_").replace(/=+$/, "") : "";
};
/** `moved`: the link is from before 20 Nov 2026 and its size "Small" (below ₹10,000 Cr then) was read as Micro (task #262). */
export const decodeState = (raw: string | null): { state: PState; sort?: string; dir?: "asc" | "desc"; moved?: true } => {
  if (!raw) return { state: EMPTY };
  try {
    const o = JSON.parse(decodeURIComponent(escape(atob(raw.replace(/-/g, "+").replace(/_/g, "/")))));
    const arr = (v: unknown) => (Array.isArray(v) ? v.filter((x) => typeof x === "string").slice(0, 60) : []);
    const ranges: Record<string, Range> = {};
    for (const [k, v] of Object.entries((o.r || {}) as Record<string, Range>)) if (/^[a-z0-9_]{2,40}$/.test(k) && v && typeof v === "object") ranges[k] = { min: typeof v.min === "number" ? v.min : undefined, max: typeof v.max === "number" ? v.max : undefined };
    return { state: { ranges, sectors: arr(o.s), industries: arr(o.in ?? o.sn), indices: arr(o.ix ?? o.sx), caps: o.z === 4 ? arr(o.c) : migrateSmall(arr(o.c)), bands: arr(o.b), macros: arr(o.ma), nsectors: arr(o.ns), ...(typeof o.m === "string" && /^[a-z_]{2,40}$/.test(o.m) ? { on: [o.m] } : {}), ...(Array.isArray(o.on) ? { on: arr(o.on).filter((x) => /^[a-z_]{2,40}$/.test(x)) } : {}), ...(Array.isArray(o.mn) ? { mine: arr(o.mn) } : {}) }, sort: typeof o.o?.[0] === "string" ? o.o[0] : undefined, dir: o.o?.[1] === "asc" ? "asc" : "desc", ...(o.z !== 4 && arr(o.c).includes("Small") ? { moved: true as const } : {}) };
  } catch { return { state: EMPTY }; }
};

/** One ready-made screen of the Stock screener (task #64, file 04), as the server sends it: a metric screen's rules come in `state`; a screen on the FinLit model has none. */
export type ReadyScreen = { id: string; label: string; says: string; tier: Plan; group: "everyday" | "silver" | "model"; count: number | null; state?: Partial<PState> };
export const useReady = () => useQuery<{ asOf: string; total: number; screens: ReadyScreen[] }, ApiError>({ queryKey: ["screener-ready"], queryFn: () => apiGet("/api/screener/ready"), staleTime: 300_000, retry: 1 });
/** The columns the table opens with (task #660: six everyday figures) that the visitor's plan shows, else the older default set. */
export const standardColumns = (cat: Pick<Catalog, "defaultColumns" | "groups" | "standardColumns"> | undefined): string[] =>
  !cat ? [] : cat.standardColumns?.length ? defaultColumns({ ...cat, defaultColumns: cat.standardColumns }) : defaultColumns(cat);

export const useCatalog = () => useQuery<Catalog, ApiError>({ queryKey: ["screener-catalog"], queryFn: () => apiGet<Catalog>("/api/screener/catalog"), staleTime: 300_000, retry: 1 });
export const useScreen = (body: ReturnType<typeof toBody>, enabled: boolean) => useQuery<Result, ApiError>({
  queryKey: ["screener-query", body], queryFn: () => apiSend<Result>("POST", "/api/screener/query", body), enabled, placeholderData: keepPreviousData, staleTime: 60_000,
  retry: (n, e) => e.status >= 500 && n < 1,
});

/** Default columns: only the server's own (market cap and share price) beside the company name, and nothing else (task #41). A filter the visitor sets adds
 *  its own column (see tableColumns), and the Columns menu offers every other column. */
export function defaultColumns(cat: Pick<Catalog, "defaultColumns" | "groups"> | undefined): string[] {
  if (!cat) return [];
  const open = new Set(cat.groups.flatMap((g) => g.metrics.filter((m) => !m.locked).map((m) => m.key)));
  return cat.defaultColumns.filter((k, i, a) => open.has(k) && a.indexOf(k) === i);
}
/** The column a chosen filter chip shows: its own, or the one for the period tab (Now / 3Y / 5Y / 7Y) it sits on. Locked metrics show nothing. */
export function chipColumn(m: MetricInfo | undefined, period: string | undefined, byKey: Map<string, MetricInfo>): string | null {
  if (!m) return null;
  const key = m.variants ? m.variants[period && m.variants[period] ? period : "now"] : m.key, c = byKey.get(key) ?? m;
  return c.locked ? null : key;
}
/** The first period tab that already has a range, else Now. */
export const firstPeriod = (m: MetricInfo, ranges: Record<string, Range>): string => (m.variants ? Object.entries(m.variants).find(([, k]) => ranges[k])?.[0] : undefined) ?? "now";
/** Columns the table shows: the visitor's own (or the defaults), then one for every filter range and every chosen chip. */
export function tableColumns(base: string[], ranges: Record<string, Range>, chips: (string | null)[], known: (k: string) => boolean): string[] {
  const extra = [...Object.keys(ranges), ...chips.filter((k): k is string => !!k)].filter((k) => !base.includes(k) && known(k));
  return [...base, ...extra].filter((k, i, a) => a.indexOf(k) === i).slice(0, 40);
}
const COLS_KEY = "finlit.screener.cols";
export const loadCols = (): string[] | null => { try { const v = JSON.parse(localStorage.getItem(COLS_KEY) || "null"); return Array.isArray(v) && v.length && v.every((x) => typeof x === "string") ? v.slice(0, 40) : null; } catch { return null; } };
export const storeCols = (c: string[] | null) => { try { if (c) localStorage.setItem(COLS_KEY, JSON.stringify(c)); else localStorage.removeItem(COLS_KEY); } catch { /* private mode */ } };
/** Why a cell is empty, for its tooltip. */
export function emptyReason(k: string, full: boolean | undefined): string {
  if (full === false) return "No financial report loaded yet for this company.";
  const avg = /^(pe|pb|ps)_avg_(\d)y$/.exec(k);
  if (avg) return `No ${avg[2]}-year history: needs ${avg[2]} years of ${avg[1] === "pe" ? "positive earnings" : avg[1] === "pb" ? "book value" : "sales"}.`;
  if (k === "pe") return "Loss-making: P/E not meaningful.";
  if (k === "pb") return "Negative or missing book value: P/B not meaningful.";
  return "Not reported for this company.";
}

export const UNIT_SUFFIX: Record<string, string> = { "%": "%", x: "×", d: " d", pts: "", n: "", flag: "", Cr: "", Rs: "" };
export function fmtMetric(m: Pick<MetricInfo, "unit" | "digits" | "key">, v: number | null | undefined): string {
  if (v == null || Number.isNaN(v)) return MINUS;
  const sign = v < 0 ? MINUS : "";
  switch (m.unit) {
    case "Cr": return sign + "₹" + cr(Math.abs(v)) + " Cr";
    case "Rs": return sign + "₹" + nf(Math.abs(v), m.digits);
    case "%": return (v > 0 && /^(ret_|.*_chg_|.*_vs_|.*_yoy|.*_qoq|opm_change|dps_cagr|.*cagr)/.test(m.key) ? "+" : sign) + nf(Math.abs(v), m.digits) + "%";
    case "x": return sign + nf(Math.abs(v), m.digits) + "×";
    case "d": return nf(v, 0) + " d";
    case "flag": return v >= 1 ? "Yes" : "No";
    case "pts": return (v > 0 && /_chg_|change/.test(m.key) ? "+" : sign) + nf(Math.abs(v), m.digits);
    default: return sign + nf(Math.abs(v), m.digits);
  }
}

export type Ready = { id: string; label: string; says: string; tier: Plan; state: Partial<PState> };
const r = (o: Record<string, Range>): Partial<PState> => ({ ranges: o });
export const READY: Ready[] = [
  { id: "large", label: "Large, established companies", says: "Market cap above ₹1,00,000 Cr", tier: "basic", state: r({ market_cap: { min: 100000 } }) },
  { id: "lowdebt", label: "Low debt", says: "Debt to equity below 0.5×", tier: "basic", state: r({ debt_to_equity: { max: 0.5 } }) },
  { id: "div", label: "Dividend payers", says: "Dividend yield above 2%", tier: "basic", state: r({ dividend_yield: { min: 2 } }) },
  { id: "value", label: "Value picks", says: "P/E under 15× and P/B under 2×", tier: "silver", state: r({ pe: { min: 0.1, max: 15 }, pb: { min: 0.1, max: 2 } }) },
  { id: "roe", label: "High return on equity", says: "ROE above 15% and ROCE above 15%", tier: "basic", state: r({ roe: { min: 15 }, roce: { min: 15 } }) },
  { id: "garp", label: "Growth at a fair price", says: "PEG under 1.5, profit growth 5Y above 15%, ROE above 15%", tier: "silver", state: r({ peg: { min: 0.01, max: 1.5 }, profit_cagr_5y: { min: 15 }, roe: { min: 15 } }) },
  { id: "cheap_own", label: "Cheap against its own history", says: "P/E at least 15% below its own average, profit still growing", tier: "silver", state: r({ pe_vs_median_5y: { max: -15 }, profit_growth: { min: 0 }, pe: { min: 0.1 } }) },
  { id: "cheap_sector", label: "Cheaper than its sector", says: "P/E 20% below the sector median with ROE above 12%", tier: "silver", state: r({ pe_vs_sector: { max: -20 }, roe: { min: 12 } }) },
  { id: "netcash", label: "Net cash balance sheet", says: "More cash and investments than debt, interest cover above 5×", tier: "silver", state: r({ net_debt: { max: 0 }, interest_coverage: { min: 5 } }) },
  { id: "cashrich", label: "Profits backed by cash", says: "Operating cash above 90% of profit, free cash flow positive", tier: "silver", state: r({ cfo_to_pat: { min: 90 }, fcf: { min: 0.01 }, net_profit: { min: 0.01 } }) },
  { id: "compounder", label: "Steady compounders", says: "Sales and profit growth above 12% for 5 years, ROCE above 15%", tier: "silver", state: r({ sales_cagr_5y: { min: 12 }, profit_cagr_5y: { min: 12 }, roce: { min: 15 } }) },
  { id: "surge", label: "Quarterly profit surge", says: "Profit up 25%+ on last year's quarter, sales also rising", tier: "silver", state: r({ q_profit_yoy: { min: 25 }, q_sales_yoy: { min: 5 } }) },
  { id: "steadyq", label: "Four strong quarters", says: "Sales and profit beat the year-ago quarter in each of the last four", tier: "silver", state: r({ q_sales_up: { min: 4 }, q_profit_up: { min: 4 } }) },
  { id: "divgrow", label: "Reliable dividend growers", says: "Paid dividends in 6 of 6 years, growing, yield above 1%", tier: "silver", state: r({ div_years: { min: 6 }, dps_cagr: { min: 5 }, dividend_yield: { min: 1 } }) },
  { id: "buying", label: "Promoters and funds buying", says: "Promoters and institutions both added to their stake this year", tier: "silver", state: r({ own_promoters_chg_1y: { min: 0.25, max: 10 }, own_inst_chg_1y: { min: 0.5 } }) },   // task #243 D3: a rise above 10 points is a merger or reclassification
  { id: "resultsseason", label: "Results-season standouts", says: "Latest quarter: sales up 20%+ and profit up 25%+ on the year-ago quarter, market cap ₹1,000 Cr or more", tier: "silver", state: r({ q_sales_yoy: { min: 20 }, q_profit_yoy: { min: 25 }, market_cap: { min: 1000 } }) },
  { id: "steadydiv", label: "Steady dividend payers", says: "Yield 2.5%+, paid in all of the last 6 years, payout 75% or less, at most 1 red flag, market cap ₹1,000 Cr or more", tier: "silver", state: r({ dividend_yield: { min: 2.5 }, div_years: { min: 6 }, dividend_payout: { max: 75 }, flag_count: { max: 1 }, market_cap: { min: 1000 } }) },
  { id: "instbuying", label: "Institutions buying", says: "Foreign and domestic institutions each added 0.5 point or more last quarter; promoters down no more than 1 point in a year", tier: "silver", state: r({ own_fii_chg_1q: { min: 0.5 }, own_dii_chg_1q: { min: 0.5 }, own_promoters_chg_1y: { min: -1 } }) },
  { id: "newhigh", label: "Near a 52-week high with volume", says: "Within 3% of the high and trading 1.5× average volume", tier: "silver", state: r({ near_high: { min: 1 }, volume_vs_avg: { min: 1.5 } }) },
  { id: "oversold", label: "Oversold quality", says: "RSI under 35 but ROE above 12% and debt under 1×", tier: "silver", state: r({ rsi14: { max: 35 }, roe: { min: 12 }, debt_to_equity: { max: 1 } }) },
  { id: "clean", label: "No red flags", says: "None of the eight warnings apply, large and mid companies", tier: "silver", state: { ranges: { flag_count: { max: 0 } }, caps: ["Large", "Mid"] } },
  // task #283: FinLit Prism is the only company score: "FinLit Strong" is Prism's Strong (80 or more); the screens on the retired score's parts have no Prism twin and are gone
  { id: "strong", label: "FinLit Strong", says: "Prism Fundamental 80 or more", tier: "gold", state: r({ prism_final: { min: 80 } }) },
];

/** The colour of a result cell: green in the best quarter of the results shown for its column, red in the weakest quarter, where "better" is clear (never for a flag or
 *  a column with no better direction, and never when the quarter lines are the same number). `h` is the column's [lower quarter line, upper quarter line]. */
export function cellTone(m: MetricInfo | undefined, h: [number, number] | undefined, v: number | null | undefined): "tone-good" | "tone-bad" | "" {
  if (v == null || !m || !h || m.better === "none" || m.unit === "flag" || h[0] === h[1]) return "";
  const good = m.better === "higher" ? v >= h[1] : v <= h[0], bad = m.better === "higher" ? v <= h[0] : v >= h[1];
  return good ? "tone-good" : bad ? "tone-bad" : "";
}

/** The columns the colour note explains: shown in the table, NOT one of the default columns, and with at least one green or red cell on screen right now (the same rule
 *  the cells use). On the default columns, or when no cell is coloured, this is empty and the note is not drawn at all (task #73). */
export function colourColumns(columns: string[], defaults: string[], byKey: Map<string, MetricInfo>, heat: Record<string, [number, number]>, rows: { v: Record<string, unknown> }[]): MetricInfo[] {
  const out: MetricInfo[] = [];
  for (const k of columns) {
    const m = byKey.get(k);
    if (!m || defaults.includes(k) || out.includes(m)) continue;
    if (rows.some((r) => cellTone(m, heat[k], typeof r.v[k] === "number" ? (r.v[k] as number) : null) !== "")) out.push(m);
  }
  return out;
}

const list = (xs: string[]) => (xs.length <= 1 ? xs.join("") : xs.slice(0, -1).join(", ") + " and " + xs[xs.length - 1]);
/** What green and red mean for the columns on screen, in plain words: which direction is better for each (task #73). Names only the columns that are coloured. */
export function colourNote(cols: { label: string; better: "higher" | "lower" | "none" }[], scope: "shown" | "all" = "shown"): string {
  const lower = cols.filter((m) => m.better === "lower").map((m) => m.label), higher = cols.filter((m) => m.better === "higher").map((m) => m.label);
  const better = [lower.length ? `Lower is better for ${list(lower)}` : "", higher.length ? `higher is better for ${list(higher)}` : ""].filter(Boolean).join("; ");
  return `Green cells are in the best quarter of ${scope === "all" ? "all listed companies on" : "the results shown for"} that column and red cells in the weakest quarter. ${better.charAt(0).toUpperCase() + better.slice(1)}. Hover a column name for what it means.`;
}

const MON = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
const istParts = (iso: string) => { const d = new Date(new Date(iso).getTime() + 330 * 60_000); return { y: d.getUTCFullYear(), m: d.getUTCMonth(), d: d.getUTCDate(), mins: d.getUTCHours() * 60 + d.getUTCMinutes(), h: d.getUTCHours(), mi: d.getUTCMinutes() }; };
/** Task #542, item 18 (M18): the ONE date line of the screener family (Stock screener, Advanced stock screener, Query builder), from the data:
 *  "Prism scores 5 Dec 2026 · prices of the 4 Dec close". `prismAsOf` is the newest FinLit Prism rating's day; `pricesAt` the newest traded time of the
 *  listing quotes, in India time: one traded at or after the 15:30 close, or on an earlier day, is that day's close; one during today's session shows its
 *  time ("prices of 5 Dec, 11:15 am IST"). Null when neither is known. Replaces the Stock screener's own "Prices: … · scores: …" line (task #64, S-9). */
export function screenerDateLine(prismAsOf?: string | null, pricesAt?: string | null, now: Date = new Date()): string | null {
  const parts: string[] = [];
  if (prismAsOf && /^\d{4}-\d{2}-\d{2}/.test(prismAsOf)) parts.push(`Prism scores ${dateIN(prismAsOf.slice(0, 10))}`);
  const p = pricesAt && !Number.isNaN(Date.parse(pricesAt)) ? istParts(pricesAt) : null;
  if (p) {
    const today = istParts(now.toISOString());
    const closed = p.mins >= 15 * 60 + 30 || p.y !== today.y || p.m !== today.m || p.d !== today.d;
    parts.push(closed ? `prices of the ${p.d} ${MON[p.m]} close` : `prices of ${p.d} ${MON[p.m]}, ${p.h % 12 || 12}:${String(p.mi).padStart(2, "0")} ${p.h < 12 ? "am" : "pm"} IST`);
  }
  const line = parts.map(afterDot).join(" · ");
  return line ? line.charAt(0).toUpperCase() + line.slice(1) : null;
}

/** The close day ("4 Dec") of a traded time, in India time; null when unknown. Lets a page say a later close only when it differs from the prices'. */
export const closeDayOf = (pricesAt?: string | null): string | null => {
  const p = pricesAt && !Number.isNaN(Date.parse(pricesAt)) ? istParts(pricesAt) : null;
  return p ? `${p.d} ${MON[p.m]}` : null;
};

export type ScreenerDates = { prismAsOf: string | null; pricesAt: string | null };
/** The two dates behind the line (GET /api/screener/dates: public, kept 5 minutes on the server). */
export const useScreenerDates = () => useQuery<ScreenerDates, ApiError>({ queryKey: ["screener-dates"], queryFn: () => apiGet<ScreenerDates>("/api/screener/dates"), staleTime: 300_000, retry: 1 });
/** The family's date line, the same on all three pages. */
export function useScreenerDateLine(): string | null {
  const { data } = useScreenerDates();
  return screenerDateLine(data?.prismAsOf, data?.pricesAt);
}

/** Task #259 (pack 03 §3, SHARED §1): the three linked lists. A macro sector narrows Sector and Industry; a sector narrows Industry. Returns the picks
 *  that still fit and the names taken off (said in a short message). Pure: the lists come from the catalog. */
export function linkLevels(s: Pick<PState, "macros" | "nsectors" | "industries">, cat: Pick<Catalog, "industries" | "nseSectors"> | undefined): { macros: string[]; nsectors: string[]; industries: string[]; removed: string[] } {
  const macros = s.macros ?? [], removed: string[] = [];
  const sectorMacro = new Map((cat?.nseSectors ?? []).map((x) => [x.name, x.macro]));
  const nsectors = (s.nsectors ?? []).filter((x) => { const ok = !macros.length || macros.includes(sectorMacro.get(x) ?? ""); if (!ok) removed.push(x); return ok; });
  const ind = new Map((cat?.industries ?? []).map((x) => [x.name, x]));
  const industries = s.industries.filter((x) => {
    const i = ind.get(x);
    if (!i) return true;     // not an NSE industry (an older link): left as it was
    const ok = (!macros.length || macros.includes(i.sector ?? "")) && (!nsectors.length || nsectors.includes(i.nseSector ?? ""));
    if (!ok) removed.push(x);
    return ok;
  });
  return { macros, nsectors, industries, removed };
}
/** "Banks was taken off: not inside your other choice." (SHARED §1) */
export const takenOffLine = (names: string[]) => (names.length ? `${names.join(", ")} ${names.length === 1 ? "was" : "were"} taken off: not inside your other choice.` : "");
