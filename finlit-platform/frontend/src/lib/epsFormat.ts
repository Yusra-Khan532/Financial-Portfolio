// Task #630: one way to print the P/E, EPS & PEG calculator's figures, in the cards, the key-results strip, the working under each card, the tables and the
// growth explainer, so a working line always uses the precision the card shows (points 6, 7 and 15):
// - en-IN grouping everywhere (1,00,000.00), and a real minus sign;
// - a value under 1 (an EPS of ₹0.09995) keeps 4 significant digits instead of rounding to ₹0.10;
// - a large value is compact (₹1.23 lakh, ₹12.50 cr, ₹1.76 lakh cr), so it fits its card and never breaks inside the number;
// - a positive ratio that would round to 0.00 reads "<0.01";
// - an exponent is a superscript (⁵, ⁿ), never a caret.
import { MINUS, round2 } from "./epsCalc";

const SIG4 = new Intl.NumberFormat("en-IN", { minimumSignificantDigits: 4, maximumSignificantDigits: 4 });
const FIXED = new Map<number, Intl.NumberFormat>();
const fixed = (v: number, d: number) => {
  let f = FIXED.get(d);
  if (!f) { f = new Intl.NumberFormat("en-IN", { minimumFractionDigits: d, maximumFractionDigits: d }); FIXED.set(d, f); }
  return f.format(v);
};
const LAKH_CRORE = 1e12, CRORE = 1e7, LAKH = 1e5;

/** Size and digits of a number, no sign: compact from 1 lakh (lakh, cr, lakh cr), 4 significant digits under 1 (when `small`), else 2 decimals. */
function body(abs: number, small: boolean): string {
  if (abs >= LAKH_CRORE) return fixed(round2(abs / LAKH_CRORE), 2) + " L Cr";   // task #660 L (SW-15): the site's "L Cr" and "Cr"
  if (abs >= CRORE) return fixed(round2(abs / CRORE), 2) + " Cr";
  if (abs >= LAKH) return fixed(round2(abs / LAKH), 2) + " lakh";
  if (small && abs > 0 && abs < 1) return SIG4.format(abs);
  return fixed(round2(abs), 2);
}
const sign = (v: number) => (v < 0 && body(Math.abs(v), true) !== "0.00" ? MINUS : "");
const bad = (v: number | null | undefined): v is null | undefined => v == null || !Number.isFinite(v);

/** A plain number for a working line or a table: "1,000.50", "0.09995", "−20.00", "1.76 lakh cr". */
export const numText = (v: number | null | undefined): string => (bad(v) ? "—" : sign(v) + body(Math.abs(v), true));
/** Rupees: "₹10.00", "₹0.09995", "−₹2.00", "₹1.76 lakh cr". */
export const rupees = (v: number | null | undefined): string => (bad(v) ? "—" : sign(v) + "₹" + body(Math.abs(v), true));
/** A positive ratio (P/E, PEG) to 2 decimals, "<0.01" when it would round to 0.00. */
export const ratioText = (v: number | null | undefined): string => (bad(v) ? "—" : v > 0 && v < 0.005 ? "<0.01" : sign(v) + body(Math.abs(v), false));
/** A multiple: "30.00x", "<0.01x". PEG is a ratio, not a multiple, so it never takes the x. */
export const multText = (v: number | null | undefined): string => { if (bad(v)) return "—"; const r = ratioText(v); return r + (r.includes(" ") ? " x" : "x"); };
/** A growth rate in a working line, with the same 2 decimals as the other figures: "12.30". */
export const rateText = (v: number): string => sign(v) + fixed(round2(Math.abs(v)), 2);

const SUP: Record<string, string> = { "0": "⁰", "1": "¹", "2": "²", "3": "³", "4": "⁴", "5": "⁵", "6": "⁶", "7": "⁷", "8": "⁸", "9": "⁹", n: "ⁿ", t: "ᵗ" };
/** "(1 + g)^n" -> "(1 + g)ⁿ", "^5" -> "⁵": glossary formulas and the page's own text show exponents as superscripts. */
export const supText = (s: string): string => s.replace(/\^(\d+|[nt])\b/g, (_, e: string) => [...e].map((c) => SUP[c] ?? c).join(""));
