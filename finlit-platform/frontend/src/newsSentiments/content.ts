// Task #709 (pack src/config/content.js): the page's words. Edit text here, not in the components. Every word describes; nothing advises.
// The pack's "Analyse a company" menu is the News group of the site map now (the task: "remove it from analyse a company section and add it to the
// news section in the menu"), read from lib/nav.ts so the page switcher, the side menu and the header can never disagree.
import { MENU } from "../lib/nav";

export const NEWS_GROUP = MENU.find((g) => g.id === "news")!;
export const HERE = "/timeline";
/** The filing search's placeholder; on a phone the shorter one, so it shows whole in the narrow field (task #709 follow-up, 15 Dec 2026: the long one
 *  was cut to "…or NSE s" at 390 px; "Company or NSE symbol", 188 px, was still cut at 360 px). Its accessible name stays the full sentence. */
export const SEARCH_PLACEHOLDER = "Search filings by company or NSE symbol";
export const SEARCH_PLACEHOLDER_PHONE = "Company or symbol";   // 152 px at the 16 px phone font: whole from 360 px wide (the field has 164 px there)

export const INTRO = "Every exchange filing, newest first, with the tone of its wording on a calm three-step scale.";

export const FAQ: { q: string; a: string }[] = [
  { q: "What does the sentiment label mean?",
    a: "A financial-news language model reads the wording of each filing and gives it a score from −1 to +1. FinLit shows it on a three-step scale: Neutral–negative, Neutral or Neutral–positive. It describes the words, not the share." },
  { q: "Why do most filings read Neutral?",
    a: "Most exchange filings are procedural — board outcomes, intimations, compliance disclosures — and are written in factual language, so their wording scores close to zero." },
  { q: "What is “Not scored”?",
    a: "A filing gets no score when there is nothing in it to read a tone from, and each one says why. A routine filing (a meeting schedule, an ESOP allotment, a trading-window notice, a certificate) carries no news by nature. Many exchange filings arrive as a subject line only, with the words in an attached PDF: the PDF is read in turn, and a scanned PDF with no text, or one the exchange's archive does not give, leaves no words to score. A filing that arrived after the last reading is scored at the next one: about every 3 hours when the server's queue of heavy jobs is free, and every night at the latest. Not scored filings still show in the feed, each with its reason." },
  { q: "Why do some counts say “loaded”?",
    a: "Thousands of filings arrive every month, so the page loads them sixty at a time, newest first. The date, the scope, the search and the announcement type are counted over every filing; the tone is read from the filings loaded so far, and those counts say so. Load older filings to widen them." },
  { q: "Does a Neutral–positive filing mean the stock will rise?",
    a: "No. The label describes the tone of the wording only. Read the filing itself and the company report before drawing any conclusion. Information only, not investment advice." },
  { q: "How is “In brief” written?",
    a: "From a fixed template, not by AI: one template for each announcement type says what that kind of filing is, and the rest is the filing's own details — the company, the date filed, the exchange's category, its headline, its tone or why it has none, and whether the exchange gave its document. Nothing is added that the filing does not carry." },
];

export const DISCLAIMER_SHORT = "Read from the wording by a financial-news language model. Information only, not investment advice.";
export const DISCLAIMER =
  "Filings and documents as the companies filed them with the exchange; the topic and the sentiment are FinLit’s reading of their words. Describes what was filed; not a recommendation. Information only, not investment advice.";
