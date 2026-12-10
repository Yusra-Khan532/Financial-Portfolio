import { dateFormat } from "./format";
// Monitoring wording (docs/MONITORING.md): one place for how a check's state and record are said, on the public status page and in the console.
export type Up = boolean | null | undefined;
export const stateWord = (up: Up): string => (up === true ? "Up" : up === false ? "Down" : "Not checked yet");
export const stateTone = (up: Up): "gain" | "loss" | "neutral" => (up === true ? "gain" : up === false ? "loss" : "neutral");
/** Task #631 SS1: a check that answers now but failed some of its recent checks is "Degraded", not a green "Up" (the status page said "Everything
 *  is up" while News and filings had passed 87% of its last 100 checks). The line is 99% of the checks the checker returned. */
export const GOOD_PCT = 99;
export const isDegraded = (up: Up, goodPct: number | null | undefined, checks: number): boolean => up === true && goodPct != null && checks > 0 && goodPct < GOOD_PCT;
export const healthWord = (up: Up, goodPct: number | null | undefined, checks: number): string => (isDegraded(up, goodPct, checks) ? "Degraded" : stateWord(up));
export const healthTone = (up: Up, goodPct: number | null | undefined, checks: number): "gain" | "loss" | "neutral" | "gold" => (isDegraded(up, goodPct, checks) ? "gold" : stateTone(up));
/** "100% of the last 48 checks were good": never claims more history than the checker returned. */
export const recordLine = (goodPct: number | null | undefined, checks: number): string =>
  goodPct == null || !checks ? "No checks recorded yet" : `${Number.isInteger(goodPct) ? goodPct : goodPct.toFixed(1)}% of the last ${checks} check${checks === 1 ? " was" : "s were"} good`;
export const when = (iso: string | null | undefined): string => {
  if (!iso) return "not yet";
  const d = new Date(iso);
  return Number.isNaN(d.getTime()) ? "not yet" : dateFormat({ day: "numeric", month: "short", hour: "2-digit", minute: "2-digit", timeZone: "Asia/Kolkata" }).format(d) + " IST";
};
