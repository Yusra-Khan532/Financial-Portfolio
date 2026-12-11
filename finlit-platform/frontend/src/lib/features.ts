// Task #621 (FinLit vs Kalpi, phase 1): the switches of the eight phase 1 packs, from GET /api/features (backend/finlit/p1_flags.py). A part whose
// switch is off is shown to administrators only (the server answers true for them). Until the answer arrives, and if it fails, every switch reads as
// off, so the page is exactly the page it was before the pack.
import { useContext } from "react";
import { QueryClient, QueryClientContext, useQuery } from "@tanstack/react-query";
import { apiGet } from "./api";

export type P1Flag = "p1_hide" | "p1_gloss" | "p1_ai_card" | "p1_season" | "p1_assume" | "p1_baskets_log" | "p1_track" | "p1_listchart";

// A part drawn outside the app's QueryClientProvider (a test that renders one block alone) asks with a private client, so the switch never breaks a page.
let alone: QueryClient | null = null;

export function useFeature(name: P1Flag): boolean {
  return useFeatureState(name).on;
}

/** The switch and whether the answer has come (a new page waits for it before deciding between itself and "page not found"). A failed ask is
 *  an answer too: the switch reads as off. */
export function useFeatureState(name: P1Flag): { on: boolean; ready: boolean } {
  const qc = useContext(QueryClientContext);
  const client = qc ?? (alone ??= new QueryClient());
  const q = useQuery({ queryKey: ["features"], queryFn: () => apiGet<{ flags: Partial<Record<P1Flag, boolean>> }>("/api/features"), staleTime: 60_000, retry: 1 }, client);
  return { on: q.data?.flags?.[name] === true, ready: q.isSuccess || q.isError };
}
