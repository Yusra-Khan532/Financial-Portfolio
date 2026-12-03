// Task #504 (developer file 45, S2 and S4): a technical view's colour and number.
// The views run from -100 to +100, so their colour follows the view's own word (Downtrend red, Sideways neutral, Uptrend green), never the 0-100 Prism
// bands the score cells use (+44 "Uptrend" was red and +1 "Sideways" red). The word and the colour come from the same reading (lib/prismTechnical).
import { MINUS } from "./format";
import { scoreBand as trendBandOf } from "./prismTechnical";

export type TrendChipTone = "lo" | "flat" | "hi";
/** lo for Strong downtrend and Downtrend, flat for Sideways, hi for Uptrend and Strong uptrend; null without a reading. */
export function trendTone(score: number | null | undefined): TrendChipTone | null {
  const b = trendBandOf(score ?? null);
  return b === "na" ? null : b === "strongpos" || b === "pos" ? "hi" : b === "neutral" ? "flat" : "lo";
}
/** S4: round first, then sign; zero has no sign (a reading of -0.3 read "−0"). The page's true minus sign. */
export function formatSigned(value: number): string {
  const n = Math.round(value);
  if (!Number.isFinite(n) || n === 0) return "0";
  return n > 0 ? `+${n}` : `${MINUS}${Math.abs(n)}`;
}
