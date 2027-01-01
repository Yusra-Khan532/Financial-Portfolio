// Task #665 (search stage S5, the tool template): the /calculators and /methodology hubs (pages/Hubs.tsx).
// The calculators are lib/nav.ts's "calc" group, the menu's own list, so the XIRR calculator stays off it (task #484: menus only).
// CALC_METHOD is the method each calculator page writes out, in one line taken from that page (SipCalculator.tsx, RiskRatioCalculators.tsx,
// EpsCalculator.tsx, Dcf.tsx, ReverseValuation.tsx). METHOD_GROUPS lists the public pages that explain how FinLit works something out; every one
// opens for a visitor who is not signed in (checked on the live site, 13 Dec 2026). backend/finlit/seo_pages.py keeps the same lines for
// crawlers, and backend/tests/test_hubs_665.py keeps the two equal. Describe, never advise.

export const CALC_METHOD: Record<string, string> = {
  "/eps-calculator": "EPS is net profit less preference dividends, divided by the weighted average basic or diluted shares; PEG uses the growth rate you assume, not a history.",
  "/dcf-calculator": "Free cash flow is projected for ten years, a terminal value is added by the growth formula or an exit multiple, and all of it is discounted to today; equity value is enterprise value less net debt.",
  "/reverse-valuation": "It projects revenue, margin and free cash flow, discounts them to today, and finds the one assumption (growth, margin, exit multiple or return) that today's price needs.",
  "/sip-calculator": "Value = P × ((1 + i)^n − 1) ÷ i for a Normal SIP paid at the start of each month; a Step-up SIP raises the monthly amount once a year.",
  "/sharpe-ratio-calculator": "The mean return above the risk-free rate, divided by the standard deviation of those returns, made yearly by the square root of the periods in a year.",
  "/sortino-ratio-calculator": "The mean return above a minimum acceptable return, divided by the downside deviation, which counts only the falls below it, made yearly the same way.",
};

export type MethodItem = { to: string; name: string; line: string };
export type MethodGroup = { title: string; items: MethodItem[] };

export const METHOD_GROUPS: MethodGroup[] = [
  { title: "Scores and labels", items: [
    { to: "/methodology/mf-score", name: "What the Mutual Fund Score means", line: "Its four parts (Performance, Risk, Cost and Quality), who a fund is compared with, and how much history a fund needs." },
    { to: "/leadership-label", name: "Leader, In line, Laggard", line: "How a share price is placed against its peer group over the last 12 months and its sector index, refreshed weekly after Friday's close." },
  ] },
  { title: "Sectors", items: [
    { to: "/learn/sector-signals", name: "How to use Sector Pulse", line: "What each Sector Pulse reading means for an NSE industry with enough actively traded stocks, from Below trend onwards." },
    { to: "/learn/sector-rotation", name: "How to use Sector Rotation", line: "How every NSE industry is compared with the average group, all industries and sector groups counted equally." },
  ] },
  { title: "Global Desk", items: [
    { to: "/world/methodology", name: "Methodology and corrections", line: "How the desk forms stories and labels them with world drivers, how fresh each source lane is, and how often the labels match a gold set of labelled headlines." },
    { to: "/world/sources", name: "Global Desk sources", line: "Where the desk reads the world, how a backup takes over when a source stops answering, and how FinLit uses AI." },
    { to: "/world/gauges", name: "FinLit gauges", line: "Each gauge's sum written out with that day's inputs, under How it is computed, with its sources and history." },
  ] },
  { title: "How FinLit publishes", items: [
    { to: "/editorial-policy", name: "Editorial policy", line: "How figures, scores and readings are made and checked, how AI-written text is checked, and why no one pays for placement." },
    { to: "/corrections", name: "Corrections", line: "How to report an error from any page, what the team does with it, and how fixes are recorded and dated." },
    { to: "/data-sources", name: "Data sources", line: "Every source behind FinLit's figures, with what each gives and how often it is read." },
  ] },
  { title: "Calculators and words", items: [
    { to: "/calculators", name: "Calculators", line: "The formula each calculator uses, from P/E and DCF to SIP growth and the Sharpe and Sortino ratios." },
    { to: "/glossary", name: "Glossary", line: "Term cards with a How FinLit measures it line where FinLit works a figure out in its own way." },
  ] },
];

// The method behind FinLit Prism is not published (content/pageFaqs.ts, Prism's questions: "The weights, the industry ranges and the rules stay on our side").
export const PRISM_NOTE = "FinLit Prism, the company score, is not explained here: its report shows the main inputs it used and the result for each part; the score counts more parameters than are shown, and the full list, its weights, industry ranges and rules are not published.";
