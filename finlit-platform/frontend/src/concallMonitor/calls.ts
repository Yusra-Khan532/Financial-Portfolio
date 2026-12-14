// Task #714 (the "Deck wall" pack, src/lib/calls.js): pure helpers, no React. The site's own API answer (GET /api/concalls, lib/concalls.ts) is mapped to
// the pack's DATA-CONTRACT `Call`; nothing is made up. Where the contract asks for something the API does not give, the field carries null and the
// page shows the reason (intimationUrl: the company's letter is not always in the filings FinLit read).
import type { Call } from "../lib/concalls";
import { dayLabel as siteDayLabel, timeText } from "../lib/concalls";
import { dateFormat } from "../lib/format";
import type { CallType } from "./content";

/** The pack's `Call` (docs/DATA-CONTRACT.md), with the API's own reasons kept beside each blank and the API answer itself (`raw`) for the AI summary. */
export type DeckCall = {
  id: string;
  date: string | null;
  company: string;
  symbol: string;
  type: CallType;
  quarter: string | null;
  time: string | null;
  hasDeck: boolean;
  deckUrl: string | null;
  deckFiled: string | null;
  deckPages: number | null;
  /** the company's letter to NSE about the call: the schedule ("announcing the call"), else the recording letter; null when neither is filed */
  intimationUrl: string | null;
  letterKind: "schedule" | "recording" | null;
  letterFiled: string | null;
  hasAiSummary: boolean;
  note: string | null;
  /** the API's reasons, shown wherever a blank is shown */
  timeWhy: string;
  deckWhy: string;
  summaryWhy: string | null;
  upcoming: boolean;
  mine: "portfolio" | "watchlist" | null;
  raw: Call;
};

/** "Tamilnad Mercantile Bank Ltd" -> "Tamilnad Mercantile Bank" (the contract's display name, without the trailing "Ltd"). */
export const cleanName = (name: string) => name.replace(/\s+(Ltd\.?|Limited)$/i, "").trim() || name;

export function toDeckCall(c: Call): DeckCall {
  const letter = c.schedule ? { kind: "schedule" as const, doc: c.schedule } : c.listen?.letter ? { kind: "recording" as const, doc: c.listen.letter } : null;
  return {
    id: c.id, date: c.date, company: cleanName(c.name), symbol: c.symbol, type: c.kind === "Investor call" ? "investor" : "earnings", quarter: c.quarter || null,
    time: timeText(c.timeLabel), hasDeck: !!c.ppt?.doc, deckUrl: c.ppt?.doc?.link ?? null, deckFiled: c.ppt?.doc?.filed ?? null, deckPages: c.ppt?.doc?.pages ?? null,
    intimationUrl: letter?.doc.link ?? null, letterKind: letter?.kind ?? null, letterFiled: letter?.doc.filed ?? null,
    hasAiSummary: !!c.summary?.link, note: c.date ? null : c.dateNote,
    timeWhy: c.timeNote || "Time not stated in the filings", deckWhy: c.ppt?.why || "No investor presentation filed with this call.",
    summaryWhy: c.summary?.link ? null : c.summary?.why || null, upcoming: !!c.upcoming, mine: c.mine ?? null, raw: c,
  };
}

/** A day heading: the site's form ("Thu, 10 Dec", and "Today · …" / "Yesterday · …" / "Tomorrow · …"); undated calls have their own last group. */
export const UNDATED = "Date not stated in the filing";
export const dayLabel = (iso: string | null, now?: Date) => (iso ? siteDayLabel(iso, now) : UNDATED);
/** "Thu, 10 Dec" with no Today/Yesterday (the Ready to read cards and the window's other calls). */
export const dayShort = (iso: string | null) => (iso ? dateFormat({ weekday: "short", day: "numeric", month: "short" }).format(new Date(iso + "T00:00:00")) : "Date not stated");
/** "Thu, 10 Dec 2026" (the window's When box: the year is the call's own, never assumed). */
export const dayLong = (iso: string | null) => (iso ? dateFormat({ weekday: "short", day: "numeric", month: "short", year: "numeric" }).format(new Date(iso + "T00:00:00")) : UNDATED);
export const filedOn = (iso: string | null) => (iso ? dateFormat({ day: "numeric", month: "short", year: "numeric" }).format(new Date(iso + "T00:00:00")) : null);

/** Two-letter initials from the company name, for the tile. One-word names (Coforge, UPL) use their first two letters. */
export function initials(name: string): string {
  const words = name.replace(/[^A-Za-z ]/g, " ").split(" ").filter(Boolean);
  if (!words.length) return name.slice(0, 2).toUpperCase();
  return (words.length === 1 ? words[0].slice(0, 2) : words.slice(0, 2).map((w) => w[0]).join("")).toUpperCase();
}

/** What the card's hover bar says the call has. */
export function filedLabel(c: Pick<DeckCall, "hasDeck" | "hasAiSummary">): string {
  if (c.hasDeck && c.hasAiSummary) return "Deck + AI summary";
  if (c.hasDeck) return "Deck only";
  if (c.hasAiSummary) return "AI summary only";
  return "Filing only";
}

/** The two filters the server does not run (the filing's time, and "Show only this day"): applied to the calls loaded on the page. */
export type LocalFilters = { time: boolean; day: string | null };
export function filterLocal(calls: DeckCall[], f: LocalFilters): DeckCall[] {
  return calls.filter((c) => (!f.time || !!c.time) && (!f.day || c.date === f.day));
}

/** Groups by date, keeping the order given. Undated calls always go last, in one group, so they never split a day in two. */
export function groupByDay(list: DeckCall[]): { key: string; rows: DeckCall[] }[] {
  const map = new Map<string, DeckCall[]>();
  for (const c of list) {
    const k = c.date || "none";
    if (!map.has(k)) map.set(k, []);
    map.get(k)!.push(c);
  }
  const groups = [...map.entries()].map(([key, rows]) => ({ key, rows }));
  return [...groups.filter((g) => g.key !== "none"), ...groups.filter((g) => g.key === "none")];
}

/** The server's filters plus the two local ones: is any filter on (for "Clear all")? */
export type Filters = { q: string; kind: string; has: string[]; quarter: string; scope: string; time: boolean; day: string | null };
export const isFiltered = (f: Filters) => !!(f.q.trim() || f.kind || f.has.length || f.quarter || f.scope !== "all" || f.time || f.day);

/** "Show only this day" must show the whole day: how many of its calls are still to load (the server's count for that day minus the loaded ones). */
export function dayMissing(day: string, loaded: DeckCall[], days: Record<string, number> | undefined): number {
  const have = loaded.filter((c) => c.date === day).length;
  return Math.max(0, (days?.[day] ?? have) - have);
}

/** The quarter pills: the two quarters with the most calls (newest first, as the server orders them), then "Not stated"; the rest go in "More". */
export function quarterPills(facet: { v: string; n: number }[] | undefined, chosen: string): { pills: string[]; more: { v: string; n: number }[] } {
  const named = (facet ?? []).filter((x) => x.v !== "none" && x.n > 0);
  const top = new Set([...named].sort((a, b) => b.n - a.n).slice(0, 2).map((x) => x.v));
  if (chosen && chosen !== "none") top.add(chosen);
  const pills = named.filter((x) => top.has(x.v)).map((x) => x.v);
  if (chosen && chosen !== "none" && !pills.includes(chosen)) pills.push(chosen);
  if ((facet ?? []).some((x) => x.v === "none") || chosen === "none") pills.push("none");
  return { pills, more: named.filter((x) => !top.has(x.v)) };
}
