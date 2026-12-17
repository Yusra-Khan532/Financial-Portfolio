// Task #715 part B (Discover pack of 13 Dec 2026, 04 §2): the number and text formats of All companies and Earnings calls. Pure, tested in format.test.ts.
//   missing  "—" (em dash, muted, title "No figure"), never a minus sign (live bug C7)
//   minus    "−" (U+2212) everywhere; Indian digit grouping (1,35,101)
//   percent  one decimal with its sign; above +999% shows ">+999%"
//   market cap  ₹ crore, no decimals ("₹1,55,954 Cr"); below the 52-week high: one decimal, no sign, "At the high" under 0.05%
//   P/E one decimal; ROCE one decimal, "n.m." beyond ±999% (live bug E17); tone: the word, then the score with its sign
import { shortName } from "../../../lib/companyLabel";
export const MINUS = "−";
export const NOFIG = "—";
export const NOFIG_TITLE = "No figure";
const MON = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];

const ok = (n: number | null | undefined): n is number => typeof n === "number" && Number.isFinite(n);

/** Indian digit grouping of a whole number: 135101 -> "1,35,101"; a negative number gets the true minus. */
export function inGroup(n: number): string {
  const neg = n < 0;
  let s = String(Math.round(Math.abs(n)));
  if (s.length > 3) {
    const last = s.slice(-3); let rest = s.slice(0, -3); const p: string[] = [];
    while (rest.length > 2) { p.unshift(rest.slice(-2)); rest = rest.slice(0, -2); }
    if (rest) p.unshift(rest);
    s = p.join(",") + "," + last;
  }
  return (neg && s !== "0" ? MINUS : "") + s;
}
/** A count: "1,483". */
export const count = (n: number | null | undefined) => (ok(n) ? inGroup(n) : NOFIG);
/** A signed percent move or median: "+48.5%", "−23.7%", "+0.9%", ">+999%", "—". */
export function pct(n: number | null | undefined): string {
  if (!ok(n)) return NOFIG;
  if (n > 999) return ">+999%";
  const r = Math.round(Math.abs(n) * 10) / 10;
  const [i, d] = r.toFixed(1).split(".");
  const sign = r === 0 ? "" : n > 0 ? "+" : MINUS;
  return sign + inGroup(Number(i)) + "." + d + "%";
}
/** "up" / "dn" / "" by sign, for the green and red of a move (a missing figure is neither). */
export const sign = (n: number | null | undefined): "up" | "dn" | "" => (!ok(n) || Math.round(n * 10) === 0 ? "" : n > 0 ? "up" : "dn");
/** Below the 52-week high: one decimal, no sign; "At the high" within 0.05%. */
export function belowHigh(n: number | null | undefined): string {
  if (!ok(n)) return NOFIG;
  const v = Math.abs(n);
  if (v < 0.05) return "At the high";
  const [i, d] = v.toFixed(1).split(".");
  return inGroup(Number(i)) + "." + d + "%";
}
/** Market value in ₹ crore, no decimals, in the site's one spelling (task #660, lib/money): "₹1,55,954 Cr". */
export const crore = (n: number | null | undefined) => (ok(n) ? "₹" + inGroup(n) + " Cr" : NOFIG);
/** P/E, one decimal. */
export function pe(n: number | null | undefined): string {
  if (!ok(n)) return NOFIG;
  const [i, d] = Math.abs(n).toFixed(1).split(".");
  return (n < 0 && Number(i + "." + d) !== 0 ? MINUS : "") + inGroup(Number(i)) + "." + d;
}
/** ROCE, one decimal with %, "n.m." beyond ±999% (live bug E17: 1,61,292.5%). */
export function roce(n: number | null | undefined): string {
  if (!ok(n)) return NOFIG;
  if (Math.abs(n) > 999) return "n.m.";
  return pe(n) + "%";
}
/** The tone of a presentation: "Very positive" ≥ 0.6, "Positive" ≥ 0.2, "Neutral" above −0.2, else "Negative"; then the score with its sign. */
export function toneWord(n: number | null | undefined): string | null {
  if (!ok(n)) return null;
  return n >= 0.6 ? "Very positive" : n >= 0.2 ? "Positive" : n > -0.2 ? "Neutral" : "Negative";
}
export function toneText(n: number | null | undefined): string {
  if (!ok(n)) return NOFIG;
  const s = Math.abs(n).toFixed(2);
  return `${toneWord(n)} · ${Number(s) === 0 ? "" : n > 0 ? "+" : MINUS}${s}`;
}
const parts = (d: string | null | undefined): [number, number, number] | null => {
  const m = /^(\d{4})-(\d{2})-(\d{2})/.exec(d ?? "");
  return m ? [Number(m[1]), Number(m[2]), Number(m[3])] : null;
};
/** "13 Nov". */
export const dShort = (d: string | null | undefined) => { const p = parts(d); return p ? `${p[2]} ${MON[p[1] - 1]}` : ""; };
/** "14 Nov 2026". */
export const dLong = (d: string | null | undefined) => { const p = parts(d); return p ? `${p[2]} ${MON[p[1] - 1]} ${p[0]}` : ""; };
/** A company's name as shown: without a trailing "Ltd" / "Limited" (the Dashboard's helper, lib/companyLabel shortName); the full name stays on hover. */
export const shown = (n: string) => shortName(n) || n;
/** "1 company" / "2 companies" with Indian grouping. */
export const plural = (n: number, one: string, many: string) => `${inGroup(n)} ${n === 1 ? one : many}`;
/** The address part of a name, as the site builds it (an earnings-call topic: "Management Guidance & Outlook" -> "management-guidance-and-outlook"):
 *  lower case, "&" -> "and", every other sign -> "-" (04 §1.2). */
export const slug = (s: string) => s.toLowerCase().replace(/&/g, "and").replace(/[^a-z0-9]+/g, "-").replace(/^-|-$/g, "");
