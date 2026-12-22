// Task #737 (Chinmay Jain, 14 Dec 2026): "give some sumary about the news dont use ai for it keep a fix tempolate and explain that specific".
// The reader's "In brief": a short summary of each filing, written from a FIXED TEMPLATE, never by AI, in this one file. One template per
// announcement type (the page's 12 types, model.ts ANNOUNCEMENT_TYPES) names the kind of filing and says what such a filing is; the sentences around
// it say what THIS filing is, only from its own fields: the company, the date it was filed, the exchange's category, its headline (and an amount
// written in it, quoted as written), its tone and score or the reason it has none (tone.ts scoreLine), and whether the exchange gave its document.
// Nothing is guessed, no number is made up, nothing advises; a missing field is said, with why, never left as a gap.
import type { FeedTopic } from "../lib/feed";
import type { NsItem } from "./model";
import { TONES, formatScore, scoreLine } from "./tone";

/** One template per announcement type: what this kind of filing is called, and what such a filing is. */
export type TypeTemplate = { noun: string; what: string };
export const TEMPLATES: Record<FeedTopic, TypeTemplate> = {
  results: { noun: "a results announcement", what: "Results filings carry a company's financial results for a period, or the exchange's questions on them and the company's replies." },
  orders: { noun: "an order announcement", what: "Order filings tell shareholders about contracts and work orders the company has received." },
  people: { noun: "a management and board change", what: "Management and board filings report appointments, resignations and changes among directors, key managers and auditors." },
  deals: { noun: "a deal or tie-up announcement", what: "Deal filings report acquisitions, mergers, new subsidiaries, joint ventures and partnerships." },
  capital: { noun: "a shares and fund-raising announcement", what: "Shares and fund-raising filings report allotments, buybacks, dividends and record dates, and issues of shares or debt." },
  rating: { noun: "a credit-rating announcement", what: "Credit-rating filings report what a rating agency assigned, reaffirmed, upgraded, downgraded or withdrew on the company's loans or debt." },
  legal: { noun: "a regulatory or legal matter", what: "Regulatory and legal filings report orders, penalties and cases from regulators, tax authorities or courts, and the exchange's questions on price or volume moves." },
  meetings: { noun: "a meeting or vote notice", what: "Meetings and votes filings give notice of board and shareholder meetings, their outcomes, postal ballots and e-voting." },
  business: { noun: "a business update", what: "Business updates report press releases, launches, the start of production and other news about operations." },
  compliance: { noun: "a compliance disclosure", what: "Compliance filings are disclosures the rules require at set times or events, such as shareholding, insider-trading and takeover disclosures, pledges and certificates." },
  other: { noun: "an update", what: "Other updates are filed under general headings such as General Updates; the headline itself says what each one is about." },
  documents: { noun: "investor material", what: "These filings share material for investors: meeting schedules, presentations, call recordings and transcripts, and reports." },
};

const QUOTE_MAX = 110;
/** The headline for a quote: one line, no wrapping quotes, cut at a word with "…" past QUOTE_MAX characters. */
export function quoteOf(headline: string): string {
  let t = headline.replace(/\s+/g, " ").trim();
  if (/^["'“‘]/.test(t) && /["'”’]$/.test(t)) t = t.slice(1, -1).trim();     // wrapping quotes only: a quote inside the headline stays balanced
  t = t.replace(/\.$/, "");
  if (t.length <= QUOTE_MAX) return t;
  const cut = t.slice(0, QUOTE_MAX);
  return cut.slice(0, cut.lastIndexOf(" ") > 60 ? cut.lastIndexOf(" ") : QUOTE_MAX).replace(/[\s,;:–—-]+$/, "") + "…";
}

// An amount written in the headline ("INR 128 crore", "Rs. 1,250 Cr", "₹45.6 lakh", "USD 12 million"): quoted exactly as written, never converted.
const AMOUNT = /(?:₹|\b(?:rs\.?|inr|usd|us\$)\s?)\s?\d[\d,]*(?:\.\d+)?\s*(?:crores?|cr\b\.?|lakhs?|lacs?|millions?|mn\b|billions?|bn\b)/i;
/** The first amount the headline writes, as written, or null. */
export function amountOf(headline: string): string | null {
  const m = headline.match(AMOUNT);
  return m ? m[0].replace(/\s+/g, " ").trim() : null;
}

/** "on 12 Dec", "today, 15 Dec", or "on 12 Dec 2025" in another year. */
export function filedOn(iso: string, today: string): string {
  const d = new Date(iso + "T00:00:00Z");
  const day = d.toLocaleDateString("en-GB", { day: "numeric", month: "short", year: iso.slice(0, 4) === today.slice(0, 4) ? undefined : "numeric", timeZone: "UTC" });
  return iso === today ? `today, ${day}` : `on ${day}`;
}

export type SummaryInput = Pick<NsItem, "company" | "symbol" | "date" | "headline" | "topic" | "type" | "subtype" | "score" | "tone" | "routine" | "pdfUrl">;

/** The summary, sentence by sentence: what was filed, where the exchange files it, what such a filing is, an amount the headline names, its tone,
 *  its document. Every sentence comes from the template and the filing's own fields. */
export function filingSummary(it: SummaryInput, today: string): string[] {
  const tpl = TEMPLATES[it.topic] ?? TEMPLATES.other;
  // a company files with the exchange; an item with no listed company (market news) is published by its source
  const who = it.company || it.symbol || "The source", verb = it.symbol ? "filed" : "published";
  // task #867 (the owner's check of 22 Dec 2026): a BSE-only company's code (its symbol is all digits) reads "BSE 532124" beside its name, never bare
  const out: string[] = [];
  out.push(`${who}${it.symbol && it.company && it.symbol !== it.company ? ` (${/^\d+$/.test(it.symbol) ? `BSE ${it.symbol}` : it.symbol})` : ""} ${verb} ${tpl.noun} ${filedOn(it.date, today)}: “${quoteOf(it.headline)}”.`);
  const sub = it.subtype.trim().toLowerCase();
  out.push(!sub ? `The exchange gave it no category of its own, so FinLit lists it under ${it.type}.`
    : sub === quoteOf(it.headline).toLowerCase() ? `Its headline is the exchange's category itself, with no subject line of its own; FinLit lists it under ${it.type}.`
    : sub === it.type.toLowerCase() ? `The exchange files it under “${it.subtype}”.` : `The exchange files it under “${it.subtype}”; FinLit lists it under ${it.type}.`);
  out.push(tpl.what);
  const amount = amountOf(it.headline);
  if (amount) out.push(`The headline names an amount of ${amount}, as written in the filing.`);
  out.push(it.score !== null
    ? `This one's wording reads ${TONES[it.tone].label} (${formatScore(it.score)} on −1 to +1), which describes the words, not the share.`
    : `This one has no tone score (${scoreLine(it)}): the tone card above says why.`);
  out.push(it.pdfUrl ? "The filing itself is the exchange's PDF, linked below." : "The exchange gave no document link for this filing, so only its headline is shown.");
  return out;
}
