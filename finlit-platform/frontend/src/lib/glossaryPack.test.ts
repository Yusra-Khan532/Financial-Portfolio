// The Glossary's figures and words (board 02) come out of the glossary data, and board 03's change list is in it: 7 new terms, 35 renamed or
// rewritten (5 renamed, 2 rewritten, 28 with the scoring rules taken off), and no weights, cut-offs or points left in the entries it names.
import { describe, expect, it } from "vitest";
import { LETTERS, TERMS, TOPICS } from "./glossary";
import { DESC, SEARCH_HINT, badge, countLine, counts, firstLetter, letterCounts, pick, tabs, tiles } from "./glossaryPack";

const C = counts(TERMS, TOPICS);
const T = (name: string) => TERMS.find((t) => t.term === name)!;

describe("the pack's figures", () => {
  it("task #381: 1,296 terms, 20 topics, 855 new and 58 updated (the team's 1,000-term glossary added 812 and updated 20; task #843 added 12 the question bank asks for; FinLit AI added 2 and 20, 22 Dec 2026, and Target price, 23 Dec 2026; 11 for beginners' pairs, 26 Dec 2026; 11 names and acronyms, less one merged Loan-to-value entry, 27 Dec 2026), 35 FinLit words", () => {
    expect(C).toEqual({ terms: 1296, topics: 20, added: 855, updated: 58, finlit: 35 });
    expect(tiles(C)).toEqual([{ k: "Terms", v: 1296, s: "from A to Z" }, { k: "Topics", v: 20, s: "pick one on the left" }, { k: "New this update", v: 855, s: "including the team's 1,000-term glossary" }, { k: "Rewritten this update", v: 58, s: "renamed or rewritten" }]);
    expect(tabs(C).map((t) => [t.title, t.sub])).toEqual([["Browse A to Z", "All 1,296 terms, by letter or topic"], ["FinLit words", "35 terms behind the scores and labels"], ["New and updated", "913 terms added or changed"]]);
    expect(DESC(1296)).toBe("1,296 investing terms in plain words: what each means, why it matters, how to use it, and its formula.");   // one line (founder, 22 Nov 2026)
    expect(SEARCH_HINT(1275)).toBe('Search 1,275 terms, for example "P/E", "Below trend" or "Company size"');
  });
  it("letter A holds 68 terms (21 as drawn, plus the 1,000-term glossary of task #381, plus Alpha and Annual maintenance contract of 27 Dec 2026), ATR among them marked Updated; the topic counts follow the data", () => {
    const n = letterCounts(TERMS, LETTERS, {});
    expect(n.A).toBe(68);                                              // task #381: the 1,000-term glossary added 45 terms under A
    expect({ "0–9": n["0–9"], B: n.B, C: n.C, D: n.D, S: n.S, Z: n.Z }).toEqual({ "0–9": 3, B: 71, C: 145, D: 93, S: 122, Z: 3 });   // task #843: 50/30/20 budgeting rule, Backwardation, Contango; 22 Dec 2026: 2 and 20; 27 Dec 2026: Cup and handle, CA, CFO, CV
    expect(countLine(pick(TERMS, { letter: "A" }).length)).toBe("68 terms · Select a term to open it");
    expect(pick(TERMS, { letter: "A" })[0].term).toBe("Absolute and annualised return");
    expect(badge(T("Average true range (ATR)"))).toBe("Updated");
    const topic = (x: string) => TERMS.filter((t) => t.topic === x).length;
    expect([topic("Banks and lenders"), topic("Mutual funds, ETFs, bonds and derivatives"), topic("FinLit words"), topic("Valuation")]).toEqual([88, 107, 35, 74]);   // task #843: REIT, InvIT, contango and backwardation joined funds and derivatives; 27 Dec 2026: the two Loan-to-value entries merged (banks), Alpha and Portfolio turnover ratio (funds); SGB taken out again the same day
    expect(firstLetter({ "0–9": 0, A: 3 }, ["0–9", "A"])).toBe("A");
  });
});

describe("board 03: the change list is applied", () => {
  it("the seven new terms and the five renamed ones are there, and the old names are gone", () => {
    for (const n of ["Stock stages (Accumulation, Advancing, Distribution, Declining)", "Stocks rising (industry breadth)", "Last bounce", "Result verdict (Strong, Good, Weak, Poor)", "Moves like (independent bets)", "Moves with the rest", "Portfolio score and diversification score"]) expect(T(n)?.change, n).toBe("new");
    for (const n of ["Company size (Large, Mid, Small, Micro)", "Industry states (Below trend, Bouncing back, Rising together, Losing steam, No clear signal)", "Bouncing back (and Bouncing back after a deep fall)", "Capitulation (deep fall)", "Standout (strong and early)"]) expect(T(n)?.change, n).toBe("updated");
    for (const old of ["Company size bands (mega cap to nano cap)", "Sector signal states (Washout, Thrust, Confirmed, Fading)", "Breadth thrust (C and CAP)", "Capitulation and higher-low share", "Leader flag"]) expect(TERMS.some((t) => t.term === old), old).toBe(false);
  });
  it("the three before-and-after examples read as the pack's After", () => {
    const size = T("Company size (Large, Mid, Small, Micro)"), prism = T("FinLit Prism"), lead = T("Leader label (Leader, In line, Laggard)");
    expect(size.meaning).toBe("FinLit sorts every listed company into four sizes by its market value: Large above ₹75,000 crore, Mid from ₹25,000 crore to ₹75,000 crore, Small from ₹10,000 crore to ₹25,000 crore, and Micro below ₹10,000 crore.");
    expect(size.finlit).toBe("The same four sizes are used on every FinLit page: the screener, Markets pages, portfolios, watchlists and company reports. Until 20 Nov 2026 there were three; what was Small then (below ₹10,000 crore) is now Micro. FinLit does not use mega or nano labels.");
    expect(prism.meaning).toBe("FinLit's advanced financial-health rating of a listed company, part of the Gold plan. It scores four parts from the company's filings and prices (Growth & Profitability, Valuation, Quality and Risk) and combines them into a score out of 100 with a label: Strong, Healthy, Average, Weak or Poor.");
    expect(prism.formula).toBe("");
    expect(prism.finlit).toBe("Each part is weighed by industry group, with rules for losses and weak businesses; the weights stay inside the model. Every Prism report can be saved as a PDF.");
    expect(lead.how).toBe("The label describes the past, not what comes next. Leaders can fall as hard as everyone else in a market-wide sell-off.");
    expect(lead.finlit).toBe("FinLit compares the share's return with its closest peers and with their sector index. \"Gaining\" or \"weakening\" shows the recent direction. Labels refresh weekly after Friday's close.");
  });
  it("no FinLit word shows a weight, a cut-off, a points rule or a top or bottom share", () => {
    const rule = /\b0\.\d{2}\s*×|\(\s*\d+\s*(and above|to \d+)|top \d+%|bottom \d+%|capped at|\+\d+ points?|earns more points|stops at Healthy/i;
    const hits = TERMS.filter((t) => t.topic === "FinLit words" || t.change).filter((t) => rule.test([t.meaning, t.how, t.formula, t.finlit].join(" "))).map((t) => t.term);
    expect(hits).toEqual([]);
  });
});
