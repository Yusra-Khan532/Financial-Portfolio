// FII / DII institutional flows: the contract of GET /api/flows (built by backend/finlit/flows.py) and the pure helpers the page and the
// dashboard panel share. Every amount is ₹ crore as published; a figure that no permitted source publishes is null, never estimated.
import { useQuery } from "@tanstack/react-query";
import { apiGet, type ApiError } from "./api";

/** Where a day's figure comes from (task #564): NSE's provisional report for that trade day, NSDL's figure for the same trades (reported the
 *  working day after: `rep`), or typed in by FinLit. Optional: older payloads lack it. */
export type Src = "nse" | "nsdl" | "manual";
export type Side = { buy: number | null; sell: number | null; net: number | null; src?: Src; rep?: string };
/** One trading day of cash-market activity. `dii` is null on days (or in a whole deployment) where no permitted source publishes it.
 *  `gap` (task #564): a session with no figure yet, and why. */
export type FlowDay = { d: string; fii: Side; dii: Side | null; gap?: string };
/** How many sessions of a total each side's figure came from, by source, and the sessions without one (task #564). */
export type Mix = { fii: Partial<Record<Src, number>>; dii: Partial<Record<Src, number>>; missing?: { fii: string[]; dii: string[] } };
/** The label of a total, from the server: what it sums, the sessions and dates, the sources. */
export type Basis = { mix?: Mix; basis?: string };
export type Reconcile = { m: string; sessions: number; from: string; to: string; fii: number | null; dii: number | null; mix: Mix; matchesNse: boolean;
  other: { d: string; fii: Src | null; dii: Src | null; fiiRep: string | null; diiRep: string | null; fiiNet: number | null; diiNet: number | null }[]; note: string };
export type Streak = { side: "buying" | "selling" | "flat"; days: number; since: string | null; sum: number; velocity: number | null;
  /** Task #564: what the streak's sum adds up (sessions, dates, sources); older payloads lack it. */
  basis?: string };
export type Period = { key: string; label: string; from: string; to: string; days: number; fii: number | null; diiNet: number | null; fiiBuy: number | null; fiiSell: number | null;
  /** Sessions in the window that have a DII figure (optional: older payloads lack it). */
  diiDays?: number;
  /** Only when the window starts before the DII report does: FII, DII and their sum over the sessions from the first DII day, with the dates they cover. */
  common?: { from: string; to: string; days: number; fii: number; dii: number; overall: number } | null } & Basis;
/** Futures and options positioning by participant (open interest, contracts) from the exchanges' participant-wise files; null when not published to us. */
export type Positioning = {
  asOf: string;
  rows: { participant: "FII" | "DII" | "Pro" | "Client"; instrument: "Index Futures" | "Index Options" | "Stock Futures" | "Stock Options"; long: number | null; short: number | null; net: number | null }[];
} | null;
export type FpiDetail = { asOf: string; equityNet: number | null; debtNet: number | null; hybridNet: number | null; totalNet: number | null; usdMillion: number | null; inr: number | null } | null;
export type SourceNote = { id: string; label: string; url: string; covers: string; status: "ok" | "stale" | "unavailable"; lastDate: string | null; note?: string };

export type Flows = {
  updatedAt: string; today: string;
  latest: { d: string; fii: Side; dii: Side | null; combinedNet: number | null; fiiShareOfSelling: number | null; mood: "Heavy outflow" | "Mild outflow" | "Balanced" | "Mild inflow" | "Heavy inflow" | null } | null;
  streaks: { fii: Streak | null; dii: Streak | null };
  last30: { fii: number | null; dii: number | null; days: number; from?: string | null; to?: string | null } & Basis;
  days: FlowDay[];                 // newest last; as many sessions as the sources give (up to 5 years)
  periods: Period[];               // this week, this month, this financial year, calendar year, rolling 30 / 90 / 365 sessions
  monthly: ({ m: string; fii: number | null; dii: number | null; days: number; from?: string; to?: string } & Basis)[];
  yearly: ({ y: string; fii: number | null; dii: number | null; days: number; from?: string; to?: string } & Basis)[];
  derivatives: Positioning;
  fpi: FpiDetail;                  // NSDL's all-asset view of FPI flows for the latest reporting day (equity, debt, hybrid)
  correlation: { index: string; label: string; fiiVsIndex: number | null; diiVsIndex: number | null; days: number } | null;
  /** Optional (backwards compatible): the index's daily close over the same sessions, for the Flow vs Nifty chart. The page degrades to the correlation figures alone when it is absent. */
  index?: { d: string; close: number }[] | null;
  coverage: { from: string | null; to: string | null; sessions: number; diiSessions: number;
    /** First day shown with a DII figure, the date the official DII report begins, and the reason earlier days are empty (optional: older payloads lack them). */
    diiFrom?: string | null; diiPublishedFrom?: string | null; diiReason?: string;
    /** Task #564: sessions after the latest shown whose figures come at the next refresh, and why; sessions inside the range still without a figure. */
    awaited?: string[]; awaitedReason?: string | null; gaps?: string[] };
  /** Task #564 (optional: older payloads lack them): what each source code means, how a total is made, and the monthly check against NSE. */
  bases?: Record<Src, { label: string; name: string; basis: string }>;
  method?: string;
  reconcile?: Reconcile[];
  sources: SourceNote[];
  disclaimer: string;
};

export const useFlows = () => useQuery<Flows, ApiError>({ queryKey: ["flows"], queryFn: () => apiGet<Flows>("/api/flows"), staleTime: 300_000, retry: 1 });
