// Task #849: the answers scripts/record-local-clip.mjs gives the page "Market events & index" while it is recorded (ANSWERS=./clip-answers-market-events.mjs).
// The page's own feeds come from an outside provider the local copy does not ask. The companies, their codes and their filings are made up, named so that
// nobody takes them for real ones. The index levels are the public close of 24 Dec 2026 (GET /api/indices), and the IPO dates those of the four issues then
// announced, and the results dates known on 27 Dec; the page shows only how many.
const KIND = [["Cables", "EXCABLE"], ["Foods", "EXFOODS"], ["Steel", "EXSTEEL"], ["Pharma", "EXPHARMA"], ["Motors", "EXMOTORS"], ["Software", "EXSOFT"], ["Cement", "EXCEMENT"], ["Textiles", "EXTEX"],
  ["Logistics", "EXLOGIST"], ["Chemicals", "EXCHEM"], ["Power", "EXPOWER"], ["Retail", "EXRETAIL"], ["Tools", "EXTOOLS"], ["Paper", "EXPAPER"], ["Hotels", "EXHOTELS"]];
const TOLD = [
  ["Bagging/Receiving of orders/contracts", "an order worth ₹42 crore, to be delivered over twelve months"],
  ["Outcome of Board Meeting", "the outcome of the board meeting: the new plant at Example City is approved"],
  ["Press Release", "a press release titled \"New distribution centre opens in the western region\""],
  ["Investor Presentation", "the presentation for investors on the September quarter"],
  ["Updates", "the start of commercial production on its second line"],
  ["Allotment of Securities", "the allotment of 1,20,000 equity shares under its employee stock option plan"],
  ["Trading Window", "the closing of the trading window"],
  ["Acquisition", "the purchase of the remaining 26% of its packaging subsidiary"],
  ["Change in Directors/ Key Managerial Personnel/ Auditor", "the appointment of an independent director for five years"],
  ["Copy of Newspaper Publication", "a copy of its newspaper publication"],
  ["Credit Rating", "its long-term credit rating, reaffirmed by the agency"],
  ["Dividend", "an interim dividend of ₹2 a share"],
];
const DAYS = ["2026-12-24", "2026-12-23", "2026-12-22", "2026-12-21"];
const announcements = Array.from({ length: 240 }, (_, i) => {
  const [name, symbol] = KIND[(i * 4) % KIND.length], [category, what] = TOLD[(i * 5) % TOLD.length], at = 17 * 60 + 42 - (i % 60) * 7;
  return { date: `${DAYS[Math.floor(i / 60)]}T${String(Math.floor(at / 60)).padStart(2, "0")}:${String(at % 60).padStart(2, "0")}:00`, symbol, category,
    description: `Example ${name} Limited has informed the Exchange about ${what}`, document_url: "https://example.com/filing.pdf" };
});
const index = (code, name, exchange, close, changePct, pe) => ({ code, name, group: "Broad market", exchange, close, changePct, points: null, open: null, high: null, low: null, pe, pb: null, divYield: null,
  date: "2026-12-24", time: null, valDate: "2026-12-24", source: "finedge" });
const INDICES = [
  index("NIF50", "Nifty 50", "NSE", 25280.4, -0.96, 20.79),
  index("SNSXSENSEX", "BSE SENSEX", "BSE", 82965.33, 0.16, null),
  index("NIFBAN", "Nifty Bank", "NSE", 62977.1, -0.02, 13.92),
  index("NIFMID100", "NIFTY MIDCAP 100", "NSE", 60868.7, -0.94, 27.59),
  index("NIFSMA100", "NIFTY Smallcap 100", "NSE", 19742.8, -0.45, 35.35),
  index("NIFIT", "Nifty IT", "NSE", 31582.5, -2.38, 19.75),
  index("INDVIX", "INDIA VIX", "NSE", 12.66, -3.19, null),
];
const feed = (items) => ({ items, total: items.length, fetchedAt: "2026-12-24T12:15:00Z", cached: true, provider: "FinEdge" });
export default {
  "/api/premium/markets/announcements": feed(announcements),
  "/api/premium/markets/ipo": feed(Array.from({ length: 4 }, () => ({ start_date: "2026-12-28", end_date: "2026-12-30" }))),
  "/api/indices": { key: ["NIF50", "SNSXSENSEX", "NIFBAN", "NIFMID100", "NIFSMA100", "NIFIT", "INDVIX"], asOf: "2026-12-24", live: false, marketOpen: false, items: INDICES },
  "/api/results/calendar": { days: [{ date: "2026-12-30", n: 5, due: true }, { date: "2027-01-15", n: 46, due: true }] },
  "/api/premium/": feed([]),                    // the other tabs, read ahead by the page and not shown
};
