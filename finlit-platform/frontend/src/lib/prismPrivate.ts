// The administrators' own answer about a Prism report: what the report leaves out for its readers (25 Dec 2026, server finlit/prism_listed.py private_view).
// Every label in it comes from the server. Never write one here: this file is part of what every visitor's browser loads.
import { useQuery } from "@tanstack/react-query";
import { apiGet, ApiError } from "./api";

export type PrivateRow = { label: string; value: string; reading: string; readingKey: string | null; status: string; statusKey?: string | null; note: string };
export type PrivatePart = { key: string; rows: PrivateRow[] };
export type PrivateSignal = { label: string; reading: string; way: "supporting" | "neutral" | "adverse" | null; detail: string };
export type PrivateHorizon = { available: number | null; required: number | null; rows: PrivateSignal[]; settings: PrivateSignal[]; note: string | null };
export type PrismPrivate = {
  id: string; parts: PrivatePart[]; group: string | null; figures: { label: string; value: number | null; unit: string }[]; warnings: string[];
  shortTerm?: PrivateHorizon; longTerm?: PrivateHorizon;
};

/** Asked for only when an administrator who sees everything has the report open; forgotten as soon as the report is closed. */
export const usePrismPrivate = (id: string, enabled = true) =>
  useQuery<PrismPrivate, ApiError>({
    queryKey: ["prism", "private", id], enabled: enabled && !!id, staleTime: 60_000, gcTime: 0, retry: 1,
    queryFn: () => apiGet<PrismPrivate>(`/api/prism/private?report=${encodeURIComponent(id)}`, { cache: "no-store" }),
  });
