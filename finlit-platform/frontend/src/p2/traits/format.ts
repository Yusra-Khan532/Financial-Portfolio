// Phase 2, pack 03: the panel's number formats (tabular figures, a true minus sign), as the pack's preview writes them.
const MINUS = "−";
export const num = (v: number | null | undefined, d = 1) => v == null ? "—" : (v < 0 ? MINUS : "") + Math.abs(v).toLocaleString("en-IN", { minimumFractionDigits: d, maximumFractionDigits: d });
/** ₹9,161 Cr, or ₹4.29 L Cr from one lakh crore. */
export const cr = (v: number | null | undefined) => v == null ? "—" : v >= 100000 ? `₹${(v / 100000).toFixed(2)} L Cr` : `₹${Math.round(v).toLocaleString("en-IN")} Cr`;
export const pct = (v: number | null | undefined) => v == null ? "—" : `${num(v)}%`;
export const times = (v: number | null | undefined, d = 1) => v == null ? "—" : `${num(v, d)}×`;
const MON = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
/** "2026-12-07" -> "7 Dec 2026"; "2026-09" -> "Sep 2026". */
export const day = (iso: string | null | undefined) => {
  if (!iso) return null;
  const p = iso.split("-").map(Number);
  if (p.length === 2 && p[1] >= 1 && p[1] <= 12) return `${MON[p[1] - 1]} ${p[0]}`;
  return p.length >= 3 && p[1] >= 1 && p[1] <= 12 ? `${p[2]} ${MON[p[1] - 1]} ${p[0]}` : null;
};
export const COUNT_WORD = ["no", "one", "two", "three", "four", "five"];
