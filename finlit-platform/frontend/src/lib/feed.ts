import { useInfiniteQuery, useQuery } from "@tanstack/react-query";
import { apiGet } from "./api";
import type { NotScored } from "./notScored";
import type { Sentiment } from "./sentiment";
import { dateFormat, unwrapQuotes } from "./format";
import { capFirst } from "./dots";

export type FeedItem = { id: number; kind: "news" | "result" | "document"; title: string; symbol: string | null; company: string | null; source: string | null; link: string | null; date: string; category: string | null; period: string | null; summary: string | null; auto: boolean; topic?: FeedTopic;
  /** task #365: the sentiment of its wording (-1 .. +1 and its band), null while not scored yet */ sentiment?: Sentiment | null;
  /** task #736: why it has no score (lib/notScored.ts), null when it has one */ notScored?: NotScored | null;
  /** task #793 (FinLit AI plan C5): the filing's one-line summary, made by rules from its own text on the server (finlit/filing_lines.py); exchange
   *  filings only */ line?: string | null;
  /** task #793: the filing's kind in plain words (Results, Investor presentation, Order win, ...) */ lineKind?: string | null };
/** FinLit's own topics above the exchange's category, in the order the News & filings page shows them (backend: finlit/feed.py TOPICS). */
export const FEED_TOPICS = [["results", "Results"], ["orders", "Orders & contracts"], ["people", "Management & board"], ["deals", "Deals & tie-ups"],
  ["capital", "Shares & fund raising"], ["rating", "Credit rating"], ["legal", "Regulatory & legal"], ["meetings", "Meetings & votes"],
  ["business", "Business updates"], ["compliance", "Compliance filings"], ["other", "Other updates"]] as const;
export type FeedTopic = (typeof FEED_TOPICS)[number][0] | "documents";
type FeedOpts = { scoped?: boolean; symbols?: string[]; q?: string; limit?: number; fresh?: boolean; from?: string; to?: string; upcoming?: boolean; manual?: boolean; before?: string;
  /** with `before`: the id of the last item shown, so a busy day cut by `limit` continues where it stopped */ beforeId?: number;
  /** leave out the results calendar's dates: filings only */ filed?: boolean; topics?: FeedTopic[];
  /** one exchange category, exact (task #309) */ category?: string };
/** `kind` may name several kinds: "news,result" is the News & filings page (exchange news and results filings together). */
export type Kinds = FeedItem["kind"] | `${FeedItem["kind"]},${FeedItem["kind"]}` | `${FeedItem["kind"]},${FeedItem["kind"]},${FeedItem["kind"]}`;
export const feedUrl = (kind: Kinds, opts: FeedOpts, sym: string) => `/api/feed?kind=${kind}&limit=${opts.limit || 100}${sym ? `&symbol=${encodeURIComponent(sym)}` : ""}${opts.q ? `&q=${encodeURIComponent(opts.q)}` : ""}${opts.from && opts.to ? `&from_date=${opts.from}&to_date=${opts.to}` : ""}${opts.upcoming ? "&upcoming=true" : ""}${opts.manual ? "&manual=true" : ""}${opts.before ? `&before=${opts.before}` : ""}${opts.before && opts.beforeId ? `&before_id=${opts.beforeId}` : ""}${opts.filed ? "&filed=true" : ""}${opts.topics?.length ? `&topic=${opts.topics.join(",")}` : ""}${opts.category ? `&category=${encodeURIComponent(opts.category)}` : ""}`;
/** The query key of one feed list (useFeed), so a page can cancel and ask again for exactly that list (task #660, 01-1). */
export const feedKey = (kind: Kinds, opts: FeedOpts = {}) => {
  const sym = (opts.symbols || []).slice(0, 60).join(","), none = !!opts.scoped && !sym;
  return ["feed", kind, none ? "(none)" : sym, opts.q || "", opts.limit || 100, !!opts.fresh, opts.from || "", opts.to || "", !!opts.upcoming, !!opts.manual, opts.before || "", opts.beforeId || 0, !!opts.filed, (opts.topics || []).join(",")] as const;
};
export const useFeed = (kind: Kinds, opts: FeedOpts = {}) => {
  const sym = (opts.symbols || []).slice(0, 60).join(","), none = !!opts.scoped && !sym;   // "only my watchlist" with an empty watchlist is no companies, not all of them
  return useQuery({
    queryKey: feedKey(kind, opts), staleTime: 60_000, retry: 1,
    queryFn: () => none ? Promise.resolve<FeedItem[]>([]) : apiGet<{ items: FeedItem[] }>(feedUrl(kind, opts, sym), opts.fresh ? { cache: "reload" } : undefined).then((r) => r.items),
  });
};
/** Pages of the feed, newest first: each "Show more" asks for the items after the last one loaded (its date and id). */
export const useFeedPages = (kind: Kinds, opts: Omit<FeedOpts, "before" | "beforeId"> = {}) => {
  const sym = (opts.symbols || []).slice(0, 60).join(","), none = !!opts.scoped && !sym, limit = opts.limit || 60;
  return useInfiniteQuery({
    queryKey: ["feed-pages", kind, none ? "(none)" : sym, opts.q || "", limit, !!opts.filed, (opts.topics || []).join(","), opts.category || "", opts.from || "", opts.to || ""], staleTime: 60_000, retry: 1,
    initialPageParam: null as null | { before: string; beforeId: number },
    queryFn: ({ pageParam }) => none ? Promise.resolve<FeedItem[]>([]) : apiGet<{ items: FeedItem[] }>(feedUrl(kind, { ...opts, limit, ...(pageParam || {}) }, sym)).then((r) => r.items),
    getNextPageParam: (last) => last.length < limit ? undefined : { before: last[last.length - 1].date, beforeId: last[last.length - 1].id },
  });
};
/** GET /api/feed/counts: the numbers for the News & filings page's topic chips and dropdowns, for a date window (task #309). Topics are counted
 *  with every filter but the topic, categories with every filter but the category, days and the total with all of them. */
export type FeedCounts = { from: string; to: string; total: number; topics: [FeedTopic, string, number][]; categories: [string, number][]; days: [string, number][];
  /** task #727: [day, topic, n] for the News & filings pulse grid (counted with every filter but the topic); absent from a server before #727 */
  day_topics?: [string, FeedTopic, number][] };
export const useFeedCounts = (kind: Kinds, opts: Pick<FeedOpts, "scoped" | "symbols" | "q" | "filed" | "topics" | "category" | "from" | "to"> = {}) => {
  const sym = (opts.symbols || []).slice(0, 60).join(","), none = !!opts.scoped && !sym;
  const url = `/api/feed/counts?kind=${kind}${sym ? `&symbol=${encodeURIComponent(sym)}` : ""}${opts.q ? `&q=${encodeURIComponent(opts.q)}` : ""}${opts.filed ? "&filed=true" : ""}`
    + `${opts.topics?.length ? `&topic=${opts.topics.join(",")}` : ""}${opts.category ? `&category=${encodeURIComponent(opts.category)}` : ""}${opts.from && opts.to ? `&from_date=${opts.from}&to_date=${opts.to}` : ""}`;
  return useQuery({
    queryKey: ["feed-counts", none ? "(none)" : url], staleTime: 60_000, retry: 1,
    queryFn: () => none ? Promise.resolve<FeedCounts>({ from: opts.from || "", to: opts.to || "", total: 0, topics: [], categories: [], days: [] }) : apiGet<FeedCounts>(url),
  });
};
export const dayLabel = (iso: string) => {
  const d = new Date(iso + "T00:00:00"), t = new Date(new Date().toLocaleDateString("en-CA", { timeZone: "Asia/Kolkata" }) + "T00:00:00");   // "today" is the Indian market day, whatever the browser clock says
  const diff = Math.round((d.getTime() - t.getTime()) / 86_400_000);
  const base = dateFormat({ weekday: "short", day: "numeric", month: "short", year: d.getFullYear() === t.getFullYear() ? undefined : "numeric" }).format(d);
  return diff === 0 ? `Today · ${capFirst(base)}` : diff === 1 ? `Tomorrow · ${capFirst(base)}` : diff === -1 ? `Yesterday · ${capFirst(base)}` : base;
};
/** What the Documents page calls a filing. Task #218: NSE files meeting notices as "Analysts/Institutional Investor Meet/Con. Call Updates", so "investor" or
 *  "analyst" alone no longer makes an investor presentation (8 of Reliance's 9 "presentations" were such notices); a transcript is checked before a
 *  presentation. FinLit AI uses the same rule (backend finlit/ask/pages.py doc_type), so the page and the AI agree. */
export const docType = (i: Pick<FeedItem, "category" | "title">): string => {
  const s = `${i.category || ""} ${i.title}`.toLowerCase();
  return /annual report|integrated report/.test(s) ? "Annual report" : /transcript|concall|earnings call/.test(s) ? "Call transcript" : /presentation/.test(s) ? "Investor presentation" : /prospectus|offer document|\brhp\b|\bdrhp\b/.test(s) ? "Offer document" : /result/.test(s) ? "Results filing" : "Other filing";
};

/** The Indian market day today, as YYYY-MM-DD. */
export const todayIST = (now = new Date()) => now.toLocaleDateString("en-CA", { timeZone: "Asia/Kolkata" });
export const isoMinus = (iso: string, days: number) => new Date(Date.parse(iso + "T00:00:00Z") - days * 86_400_000).toISOString().slice(0, 10);
/** The headline as the company filed it, without the repeated parts: a leading "Category:" and "X Limited has informed the Exchange about/that".
 *  Shared by the News & filings page and the Company timeline (task #470). */
export function headline(e: Pick<FeedItem, "title" | "category"> & { line?: string | null }): string {
  // task #793: the server's line for the filing (the same line FinLit AI reads), when it has made one
  if (e.line && e.line.trim()) return e.line.trim();
  let t = String(e.title || "").trim();
  if (e.category && t.toLowerCase().startsWith(e.category.toLowerCase() + ":")) t = t.slice(e.category.length + 1).trim();
  const m = t.match(/^(.{2,120}?)\s+(?:Limited|Ltd\.?|LIMITED)\s+has\s+(?:informed|submitted to)\s+the\s+Exchange\s*(?:,\s*)?(?:regarding|about|that|of)?\s*/i);
  if (m) t = t.slice(m[0].length);
  // the server stores "Category: " and the first 140 characters of a long filing, cut mid-word (backend finlit/feed.py rows_from_announcements; its
  // truncated_title, the sentiment gate and filing_text read that exact shape, so it is tidied here, for display only)
  const clipped = !!e.category && String(e.title || "").startsWith(e.category + ": ") && String(e.title).length >= e.category.length + 2 + TITLE_CLIP - 3;   // the server strips a trailing space or colon after the cut
  return t ? tidyTitle(t, clipped) : e.title;
}

/** Task #542 (item 23): how long a filing's title may run on a row before it is cut at a word with "…". */
export const TITLE_CLIP = 140;
// Common filing words that exchanges write in Title Case ("General Updates", "Press Release"); only these are lowered, so names stay as filed.
const FILING_WORDS = new Set(("update updates release outcome meeting meetings result results allotment appointment intimation approval project projects "
  + "merger amalgamation general press financial statement statements newspaper publication advertisement clarification resignation cessation change record "
  + "date dividend credit rating investor investors analyst analysts presentation transcript conference call schedule postal ballot notice closure trading "
  + "window shareholding pattern compliance certificate report reports audited un-audited unaudited standalone consolidated quarter quarterly half year "
  + "ended annual order orders contract agreement copy letter letters loss shares share debentures warrants buyback issue preferential "
  + "allocation redemption interest payment payments acquisition incorporation subsidiary").split(" "));
// Abbreviations kept in capitals when a title filed in capitals is put in sentence case.
const KEEP_CAPS = new Set("SEBI NSE BSE LODR ESOP ESOS ESPS AGM EGM NCD NCDS IPO QIP CSR ESG CEO CFO MD KMP ISIN RTA SAST PIT FY H1 H2 Q1 Q2 Q3 Q4 USD INR RBI NCLT GST II III IV LLP".split(" "));

/** An exchange title for display (task #542 item 23): without wrapping quotes, in sentence case (a title filed in capitals is lowered; Title Case filing
 *  words such as "General Updates" are lowered; names stay as filed), without a trailing full stop, and cut at a word with "…" when it runs long or the
 *  server already cut it (`clipped`). The full title stays in the link's tooltip. */
export function tidyTitle(raw: string, clipped = false): string {
  let t = String(raw || "").replace(/\s+/g, " ").trim();
  t = unwrapQuotes(t);   // task #542: wrapping quotes, doubled ones and one whose closing half the exchange cut away
  if (t.length > 3 && !/[a-z]/.test(t)) {   // filed in capitals
    t = t.split(" ").map((w) => (KEEP_CAPS.has(w.replace(/[^A-Z0-9]/g, "")) || /\d/.test(w) ? w : w.toLowerCase())).join(" ");
  } else {
    // a listed word is lowered at the start or after a word in lower case, never inside a run of capitalised words ("Limited Review Report")
    let low = true;
    t = t.split(" ").map((w) => {
      const lower = low && /^[A-Z][a-z]+(?:-[A-Za-z][a-z]+)?[.,;:]?$/.test(w) && FILING_WORDS.has(w.replace(/[.,;:]$/, "").toLowerCase());
      low = lower || /^[a-z0-9(]/.test(w);
      return lower ? w.toLowerCase() : w;
    }).join(" ");
    t = t.replace(/(\/)([A-Z][a-z]+)\b/g, (x, sl, w) => (FILING_WORDS.has(w.toLowerCase()) ? sl + w.toLowerCase() : x));   // "Amalgamation/Merger"
  }
  const long = clipped || t.length > TITLE_CLIP + 20;
  if (long) {
    const cut = t.slice(0, Math.min(t.length, TITLE_CLIP));
    const sp = cut.lastIndexOf(" ");
    t = (sp > 40 ? cut.slice(0, sp) : cut).replace(/[\s,;:.\-–(]+$/, "") + "…";
  } else {
    t = t.replace(/(?<!\b[A-Z])\.+$/, "").trim();   // no trailing full stop (an initial such as "Mr. A." keeps its own)
  }
  return t ? t.charAt(0).toUpperCase() + t.slice(1) : t;
}
/** A company name as the row writes it: title case for names filed in capitals, without "Limited". */
export const shortName = (s: string | null) => {
  const x = String(s || "");
  const tc = /[a-z]/.test(x) ? x : x.toLowerCase().replace(/\b([a-z])/g, (c) => c.toUpperCase()).replace(/\b(Of|And|The|For|In|On)\b/g, (w) => w.toLowerCase()).replace(/^./, (c) => c.toUpperCase());
  return tc.replace(/\s+(Limited|Ltd\.?)$/i, "");
};

/** What to call a feed row: the ticker, except for BSE-only companies whose "ticker" is a number such as 539984; then the name. */
export const who = (x: { symbol?: string | null; company?: string | null }) => (x.symbol && !/^\d+$/.test(x.symbol) ? x.symbol : x.company || x.symbol || "");

/** What GET /api/results/status says: when each results job last ran and the newest result held. */
export type RunInfo = { at?: string; status?: string; counts?: Record<string, number>; newestResultDate?: string | null; error?: string } | null;
export type ResultsStatus = { todayIST: string; newestResultInDb: string | null; newestFilingInDb: string | null; upcomingCount: number; lastRun: { calendars: RunInfo; results: RunInfo; resultsLight: RunInfo } };
export const useResultsStatus = () => useQuery({ queryKey: ["results-status"], staleTime: 60_000, retry: 0, queryFn: () => apiGet<ResultsStatus>("/api/results/status") });

const dayNum = (iso: string) => Math.round(new Date(iso + "T00:00:00Z").getTime() / 86_400_000);
/** Results seasons in India: the weeks after each quarter closes (15 Jan to 14 Feb, 15 Apr to 31 May, 15 Jul to 14 Aug, 15 Oct to 14 Nov). */
export const inResultsSeason = (iso: string) => { const m = +iso.slice(5, 7), d = +iso.slice(8, 10); return (m === 1 && d >= 15) || (m === 2 && d <= 14) || (m === 4 && d >= 15) || m === 5 || (m === 7 && d >= 15) || (m === 8 && d <= 14) || (m === 10 && d >= 15) || (m === 11 && d <= 14); };
/** A neutral note when, on a weekday in results season, the newest result held is more than 2 days old; else null. */
export const staleResultsNote = (s?: Pick<ResultsStatus, "todayIST" | "newestResultInDb"> | null): string | null => {
  if (!s || !s.todayIST) return null;
  const dow = new Date(s.todayIST + "T00:00:00Z").getUTCDay();
  if (dow === 0 || dow === 6 || !inResultsSeason(s.todayIST)) return null;
  if (s.newestResultInDb && dayNum(s.todayIST) - dayNum(s.newestResultInDb) <= 2) return null;
  const since = s.newestResultInDb ? dateFormat({ day: "numeric", month: "short", year: "numeric" }).format(new Date(s.newestResultInDb + "T00:00:00")) : null;
  return since ? `The latest results have not been refreshed since ${since}. We are checking again every hour.` : "No results are held yet. We are checking again every hour.";
};
