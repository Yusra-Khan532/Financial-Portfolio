// ANSWER-PRESENTATION.md: the page checks the answer document again and draws nothing invalid; every figure is formatted the one way.
import { describe, expect, it } from "vitest";
import { SAMPLES } from "../components/answer/samples";
import { checkDoc, clean, docText, fmt, safeLink, tone, type AnswerDoc } from "./answerDoc";

const V = { kind: "verdict", text: "Profit rose 10.0% on a year earlier." };
const SRC = { kind: "sources", items: [{ n: 1, name: "Quarterly results", date: "18 Oct 2026", page: "2" }] };
const SCOPE = { kind: "scope", company: "Sindhu Bank Ltd", period: "Q2 FY27" };
const doc = (...blocks: unknown[]) => ({ v: 1, type: "results", blocks });

describe("the samples pass the contract whole", () => {
  for (const [name, d] of Object.entries(SAMPLES)) it(name, () => {
    const c = checkDoc(d);
    expect(c.dropped).toEqual([]);
    expect(c.doc!.blocks.length).toBe(d.blocks.length);
  });
});

describe("a document is drawn only with its verdict first", () => {
  it("refuses another version, no blocks, or a verdict not first", () => {
    expect(checkDoc({ v: 2, blocks: [V] }).doc).toBeNull();
    expect(checkDoc(null).doc).toBeNull();
    expect(checkDoc(doc({ kind: "howtoread", text: "One. Two." }, V)).doc).toBeNull();
  });
  it("refuses a verdict over 45 words, and then the document", () => {
    const long = { kind: "verdict", text: Array(46).fill("word").join(" ") };
    expect(checkDoc(doc(long)).doc).toBeNull();
  });
  it("refuses figures without a scope line; a table of words needs none", () => {
    const tbl = { kind: "table", src: [1], cols: [{ head: "Measure", type: "text" }, { head: "Q2", type: "money" }], rows: [[{ t: "A" }, { v: 1 }], [{ t: "B" }, { v: 2 }]] };
    expect(checkDoc(doc(V, tbl, SRC)).doc).toBeNull();
    expect(checkDoc(doc(V, SCOPE, tbl, SRC)).doc).not.toBeNull();
    const words = { kind: "table", cols: [{ head: "Kind", type: "text" }, { head: "Read with", type: "text" }], rows: [[{ t: "Bank" }, { t: "book" }], [{ t: "IT" }, { t: "growth" }]] };
    expect(checkDoc(doc(V, words)).doc!.blocks.map((b) => b.kind)).toEqual(["verdict", "table"]);
  });
  it("drops a block that is not in the list, and says why", () => {
    const c = checkDoc(doc(V, { kind: "banner", text: "x" }));
    expect(c.doc!.blocks.map((b) => b.kind)).toEqual(["verdict"]);
    expect(c.dropped[0]).toMatch(/banner: not a block of the list/);
  });
});

describe("each block keeps its limits", () => {
  const ok = (b: unknown) => checkDoc(doc(V, SCOPE, b, SRC)).doc!.blocks.find((x) => x.kind === (b as { kind: string }).kind);
  it("a tile needs its period and a source the list holds", () => {
    const t = (src: number[], period = "Q2 FY27") => ({ name: "Net profit", fig: { v: 770, unit: "inr_cr", period, src } });
    expect(ok({ kind: "keyfigures", tiles: [t([1]), t([1])] })).toBeTruthy();
    expect(ok({ kind: "keyfigures", tiles: [t([1]), t([1], "")] })).toBeUndefined();     // one tile left: fewer than 2
    expect(ok({ kind: "keyfigures", tiles: [t([1]), t([9])] })).toBeUndefined();         // source 9 is not in the list
  });
  it("a table: 2 to 10 rows, at most 5 columns, rows as wide as the columns, figures with a source", () => {
    const cols = [{ head: "M", type: "text" }, { head: "Q2", type: "money" }];
    const rows = (n: number) => Array.from({ length: n }, (_, i) => [{ t: `R${i}` }, { v: i }]);
    expect(ok({ kind: "table", src: [1], cols, rows: rows(2) })).toBeTruthy();
    expect(ok({ kind: "table", src: [1], cols, rows: rows(1) })).toBeUndefined();
    expect(ok({ kind: "table", src: [1], cols, rows: rows(11) })).toBeUndefined();
    expect(ok({ kind: "table", src: [1], cols: Array(6).fill(cols[1]), rows: [] })).toBeUndefined();
    expect(ok({ kind: "table", src: [1], cols, rows: [[{ t: "A" }], [{ t: "B" }, { v: 1 }]] })).toBeUndefined();
    expect(ok({ kind: "table", cols, rows: rows(2) })).toBeUndefined();                  // a figure with no source
  });
  it("a chart: 3 points or more, at most 3 series, a title and a source", () => {
    const c = (x: string[]) => ({ kind: "chart", title: "Profit rose", type: "bar", unit: "inr_cr", src: [1], x, series: [{ name: "Net profit", values: x.map((_, i) => i + 1) }] });
    expect(ok(c(["Q1", "Q2", "Q3"]))).toBeTruthy();
    expect(ok(c(["Q1", "Q2"]))).toBeUndefined();
  });
  it("points: never a point that is only a figure", () => {
    const p = ok({ kind: "points", head: "What stands out", items: [{ claim: "₹1,630 Cr" }, { claim: "Margins rose." }, { claim: "Costs fell." }] });
    expect(p && p.kind === "points" && p.items.map((i) => i.claim)).toEqual(["Margins rose.", "Costs fell."]);
  });
  it("two sides: both filled, or the empty one says why", () => {
    const side = (n: number, empty?: string) => ({ head: "H", items: Array.from({ length: n }, (_, i) => ({ text: `p${i}` })), empty });
    expect(ok({ kind: "twosides", left: side(2), right: side(2) })).toBeTruthy();
    expect(ok({ kind: "twosides", left: side(2), right: side(0) })).toBeUndefined();
    expect(ok({ kind: "twosides", left: side(2), right: side(0, "Nothing went badly in the figures FinLit holds.") })).toBeTruthy();
  });
  it("a definition: at most 120 words; its example only when marked made up", () => {
    const d = ok({ kind: "definition", term: "P/E", text: "Price over earnings.", example: { text: "₹200 over ₹10 is 20.", madeUp: false } });
    expect(d && d.kind === "definition" && d.example).toBeUndefined();
    expect(ok({ kind: "definition", term: "P/E", text: Array(121).fill("w").join(" ") })).toBeUndefined();
  });
  it("a timeline: newest first", () => {
    const t = ok({ kind: "timeline", items: [{ date: "14 Oct 2026", at: "2026-10-14", what: "a" }, { date: "2 Dec 2026", at: "2026-12-02", what: "b" }] });
    expect(t && t.kind === "timeline" && t.items.map((i) => i.what)).toEqual(["b", "a"]);
  });
  it("watch: never a price level", () => {
    const w = ok({ kind: "watch", items: [{ measure: "Whether the price holds ₹300" }, { measure: "Gross NPA in the next results" }] });
    expect(w && w.kind === "watch" && w.items.map((i) => i.measure)).toEqual(["Gross NPA in the next results"]);
  });
  it("how to read: 2 to 4 sentences", () => {
    expect(ok({ kind: "howtoread", text: "Just one." })).toBeUndefined();
    expect(ok({ kind: "howtoread", text: "One. Two." })).toBeTruthy();
  });
});

describe("text and links", () => {
  it("no web address in the text, and a figure keeps its unit on its line", () => {
    expect(clean("See finlitventures.com/stocks/TCS for more.")).toBe("See for more.");
    expect(clean("Read https://example.com/a now")).toBe("Read now");
    expect(clean("rose to ₹5,450 Cr")).toBe("rose to ₹5,450\u00a0Cr");
  });
  it("a line too long for its place is refused, never cut with an ellipsis", () => {
    expect(clean("x".repeat(50), 40)).toBe("");
  });
  it("a link FinLit may open: its own page, or https", () => {
    expect(safeLink("/stocks/TCS")).toBe("/stocks/TCS");
    expect(safeLink("https://example.com/f.pdf")).toBe("https://example.com/f.pdf");
    expect(safeLink("javascript:alert(1)")).toBeUndefined();
    expect(safeLink("//evil.example")).toBeUndefined();
    expect(safeLink("http://example.com")).toBeUndefined();
  });
});

describe("figures, the one way", () => {
  it("Indian grouping, ₹ crore, one decimal for percentages, multiples, pp", () => {
    expect(fmt(123456, "inr_cr")).toBe("₹1,23,456\u00a0Cr");
    expect(fmt(9.04, "pct")).toBe("9.0%");
    expect(fmt(24.63, "x")).toBe("24.6×");
    expect(fmt(0.2, "pp", 1, { signed: true })).toBe("+0.2\u00a0pp");
    expect(fmt(-26.4, "pct", 1, { signed: true })).toBe("−26.4%");
    expect(fmt(7, "inr")).toBe("₹7.00");
  });
  it("a loss says loss; a negative that is not a profit keeps its sign", () => {
    expect(fmt(-412, "inr_cr", 0, { loss: true })).toBe("₹412\u00a0Cr\u00a0loss");
    expect(fmt(-4100, "inr_cr", 0)).toBe("−₹4,100\u00a0Cr");
    expect(fmt(null, "inr_cr")).toBe("not held");
  });
  it("the same decimals down a column, per unit", () => {
    const d = checkDoc(SAMPLES.results).doc!;
    const t = docText(d);
    expect(t).toContain("Total income | ₹5,450\u00a0Cr | ₹5,000\u00a0Cr | +9.0%");
    expect(t).toContain("EPS | ₹7.70 | ₹7.00 | +10.0%");
  });
  it("up is painted good only where up is good: never for costs or bad loans, never for 'none'", () => {
    expect(tone(10, "up")).toBe("good");
    expect(tone(0.2, "down")).toBe("bad");
    expect(tone(-3, "down")).toBe("good");
    expect(tone(5, "none")).toBe("");
    expect(tone(5, undefined)).toBe("");
  });
});

describe("the document as text", () => {
  it("keeps every block's words in order, for copy and history", () => {
    const t = docText(checkDoc(SAMPLES.compare).doc as AnswerDoc);
    expect(t.indexOf("Rath Motors is the larger")).toBe(0);
    expect(t).toContain("Net profit | ₹3,120\u00a0Cr | ₹412\u00a0Cr\u00a0loss");
    expect(t).toContain("Sources\n1. Rath Motors, quarterly results (consolidated), 28 Oct 2026, p.3");
  });
});
