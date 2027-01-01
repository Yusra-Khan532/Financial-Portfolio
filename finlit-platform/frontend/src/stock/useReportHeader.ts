// What the company header and the slim company bar share: the plan the scores are drawn for, the Prism input, and the watchlist button's state and action.
import { useContext } from "react";
import { OpenAccess } from "../components/Gate";
import { limitsFor, useAuth } from "../lib/auth";
import { nf } from "../lib/format";
import { plansFromText } from "../lib/planNames";
import { useUI, TIER } from "../lib/ui";
import { watch as wl, useWatchlist } from "../lib/watchlist";
import type { Summary } from "../lib/api";
import type { Plan, PrismInput } from "../lib/scoreBands";
import { notRatedReason } from "../lib/prism";
import { parseTechnical } from "../lib/prismTechnical";
import { LABEL, PRISM_BASIS, usePrismLatest } from "./PrismCard";
import { PLAN_FOR_PRISM, PLAN_FOR_WATCHLIST } from "../lib/planGates";

export function useReportHeader(s: Summary) {
  const { has, toast, upgrade } = useUI();
  const open = useContext(OpenAccess);
  const two = has(PLAN_FOR_PRISM) || open;   // a plan with FinLit Prism (and the open example company) sees the Prism rating
  const { isAdmin, seesAll } = useAuth();
  const prism = usePrismLatest(s.profile.symbol, PRISM_BASIS, two || seesAll).data;
  const prismRep = prism?.kind === "report" ? prism.report : null;
  const effPlan: Plan = two || seesAll ? "gold" : has(PLAN_FOR_WATCHLIST) ? "silver" : "basic";
  const tech = prismRep ? parseTechnical(prismRep.technicalAssessment) : null;
  const prismIn: PrismInput = !prism ? { kind: "loading" } : prism.kind === "report"
    ? { kind: "report", final: prism.report.rating.final, word: LABEL[prism.report.rating.label][0], status: prism.report.rating.status, parts: prism.report.rating.parts,
        short: tech && { score: tech.shortTerm.score, rating: tech.shortTerm.rating }, long: tech && { score: tech.longTerm.score, rating: tech.longTerm.rating },
        reason: notRatedReason(prism.report.rating), techAsOf: prism.report.technical?.asOf ?? tech?.asOf ?? null }
    : { kind: prism.kind };
  const wlState = useWatchlist(); void wlState;
  const p = s.profile, watch = wl.has(p.symbol);
  const need = (tier: "silver" | "gold", what: string) => { if (has(tier)) return true; upgrade(tier, `${what} come with the ${TIER[tier].n} plan.`); return false; };
  // task #660 (06-ab2): adding is split out so the report's list menu can add to a chosen list; the plan checks are the same as before
  const canAdd = () => {
    if (!need(PLAN_FOR_WATCHLIST as "silver" | "gold", "Watchlist and portfolio tracking")) return false;
    if (!has("gold") && wl.total() >= 30) { upgrade("gold", `Your plan keeps up to ${limitsFor("silver").watchlist_symbols} stocks; ${plansFromText("gold")} keep up to ${nf(limitsFor("gold").watchlist_symbols, 0)}.`); return false; }
    return true;
  };
  const addTo = (listId?: string) => {
    if (!canAdd()) return;
    wl.add(p.symbol, listId);
    const named = listId && wl.get().lists.length > 1 ? wl.get().lists.find((l) => l.id === listId)?.name : undefined;
    toast(`${p.nse || p.symbol} added to ${named ? `"${named}"` : "your watchlist"}.`);
  };
  const toggleWatch = () => {
    if (!watch) { addTo(); return; }
    if (!need(PLAN_FOR_WATCHLIST as "silver" | "gold", "Watchlist and portfolio tracking")) return;
    wl.remove(p.symbol);
    toast(`${p.nse || p.symbol} removed from your watchlist.`);
  };
  return { open, two, isAdmin, seesAll, prism, prismRep, effPlan, prismIn, watch, toggleWatch, canAdd, addTo, need, has };
}
