// ANSWER-PRESENTATION.md and docs/finlit-ai/answer-doc/schema.json: the page checks the answer document again and draws nothing invalid; it never
// formats a cell (the server's display is final), and only a chart's own value is written here.
import { describe, expect, it } from "vitest";
import HDFC from "./__fixtures__/answerDocs/results-hdfcbank.json";
import IDEA from "./__fixtures__/answerDocs/results-idea.json";
import BANK from "./__fixtures__/answerDocs/results-made-up-bank-with-ratios.json";
import ITC from "./__fixtures__/answerDocs/results-itc.json";
import TMPV from "./__fixtures__/answerDocs/results-tmpv.json";
import MARUTI from "./__fixtures__/answerDocs/results-maruti.json";
import CMP2 from "./__fixtures__/answerDocs/comparison-maruti-tmpv.json";
import CMP3 from "./__fixtures__/answerDocs/comparison-reliance-itc-idea.json";
import CMPB from "./__fixtures__/answerDocs/comparison-hdfcbank-bajfinance.json";
import { bestOf, chartValue, checkDoc, priceLevel, dateText, docText, lineOf, lineText, phoneColumns, safeLink, tidy, toneOf, type Bridge, type Cell, type Table } from "./answerDoc";

const REAL = { HDFC, IDEA, BANK, ITC, TMPV, MARUTI, CMP2, CMP3, CMPB };
const clone = <T,>(x: T): T => JSON.parse(JSON.stringify(x));
const SRC = { kind: "sources", items: [{ id: "s1", name: "Quarterly results", link: "/stocks/X" }, { id: "s2", name: "FinLit Glossary: P/E", link: "/glossary/pe" }] };
const CELLS = { "np.now": { value: 770, unit: "inr_cr", period: "Sep 2026", basis: "consolidated", source: "s1", display: "₹770 crore" },
  "np.by": { value: 10, unit: "pct", period: "Sep 2026", basis: "consolidated", source: "s1", display: "10.0%" } };
const V = { kind: "verdict", text: "Net profit rose {np.by} to {np.now}." };
const doc = (...blocks: unknown[]) => ({ v: 1, type: "results", subject: { kind: "company", id: "X" }, cells: CELLS, blocks: [...blocks, SRC] });

describe("the filled examples pass the contract whole", () => {
  for (const [name, d] of Object.entries(REAL)) it(name, () => {
    const c = checkDoc(d);
    expect(c.dropped).toEqual([]);
    expect(c.doc!.blocks.map((b) => b.kind)).toEqual((d.blocks as { kind: string }[]).map((b) => b.kind));
  });
});

describe("a document is drawn only with its verdict first", () => {
  it("refuses another version, no blocks, or a verdict not first", () => {
    expect(checkDoc({ ...doc(V), v: 2 }).doc).toBeNull();
    expect(checkDoc(null).doc).toBeNull();
    expect(checkDoc(doc({ kind: "scope", text: "Quarter ended 30 Sep 2026." }, V)).doc).toBeNull();
  });
  it("a verdict over 45 words, or naming a cell the document lacks, is refused, and then the document", () => {
    expect(checkDoc(doc({ kind: "verdict", text: Array(46).fill("word").join(" ") })).doc).toBeNull();
    expect(checkDoc(doc({ kind: "verdict", text: "Profit was {np.gone}." })).doc).toBeNull();
  });
  it("a kind the page doesn't know is drawn as nothing, by the contract, and the rest stays", () => {
    const c = checkDoc(doc(V, { kind: "banner", text: "x" }));
    expect(c.doc!.blocks.map((b) => b.kind)).toEqual(["verdict", "sources"]);
  });
  it("a cell with no source the list holds is dropped, and a document whose words name it is not drawn", () => {
    const d = clone(doc(V, { kind: "scope", text: "{np.odd} is the one." }));
    (d.cells as Record<string, unknown>)["np.odd"] = { value: 1, unit: "pct", period: "Sep 2026", basis: null, source: "s9", display: "1.0%" };
    const c = checkDoc(d);
    expect(c.doc).toBeNull();                                                      // words name a figure the document doesn't hold: nothing drawn
    expect(c.dropped.join(" ")).toMatch(/cell np\.odd/);
    expect(c.dropped.join(" ")).toMatch(/words name figures the document doesn't hold: np\.odd/);
  });
});

describe("each block keeps its limits", () => {
  const kept = (b: unknown) => checkDoc(doc(V, b)).doc!.blocks.find((x) => x.kind === (b as { kind: string }).kind);
  it("key figures: 2 to 4, each a cell", () => {
    expect(kept({ kind: "keyfigures", items: [{ name: "Net profit", cell: "np.now" }, { name: "Growth", cell: "np.by" }] })).toBeTruthy();
    expect(kept({ kind: "keyfigures", items: [{ name: "Net profit", cell: "np.now" }, { name: "Gone", cell: "np.gone" }] })).toBeUndefined();
  });
  it("a table: 2 to 10 rows, 2 to 5 columns, every cell it names held, every row named", () => {
    const cols = [{ key: "name", label: "Measure", type: "text", priority: 1 }, { key: "now", label: "Sep 2026", type: "number", priority: 1 }];
    const row = (name: string, cell = "np.now") => ({ cells: { name: { text: name }, now: { cell } } });
    expect(kept({ kind: "table", columns: cols, rows: [row("A"), row("B")] })).toBeTruthy();
    expect(kept({ kind: "table", columns: cols, rows: [row("A")] })).toBeUndefined();
    expect(kept({ kind: "table", columns: cols, rows: Array.from({ length: 11 }, (_, i) => row(`R${i}`)) })).toBeUndefined();
    expect(kept({ kind: "table", columns: cols, rows: [row("A"), row("B", "np.gone")] })).toBeUndefined();
    expect(kept({ kind: "table", columns: cols, rows: [row("A"), { cells: { name: { blank: "not held" }, now: { cell: "np.now" } } }] })).toBeUndefined();
  });
  it("a table cell may be blank, with its reason", () => {
    const t = kept({ kind: "table", columns: [{ key: "name", label: "M", type: "text", priority: 1 }, { key: "chg", label: "Change", type: "number", priority: 2 }],
      rows: [{ cells: { name: { text: "Tax" }, chg: { blank: "not comparable" } } }, { cells: { name: { text: "Net profit" }, chg: { cell: "np.by" } } }] }) as Table;
    expect(t.rows[0].cells.chg).toEqual({ blank: "not comparable" });
  });
  it("a chart: 3 points or more, a series as long as its periods, a gap kept as a gap", () => {
    const c = (x: string[], values: (number | null)[]) => ({ kind: "chart", title: "Profit rose", form: "bar", unit: "inr_cr", x, series: [{ name: "Net profit", values }], source: "s1" });
    const got = kept(c(["Jun", "Sep", "Dec"], [1, null, 3]));
    expect(got && got.kind === "chart" && got.series[0].values).toEqual([1, null, 3]);
    expect(kept(c(["Jun", "Sep"], [1, 2]))).toBeUndefined();
    expect(kept(c(["Jun", "Sep", "Dec"], [1, 2]))).toBeUndefined();
  });
  it("two sides: both filled, or the short side says why", () => {
    const side = (n: number, emptyWhy?: string) => ({ title: "H", points: Array.from({ length: n }, (_, i) => `Point ${i}.`), ...(emptyWhy ? { emptyWhy } : {}) });
    expect(kept({ kind: "twosides", left: side(2), right: side(2) })).toBeTruthy();
    expect(kept({ kind: "twosides", left: side(2), right: side(0) })).toBeUndefined();
    expect(kept({ kind: "twosides", left: side(2), right: side(0, "Nothing went badly in the figures FinLit holds.") })).toBeTruthy();
    expect(kept({ kind: "twosides", left: side(2), right: side(1, "Only one point is held.") })).toBeTruthy();
  });
  it("watch: never a price level; a date reads as a date", () => {
    const w = kept({ kind: "watch", items: [{ measure: "Whether the price holds ₹300" }, { measure: "Gross NPA in the next results", date: "2027-01-16" }] });
    expect(w && w.kind === "watch" && w.items.map((i) => [lineText(i.measure, CELLS as never), i.date])).toEqual([["Gross NPA in the next results", "16 Jan 2027"]]);
  });
  it("a definition: at most 120 words", () => {
    expect(kept({ kind: "definition", term: "P/E", text: Array(121).fill("w").join(" ") })).toBeUndefined();
    expect(kept({ kind: "definition", term: "P/E", text: "Price over earnings.", source: "s2" })).toBeTruthy();
  });
});

describe("words and links", () => {
  it("a placeholder becomes its cell; the words around it keep their spaces", () => {
    const l = lineOf("Net profit rose {np.by} to {np.now}.", CELLS as never)!;
    expect(l).toEqual([{ t: "Net profit rose " }, { cell: "np.by" }, { t: " to " }, { cell: "np.now" }, { t: "." }]);
    expect(lineText(l, CELLS as never)).toBe("Net profit rose 10.0% to ₹770\u00a0crore.");
  });
  it("no web address in the text, and a figure keeps its unit on its line", () => {
    expect(tidy("See finlitventures.com/stocks/TCS for more.")).toBe("See for more.");
    expect(tidy("Read https://example.com/a now")).toBe("Read now");
    expect(tidy("rose to ₹5,450 crore")).toBe("rose to ₹5,450\u00a0crore");
  });
  it("every source a link FinLit may open: its own page, or https", () => {
    expect(safeLink("/stocks/HDFCBANK#financials")).toBe("/stocks/HDFCBANK#financials");
    expect(safeLink("https://example.com/f.pdf")).toBe("https://example.com/f.pdf");
    expect(safeLink("javascript:alert(1)")).toBeUndefined();
    expect(safeLink("//evil.example")).toBeUndefined();
    expect(safeLink("http://example.com")).toBeUndefined();
    const c = checkDoc(doc(V));
    expect([...c.doc!.sources.values()].map((s) => [s.n, s.link])).toEqual([[1, "/stocks/X"], [2, "/glossary/pe"]]);
  });
  it("a date written 2026-09-25 inside words reads as one", () => {
    expect(tidy("Credit Rating, filed with the exchange, 2026-09-25")).toBe("Credit Rating, filed with the exchange, 25\u00a0Sep\u00a02026");   // a date kept whole at a line end
  });
  it("a watch date as a date", () => {
    expect(dateText("2027-01-16")).toBe("16 Jan 2027");
    expect(dateText("mid-January 2027")).toBe("mid-January 2027");
  });
});

describe("cells are never formatted here; a chart's own values are", () => {
  it("the display is drawn as the server wrote it", () => {
    const d = checkDoc(IDEA).doc!;
    expect(docText(d)).toContain("loss of ₹5,975\u00a0crore");
    expect(Object.values(d.cells).every((c) => (IDEA.cells as Record<string, { display: string }>)[Object.keys(d.cells).find((k) => d.cells[k] === c)!].display === c.display)).toBe(true);
  });
  it("chart values: short under their caption, whole in the tooltip, 'loss of' below zero on a loss series, a gap 'not held'", () => {
    expect(chartValue(20700.03, "inr_cr")).toBe("20,700");
    expect(chartValue(20700.03, "inr_cr", false, true)).toBe("₹20,700\u00a0crore");
    expect(chartValue(-5975, "inr_cr", true)).toBe("loss of 5,975");
    expect(chartValue(-5975, "inr_cr", false)).toBe("−5,975");
    expect(chartValue(41.94, "pct")).toBe("41.9%");
    expect(chartValue(null, "inr_cr")).toBe("not held");
  });
});

describe("a phone keeps a table a table", () => {
  const t = checkDoc(HDFC).doc!.blocks.find((b) => b.kind === "table") as Table;
  it("the name, figure columns by priority, and 'What it means' under the row", () => {
    expect(phoneColumns(t, 2).keep.map((c) => c.key)).toEqual(["name", "now", "chg"]);   // priority: now 1, change 2, then 4
    expect(phoneColumns(t, 3).keep.map((c) => c.key)).toEqual(["name", "now", "then", "chg"]);
    expect(phoneColumns(t, 2).under.map((c) => c.key)).toEqual(["means"]);
  });
});

describe("the newer parts of the contract", () => {
  it("a bridge: 2 to 6 signed parts and a total, each a held figure", () => {
    const d = checkDoc(MARUTI).doc!;
    const br = d.blocks.find((b) => b.kind === "bridge") as Bridge;
    expect(br.items.map((i) => i.name)).toEqual(["Lower other income", "Lower operating profit", "Higher depreciation", "Higher interest cost"]);
    expect(br.total.name).toBe("Change in profit before tax");
  });
  it("words inside a table cell keep their figures (never a raw placeholder)", () => {
    const d = checkDoc(CMP2).doc!;
    expect(docText(d)).not.toMatch(/\{[a-z][a-z0-9_.]*\}/);
  });
  it("rows keep their group and which way is good", () => {
    const t = checkDoc(CMP3).doc!.blocks.find((b) => b.kind === "table") as Table;
    expect([...new Set(t.rows.map((r) => r.group))].map((g) => g!.split(",")[0])).toEqual(["Size and growth", "What it keeps", "Strength", "Price", "The latest quarter"]);
    expect(t.rows.find((r) => /Debt against equity/.test(lineText((r.cells.name as { text: never }).text, {})))!.good).toBe("down");
  });
  it("a change is coloured only with its sign, and only where up or down is good", () => {
    const c = (display: string) => ({ display } as Cell);
    expect(toneOf(c("+6.2%"), "up")).toBe("good");
    expect(toneOf(c("−26.4%"), "up")).toBe("bad");
    expect(toneOf(c("+0.2 pp"), "down")).toBe("bad");
    expect(toneOf(c("+6.2%"), "none")).toBe("");
    expect(toneOf(c("loss wider by ₹451 crore"), "down")).toBe("");
  });
  it("the best value is the server's: read from the row, never computed", () => {
    const d = checkDoc(CMP2).doc!;
    const t = d.blocks.find((b) => b.kind === "table") as Table;
    const named = t.rows.filter((r) => bestOf(r));
    expect(named.every((r) => r.good === "up" || r.good === "down")).toBe(true);
    expect(named.length).toBe((CMP2.blocks.find((b) => b.kind === "table") as { rows: { best?: string }[] }).rows.filter((r) => r.best).length);
  });

});

describe("a title may hold a figure", () => {
  it("is filled in; naming a cell the document lacks, the document is not drawn", () => {
    const d = checkDoc(IDEA).doc!;
    const ch = d.blocks.find((b) => b.kind === "chart");
    expect(ch && ch.kind === "chart" && ch.title).toMatch(/^Operating profit .*₹[\d,]+\u00a0crore/);
    expect(ch && ch.kind === "chart" && ch.title).not.toMatch(/[{}]/);                      // its figure filled in, never "{op.now}"
    const c = checkDoc(doc(V, { kind: "chart", title: "Between {np.gone} and more", form: "bar", unit: "inr_cr", x: ["a", "b", "c"], series: [{ name: "N", values: [1, 2, 3] }], source: "s1" }));
    expect(c.doc).toBeNull();
  });
});

describe("what to watch never names a price level, and never drops an amount of money", () => {
  it("refuses price targets, levels and a rupee figure beside a price word", () => {
    expect(priceLevel("Whether the share price holds ₹300")).toBe(true);
    expect(priceLevel("A move above ₹1,450 a share")).toBe(true);
    expect(priceLevel("The analysts' target price")).toBe(true);
    expect(priceLevel("Whether it closes below ₹2,800")).toBe(true);
  });
  it("keeps amounts of money and plain measures", () => {
    expect(priceLevel("Order inflow, which was ₹1.48 lakh crore in Jul–Sep 2026")).toBe(false);
    expect(priceLevel("Whether other income recovers from ₹533 crore")).toBe(false);
    expect(priceLevel("Gross NPA in the next results")).toBe(false);
    expect(priceLevel("Whether the price of crude stays near its October average")).toBe(false);
  });
  it("a watch item left out is said, so the drawn check fails on it", () => {
    const c = checkDoc(doc(V, { kind: "watch", items: [{ measure: "Whether the share price holds ₹300" }, { measure: "Gross NPA in the next results" }] }));
    expect(c.dropped.join(" ")).toMatch(/watch: a price level left out/);
  });
});

describe("follow-ups and sources", () => {
  it("a request is a follow-up as much as a question", () => {
    const c = checkDoc(doc(V, { kind: "followups", items: [{ text: "What is happening with crude oil prices?" }, { text: "Explain crude oil prices to me as a beginner." }] }));
    const f = c.doc!.blocks.find((b) => b.kind === "followups");
    expect(f && f.kind === "followups" && f.items).toEqual(["What is happening with crude oil prices?", "Explain crude oil prices to me as a beginner."]);
  });
  it("a source's ISO date reads as a date", () => {
    const d = clone(doc(V)); (d.blocks.at(-1) as { items: { date?: string }[] }).items[0].date = "2026-12-13";
    expect(checkDoc(d).doc!.sources.get("s1")!.date).toBe("13 Dec 2026");
  });
});

// The two sides kept together (the coordinator, 27 Dec 2026): every example document of the contract, as copied from claude/answer-format
// (src/lib/__fixtures__/answerDocs), passes this page's check whole: none refused, no block or item left out, no text cut. A refused document
// would leave the member the plain text answer (the panel test "a document that fails the contract leaves the text as it was"), never an empty
// box, but still less than FinLit holds, so it fails here first.
describe("every example document of the contract", () => {
  const all = import.meta.glob<{ default: unknown }>("./__fixtures__/answerDocs/*.json", { eager: true });
  const names = Object.keys(all).filter((k) => !/\/(schema|word-)[^/]*$/.test(k));
  it("is a full set", () => { expect(names.length).toBeGreaterThanOrEqual(70); });
  it.each(names)("%s draws whole: not refused, nothing left out, nothing cut", (k) => {
    const c = checkDoc(all[k].default);
    expect(c.dropped).toEqual([]);
    expect(c.doc).not.toBeNull();
  });
  it("text past a limit keeps whole sentences only, and the check says so", () => {
    const long = "First sentence here. " + "Second sentence runs on and on. ".repeat(40);
    const c = checkDoc(doc(V, { kind: "howtoread", text: long.trim(), source: "s1" }));
    const t = c.doc?.blocks.find((b) => b.kind === "howtoread");
    const text = t && t.kind === "howtoread" ? lineText(t.text, c.doc!.cells) : "";
    expect(text.length).toBeLessThan(long.length);
    expect(text).toMatch(/\.$/);                                                      // ends on its full stop, never mid-sentence
    expect(c.dropped.some((d) => /kept to whole sentences/.test(d))).toBe(true);      // and never silently
  });
});

describe("this round's contract additions (c09247e05)", () => {
  it("a plan line: its plan and words, no figure; at most one", () => {
    const ok = checkDoc(doc(V, { kind: "plan", plan: "gold", text: "Titan Company's P/E at its past year ends is part of the Gold and Platinum plans." }));
    expect(ok.doc?.blocks.find((b) => b.kind === "plan")).toMatchObject({ plan: "gold" });
    const fig = checkDoc(doc(V, { kind: "plan", plan: "gold", text: "Worth {np.now} on Gold." }));
    expect(fig.doc?.blocks.some((b) => b.kind === "plan")).toBe(false);
    expect(fig.dropped.join()).toMatch(/no figure/);
    const two = checkDoc(doc(V, { kind: "plan", plan: "gold", text: "One." }, { kind: "plan", plan: "platinum", text: "Two." }));
    expect(two.doc?.blocks.filter((b) => b.kind === "plan")).toHaveLength(1);
  });
  it("a kind this page doesn't draw is left out, and said so (never silently)", () => {
    const c = checkDoc(doc(V, { kind: "newkind", text: "x" }));
    expect(c.doc).not.toBeNull();
    expect(c.dropped).toEqual(["newkind: a kind this page doesn't draw"]);
  });
  it("a definition may be marked for Detailed", () => {
    const c = checkDoc(doc(V, { kind: "definition", term: "ROE", text: "Profit over the owners' money.", detail: true }));
    expect(c.doc?.blocks.find((b) => b.kind === "definition")).toMatchObject({ detail: true });
  });
});
