// Task #710 (pack 01 §4-§7, 04 §4-§5): the Companies view's column sets and widths (reference COLS / SIDE), its sort keys and their order labels, and the
// filter state read from and written to the page address, with the query the server reads (GET /api/results/quarter does the paging, sorting and filtering).
// Pure functions, tested on their own.
import {
  DEFAULT_GROWTH, DEFAULT_PRICE, GROWTH_CELLS, NO_SIDE, PRICE_PARAM_KEYS, activeChip, condOn, dateChips, dateFromParams, growthFromParams, growthQuery,
  growthToParams, priceFromParams, priceQuery, priceToParams, sideOn, type CellKey, type DateSel, type GrowthState, type PriceState, type QParams,
} from "../../../lib/qresults";
import type { ColKey } from "./format";

export type ColSet = "key" | "margins" | "price" | "all";
export const COL_SETS: [ColSet, string][] = [["key", "Key figures"], ["margins", "Margins"], ["price", "Price position"], ["all", "All columns"]];
export type Group = "" | "rev" | "op" | "np" | "px";
export const GROUP_NAME: Record<Exclude<Group, "">, string> = { rev: "Revenue", op: "Operating profit", np: "Net profit", px: "Price position" };
/** [column, group, heading, width %] */
export type Col = [ColKey, Group, string, number];
export const COLS: Record<ColSet, Col[]> = {
  key: [["date", "", "Declared", 6], ["rev", "rev", "₹ Cr", 8], ["revY", "rev", "Growth, YoY", 10], ["np", "np", "₹ Cr", 8], ["prY", "np", "Growth, YoY", 10], ["npm", "np", "Margin", 9]],
  margins: [["date", "", "Declared", 6], ["rev", "rev", "₹ Cr", 7], ["op", "op", "₹ Cr", 7], ["opY", "op", "Growth, YoY", 9], ["opm", "op", "Margin", 7], ["np", "np", "₹ Cr", 7], ["npm", "np", "Margin", 7], ["eps", "", "EPS", 6]],
  price: [["date", "", "Declared", 6], ["mcap", "", "Market value", 9], ["revY", "rev", "Growth, YoY", 10], ["prY", "np", "Growth, YoY", 10], ["price", "px", "Price, ₹", 8], ["below52", "px", "Below 52‑week high", 10]],
  all: [["date", "", "Declared", 5.5], ["mcap", "", "Value", 6.5], ["rev", "rev", "₹ Cr", 5.5], ["revY", "rev", "Growth", 6], ["op", "op", "₹ Cr", 5.5], ["opY", "op", "Growth", 6], ["opm", "op", "Margin", 5],
    ["np", "np", "₹ Cr", 5.5], ["prY", "np", "Growth", 6], ["npm", "np", "Margin", 5], ["eps", "", "EPS", 5.5], ["price", "px", "Price, ₹", 5], ["below52", "px", "Below 52‑week high", 6], ["ath", "px", "Below all‑time high", 4.5]],
};
/** Company, Result and the open button widths per set. */
export const SIDE: Record<ColSet, [number, number, number]> = { key: [22, 23, 4], margins: [18, 22, 4], price: [21, 22, 4], all: [12.5, 7, 3] };
export const MIN_W: Record<ColSet, number> = { key: 1100, margins: 1150, price: 1100, all: 1340 };
export const setWidth = (s: ColSet) => SIDE[s][0] + SIDE[s][1] + SIDE[s][2] + COLS[s].reduce((a, c) => a + c[3], 0);

/** The heading row of groups: runs of columns in one group share one heading; a plain column has an empty group cell (it reads as one tall heading). */
export function groupRuns(s: ColSet): { g: Group; keys: ColKey[]; w: number }[] {
  const out: { g: Group; keys: ColKey[]; w: number }[] = [];
  for (const [k, g, , w] of COLS[s]) {
    const last = out[out.length - 1];
    if (g && last?.g === g) { last.keys.push(k); last.w += w; } else out.push({ g, keys: [k], w });
  }
  return out;
}
/** Does this column start a group (a stronger line on its left, heading and body)? */
export const startsGroup = (s: ColSet, i: number) => { const c = COLS[s]; return i === 0 ? false : c[i - 1][1] !== c[i][1] || c[i][1] === ""; };

// ------------------------------------------------------------------ sorting
export type SortKey = "date" | "mcap" | "name" | "rev" | "revY" | "op" | "opY" | "opm" | "np" | "prY" | "npm" | "npmCh" | "gap" | "eps" | "price" | "below52" | "verdict" | "ath";
export const SORTS: [SortKey, string][] = [["date", "Date declared"], ["mcap", "Market value"], ["name", "Company name"], ["rev", "Revenue"], ["revY", "Revenue growth (YoY)"],
  ["op", "Operating profit"], ["opY", "Operating profit growth (YoY)"], ["opm", "Operating margin"], ["np", "Net profit"], ["prY", "Profit growth (YoY)"], ["npm", "Net margin"],
  ["npmCh", "Net margin change"], ["gap", "Sales vs profit gap"], ["eps", "EPS"], ["price", "Price"], ["below52", "Below 52-week high"], ["verdict", "Result against its industry"]];
/** The server's sort names (backend/finlit/results.py NUMERIC_SORTS / TEXT_SORTS). */
export const SERVER_SORT: Record<SortKey, string> = { date: "date", mcap: "marketCap", name: "company", rev: "revenue", revY: "revenueYoY", op: "operatingProfit", opY: "opYoY", opm: "opm",
  np: "netProfit", prY: "profitYoY", npm: "npm", npmCh: "marginChange", gap: "gap", eps: "eps", price: "price", below52: "below52", verdict: "verdict", ath: "belowAth" };
export const sortFromServer = (v: string | null): SortKey => ((Object.entries(SERVER_SORT).find(([, s]) => s === v)?.[0]) as SortKey | undefined) ?? "date";
/** The sorts the Free plan has (names and dates; every other sort is a figure, which the server refuses with 403). */
export const FREE_SORTS: SortKey[] = ["date", "name", "mcap"];
export type Dir = "asc" | "desc";
/** First click: numbers high to low (and the newest date, the best result); the company name A to Z. */
export const firstDir = (k: SortKey): Dir => (k === "name" ? "asc" : "desc");
/** A heading click: the same heading turns the order round; another heading starts with its first order. */
export const headClick = (cur: { sort: SortKey; dir: Dir }, k: SortKey): { sort: SortKey; dir: Dir } => (cur.sort === k ? { sort: k, dir: cur.dir === "asc" ? "desc" : "asc" } : { sort: k, dir: firstDir(k) });
export function dirLabel(k: SortKey, d: Dir): string {
  if (k === "date") return d === "desc" ? "Newest first" : "Oldest first";
  if (k === "name") return d === "asc" ? "A to Z" : "Z to A";
  if (k === "verdict") return d === "desc" ? "Best first" : "Worst first";
  return d === "desc" ? "High to low" : "Low to high";
}
/** The arrow a heading shows: ↕ it can sort, ↓ / ↑ the current order. For the name, A to Z reads ↓. */
export const arrowOf = (cur: { sort: SortKey; dir: Dir }, k: SortKey) => (cur.sort !== k ? "↕" : (k === "name" ? cur.dir === "asc" : cur.dir === "desc") ? "↓" : "↑");

// ------------------------------------------------------------------ filters, in the page address
export type CoChoice = "" | "watchlist" | "portfolio" | "NIFTY50" | "NIFTY100" | "NIFTY500";
export type DeclChoice = "" | "today" | "yesterday" | "week" | "last7" | "quarter" | "day" | "range";
export type Filters = {
  q: string; sel: DateSel; co: CoChoice; sector: string; cap: string; verdict: string; status: string; flagged: boolean; industry: string;
  growth: GrowthState; price: PriceState; sort: SortKey; dir: Dir;
};
export const FILTER_KEYS = ["q", "date", "from", "to", "scope", "index", "sector", "cap", "verdict", "status", "flagged", "industry", "sort", "dir", "off",
  ...GROWTH_CELLS.flatMap((c) => [c + "Op", c + "Value"]), "join", "qoqMetric", "qoqOp", "qoqValue", "yoyMetric", "yoyOp", "yoyValue", ...PRICE_PARAM_KEYS];
const STATUS_OK = new Set(["declared", "awaiting", "due"]);
const VERDICT_OK = new Set(["Strong", "Good", "In line", "Weak", "Poor", "Loss", "Not judged"]);
export function filtersFrom(sp: URLSearchParams): Filters {
  const scope = sp.get("scope"), index = sp.get("index") || "";
  const co: CoChoice = scope === "watchlist" || scope === "portfolio" ? scope : (["NIFTY50", "NIFTY100", "NIFTY500"].includes(index) ? index as CoChoice : "");
  const sort = sortFromServer(sp.get("sort"));
  const d = sp.get("dir");
  return {
    q: sp.get("q") || "", sel: dateFromParams(sp), co, sector: sp.get("sector") || "", cap: ["Large", "Mid", "Small", "Micro"].includes(sp.get("cap") || "") ? sp.get("cap")! : "",
    verdict: VERDICT_OK.has(sp.get("verdict") || "") ? sp.get("verdict")! : "", status: STATUS_OK.has(sp.get("status") || "") ? sp.get("status")! : "",
    flagged: sp.get("flagged") === "1" || sp.get("flagged") === "true", industry: sp.get("industry") || "",
    growth: growthFromParams(sp), price: priceFromParams(sp), sort, dir: d === "asc" || d === "desc" ? d : firstDir(sort),
  };
}
/** Writes the filters into a copy of the address: only what is set, so a clean address stays clean. Other parameters (view, quarter, day) are kept. */
export function filtersTo(sp: URLSearchParams, f: Filters): URLSearchParams {
  let n = new URLSearchParams(sp);
  for (const k of FILTER_KEYS) n.delete(k);
  const set = (k: string, v: string | false | undefined) => { if (v) n.set(k, v); };
  set("q", f.q.trim());
  if (f.sel.date) n.set("date", f.sel.date); else { set("from", f.sel.from); set("to", f.sel.to); }
  if (f.co === "watchlist" || f.co === "portfolio") n.set("scope", f.co); else set("index", f.co);
  set("sector", f.sector); set("cap", f.cap); set("verdict", f.verdict); set("status", f.status); set("industry", f.industry);
  if (f.flagged) n.set("flagged", "1");
  n = priceToParams(growthToParams(n, f.growth), f.price);
  if (f.sort !== "date") n.set("sort", SERVER_SORT[f.sort]);
  if (f.dir !== firstDir(f.sort)) n.set("dir", f.dir);
  return n;
}
/** The query the server reads for one page. */
export function toQuery(f: Filters, quarter: string | undefined, offset: number, limit: number): QParams {
  return {
    quarter, offset, limit, q: f.q.trim() || undefined, ...f.sel,
    scope: f.co === "watchlist" || f.co === "portfolio" ? f.co : "all", index: f.co.startsWith("NIFTY") ? f.co : undefined,
    sector: f.sector || undefined, cap: f.cap || undefined, verdict: f.verdict || undefined, status: f.status || undefined, flagged: f.flagged || undefined, industry: f.industry || undefined,
    sort: SERVER_SORT[f.sort], dir: f.dir, ...growthQuery(f.growth), ...priceQuery(f.price),
  };
}
export const EMPTY: Filters = { q: "", sel: {}, co: "", sector: "", cap: "", verdict: "", status: "", flagged: false, industry: "", growth: DEFAULT_GROWTH, price: DEFAULT_PRICE, sort: "date", dir: "desc" };
/** Reset: every filter, More filters and the search; the order stays. */
export const resetFilters = (f: Filters): Filters => ({ ...EMPTY, sort: f.sort, dir: f.dir });
export const clearMore = (f: Filters): Filters => ({ ...f, growth: DEFAULT_GROWTH, price: DEFAULT_PRICE, flagged: false, status: "" });
export const nGrowth = (g: GrowthState) => GROWTH_CELLS.filter((k) => condOn(g.cells[k])).length;
/** "More filters · N": the filled growth boxes, the price band or range, the status and Only flagged. */
export const nMore = (f: Filters) => nGrowth(f.growth) + (sideOn(f.price.w52) ? 1 : 0) + (sideOn(f.price.ath) ? 1 : 0) + (f.status ? 1 : 0) + (f.flagged ? 1 : 0);
/** "Filters · N" on the phone: every filter that is on. */
export const nFilters = (f: Filters) => [f.sel.date || f.sel.from || f.sel.to, f.co, f.sector, f.cap, f.industry, f.verdict].filter(Boolean).length + nMore(f);
export const anyFilter = (f: Filters) => !!f.q.trim() || nFilters(f) > 0;

/** The Declared drop-down's value for the current dates. */
export function declOf(sel: DateSel, today: string, mode: "" | "day" | "range"): DeclChoice {
  if (mode) return mode;
  const chip = activeChip(sel, today);
  if (chip) return chip as DeclChoice;
  return sel.date ? "day" : sel.from || sel.to ? "range" : "";
}
export const DECL_OPTS: [DeclChoice, string][] = [["", "Any date"], ...dateChips("2000-01-01").map((c) => [c.id, c.label] as [DeclChoice, string]), ["day", "Pick a day…"], ["range", "Pick a range…"]];
export function declSel(v: DeclChoice, today: string): DateSel | null {
  if (!v) return {};
  const c = dateChips(today).find((x) => x.id === v);
  return c ? c.sel : null;
}

// ------------------------------------------------------------------ quick fills (each replaces all growth and price fields)
const cells = (xs: Partial<Record<CellKey, [string, string]>>): GrowthState => ({
  join: "and", cells: Object.fromEntries(GROWTH_CELLS.map((k) => [k, xs[k] ? { op: xs[k]![0], value: xs[k]![1] } : { op: ">=", value: "" }])) as GrowthState["cells"],
});
export type QuickFill = { id: string; label: string; growth: GrowthState; price: PriceState; needsAth?: boolean };
export const QUICK_FILLS: QuickFill[] = [
  { id: "both", label: "Revenue and net profit both growing", growth: cells({ revYoY: [">", "0"], npYoY: [">", "0"] }), price: DEFAULT_PRICE },
  { id: "ten", label: "10% or more on all four", growth: cells({ revQoQ: [">=", "10"], revYoY: [">=", "10"], npQoQ: [">=", "10"], npYoY: [">=", "10"] }), price: DEFAULT_PRICE },
  { id: "near", label: "Near the 52-week high", growth: DEFAULT_GROWTH, price: { ...DEFAULT_PRICE, w52: { band: "0", min: "", max: "" } } },
  { id: "deep", label: "Deep below the all-time high", growth: DEFAULT_GROWTH, price: { ...DEFAULT_PRICE, ath: { band: "", min: "40", max: "" } }, needsAth: true },
  { id: "gnear", label: "Growth and near the 52-week high", growth: cells({ revYoY: [">=", "10"], npYoY: [">=", "10"] }), price: { ...DEFAULT_PRICE, w52: { band: "", min: "0", max: "10" } } },
];
export const applyFill = (f: Filters, q: QuickFill): Filters => ({ ...f, growth: q.growth, price: q.price });
export const fillOn = (f: Filters, q: QuickFill) => JSON.stringify({ g: f.growth, p: f.price }) === JSON.stringify({ g: q.growth, p: q.price });
export { NO_SIDE };
