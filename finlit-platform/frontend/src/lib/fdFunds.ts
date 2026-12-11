// Task #616 (pack 06): 06 Your funds this week. Pure helpers for the half card's three stacked parts:
// - SIP debits this week: worked out from the member's own dated buys (two buys in back-to-back months, the same amount within 1%, within 3 days of the
//   same day of the month, read as a monthly SIP; its next debit is that day next month), one line each: fund, plan, amount, date pill.
// - Fund manager changed: not stored with dates (POST /api/me/funds-week says why), so a plain line, never a guess.
// - Slipped in its category: POST /api/me/funds-week, the fund's Mutual Fund Score rank in its category, last week's quarter against this week's.
// "Sample funds" (generic names, never real schemes) only while the member has no funds of their own. Describes; never advice.
import type { Holding as MfHolding } from "./mfPortfolio";
import { dm } from "./fdWeek";

export type FundsAnswer = { today: string; locked: boolean; plan: string; asOf: string | null; managers: { available: boolean; why: string };
  funds: Record<string, { now: Q; was: Q | null; slipped: boolean }> };
type Q = { rank: number | null; of: number | null; q: number | null; asOf: string };
export type Sip = { code: number; name: string; plan: string; amount: number; date: string; day: number };
export type Slip = { code: number; name: string; was: number; now: number; rank: number; of: number };

const DAY = 864e5;
const iso = (t: number) => new Date(t).toISOString().slice(0, 10);
const t0 = (d: string) => Date.parse(d + "T00:00:00Z");
/** The same day `n` months on, kept inside the month (31 Jan + 1 month = 28 or 29 Feb). */
export function addMonths(d: string, n: number, day = +d.slice(8, 10)): string {
  const y = +d.slice(0, 4), m = +d.slice(5, 7) - 1 + n, last = new Date(Date.UTC(y, m + 1, 0)).getUTCDate();
  return iso(Date.UTC(y, m, Math.min(day, last)));
}
const monthsApart = (a: string, b: string) => (+b.slice(0, 4) - +a.slice(0, 4)) * 12 + (+b.slice(5, 7) - +a.slice(5, 7));

/** "Direct · growth" from the fund's plan and option. */
export const planWords = (h: Pick<MfHolding, "plan" | "option">) => [h.plan, h.option?.toLowerCase()].filter(Boolean).join(" · ");

/** The fund's monthly SIP read from its buys, or null: its last two buys a month apart, the same amount (within 1%), on about the same day (3 days). */
export function sipOf(h: MfHolding): { amount: number; day: number; last: string } | null {
  const buys = (h.lines ?? []).filter((l) => l.side !== "sell" && l.boughtOn && (l.invested ?? 0) > 0).sort((a, b) => a.boughtOn!.localeCompare(b.boughtOn!));
  if (buys.length < 2) return null;
  const b = buys[buys.length - 1], a = buys[buys.length - 2];
  const amt = b.invested as number, prev = a.invested as number;
  if (monthsApart(a.boughtOn!, b.boughtOn!) !== 1 || Math.abs(amt - prev) > 0.01 * Math.max(amt, prev)) return null;
  const want = addMonths(a.boughtOn!, 1);
  if (Math.abs(t0(want) - t0(b.boughtOn!)) > 3 * DAY) return null;
  return { amount: amt, day: +a.boughtOn!.slice(8, 10), last: b.boughtOn! };
}

/** SIP debits due from today to six days on, soonest first. A SIP whose last buy is over two months behind is left out (stopped, or not kept up). */
export function sipsThisWeek(holdings: readonly MfHolding[], today: string): Sip[] {
  const end = iso(t0(today) + 6 * DAY), out: Sip[] = [];
  for (const h of holdings) {
    const s = sipOf(h);
    if (!s) continue;
    let next = addMonths(s.last, 1, s.day), n = 1;
    while (next < today && n < 3) { n += 1; next = addMonths(s.last, n, s.day); }
    if (next < today || next > end) continue;
    out.push({ code: h.code, name: h.name ?? `Scheme ${h.code}`, plan: planWords(h), amount: Math.round(s.amount), date: next, day: s.day });
  }
  return out.sort((x, y) => x.date.localeCompare(y.date) || x.name.localeCompare(y.name));
}

/** 1st, 2nd, 3rd, 4th … 11th, 12th, 13th … 21st. */
export const ordinal = (n: number) => n + (n % 100 >= 11 && n % 100 <= 13 ? "th" : ["th", "st", "nd", "rd"][n % 10] ?? "th");
const QW = ["top quarter", "second quarter", "third quarter", "bottom quarter"];
export const quarterWord = (q: number) => QW[q - 1] ?? "";
/** The member's funds that slipped a quarter in their category this week, the biggest moves first. */
export function slipsOf(a: FundsAnswer | undefined, holdings: readonly MfHolding[]): Slip[] {
  if (!a || a.locked) return [];
  const seen = new Set<number>(), out: Slip[] = [];
  for (const h of holdings) {
    const f = a.funds[String(h.code)];
    if (seen.has(h.code) || !f?.slipped || !f.was?.q || !f.now.q || f.now.rank == null || f.now.of == null) continue;
    seen.add(h.code);
    out.push({ code: h.code, name: h.name ?? `Scheme ${h.code}`, was: f.was.q, now: f.now.q, rank: f.now.rank, of: f.now.of });
  }
  return out.sort((x, y) => (y.now - y.was) - (x.now - x.was) || x.name.localeCompare(y.name));
}

/** "11 to 17 Dec": the seven days the card covers. */
export const weekChip = (today: string) => { const end = iso(t0(today) + 6 * DAY); return `${dm(today)} to ${dm(end)}`; };
export const rupees0 = (v: number) => "₹" + Math.round(v).toLocaleString("en-IN");
/** The pack's samples, with generic names only (never a real scheme). */
export const SAMPLE_SIPS = [{ name: "Flexi cap fund", plan: "Direct · growth", amount: 10000, when: "10 Dec" }, { name: "Mid cap fund", plan: "Direct · growth", amount: 5000, when: "12 Dec" }];
