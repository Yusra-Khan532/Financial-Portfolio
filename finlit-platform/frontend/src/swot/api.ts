// Task #551: the AI portfolio summary (SWOT) of the member's own holdings, from /api/me/portfolio-summary. The server computes every figure, fires every
// check and words each point (the model only rewords them, through a guard); the page only shows what comes back. Describes; never advice.
import { useQuery } from "@tanstack/react-query";
import { apiGet, apiSend, type ApiError } from "../lib/api";

export type SwotKind = "mf" | "eq" | "combined" | /** task #929: the ETF portfolio page's own summary; never one of `tabs` */ "etf";
export type Quad = "S" | "W" | "O" | "T";
export const QUADS: Quad[] = ["S", "W", "O", "T"];
export const QUAD_NAME: Record<Quad, string> = { S: "Strengths", W: "Weaknesses", O: "Opportunities", T: "Threats" };
export const QUAD_ONE: Record<Quad, string> = { S: "Strength", W: "Weakness", O: "Opportunity", T: "Threat" };
export const KIND_NAME: Record<SwotKind, string> = { combined: "Overall", mf: "Mutual funds", eq: "Stocks", etf: "ETFs" };

export type Ref = { kind: "fund" | "stock" | "pair" | "sector" | "amc" | "etf"; code?: number; symbol?: string; codes?: number[] } | null;
export type How = { metric: string; value: string; yardstick: string; source: string | null; date: string | null; dateWhy?: string | null };
export type Point = {
  id: string; quadrant: Quad; focus: string; severity: 1 | 2 | 3; holding: string | null; ref: Ref; valueText: string; yard: string; share: number;
  score: number; text: string; page: string; tax: boolean; metric: string; source: string | null; asOf: string | null; how: How; also?: string[];
};
export type Review = { id: string; quadrant: Quad; holding: string | null; ref: Ref; page: string; pageName: string; text: string; headline: string };
export type DateRow = { key: string; label: string; date: string; text: string; stale: boolean };
export type Summary = {
  id?: string; kind: SwotKind; status: "ok" | "few" | "empty"; headline: string | null; message?: string;
  snapshot: { text: string; value: number | null; xirr: number | null; equityShare: number | null; cost: number | null; count: number } | null;
  points: Record<Quad, Point[]>; review: Review[]; skipped: { id: string; focus: string; why: string }[];
  notes: { name: string; checks: string[]; why: string; text: string }[]; dates: DateRow[]; goalNote: string | null; note: string | null;
  disclaimer: string; nothing?: string; wording: "rules" | "model" | "pending"; updatedAt?: string; rulesVersion?: string;
  goal?: { years: number | null; risk: string | null; band: { label: string; equity_min: number; equity_max: number; smallmid_max: number } };
  tabs: SwotKind[]; counts: { mf: number; eq: number; etf?: number };
};
export type Goal = { years: number | null; risk: "low" | "medium" | "high" | null };

/** The goal choices: the spec's horizon guide (a reference band, not advice). The years sent are inside each band. */
export const HORIZONS: { label: string; years: number | null }[] = [
  { label: "Not given", years: null }, { label: "Under 3 years", years: 2 }, { label: "3 to 5 years", years: 4 },
  { label: "5 to 7 years", years: 6 }, { label: "Over 7 years", years: 10 },
];
const GOAL_KEY = "finlit-swot-goal";

export function readGoal(): Goal {
  try {
    const g = JSON.parse(localStorage.getItem(GOAL_KEY) || "null") as Goal | null;
    if (g && (g.years === null || typeof g.years === "number")) return { years: g.years, risk: g.risk ?? null };
  } catch { /* private window: no goal kept */ }
  return { years: null, risk: null };
}
export function saveGoal(g: Goal) {
  try { localStorage.setItem(GOAL_KEY, JSON.stringify(g)); } catch { /* private window */ }
}

export const summaryPath = (kind: SwotKind, g: Goal) => {
  const p = new URLSearchParams({ kind });
  if (g.years !== null) p.set("horizon", String(g.years));
  if (g.risk) p.set("risk", g.risk);
  return `/api/me/portfolio-summary?${p.toString()}`;
};

/** The summary of one kind. While the model is still wording it (`pending`), it is asked again every 2.5 seconds, at most 12 times. */
export function useSwot(kind: SwotKind, goal: Goal, enabled: boolean) {
  return useQuery<Summary, ApiError>({
    queryKey: ["portfolio-summary", kind, goal.years, goal.risk], queryFn: () => apiGet<Summary>(summaryPath(kind, goal)), enabled, retry: false,
    staleTime: 60_000,
    refetchInterval: (q) => (q.state.data?.wording === "pending" && q.state.dataUpdateCount < 12 ? 2500 : false),
  });
}

export const sendFeedback = (kind: SwotKind, id: string, pointId: string, vote: "up" | "down" | "report", goal: Goal, note?: string) =>
  apiSend("POST", "/api/me/portfolio-summary/feedback", { kind, id, pointId, vote, ...(note ? { note } : {}), ...(goal.years !== null ? { horizon: goal.years } : {}), ...(goal.risk ? { risk: goal.risk } : {}) });

/** The FinLit page of a point or a review item (Fund page, Stock page, Compare, Overlap, the portfolio pages). */
export function pageOf(page: string, ref: Ref): { to: string; label: string } {
  if (page === "fund" && ref?.code) return { to: `/funds/${ref.code}`, label: "Mutual fund page" };
  if (page === "stock" && ref?.symbol) return { to: `/stocks/${ref.symbol}`, label: "Stock page" };
  if (page === "compare" && ref?.codes?.length) return { to: `/funds/compare?ids=${ref.codes.join(",")}`, label: "Compare" };
  const fixed: Record<string, { to: string; label: string }> = {
    compare: { to: "/funds/compare", label: "Compare" }, overlap: { to: "/mf-portfolio", label: "Overlap" }, mfportfolio: { to: "/mf-portfolio", label: "Mutual fund portfolio" },
    holdings: { to: "/holdings", label: "Equity portfolio" }, myinvestments: { to: "/my-investments", label: "All my investments" }, funds: { to: "/funds", label: "Mutual funds" },
    sectors: { to: "/sectors", label: "Sector Pulse" }, results: { to: "/results", label: "Results" }, fund: { to: "/mf-portfolio", label: "Mutual fund portfolio" },
    stock: { to: "/holdings", label: "Equity portfolio" }, etf: { to: "/etf-portfolio", label: "ETF portfolio" }, etfportfolio: { to: "/etf-portfolio", label: "ETF portfolio" },
  };
  return fixed[page] ?? { to: "/mf-portfolio", label: "Portfolio" };
}

/** "4 Dec 2026, 14:05" in the member's own time. */
export function updatedText(iso?: string) {
  if (!iso) return null;
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return null;
  return `${d.getDate()} ${d.toLocaleString("en-IN", { month: "short" })} ${d.getFullYear()}, ${String(d.getHours()).padStart(2, "0")}:${String(d.getMinutes()).padStart(2, "0")}`;
}

export const dayText = (iso: string | null | undefined) => {
  if (!iso) return null;
  const d = new Date(iso.slice(0, 10) + "T00:00:00");
  return Number.isNaN(d.getTime()) ? null : `${d.getDate()} ${d.toLocaleString("en-IN", { month: "short" })} ${d.getFullYear()}`;
};
