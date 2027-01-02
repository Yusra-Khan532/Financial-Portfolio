// Task #921 (PR B): the fund houses and one house's Direct plan Growth funds (backend finlit/fundhouses.py). Names only, A to Z; the same lists are in the
// server's HTML of /funds and /funds/house/<slug>.
import { useQuery } from "@tanstack/react-query";
import { apiGet, type ApiError } from "./api";

export type HouseBrief = { slug: string; name: string; count: number };
export type FundHouse = HouseBrief & { groups: { label: string; funds: { code: number; name: string; category: string }[] }[];
  /** Task #922: one plan, named, of each fund that has no Direct Growth plan; not in `count`. */
  others?: { code: number; name: string; category: string }[]; disclaimer: string };

const HOUR = 3_600_000;
export const useFundHouses = () =>
  useQuery<{ houses: HouseBrief[] }, ApiError>({ queryKey: ["mf", "houses"], queryFn: () => apiGet("/api/mf/houses"), staleTime: HOUR, retry: 1 });
export const useFundHouse = (slug: string) =>
  useQuery<FundHouse, ApiError>({ queryKey: ["mf", "house", slug], queryFn: () => apiGet(`/api/mf/houses/${encodeURIComponent(slug)}`), staleTime: HOUR,
    retry: (n, e) => e.status >= 500 && n < 2 });
