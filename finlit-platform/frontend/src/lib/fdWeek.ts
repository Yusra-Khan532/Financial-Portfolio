// Task #616 (pack 02): Your week ahead. The words and rows of the three panels, from the server's answers: POST /api/me/week-ahead (meets and record dates
// of the member's companies, from their exchange filings) and GET /api/results/calendar (board meetings on results). Pure helpers; dates only, never advice.
import type { CalDayOut } from "./resultsCalendar";

export type WeekMeet = { symbol: string; company: string | null; filed: string; on: string | null; link: string | null };
export type WeekRecord = { symbol: string; company: string | null; what: string; on: string | null; filed: string; link: string | null };
export type WeekAnswer = { today: string; from: string; to: string; filedTo: string | null; companies: number; meetDays: number; ahead: number;
  meets: WeekMeet[]; resched: WeekMeet[]; records: WeekRecord[]; recent: WeekRecord[] };

const MON = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
/** "2026-12-09" -> "9 Dec" */
export const dm = (iso: string) => `${+iso.slice(8, 10)} ${MON[+iso.slice(5, 7) - 1]}`;
const addDay = (iso: string, n: number) => { const d = new Date(iso + "T00:00:00Z"); d.setUTCDate(d.getUTCDate() + n); return d.toISOString().slice(0, 10); };

/** "7 to 13 Dec", or "28 Dec to 3 Jan" across a month */
export function weekLine(from: string, to: string): string {
  return from.slice(5, 7) === to.slice(5, 7) ? `${+from.slice(8, 10)} to ${dm(to)}` : `${dm(from)} to ${dm(to)}`;
}

/** The date pill: "Today", "Tomorrow" or "9 Dec"; `past` for a date gone by. */
export function pill(iso: string, today: string): { label: string; past: boolean; hot: boolean } {
  if (iso === today) return { label: "Today", past: false, hot: true };
  if (iso === addDay(today, 1)) return { label: "Tomorrow", past: false, hot: false };
  return { label: dm(iso), past: iso < today, hot: false };
}

export type CalRow = { key: string; name: string; date: string; more: number };
/** Each company the calendar names, day by day; a day with more companies than it names gets one "and N more" row. */
export function calRows(days: readonly CalDayOut[]): CalRow[] {
  const out: CalRow[] = [];
  for (const d of [...days].sort((a, b) => a.date.localeCompare(b.date))) {
    d.names.forEach((name, i) => out.push({ key: `${d.date}-${i}`, name, date: d.date, more: 0 }));
    if (d.n > d.names.length) out.push({ key: `${d.date}-more`, name: "", date: d.date, more: d.n - d.names.length });
  }
  return out;
}
/** How many companies the calendar has in all. */
export const calCount = (days: readonly CalDayOut[]) => days.reduce((a, d) => a + d.n, 0);

const PURPOSE: Record<string, string> = { dividend: "Dividend record date", bonus: "Bonus record date", split: "Split record date", buyback: "Buyback record date",
  "rights issue": "Rights issue record date", scheme: "Record date for a scheme", interest: "Record date for interest", redemption: "Record date for redemption" };
/** The server's "Record date · bonus" / "AGM" / "EGM" in plain words. */
export function whatWord(what: string): string {
  if (what === "AGM") return "Annual general meeting";
  if (what === "EGM") return "Extraordinary general meeting";
  const p = what.split(" · ")[1];
  return (p && PURPOSE[p]) || "Record date";
}

/** "LICI filed a change to its analyst meet (4 Dec)." per company */
export const reschedLine = (r: readonly WeekMeet[]) => r.map((m) => `${m.symbol} filed a change to its analyst or investor meet (${dm(m.filed)}).`).join(" ");

/** The section's line under its title. */
export function weekNote(d: WeekAnswer | undefined, n: number): string {
  const who = n === 0 ? "Results, meetings and record dates for the companies you hold and follow"
    : `Results, meetings and record dates for the ${n.toLocaleString("en-IN")} ${n === 1 ? "company" : "companies"} you hold and follow`;
  return d ? `${who} · ${weekLine(d.from, d.to)}` : who;
}

/** The meets panel's sub-line. */
export function meetsLine(d: WeekAnswer): string {
  const n = d.meets.length;
  if (!n) return `Schedules filed in the last ${d.meetDays} days of filings`;
  return `${n} of your companies filed a schedule in the last ${d.meetDays} days of filings; the dates are in each filing`;
}

/** A company's label: its NSE symbol, or its name when the code is a bare BSE number (the #246 rule). */
export const codeLabel = (symbol: string, name: string | null | undefined) => (/^\d+$/.test(symbol) && name ? name : symbol);

export const MEETS_SHOWN = 4;
export type WeekPanel = "res" | "meet" | "rec";
export const WEEK_PANELS: readonly [WeekPanel, string][] = [["res", "Results"], ["meet", "Analyst meets"], ["rec", "Record dates"]];
