// Task #926: the figures the redesigned page states about FinLit, each from one place, with where it comes from. The approved design carried sample
// figures that were out of date (45 tools, 8,500+ funds scored, 60,000+ documents, 44 functions); the page shows these instead.
import { COMPANIES_FLOOR, COMPANIES_TEXT } from "../../lib/companyCount";
import { FIGURE, STATS } from "../../lib/platformTools";
import { AREA_COUNT, PLANS, TOOL_COUNT, countWord, roundedCount } from "../goliveData";

const stat = (label: string) => STATS.find((s) => s.label === label)!.value;

/** Measured, not counted by the page: a floor of the figure on the day it was read. */
export const MEASURED = {
  /** documents FinLit AI searches, split page by page: 11,883 on 25 Dec 2026 (/api/mf/status, run:index-documents, totals.indexed) */
  documents: 11_800,
  /** read-only functions FinLit AI can call: 54 on 25 Dec 2026 (backend finlit/ask/tools.py, TOOLS) */
  functions: 50,
} as const;

const num = (n: number) => n.toLocaleString("en-IN");
const scored = FIGURE["fund-health-score"][0];   // "1,200+", as on the Mutual Fund Score's own card

export const TOKENS: Record<string, string> = {
  COMPANIES: COMPANIES_TEXT,
  COMPANIES_T: num(COMPANIES_FLOOR),
  COMPANIES_N: String(COMPANIES_FLOOR),
  FUNDS: stat("Mutual funds"),
  FUNDS_SCORED: scored,
  FUNDS_SCORED_T: scored.replace("+", ""),
  FUNDS_SCORED_N: scored.replace(/\D/g, ""),
  DOCS: `${num(MEASURED.documents)}+`,
  DOCS_T: num(MEASURED.documents),
  DOCS_N: String(MEASURED.documents),
  FUNCTIONS: `${MEASURED.functions}+`,
  FUNCTIONS_N: String(MEASURED.functions),
  AREAS: countWord(AREA_COUNT),
  AREAS_L: countWord(AREA_COUNT).toLowerCase(),
  TOOLS: String(TOOL_COUNT),
  TOOLS_ROUND: roundedCount(TOOL_COUNT),
  FREE_TOOLS: String(PLANS.cnt[0]),
};

/** Puts the values in the page's {{TOKENS}}; an unknown one is an error, never a blank on the page. */
export function withFigures(text: string, more: Record<string, string> = {}): string {
  return text.replace(/\{\{([A-Z_]+)\}\}/g, (_m, k: string) => {
    const v = more[k] ?? TOKENS[k];
    if (v === undefined) throw new Error(`no value for {{${k}}}`);
    return v;
  });
}
