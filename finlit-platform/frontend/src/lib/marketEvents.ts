import { unwrapQuotes } from "./format";
// Task #322 (developer file 24, 22 Nov 2026): Market events & index. The page's formatting in one place, as the pack's reference asks:
// dates, index and company names in one style, the exchange boilerplate taken off an announcement, the routine notices, and the two
// counts the top tiles show (worked out from the dates, not from the supplier's status word).

const MON = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];

/** "22-Nov-2026" or "2026-11-22T15:10:00" -> "2026-11-22". */
export function iso(s: unknown): string {
  const t = String(s ?? "");
  const m = /^(\d{2})-([A-Za-z]{3})-(\d{4})$/.exec(t);
  return m ? `${m[3]}-${String(MON.indexOf(m[2][0].toUpperCase() + m[2].slice(1).toLowerCase()) + 1).padStart(2, "0")}-${m[1]}` : t.slice(0, 10);
}
/** "22 Nov" */
export function dShort(s: unknown): string {
  const [, m, d] = iso(s).split("-");
  return d && m ? `${+d} ${MON[+m - 1]}` : "";
}
/** "22 Nov 2026" */
export const dLong = (s: unknown) => { const i = iso(s); return i.length === 10 ? `${dShort(i)} ${i.slice(0, 4)}` : ""; };
/** "15:10" from a date-time, or "" */
export const hhmm = (s: unknown) => { const m = /T?(\d{2}:\d{2})/.exec(String(s ?? "").slice(10)); return m ? m[1] : ""; };

/** Short forms kept in capitals when a name is put in one style. */
const KEEP = new Set(["IT", "EV", "BSE", "NSE", "PSU", "PSE", "MNC", "FPI", "VIX", "FMCG", "CPSE", "MAATR", "REIT", "SME", "IPO", "ESG", "AAA", "US", "UK", "II", "III", "LLP", "TMT", "CPSE", "SDL", "PSB"]);
/** Index and company names in one style: "NIFTY MIDCAP 100" -> "Nifty Midcap 100", "INDIA VIX" -> "India VIX", "Nifty 50" unchanged. */
export function nice(s: unknown): string {
  return String(s ?? "").split(" ").map((w) => w.split("-").map((p) =>
    p.length > 1 && p === p.toUpperCase() && /[A-Z]/.test(p) && !KEEP.has(p.replace(/[^A-Z]/g, "")) ? p.charAt(0) + p.slice(1).toLowerCase() : p).join("-")).join(" ");
}

/** A shorter label for the longest category names. */
export const SHORT_CAT: Record<string, string> = { "Analysts/Institutional Investor Meet/Con. Call Updates": "Analyst meet or call" };
export const catLabel = (c: unknown) => SHORT_CAT[String(c ?? "")] ?? String(c ?? "");

/** Routine notices (hidden until asked for): meeting schedules, newspaper copies, trading-window and certificate filings. */
export const ROUTINE = /Analysts\/Institutional|Newspaper Publication|Trading Window|Certificate|Loss of Share|Duplicate Share|Postal Ballot|Record Date|Book Closure/i;

/** "X Limited has informed the Exchange about <what>" -> { co: "X Limited", what: "<What>" }; what only repeats the category -> "". */
export function split(r: { description?: unknown; category?: unknown; symbol?: unknown }): { co: string; what: string } {
  const desc = String(r.description ?? "").trim(), cat = String(r.category ?? "").trim();
  const m = /^(.*?) has (?:informed|submitted to) the Exchange(?: about| regarding| that)?\s*(.*)$/is.exec(desc);
  let what = unwrapQuotes(m ? m[2].trim() : desc);   // task #542: no wrapping quote marks
  const c = cat.toLowerCase();
  if (c && what.toLowerCase().startsWith(c) && what.length > c.length) what = what.slice(c.length).replace(/^[\s:,.-]+/, "");
  if (!what || what.toLowerCase() === c) what = "";
  return { co: m ? m[1].trim() : String(r.symbol ?? ""), what: what ? what.charAt(0).toUpperCase() + what.slice(1) : "" };
}

/** Task #542 (M24): a BSE-only company is filed under its six-digit BSE scrip code (530201, 538742), often with no name in the filing's text. */
export const isBseCode = (s: unknown) => /^\d{6}$/.test(String(s ?? "").trim());
/** Code (NSE symbol or BSE scrip code) to company name, from the site's company list (/api/stocks/search-index rows: [symbol, name, bse, ...]). */
export function nameByCode(rows: readonly (readonly [string, string, string | null, ...unknown[]])[] | undefined): Map<string, string> {
  const m = new Map<string, string>();
  for (const r of rows ?? []) { if (r[1]) { m.set(String(r[0]).toUpperCase(), r[1]); if (r[2]) m.set(String(r[2]), r[1]); } }
  return m;
}
/** The company a filing is about: the name in its text, else the company list's name for its code ("" when neither knows it). */
export function companyOf(r: { description?: unknown; category?: unknown; symbol?: unknown }, names: ReadonlyMap<string, string>): string {
  const sym = String(r.symbol ?? "").trim(), co = split(r).co;
  if (co && co !== sym) return co;
  return names.get(sym.toUpperCase()) ?? "";
}

/** Task #660 (P18): text that tells a reader nothing ("Of the company.", "Voting results."). */
const EMPTY_WHAT = /^(?:of|by|for)?\s*(?:the\s+)?(?:company|exchange|same|above|voting results?|announcement|disclosure|intimation|updates?|general updates?|others?)?[\s.:,-]*$/i;
/** The rows worth a line: those that say something, and one for each event (the same company, day and words were listed up to three times). */
export function usefulRows<R extends { date?: unknown; symbol?: unknown; category?: unknown; description?: unknown }>(rows: readonly R[]): R[] {
  const seen = new Set<string>();
  return rows.filter((r) => {
    const { what } = split(r);
    if (EMPTY_WHAT.test(what)) return false;
    const key = [r.symbol, iso(r.date), what.toLowerCase().replace(/[^a-z0-9]+/g, " ").trim()].join("|");
    return !seen.has(key) && !!seen.add(key);
  });
}

type Ipo = { start_date?: unknown; end_date?: unknown; ipo_status?: unknown };
/** IPOs open now and upcoming, from the dates: open only while today is between its open and close dates (the supplier's "Live" stayed on an
 *  issue two days after it closed). Without dates, the status word is used. */
export function ipoCounts(rows: readonly Ipo[], today: string): { open: number; soon: number } {
  let open = 0, soon = 0;
  for (const r of rows) {
    const a = iso(r.start_date), b = iso(r.end_date);
    if (a.length === 10 && b.length === 10) { if (a <= today && today <= b) open++; else if (a > today) soon++; }
    else if (/open|live|current/i.test(String(r.ipo_status ?? ""))) open++;
    else if (/upcoming|forthcoming/i.test(String(r.ipo_status ?? ""))) soon++;
  }
  return { open, soon };
}

/** Today in India, as yyyy-mm-dd. */
export const todayIST = (now = new Date()) => new Date(now.getTime() + 5.5 * 3600e3).toISOString().slice(0, 10);

/** The five sections, in the pack's order; the page opens on Announcements. Old addresses of the two removed calendars lead to their pages. */
export const MK_TABS = [
  { id: "announcements", label: "Announcements" }, { id: "transcripts", label: "Call transcripts" }, { id: "indices", label: "Indices" },
  { id: "valuations", label: "Index in detail" }, { id: "commodities", label: "Commodities" },
] as const;
export type MkTab = (typeof MK_TABS)[number]["id"];
export const MOVED: Record<string, string> = { ipo: "/ipo", results: "/results" };
