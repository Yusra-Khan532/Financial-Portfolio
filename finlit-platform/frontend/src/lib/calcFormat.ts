// Task #732 (the team's calculators QA report of 12 Dec 2026, "One standard for every calculator"): one way to print the calculators' figures, so the
// P/E, DCF, reverse valuation, SIP, Sharpe and Sortino pages stop formatting each on their own:
// - Indian grouping (12,34,567) and the true minus "−", never a hyphen;
// - rupees in ₹, ₹ L (lakh), ₹ Cr (crore) and ₹ L Cr (lakh crore) (the site's one spelling since task #660 SW-15, guarded by lib/units660l.test.ts; the QA report's complaint was the 10 digits in front of it, which the ceiling removes); never a Western "k";
// - 2 decimals for rupees from ₹1, 3 decimals below ₹1, and "< ₹0.01" below one paisa (never ₹0.000000009313);
// - 2 decimals for percentages; "0.00%" with no sign when a value rounds to zero; "> 99.9%" instead of a rounded 100.0% gap;
// - a return above 1,000% as the multiple the money grows by ("×7.16 crore"), never a 12-digit percentage;
// - an amount beyond any real one (more than ₹1,00,000 lakh crore) as "> ₹1,00,000 L Cr", the exact figure kept for a tooltip or a table.
// Chart axes take round ticks in one unit and one precision (axisTicks).

export const MINUS = "−";
const LAKH = 1e5, CRORE = 1e7, LAKH_CRORE = 1e12;
/** Above ₹1,00,000 lakh crore (₹10^17, several hundred times India's yearly GDP) a card says "more than" instead of printing the figure. */
export const RUPEE_CEILING = 1e17;

const NF = new Map<string, Intl.NumberFormat>();
/** en-IN grouping with exactly `d` decimals, no sign. */
export const grp = (v: number, d = 0): string => {
  const k = String(d);
  let f = NF.get(k);
  if (!f) { f = new Intl.NumberFormat("en-IN", { minimumFractionDigits: d, maximumFractionDigits: d }); NF.set(k, f); }
  return f.format(Math.abs(v));
};
/** Round half away from zero, correcting binary noise (1.005 -> 1.01). */
export const roundTo = (x: number, d: number) => { const m = 10 ** d; return Math.sign(x) * Math.round(Math.abs(x) * m * (1 + Number.EPSILON)) / m; };
const bad = (v: number | null | undefined): v is null | undefined => v == null || !Number.isFinite(v);
/** A hyphen-minus in a number typed or built elsewhere, turned into the true minus sign: "-5" -> "−5". */
export const trueMinus = (s: string | number): string => String(s).replace(/(^|[\s(])-(?=\d|\.\d)/g, `$1${MINUS}`);

/** The size word and its divisor for an amount in rupees (no sign): lakh, crore, lakh crore. */
function unitOf(abs: number): { div: number; unit: string } {
  if (abs >= LAKH_CRORE) return { div: LAKH_CRORE, unit: " L Cr" };
  if (abs >= CRORE) return { div: CRORE, unit: " Cr" };
  if (abs >= LAKH) return { div: LAKH, unit: " L" };
  return { div: 1, unit: "" };
}

/** Rupees, compact from ₹1 lakh: "₹6.25", "₹0.313", "< ₹0.01", "₹12.35 L", "₹1,073.74 Cr", "₹2.15 L Cr", "> ₹1,00,000 L Cr".
 *  `whole`: whole rupees below a lakh (the SIP's ₹5,75,097). */
export function rupeesC(v: number | null | undefined, o: { whole?: boolean; uncapped?: boolean } = {}): string {
  if (bad(v)) return "—";
  const abs = Math.abs(v);
  if (abs >= RUPEE_CEILING && !o.uncapped) return (v < 0 ? "< " + MINUS : "> ") + "₹1,00,000 L Cr";
  if (abs > 0 && abs < 0.005) return v < 0 ? `> ${MINUS}₹0.01` : "< ₹0.01";
  const { div, unit } = unitOf(abs);
  const d = div > 1 ? 2 : o.whole ? 0 : abs < 1 ? 3 : 2;
  const body = grp(roundTo(abs / div, d), d);
  return (v < 0 && Number(body.replace(/,/g, "")) !== 0 ? MINUS : "") + "₹" + body + unit;
}

/** An amount already in ₹ crore (a DCF cash flow, a market value): "₹1,073.74 Cr", "₹2.15 L Cr". A working line or a table shows it in full lakh crore,
 *  never the cards' ceiling (the starting FCF is limited to ₹10,00,000 crore, so this stays a few digits before "L Cr"). */
export const croreC = (v: number | null | undefined): string => (bad(v) ? "—" : rupeesC(v * CRORE, { uncapped: true }));
/** A plain count in Indian words: "7.16 crore", "12.35 lakh", "7,158.30". */
export function countC(v: number, d = 2): string {
  const abs = Math.abs(v);
  const body = abs >= CRORE * 1e5 ? `${grp(roundTo(abs / (CRORE * 1e5), d), d)} lakh crore` : abs >= CRORE ? `${grp(roundTo(abs / CRORE, d), d)} crore` : abs >= LAKH ? `${grp(roundTo(abs / LAKH, d), d)} lakh` : grp(roundTo(abs, d), d);
  return (v < 0 ? MINUS : "") + body;
}

/** A percentage with a sign: "+12.34%", "−3.20%", "0.00%" (no sign when it rounds to zero). Above +1,000% it is the multiple: "×7.16 crore". */
export function pctSigned(v: number | null | undefined, d = 2): string {
  if (bad(v)) return "—";
  if (v > 1000) return "×" + countC(1 + v / 100, 2);
  const r = roundTo(v, d);
  return (r > 0 ? "+" : r < 0 ? MINUS : "") + grp(r, d) + "%";
}
/** Which way a signed percentage reads, for its colour: "" when it rounds to zero at `d` decimals. */
export const tone = (v: number | null | undefined, d = 2): "up" | "down" | "" => (bad(v) ? "" : roundTo(v, d) > 0 ? "up" : roundTo(v, d) < 0 ? "down" : "");
/** A gap that never reads as a rounded 100.0% unless it is one: "72.5%", "> 99.9%". */
export function gapPct(v: number, d = 1): string {
  const a = Math.abs(v), top = 100 - 10 ** -d;
  return a > top && a < 100 ? `> ${grp(top, d)}%` : `${grp(roundTo(a, d), d)}%`;
}

/** Round chart ticks from 0 (or below) to just above `hi`, in one unit and one precision: the labels and the axis margin they need. */
export function axisTicks(lo: number, hi: number, n = 5, fmt: (v: number) => string = rupeesC): { ticks: number[]; labels: string[]; width: number } {
  const lo0 = Math.min(0, lo), hi0 = hi > lo0 ? hi : lo0 + 1;
  const raw = (hi0 - lo0) / Math.max(1, n - 1), mag = 10 ** Math.floor(Math.log10(raw)), f = raw / mag;
  const step = (f <= 1 ? 1 : f <= 2 ? 2 : f <= 2.5 ? 2.5 : f <= 5 ? 5 : 10) * mag;
  const ticks: number[] = [];
  for (let v = Math.floor(lo0 / step) * step; v < hi0 + step * 0.999; v += step) ticks.push(Math.round(v / step) * step);
  const labels = ticks.map(fmt);
  return { ticks, labels, width: Math.max(...labels.map((l) => l.length)) };
}
/** Chart tick labels in rupees that share one unit and one precision: "₹0", "₹5 L", "₹10 L"; "₹0.5 Cr", "₹1.0 Cr", "₹1.5 Cr". */
export function rupeeTicks(ticks: number[]): string[] {
  const top = Math.max(...ticks.map(Math.abs), 0);
  const { div, unit } = unitOf(top);
  const scaled = ticks.map((t) => t / div);
  const d = [0, 1, 2].find((k) => scaled.every((s) => Math.abs(roundTo(s, k) - s) < 1e-9)) ?? 2;
  if (top >= RUPEE_CEILING) {   // beyond any real amount the axis reads in powers of ten ("₹5 × 10²¹"), not in a run of lakh-crore digits
    const e = Math.floor(Math.log10(top)), sup = (n: number) => String(n).split("").map((c) => "⁰¹²³⁴⁵⁶⁷⁸⁹"[Number(c)]).join("");
    const m = ticks.map((t) => t / 10 ** e), dd = [0, 1, 2].find((k) => m.every((x) => Math.abs(roundTo(x, k) - x) < 1e-9)) ?? 2;
    return ticks.map((t, i) => (t === 0 ? "₹0" : (t < 0 ? MINUS : "") + "₹" + grp(Math.abs(m[i]), dd) + " × 10" + sup(e)));
  }
  return ticks.map((t, i) => (t === 0 ? "₹0" : (t < 0 ? MINUS : "") + "₹" + grp(Math.abs(scaled[i]), d) + unit));
}
/** Width in px an SVG tick label needs at a given font size (a digit is about 0.6 em wide). */
export const labelPx = (chars: number, fontPx = 11) => Math.ceil(chars * fontPx * 0.62) + 10;
