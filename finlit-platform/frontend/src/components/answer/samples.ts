// Sample answer documents for the drawing (tests and e2e/answer_drawn.mjs only; the app never imports this file). Every company here is invented
// (Sindhu Bank, Rath Motors, Vega Motors, Megh Infosoft), as the full-chain bench's are, and every figure is made up for the drawing; the shape follows
// docs/finlit-ai/ANSWER-PRESENTATION.md section 4 until the answer-format session's real documents replace them.
import type { AnswerDoc } from "../../lib/answerDoc";

const SRC_BANK = { kind: "sources", items: [
  { n: 1, name: "Sindhu Bank, quarterly results (consolidated)", date: "18 Oct 2026", page: "2", link: "/stocks/SINDHU" },
  { n: 2, name: "Sindhu Bank, investor presentation", date: "18 Oct 2026", page: "11" },
  { n: 3, name: "FinLit Learn: Banks, how to read a bank's results", date: "17 Dec 2026", link: "/learn/sectors/financial-services/banks" },
] };

export const RESULTS: AnswerDoc = { v: 1, type: "results", blocks: [
  { kind: "verdict", text: "Sindhu Bank's Jul–Sep 2026 quarter was steady: net profit rose 10.0% on a year earlier, but bad loans edged up to 2.3% of loans, the one weak spot.", src: [1, 2] },
  { kind: "scope", company: "Sindhu Bank Ltd", period: "Jul–Sep 2026 (Q2 FY27)", basis: "consolidated", asOf: "18 Oct 2026" },
  { kind: "keyfigures", tiles: [
    { name: "Net profit", fig: { v: 770, unit: "inr_cr", period: "Q2 FY27", src: [1] }, change: { v: 10.0, unit: "pct", vs: "on a year earlier" }, good: "up", says: "Profit grew faster than income." },
    { name: "Total income", fig: { v: 5450, unit: "inr_cr", period: "Q2 FY27", src: [1] }, change: { v: 9.0, unit: "pct", vs: "on a year earlier" }, good: "up", says: "Loans and fees both grew." },
    { name: "Gross NPA", fig: { v: 2.3, unit: "pct", period: "30 Sep 2026", src: [2] }, change: { v: 0.2, unit: "pp", vs: "on a year earlier" }, good: "down", says: "Bad loans rose a little." },
  ] },
  { kind: "table", title: "The quarter against a year earlier", src: [1, 2], cols: [
    { head: "Measure", type: "text" },
    { head: "Q2 FY27", type: "money", unit: "inr_cr" },
    { head: "Q2 FY26", type: "money", unit: "inr_cr" },
    { head: "Change", type: "change", good: "up" },
    { head: "What it means", type: "text", priority: 2 },
  ], rows: [
    [{ t: "Total income" }, { v: 5450 }, { v: 5000 }, { v: 9.0 }, { t: "More lending and fees" }],
    [{ t: "Operating profit" }, { v: 1630 }, { v: 1500 }, { v: 8.7 }, { t: "Costs grew in step with income" }],
    [{ t: "Net profit" }, { v: 770 }, { v: 700 }, { v: 10.0 }, { t: "Lower provisions helped" }],
    [{ t: "EPS" }, { v: 7.7, unit: "inr" }, { v: 7.0, unit: "inr" }, { v: 10.0 }, { t: "Profit per share, same share count" }],
  ] },
  { kind: "twosides",
    left: { head: "What went well", items: [{ text: "Net profit rose 10.0%, faster than income.", src: [1] }, { text: "Operating profit rose 8.7% as costs stayed in step.", src: [1] }] },
    right: { head: "What did not", items: [{ text: "Gross NPA rose to 2.3% of loans from 2.1%.", src: [2] }, { text: "Income grew 2.8% on the quarter before, slower than the year's pace.", src: [1] }] } },
  { kind: "chart", title: "Net profit has risen in 7 of the last 8 quarters", type: "bar", unit: "inr_cr", src: [1],
    x: ["Q3 FY25", "Q4 FY25", "Q1 FY26", "Q2 FY26", "Q3 FY26", "Q4 FY26", "Q1 FY27", "Q2 FY27"],
    series: [{ name: "Net profit", values: [610, 640, 655, 700, 690, 720, 740, 770] }] },
  { kind: "howtoread", text: "For a bank, start with net profit, then check bad loans. Profit that grows while gross NPA rises can turn if more loans go bad. Watch the provisions line: it is where bad loans hit profit.", src: [3] },
  { kind: "watch", items: [
    { measure: "Gross NPA in the Oct–Dec 2026 results", when: "by 14 Feb 2027", why: "shows whether the rise in bad loans continues" },
    { measure: "Net interest margin after the 4 Dec 2026 rate rise", when: "by 14 Feb 2027" },
  ] },
  SRC_BANK,
  { kind: "followups", items: ["How is Sindhu Bank valued against its own history?", "How do Sindhu Bank's bad loans compare with other private banks?"] },
] } as AnswerDoc;

export const COMPARE: AnswerDoc = { v: 1, type: "comparison", blocks: [
  { kind: "verdict", text: "Rath Motors is the larger and profitable one; Vega Motors grew faster but made a loss in Jul–Sep 2026 and carries more debt.", src: [1, 2] },
  { kind: "scope", company: "Rath Motors Ltd and Vega Motors Ltd", period: "Jul–Sep 2026", basis: "consolidated", asOf: "31 Oct 2026" },
  { kind: "table", title: "Side by side", src: [1, 2], cols: [
    { head: "Measure", type: "text" },
    { head: "Rath Motors", type: "money", unit: "inr_cr" },
    { head: "Vega Motors", type: "money", unit: "inr_cr" },
    { head: "What it means", type: "text", priority: 2 },
  ], rows: [
    [{ t: "Revenue" }, { v: 38250 }, { v: 21480 }, { t: "Rath sells almost twice as much" }],
    [{ t: "Net profit" }, { v: 3120, loss: true }, { v: -412, loss: true }, { t: "Vega made a loss this quarter" }],
    [{ t: "Net debt" }, { v: -4100 }, { v: 9850 }, { t: "Rath holds more cash than debt" }],
  ] },
  { kind: "table", title: "Growth and margins", src: [1, 2], cols: [
    { head: "Measure", type: "text" },
    { head: "Rath Motors", type: "percent" },
    { head: "Vega Motors", type: "percent" },
  ], rows: [
    [{ t: "Revenue growth on a year earlier" }, { v: 6.4 }, { v: 18.2 }],
    [{ t: "Operating margin" }, { v: 11.8 }, { v: 3.1 }],
    [{ t: "Return on equity (FY26)" }, { v: 17.5 }, { v: -4.2 }],
  ] },
  { kind: "points", head: "What stands out", items: [
    { claim: "Vega's sales grew almost three times as fast as Rath's.", means: "It is winning buyers, but not yet at a profit.", src: [2] },
    { claim: "Rath's margin is nearly four times Vega's.", means: "Each sale leaves Rath far more profit.", src: [1, 2] },
  ] },
  { kind: "howtoread", text: "Compare carmakers on margin and debt as well as sales. Fast growth with thin margins needs money, which debt often supplies.", src: [3] },
  { kind: "sources", items: [
    { n: 1, name: "Rath Motors, quarterly results (consolidated)", date: "28 Oct 2026", page: "3" },
    { n: 2, name: "Vega Motors, quarterly results (consolidated)", date: "31 Oct 2026", page: "4" },
    { n: 3, name: "FinLit Learn: Automobiles", date: "20 Dec 2026", link: "/learn/sectors/automobile-and-auto-components/automobiles" },
  ] },
] } as AnswerDoc;

export const CONCEPT: AnswerDoc = { v: 1, type: "concept", blocks: [
  { kind: "verdict", text: "The P/E ratio tells you how many rupees investors pay for each rupee of a company's yearly profit; read it against the company's own history and its peers, never alone." },
  { kind: "definition", term: "P/E ratio", text: "The share price divided by the profit per share over the last year. A high P/E means investors expect profit to grow; a low one can mean doubt, or a bargain.",
    formula: "P/E = share price ÷ earnings per share (last 12 months)",
    example: { text: "A share at ₹200 with yearly profit of ₹10 a share has a P/E of 20: investors pay ₹20 for each ₹1 of profit.", madeUp: true } },
  { kind: "table", title: "How to use it for each kind of company", cols: [
    { head: "Kind of company", type: "text" }, { head: "Read P/E with", type: "text" },
  ], rows: [
    [{ t: "Bank" }, { t: "Price to book and bad loans: profit swings with provisions" }],
    [{ t: "IT services" }, { t: "Growth in dollar revenue and margins" }],
    [{ t: "Cyclical (steel, cement)" }, { t: "Where the cycle is: P/E looks lowest at the top" }],
  ] },
  { kind: "howtoread", text: "Compare a P/E with the same company's five-year range first. Then compare it with two or three companies that earn the same way.", src: [1] },
  { kind: "sources", items: [{ n: 1, name: "FinLit Glossary: P/E ratio", link: "/glossary#pe-ratio" }] },
  { kind: "followups", items: ["How is Megh Infosoft valued against its own history?", "What is price to book?"] },
] } as AnswerDoc;

export const TIMELINE: AnswerDoc = { v: 1, type: "lately", blocks: [
  { kind: "verdict", text: "Megh Infosoft won two large deals and cut its yearly growth guide in the last three months; its Jul–Sep 2026 profit still rose 7.5%.", src: [1, 2] },
  { kind: "scope", company: "Megh Infosoft Ltd", period: "Oct–Dec 2026", asOf: "26 Dec 2026" },
  { kind: "timeline", items: [
    { date: "14 Oct 2026", at: "2026-10-14", what: "Jul–Sep 2026 results: net profit up 7.5% on a year earlier.", why: "Growth held up despite a slower market.", src: [1] },
    { date: "2 Dec 2026", at: "2026-12-02", what: "Won a ₹2,100 Cr five-year deal with a European bank.", why: "Its largest deal of the year.", src: [2] },
    { date: "18 Nov 2026", at: "2026-11-18", what: "Cut its FY27 revenue growth guide to 4–5% from 5–7%.", why: "Clients are spending less on new projects.", src: [3] },
  ] },
  { kind: "table", title: "Last quarter", src: [1], cols: [
    { head: "Measure", type: "text" }, { head: "Q2 FY27", type: "money", unit: "inr_cr" }, { head: "Change", type: "change", good: "up" },
  ], rows: [
    [{ t: "Revenue" }, { v: 4290 }, { v: 7.3 }],
    [{ t: "Net profit" }, { v: 645 }, { v: 7.5 }],
  ] },
  { kind: "watch", items: [{ measure: "Deal wins and the growth guide in the Oct–Dec 2026 results", when: "mid-January 2027" }] },
  { kind: "sources", items: [
    { n: 1, name: "Megh Infosoft, quarterly results", date: "14 Oct 2026", page: "1" },
    { n: 2, name: "Megh Infosoft, stock exchange announcement", date: "2 Dec 2026" },
    { n: 3, name: "Megh Infosoft, analyst call transcript", date: "18 Nov 2026", page: "6" },
  ] },
] } as AnswerDoc;

export const SHOULD_BUY: AnswerDoc = { v: 1, type: "shouldbuy", blocks: [
  { kind: "verdict", text: "FinLit doesn't tell anyone to buy or sell. Here is how Megh Infosoft is valued today against its own past and its peers, and what to weigh." },
  { kind: "scope", company: "Megh Infosoft Ltd", period: "trailing 12 months", asOf: "26 Dec 2026" },
  { kind: "table", title: "Valuation today", src: [1, 2], cols: [
    { head: "Measure", type: "text" }, { head: "Today", type: "multiple" }, { head: "Own 5-year median", type: "multiple" }, { head: "Peers' median", type: "multiple" },
  ], rows: [
    [{ t: "P/E" }, { v: 24.6 }, { v: 27.1 }, { v: 26.0 }],
    [{ t: "Price to book" }, { v: 6.2 }, { v: 7.4 }, { v: 6.9 }],
  ] },
  { kind: "twosides",
    left: { head: "Strengths", items: [{ text: "No debt, and cash of ₹6,200 Cr.", src: [3] }, { text: "Profit grew in each of the last 8 quarters.", src: [3] }] },
    right: { head: "Risks", items: [{ text: "Growth guide cut to 4–5% for FY27.", src: [4] }, { text: "A third of revenue from one industry, banking.", src: [3] }] } },
  { kind: "watch", items: [{ measure: "Whether the FY27 growth guide is cut again", when: "mid-January 2027" }] },
  { kind: "sources", items: [
    { n: 1, name: "FinLit valuation history: Megh Infosoft", date: "26 Dec 2026", link: "/stocks/MEGH" },
    { n: 2, name: "FinLit peer set: IT services", date: "26 Dec 2026" },
    { n: 3, name: "Megh Infosoft, annual report 2025-26", date: "15 Jun 2026", page: "48" },
    { n: 4, name: "Megh Infosoft, analyst call transcript", date: "18 Nov 2026", page: "6" },
  ] },
] } as AnswerDoc;

export const SAMPLES: Record<string, AnswerDoc> = { results: RESULTS, compare: COMPARE, concept: CONCEPT, timeline: TIMELINE, shouldbuy: SHOULD_BUY };
