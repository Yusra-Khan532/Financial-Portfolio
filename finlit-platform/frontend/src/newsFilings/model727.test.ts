// Task #727: the pack's rules (finlit-news-filings docs/DATA-CONTRACT.md §1) on the fields /api/feed sends: the exchange headline, the plain
// headline, the level (worth a look / standard / routine), the tone, the day of the week; and the quiz and the catch-up built from real filings.
import { describe, expect, it } from "vitest";
import type { FeedItem } from "../lib/feed";
import { exchangesOf, filingOf, levelOf, origOf, plainOf, quizOf, storyOf, toneOf, weekDays, weekLabel, type Filing } from "./model";

const item = (o: Partial<FeedItem>): FeedItem => ({ id: 1, kind: "news", title: "x", symbol: "ACME", company: "Acme Ltd", source: "Exchange filing", link: "https://nsearchives.nseindia.in/a.pdf",
  date: "2026-12-13", category: "General Updates", period: null, summary: null, auto: true, topic: "other", sentiment: null, ...o });
const days = weekDays("2026-12-13");

describe("the week", () => {
  it("is today (IST) and the six days before it, newest first, today and yesterday named", () => {
    expect(days.map((d) => d.iso)).toEqual(["2026-12-13", "2026-12-12", "2026-12-11", "2026-12-10", "2026-12-09", "2026-12-08", "2026-12-07"]);
    expect(days[0].tag).toBe("Today");
    expect(days[1].tag).toBe("Yesterday");
    expect(weekLabel(days)).toBe("Mon 7 Dec – Sun 13 Dec 2026");
  });
});

describe("the exchange headline (orig)", () => {
  it("drops the category prefix and '<Company> Limited has informed the Exchange about/regarding/that'", () => {
    expect(origOf({ category: "Pendency of Litigation(s)/dispute(s) or the outcome impacting the Company", title: "Jindal Poly Films Limited has informed the Exchange about Pendency of Litigation(s)/dispute(s)" }))
      .toBe("Pendency of Litigation(s)/dispute(s)");
    expect(origOf({ category: "Disclosure of material issue", title: "Lancor Holdings Limited has informed regarding Disclosure of material issue" })).toBe("Disclosure of material issue");
    expect(origOf({ category: "General Updates", title: "General Updates: Jupiter Wagons Limited has informed the Exchange that it secures repeat order worth INR 128 crore" }))
      .toBe("It secures repeat order worth INR 128 crore");
  });
  it("a title the server cut at 140 characters ends with …", () => {
    const t = "Press Release: Wockhardt Limited has informed the Exchange regarding a press release dated December 15, 2026, titled \"Discovered for the world, launched fi";
    expect(origOf({ category: "Press Release", title: t })).toMatch(/launched fi…$/);
  });
});

describe("the plain headline (DATA-CONTRACT rules)", () => {
  const plain = (category: string, title: string) => plainOf({ category, title }, origOf({ category, title }));
  it("names the exchange's queries, SAST, trading plans, generic resignations and orders in plain words", () => {
    expect(plain("Clarification - Financial Results", "Clarification - Financial Results: The Exchange has sought clarification from Shyam Century Ferrous Limited")).toBe("Exchange asked the company to clarify its results filing");
    expect(plain("Price movement", "Price movement: Significant movement in price has been observed")).toBe("Exchange asked about a sharp move in the share price");
    expect(plain("Insider Trading / SAST", "Insider Trading / SAST: Disclosure")).toBe("Large shareholder reported a change in holding (SAST)");
    expect(plain("General Updates", "Disclosure under Regulation 29(2) of SEBI (Substantial Acquisition of Shares and Takeovers)")).toBe("Large shareholder reported a change in holding (SAST)");
    expect(plain("Trading Plan under PIT", "Trading Plan pursuant to SEBI (Prohibition of Insider Trading) Regulations, 2015")).toBe("An insider filed a plan to trade shares (trading plan)");
    expect(plain("Resignation of Director/KMP/SMP", "Resignation of Director/KMP/SMP")).toBe("A director or key manager resigned");
    expect(plain("Bagging/Receiving of orders/contracts", "Bagging/Receiving of orders/contracts")).toBe("Won a new order or contract");
  });
  it("a headline with no detail says so; a press release is 'Press release: <title>'", () => {
    expect(plain("General Updates", "General Updates")).toBe("General update — no detail in the headline");
    expect(plain("Company Update", "Please find the attached file.")).toBe("General update — no detail in the headline");
    expect(plain("Updates", "Corporate Announcement")).toBe("General update — no detail in the headline");
    expect(plain("Press Release", "Yatra Online Limited has informed the Exchange regarding a press release dated December 15, 2026, titled \"Intimation-Press Release\"."))
      .toBe("Press release: \"Intimation-Press Release\"");
    expect(plain("Press Release", "A press release dated December 07, 2026")).toBe("Press release");
  });
  it("otherwise the cleaned title", () => {
    expect(plain("Resignation", "Resignation of Mr Vikas Kapoor as Other of the company w.e.f. December 11, 2026.")).toBe("Resignation of Mr Vikas Kapoor as Other of the company w.e.f. December 11, 2026");
  });
});

describe("the level (DATA-CONTRACT 'Level rules', checked against the pack's own sorted sample)", () => {
  it("worth a look: orders, acquisitions, ratings, buybacks, litigation, regulator actions; CFO exits, RBI penalties, bonus, MD, fire, results", () => {
    expect(levelOf("Bagging/Receiving of orders/contracts", "Bagging/Receiving of orders/contracts", "", false)).toBe("key");
    expect(levelOf("Acquisition", "Acquisition", "neu", false)).toBe("key");
    expect(levelOf("Credit Rating- Revision", "Credit Rating- Revision", "", false)).toBe("key");
    expect(levelOf("Closure of Buy Back", "Closure of Buy Back with effect from December 14, 2026", "", false)).toBe("key");
    expect(levelOf("Action(s) taken or orders passed", "x", "", false)).toBe("key");
    expect(levelOf("Resignation", "Resignation of Mr. Arjun Wadhwa as Chief Financial Officer of the company", "neu", false)).toBe("key");
    expect(levelOf("General Updates", "Intimation Under Regulation 30 - RBI Penalty", "", false)).toBe("key");
    expect(levelOf("Record Date", "Record date for the purpose of Bonus is 16-Dec-2026.", "neu", false)).toBe("key");   // a key word beats a routine category (the pack's sample)
    expect(levelOf("Company Update", "Cessation of term of Managing Director", "", false)).toBe("key");
    expect(levelOf("General Updates", "Update on the Fire Incident occurred on November 12, 2026.", "neu", false)).toBe("key");
    expect(levelOf("Updates", "Submission of financial results for the quarter ended September", "neu", false)).toBe("key");
    expect(levelOf("Press Release", "A press release dated December 07, 2026", "pos", false)).toBe("key");
  });
  it("routine: a routine band always wins; ESOP, trading plans, SAST, record dates, corporate actions; stock options; no detail", () => {
    expect(levelOf("Acquisition", "Acquisition", "", true)).toBe("rtn");
    expect(levelOf("ESOP/ESOS/ESPS", "Allotment of 106400 Shares", "", false)).toBe("rtn");
    expect(levelOf("Insider Trading / SAST", "Disclosure", "", false)).toBe("rtn");
    expect(levelOf("Corp. Action", "Book closure for Extra-Ordinary General Meeting from 24/12", "", false)).toBe("rtn");
    expect(levelOf("Updates", "Grant of Restricted Stock Units", "", false)).toBe("rtn");
    expect(levelOf("Allotment of Securities", "Allotment of 24000 securities pursuant to ESOP", "", false)).toBe("rtn");
    expect(levelOf("General Updates", "General Updates", "neu", false)).toBe("rtn");
  });
  it("standard: everything else, including the exchange's results queries and a CFO named without an exit", () => {
    expect(levelOf("Clarification - Financial Results", "The Exchange has sought clarification from X with respect to Regulation 33", "neu", false)).toBe("std");
    expect(levelOf("Updates", "Authorization to Chief Financial Officer of the Company", "neu", false)).toBe("std");
    expect(levelOf("Company Update", "Update on acquisition under Reg. 30 of SEBI (LODR) 2015", "", false)).toBe("std");
    expect(levelOf("Outcome of Board Meeting", "Outcome of Board Meeting held on December 12, 2026.", "", false)).toBe("std");
  });
});

describe("the tone: three labels only, on the site's one tone scale (task #752 F-11)", () => {
  it("above +0.25 → Neutral–positive, below −0.25 → Neutral–negative (clearly negative included), between → Neutral; routine or no score → no chip", () => {
    const t = (score: number | null, band = "neutral") => toneOf({ score, band } as never);
    expect([t(-0.3, "negative"), t(0.3, "positive"), t(0.7, "clearly_positive"), t(0.2, "positive"), t(-0.8, "clearly_negative"), t(null, "routine"), toneOf(null)])
      .toEqual(["neg", "pos", "pos", "neu", "neg", "", ""]);
  });
});

describe("one /api/feed item → the page's filing", () => {
  it("maps the day, the company without 'Ltd', the topic group, the level and whether it is a results filing", () => {
    const f = filingOf(item({ id: 9, date: "2026-12-11", company: "JUPITER WAGONS LIMITED", category: "Bagging/Receiving of orders/contracts", title: "Bagging/Receiving of orders/contracts", topic: "orders", kind: "result" }), days)!;
    expect(f).toMatchObject({ id: 9, d: 2, co: "Jupiter Wagons", tp: "orders", g: 1, lv: "key", res: true, t: "Won a new order or contract" });
    expect(filingOf(item({ date: "2026-11-01" }), days)).toBeNull();   // outside the week
    expect(filingOf(item({ topic: undefined }), days)!.tp).toBe("other");
  });
  it("names the exchanges from the links", () => {
    expect(exchangesOf(["https://nsearchives.nseindia.in/a.pdf", "https://www.bseindia.com/x.pdf", "-"])).toBe("NSE and BSE");
    expect(exchangesOf(["https://nsearchives.nseindia.in/a.pdf"])).toBe("NSE");
    expect(exchangesOf(["-", null])).toBeNull();
  });
});

describe("Decode the filing and Catch me up use real filings only", () => {
  const F = (o: Partial<Filing>): Filing => ({ id: 1, d: 0, date: "2026-12-13", sym: "A", co: "A Co", t: "t", orig: "o", tp: "other", g: 5, cat: "General Updates", tone: "", lv: "std", res: false, link: null, ...o });
  it("each question is asked about the newest loaded filing of its kind; a kind with none this week is left out", () => {
    const q = quizOf([F({ id: 1, co: "Nelcast", cat: "Price movement", orig: "Significant movement in price has been observed" }), F({ id: 2, co: "Fedbank", cat: "ESOP/ESOS/ESPS", orig: "Allotment of 106400 Shares" })]);
    expect(q.map((x) => [x.co, x.id, x.right])).toEqual([["Fedbank", 2, 0], ["Nelcast", 1, 1]]);
    expect(quizOf([F({})])).toEqual([]);
  });
  it("catch me up: the newest filings worth a look, one per company, five at most", () => {
    const s = storyOf([F({ id: 1, lv: "key", sym: "A" }), F({ id: 2, lv: "key", sym: "A" }), F({ id: 3, lv: "std", sym: "B" }), ...[4, 5, 6, 7, 8].map((id) => F({ id, lv: "key", sym: "S" + id }))]);
    expect(s.map((f) => f.id)).toEqual([1, 4, 5, 6, 7]);
  });
});
