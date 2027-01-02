// Task #727: the copy of the team's "News & filings · A Briefing" pack (finlit-news-filings, src/data/sample-data.js): the six topic groups, the
// topic names, the tone labels, what each kind of filing usually means and the "Decode the filing" questions. Only the words come from the pack:
// every filing, count, deal and company on the page comes from the site's own API (lib/feed.ts, lib/deals.ts, lib/newsJournal.ts).
import type { FeedTopic } from "../lib/feed";

export type TopicKey = Exclude<FeedTopic, "documents">;
export type GroupId = "res" | "biz" | "ppl" | "cap" | "law" | "oth";
/** [id, label, FinLit topics, what it holds, colour token] (pack GROUPS). */
export const GROUPS: [GroupId, string, TopicKey[], string, string][] = [
  ["res", "Results & meetings", ["results", "meetings"], "Quarterly results, board meeting outcomes, AGMs and votes", "var(--fn-g1)"],
  ["biz", "Orders, deals & business", ["orders", "deals", "business"], "New orders, acquisitions, tie-ups and plant updates", "var(--fn-g2)"],
  ["ppl", "Board & people", ["people"], "Appointments, resignations and changes at the top", "var(--fn-g3)"],
  ["cap", "Shares, money & ratings", ["capital", "rating"], "Allotments, buybacks, fund raising and credit ratings", "var(--fn-g4)"],
  ["law", "Rules & legal", ["legal", "compliance"], "Regulator actions, court cases, exchange queries, disclosures", "var(--fn-g5)"],
  ["oth", "Other updates", ["other"], "Everything that does not fit a topic", "var(--fn-g6)"],
];
export const TOPICS: Record<TopicKey, string> = {
  results: "Results", meetings: "Meetings & votes", orders: "Orders & contracts", deals: "Deals & tie-ups", business: "Business updates", people: "Management & board",
  capital: "Shares & fund raising", rating: "Credit rating", legal: "Regulatory & legal", compliance: "Compliance filings", other: "Other updates",
};
/** The only tone labels the page shows (pack rule 2): no stronger word and no number. */
export const TONES: Record<"pos" | "neu" | "neg", [string, string]> = { pos: ["Neutral–positive", "fn-t-pos"], neu: ["Neutral", "fn-t-neu"], neg: ["Neutral–negative", "fn-t-neg"] };

/** What this kind of filing usually means, by the exchange's category (pack MEANS). */
export const MEANS: Record<string, string> = {
  "Clarification - Financial Results": "The exchange found something to check in the results the company filed (often a format or a missing page) and asked it to clarify. Usually fixed with a fresh filing.",
  "Price movement": "The share price moved sharply and the exchange asked the company whether there is news behind it. The company usually replies in a day or two.",
  "Insider Trading / SAST": "A large shareholder crossed or changed a holding level and had to tell the exchange. Routine, but the names involved can be worth a glance.",
  "Trading Plan under PIT": "An insider (a director or senior person) filed a plan to buy or sell shares on set dates. Routine.",
  "ESOP/ESOS/ESPS": "Shares given to employees who used their stock options. Routine; it adds a small number of shares.",
  "Bagging/Receiving of orders/contracts": "The company says it won a new order or contract. The filing usually gives the customer and the value.",
  "Awarding of order(s)/contract(s)": "The company says it was awarded an order or contract.",
  "Acquisition": "The company is buying, setting up or adding to another company or business.",
  "Arrangements for strategic, technical, manufacturing, or marketing tie up": "A partnership or tie-up with another company.",
  "Credit Rating": "A rating agency gave or changed the rating on the company’s loans or bonds.",
  "Buyback": "The board approved buying back the company’s own shares.",
  "Closure of Buy Back": "A buyback has finished.",
  "Preferential issue": "New shares issued to chosen investors, not to everyone.",
  "Disruption of Operations": "Something has stopped or slowed part of the company’s work, such as a plant shutdown.",
  "Strikes/Lockouts/Disturbances": "Workers’ strike, lockout or another disturbance at a site.",
  "Pendency of Litigation(s)/dispute(s) or the outcome impacting the Company": "An update on a court case or dispute the company is part of.",
  "Action(s) taken or orders passed": "A regulator or authority took an action or passed an order involving the company.",
  "Action(s) initiated or orders passed": "A regulator or authority started an action or passed an order involving the company.",
  "Outcome of Board Meeting": "What the board decided at its meeting. The filing lists each decision.",
  "Board Meeting": "Notice or outcome of a board meeting.",
  "AGM/EGM": "Notice, voting results or proceedings of a shareholders’ meeting.",
  "Allotment of Securities": "New shares or other securities were issued.",
  "Press Release": "A press release the company sent to the exchange.",
  "Resignation": "Someone in management or on the board is leaving.",
  "Resignation of Director/KMP/SMP": "A director or key manager is leaving.",
  "Appointment": "Someone new joins management or the board.",
  "Record Date": "The date that decides who gets a dividend, bonus or other benefit.",
  "Demise": "The company reports the death of a person in its management.",
};
/** When the category has no entry above (pack TOPIC_MEANS). */
export const TOPIC_MEANS: Record<TopicKey, string> = {
  results: "A results filing or a filing about results.", meetings: "About a board or shareholders’ meeting.", orders: "About orders and contracts.",
  deals: "About an acquisition, a subsidiary or a tie-up.", business: "An update on the business, a plant or a project.", people: "About who runs the company.",
  capital: "About the company’s shares or how it raises money.", rating: "About the company’s credit rating.", legal: "About rules, regulators or a legal matter.",
  compliance: "A disclosure the rules require.", other: "An update that does not fit a topic. The headline often has no detail; open the original filing.",
};

/** "Decode the filing" (pack QUIZ): the pack's six questions (02 §9: "6 questions"), each asked about a real filing of the same kind from the filings
 *  loaded for the period (the newest one that matches). [which filings it fits, the options, the right one, why, the pack's own filing of that kind].
 *  A kind with no such filing in the period is asked on the pack's own filing (a real exchange filing of the pack's week, 7-13 Dec 2026), shown with
 *  its date, so the quiz always has its six questions. */
export const QUIZ_BANK: { fits: (cat: string, orig: string) => boolean; opts: string[]; right: number; why: string; ex: { co: string; h: string; on: string } }[] = [
  { fits: (c, o) => /^insider trading \/ sast$/i.test(c) || /regulation 29\s*\(\s*[12]\s*\)|substantial acquisition of shares/i.test(o),
    opts: ["The company won a new order", "A big shareholder’s stake changed", "The board approved a buyback"], right: 1,
    why: "Regulation 29(2) filings are sent when a large holder crosses or changes a holding level. Routine, though the names can be worth a glance.",
    ex: { co: "Kratikal Tech", h: "Disclosure under Regulation 29(2) of SEBI (Substantial Acquisition of Shares and Takeovers)", on: "9 Dec 2026" } },
  { fits: (c, o) => /^esop\/esos\/esps$/i.test(c) || (/allot/i.test(o) && /\besop|\besos|\besps|stock option/i.test(o)),
    opts: ["Employees got shares from their stock options", "New shares were sold to the public", "Every shareholder got bonus shares"], right: 0,
    why: "ESOP allotments give shares to employees who used their options. They add only a small number of shares.",
    ex: { co: "Fedbank Financial Services", h: "Allotment of 106400 Shares (ESOP/ESOS/ESPS)", on: "10 Dec 2026" } },
  { fits: (c) => /^clarification\W{0,3}financial results?$/i.test(c),
    opts: ["Results were worse than expected", "The company changed its auditor", "The exchange asked the company to fix or explain its results filing"], right: 2,
    why: "The exchange spotted something to check, often a format or a missing page. Usually fixed with a fresh filing.",
    ex: { co: "Baheti Recycling Industries", h: "Clarification - Financial Results: The Exchange has sought clarification", on: "11 Dec 2026" } },
  { fits: (c, o) => /^trading plan under pit$/i.test(c) || /trading plan/i.test(o),
    opts: ["An insider set dates in advance to trade shares", "The company was charged with insider trading", "The shares will be split"], right: 0,
    why: "A trading plan lets an insider trade on dates fixed in advance, so the trade cannot be timed on secret news.",
    ex: { co: "Sundrex Oil Company", h: "Trading Plan pursuant to SEBI (Prohibition of Insider Trading) Regulations, 2015", on: "11 Dec 2026" } },
  { fits: (c) => /^price movement$/i.test(c),
    opts: ["The company raised its product prices", "The exchange asked whether news is behind a sharp price move", "Trading in the shares was stopped"], right: 1,
    why: "When a share moves sharply, the exchange asks the company if there is news behind it. The company usually replies in a day or two.",
    ex: { co: "Nelcast", h: "Price movement: Significant movement in price has been observed", on: "10 Dec 2026" } },
  { fits: (c, o) => /record date/i.test(c + " " + o) && /\bbonus\b/i.test(o),
    opts: ["The last day to apply for the bonus", "The day the bonus shares start trading", "The date that decides who gets the bonus shares"], right: 2,
    why: "Shareholders on the company’s books on the record date get the bonus shares.",
    ex: { co: "Utssav CZ Gold Jewels", h: "Record date for the purpose of Bonus is 16-Dec-2026", on: "9 Dec 2026" } },
];

/** The deals desk's two cards (pack DealsDesk sum tips). */
export const DEAL_TIPS = {
  bulk: "One client trading more than 0.5% of a company’s shares in a day, on the normal market.",
  // the pack says "at least ₹10 Cr": SEBI raised it to ₹25 Cr from 7 Dec 2025 (the circular in DEAL_EXPLAIN), so the current rule is shown
  block: "A single trade of at least ₹25 Cr (₹10 Cr before 7 Dec 2025), done in a separate window at the start or middle of the day.",
  short: "Shares sold without owning them yet, reported by brokers at the end of the day.",
};
/** What bulk and block deals are, in full (kept from the deals page that was on /ipo, task #716's ?view=deals; the glossary's words). */
export const DEAL_EXPLAIN: [string, string][] = [
  ["Bulk deal", "Any client's trades in one share on one day that add up to more than 0.5% of the company's listed shares. They happen in the normal market; the broker reports them the same day and the exchange publishes them after the close."],
  ["Block deal", "A single large trade in the separate block-deal windows. Since 7 Dec 2025 (SEBI circular SEBI/HO/MRD/POD-III/CIR/P/2025/134 of 8 Oct 2025): the morning window 08:45–09:00, priced off the previous close, and the afternoon window 14:05–14:20, priced off a VWAP; the price within ±3% of that reference; at least ₹25 crore an order (₹10 crore before); delivery is compulsory."],
  ["Short selling (reported)", "Shares sold short in the day, as the exchange reports them from the brokers' disclosures: the share and the quantity, with no client name."],
  ["Counted once", "A block deal is usually above 0.5% of the shares too, so NSE often lists the same trade in both files. Here such a bulk line keeps an \"also in the block list\" tag under Bulk and is left out of All deals, every total and the largest deals."],
];

export const DISCLAIMER = "Filings as the companies filed them with the exchange; the topic, plain headline and sorting are FinLit’s. Deals as NSE published them. Information only, not investment advice.";
