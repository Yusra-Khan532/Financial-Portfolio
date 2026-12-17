// Task #709 (the team's V3 "Filing desk" pack, src/lib/filters.js and docs/DATA-CONTRACT.md, ported to the real feed): the filters, the facet
// counts, the quick views, the day groups and the mapping from the site's feed (lib/feed.ts FeedItem) to the pack's item. Pure: no React here.
// Real volume is about 8,700 filings in 30 days, so the pack's "load everything and filter here" cannot work: duration, scope, search and the
// announcement type go to the server (GET /api/feed, GET /api/feed/counts, both exact); only the tone is read from the filings loaded so far, and
// every count that covers only the loaded filings says so in plain words (loadedLine, feedCountText).
import { FEED_TOPICS, headline, isoMinus, shortName, type FeedItem, type FeedTopic } from "../lib/feed";
import { reasonGroup, type NotScored } from "../lib/notScored";
import { safeUrl } from "../lib/safe";
import { TONE_ORDER, toneKey, type ToneKey } from "./tone";

/** The feed this page reads: exchange news, results filings and documents (filings only: never the results calendar's dates). */
export const KIND = "news,result,document" as const;
/** The "documents" topic: investor meets and call updates (the most filed category of all), presentations, transcripts and reports (task #536). */
export const DOCS_LABEL = "Investor meets, presentations & reports";
/** The pack's 12 announcement types: FinLit's 11 topics (backend finlit/feed.py TOPICS), then the documents topic. */
export const ANNOUNCEMENT_TYPES: { key: FeedTopic; label: string }[] = [...FEED_TOPICS.map(([key, label]) => ({ key: key as FeedTopic, label })), { key: "documents", label: DOCS_LABEL }];
export const typeLabel = (k: FeedTopic | string | undefined | null): string => ANNOUNCEMENT_TYPES.find((t) => t.key === k)?.label ?? "Other updates";

/** Quick views (pills above the workspace): each sets the tone and type filters. */
export type QuickView = { id: string; label: string; tones: ToneKey[]; types: FeedTopic[] };
export const QUICK_VIEWS: QuickView[] = [
  { id: "all", label: "Everything", tones: [], types: [] },
  { id: "lean", label: "Leaning one way", tones: ["pos", "neg"], types: [] },
  { id: "orders", label: "Orders & contracts", tones: [], types: ["orders"] },
  { id: "mgmt", label: "Management & board", tones: [], types: ["people"] },
  { id: "money", label: "Shares & fund raising", tones: [], types: ["capital"] },
  { id: "results", label: "Results", tones: [], types: ["results"] },
  { id: "decks", label: "Presentations & calls", tones: [], types: ["documents"] },
];

export type DurationId = "today" | "7" | "30" | "90";
export const DURATIONS: { id: DurationId; label: string; full: string; days: number }[] = [
  { id: "today", label: "Today", full: "Today", days: 0 },
  { id: "7", label: "7D", full: "Last 7 days", days: 7 },
  { id: "30", label: "30D", full: "Last 30 days", days: 30 },
  { id: "90", label: "90D", full: "Last 90 days", days: 90 },
];
/** The server applies a date window of up to two months (backend finlit/auth/routes.py feed, feed_counts); 90 days pages back from the newest
 *  filings without a window and is cut here at its first day, and its counts cover the last 62 days, which the page says. */
export const WINDOW_MAX = 62;

export type Scope = "top" | "watch" | "portfolio";
export type Filters = { query: string; scope: Scope; duration: DurationId; tones: ToneKey[]; types: FeedTopic[]; /** one exchange category within the types (task #536) */ sub: string };
export const DEFAULT_FILTERS: Filters = { query: "", scope: "top", duration: "30", tones: [], types: [], sub: "" };

/** Rows a day shows before "Show all N" (pack config ROWS_PER_DAY). */
export const ROWS_PER_DAY = 15;
/** Seconds each filing stays in the reader during Play digest (pack config DIGEST_SECONDS). */
export const DIGEST_SECONDS = 4;
/** Filings asked for per page, newest first. */
export const PAGE = 60;
/** With a tone picked, older pages load by themselves until this many filings match, at most AUTO_PAGES pages (the old page's rule). */
export const AUTO_ROWS = 20, AUTO_PAGES = 8;

/** The pack's item (docs/DATA-CONTRACT.md §1), with its tone. */
export type NsItem = { id: string; date: string; symbol: string; company: string; headline: string; score: number | null; routine: boolean;
  type: string; topic: FeedTopic; subtype: string; pdfUrl: string | null; tone: ToneKey;
  /** task #736: why there is no score (the server's reason), null when there is one or the server gave none */ notScored?: NotScored | null };

/** FeedItem → the pack's item: the score only when the model read it (a routine filing, or one not read yet, has none), the type from FinLit's
 *  topic (documents → the 12th type), the exchange's own category as the subtype, a safe PDF address, the IST date the server keeps. */
export function fromFeed(i: FeedItem): NsItem {
  const s = i.sentiment;
  const routine = !!s && s.band === "routine";
  const score = s && !routine && typeof s.score === "number" ? s.score : null;
  const topic: FeedTopic = i.topic ?? (i.kind === "result" ? "results" : i.kind === "document" ? "documents" : "other");
  return {
    id: String(i.id), date: i.date, symbol: i.symbol ?? "", company: i.company ? shortName(i.company) : i.symbol ?? (i.source || "Market news"),
    headline: headline(i), score, routine, type: typeLabel(topic), topic, subtype: i.category ?? "", pdfUrl: safeUrl(i.link), tone: toneKey(score),
    notScored: score === null ? i.notScored ?? null : null,
  };
}

/** The first day a duration shows (Today: today). */
export const fromOf = (d: DurationId, today: string): string => isoMinus(today, DURATIONS.find((x) => x.id === d)!.days);
/** The days the server's window covers for a duration (90 days: the last 62). */
export const windowDays = (d: DurationId) => Math.min(DURATIONS.find((x) => x.id === d)!.days, WINDOW_MAX);
/** The span a count covers, in words: "today", "in the last 30 days"; 90 days counts the last 62 and says so. */
export const spanWords = (d: DurationId) => (d === "today" ? "today" : `in the last ${windowDays(d)} days`);

export function countByTone(items: Pick<NsItem, "tone">[]): Record<ToneKey, number> {
  const c = Object.fromEntries(TONE_ORDER.map((k) => [k, 0])) as Record<ToneKey, number>;
  items.forEach((it) => { c[it.tone]++; });
  return c;
}
/** Task #736: what the Not scored filings loaded are, by reason, for the tone card's help: "Of the 59 loaded: 12 routine filings, 40 with no words
 *  of their own to read, 7 new since the last reading." Empty when none is Not scored. */
export function notScoredNote(items: Pick<NsItem, "tone" | "routine" | "notScored">[]): string {
  const none = items.filter((i) => i.tone === "none");
  if (!none.length) return "";
  const c = { routine: 0, nowords: 0, new: 0 };
  none.forEach((i) => { c[reasonGroup(i.notScored, i.routine)]++; });
  const parts = [c.routine && `${nf(c.routine)} routine ${c.routine === 1 ? "filing" : "filings"}`,
    c.nowords && `${nf(c.nowords)} with no words of ${c.nowords === 1 ? "its" : "their"} own to read`,
    c.new && `${nf(c.new)} new since the last reading`].filter(Boolean);
  return `Of the ${nf(none.length)} loaded: ${parts.join(", ")}.`;
}

/** The tone filter (client side, on the filings loaded). */
export const byTone = <T extends Pick<NsItem, "tone">>(items: T[], tones: ToneKey[]) => (tones.length ? items.filter((i) => tones.includes(i.tone)) : items);

/** The server's counts (GET /api/feed/counts, every filter but the type) → one exact count per announcement type. The documents topic is not in the
 *  answer's topic list (backend TOPICS has the 11): it is the total less the 11 topics, the same answer, so it is exact too. */
export function typeCountsOf(c: { total: number; topics: [string, string, number][] } | undefined): Record<string, number> | null {
  if (!c) return null;
  const out: Record<string, number> = Object.fromEntries(ANNOUNCEMENT_TYPES.map((t) => [t.key, 0]));
  let topics = 0;
  for (const [k, , n] of c.topics) if (k in out && k !== "documents") { out[k] = n; topics += n; }
  out.documents = Math.max(0, c.total - topics);
  return out;
}

/** Every announcement type counted over the filings loaded: exact when the whole view is loaded (used then, so a 90-day view counts all 90 days). */
export function countByType(items: Pick<NsItem, "topic">[]): Record<string, number> {
  const out: Record<string, number> = Object.fromEntries(ANNOUNCEMENT_TYPES.map((t) => [t.key, 0]));
  items.forEach((i) => { if (i.topic in out) out[i.topic]++; });
  return out;
}

export const sameSet = <T,>(a: T[], b: T[]) => a.length === b.length && [...a].map(String).sort().join("|") === [...b].map(String).sort().join("|");
/** A quick view is "on" when the tone and type filters equal its own. */
export const viewOn = (v: QuickView, f: Pick<Filters, "tones" | "types">) => sameSet(f.tones, v.tones) && sameSet(f.types, v.types);

const nf = (n: number) => n.toLocaleString("en-IN");
const fil = (n: number) => (n === 1 ? "filing" : "filings");
/** The plain words under the tone cards: what the tone counts cover. `filtered`: a scope, search, company or type narrows the view. */
export function loadedLine(loaded: number, filed: number | null, d: DurationId, more: boolean, filtered = false): string {
  const all = DURATIONS.find((x) => x.id === d)!;
  if (!more) return `Tone of all ${nf(loaded)} ${fil(loaded)}${filtered ? " in this view" : ""} filed ${d === "today" ? "today" : `in the last ${all.days} days`}.`;
  return `Tone of the ${nf(loaded)} newest ${fil(loaded)} loaded${filed !== null ? `, of ${nf(filed)} ${filtered ? "that match, " : ""}filed ${spanWords(d)}` : ""}.`;
}
/** The feed toolbar's count. */
export function feedCountText(shown: number, loaded: number, filed: number | null, more: boolean, toneOn: boolean): string {
  if (toneOn) return `${nf(shown)} of the ${nf(loaded)} ${fil(loaded)} loaded · newest first`;
  if (!more) return `${nf(loaded)} ${fil(loaded)} · newest first`;
  return `${nf(loaded)} ${fil(loaded)} loaded${filed !== null ? ` of ${nf(filed)}` : ""} · newest first`;
}

/** "Today · Mon 14 Dec", "Yesterday · Sun 13 Dec", else "Fri 11 Dec" (the year when it is not this year). */
export function dayLabel(iso: string, today: string): string {
  const d = new Date(iso + "T00:00:00Z");
  const sameYear = iso.slice(0, 4) === today.slice(0, 4);
  const label = d.toLocaleDateString("en-GB", { weekday: "short", day: "numeric", month: "short", year: sameYear ? undefined : "numeric", timeZone: "UTC" }).replace(",", "");
  const diff = Math.round((Date.parse(today + "T00:00:00Z") - d.getTime()) / 86_400_000);
  return diff === 0 ? `Today · ${label}` : diff === 1 ? `Yesterday · ${label}` : label;
}

/** Newest-first items by day, keeping the order. */
export function groupByDay<T extends { date: string }>(items: T[]): { date: string; rows: T[] }[] {
  const out: { date: string; rows: T[] }[] = [];
  items.forEach((it) => { const l = out[out.length - 1]; if (l && l.date === it.date) l.rows.push(it); else out.push({ date: it.date, rows: [it] }); });
  return out;
}

/** The ticker: the leaning filings loaded, then the 7 newest neutral ones (pack §5.1). */
export const tickerOf = (items: NsItem[]) => items.filter((i) => i.tone === "pos" || i.tone === "neg").concat(items.filter((i) => i.tone === "neu").slice(0, 7));

/** Each tick needs 3px and a 2px gap (pack §5.3); days are 24px apart and at least 64px wide (room for the day's foot). */
export const TICK = 5, DAY_GAP = 24, DAY_MIN = 64;
/** How many of the newest filings (newest first) fit on a tape this wide, whole days or part of the oldest one. */
export function tapeFit(items: { date: string }[], width: number): number {
  let used = -DAY_GAP, n = 0, day = "", inDay = 0;
  for (const it of items) {
    if (it.date !== day) { day = it.date; inDay = 0; used += DAY_GAP + DAY_MIN; }
    inDay++;
    if (inDay * TICK > DAY_MIN) used += TICK;
    if (used > width) break;
    n++;
  }
  return n;
}

/** Why a view is empty (pack §5.6, with the reason each time). */
export function emptyText(o: { duration: DurationId; scope: Scope; nScope: number; newest: string | null; today: string; more: boolean; toneOn: boolean; filtered: boolean }): string {
  if (o.toneOn && o.more) return "No filing of this tone among those loaded. Load older filings, or pick another tone.";
  if (o.scope === "watch" && !o.nScope) return "Your watchlist has no companies yet. Use Watch in the reader to follow a company's filings here.";
  if (o.scope === "portfolio" && !o.nScope) return "Add holdings in My portfolio to see their filings here.";
  if (o.duration === "today" && !o.filtered) return `Nothing filed yet today${o.newest && o.newest < o.today ? ` — the newest filings are from ${dayLabel(o.newest, o.today).replace(/^Yesterday · .*/, "yesterday")}` : ""}.`;
  if (o.scope === "watch") return "No filings from your watchlist in these dates. Try a longer duration.";
  if (o.scope === "portfolio") return "No filings from your portfolio in these dates. Try a longer duration.";
  return "No filings match these filters.";
}
