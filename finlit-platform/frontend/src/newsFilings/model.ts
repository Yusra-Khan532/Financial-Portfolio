// Task #727: the logic of the pack's src/lib/newsModel.js that does not depend on the page's state, ported to TypeScript and fed by the site's API.
//   filingOf(item, days)  one /api/feed item → the page's filing (pack DATA-CONTRACT §1): the plain headline, the exchange headline, the level
//                         (worth a look / standard / routine), the tone, the topic group and the day.
//   The rules are the pack's (DATA-CONTRACT "Plain headline rules" and "Level rules"), run here on the fields the API sends; the pack suggests
//   storing them on the server, which can come later without changing the page (the same function, one place).
// Describes; never advises: "Worth a look" and "Routine" are a sorting aid from the filing type.
import { headline, isoMinus, shortName, tidyTitle, type FeedItem } from "../lib/feed";
import { dateFormat } from "../lib/format";
import { toneKey } from "../newsSentiments/tone";
import { GROUPS, MEANS, QUIZ_BANK, TONES, TOPIC_MEANS, TOPICS, type GroupId, type TopicKey } from "./content";

export type Level = "key" | "std" | "rtn";
export type Tone = "pos" | "neu" | "neg" | "";
export type Filing = {
  id: number; d: number; date: string; sym: string | null; co: string; t: string; orig: string; tp: TopicKey; g: number; cat: string; tone: Tone; lv: Level;
  res: boolean; link: string | null;
};
export type Day = { iso: string; wd: string; dm: string; tag: string };

export const KIND = "news,result" as const;
export const PER_DAY = 50;       // pack rule 5: load 50 at a time from the API
export const GROUP_CAP = 6;      // 6 company groups per day, then +10
export const STORY_N = 5;

// ------------------------------------------------------------------------------------------------ the week
const fmt = (o: Intl.DateTimeFormatOptions) => dateFormat(o);
/** The seven days of the page's week, newest first: today (IST) and the six before it (pack DAYS: [weekday, "13 Dec", "Yesterday"]). */
export function weekDays(today: string): Day[] {
  return Array.from({ length: 7 }, (_, i) => {
    const iso = isoMinus(today, i), dt = new Date(iso + "T00:00:00");
    return { iso, wd: fmt({ weekday: "short" }).format(dt), dm: fmt({ day: "numeric", month: "short" }).format(dt), tag: i === 0 ? "Today" : i === 1 ? "Yesterday" : "" };
  });
}
export const dayName = (x: Day) => (x.tag ? x.tag + " · " : "") + x.wd + ", " + x.dm;
/** "Mon 7 Dec – Sun 13 Dec 2026" */
export function weekLabel(days: Day[]): string {
  const a = days[days.length - 1], b = days[0], y = b.iso.slice(0, 4);
  return `${a.wd} ${a.dm}${a.iso.slice(0, 4) !== y ? " " + a.iso.slice(0, 4) : ""} – ${b.wd} ${b.dm} ${y}`;
}

// ------------------------------------------------------------------------------------------------ one filing
const GOF: Record<string, number> = {};
GROUPS.forEach((g, i) => g[2].forEach((t) => { GOF[t] = i; }));
export const groupOf = (tp: string) => GOF[tp] ?? GOF.other;
export const topicOf = (tp: string | null | undefined): TopicKey => (tp && tp in TOPICS ? (tp as TopicKey) : "other");

const LEAD = /^(.{2,120}?)\s+(?:Limited|Ltd\.?|LIMITED)\s+has\s+(?:informed|submitted to)\s+the\s+Exchange\s*(?:,\s*)?(?:regarding|about|that|of)?\s*/i;
const LEAD_SHORT = /^(.{2,120}?)\s+(?:Limited|Ltd\.?|LIMITED)\s+has\s+informed\s+(?:regarding|about|that)\s+/i;
/** The exchange's own headline: without a leading "Category:" and "<Company> Limited has informed the Exchange about/regarding/that" (DATA-CONTRACT
 *  `orig`), in the exchange's words and case. A title the server cut at 140 characters ends in "…". */
export function origOf(e: Pick<FeedItem, "title" | "category">): string {
  const raw = String(e.title || "").replace(/\s+/g, " ").trim();
  let t = raw;
  if (e.category && t.toLowerCase().startsWith(e.category.toLowerCase() + ":")) t = t.slice(e.category.length + 1).trim();
  const m = t.match(LEAD) || t.match(LEAD_SHORT);
  if (m) t = t.slice(m[0].length).trim();
  t = t.replace(/^["“]|["”]$/g, "").trim();
  if (!t) t = e.category || raw;
  const clipped = !!e.category && raw.startsWith(e.category + ": ") && raw.length >= e.category.length + 2 + 137;
  if (clipped) t = t.replace(/[\s,;:.\-–(]+$/, "") + "…";
  return t.charAt(0).toUpperCase() + t.slice(1);
}

const NO_DETAIL = /^(general updates?|updates?|company updates?|corporate announcements?|announcements?|others?|press release(?: is)? attached|please find (?:the )?attached(?: (?:file|document|herewith))?|(?:the )?(?:attached|enclosed) (?:file|document|herewith)|please see attached|find attached)$/i;
/** A headline that says nothing beyond its category ("General Updates", "Please find the attached file"). */
export function noDetail(orig: string, cat: string): boolean {
  const o = orig.replace(/[.…\s]+$/, "").trim();
  return !o || NO_DETAIL.test(o) || (o.toLowerCase() === cat.trim().toLowerCase() && NO_DETAIL.test(cat.trim()));
}

const ROUTINE_CAT = /^(esop\/esos\/esps|trading plan under pit|insider trading \/ sast|record date|corp\.? action)$/i;
const ROUTINE_TEXT = /\besops?\b|\besos\b|\besps\b|employee stock option|stock options?\b|restricted stock units?|trading plan|book closure/i;
const KEY_CAT = /orders?\b|contracts?\b|acquisition|tie ?up|credit rating|buy ?back|preferential issue|disruption|strikes?\b|litigation|action\(s\) (?:taken|initiated)|demise|commencement of (?:commercial )?(?:production|operations)|insolvency|^integrated filing\W{0,3}financials?$|^financial results?$/i;
const KEY_TEXT = /(?:resign\w*|cessation).{0,80}(?:chief financial officer|\bcfo\b)|(?:chief financial officer|\bcfo\b).{0,40}(?:resign\w*|cessation)|rbi penalty|penalty.{0,40}\brbi\b|\bbonus\b|managing director|buy ?back|fire incident|financial results/i;
const NOT_KEY_CAT = /^(?:reply to )?clarification\W{0,3}financial results?$/i;   // task #752: a company's reply to the exchange too (the pack's sample #135)

/** The level (DATA-CONTRACT "Level rules"; task #752 F-11): a routine filing always is; then the categories and words that make a filing worth a
 *  look, or wording that leans (the site's one tone scale, tone.ts); then the routine categories and words, and a headline with no detail;
 *  everything else is a standard filing. The server counts with the same rule (finlit/filings_desk.py level_of; levelCases752.json). */
export function levelOf(cat: string, orig: string, tone: Tone, routine: boolean): Level {
  if (routine) return "rtn";
  const c = cat.trim();
  if (!NOT_KEY_CAT.test(c) && (KEY_CAT.test(c) || tone === "pos" || tone === "neg" || KEY_TEXT.test(orig))) return "key";
  if (ROUTINE_CAT.test(c) || ROUTINE_TEXT.test(orig) || noDetail(orig, c)) return "rtn";
  return "std";
}

/** The tone chip (task #752 F-11): the site's one tone scale (newsSentiments/tone.ts toneKey, ±0.25) on the score; a routine filing or one with
 *  no score yet → none. News & filings used to read the bands (±0.1) and lost "clearly negative" altogether. */
export function toneOf(s: FeedItem["sentiment"] | null | undefined): Tone {
  if (!s || s.band === "routine" || s.score === null || s.score === undefined) return "";
  const k = toneKey(s.score);
  return k === "none" ? "" : k;
}

/** The plain headline (DATA-CONTRACT "Plain headline rules"); otherwise the cleaned title (lib/feed headline, the site's one rule). */
export function plainOf(e: Pick<FeedItem, "title" | "category">, orig: string): string {
  const c = (e.category || "").trim(), lc = c.toLowerCase(), generic = orig.replace(/[.…\s]+$/, "").toLowerCase() === lc;
  if (/^clarification\W{0,3}financial results?$/.test(lc)) return "Exchange asked the company to clarify its results filing";
  if (lc === "price movement") return "Exchange asked about a sharp move in the share price";
  if (lc === "insider trading / sast" || /regulation 29\s*\(\s*2\s*\)/i.test(orig)) return "Large shareholder reported a change in holding (SAST)";
  if (lc === "trading plan under pit") return "An insider filed a plan to trade shares (trading plan)";
  if (noDetail(orig, c)) return "General update — no detail in the headline";
  if (lc === "resignation of director/kmp/smp" && generic) return "A director or key manager resigned";
  if (lc === "bagging/receiving of orders/contracts" && generic) return "Won a new order or contract";
  const pr = orig.match(/^a press release(?:\s+dated\s+.+?)?(?:,?\s*titled\s+(.+?))?\.?$/i);
  if (pr) return pr[1] ? "Press release: " + pr[1].trim().replace(/\.$/, "") : "Press release";   // the title as filed, in its quotes (the pack keeps them)
  return tidyTitle(orig) || headline(e);
}

/** One /api/feed item → the page's filing; null when its day is not one of the week's. */
export function filingOf(e: FeedItem, days: Day[]): Filing | null {
  const d = days.findIndex((x) => x.iso === e.date);
  if (d < 0) return null;
  const cat = (e.category || "").trim(), orig = origOf(e), tp = topicOf(e.topic), tone = toneOf(e.sentiment);
  return { id: e.id, d, date: e.date, sym: e.symbol || null, co: shortName(e.company || e.symbol || "") || "A listed company", t: plainOf(e, orig), orig, tp, g: groupOf(tp),
    cat: cat || "Not given by the exchange", tone, lv: levelOf(cat, orig, tone, e.sentiment?.band === "routine"), res: e.kind === "result", link: e.link || null };
}

// ------------------------------------------------------------------------------------------------ words and numbers
/** The ticker to show for a filing (task #246's rule, lib/feed who): an NSE symbol, or for a BSE-only company (its "symbol" is a number such as
 *  539984) the code named as such. */
export const symLabel = (sym: string | null) => (!sym ? "" : /^\d+$/.test(sym) ? "BSE " + sym : sym);
/** Two initials for the company tile (pack ini). */
export const ini = (s: string) => s.replace(/[^A-Za-z ]/g, "").split(" ").filter(Boolean).map((w) => w[0]).join("").slice(0, 2).toUpperCase() || s.slice(0, 2).toUpperCase();
export const meanOf = (f: Pick<Filing, "cat" | "tp">) => MEANS[f.cat] || TOPIC_MEANS[f.tp];
export const n0 = (v: number) => Math.round(v).toLocaleString("en-IN");
/** "₹8,043 Cr" (pack cr) */
export const cr0 = (v: number) => "₹" + Math.round(v).toLocaleString("en-IN") + " Cr";
/** "8,042.61" (pack crd) */
export const cr2 = (v: number) => v.toLocaleString("en-IN", { minimumFractionDigits: 2, maximumFractionDigits: 2 });
export const toneLabel = (t: Tone) => (t ? TONES[t] : null);
export const levelLabel = (lv: Level) => (lv === "key" ? "Worth a look" : lv === "rtn" ? "Routine filing" : "Standard filing");
export const groupColor = (g: number) => GROUPS[g][4];
export const groupIdOf = (g: number): GroupId => GROUPS[g][0];

/** The exchanges the loaded filings come from, by their links: "NSE and BSE", "NSE", or null when no link says. */
export function exchangesOf(links: (string | null)[]): string | null {
  const nse = links.some((l) => /nseindia\./i.test(l || "")), bse = links.some((l) => /bseindia\./i.test(l || ""));
  return nse && bse ? "NSE and BSE" : nse ? "NSE" : bse ? "BSE" : null;
}

// ------------------------------------------------------------------------------------------------ the quiz and the catch-up, from real filings
export type QuizQ = { co: string; h: string; opts: string[]; right: number; why: string; id: number };
/** The pack's questions, each on the newest loaded filing of its kind (one filing per question, one question per kind). */
export function quizOf(fils: Filing[]): QuizQ[] {
  const used = new Set<number>(), out: QuizQ[] = [];
  for (const q of QUIZ_BANK) {
    const f = fils.find((x) => !used.has(x.id) && q.fits(x.cat, x.orig));
    if (!f) continue;
    used.add(f.id);
    out.push({ co: f.co, h: f.orig, opts: q.opts, right: q.right, why: q.why, id: f.id });
  }
  return out;
}
/** "Catch me up · 5 to know": the newest filings worth a look, one per company. */
export function storyOf(fils: Filing[], n = STORY_N): Filing[] {
  const seen = new Set<string>(), out: Filing[] = [];
  for (const f of fils) {
    if (f.lv !== "key") continue;
    const k = f.sym || f.co;
    if (seen.has(k)) continue;
    seen.add(k);
    out.push(f);
    if (out.length >= n) break;
  }
  return out;
}
