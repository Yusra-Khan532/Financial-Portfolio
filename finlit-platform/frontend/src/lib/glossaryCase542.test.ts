// Task #542 (item 34, lines 49 and 131): glossary term names are in sentence case ("Absolute return", not "Absolute Return"). The names live in
// backend/finlit/normalize/glossary_data.json (copied here by backend/scripts/sync_glossary.py and into the browser extension by extension/build.py).
// The rule: after the first word, a word starts with a capital only when it is a name, an abbreviation or one of the site's own labels.
import { describe, expect, it } from "vitest";
import data from "../content/glossary.json";

/** Names that keep their capitals wherever they appear in a term. */
const PROPER = new Set(["Nifty", "Sensex", "Midcap", "Smallcap", "Prism", "Pearson", "Spearman", "Theil", "Sen", "Graham", "Gordon", "Basel", "American", "European", "DuPont", "Jensen's"]);
/** Whole terms that are names: two FinLit products, an exchange, a protocol, the RBI committee and a Government of India scheme. */
const NAMED_TERMS = new Set(["FinLit Prism", "Mutual Fund Score", "MCX (Multi Commodity Exchange)", "MCP (Model Context Protocol)", "Monetary Policy Committee (MPC)", "Sovereign Gold Bond (SGB)"]);
/** Terms that list the site's own labels in brackets; each label keeps its capital ("Company size (Large, Mid, Small, Micro)"). */
const LABEL_LISTS = /\((?:[A-Z][^,()]*, )+[^()]*\)|\(and Bouncing back after a deep fall\)|\(Stage 1 to Stage 4\)/;

const terms: string[] = (data as { terms: { term: string }[] }).terms.map((t) => t.term);
/** The words after the first that start with a capital and are not abbreviations (two or more capitals, as ETF, SAFE, CapEx, QoQ) or names. */
const stray = (t: string) => t.replace(LABEL_LISTS, "").split(/[\s/(),]+/).slice(1).filter((w) => !/^[A-Z]-[A-Z]/.test(w)).flatMap((w) => w.split("-")).filter((w) => /^[A-Z][a-z']+$/.test(w) && !PROPER.has(w));

describe("task #542 item 34: glossary term names in sentence case", () => {
  it("no term outside the named exceptions has a capitalised ordinary word after its first word", () => {
    const bad = terms.filter((t) => !NAMED_TERMS.has(t) && stray(t).length > 0);
    expect(bad).toEqual([]);
  });
  it("the first word of a hyphenated term keeps sentence case too", () => {
    expect(terms.filter((t) => /^[A-Z][a-z]+-[A-Z][a-z]/.test(t))).toEqual([]);
  });
  it("the board's examples and a sample checked by eye", () => {
    for (const t of ["Absolute return", "Absolute valuation", "Accrual accounting", "Accounts payable (creditors)", "Anti-dilution protection", "Bid-ask spread", "Post-money SAFE",
      "Return on capital employed (ROCE)", "KYC (know your customer)", "Return on equity DuPont analysis", "Gordon growth model", "Government security (G-Sec)",
      "Growth CapEx", "Quarter-on-quarter (QoQ) growth", "Tier 1 capital", "Term loan A"]) expect(terms, t).toContain(t);
    for (const t of ["Absolute Return", "Absolute Valuation", "Accrual Accounting", "Return on Capital Employed (ROCE)"]) expect(terms).not.toContain(t);
  });
  it("names, labels and named terms keep their capitals", () => {
    for (const t of NAMED_TERMS) expect(terms, t).toContain(t);
    for (const t of ["BSE Sensex", "Nifty 50 and Sensex", "Correlation (Pearson and Spearman)", "Company size (Large, Mid, Small, Micro)", "Result verdict (Strong, Good, Weak, Poor)",
      "Leader label (Leader, In line, Laggard)", "Robust (Theil-Sen) slope", "Coverage (Prism)"]) expect(terms, t).toContain(t);
  });
  it("no two terms became the same name", () => {
    expect(new Set(terms.map((t) => t.toLowerCase())).size).toBe(terms.length);
  });
});
