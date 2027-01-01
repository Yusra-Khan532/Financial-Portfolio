// The structure of the Ask FinLit AI panel (task #46): Landing (general) -> Choose a segment -> Company context with tabs -> Ask & get an answer ->
// Keep exploring, with the company kept. Everything here is plain data and pure functions, so the panel stays small and the flow is testable.
// The questions describe; none asks for or offers advice.
import { bankGroups, isLenderSector, SECOND, STARTERS } from "./questionBank";
import suggestions from "../content/questionSuggestions.json";

export type CategoryId = "company" | "market" | "concepts" | "platform";
export const CATEGORIES: { id: CategoryId; title: string; sub: string; icon: string }[] = [
  // task #201: the four primary entry cards, named as the team wrote them
  { id: "company", title: "Explore a Company", sub: "Financials, ratios, risks", icon: "building" },
  { id: "market", title: "Markets & Economy", sub: "Trends, sectors, policies", icon: "line" },
  { id: "concepts", title: "Financial Concepts", sub: "P/E, DCF, valuation and more", icon: "book" },
  { id: "platform", title: "Explore FinLit Tools", sub: "Screeners, scores, features", icon: "table" },
];

/** The company tabs, and which of the 12 question groups each one holds. "Suggested" is the five most asked questions. */
export type TabId = "suggested" | "financials" | "valuation" | "business" | "outlook";
export const TABS: { id: TabId; label: string; groups: number[] }[] = [
  { id: "suggested", label: "Suggested questions", groups: [] },
  { id: "financials", label: "Financials", groups: [2, 3, 4, 5] },
  { id: "valuation", label: "Valuation", groups: [6, 8] },
  { id: "business", label: "Business", groups: [1, 7, 10, 11] },
  { id: "outlook", label: "Outlook & Risks", groups: [9, 12] },
];

/** Step 2: what "Explore a company" offers before a company is chosen; each opens its company tab. */
export const SEGMENTS: { id: Exclude<TabId, "suggested">; title: string; sub: string; icon: string }[] = [
  { id: "financials", title: "Financial performance", sub: "Revenue, profit, margins, growth", icon: "bars" },
  { id: "valuation", title: "Valuation & returns", sub: "P/E, EV/EBITDA, price and returns", icon: "line" },
  { id: "business", title: "Business & segment analysis", sub: "Segments, ownership, how it compares", icon: "building" },
  { id: "outlook", title: "Outlook & risks", sub: "Model scores, red flags, key risks", icon: "gauge" },
];

/** Indian financial year quarters: Q1 is April to June, Q4 is January to March. */
export const QUARTERS: { n: 1 | 2 | 3 | 4; months: string }[] = [
  { n: 1, months: "Apr–Jun" }, { n: 2, months: "Jul–Sep" }, { n: 3, months: "Oct–Dec" }, { n: 4, months: "Jan–Mar" },
];
export const quarterQuestion = (sym: string, q: { n: number; months: string }, fy?: string): string =>
  fy ? `How did ${sym} do in Q${q.n} of ${fy} (${q.months}): revenue, profit and margins against the same quarter a year earlier?`
    : `How did ${sym} do in Q${q.n} (${q.months}) of the latest financial year: revenue, profit and margins against the same quarter a year earlier?`;
/** The financial years to pick from (April to March, named by the year they end in): the current one and the three before it. */
export const financialYears = (today: Date = new Date()): string[] => {
  const end = today.getMonth() >= 3 ? today.getFullYear() + 1 : today.getFullYear();
  return [0, 1, 2, 3].map((k) => `FY${String(end - k).slice(2)}`);
};
export const quarterTrendQuestion = (sym: string): string => `How have ${sym}'s revenue and profit moved quarter by quarter (Q1 to Q4) over the last two financial years?`;

export type Q = { id: string; text: string; needsSecondCompany?: boolean };

const fill = (t: string, sym: string) => t.replace(/\{company_2\}/g, SECOND).replace(/\{company\}/g, sym).replace(/\{n\}/g, "5");

/** Task #961, fix 3: which questions fit the company's kind of business, as the server says (GET /api/ask/suggestions/<symbol>). The kind itself stays on
 *  the server. "bank": its four own questions; "no-ebitda" (lenders, insurers): the usual list less the unfit ones; "general": no kind is known. */
export type Fit = { set: "bank" | "no-ebitda" | "usual" | "general"; questions: Q[] | null };
/** Measures that do not describe a company whose business is borrowing and lending, or insuring. */
const UNFIT = /\bebitda\b|\bnet debt\b|\bdebt[- ]to[- ]equity\b/i;
/** Whether a listed question may be suggested. With no reply (`null`), the kind is not known, so an unfit measure is not suggested either. */
export const fits = (text: string, fit?: Fit | null): boolean => (fit !== null && fit?.set !== "bank" && fit?.set !== "no-ebitda") || !UNFIT.test(text);

/** The questions of one company tab, with the company filled in. */
export function tabQuestions(tab: TabId, sym: string, lender: boolean, fit?: Fit | null): Q[] {
  if (tab === "suggested") return fit?.questions ?? suggestions.company.filter((q) => fits(q.text, fit)).slice(0, 5).map((q) => ({ id: q.id, text: fill(q.text, sym) }));
  const groups = TABS.find((t) => t.id === tab)?.groups ?? [];
  const plain = suggestions.company.find((q) => q.id === "C.6.1.1")!;              // "PE, PB and P/S", in place of the same question with EV/EBITDA
  return bankGroups(`/stocks/${sym}`, { lender }).filter((g) => groups.includes(g.n)).flatMap((g) => g.items)
    .map((q) => (q.id === "C.6.Q22" && !fits(q.text, fit) ? { id: plain.id, text: fill(plain.text, sym) } : q)).filter((q) => fits(q.text, fit));
}

/** Market & economy: general questions, answered from written text (task #138: no language model). */
export const MARKET_QUESTIONS: Q[] = [
  { id: "m1", text: "What do FII and DII flows tell us about the market?" },
  { id: "m2", text: "How do interest rates and the repo rate affect the stock market?" },
  { id: "m3", text: "What does it mean when the Nifty 50 is above or below its 200-day average?" },
  { id: "m4", text: "Which sectors have been leading the market, and how can I see it on FinLit?" },
];
const starter = (i: number): Q => ({ id: "s" + i, text: STARTERS[i].q });
/** Investment concepts and Platform & tools answer at once from the written starters (no model call). */
export const CONCEPT_QUESTIONS: Q[] = [starter(3), starter(2), starter(4)];
export const PLATFORM_QUESTIONS: Q[] = [starter(1), starter(5)];     // task #575: never starter(0), the retired score's question
/** Task #138: the general market questions answer at once from written text too (they describe how things work, so no live figure is needed and no model call is made).
 *  Questions about a company still go to the assistant, which uses FinLit's data; the site keeps those answers for a while, so a repeat is instant. */
export const MARKET_ANSWERS: Record<string, string> = {
  [MARKET_QUESTIONS[0].text]: "FII (foreign institutional investors) and DII (domestic institutions such as mutual funds and insurers) flows are the net amounts these groups put into or took out of Indian shares on a day. Large FII selling has often coincided with weaker markets and a softer rupee, and DII buying has often absorbed part of it; when both are net buyers, prices have tended to have broad support. Flows describe who traded, not what comes next. FinLit shows the daily and monthly figures on the FII / DII page. Information only, not investment advice.",
  [MARKET_QUESTIONS[1].text]: "The repo rate is the rate at which the RBI lends to banks. When it rises, borrowing becomes dearer for companies and households, fixed deposits and bonds pay more, and the present value of future profits falls, which has tended to weigh on share prices, most of all for rate-sensitive sectors such as banks, real estate and autos. Cuts work the other way. The effect depends on how far a change was already expected. FinLit's Macro page shows the rate history. Information only, not investment advice.",
  [MARKET_QUESTIONS[2].text]: "The 200-day average is the mean closing level of the Nifty 50 over the last 200 trading sessions, a common way to describe the long-term trend. Above it, the index has been rising over that period; below it, the long-term trend has been down. It describes past prices only and says nothing certain about what happens next; markets often cross it back and forth. FinLit's Sector Pulse page shows the Nifty 50 against its 200-day average at the top. Information only, not investment advice.",
  [MARKET_QUESTIONS[3].text]: "On FinLit, Sector Pulse lists every industry group with its recent returns and how many of its stocks are above their short and longer averages, and Sector Rotation places each sector in one of four corners by its recent strength and momentum, so you can see which have been rising faster than the market and which are slowing. Both use the latest closing prices and show their date. They describe what prices have done, not what they will do. Information only, not investment advice.",
};
export const writtenAnswer = (text: string): string | undefined => STARTERS.find((s) => s.q === text)?.a ?? MARKET_ANSWERS[text];

export const categoryQuestions = (c: Exclude<CategoryId, "company">): Q[] => (c === "market" ? MARKET_QUESTIONS : c === "concepts" ? CONCEPT_QUESTIONS : PLATFORM_QUESTIONS);

/** Related questions after an answer: the next ones from the same list that have not been asked yet (at most 3), so the user keeps exploring with the context kept. */
export function related(pool: Q[], asked: string[], limit = 3): Q[] {
  const done = new Set(asked);
  return pool.filter((q) => !done.has(q.text) && !q.needsSecondCompany).slice(0, limit);
}

export { isLenderSector };
