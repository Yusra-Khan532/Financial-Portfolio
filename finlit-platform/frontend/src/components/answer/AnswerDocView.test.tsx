// @vitest-environment jsdom
// ANSWER-PRESENTATION.md sections 5.6 and 6: the drawn answer, from the filled example documents of the contract. Checked here: the blocks in order,
// the verdict first, placeholders replaced by the server's displays (never "{np.now}"); every source at the foot a working link, never a web
// address in the text; a figure FinLit worked out tells how on tap; a table keeps its figures beside the row's name, blanks muted with their
// reason, "What it means" also in its own row for a narrow answer; a chart's gap stays a gap; in the panel, a document replaces the text once the
// answer is complete, its follow-ups become the panel's chips, and a document that fails the contract leaves the text as it was.
import { act, cleanup, fireEvent, render, screen, within } from "@testing-library/react";
import { MemoryRouter } from "react-router";
import { afterEach, beforeAll, describe, expect, it, vi } from "vitest";
import HDFC from "../../lib/__fixtures__/answerDocs/results-hdfcbank.json";
import IDEA from "../../lib/__fixtures__/answerDocs/results-idea.json";
import BANK from "../../lib/__fixtures__/answerDocs/results-made-up-bank-with-ratios.json";
import CMP2 from "../../lib/__fixtures__/answerDocs/comparison-maruti-tmpv.json";
import CMP3 from "../../lib/__fixtures__/answerDocs/comparison-reliance-itc-idea.json";
import MARUTI from "../../lib/__fixtures__/answerDocs/results-maruti.json";
import ROE from "../../lib/__fixtures__/answerDocs/concept-roe-roce.json";
import DIXM from "../../lib/__fixtures__/answerDocs/measure-dixon-margin.json";
import OWNERS from "../../lib/__fixtures__/answerDocs/measure-reliance-owners.json";
import RANK from "../../lib/__fixtures__/answerDocs/ranking-made-up.json";
import { chartValue, checkDoc, lineText } from "../../lib/answerDoc";
import { Assistant, OPEN_AI } from "../Assistant";
import { AnswerDocView, drawnOrder } from "./AnswerDocView";
import { firstSentences, linked, splitClaim } from "./Words";
import SECTOR from "../../lib/__fixtures__/answerDocs/sector-defence.json";
import EMI from "../../lib/__fixtures__/answerDocs/calc-emi.json";
import ETERNAL from "../../lib/__fixtures__/answerDocs/overview-eternal.json";
import RUPEE from "../../lib/__fixtures__/answerDocs/series-rupee-made-up.json";
import PREPAY from "../../lib/__fixtures__/answerDocs/calc-prepay-or-invest.json";
import PEERS from "../../lib/__fixtures__/answerDocs/measure-sales-beside-peers-made-up.json";

const ai = vi.hoisted(() => ({ runs: [] as unknown[][] }));
vi.mock("../../lib/api", async (orig) => ({ ...(await orig<typeof import("../../lib/api")>()), apiGet: async () => ({ fields: [], rows: [] }) }));
vi.mock("../../lib/auth", async (orig) => ({ ...(await orig<typeof import("../../lib/auth")>()), useAuth: () => ({ user: { id: "u1" }, plan: "gold", planKey: "gold", seesAll: false }) }));
vi.mock("../../lib/askAi", async (orig) => ({ ...(await orig<typeof import("../../lib/askAi")>()),
  useAskQuota: () => ({ data: { enabled: true, signedIn: true, limit: 100, used: 1, left: 99, resets: "2027-01-01" } }),
  askAi: async (_q: string, _h: unknown, _s: unknown, on: (e: unknown) => void) => { (ai.runs.shift() ?? []).forEach(on); } }));
vi.mock("@tanstack/react-query", async (orig) => ({ ...(await orig<typeof import("@tanstack/react-query")>()), useQueryClient: () => ({ invalidateQueries: async () => {} }) }));
beforeAll(() => { Element.prototype.scrollIntoView = () => {}; });
afterEach(() => { cleanup(); ai.runs = []; });

const draw = (d: unknown) => render(<MemoryRouter><AnswerDocView doc={checkDoc(d).doc!} /></MemoryRouter>);

describe("the drawn answer", () => {
  it("draws the blocks in order, the verdict first, the follow-ups left to the panel", () => {
    const { container } = draw(HDFC);
    const kinds = [...container.querySelectorAll(".ans-doc > .ans-b")].map((b) => b.className.replace("ans-b ans-b-", ""));
    expect(kinds).toEqual((HDFC.blocks as { kind: string }[]).map((b) => b.kind).filter((k) => k !== "followups"));
    expect(kinds[0]).toBe("verdict");
    const d = checkDoc(HDFC).doc!, v = d.blocks[0];
    expect(container.querySelector(".ans-verdict")?.textContent).toBe(v.kind === "verdict" ? lineText(v.text, d.cells) : "");
    expect(container.querySelector(".ans-verdict")?.textContent).toMatch(/^HDFC Bank's net profit rose 5\.6% to ₹20,700\u00a0crore/);
  });
  it("never a placeholder, never a web address in the drawn text", () => {
    for (const d of [HDFC, IDEA, BANK, MARUTI, CMP2, CMP3]) {
      const { container, unmount } = draw(d);
      expect(container.textContent).not.toMatch(/\{[a-z][a-z0-9_.]*\}|https?:|www\.|finlitventures\.com/);
      unmount();
    }
  });
  it("every source at the foot is a working link, numbered", () => {
    draw(HDFC);
    const foot = document.querySelector(".ans-src") as HTMLElement;
    const links = within(foot).getAllByRole("link");
    // each source of the document, in order, its name (and date) as the link's words and its own page as the link (up to four shown)
    const want = checkDoc(HDFC).doc!.blocks.flatMap((b) => (b.kind === "sources" ? b.items : [])).slice(0, 4)
      .map((x) => [x.name + (x.date ? `, ${x.date}` : ""), x.link]);
    expect(want.length).toBeGreaterThanOrEqual(2);
    expect(links.map((a) => [a.textContent, a.getAttribute("href")])).toEqual(want);
    expect(links[0].getAttribute("href")).toBe("/stocks/HDFCBANK#financials");
  });
  it("a small source number opens its source in full, its name a link; a second tap closes it", () => {
    draw(HDFC);
    const how = document.querySelector(".ans-how") as HTMLElement;
    const two = within(how).getByRole("button", { name: /^Source 2: FinLit Glossary: Net interest income/ });
    fireEvent.click(two);
    expect(within(within(how).getByRole("note")).getByRole("link").getAttribute("href")).toBe("/glossary/net-interest-income-and-nim");
    fireEvent.click(two);
    expect(within(how).queryByRole("note")).toBeNull();
  });
  it("a figure FinLit worked out tells how on tap, by mouse or keyboard", () => {
    const { container } = draw(HDFC);
    const row = [...container.querySelectorAll(".ans-tbl tbody tr")].find((r) => r.querySelector("th")?.textContent === "Net interest income")!;
    const fig = within(row as HTMLElement).getAllByRole("button")[0];
    expect(fig.getAttribute("title")).toBe("Worked out by FinLit: interest earned less interest paid");
    fireEvent.keyDown(fig, { key: "Enter" });
    expect(within(row as HTMLElement).getByRole("note").textContent).toBe("Worked out by FinLit: interest earned less interest paid");
  });
  it("a table: displays as written, blanks muted with their reason, 'What it means' also in its own row", () => {
    const { container } = draw(IDEA);
    const rows = [...container.querySelectorAll(".ans-tbl tbody tr:not(.ans-mrow)")];
    const tax = rows.find((r) => r.querySelector("th")?.textContent === "Tax")!;
    expect(tax.querySelector(".ans-blank")?.textContent).toBe("not comparable");
    const np = rows.find((r) => r.querySelector("th")?.textContent === "Net loss")!;
    expect([...np.querySelectorAll("td.n")].map((c) => c.textContent.replace(/\u00a0/g, " "))).toEqual(["5,975", "5,524", "loss wider by ₹451 crore"]);
    expect(np.nextElementSibling?.classList.contains("ans-mrow")).toBe(true);
    const means = np.nextElementSibling?.querySelector(".ans-under:not(.ans-opt)");
    expect(means?.classList.contains("ans-expl")).toBe(true);                         // an explanation: no label, its quieter colour says it
    expect(means?.querySelector(".ans-lab")).toBeNull();
    expect(means?.textContent).toBe(np.querySelector("td.m")?.textContent);
    expect(np.nextElementSibling?.querySelector(".ans-opt")?.textContent).toMatch(/^Sep 2025: /);   // the earlier period, shown there only while its column is dropped
  });
  it("with short forms a phone keeps three figures, the earlier period only while the row fits", () => {
    const { container } = draw(HDFC);
    const heads = [...container.querySelectorAll(".ans-tbl:not(.ans-measures) thead th")].map((h) => `${h.textContent}:${h.className}`);
    expect(heads).toEqual(["₹ crore:", "Sep 2026:n", "Sep 2025:n fit-optional", "Change:n", "What it means:m"]);   // the earlier period only while it fits
  });
  it("two sides: a short side's reason as a quiet line, not a bullet", () => {
    const { container } = draw(BANK);
    const empty = container.querySelector(".ans-side .ans-empty");
    expect(empty?.closest("li")).toBeNull();
    expect(empty?.textContent?.length).toBeGreaterThan(10);
  });
  it("a chart: its gaps stay gaps, the latest is marked with its value, its source number beside its title, its note under it", () => {
    const { container } = draw(IDEA);
    const chart = container.querySelector(".ans-chart")!;
    const c = (IDEA.blocks.find((b) => b.kind === "chart") as { series: { values: (number | null)[] }[]; note?: string });
    expect(chart.querySelectorAll(".ans-bar").length).toBe(c.series[0].values.filter((v) => v != null).length);
    expect(chart.querySelectorAll(".ans-bar.on").length).toBe((c as { marks?: number[] }).marks?.length ?? 1);
    expect(chart.querySelector("figcaption .ans-cn")?.textContent).toBe("1");
    if (c.note) expect(chart.textContent).toContain(c.note.slice(0, 30));
  });
});

describe("the newer blocks", () => {
  it("a results table: the ₹ crore short form under the unit in the head; the change coloured by the row's good", () => {
    const { container } = draw(MARUTI);
    const heads = [...container.querySelectorAll(".ans-tbl:not(.ans-measures) thead th")].map((h) => h.textContent);
    expect(heads[0]).toBe("₹ crore");
    const np = [...container.querySelectorAll(".ans-tbl tbody tr:not(.ans-mrow)")].find((r) => r.querySelector("th")?.textContent === "Net profit")!;
    expect([...np.querySelectorAll("td.n")].map((c) => c.textContent)).toEqual(["2,466", "3,349", "−26.4%"]);
    expect(np.querySelector("td.bad")?.textContent).toBe("−26.4%");
    const rev = [...container.querySelectorAll(".ans-tbl tbody tr:not(.ans-mrow)")].find((r) => r.querySelector("th")?.textContent === "Revenue")!;
    expect(rev.querySelector("td.good, td.bad")).toBeNull();                       // good "none": plain
  });
  it("the bridge: each part a bar either side of zero with its amount, the total last", () => {
    const { container } = draw(MARUTI);
    const rows = [...container.querySelectorAll(".ans-bridge .ans-br")];
    expect(rows.at(-1)!.classList.contains("total")).toBe(true);
    expect(rows.every((r) => r.querySelector(".ans-br-track i.neg, .ans-br-track i.pos"))).toBe(true);
    expect(rows[0].querySelector(".ans-br-v")?.textContent).toMatch(/^−₹[\d,]+\u00a0crore$/);
  });
  it("a comparison: group headings in order; three companies also drawn as measure headings for a phone", () => {
    const { container } = draw(CMP3);
    // a heading for each group of two rows or more, in order; a group of one row has none (the coordinator, 27 Dec 2026)
    const t3 = CMP3.blocks.find((b) => b.kind === "table") as unknown as { rows: { group?: string; solo?: boolean; detail?: boolean }[] };
    const groups = [...new Set(t3.rows.map((r) => r.group))].filter((g): g is string => !!g && t3.rows.filter((r) => r.group === g).length >= 2 && !t3.rows.find((r) => r.group === g)?.solo);
    expect([...container.querySelectorAll(".ans-tbl.ans-main tr.ans-grp th")].map((t) => t.textContent)).toEqual(groups);
    expect(groups.length).toBeGreaterThanOrEqual(3);
    const m = container.querySelector("table.ans-measures")!;
    expect([...m.querySelectorAll("thead th")].map((t) => t.textContent)).toEqual(["Reliance Industries", "ITC", "Vodafone Idea"]);
    expect(m.querySelector("tr.ans-nrow th")?.textContent).toMatch(/^Sales/);
    expect(container.textContent).not.toMatch(/\{[a-z][a-z0-9_.]*\}/);
  });
  it("two companies: the measure-heading drawing for a phone too; the best marked only where the server names it", () => {
    const { container } = draw(CMP2);
    expect(container.querySelector("table.ans-measures")).not.toBeNull();
    const rows = (CMP2.blocks.find((b) => b.kind === "table") as { rows: { best?: string }[] }).rows;
    expect(container.querySelectorAll(".ans-tbl.ans-main td.is-best").length).toBe(rows.filter((r) => r.best).length);
    expect([...container.querySelectorAll(".ans-tbl.ans-main .ans-best")].every((w) => /^[↑↓](higher|lower),\s*$/.test(w.textContent!))).toBe(true);
  });
  it("a line chart: each line's first and last values at its ends; on a narrow answer the names in a legend with each line's stroke", () => {
    const { container } = draw(CMP2);
    const c = CMP2.blocks.find((b) => b.kind === "chart") as { series: { name: string; values: (number | null)[] }[] };
    // at its ends on a wide answer; above the plot, at its left and right, on a narrow one (jsdom draws 320 px)
    const ends = [...container.querySelectorAll(".ans-chart text.ans-end, .ans-chart .ans-ends li")].map((t) => t.textContent);
    expect(container.querySelectorAll(".ans-chart .ans-ends-first li")).toHaveLength(c.series.length);
    for (const s of c.series) {
      const vals = s.values.filter((v): v is number => v != null);
      const pc = (v: number) => `${v.toFixed(1).replace("-", "−")}%`;            // the page's minus sign, never a hyphen
      expect(ends).toContain(pc(vals.at(-1)!));
      expect(ends).toContain(pc(vals[0]));
    }
    expect([...container.querySelectorAll(".ans-chart .ans-legend li")].map((l) => l.textContent)).toEqual(c.series.map((s) => s.name));
  });
});

describe("this round's points", () => {
  it("a long source list shows its first four and 'All N sources', which opens the rest", () => {
    const { container } = draw(CMP3);
    const n = (CMP3.blocks.find((b) => b.kind === "sources") as { items: unknown[] }).items.length;
    const foot = container.querySelector(".ans-src") as HTMLElement;
    expect(foot.querySelectorAll("li:not(.ans-more)").length).toBe(4);
    fireEvent.click(within(foot).getByRole("button", { name: `All ${n} sources` }));
    expect(foot.querySelectorAll("li:not(.ans-more) a").length).toBe(n);
  });
  it("a hyphenated word keeps the font's own hyphen, kept whole by CSS", () => {
    const { container } = draw(CMP2);
    expect(container.textContent).not.toContain("\u2011");
    expect([...container.querySelectorAll(".nobr")].some((s) => /^one-off/.test(s.textContent!))).toBe(true);
  });
  it("the chart's unit sits in its title line, with its source number beside it", () => {
    const { container } = draw(HDFC);
    const cap = container.querySelector(".ans-chart figcaption")!;
    expect(cap.querySelector(".ans-unit")?.textContent).toBe(" · ₹ crore");
    expect(cap.querySelector(".ans-unit .nobr")?.textContent).toBe("₹ crore");
    expect(cap.querySelector(".ans-cn")).not.toBeNull();
  });
  it("the bridge: label and amount first, the bar after them (under them on a phone)", () => {
    const { container } = draw(MARUTI);
    const row = container.querySelector(".ans-br")!;
    expect([...row.children].map((c) => c.className)).toEqual(["ans-br-name", "ans-br-v", "ans-br-track"]);
  });
  it("two words columns under a row each stand on their own line", () => {
    const d = { ...CMP2, blocks: CMP2.blocks.map((b) => (b.kind === "table" ? { ...b, columns: [...(b as { columns: object[] }).columns, { key: "note", label: "Note", type: "text", priority: 4 }],
      rows: (b as { rows: { cells: object }[] }).rows.map((r) => ({ ...r, cells: { ...r.cells, note: { text: "last 12 months" } } })) } : b)) };
    const { container } = draw(d);
    const under = container.querySelector(".ans-mrow td, .ans-mrow2 td")!;
    expect(under.querySelectorAll(":scope > .ans-under:not(.ans-opt)").length).toBe(2);
  });
});

describe("a block's sources", () => {
  it("all of them on its title, ascending, up to four, then +n which shows the rest", () => {
    const { container } = draw(CMP3);
    const cap = container.querySelector(".ans-tblw figcaption") as HTMLElement;
    const nums = [...cap.querySelectorAll(".ans-cn:not(.ans-cn-more)")].map((b) => Number(b.textContent));
    expect(nums).toEqual([...nums].sort((a, b) => a - b));
    expect(nums.length).toBeLessThanOrEqual(4);
    const more = cap.querySelector(".ans-cn-more");
    if (more) { fireEvent.click(more); expect(cap.querySelectorAll(".ans-cn:not(.ans-cn-more)").length).toBeGreaterThan(4); }
  });
  it("the best value: bold, an arrow before it and its word for a screen reader, on one line", () => {
    const { container } = draw(CMP2);
    const best = container.querySelector(".ans-tbl.ans-main td.is-best")!;
    expect(best.querySelector(".ans-best [aria-hidden]")?.textContent).toMatch(/^[↑↓]$/);
    expect(best.querySelector(".ans-best .ans-sr")?.textContent).toMatch(/^(higher|lower), $/);
  });
});

describe("Auto and Detailed", () => {
  const withDetail = { ...CMP3, blocks: CMP3.blocks.map((b) => (b.kind === "table" ? { ...b, rows: (b as { rows: object[] }).rows.map((r, i) => ({ ...r, ...(i >= 6 ? { detail: true } : {}) })) } : b)) };
  it("on Auto rows marked detail wait, with one quiet line that switches to Detailed", () => {
    let asked = false;
    const { container } = render(<MemoryRouter><AnswerDocView doc={checkDoc(withDetail).doc!} detailed={false} onDetailed={() => { asked = true; }} /></MemoryRouter>);
    const main = container.querySelector("table.ans-main")!;
    const want = (withDetail.blocks.find((b) => b.kind === "table") as { rows: { detail?: boolean }[] }).rows.filter((r) => !r.detail).length;
    expect(main.querySelectorAll("tbody > tr:not(.ans-grp):not(.ans-mrow)").length).toBe(want);
    expect(want).toBeLessThanOrEqual(6);
    const more = within(container.querySelector(".ans-tblw") as HTMLElement).getByRole("button", { name: /^\d+ more rows? in Detailed$/ });
    fireEvent.click(more);
    expect(asked).toBe(true);
  });
  it("on Detailed every row", () => {
    const { container } = render(<MemoryRouter><AnswerDocView doc={checkDoc(withDetail).doc!} detailed /></MemoryRouter>);
    const n = (CMP3.blocks.find((b) => b.kind === "table") as { rows: unknown[] }).rows.length;
    expect(container.querySelector("table.ans-main")!.querySelectorAll("tbody > tr:not(.ans-grp):not(.ans-mrow)").length).toBe(n);
    expect(container.querySelector(".ans-more-rows")).toBeNull();
  });
  it("a block's own sources list gives its numbers; a block without one is FinLit's own", async () => {
    const BANKS = (await import("../../lib/__fixtures__/answerDocs/report-bank-owners.json")).default;
    const { container } = draw(BANKS);
    const t = BANKS.blocks.find((b) => b.kind === "table") as { sources?: string[] };
    const cap = container.querySelector(".ans-tblw figcaption")!;
    expect(cap.querySelectorAll(".ans-cn:not(.ans-cn-more)").length).toBe(Math.min(4, t.sources!.length));
  });
  it("a table of short figures in pairs: on a phone each figure stands with its change", async () => {
    const BANKS = (await import("../../lib/__fixtures__/answerDocs/report-bank-owners.json")).default;
    const { container } = draw(BANKS);
    const pairs = container.querySelector("table.ans-pairs")!;
    const first = pairs.querySelector("tr.ans-pair")!;
    expect([...first.children].map((c) => c.querySelector(".ans-fig")?.textContent ?? c.textContent)).toEqual(["Foreign investors", "29.0%", "−0.77"]);
    // the change carries its column's name: no bare number under no head
    // the changes' name said once at the top ("Foreign:" is said by each line's head), so figure and change stand on one line
    expect(pairs.querySelector("thead")?.classList.contains("ans-sr")).toBe(false);
    expect(pairs.querySelector("thead th:last-child")?.textContent).toBe("Change in points");
    expect(first.children[2].querySelector(".ans-lab")).toBeNull();
    expect(first.children[1].querySelector(".ans-lab")).toBeNull();                    // the line's head names the figure
  });
});

describe("percentage points in a table", () => {
  it("are written in full, with a short form for a phone that a screen reader skips", () => {
    const { container } = draw(MARUTI);
    const f = [...container.querySelectorAll(".ans-tbl.ans-main .ans-fig")].find((x) => x.querySelector(".pp-short"))!;
    expect(f.querySelector(".pp-long")?.textContent).toMatch(/percentage points$/);
    expect(f.querySelector(".pp-short")?.textContent).toMatch(/\d[\u00a0 ]points?$/);                   // "points": a word a beginner knows
    expect(f.querySelector(".pp-short")?.getAttribute("aria-hidden")).toBe("true");
  });
});

describe("the coordinator's points of 27 Dec 2026", () => {
  it("a table of words: on a phone each value carries its column's name, both the same weight", () => {
    const { container } = draw(ROE);
    const t = container.querySelector("table.ans-tbl.txt")!;
    const row = t.querySelector("tbody tr")!;
    expect([...row.querySelectorAll("td .ans-lab")].map((l) => l.textContent)).toEqual(["ROE", "ROCE"]);
    expect(row.querySelector("th .ans-lab")).toBeNull();                                // the row's own name needs none
  });
  it("the first column's head is never a figure head; one unit over the figures only when they all carry it", () => {
    const { container } = draw(DIXM);
    const heads = [...container.querySelectorAll(".ans-tbl.ans-main thead th")];
    expect(heads[0].textContent).toBe("Period");                                        // not "₹ crore" over percent columns
    expect(heads[0].classList.contains("n")).toBe(false);
    const fy21 = [...container.querySelectorAll(".ans-tbl.ans-main tbody tr")].find((r) => r.querySelector("th")?.textContent === "FY21")!;
    expect(fy21.textContent).toContain("₹6,448\u00a0crore");                              // its own unit, in full, under "Sales"
    const o = draw(OWNERS).container.querySelector(".ans-tbl.ans-main thead th")!;
    expect(o.textContent).toBe("Holder"); expect(o.classList.contains("n")).toBe(false);
  });
  it("a table over time keeps up to eight periods on Auto, the newest; more wait under 'n earlier years'", () => {
    const d = structuredClone(DIXM) as typeof DIXM;
    const t = d.blocks.find((b) => b.kind === "table") as unknown as { rows: { cells: Record<string, unknown>; detail?: boolean }[]; columns: { key: string }[] };
    expect(draw(d).container.querySelectorAll(".ans-tbl.ans-main tbody tr:not(.ans-mrow)")).toHaveLength(8);
    cleanup();
    const k = t.columns[0].key;
    const more = ["FY19", "FY20"].map((y) => ({ ...t.rows[0], cells: { ...t.rows[0].cells, [k]: { text: y } } }));
    t.rows.unshift(...more);
    const onDetailed = vi.fn();
    const { container } = render(<MemoryRouter><AnswerDocView doc={checkDoc(d).doc!} detailed={false} onDetailed={onDetailed} /></MemoryRouter>);
    const names = [...container.querySelectorAll(".ans-tbl.ans-main tbody tr:not(.ans-mrow) > th")].map((x) => x.textContent);
    expect(names).toHaveLength(8);
    expect(names[0]).toBe("FY21");                                                      // the newest eight
    expect(container.querySelector(".ans-more-rows button")?.textContent).toBe("2 earlier periods in Detailed");
    fireEvent.click(container.querySelector(".ans-more-rows button")!);
    expect(onDetailed).toHaveBeenCalled();
    cleanup();
    const all = render(<MemoryRouter><AnswerDocView doc={checkDoc(d).doc!} detailed /></MemoryRouter>).container;
    expect(all.querySelectorAll(".ans-tbl.ans-main tbody tr:not(.ans-mrow) > th")).toHaveLength(10);   // Detailed: every period
  });
  it("a chart of companies: every bar named and valued, the one line 1 names marked", () => {
    const { container } = draw(RANK);
    const c = container.querySelector(".ans-chart")!;
    const texts = [...c.querySelectorAll("svg text, .ans-hb-name, .ans-hb-v")].map((x) => x.textContent);
    for (const n of ["Alpha (made up)", "Beta (made up)", "Gamma (made up)", "1,100", "1,200", "950"]) expect(texts).toContain(n);
    const on = [...c.querySelectorAll(".ans-bar.on, .ans-hb.on")];
    expect(on).toHaveLength(1);
    expect(on[0].textContent).toContain("1,200");                                       // Beta, which line 1 names first
  });
  it("two sides with the block's sources and no title: the badges on both sides", () => {
    const { container } = draw(BANK);
    const sides = [...container.querySelectorAll(".ans-side")];
    const ts = (BANK.blocks as { kind: string; sources?: string[]; title?: string }[]).find((b) => b.kind === "twosides");
    if (ts?.sources && !ts.title) for (const s of sides) expect(s.querySelector(".ans-h .ans-cn")).not.toBeNull();
    else expect(sides.length).toBe(2);
  });
  it("a source badge is inline text with a button's role, joined to the word before it, opened by the keyboard too", () => {
    draw(HDFC);
    const how = document.querySelector(".ans-how") as HTMLElement;
    const cite = how.querySelector(".ans-cite")!;
    expect(cite.firstChild?.textContent).toBe("\u2060");                                // a word joiner: never a line of its own
    const two = within(how).getByRole("button", { name: /^Source 2:/ });
    expect(two.tagName).toBe("SPAN");
    expect(two.getAttribute("tabindex")).toBe("0");
    fireEvent.keyDown(two, { key: "Enter" });
    expect(two.getAttribute("aria-expanded")).toBe("true");
    fireEvent.keyDown(two, { key: " " });
    expect(two.getAttribute("aria-expanded")).toBe("false");
  });
  it("a points change written as a bare figure (unit 'pts2') is kept, not dropped", () => {
    const d = checkDoc(OWNERS);
    expect(d.dropped).toEqual([]);
    expect(Object.values(d.doc!.cells).some((c) => c.unit === "pts2" && c.display === "+0.43")).toBe(true);
  });
});

describe("the coordinator's points of 27 Dec 2026, second round", () => {
  it("results on a narrow answer: line one, the cards, the bars, both sides, then the table; a wide one keeps the document's order", () => {
    const d = checkDoc(HDFC).doc!;
    const kinds = (n: boolean) => drawnOrder(d, n).map((b) => b.kind);
    expect(kinds(false)).toEqual(d.blocks.filter((b) => b.kind !== "followups").map((b) => b.kind));
    const k = kinds(true);
    expect(k[0]).toBe("verdict");
    expect(k.indexOf("table")).toBeGreaterThan(Math.max(k.indexOf("twosides"), k.indexOf("bridge"), k.indexOf("keyfigures")));
    expect(k.slice().sort()).toEqual(kinds(false).slice().sort());                     // nothing lost, nothing added
  });
  it("a claim is the words up to a short label's colon, else the first sentence, across figures", () => {
    const d = checkDoc(HDFC).doc!;
    expect(splitClaim([{ t: "Order timing and one buyer: the ministry buys most of it." }])?.[0]).toEqual([{ t: "Order timing and one buyer:" }]);
    const cell = Object.keys(d.cells)[0];
    const sp = splitClaim([{ t: "Revenue rose " }, { cell }, { t: ". It was the best quarter." }]);
    expect(sp?.[0]).toEqual([{ t: "Revenue rose " }, { cell }, { t: "." }]);
    expect(splitClaim([{ t: "One sentence only." }])).toBeNull();
  });
  it("a two-sided box: every point bold or none", () => {
    const { container } = draw(SECTOR);
    const lis = [...container.querySelectorAll(".ans-side li")];
    const bold = lis.filter((li) => li.firstElementChild?.tagName === "B");
    expect(bold.length === 0 || bold.length === lis.length).toBe(true);
  });
  it("a long text's first two sentences, for Auto", () => {
    const long = [{ t: "One. Two. Three. Four is here and runs on for a while so that the text is long enough to be cut. ".repeat(5) }];
    expect(lineText(firstSentences(long, 2)!, {})).toBe("One. Two.");
    expect(firstSentences([{ t: "One. Two. Three." }], 2)).toBeNull();
  });
  it("a linked name that ends in a bracket is linked too", () => {
    const { container } = render(<MemoryRouter>{linked("Data Patterns (India) and Bharat Dynamics", new Map([["Data Patterns (India)", "/stocks/DATAPATTNS"], ["Bharat Dynamics", "/stocks/BDL"]]))}</MemoryRouter>);
    expect([...container.querySelectorAll("a")].map((a) => [a.textContent, a.getAttribute("href")])).toEqual([["Data Patterns (India)", "/stocks/DATAPATTNS"], ["Bharat Dynamics", "/stocks/BDL"]]);
  });
  it("a short figure is whole (never broken after its sign or inside 'loss of'); a long one may wrap between words", () => {
    const { container } = draw(ETERNAL);
    const figs = [...container.querySelectorAll(".ans-fig")];
    const short = figs.find((f) => f.textContent === "+₹50,172\u00a0crore" || f.textContent === "loss of\u00a01,851");
    expect(short?.classList.contains("whole")).toBe(true);
    expect(figs.filter((f) => f.textContent!.length > 18).every((f) => !f.classList.contains("whole"))).toBe(true);
  });
  it("bars at their true places (`at`): FY19 six years before FY25, FY26 one after", () => {
    const { container } = draw(SECTOR);
    const c = [...container.querySelectorAll(".ans-chart")].find((x) => x.textContent!.includes("Exports"))!;
    const xs = [...c.querySelectorAll("g.ans-bar rect")].map((r) => Number(r.getAttribute("x")) + Number(r.getAttribute("width")) / 2);
    expect(xs).toHaveLength(3);
    expect((xs[1] - xs[0]) / (xs[2] - xs[1])).toBeCloseTo(6, 1);
    expect(c.querySelectorAll("text.ans-v")).toHaveLength(3);                          // five bars or fewer: each with its figure
  });
  it("stacked bars: each period's series stand on each other, with a legend", () => {
    // (the contract's `stacked`; calc-emi drew it until c09247e05, which made it two lines, so the case is built here)
    const d = structuredClone(EMI) as unknown as { blocks: Record<string, unknown>[] };
    const ch = d.blocks.find((b) => b.kind === "chart")!;
    Object.assign(ch, { form: "bar", stacked: true, x: ["Year 1", "Year 2", "Year 3"], series: [{ name: "Interest", values: [421182, 412387, 402813] }, { name: "Clears the loan", values: [99511, 108307, 117881] }], unit: "inr0" });
    delete ch.at; delete ch.marks;
    const { container } = draw(d);
    const c = container.querySelector(".ans-chart")!;
    const g = c.querySelector("g.ans-stack")!;
    const [a, b] = [...g.querySelectorAll("rect")].map((r) => [Number(r.getAttribute("y")), Number(r.getAttribute("height"))]);
    expect(b[0] + b[1]).toBeCloseTo(a[0], 3);                                           // the second sits on the first
    expect([...c.querySelectorAll(".ans-legend li")].map((l) => l.textContent)).toEqual(["Interest", "Clears the loan"]);
  });
});

describe("the coordinator's points of 27 Dec 2026, third round, and the plan line", () => {
  it("Detailed-only blocks: a definition marked detail and a table whose every row is detail wait for Detailed", () => {
    const d = structuredClone(SECTOR) as unknown as { blocks: Record<string, unknown>[] };
    const def = d.blocks.find((b) => b.kind === "definition")!; def.detail = true;
    const t = d.blocks.find((b) => b.kind === "table") as { rows: { detail?: boolean }[] }; t.rows.forEach((r) => { r.detail = true; });
    const doc = checkDoc(d).doc!;
    expect(drawnOrder(doc, false, false).some((b) => b.kind === "definition" || b.kind === "table")).toBe(false);
    expect(drawnOrder(doc, false, true).filter((b) => b.kind === "definition" || b.kind === "table")).toHaveLength(2);
  });
  it("a plan line names its plan and links the plans", () => {
    const d = structuredClone(BANK) as unknown as { blocks: Record<string, unknown>[] };
    d.blocks.splice(d.blocks.findIndex((b) => b.kind === "sources"), 0, { kind: "plan", plan: "platinum", text: "Past years' ratios are part of the Platinum plan." });
    const { container } = draw(d);
    const p = container.querySelector(".ans-plan")!;
    expect(p.querySelector(".ans-plan-lab")?.textContent).toBe("Platinum");
    expect(p.querySelector("a")?.getAttribute("href")).toBe("/plans");
  });
  it("a date column is never a figure column: on a phone it stands under the row's name, and a date never breaks", () => {
    const { container } = draw(RUPEE);
    const when = [...container.querySelectorAll(".ans-tbl.ans-main thead th")].find((h) => h.textContent === "When")!;
    expect(when.classList.contains("m")).toBe(true);                                   // drawn under the row on a phone
    const row = container.querySelector(".ans-tbl.ans-main tbody tr + tr.ans-mrow")!;
    expect(row.querySelector(".ans-expl .nobr")?.textContent).toMatch(/^\d{1,2}[ \u00a0][A-Z][a-z]{2}[ \u00a0]\d{4}$/);
  });
});

describe("a table whose every row waits for Detailed (calc-prepay-or-invest's last table)", () => {
  it("is hidden whole on Auto, title included, and drawn on Detailed", () => {
    const t = (PREPAY.blocks as { kind: string; title?: string; rows?: { detail?: boolean }[] }[]).filter((b) => b.kind === "table").find((b) => b.rows!.every((r) => r.detail))!;
    expect(t?.title).toBeTruthy();
    const auto = render(<MemoryRouter><AnswerDocView doc={checkDoc(PREPAY).doc!} detailed={false} onDetailed={() => {}} /></MemoryRouter>).container;
    expect(auto.textContent).not.toContain(t.title!);
    cleanup();
    const deep = render(<MemoryRouter><AnswerDocView doc={checkDoc(PREPAY).doc!} detailed /></MemoryRouter>).container;
    expect([...deep.querySelectorAll(".ans-tblw figcaption")].some((f) => f.textContent!.startsWith(t.title!))).toBe(true);
  });
});

describe("a table of one figure column (measure-sales-beside-peers)", () => {
  it("keeps its figure beside the name, never moved to the line below; its long head may wrap", () => {
    const { container } = draw(PEERS);
    const t = container.querySelector(".ans-tbl.ans-main")!;
    expect(t.querySelector(".fit-optional")).toBeNull();
    expect(t.querySelector(".ans-opt, .ans-drop")).toBeNull();
    expect(t.querySelector("thead th.n")?.classList.contains("long")).toBe(true);
  });
});

describe("the coordinator's points of 27 Dec 2026, fund round", () => {
  const twoSeries = () => { const d = structuredClone(CMP2) as unknown as { blocks: Record<string, unknown>[] };
    d.blocks.splice(1, 0, { kind: "chart", form: "bar", title: "Returns side by side", unit: "pct", x: ["1 year", "3 years, a year", "5 years, a year"],
      series: [{ name: "Fund A", values: [0.3, 11.1, 12.3] }, { name: "Fund B", values: [-2.5, 6.8, 9.3] }], source: (d.blocks.find((b) => b.kind === "sources") as { items: { id: string }[] }).items[0].id });
    return d; };
  it("a bar chart of two series draws both: every value, each series named, a gain's '+' beside a fall", () => {
    const { container } = draw(twoSeries());
    const c = [...container.querySelectorAll(".ans-chart")].find((x) => x.textContent!.includes("Returns side by side"))!;
    const vals = [...c.querySelectorAll(".ans-hb-v, svg text.ans-v")].map((x) => x.textContent);
    for (const v of ["+0.3%", "+11.1%", "+12.3%", "−2.5%", "+6.8%", "+9.3%"]) expect(vals).toContain(v);
    expect(c.querySelectorAll(".ans-hb.s0, g.ans-bar.s0").length).toBe(3);
    expect(c.querySelectorAll(".ans-hb.s1, g.ans-bar.s1").length).toBe(3);
    const named = [...c.querySelectorAll(".ans-hb-name, .ans-legend li")].map((x) => x.textContent);
    expect(named).toContain("Fund A"); expect(named).toContain("Fund B");
  });
  it("a multiple is written 'times', never '×', and the chart's caption says no loose 'times'", () => {
    expect(chartValue(60.4, "x")).toBe("60.4\u00a0times");
    expect(chartValue(1.64, "x2")).toBe("1.64\u00a0times");
  });
  it("a points block whose points all wait for Detailed is hidden whole on Auto", () => {
    const d = structuredClone(BANK) as unknown as { blocks: Record<string, unknown>[] };
    d.blocks.splice(1, 0, { kind: "points", title: "Other costs and its size", items: [{ claim: "One. It is so.", detail: true }, { claim: "Two. It is so.", detail: true }] });
    const doc = checkDoc(d).doc!;
    expect(drawnOrder(doc, false, false).some((b) => b.kind === "points" && b.title === "Other costs and its size")).toBe(false);
    expect(drawnOrder(doc, false, true).some((b) => b.kind === "points" && b.title === "Other costs and its size")).toBe(true);
  });
});

describe("one date form on a chart's axis", () => {
  it("every mark carries its year, as the ends do: never 'Sep 25' between 'Dec 2024' and 'Sep 2026'", () => {
    for (const d of [HDFC, MARUTI, IDEA]) {
      const { container } = draw(d);
      const xs = [...container.querySelectorAll(".ans-chart svg text.ans-x")].map((t) => t.textContent!);
      expect(xs.length).toBeGreaterThanOrEqual(2);
      for (const x of xs) expect(x).toMatch(/(?:19|20)\d\d$/);
      cleanup();
    }
  });
});

describe("in the panel", () => {
  const ask = async (doc: unknown) => {
    ai.runs = [[{ type: "meta", limit: 100, used: 2, left: 98, resets: "2027-01-01", cached: false }, { type: "text", text: "Plain words of the answer." },
      { type: "done", disclaimer: "Information only, not investment advice.", sources: [], followups: ["An old follow-up?", "Another old one?"], doc }]];
    render(<MemoryRouter initialEntries={["/"]}><Assistant /></MemoryRouter>);
    act(() => { dispatchEvent(new Event(OPEN_AI)); });
    const box = screen.getByLabelText("Your question for FinLit AI");
    fireEvent.change(box, { target: { value: "How was HDFC Bank's quarter?" } });
    await act(async () => { fireEvent.submit(box.closest("form")!); });
  };
  it("a document replaces the text, and its follow-ups become the chips", async () => {
    await ask(HDFC);
    const doc = document.querySelector(".ans-doc")!;
    expect(doc.closest(".bub")?.textContent).not.toContain("Plain words of the answer.");
    expect(screen.getByRole("button", { name: /How is HDFC Bank valued against its own history\?/ })).toBeTruthy();
    expect(screen.queryByRole("button", { name: /An old follow-up\?/ })).toBeNull();
  });
  it("a document that fails the contract leaves the text as it was", async () => {
    await ask({ v: 1, type: "results", subject: { kind: "company" }, cells: {}, blocks: [{ kind: "scope", text: "X" }] });
    expect(document.querySelector(".ans-doc")).toBeNull();
    expect(screen.getByText(/Plain words of the answer\./)).toBeTruthy();
  });
  it("no document (the switch off): the panel is as before", async () => {
    await ask(undefined);
    expect(document.querySelector(".ans-doc")).toBeNull();
    expect(screen.getByRole("button", { name: /An old follow-up\?/ })).toBeTruthy();
  });
});

describe("a plain point (the whole held answer, 30 Dec 2026)", () => {
  it("draws nothing bold; a point with a claim keeps its bold claim", () => {
    const d = { v: 1, type: "concept", subject: { kind: "concept" }, private: false, cells: {}, blocks: [
      { kind: "verdict", text: "A line one that says what the thing is, in plain words.", sources: ["s1"] },
      { kind: "points", title: "What it means", sources: ["s1"], items: [
        { claim: "A point with no short clause of its own stands as one plain sentence for the reader.", plain: true },
        { claim: "A short claim,", meaning: "and the rest of its sentence." }] },
      { kind: "sources", items: [{ id: "s1", name: "FinLit Learn: A page › Questions people ask › What?", link: "/learn/a#faq" }] }] };
    const { container } = draw(d);
    const lis = container.querySelectorAll(".ans-points li");
    expect(lis.length).toBe(2);
    expect(lis[0].querySelector("b")).toBeNull();
    expect(lis[1].querySelector("b")?.textContent).toBe("A short claim,");
  });
});
