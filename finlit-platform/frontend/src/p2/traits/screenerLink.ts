// Phase 2, pack 03: the Stock screener takes the traits panel's filters from its link (api.md: "read the query, fill its filter boxes; its existing
// behaviour does not change"). Only a link that carries these names is read; a link with the screener's own `s=` state wins, so nothing else changes.
//   /screener?mcap_min=4580&mcap_max=31680&pe_min=54.2&pe_max=121&roce_min=13.4&de_max=0.44&sales_cagr3_min=12.7&not_held_by=<investor>
import type { PState, Range } from "../../lib/proscreen";

const FIG: Record<string, string> = { mcap: "market_cap", pe: "pe", roce: "roce", de: "debt_to_equity", sales_cagr3: "sales_cagr_3y" };
export const TRAIT_PARAMS = ["mcap_min", "mcap_max", "pe_min", "pe_max", "roce_min", "roce_max", "de_min", "de_max", "sales_cagr3_min", "sales_cagr3_max"];
export const NOT_HELD = "not_held_by";
const SLUG = /^[a-z0-9-]{1,200}$/;

/** The screener ranges a traits link sets, or null when the link has none of its names. */
export function rangesFromLink(p: URLSearchParams): Record<string, Range> | null {
  const out: Record<string, Range> = {};
  let any = false;
  for (const name of TRAIT_PARAMS) {
    const raw = p.get(name);
    if (raw == null || raw.trim() === "") continue;
    const v = Number(raw);
    if (!Number.isFinite(v)) continue;
    const i = name.lastIndexOf("_"), key = FIG[name.slice(0, i)], side = name.slice(i + 1) as "min" | "max";
    out[key] = { ...(out[key] ?? {}), [side]: v };
    any = true;
  }
  return any ? out : null;
}

/** The screener's first state: its own `s=` link state when there is one (unchanged), else the traits link's filters, else what it had. */
export function withTraitsLink<T extends { state: PState }>(p: URLSearchParams, decoded: T): T {
  if (p.get("s")) return decoded;
  const r = rangesFromLink(p);
  return r ? { ...decoded, state: { ...decoded.state, ranges: { ...decoded.state.ranges, ...r } } } : decoded;
}

/** The investor whose named holdings the link leaves out (`not_held_by`), or null. */
export const notHeldBy = (p: URLSearchParams): string | null => { const v = p.get(NOT_HELD); return v && SLUG.test(v) ? v : null; };

/** The address the screener keeps: the traits names are read once (the filters then live in `s=`); `not_held_by` stays while it applies. */
export function keepParams(n: URLSearchParams, held: string | null): URLSearchParams {
  TRAIT_PARAMS.forEach((k) => n.delete(k));
  if (held) n.set(NOT_HELD, held); else n.delete(NOT_HELD);
  return n;
}
