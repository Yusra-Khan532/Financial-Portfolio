// @vitest-environment jsdom
// ANSWER-PRESENTATION.md sections 5.6 and 6: the drawn answer. Checked here: each block of a document is drawn in its order, the verdict first;
// sources are small numbered buttons whose tap opens the source in full, never a web address in the text; a wide table keeps its first column as
// each row's title and its other cells carry their column's name (for the phone's cards); in the panel, a document replaces the text once the
// answer is complete, its follow-ups become the panel's chips, and a document that fails the contract leaves the text as it was.
import { act, cleanup, fireEvent, render, screen, within } from "@testing-library/react";
import { MemoryRouter } from "react-router";
import { afterEach, beforeAll, describe, expect, it, vi } from "vitest";
import { checkDoc, docText } from "../../lib/answerDoc";
import { Assistant, OPEN_AI } from "../Assistant";
import { AnswerDocView } from "./AnswerDocView";
import { COMPARE, RESULTS } from "./samples";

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
  it("draws the blocks in order, the verdict first and the follow-ups left to the panel", () => {
    const { container } = draw(RESULTS);
    const kinds = [...container.querySelectorAll(".ans-doc > .ans-b")].map((b) => b.className.replace("ans-b ans-b-", ""));
    expect(kinds).toEqual(["verdict", "scope", "keyfigures", "table", "twosides", "chart", "howtoread", "watch", "sources"]);
    expect(container.querySelector(".ans-verdict")?.textContent).toMatch(/^Sindhu Bank's Jul–Sep 2026 quarter was steady/);
  });
  it("a source is a numbered button; a tap shows it in full, a second tap closes it", () => {
    draw(RESULTS);
    const verdict = document.querySelector(".ans-verdict") as HTMLElement;
    const one = within(verdict).getByRole("button", { name: /^Source 1: Sindhu Bank, quarterly results/ });
    expect(one.textContent).toBe("1");
    fireEvent.click(one);
    expect(one.getAttribute("aria-expanded")).toBe("true");
    const card = within(verdict).getByRole("note");
    expect(card.textContent).toContain("Sindhu Bank, quarterly results (consolidated), 18 Oct 2026, p.2");
    expect(within(card).getByRole("link", { name: "Open" }).getAttribute("href")).toBe("/stocks/SINDHU");
    fireEvent.click(one);
    expect(within(verdict).queryByRole("note")).toBeNull();
  });
  it("no web address anywhere in the drawn text", () => {
    const { container } = draw(RESULTS);
    expect(container.textContent).not.toMatch(/https?:|www\.|finlitventures\.com|\/stocks\//);
  });
  it("a wide table: each row titled by its first column, each cell named by its column, figures formatted the one way", () => {
    const { container } = draw(RESULTS);
    const t = container.querySelector("table.ans-tbl.wide")!;
    const row = [...t.querySelectorAll("tbody tr")].find((r) => r.querySelector("th")?.textContent === "EPS")!;
    expect([...row.querySelectorAll("td")].map((c) => `${c.getAttribute("data-label")}=${c.textContent}`))
      .toEqual(["Q2 FY27=₹7.70", "Q2 FY26=₹7.00", "Change=+10.0%", "What it means=Profit per share, same share count"]);
    expect(row.querySelector("td.good")?.textContent).toBe("+10.0%");
  });
  it("a narrow table stays a table; a loss says loss and only the profit row says it", () => {
    const { container } = draw(COMPARE);
    const tables = container.querySelectorAll("table.ans-tbl");
    expect(tables[0].classList.contains("wide")).toBe(true);
    expect(tables[1].classList.contains("wide")).toBe(false);
    const cells = [...tables[0].querySelectorAll("tbody td.num")].map((c) => c.textContent);
    expect(cells).toEqual(["₹38,250\u00a0Cr", "₹21,480\u00a0Cr", "₹3,120\u00a0Cr", "₹412\u00a0Cr\u00a0loss", "−₹4,100\u00a0Cr", "₹9,850\u00a0Cr"]);
  });
  it("bad loans up wear the 'bad' tone, with their sign and words", () => {
    const { container } = draw(RESULTS);
    const npa = [...container.querySelectorAll(".ans-tile")].find((t) => t.textContent?.startsWith("Gross NPA"))!;
    expect(npa.querySelector(".ans-tile-ch.bad")?.textContent).toBe("+0.2\u00a0pp on a year earlier");
  });
});

describe("in the panel", () => {
  const ask = async (doc: unknown) => {
    ai.runs = [[{ type: "meta", limit: 100, used: 2, left: 98, resets: "2027-01-01", cached: false }, { type: "text", text: "Plain words of the answer." },
      { type: "done", disclaimer: "Information only, not investment advice.", sources: [], followups: ["An old follow-up?", "Another old one?"], doc }]];
    render(<MemoryRouter initialEntries={["/"]}><Assistant /></MemoryRouter>);
    act(() => { dispatchEvent(new Event(OPEN_AI)); });
    const box = screen.getByLabelText("Your question for FinLit AI");
    fireEvent.change(box, { target: { value: "How was Sindhu Bank's quarter?" } });
    await act(async () => { fireEvent.submit(box.closest("form")!); });
  };
  it("a document replaces the text, and its follow-ups become the chips", async () => {
    await ask(RESULTS);
    const doc = document.querySelector(".ans-doc")!;
    expect(doc.closest(".bub")?.textContent).not.toContain("Plain words of the answer.");
    expect(screen.getByRole("button", { name: /How is Sindhu Bank valued against its own history\?/ })).toBeTruthy();
    expect(screen.queryByRole("button", { name: /An old follow-up\?/ })).toBeNull();
  });
  it("a document that fails the contract leaves the text as it was", async () => {
    await ask({ v: 1, type: "results", blocks: [{ kind: "scope", company: "X" }] });
    expect(document.querySelector(".ans-doc")).toBeNull();
    expect(screen.getByText(/Plain words of the answer\./)).toBeTruthy();
  });
  it("no document (the switch off): the panel is as before", async () => {
    await ask(undefined);
    expect(document.querySelector(".ans-doc")).toBeNull();
    expect(screen.getByRole("button", { name: /An old follow-up\?/ })).toBeTruthy();
  });
  it("the document's own text is what copy and history keep (the server's to_text, sent as the answer's words)", () => {
    expect(docText(checkDoc(RESULTS).doc!).split("\n")[0]).toBe(RESULTS.blocks[0].kind === "verdict" ? (RESULTS.blocks[0] as { text: string }).text : "");
  });
});
