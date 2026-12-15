// @vitest-environment jsdom
// Task #737 (Chinmay Jain, 14 Dec 2026): "give some sumary about the news dont use ai for it keep a fix tempolate and explain that specific". The marked
// picture: the empty space in the reader below the tone card. The reader now shows "In brief", written by summary.ts from a fixed template per
// announcement type and the filing's own fields only.
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { cleanup, render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router";
import { afterEach, describe, expect, it } from "vitest";
import type { FeedTopic } from "../lib/feed";
import { FAQ } from "./content";
import { ANNOUNCEMENT_TYPES, typeLabel, type NsItem } from "./model";
import { Reader } from "./Reader";
import { TEMPLATES, amountOf, filedOn, filingSummary, quoteOf, type SummaryInput } from "./summary";

afterEach(cleanup);
const TODAY = "2026-12-15";
const SRC = readFileSync(join(process.cwd(), "src", "newsSentiments", "summary.ts"), "utf8");
const ADVICE = /\b(buy|sell|hold|accumulate|avoid|target|best|multibagger|top pick|should|recommend)\b/i;

const base = (o: Partial<SummaryInput> & { topic: FeedTopic }): SummaryInput => ({ company: "Acme", symbol: "ACME", date: "2026-12-12", headline: "General updates",
  type: typeLabel(o.topic), subtype: "", score: 0, tone: "neu", routine: false, pdfUrl: "https://nsearchives.nseindia.com/a.pdf", ...o });

// one filing per announcement type, as the live feed carries them (15 Dec 2026), and the summary each must give, word for word
const CASES: [FeedTopic, Partial<SummaryInput>, string][] = [
  ["results", { company: "Archidply Decor", symbol: "ADL", headline: "The Exchange has sought clarification from Archidply Decor Limited for the quarter ended 30-Sep-2026", subtype: "Clarification - Financial Results", score: 0, tone: "neu", date: "2026-12-14" },
    "Archidply Decor (ADL) filed a results announcement on 14 Dec: “The Exchange has sought clarification from Archidply Decor Limited for the quarter ended 30-Sep-2026”. The exchange files it under “Clarification - Financial Results”; FinLit lists it under Results. Results filings carry a company's financial results for a period, or the exchange's questions on them and the company's replies. This one's wording reads Neutral (0.00 on −1 to +1), which describes the words, not the share. The filing itself is the exchange's PDF, linked below."],
  ["orders", { company: "Jupiter Wagons", symbol: "JWL", headline: "It secures an order worth INR 128 crore", subtype: "Bagging/Receiving of orders/contracts", score: 0.62, tone: "pos" },
    "Jupiter Wagons (JWL) filed an order announcement on 12 Dec: “It secures an order worth INR 128 crore”. The exchange files it under “Bagging/Receiving of orders/contracts”; FinLit lists it under Orders & contracts. Order filings tell shareholders about contracts and work orders the company has received. The headline names an amount of INR 128 crore, as written in the filing. This one's wording reads Neutral–positive (+0.62 on −1 to +1), which describes the words, not the share. The filing itself is the exchange's PDF, linked below."],
  ["people", { company: "Fusion CX", symbol: "FUSIONCX", headline: "Cessation of Mr A as Director", subtype: "Cessation", score: -0.3, tone: "neg" },
    "Fusion CX (FUSIONCX) filed a management and board change on 12 Dec: “Cessation of Mr A as Director”. The exchange files it under “Cessation”; FinLit lists it under Management & board. Management and board filings report appointments, resignations and changes among directors, key managers and auditors. This one's wording reads Neutral–negative (−0.30 on −1 to +1), which describes the words, not the share. The filing itself is the exchange's PDF, linked below."],
  ["deals", { company: "Adani Power", symbol: "ADANIPOWER", headline: "Incorporation of a subsidiary", subtype: "General Updates", score: 0.1, tone: "neu" },
    "Adani Power (ADANIPOWER) filed a deal or tie-up announcement on 12 Dec: “Incorporation of a subsidiary”. The exchange files it under “General Updates”; FinLit lists it under Deals & tie-ups. Deal filings report acquisitions, mergers, new subsidiaries, joint ventures and partnerships. This one's wording reads Neutral (+0.10 on −1 to +1), which describes the words, not the share. The filing itself is the exchange's PDF, linked below."],
  ["capital", { company: "Medplus", symbol: "MEDPLUS", headline: "Closure of Buy Back with effect from December 14, 2026", subtype: "Closure of Buy Back", score: null, tone: "none", date: TODAY },
    "Medplus (MEDPLUS) filed a shares and fund-raising announcement today, 15 Dec: “Closure of Buy Back with effect from December 14, 2026”. The exchange files it under “Closure of Buy Back”; FinLit lists it under Shares & fund raising. Shares and fund-raising filings report allotments, buybacks, dividends and record dates, and issues of shares or debt. This one has no tone score (Not read): the tone card above says why. The filing itself is the exchange's PDF, linked below."],
  ["rating", { company: "KCP", symbol: "KCP", headline: "Credit Rating", subtype: "Credit Rating", score: null, tone: "none" },
    "KCP filed a credit-rating announcement on 12 Dec: “Credit Rating”. Its headline is the exchange's category itself, with no subject line of its own; FinLit lists it under Credit rating. Credit-rating filings report what a rating agency assigned, reaffirmed, upgraded, downgraded or withdrew on the company's loans or debt. This one has no tone score (Not read): the tone card above says why. The filing itself is the exchange's PDF, linked below."],
  ["legal", { company: "Ajax Engineering", symbol: "AJAXENGG", headline: "Significant increase in volume has been observed", subtype: "Spurt in Volume", score: 0, tone: "neu" },
    "Ajax Engineering (AJAXENGG) filed a regulatory or legal matter on 12 Dec: “Significant increase in volume has been observed”. The exchange files it under “Spurt in Volume”; FinLit lists it under Regulatory & legal. Regulatory and legal filings report orders, penalties and cases from regulators, tax authorities or courts, and the exchange's questions on price or volume moves. This one's wording reads Neutral (0.00 on −1 to +1), which describes the words, not the share. The filing itself is the exchange's PDF, linked below."],
  ["meetings", { company: "Yatra Online", symbol: "YATRA", headline: "Outcome of board meeting", subtype: "Outcome of Board Meeting", score: 0, tone: "neu" },
    "Yatra Online (YATRA) filed a meeting or vote notice on 12 Dec: “Outcome of board meeting”. Its headline is the exchange's category itself, with no subject line of its own; FinLit lists it under Meetings & votes. Meetings and votes filings give notice of board and shareholder meetings, their outcomes, postal ballots and e-voting. This one's wording reads Neutral (0.00 on −1 to +1), which describes the words, not the share. The filing itself is the exchange's PDF, linked below."],
  ["business", { company: "Indian Oil Corporation", symbol: "IOC", headline: "A press release dated December 14, 2026, titled \"IndianOil and Akasa\"", subtype: "Press Release", score: 1, tone: "pos" },
    "Indian Oil Corporation (IOC) filed a business update on 12 Dec: “A press release dated December 14, 2026, titled \"IndianOil and Akasa\"”. The exchange files it under “Press Release”; FinLit lists it under Business updates. Business updates report press releases, launches, the start of production and other news about operations. This one's wording reads Neutral–positive (+1.00 on −1 to +1), which describes the words, not the share. The filing itself is the exchange's PDF, linked below."],
  ["compliance", { company: "Quadrant Future Tek", symbol: "QUADFUTURE", headline: "Disclosures under Regulation 10(6)", subtype: "Disclosure under SEBI Takeover Regulations", score: 0, tone: "neu" },
    "Quadrant Future Tek (QUADFUTURE) filed a compliance disclosure on 12 Dec: “Disclosures under Regulation 10(6)”. The exchange files it under “Disclosure under SEBI Takeover Regulations”; FinLit lists it under Compliance filings. Compliance filings are disclosures the rules require at set times or events, such as shareholding, insider-trading and takeover disclosures, pledges and certificates. This one's wording reads Neutral (0.00 on −1 to +1), which describes the words, not the share. The filing itself is the exchange's PDF, linked below."],
  ["other", { company: "Mankind Pharma", symbol: "MANKIND", headline: "General updates", subtype: "General Updates", score: null, tone: "none", pdfUrl: null },
    "Mankind Pharma (MANKIND) filed an update on 12 Dec: “General updates”. Its headline is the exchange's category itself, with no subject line of its own; FinLit lists it under Other updates. Other updates are filed under general headings such as General Updates; the headline itself says what each one is about. This one has no tone score (Not read): the tone card above says why. The exchange gave no document link for this filing, so only its headline is shown."],
  ["documents", { company: "Salzer Electronics", symbol: "SALZERELEC", headline: "Schedule of meet", subtype: "Analysts/Institutional Investor Meet/Con. Call Updates", score: null, tone: "none", routine: true },
    "Salzer Electronics (SALZERELEC) filed investor material on 12 Dec: “Schedule of meet”. The exchange files it under “Analysts/Institutional Investor Meet/Con. Call Updates”; FinLit lists it under Investor meets, presentations & reports. These filings share material for investors: meeting schedules, presentations, call recordings and transcripts, and reports. This one has no tone score (Routine): the tone card above says why. The filing itself is the exchange's PDF, linked below."],
];

describe("task #737: the filing summary from a fixed template", () => {
  it("one template per announcement type, all in summary.ts", () => {
    expect(Object.keys(TEMPLATES).sort()).toEqual(ANNOUNCEMENT_TYPES.map((t) => t.key).sort());
    expect(Object.keys(TEMPLATES)).toHaveLength(12);
  });

  it.each(CASES)("%s: what was filed, where the exchange files it, what such a filing is, its tone and its document", (topic, o, want) => {
    const s = filingSummary(base({ topic, ...o }), TODAY).join(" ");
    expect(s).toBe(want);
    expect(s.replace(/“[^”]*”/g, "")).not.toMatch(ADVICE);          // the template's own words (the filing's headline and category are quoted as filed)
  });

  it("market news with no listed company is published by its source, not filed", () => {
    expect(filingSummary(base({ topic: "other", company: "Economic Times", symbol: "", subtype: "" }), TODAY)[0]).toBe("Economic Times published an update on 12 Dec: “General updates”.");
  });

  it("every blank says why: no category, no document, no company name, no score", () => {
    const s = filingSummary(base({ topic: "other", company: "", symbol: "", subtype: "", pdfUrl: null, score: null, tone: "none" }), TODAY);
    expect(s[0]).toBe("The source published an update on 12 Dec: “General updates”.");
    expect(s[1]).toBe("The exchange gave it no category of its own, so FinLit lists it under Other updates.");
    expect(s).toContain("This one has no tone score (Not read): the tone card above says why.");
    expect(s.at(-1)).toBe("The exchange gave no document link for this filing, so only its headline is shown.");
  });

  it("a headline that is only the exchange's category says so, instead of quoting it twice", () => {
    const s = filingSummary(base({ topic: "orders", company: "Railtel Corporation Of India", symbol: "RAILTEL", headline: "Bagging/Receiving of orders/contracts",
      subtype: "Bagging/Receiving of orders/contracts", score: 0.57, tone: "pos", date: "2026-12-11" }), TODAY);
    expect(s.slice(0, 2)).toEqual(["Railtel Corporation Of India (RAILTEL) filed an order announcement on 11 Dec: “Bagging/Receiving of orders/contracts”.",
      "Its headline is the exchange's category itself, with no subject line of its own; FinLit lists it under Orders & contracts."]);
  });

  it("only facts in the data: an amount is quoted as the headline writes it, never converted; none is made up", () => {
    expect(amountOf("Order worth Rs. 1,250 Cr from NHAI")).toBe("Rs. 1,250 Cr");
    expect(amountOf("Receipt of work order of ₹45.6 lakh")).toBe("₹45.6 lakh");
    expect(amountOf("Contract of USD 12 million")).toBe("USD 12 million");
    expect(amountOf("Outcome of board meeting held on 12 December 2026")).toBeNull();
    expect(filingSummary(base({ topic: "meetings", headline: "Outcome of board meeting held on 12 December 2026" }), TODAY).join(" ")).not.toMatch(/amount/);
  });

  it("the quote is one line, without its own quotes, cut at a word past 110 characters", () => {
    expect(quoteOf("  \"Schedule of meet.\"  ")).toBe("Schedule of meet");
    const long = quoteOf("The Exchange has sought clarification from Micropro Software Solutions Limited for the quarter ended 30-Sep-2026 with respect to Regulation 33");
    expect(long.length).toBeLessThanOrEqual(111);
    expect(long.endsWith("…")).toBe(true);
    expect(long).toBe("The Exchange has sought clarification from Micropro Software Solutions Limited for the quarter ended…");
  });

  it("the date filed: today, this year, another year", () => {
    expect([filedOn(TODAY, TODAY), filedOn("2026-12-12", TODAY), filedOn("2025-03-02", TODAY)]).toEqual(["today, 15 Dec", "on 12 Dec", "on 2 Mar 2025"]);
  });

  it("no AI: the file imports no model, no network, no FinLit AI; each template describes and never advises", () => {
    const imports = [...SRC.matchAll(/^import .* from "([^"]+)";$/gm)].map((m) => m[1]).sort();
    expect(imports).toEqual(["../lib/feed", "./model", "./tone"]);
    expect(SRC.replace(/^\s*\/\/.*$/gm, "")).not.toMatch(/fetch\(|apiGet|useQuery|\/api\/|anthropic|claude|openai|\bask\b/i);
    for (const t of Object.values(TEMPLATES)) expect(t.what + " " + t.noun).not.toMatch(ADVICE);
  });

  it("the page's questions say how In brief is written", () => {
    const f = FAQ.find((x) => x.q === "How is “In brief” written?");
    expect(f?.a).toMatch(/^From a fixed template, not by AI: one template for each announcement type/);
  });

  it("the reader shows In brief below the tone card, labelled as a fixed template", () => {
    const item: NsItem = { id: "1", date: "2026-12-12", symbol: "SALZERELEC", company: "Salzer Electronics", headline: "Schedule of meet", score: null, routine: true,
      type: "Investor meets, presentations & reports", topic: "documents", subtype: "Analysts/Institutional Investor Meet/Con. Call Updates", pdfUrl: "https://nsearchives.nseindia.com/a.pdf", tone: "none" };
    const noop = () => undefined;
    const { container } = render(<MemoryRouter><Reader item={item} related={[]} position="1 of 1 loaded" onPrev={noop} onNext={noop} canPrev={false} canNext={false}
      digest={{ playing: false, progress: 0, toggle: noop, stop: noop, restart: noop }} watched={false} onToggleWatch={noop} onOnlySymbol={noop} onlySymbol="" onSelect={noop} today={TODAY} /></MemoryRouter>);
    const brief = screen.getByTestId("ns-brief");
    expect(brief.textContent).toMatch(/^In briefFixed template, not AISalzer Electronics \(SALZERELEC\) filed investor material on 12 Dec: “Schedule of meet”\./);
    expect(screen.getByRole("region", { name: "In brief" })).toBe(brief);
    const order = [...container.querySelectorAll(".ns-gauge, .ns-brief")].map((e) => e.className);
    expect(order).toEqual(["ns-gauge", "ns-brief"]);                                   // right below the tone card, where the picture marks
  });
});
