// Task #630: one way to print the P/E, EPS & PEG calculator's figures, in the cards, the key-results strip, the working under each card, the tables and the
// growth explainer, so a working line always uses the precision the card shows (points 6, 7 and 15):
// - en-IN grouping everywhere (1,00,000.00), and a real minus sign;
// - a large value is compact (₹1.23 L, ₹12.50 Cr, ₹1.76 lakh Cr), so it fits its card and never breaks inside the number;
// - a positive ratio that would round to 0.00 reads "<0.01";
// - an exponent is a superscript (⁵, ⁿ), never a caret.
// Task #732 (QA report Q07 and "One standard for every calculator"): a value under 1 has 3 decimals (₹0.313), not 4 significant digits (₹0.3125, or
// ₹0.000000009313 for a tiny one); anything under one paisa reads "< ₹0.01"; lakh crore is "lakh Cr", never "L Cr"; lakh is "L", as on every calculator.
import { MINUS, round2 } from "./epsCalc";

const FIXED = new Map<number, Intl.NumberFormat>();
const fixed = (v: number, d: number) => {
  let f = FIXED.get(d);
  if (!f) { f = new Intl.NumberFormat("en-IN", { minimumFractionDigits: d, maximumFractionDigits: d }); FIXED.set(d, f); }
  return f.format(v);
};
const LAKH_CRORE = 1e12, CRORE = 1e7, LAKH = 1e5;

/** Size and digits of a number, no sign: compact from 1 lakh (L, Cr, lakh Cr), 3 decimals under 1 (when `small`), else 2 decimals. */
function body(abs: number, small: boolean): string {
  if (abs >= LAKH_CRORE) return fixed(round2(abs / LAKH_CRORE), 2) + " lakh Cr";   // task #732: lakh crore with the lakh in words, never "L Cr"
  if (abs >= CRORE) return fixed(round2(abs / CRORE), 2) + " Cr";
  if (abs >= LAKH) return fixed(round2(abs / LAKH), 2) + " L";
  if (small && abs > 0 && abs < 1) return fixed(Math.round(abs * 1000 * (1 + Number.EPSILON)) / 1000, 3);   // rupees: ₹0.313
  return fixed(round2(abs), 2);
}
/** Task #732 (Q07): under one paisa a figure reads "< 0.01" (a loss: "> −0.01"), never with 9 zeros. */
const TINY = 0.005;
/** Task #732 (one standard): beyond ₹1,00,000 lakh crore a figure reads "> 1,00,000 lakh Cr" instead of a run of digits (the exact figure is in the cell's title). */
const HUGE = 1e17;
const edge = (v: number, rs: string): string | null => (v !== 0 && Math.abs(v) < TINY ? (v < 0 ? `> ${MINUS}${rs}0.01` : `< ${rs}0.01`) : Math.abs(v) >= HUGE ? (v < 0 ? `< ${MINUS}` : "> ") + rs + "1,00,000 lakh Cr" : null);
const sign = (v: number) => (v < 0 && body(Math.abs(v), true) !== "0.00" ? MINUS : "");
const bad = (v: number | null | undefined): v is null | undefined => v == null || !Number.isFinite(v);

const SIG3 = new Intl.NumberFormat("en-IN", { minimumSignificantDigits: 3, maximumSignificantDigits: 3, maximumFractionDigits: 6 });
/** A plain number for a working line or a table (an input such as 0.0001 crore shares, or a figure): under 1 it keeps 3 significant digits, so an input is
 *  echoed as typed and never as "< 0.01"; under 0.000001 it reads "< 0.000001". */
export const numText = (v: number | null | undefined): string => {
  if (bad(v)) return "—";
  const a = Math.abs(v);
  if (a > 0 && a < 1) return a < 1e-6 ? (v < 0 ? `> ${MINUS}0.000001` : "< 0.000001") : (v < 0 ? MINUS : "") + SIG3.format(a);
  return edge(v, "") ?? sign(v) + body(a, true);
};
/** Rupees: "₹10.00", "₹0.313", "< ₹0.01", "−₹2.00", "₹1.76 lakh Cr". */
export const rupees = (v: number | null | undefined): string => (bad(v) ? "—" : edge(v, "₹") ?? sign(v) + "₹" + body(Math.abs(v), true));
/** A rupee figure without its ₹ sign, for a working line or a table column headed in ₹: the cards' own precision ("0.100", "1,073.74", "2.15 lakh Cr"). */
export const moneyNum = (v: number | null | undefined): string => rupees(v).replace("₹", "");
/** A positive ratio (P/E, PEG) to 2 decimals, "<0.01" when it would round to 0.00. */
export const ratioText = (v: number | null | undefined): string => (bad(v) ? "—" : v > 0 && v < 0.005 ? "<0.01" : sign(v) + body(Math.abs(v), false));
/** A multiple: "30.00x", "<0.01x". PEG is a ratio, not a multiple, so it never takes the x. */
export const multText = (v: number | null | undefined): string => { if (bad(v)) return "—"; const r = ratioText(v); return r + (r.includes(" ") ? " x" : "x"); };
/** A growth rate in a working line, with the same 2 decimals as the other figures: "12.30". */
export const rateText = (v: number): string => sign(v) + fixed(round2(Math.abs(v)), 2);

const SUP: Record<string, string> = { "0": "⁰", "1": "¹", "2": "²", "3": "³", "4": "⁴", "5": "⁵", "6": "⁶", "7": "⁷", "8": "⁸", "9": "⁹", n: "ⁿ", t: "ᵗ" };
/** "(1 + g)^n" -> "(1 + g)ⁿ", "^5" -> "⁵": glossary formulas and the page's own text show exponents as superscripts. */
export const supText = (s: string): string => s.replace(/\^(\d+|[nt])\b/g, (_, e: string) => [...e].map((c) => SUP[c] ?? c).join(""));
