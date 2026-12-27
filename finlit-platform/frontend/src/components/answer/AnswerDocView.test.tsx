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
import { checkDoc, lineText } from "../../lib/answerDoc";
import { Assistant, OPEN_AI } from "../Assistant";
import { AnswerDocView } from "./AnswerDocView";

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
    expect(links.map((a) => [a.textContent, a.getAttribute("href")])).toEqual([
      ["FinLit company report, quarterly results, quarter ended 30 Sep 2026", "/stocks/HDFCBANK#financials"],
      ["FinLit Glossary: Net interest income", "/glossary/net-interest-income-and-nim"]]);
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
    expect(np.nextElementSibling?.querySelector(".ans-under:not(.ans-opt)")?.textContent).toBe(np.querySelector("td.m")?.textContent);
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
    expect([...container.querySelectorAll(".ans-tbl.ans-main tr.ans-grp th")].map((t) => t.textContent!.split(",")[0]))
      .toEqual(["Size and growth", "What it keeps", "Strength", "Price", "The latest quarter"]);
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
    const ends = [...container.querySelectorAll(".ans-chart text.ans-end")].map((t) => t.textContent);
    for (const s of c.series) {
      const vals = s.values.filter((v): v is number => v != null);
      expect(ends).toContain(`${vals.at(-1)!.toFixed(1)}%`);
      expect(ends).toContain(`${vals[0].toFixed(1)}%`);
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
    expect([...first.children].map((c) => c.textContent)).toEqual(["Foreign investors", "29.0%", "−0.77"]);
  });
});

describe("percentage points in a table", () => {
  it("are written in full, with a short form for a phone that a screen reader skips", () => {
    const { container } = draw(MARUTI);
    const f = [...container.querySelectorAll(".ans-tbl.ans-main .ans-fig")].find((x) => x.querySelector(".pp-short"))!;
    expect(f.querySelector(".pp-long")?.textContent).toMatch(/percentage points$/);
    expect(f.querySelector(".pp-short")?.textContent).toMatch(/\u00a0?pts$/);
    expect(f.querySelector(".pp-short")?.getAttribute("aria-hidden")).toBe("true");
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
