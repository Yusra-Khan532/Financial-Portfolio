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
import { checkDoc } from "../../lib/answerDoc";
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
    expect(kinds).toEqual(["verdict", "scope", "keyfigures", "table", "twosides", "chart", "howtoread", "watch", "sources"]);
    expect(container.querySelector(".ans-verdict")?.textContent).toBe("HDFC Bank's net profit rose 5.6% to ₹20,700\u00a0crore in the Sep 2026 quarter. The core lending income grew, but costs grew faster than income.");
  });
  it("never a placeholder, never a web address in the drawn text", () => {
    for (const d of [HDFC, IDEA, BANK]) {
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
    const np = rows.find((r) => r.querySelector("th")?.textContent === "Net profit")!;
    expect([...np.querySelectorAll("td.n")].map((c) => c.textContent)).toEqual(["loss of ₹5,975\u00a0crore", "loss of ₹5,524\u00a0crore", "loss wider by ₹451\u00a0crore"]);
    expect(np.nextElementSibling?.classList.contains("ans-mrow")).toBe(true);
    expect(np.nextElementSibling?.textContent).toBe(np.querySelector("td.m")?.textContent);
  });
  it("on a phone the lowest-priority figure column waits for a wide answer; the name and kept figures stay together", () => {
    const { container } = draw(HDFC);
    const heads = [...container.querySelectorAll(".ans-tbl thead th")].map((h) => `${h.textContent}:${h.className}`);
    expect(heads).toEqual(["Measure:", "Sep 2026:n", "Sep 2025:n wide-only", "Change:n", "What it means:m"]);
  });
  it("two sides: a short side's reason as a quiet line, not a bullet", () => {
    const { container } = draw(BANK);
    const empty = container.querySelector(".ans-side .ans-empty");
    expect(empty?.closest("li")).toBeNull();
    expect(empty?.textContent?.length).toBeGreaterThan(10);
  });
  it("a chart: its gaps stay gaps, the latest is marked with its value, its source number and note under it", () => {
    const { container } = draw(IDEA);
    const chart = container.querySelector(".ans-chart")!;
    const c = (IDEA.blocks.find((b) => b.kind === "chart") as { series: { values: (number | null)[] }[]; note?: string });
    expect(chart.querySelectorAll(".ans-bar").length).toBe(c.series[0].values.filter((v) => v != null).length);
    expect(chart.querySelectorAll(".ans-bar.on").length).toBe(1);
    expect(chart.querySelector(".ans-cap .ans-cn")?.textContent).toBe("1");
    if (c.note) expect(chart.textContent).toContain(c.note.slice(0, 30));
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
