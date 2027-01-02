// Indian number formatting used across the site (₹, lakh/crore grouping, true minus sign).
import { capBucket } from "./capBuckets";
export const MINUS = "−";
/** Task #725 (change 17): a hyphen used as a minus sign before a number in a sentence ("-0.03%") becomes the true minus sign ("−0.03%");
 *  ranges and words ("2-3", "year-on-year") are left alone, since only a hyphen at the start or after a space, "(", ":" or "=" is changed. */
export const trueMinus = (text: string): string => text.replace(/(^|[\s(:=])-(\d)/g, "$1" + MINUS + "$2");

// One formatter per number of decimals, made once: toLocaleString with options builds a new one on every call, which was a quarter of a second of
// a phone's time on the All IPOs list (27 Nov 2026). The output is the same.
const NF = new Map<number, Intl.NumberFormat>();
export const nf = (n: number, d = 2) => {
  let f = NF.get(d);
  if (!f) { f = new Intl.NumberFormat("en-IN", { minimumFractionDigits: d, maximumFractionDigits: d }); NF.set(d, f); }
  return f.format(Math.abs(n));
};

/* Dates and times, one house style (task #542, items 13, 58, 68, 69): "5 Dec 2026", "Oct 2026", "3:59 pm IST". Every date or time on the site is
   written through dateFormat (or the helpers below it), which applies the style whatever the caller asked for:
   - no leading zero on a day ("4 Dec", not "04 Dec") and none on an hour ("3:59 pm", not "03:59 pm");
   - a 12-hour clock with am / pm ("3:59 pm", not "15:59"), in India's time zone (a time is written "3:59 pm IST": fmtTime, fmtDateTime);
   - a full year after a day ("1 Jun 2026", not "1 Jun 26"); a month on its own may keep a short year on a chart axis ("Sep 26");
   - "Sep", not "Sept" (the en-IN and en-GB locales write September's short name with four letters).
   The weekday is for day headings only ("Fri, 4 Dec 2026"): ask for it there and nowhere else. */
const house = (opts: Intl.DateTimeFormatOptions): Intl.DateTimeFormatOptions => {
  const o: Intl.DateTimeFormatOptions = { ...opts };
  if (o.day === "2-digit") o.day = "numeric";
  if (o.day && o.year === "2-digit") o.year = "numeric";
  if (o.hour) { o.hour = "numeric"; o.hour12 = true; delete o.hourCycle; o.timeZone ??= "Asia/Kolkata"; }   // a time of day is India's time, whatever the browser's clock
  return o;
};
/** The house text of a formatted date: "Sep" for "Sept", "Fri, 4 Dec 2026" (en-IN puts a comma before the year after a weekday), and a plain space before am / pm (some ICU versions put a narrow no-break space there). */
/** Task #542: a title the exchange wraps in quote marks reads without them: straight or curly, single or double, and doubled ("''Regulation 8(2) of
 *  ... 2015.''"). Only marks that wrap the whole title go (a full stop outside them is kept); a quote with its closing half cut away goes too. Quotes
 *  inside the title ('the "Rule"', an apostrophe) stay. Shared by every place filing titles are cleaned (feed, filings, market events). */
export function unwrapQuotes(raw: string): string {
  const t = String(raw ?? "").trim();
  const m = t.match(/^['"‘’“”`]+\s*([\s\S]*?)\s*(?:['"‘’“”`]+\s*(\.?)\s*)?$/);
  if (!m || !m[1]) return t;
  const inner = m[1], closed = m[2] !== undefined;
  const marks = inner.replace(/(\w)['’](\w)/g, "$1$2").replace(/s['’](?=\s|$)/g, "s");   // apostrophes ("Company's", "investors'") are not quote marks
  if (/['"‘’“”]/.test(marks)) return t;   // a quote inside: the marks at the ends belong to it, so the title is left as filed
  return closed ? inner + (m[2] || "") : inner;
}
export const houseDate = (s: string) => s.replace(/\bSept\b/g, "Sep").replace(/\b0(\d) (Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)\b/g, "$1 $2").replace(/\b(\d{1,2} [A-Z][a-z]{2}), (\d{4})\b/g, "$1 $2").replace(/\u202f/g, " ").replace(/\b(am|pm|AM|PM)\b/g, (m) => m.toLowerCase());
/** An en-IN date formatter for these options in the house style, made once and reused. */
const DF = new Map<string, Intl.DateTimeFormat>();
export const dateFormat = (opts: Intl.DateTimeFormatOptions): { format: (d: Date | number) => string } => {
  const k = JSON.stringify(opts);
  let f = DF.get(k);
  if (!f) { f = new Intl.DateTimeFormat("en-IN", house(opts)); DF.set(k, f); }
  const ff = f;
  return { format: (d) => houseDate(ff.format(d)) };
};

const IST = "Asia/Kolkata";
const asDate = (v: string | Date | number): Date => (v instanceof Date ? v : typeof v === "number" ? new Date(v) : new Date(/^\d{4}-\d{2}-\d{2}$/.test(v) ? v + "T00:00:00" : v));
/** "5 Dec 2026" from "2026-12-05", an ISO time or a Date (a day without a time is read as that day, wherever the browser is). The input back when it is not a date. */
export const fmtDate = (v: string | Date | number | null | undefined, o: { weekday?: boolean; year?: boolean } = {}): string => {
  if (v == null || v === "") return "";
  const d = asDate(v);
  if (Number.isNaN(d.getTime())) return String(v);
  const ist = typeof v === "string" && v.length > 10 ? { timeZone: IST } : {};
  return dateFormat({ ...(o.weekday ? { weekday: "short" } : {}), day: "numeric", month: "short", ...(o.year === false ? {} : { year: "numeric" }), ...ist }).format(d);
};
/** "Oct 2026" from "2026-10", "2026-10-31" or a Date. */
export const fmtMonth = (v: string | Date | null | undefined): string => {
  if (v == null || v === "") return "";
  const d = typeof v === "string" && /^\d{4}-\d{2}$/.test(v) ? new Date(v + "-01T00:00:00") : asDate(v);
  return Number.isNaN(d.getTime()) ? String(v) : dateFormat({ month: "short", year: "numeric" }).format(d);
};
/** "3:59 pm IST": the time in India, whatever the browser's clock. "" for a missing or broken time. */
export const fmtTime = (v: string | Date | number | null | undefined): string => {
  if (v == null || v === "") return "";
  const d = asDate(v);
  return Number.isNaN(d.getTime()) ? "" : dateFormat({ hour: "numeric", minute: "2-digit", timeZone: IST }).format(d) + " IST";
};
/** "4 Dec 2026, 3:59 pm IST" ({ year: false }: "4 Dec, 3:59 pm IST"). */
export const fmtDateTime = (v: string | Date | number | null | undefined, o: { year?: boolean } = {}): string => {
  if (v == null || v === "") return "";
  const d = asDate(v);
  if (Number.isNaN(d.getTime())) return "";
  return dateFormat({ day: "numeric", month: "short", ...(o.year === false ? {} : { year: "numeric" }), timeZone: IST }).format(d) + ", " + fmtTime(d);
};

/** Item 58: a text from a data source (a company description: "went IPO on 2001-07-23") with each real calendar date written in the house style
 *  ("23 Jul 2001"). Only a whole YYYY-MM-DD that is a real day changes; numbers, ranges like 2025-26 and codes are left as they are. */
export const datesInText = (text: string): string => text.replace(/(^|[^\w-])((?:19|20)\d\d)-(0[1-9]|1[0-2])-(0[1-9]|[12]\d|3[01])(?![\w-])/g, (m, pre: string, y: string, mo: string, d: string) => {
  const t = new Date(Date.UTC(+y, +mo - 1, +d));
  return t.getUTCMonth() === +mo - 1 ? pre + fmtDate(`${y}-${mo}-${d}`) : m;
});

/** A text cell for a spreadsheet: one that starts like a formula (= + - @) is stored as plain text so Excel never runs it. Real numbers pass through. */
export const csvText = (s: string) => (/^[=+\-@\t\r]/.test(s) && Number.isNaN(Number(s)) ? "'" + s : s);

export const num = (n: number | null | undefined, d = 2) => (n == null ? "—" : (n < 0 && Math.round(Math.abs(n) * 10 ** d) > 0 ? MINUS : "") + nf(n, d));

/** Task #542 (line 150): the direction of a value as it will be shown at `d` decimals: 1 up, -1 down, 0 when it rounds to zero, so a change that
 *  shows as 0.0% carries no sign ("0.0%", never "+0.0%"). */
export const shownSign = (n: number, d: number): -1 | 0 | 1 => (Number(Math.abs(n).toFixed(d)) === 0 ? 0 : n > 0 ? 1 : -1);
export const signed = (n: number | null | undefined, d = 2, unit = "%") =>
  n == null ? "—" : ({ 1: "▲ +", [-1]: "▼ " + MINUS, 0: "" } as Record<number, string>)[shownSign(n, d)] + nf(n, d) + unit;

/** Crore amount, switching to lakh crore (L) above ₹1,00,000 Cr. */
export const cr = (n: number | null | undefined) =>
  n == null ? "—" : Math.abs(n) >= 100000 ? (n < 0 ? MINUS : "") + nf(n / 100000, 2) + " L" : num(n, 0);

/** 25 Dec 2026: the same amount in rupees with the minus sign before the rupee sign ("−₹2,392", never "₹−2,392"). */
export const rs = (n: number | null | undefined) => (n == null ? "—" : (n < 0 ? MINUS : "") + "₹" + cr(Math.abs(n)));

export const pct = (n: number | null | undefined, d = 2) => (n == null ? "—" : num(n, d) + "%");

export function fmtUnit(v: number | null | undefined, unit?: string | null): string {
  if (v == null) return "—";
  if (unit === "%") return num(v) + "%";
  if (unit === "x") return num(v) + "×";
  if (unit === "Cr") return rs(v) + " Cr";
  if (unit === "days") return num(v, 0) + " days";
  return num(v);
}

export const dateIN = (iso: string, opts: Intl.DateTimeFormatOptions = { day: "numeric", month: "short", year: "numeric" }) => {
  const d = new Date(iso.length === 10 ? iso + "T00:00:00" : iso);
  return Number.isNaN(d.getTime()) ? iso : dateFormat(opts).format(d);
};

export const initials = (text: string) =>
  text.split(/\s+/).filter(Boolean).slice(0, 2).map((w) => w[0]).join("").toUpperCase() || text.slice(0, 2).toUpperCase();

/** The size word of a market value (₹ crore): the site's one four-size scale (capBuckets.ts). */
export const capSize = (crore: number | null | undefined): string | null => capBucket(crore)?.label ?? null;
