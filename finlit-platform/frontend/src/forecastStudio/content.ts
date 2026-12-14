// Task #722: the studio's words (the pack's config/content.js), for the site's models. Information only: describe, never advise.
export type Mode = "model" | "all" | "own";
export const MODES: [Mode, string][] = [["model", "Our statistical model"], ["all", "All five methods, side by side"], ["own", "Your assumptions"]];
export const TITLE = "Revenue, profit & EPS forecast";
export const LEAD = "See where a company’s sales, profit and earnings per share could go over the next 1 to 5 years — from its own reported results, with a tested range around the estimates.";
/** The gate exactly as before task #722 (title and points unchanged). */
export const GATE_TITLE = "Profit and revenue forecasting";
export const GATE_POINTS = ["Revenue and net profit estimates for the next 1, 3 or 5 years, drawn after the reported years", "Every input, its weight and its contribution shown, with the reason for any blank", "Use our model, or set your own expected growth rate for each input", "Statistical models tested on past results, each estimate with a range, yearly or quarterly"];
export const SHORT_DISCLAIMER = "Estimates from past results, not a prediction or advice. Information only, not investment advice.";
/** The FY the "Up to year" list starts from, the horizon the FinLit growth model's weights use for it (1 year: short, 2-3: mid, 4-5: long). */
export const horizonFor = (h: number) => (h <= 1 ? "short" : h <= 3 ? "mid" : "long") as "short" | "mid" | "long";
