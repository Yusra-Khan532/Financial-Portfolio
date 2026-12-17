// Task #616 (pack 05): 05 Dividends. Pure helpers for the half card: Received since 1 Apr (the member's shares held before each ex-date × the amount
// per share as declared, from their own dated buys and sales), Payouts (how many dividends their companies paid them this financial year, and from how
// many companies), Payouts by month (April to now) and Coming up (announced ex-dates with the amount per share; record dates filed without one).
// Source: POST /api/me/dividends (the stored corporate actions the stock page's Dividends section uses). Describes what was paid; never advice.
import type { Holding } from "./portfolio";
import { dm } from "./fdWeek";

export type DivRow = { date: string; type: "interim_dividend" | "final_dividend" | "special_dividend"; amount: number; adjusted: number };
export type DivAnswer = { today: string; fyStart: string; fy: string; ahead: number; companies: Record<string, { dividends: DivRow[] }>; missing: string[] };
export type Paid = { symbol: string; date: string; type: DivRow["type"]; perShare: number; qty: number; rupees: number };
export type Coming = { symbol: string; date: string; what: string; perShare: number | null; filed: boolean };

const EPS = 1e-9;
/** Shares of `symbol` held at the start of `exDate` (bought before it, less sold before it), from the member's own rows. A buy without a date counts as
 *  held all along (it was added without one, usually an old holding); a sale without a date is left out, as the Equity portfolio leaves it to the end. */
export function heldBefore(rows: readonly Holding[], symbol: string, exDate: string): number {
  const s = symbol.toUpperCase();
  let q = 0;
  for (const h of rows) {
    if (!h.owned || h.symbol.toUpperCase() !== s || !(h.qty > 0)) continue;
    if (h.side === "sell") { if (h.date && h.date < exDate) q -= h.qty; }
    else if (!h.date || h.date < exDate) q += h.qty;
  }
  return q > EPS ? q : 0;
}

/** Every dividend the member's shares earned this financial year up to today (ex-date passed, shares held before it), oldest first. */
export function paidSoFar(a: DivAnswer, rows: readonly Holding[]): Paid[] {
  const out: Paid[] = [];
  for (const [symbol, c] of Object.entries(a.companies)) {
    for (const d of c.dividends) {
      if (d.date < a.fyStart || d.date > a.today) continue;
      const qty = heldBefore(rows, symbol, d.date);
      if (qty > 0) out.push({ symbol, date: d.date, type: d.type, perShare: d.amount, qty, rupees: qty * d.amount });
    }
  }
  return out.sort((x, y) => x.date.localeCompare(y.date) || x.symbol.localeCompare(y.symbol));
}

const MON = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
/** Payouts per month from April of this financial year to this month: [{ key: "2026-06", label: "Jun", n }]. */
export function byMonth(paid: readonly Paid[], fyStart: string, today: string): { key: string; label: string; year: number; n: number }[] {
  const out: { key: string; label: string; year: number; n: number }[] = [];
  let y = +fyStart.slice(0, 4), m = 4;
  const endKey = today.slice(0, 7);
  for (;;) {
    const key = `${y}-${String(m).padStart(2, "0")}`;
    out.push({ key, label: MON[m - 1], year: y, n: paid.filter((p) => p.date.startsWith(key)).length });
    if (key >= endKey || out.length >= 12) break;
    m += 1; if (m > 12) { m = 1; y += 1; }
  }
  return out;
}

const KIND: Record<DivRow["type"], string> = { interim_dividend: "Interim dividend", final_dividend: "Final dividend", special_dividend: "Special dividend" };
/** Announced dividends of the companies held now (ex-date after today) with the amount per share, then record dates filed for a dividend whose amount
 *  is not in the data yet (from the week's filings), soonest first. */
export function comingUp(a: DivAnswer, heldNow: ReadonlySet<string>, filed: readonly { symbol: string; what: string; on: string | null }[] = []): Coming[] {
  const out: Coming[] = [];
  for (const [symbol, c] of Object.entries(a.companies)) {
    if (!heldNow.has(symbol)) continue;
    for (const d of c.dividends) if (d.date > a.today) out.push({ symbol, date: d.date, what: KIND[d.type], perShare: d.amount, filed: false });
  }
  for (const r of filed) {
    if (!r.on || r.on <= a.today || !heldNow.has(r.symbol) || !/dividend/i.test(r.what)) continue;
    if (out.some((c) => c.symbol === r.symbol && Math.abs(Date.parse(c.date) - Date.parse(r.on!)) <= 3 * 864e5)) continue;   // the same payout, already listed with its amount
    out.push({ symbol: r.symbol, date: r.on, what: "Dividend record date", perShare: null, filed: true });
  }
  return out.sort((x, y) => x.date.localeCompare(y.date) || x.symbol.localeCompare(y.symbol));
}

/** "FY27 · to 11 Dec": the year and the day the figures run to. */
export const yearChip = (a: Pick<DivAnswer, "fy" | "today">) => `${a.fy} · to ${dm(a.today)}`;
/** "from 92 of your 114 companies". */
export const fromLine = (paid: readonly Paid[], held: number) => `from ${new Set(paid.map((p) => p.symbol)).size} of your ${held} ${held === 1 ? "company" : "companies"}`;
/** "₹11 per share" (paise kept when there are any). */
export const perShare = (v: number) => `₹${v.toLocaleString("en-IN", { minimumFractionDigits: Number.isInteger(v) ? 0 : 2, maximumFractionDigits: 2 })} per share`;
/** The pack's "₹7 a share". */
export const aShare = (v: number) => `₹${v.toLocaleString("en-IN", { minimumFractionDigits: Number.isInteger(v) ? 0 : 2, maximumFractionDigits: 2 })} a share`;
export const rupees0 = (v: number) => "₹" + Math.round(v).toLocaleString("en-IN");
export const COMING_SHOWN = 3;
