// Task #616 (pack 04): 04 News, results and IPOs. Pure helpers for the three panels: Just reported (or Results this week for the whole market),
// IPOs open now and Filings. Sources: the results filings (GET /api/feed?kind=result), the results calendar, GET /api/ipos and the exchange filings
// (GET /api/feed?kind=news). The IPO panel never shows a grey-market premium (GMP); it describes, never advises.
import type { Ipo } from "./ipo";
import type { ResultLine } from "./dashboard";
import { dm } from "./fdWeek";

const DAY = 864e5;
const addDays = (iso: string, n: number) => new Date(Date.parse(iso + "T00:00:00Z") + n * DAY).toISOString().slice(0, 10);
const daysBetween = (a: string, b: string) => Math.round((Date.parse(b + "T00:00:00Z") - Date.parse(a + "T00:00:00Z")) / DAY);

/** "Today", "Yesterday", "3 days ago", else "4 Dec". */
export function agoWord(iso: string, today: string): string {
  const n = daysBetween(iso.slice(0, 10), today);
  return n <= 0 ? "Today" : n === 1 ? "Yesterday" : n < 7 ? `${n} days ago` : dm(iso);
}

/** "Reported today", "Reported yesterday", "Reported 3 days ago", else "Reported 4 Dec". */
export function reportedWord(iso: string, today: string): string {
  const a = agoWord(iso, today);
  return "Reported " + (a === "Today" || a === "Yesterday" ? a.toLowerCase() : a);
}

/** Results filed (not board-meeting dates) in the last `days` days up to today, newest first: the "Just reported" rows. */
export function reported(lines: readonly ResultLine[], today: string, days = 14): ResultLine[] {
  const from = addDays(today, -days);
  return lines.filter((l) => l.text !== "Board meets on results" && l.date >= from && l.date <= today).sort((a, b) => b.date.localeCompare(a.date));
}

/** The IPO panel's pill: "Closes today" and "Closes tomorrow" stand out; otherwise "Closes 15 Dec". */
export function closesPill(close: string, today: string): { label: string; hot: boolean } {
  const n = daysBetween(today, close);
  return n <= 0 ? { label: "Closes today", hot: true } : n === 1 ? { label: "Closes tomorrow", hot: true } : { label: `Closes ${dm(close)}`, hot: false };
}

const inr0 = (v: number) => "₹" + Math.round(v).toLocaleString("en-IN");
/** "Mainboard · ₹120 to ₹127 · ₹733 Cr": board, price band and size, the parts that are known. */
export function ipoLine(i: Pick<Ipo, "kind" | "priceLow" | "priceHigh" | "issueSizeCr">): string {
  const band = i.priceHigh ? (i.priceLow && i.priceLow < i.priceHigh ? `${inr0(i.priceLow)} to ${inr0(i.priceHigh)}` : `Up to ${inr0(i.priceHigh)}`) : "Price band not out yet";
  const size = i.issueSizeCr ? `${inr0(i.issueSizeCr)} Cr` : null;
  return [i.kind === "sme" ? "SME" : "Mainboard", band, size].filter(Boolean).join(" · ");
}

/** "3.42× subscribed" from the overall figure; until the exchange reports one, says so. */
export function subscribed(i: Pick<Ipo, "details">): string {
  const x = i.details?.subscription?.overall;
  if (x == null) return "Subscription not reported yet";
  return `${x.toLocaleString("en-IN", { minimumFractionDigits: 2, maximumFractionDigits: 2 })}× subscribed`;
}

/** The open issues, closing soonest first, and the announced ones, opening soonest first. */
export function ipoLists(all: readonly Ipo[], today?: string): { open: Ipo[]; next: Ipo[] } {
  // task #748 P3 (01 §04): with today, the issues closing today come first, then by how many times they are subscribed, then by close
  const sub = (i: Ipo) => i.details?.subscription?.overall ?? -1, td = (i: Ipo) => (today && i.closeDate <= today ? 0 : 1);
  return { open: all.filter((i) => i.status === "open").sort((a, b) => (today ? td(a) - td(b) || sub(b) - sub(a) : 0) || a.closeDate.localeCompare(b.closeDate) || a.name.localeCompare(b.name)),
    next: all.filter((i) => i.status === "upcoming").sort((a, b) => a.openDate.localeCompare(b.openDate) || a.name.localeCompare(b.name)) };
}

/** The panel's second line: how many open next week (Monday to Sunday after this one), else how many more are announced. */
export function ipoSub(next: readonly Pick<Ipo, "openDate">[], today: string): string {
  const dow = (new Date(today + "T00:00:00Z").getUTCDay() + 6) % 7, mon = addDays(today, 7 - dow), sun = addDays(mon, 6);
  const nw = next.filter((i) => i.openDate >= mon && i.openDate <= sun).length;
  if (nw) return `${nw} more open next week`;
  return next.length ? `${next.length} more announced` : "No other issue announced yet";
}

/** Filings panel line. With the member's stocks chosen and nothing of theirs in the last `days` days, it says so and shows the whole market. */
export function filingsSub(scope: "mine" | "market", newestMine: string | null, today: string, days = 3): { line: string; fallBack: boolean } {
  if (scope === "market") return { line: "Exchange filings, newest first", fallBack: false };
  if (newestMine && daysBetween(newestMine.slice(0, 10), today) <= days) return { line: "From your stocks, newest first", fallBack: false };
  return { line: newestMine ? `None from your stocks since ${dm(newestMine)} · the whole market` : "None from your stocks yet · the whole market", fallBack: true };
}

/** The header line under the title, for each scope. */
export const newsNote = (scope: "mine" | "market") => scope === "mine"
  ? "Results and filings from what you hold and follow, and every IPO open now"
  : "The whole market: results due, every IPO open now and the latest filings";

export const NEWS_SHOWN = 3;   // task #748 P3 (01 §04): 3 rows each, then See all (the side panel)
export type NewsPanel = "rep" | "ipo" | "fil";
export const NEWS_PANELS: readonly [NewsPanel, string][] = [["rep", "Results"], ["ipo", "IPO"], ["fil", "Filings"]];
