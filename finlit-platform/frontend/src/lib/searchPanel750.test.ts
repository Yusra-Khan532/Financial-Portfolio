// Task #750 (the team's search pack of 16 Dec 2026, 04_search_ranking_and_data_rules.md and 06_acceptance_checklist.md): the ranking rules on real
// rows of the live search list (names, codes, market values, NSE industries as /api/stocks/search-index gave them on 17 Dec 2026).
import { describe, expect, it } from "vitest";
import {
  ago, asked, capBand, countBy, lastSession, movingMost, moversTitle, didYouMean, emptyLine, fmtCount, fundStem, groupsOf, norm, onePerFund, parseQuery, passesStock, ratingKey, remember, runSearch,
  scoreText, sortStocks, statusLine, stocksFromIndex, toneOf, tries, NO_STOCK_FILTER, type EtfE, type FundE, type IndexE, type Lists, type PageE, type DocE,
} from "./searchPanel";

const ROWS: [string, string, string, number, string, string][] = [
  ["RELIANCE", "Reliance Industries Ltd", "500325", 1683178, "Petroleum Products", "Energy"],
  ["HDFCBANK", "HDFC Bank Ltd", "500180", 1348511, "Banks", "Financial Services"],
  ["ICICIBANK", "ICICI Bank Ltd", "532174", 1190954, "Banks", "Financial Services"],
  ["SBIN", "State Bank Of India", "500112", 999877, "Banks", "Financial Services"],
  ["TCS", "Tata Consultancy Services Ltd", "532540", 902713, "IT - Software", "Information Technology"],
  ["544937", "National Stock Exchange Of India Ltd", "544937", 646891, "", "Financial Services"],
  ["LT", "Larsen & Toubro Ltd", "500510", 590376, "Construction", "Industrials"],
  ["LICI", "Life Insurance Corporation Of India", "543526", 523078, "Insurance", "Financial Services"],
  ["KOTAKBANK", "Kotak Mahindra Bank Ltd", "500247", 516296, "Banks", "Financial Services"],
  ["INFY", "Infosys Ltd", "500209", 445518, "IT - Software", "Information Technology"],
  ["AXISBANK", "Axis Bank Ltd", "532215", 445102, "Banks", "Financial Services"],
  ["M&M", "Mahindra & Mahindra Ltd", "500520", 431287, "Automobiles", "Consumer Discretionary"],
  ["ULTRACEMCO", "UltraTech Cement Ltd", "532538", 355236, "Cement & Cement Products", "Commodities"],
  ["SBILIFE", "SBI Life Insurance Company Ltd", "540719", 181426, "Insurance", "Financial Services"],
  ["BANKBARODA", "Bank Of Baroda", "532134", 150927, "Banks", "Financial Services"],
  ["HDFCLIFE", "HDFC Life Insurance Company Ltd", "540777", 131225, "Insurance", "Financial Services"],
  ["HDFCAMC", "HDFC Asset Management Company Ltd", "541729", 116065, "Capital Markets", "Financial Services"],
  ["IDFCFIRSTB", "IDFC First Bank Ltd", "539437", 71225, "Banks", "Financial Services"],
  ["LTF", "L&T Finance Ltd", "533519", 66206, "Finance", "Financial Services"],
  ["M&MFIN", "Mahindra & Mahindra Financial Services Ltd", "532720", 36813, "Finance", "Financial Services"],
  ["LICHSGFIN", "LIC Housing Finance Ltd", "500253", 30867, "Finance", "Financial Services"],
  ["RPOWER", "Reliance Power Ltd", "532939", 6539, "Power", "Utilities"],
  ["GOLDIAM", "Goldiam International Ltd", "526729", 4440, "Consumer Durables", "Consumer Discretionary"],
  ["RELINFRA", "Reliance Infrastructure Ltd", "500390", 2426, "Power", "Utilities"],
  ["NUCLEUS", "Nucleus Software Exports Ltd", "531209", 1614, "IT - Software", "Information Technology"],
];
const sectors = [...new Set(ROWS.map((r) => r[5]))], industries = [...new Set(ROWS.map((r) => r[4]).filter(Boolean))];
const IDX = {
  rows: [["^NSEI", "Nifty 50", null, 1] as const, ...ROWS.map((r) => [r[0], r[1], r[2], 1] as const)],
  mc: [0, ...ROWS.map((r) => r[3])], sectors, sec: [-1, ...ROWS.map((r) => sectors.indexOf(r[5]))], industries, ind: [-1, ...ROWS.map((r) => industries.indexOf(r[4]))],
};
const stocks = stocksFromIndex(IDX, (s) => (s === "HDFCBANK" ? { price: 991.5, chg: -0.32 } : undefined), new Set(["INFY"]));
const fund = (code: number, name: string, amc: string, cat: string, plan: string, aum: number): FundE => ({
  k: "fund", id: "f:" + code, code, name, amc, cat, plan, nav: 10, chg: 0, date: null, r1y: null, r3y: null, r5y: null, aum, ter: null, logo: null, alt: false, _n: norm(`${name} ${amc} ${cat} ${plan}`),
});
const etf = (sym: string, name: string, house: string, cat: string, rank: number): EtfE => ({
  k: "etf", id: "e:" + sym, sym, name, house, cat, catKey: cat.toLowerCase(), price: 100, chg: 0, date: null, r1y: null, c3y: null, lo: null, hi: null, turn: 100 - rank, rank, logo: null, _n: norm(`${name} ${sym} ${cat} ${house}`),
});
const index = (code: string, name: string): IndexE => ({ k: "index", id: "i:" + code, code, name, val: 1, chg: 0, desc: "", date: null, main: false, _n: norm(name) });
const page = (name: string, path: string, area: string): PageE => ({ k: "page", id: "p:" + path, name, area, path, desc: "", gold: false, _n: norm(`${name} ${area}`) });
const doc = (name: string, path: string): DocE => ({ k: "doc", id: "d:" + path, name, sub: "Indices", path, _n: norm(name) });
const L = (over: Partial<Lists> = {}): Lists => ({
  stocks, funds: [], etfs: [], indices: [], news: [], pages: [], docs: [], industries: countBy(stocks, "industry"), sectors: countBy(stocks, "sector"), ...over,
});
const top = (q: string, l = L()) => runSearch(l, q).stock.map((x) => x.o.name);

describe("task #750: the search list as companies", () => {
  it("ranks by market value, drops index rows, marks BSE-only codes and the visitor's holdings, and joins one price", () => {
    expect(stocks).toHaveLength(ROWS.length);
    expect(stocks[0].sym).toBe("RELIANCE");
    expect(stocks.map((s) => s.rank).slice(0, 3)).toEqual([1, 2, 3]);
    const nse = stocks.find((s) => s.sym === "544937")!;
    expect(nse.bse).toBe(true);
    expect(stocks.find((s) => s.sym === "INFY")!.held).toBe(true);
    expect(stocks.find((s) => s.sym === "HDFCBANK")!.chg).toBe(-0.32);
    expect(countBy(stocks, "industry").Banks).toBe(7);
  });
});

describe("task #750: 06 acceptance, the named searches", () => {
  it('"hdfc" puts HDFC Bank first', () => expect(top("hdfc")[0]).toBe("HDFC Bank Ltd"));
  it('"sbi", "nse", "lic" find the right company', () => {
    expect(top("sbi")[0]).toBe("State Bank Of India");
    expect(top("nse")[0]).toBe("National Stock Exchange Of India Ltd");
    expect(top("lic")[0]).toBe("Life Insurance Corporation Of India");
  });
  it('"m&m" finds Mahindra & Mahindra by its ticker; "l&t" Larsen & Toubro by its initials', () => {
    expect(norm("m&m")).toBe("m and m");
    expect(top("m&m")[0]).toBe("Mahindra & Mahindra Ltd");
    expect(top("l&t")[0]).toBe("Larsen & Toubro Ltd");
  });
  it('"544937" finds National Stock Exchange of India by its BSE code', () => {
    const r = runSearch(L(), "544937");
    expect(r.stock[0].o.name).toBe("National Stock Exchange Of India Ltd");
    expect(r.stock[0].s).toBeGreaterThanOrEqual(1000);
  });
  it('"bank" offers Browse Banks and lists the large banks, not Bank of Baroda first for its name', () => {
    const r = runSearch(L(), "bank");
    expect(r.browse).toEqual({ type: "industry", name: "Banks", n: 7 });
    expect(r.stock.slice(0, 4).map((x) => x.o.sym)).toEqual(["HDFCBANK", "ICICIBANK", "SBIN", "KOTAKBANK"]);
  });
  it('an exact hit ("sbi") offers no Browse chip; a sector word does', () => {
    expect(runSearch(L(), "sbi").browse).toBeNull();
    expect(runSearch(L(), "utilities").browse).toEqual({ type: "sector", name: "Utilities", n: 2 });
  });
  it('"gold etf" puts ETFs first and does not lead with a company named Gold', () => {
    const l = L({ etfs: [etf("GOLDBEES", "Nippon India ETF Gold BeES", "Nippon India", "Gold", 1), etf("NIFTYBEES", "Nippon India ETF Nifty 50 BeES", "Nippon India", "Nifty 50", 0)] });
    const r = runSearch(l, "gold etf");
    expect(r.query.intent.etf).toBe(true);
    // the lists are what the server found for these words; one the words do not start stays, under the matched ones
    expect(r.etf.map((x) => x.o.sym)).toEqual(["GOLDBEES", "NIFTYBEES"]);
    const g = groupsOf(r, r.stock.map((x) => x.o));
    expect(g[0].key).toBe("etf");
    expect(r.stock[0].o.name).toBe("Goldiam International Ltd");
    expect(r.stock[0].s).toBeLessThan(r.etf[0].s);
  });
  it('"flexi cap fund" puts funds first and matches on name, fund house and category', () => {
    const l = L({ funds: [fund(1, "Parag Parikh Flexi Cap Fund", "PPFAS Mutual Fund", "Flexi Cap Fund", "Direct", 1e5), fund(2, "HDFC Mid Cap Fund", "HDFC Mutual Fund", "Mid Cap Fund", "Direct", 8e4)] });
    const r = runSearch(l, "flexi cap fund");
    expect(r.query.core).toEqual(["flexi", "cap"]);
    expect(r.fund[0].o.code).toBe(1);
    expect(groupsOf(r, r.stock.map((x) => x.o))[0].key).toBe("fund");
  });
  it('"relaince" finds nothing and offers Did you mean Reliance Industries', () => {
    expect(top("relaince")).toEqual([]);
    expect(didYouMean(stocks, "relaince")[0].name).toBe("Reliance Industries Ltd");
    expect(didYouMean(stocks, "xyzq")).toEqual([]);
  });
});

describe("task #750: groups, limits and the other kinds", () => {
  it("the first group shows 6 companies, later groups their own limit; news drops 50 against the others", () => {
    const l = L({ indices: [index("NIFBAN", "Nifty Bank"), index("NIFPSB", "Nifty PSU Bank"), index("NIFPVB", "Nifty Private Bank"), index("BANKEX", "BSE BANKEX")] });
    const r = runSearch(l, "bank");
    const g = groupsOf(r, r.stock.map((x) => x.o));
    expect(g[0]).toMatchObject({ key: "stock", limit: 6 });
    expect(g.find((x) => x.key === "index")!.limit).toBe(3);
  });
  it("a guide with the same name as an index is hidden; pages score above guides", () => {
    const l = L({ indices: [index("NIF50", "Nifty 50")], docs: [doc("Nifty 50", "/learn/indices/nifty-50"), doc("Nifty 50 explained", "/learn/indices/n50")], pages: [page("Results", "/results", "Follow the market")] });
    const r = runSearch(l, "nifty 50");
    expect(r.learn.map((x) => x.o.name)).toEqual(["Nifty 50 explained"]);
    expect(runSearch(l, "results").learn[0].o.k).toBe("page");
  });
  it("scoreText: every word starts a word; +120 for the start, +80 for the phrase", () => {
    expect(scoreText("nifty bank", ["bank"], 560)).toBe(640);
    expect(scoreText("nifty bank", ["nif", "ban"], 560)).toBe(560);
    expect(scoreText("nifty bank", ["nifty", "bank"], 560)).toBe(680);
    expect(scoreText("bse bankex", ["ank"], 560)).toBe(0);
  });
  it("parseQuery drops intent and filler words from the words matched", () => {
    expect(parseQuery("HDFC Bank share price")).toMatchObject({ core: ["hdfc", "bank"], intent: { etf: false, fund: false } });
    expect(parseQuery("SBI mutual fund")).toMatchObject({ core: ["sbi"], intent: { fund: true }, fundWord: "mutual" });
  });
});

describe("task #750: filters, sorts and words", () => {
  it("size bands by rank, rating keys by word or number, and the filters", () => {
    expect([capBand(1), capBand(100), capBand(101), capBand(250), capBand(251)]).toEqual(["Large", "Large", "Mid", "Mid", "Small"]);
    expect(ratingKey(71, "HEALTHY")).toBe("H");
    expect(ratingKey(81, null)).toBe("S");
    expect(ratingKey(null, null)).toBeNull();
    const banks = stocks.filter((s) => passesStock(s, { ...NO_STOCK_FILTER, industry: "Banks" }));
    expect(banks).toHaveLength(7);
    expect(stocks.filter((s) => passesStock(s, { ...NO_STOCK_FILTER, mine: true })).map((s) => s.sym)).toEqual(["INFY"]);
    const up = { ...stocks[0], st: 41, lt: 35 }, mixed = { ...stocks[0], st: -30, lt: 45 };
    expect(passesStock(up, { ...NO_STOCK_FILTER, trend: "st_positive_lt_positive" })).toBe(true);
    expect(passesStock(mixed, { ...NO_STOCK_FILTER, trend: "st_positive_lt_positive" })).toBe(false);
    expect(passesStock(mixed, { ...NO_STOCK_FILTER, trend: "st_negative_lt_positive" })).toBe(true);
    expect(passesStock(stocks[0], { ...NO_STOCK_FILTER, trend: "st_neutral_lt_neutral" })).toBe(false);   // no scores: no alignment
  });
  it("sorts by size, Fundamental, today and A–Z", () => {
    expect(sortStocks(stocks, "az")[0].name).toBe("Axis Bank Ltd");
    expect(sortStocks(stocks, "mc")[0].sym).toBe("RELIANCE");
    expect(sortStocks(stocks, "chg")[0].sym).toBe("HDFCBANK");
  });
  it("counts, footer lines, ago, tone words", () => {
    expect(fmtCount(5887)).toBe("5.9k");
    expect(fmtCount(999)).toBe("999");
    expect(statusLine({ stock: 22, fund: 0, etf: 2, index: 1, learn: 2, news: 2 })).toBe("22 companies · 2 ETFs · 1 index · 2 pages and guides · 2 news items");
    expect(statusLine({ stock: 0, fund: 0, etf: 0, index: 0, learn: 0, news: 0 })).toBe("No results");
    expect(emptyLine(5806, 278)).toBe("Search 5,806 companies, 8,500+ funds, 278 indices, ETFs and pages");
    const now = Date.UTC(2026, 11, 17, 6);
    expect([ago(now - 20_000, now), ago(now - 5 * 60_000, now), ago(now - 2 * 3_600_000, now), ago(now - 30 * 3_600_000, now), ago(now - 5 * 86_400_000, now)])
      .toEqual(["Just now", "5 min ago", "2 h ago", "Yesterday", "5 days ago"]);
    expect([toneOf("clearly_positive"), toneOf("negative"), toneOf("neutral"), toneOf("routine"), toneOf(null)]).toEqual(["positive", "negative", "neutral", "routine", null]);
  });
  it("recent searches and Try chips", () => {
    expect(remember(["hdfc", "gold etf"], "HDFC")).toEqual(["HDFC", "gold etf"]);
    expect(remember(["a", "b", "c", "d", "e", "f"], "g")).toHaveLength(6);
    expect(tries([])).toHaveLength(6);
    expect(tries(["gold etf", "hdfc"])).toEqual(["nifty 50", "bank", "flexi cap fund"]);
  });
  it("one row per fund: the Direct plan, noting a Regular one; a plan asked for keeps that plan", () => {
    const rows = [
      { name: "Parag Parikh Flexi Cap Fund - Regular Plan - Growth", plan: "Regular", option: "Growth" },
      { name: "Parag Parikh Flexi Cap Fund - Direct Plan - IDCW", plan: "Direct", option: "IDCW" },
      { name: "Parag Parikh Flexi Cap Fund - Direct Plan - Growth", plan: "Direct", option: "Growth" },
      { name: "Quant Small Cap Fund - Regular Plan - Growth", plan: "Regular", option: "Growth" },
    ];
    expect(fundStem(rows[0].name)).toBe("Parag Parikh Flexi Cap Fund");
    const one: { name: string; alt?: boolean }[] = onePerFund(rows);
    expect(one.map((r) => [r.name, r.alt ?? false])).toEqual([["Parag Parikh Flexi Cap Fund - Direct Plan - Growth", true], ["Quant Small Cap Fund - Regular Plan - Growth", false]]);
    expect(onePerFund(rows, "Regular").map((r) => r.plan)).toEqual(["Regular", "Regular"]);
  });
});

describe("task #750: the empty box's movers follow the last session, not the calendar day", () => {
  const mk = (sym: string, rank: number, date: string | null, chg: number) => ({ ...stocks[0], id: "s:" + sym, sym, rank, date, chg, held: false });
  const list = [mk("A", 1, "2026-12-18", 1.2), mk("B", 2, "2026-12-18", -3.4), mk("C", 3, "2026-12-17", 9.9), mk("D", 900, "2026-12-19", 5)];
  it("the last session is the newest date among the 200 largest (a small company's later date does not count)", () => {
    expect(lastSession(list)).toBe("2026-12-18");
    expect(lastSession([])).toBe("");
  });
  it("the movers are that session's, largest move first; an older price never joins them", () => {
    const day = lastSession(list);
    expect(movingMost(list.filter((s) => s.rank <= 200 && s.date === day)).map((s) => s.sym)).toEqual(["B", "A"]);
  });
  it("the title says today on the day, and names the session otherwise (before the open, weekends, holidays)", () => {
    expect(moversTitle("Large companies", "2026-12-18", "2026-12-18")).toBe("Large companies moving most today");
    expect(moversTitle("Your holdings", "2026-12-18", "2026-12-19")).toBe("Your holdings that moved most on Fri, 18 Dec");
    expect(moversTitle("Large companies", "", "2026-12-19")).toBe("Large companies moving most today");
  });
});

describe("task #660 (27 Dec 2026, M): questions, calculators and a misspelt name", () => {
  const page = (to: string, name: string, extra = "") => ({ k: "page" as const, id: "p:" + to, name, area: "Tools", path: to, desc: "", gold: false, _n: norm(`${name} ${extra}`) });
  it("a question asks for the words inside it; a company's own name is left as typed", () => {
    expect(asked("what is pe ratio")).toBe("pe ratio");
    expect(asked("how to calculate xirr")).toBe("xirr");
    expect(asked("meaning of roe")).toBe("roe");
    expect(asked("roe meaning")).toBe("roe");
    for (const q of ["whirlpool", "what", "howard", "infosys", "hdfc bank"]) expect(asked(q), q).toBeNull();
  });
  it('"what is pe ratio" opens the Glossary on "pe ratio" first, then the P/E calculator', () => {
    const r = runSearch(L({ pages: [page("/sharpe-ratio-calculator", "Sharpe ratio calculator"), page("/eps-calculator", "P/E, EPS & PEG calculator", "pe ratio")] }), "what is pe ratio");
    expect(r.learn.map((x) => (x.o.k === "page" ? x.o.path : x.o.id))).toEqual(["/glossary?q=pe%20ratio", "/eps-calculator"]);
  });
  it('"sip calculator" lists the SIP calculator before the other calculators', () => {
    const r = runSearch(L({ pages: [page("/eps-calculator", "P/E, EPS & PEG calculator", "valuation sip calculators"), page("/dcf-calculator", "DCF valuation calculator", "valuation sip calculators"), page("/sip-calculator", "SIP calculator")] }), "sip calculator");
    expect(r.learn[0].o.name).toBe("SIP calculator");
    expect(r.learn).toHaveLength(3);
  });
});
