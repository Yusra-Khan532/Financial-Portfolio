// Phase 2, pack 03 (8 Dec 2026): Stocks with similar traits on Superinvestor portfolios, behind the flag p2_traits.
// Data: GET /api/superinvestors/traits/status and GET /api/superinvestors/{slug}/traits (backend/finlit/p2_traits.py). Every figure comes from the API.
import { useQuery } from "@tanstack/react-query";
import { apiGet, type ApiError } from "../../lib/api";

export type TraitRange = { low: number; high: number; filter: { min?: number; max?: number } } | null;
export type TraitKey = "mcap_cr" | "pe" | "roce_pct" | "de" | "sales_cagr3_pct";
export type TraitRow = { symbol: string; name: string; sector: string | null; sector_held: boolean; mcap_cr: number | null; pe: number | null; roce_pct: number | null; de: number | null; sales_cagr3_pct: number | null };
export type Traits = {
  investor: { key: string; name: string; kind: "tracked" | "name" };
  as_of_filings: string | null; as_of_prices: string | null; holdings_used: number; named_holdings?: number; plan_view?: "all" | "largest_three";
  traits: Record<TraitKey, TraitRange>; sectors_held: string[]; count: number; rows: TraitRow[]; screener_link: string;
};
export type TraitsStatus = { on: boolean; adminOnly: boolean };

/** Whether the part is shown to this reader (the flag; administrators always). Off, or not answered: today's page. */
export const useTraitsFlag = (enabled = true) => useQuery<TraitsStatus, ApiError>({
  queryKey: ["p2-traits-status"], queryFn: () => apiGet<TraitsStatus>("/api/superinvestors/traits/status"), enabled, staleTime: 60_000, retry: false,
});

export const useTraits = (slug: string | null) => useQuery<Traits, ApiError>({
  queryKey: ["p2-traits", slug], queryFn: () => apiGet<Traits>(`/api/superinvestors/${encodeURIComponent(slug!)}/traits`), enabled: !!slug, staleTime: 600_000, retry: false,
});
