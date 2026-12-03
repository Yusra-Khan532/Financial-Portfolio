// Task #502 (dev pack 44, R9: "Consolidated/Standalone and Quarterly/Yearly appear in 05 and again in 06" -> "One page-level setting that every section
// follows"): the company report's one view setting, which accounts (consolidated or standalone) and which period (quarterly or yearly) sections 05
// Financials and 06 Trends show. Both sections read and set this one store, so a press in either changes both, and the two switches always agree.
// The basis is kept per company (a press on one company never changes another's); the period is one choice for the report, kept for the session.
import { useSyncExternalStore } from "react";
import type { Basis } from "./basis";

export type Period = "q" | "a";
const PERIOD_KEY = "finlit.trends.mode";   // the key 06 already used, so a reader's earlier choice still holds

const picks = new Map<string, Basis>();   // the accounts the reader picked for a company, when not its default
let period: Period = readPeriod();
const subs = new Set<() => void>();
let version = 0;
const bump = () => { version += 1; subs.forEach((f) => f()); };

function readPeriod(): Period {
  try { return sessionStorage.getItem(PERIOD_KEY) === "q" ? "q" : "a"; } catch { return "a"; }   // yearly until the reader picks: 05 opened on yearly statements
}
const subscribe = (f: () => void) => { subs.add(f); return () => { subs.delete(f); }; };

/** The accounts picked for this company in 05 and 06 (null: the company's default), and the one setter both sections use. */
export function useReportBasis(symbol: string): [Basis | null, (b: Basis | null) => void] {
  useSyncExternalStore(subscribe, () => version, () => 0);
  const k = symbol.toUpperCase();
  return [picks.get(k) ?? null, (b) => { if ((picks.get(k) ?? null) === b) return; if (b == null) picks.delete(k); else picks.set(k, b); bump(); }];
}

/** Quarterly ("q") or yearly ("a") for 05 and 06, and its setter. */
export function useReportPeriod(): [Period, (p: Period) => void] {
  useSyncExternalStore(subscribe, () => version, () => 0);
  return [period, (p) => { if (p === period) return; period = p; try { sessionStorage.setItem(PERIOD_KEY, p); } catch { /* private window */ } bump(); }];
}

/** Tests only: back to the defaults. */
export function resetReportView() { picks.clear(); period = "a"; bump(); }
