// Task #929: what sits inside funds and ETFs, from the look-through the server adds up (the MF and ETF pages share its shape). Pure.
import type { Changes } from "../lib/whatChanged";
import { cname } from "../lib/screener659p7";
import { filings, nr, type WcRow } from "./shared";
import type { MacroRow } from "./types";

export type Cell = { w: number; n: number; stocks: { name: string; symbol: string | null; w: number; etfs?: string[] }[] };
export type Look = Record<string, Cell>;
export const SIZES = ["Large", "Mid", "Small", "Micro"] as const;
export const UNSIZED = "Not sized";

/** Parts that add up to `total` when shown with `d` decimals: the largest remainders take what rounding leaves over. All zero: all zero. */
export function parts(v: number[], total = 100, d = 1): number[] {
  const p = 10 ** d, sum = v.reduce((a, b) => a + b, 0);
  if (!(sum > 0)) return v.map(() => 0);
  const x = v.map((a) => (a / sum) * total * p), f = x.map((a) => Math.floor(a + 1e-9));
  let k = Math.round(total * p) - f.reduce((a, b) => a + b, 0);
  for (const [, i] of x.map((a, i) => [a - f[i], i] as const).sort((a, b) => b[0] - a[0])) { if (k-- <= 0) break; f[i] += 1; }
  return f.map((a) => a / p);
}
const LAST: Record<string, number> = { "Listed abroad": 1, "Not classified": 2 };
export const macroName = (n: string) => (n === "Not classified" ? "Not classified yet" : n);

/** The macro sectors of the shares inside, largest first, each with its companies by size. The parts are of the shares and add up to 100. */
export function macroRows(look: Look | undefined): { rows: MacroRow[]; companies: number } {
  const by = new Map<string, { w: number; at: Record<string, { name: string; w: number }[]> }>();
  for (const [key, c] of Object.entries(look ?? {})) {
    const cut = key.lastIndexOf("|"), m = key.slice(0, cut), z = key.slice(cut + 1), o = by.get(m) ?? { w: 0, at: {} };
    o.w += c.w; o.at[z] = [...(o.at[z] ?? []), ...c.stocks]; by.set(m, o);
  }
  const L = [...by].filter(([, o]) => o.w > 0).sort((a, b) => (LAST[a[0]] ?? 0) - (LAST[b[0]] ?? 0) || b[1].w - a[1].w), pct = parts(L.map(([, o]) => o.w));
  const text = (a: { name: string; w: number }[] | undefined) => [...(a ?? [])].sort((x, y) => y.w - x.w).map((x) => cname(x.name).replace(/;/g, ",")).join(";");
  const rows = L.map(([m, o], i): MacroRow => { const at = [...SIZES, "Unsized"].map((z) => o.at[z]); return [macroName(m), pct[i], text(at[0]), text(at[1]), text(at[2]), text(at[3]), at.map((a) => a?.length ?? 0), text(at[4])]; });
  return { rows, companies: rows.reduce((a, r) => a + r[6].reduce((x, y) => x + y, 0), 0) };
}
/** Company sizes of the shares inside, adding up to 100; the ones with no market value as their own part, only when there are some. */
export function sizeParts(size: Record<string, number | undefined> | null | undefined, extra: [string, number][] = []): [string, number][] {
  if (!size) return [];
  const un = (size.Unsized ?? 0) + (size[UNSIZED] ?? 0) + (size.Other ?? 0), L: [string, number][] = [...SIZES.map((z): [string, number] => [z, size[z] ?? 0]), ...(un > 0 ? [[UNSIZED, un] as [string, number]] : []), ...extra];
  const p = parts(L.map((x) => x[1]), 100, 0);
  return L.map((x, i): [string, number] => [x[0], p[i]]).filter((x) => x[1] > 0);
}
/** Each macro sector's part of a fund's own money, in percent. */
export const ownMacro = (m: Record<string, number> | undefined) => (m && Object.keys(m).length ? Object.fromEntries(Object.entries(m).map(([k, v]) => [macroName(k), nr(v * 100, 1) ?? 0])) : null);
export const biggest = (m: Record<string, number> | null) => { const t = Object.entries(m ?? {}).sort((a, b) => b[1] - a[1])[0]; return t ? `${t[0]} ${Math.round(t[1])}%` : ""; };

/** Filings of the companies that make up 0.3% or more of the money, with their part and who holds them. */
export function insideFilings(c: (Changes & { part?: Record<string, number> }) | undefined, look: Look | undefined, of: string, heldBy: (symbol: string) => string[], least = 0.3): WcRow[] {
  if (!c) return [];
  const part = c.part ?? {}, macroOf = new Map<string, string>();
  for (const [k, v] of Object.entries(look ?? {})) for (const s of v.stocks) if (s.symbol) macroOf.set(s.symbol, k);
  return filings(c).filter((r) => (part[r.s] ?? 0) >= least).map((r) => { const by = heldBy(r.s); return { ...r, w: `${part[r.s].toFixed(2)}% of your ${of}`, wt: by.length ? `Held through ${by.length > 2 ? `${by.length} ${of}` : by.join(" and ")}` : "" }; });
}
/** Years a window covers, to one decimal, from its two dates. */
export const yearsOf = (from: string | null | undefined, to: string | null | undefined) => (from && to ? nr((Date.parse(to) - Date.parse(from)) / (365.25 * 864e5), 1) : null);
/** "NIFTY 500" as the pages write it. */
export const indexName = (n: string | null | undefined) => String(n ?? "").replace(/\bNIFTY\b/g, "Nifty").replace(/ TRI$/, "");
