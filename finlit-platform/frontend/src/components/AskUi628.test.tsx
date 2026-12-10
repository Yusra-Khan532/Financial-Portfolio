// @vitest-environment jsdom
// Task #628: the team's "FinLit AI Chatbot UI Issues" review of 8 Dec 2026 (14 issues). What the panel must do now:
// 1  scrolled up to read, a streaming answer never pulls the reader down (a "New answer" pill instead); a line being written waits for its end
// 2  the box is a growing text area of 1,000 characters (Enter asks, Shift+Enter is a new line) with a counter near the limit
// 3  bold only where it helps; the disclaimer once, in the footer;  5  one Sources line, the summary before a Brief table
// 8  one footer line with an (i) for the rest;  9  sources and the stance only once the answer is complete
// 12 a refusal is a sentence, with no "Go deeper", followed by the company's key figures;  10, 11, 14 and the tables: the CSS
import { act, cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter } from "react-router";
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { afterEach, beforeAll, describe, expect, it, vi } from "vitest";
import { AnswerText } from "./AnswerText";
import { Assistant, COUNT_FROM, MAX_Q, OPEN_AI, WITHDRAWN_START } from "./Assistant";

const ask = vi.fn(async (id: string, sym: string): Promise<{ text: string }> => ({ text: `${id} figures for ${sym}` }));
vi.mock("../lib/askAnswers", async (orig) => ({ ...(await orig<typeof import("../lib/askAnswers")>()), answerCompany: (id: string, sym: string) => ask(id, sym) }));
vi.mock("../lib/api", async (orig) => ({ ...(await orig<typeof import("../lib/api")>()), apiGet: async () => ({ fields: [], rows: [["RELIANCE", "Reliance Industries Ltd", null, 1]] }) }));
const ai = vi.hoisted(() => ({ quota: undefined as undefined | Record<string, unknown>, user: null as null | { id: string }, events: [] as unknown[], sent: [] as unknown[][],
  gate: null as null | Promise<void> }));
vi.mock("../lib/auth", async (orig) => ({ ...(await orig<typeof import("../lib/auth")>()), useAuth: () => ({ user: ai.user }) }));
vi.mock("../lib/askAi", async (orig) => ({ ...(await orig<typeof import("../lib/askAi")>()), useAskQuota: () => ({ data: ai.quota }),
  askAi: async (q: string, history: unknown, symbol: unknown, on: (e: unknown) => void) => {
    ai.sent.push([q, history, symbol]);
    for (const e of ai.events) { if (e === "PAUSE") await ai.gate; else on(e); }
  } }));
vi.mock("@tanstack/react-query", async (orig) => ({ ...(await orig<typeof import("@tanstack/react-query")>()), useQueryClient: () => ({ invalidateQueries: async () => {} }) }));
beforeAll(() => { Element.prototype.scrollIntoView = () => {}; });
afterEach(() => { cleanup(); ai.quota = undefined; ai.user = null; ai.events = []; ai.sent = []; ai.gate = null; ask.mockClear(); });

const member = () => { ai.user = { id: "u1" }; ai.quota = { enabled: true, signedIn: true, limit: 50, used: 12, left: 38, resets: "2026-12-01" }; };
const open = (path = "/stocks/reliance") => {
  const r = render(<MemoryRouter initialEntries={[path]}><Assistant /></MemoryRouter>);
  act(() => { dispatchEvent(new Event(OPEN_AI)); });
  return r;
};
const box = () => screen.getByLabelText("Your question for FinLit AI") as HTMLTextAreaElement;
const sendTyped = async (text: string) => {
  fireEvent.change(box(), { target: { value: text } });
  await act(async () => { fireEvent.keyDown(box(), { key: "Enter" }); });
};
const DONE = { type: "done", disclaimer: "Describes the company's financial health from its filings and prices; not a recommendation. Information only, not investment advice.", sources: [] };

describe("issue 2: the question box", () => {
  it("is a text area of 1,000 characters: Enter asks, Shift+Enter does not, and a counter shows near the limit", async () => {
    member();
    ai.events = [{ type: "text", text: "An answer." }, DONE];
    open();
    expect(box().tagName).toBe("TEXTAREA");
    expect(box().maxLength).toBe(MAX_Q);
    expect(MAX_Q).toBe(1000);
    fireEvent.change(box(), { target: { value: "x".repeat(COUNT_FROM - 1) } });
    expect(document.querySelector(".aif-count")).toBeNull();
    fireEvent.change(box(), { target: { value: "x".repeat(850) } });
    expect(document.querySelector(".aif-count")!.textContent).toBe("850 / 1000");
    fireEvent.change(box(), { target: { value: "x".repeat(1000) } });
    expect(document.querySelector(".aif-count")!.textContent).toBe("1000 of 1000 characters: the limit");
    fireEvent.change(box(), { target: { value: "first line" } });
    await act(async () => { fireEvent.keyDown(box(), { key: "Enter", shiftKey: true }); });
    expect(ai.sent).toEqual([]);
    const long = "Compare the five-year revenue growth, margins and return on equity of Reliance, and explain what drove each change; I want to understand it fully.";
    await sendTyped(long);
    expect(ai.sent[0][0]).toBe(long);                                     // never cut ("…I want to un")
  });
});

describe("issues 1, 3, 8, 9: the conversation while an answer streams", () => {
  it("scrolled up, new words do not move the reader: a New answer pill appears, and takes them to the end", async () => {
    member();
    let release = () => {};
    ai.gate = new Promise<void>((r) => { release = r; });
    ai.events = [{ type: "text", text: "First line of the answer.\n" }, "PAUSE", { type: "text", text: "Second line.\n" }, DONE];
    open();
    fireEvent.change(box(), { target: { value: "How did Reliance do?" } });
    act(() => { fireEvent.keyDown(box(), { key: "Enter" }); });
    await waitFor(() => expect(screen.getByText("First line of the answer.")).toBeTruthy());
    const body = document.querySelector(".ai-body") as HTMLElement;
    Object.defineProperty(body, "scrollHeight", { configurable: true, value: 2000 });
    Object.defineProperty(body, "clientHeight", { configurable: true, value: 400 });
    body.scrollTop = 200;
    fireEvent.scroll(body);                                                // the reader scrolls up
    await act(async () => { release(); await ai.gate; });
    await waitFor(() => expect(screen.getByRole("button", { name: /New answer/ })).toBeTruthy());
    body.scrollTo = vi.fn();
    fireEvent.click(screen.getByRole("button", { name: /New answer/ }));
    expect(screen.queryByRole("button", { name: /New answer/ })).toBeNull();
  });
  it("the disclaimer is said once, in the footer, with an (i) that opens the rest", async () => {
    member();
    ai.events = [{ type: "text", text: "Reliance's revenue rose 7%." }, DONE];
    open();
    await sendTyped("How did Reliance do?");
    expect(document.querySelectorAll(".aif-disc")).toHaveLength(0);         // not inside the answer
    const foot = document.querySelector(".aif-fdisc")!;
    expect(foot.getAttribute("title")).toBe(DONE.disclaimer);
    expect(foot.textContent).toBe("Information only, not investment advice.");   // the small panel: one short line
    const info = screen.getByRole("button", { name: "About FinLit AI's answers" });
    expect(info.getAttribute("aria-expanded")).toBe("false");
    fireEvent.click(info);
    expect(document.getElementById("aif-fpop")!.textContent).toContain(DONE.disclaimer);
  });
  it("the header keeps the company and drops the tagline (it was cut to “Your investing & m…”)", () => {
    open();
    expect(document.querySelector(".aif-title")!.textContent).not.toMatch(/Your investing/);
  });
});

describe("issue 12: a refusal", () => {
  it("is a sentence, not a one-item list, with no Go deeper, and the company's key figures follow from FinLit's data", async () => {
    member();
    const refusal = `${WITHDRAWN_START}, which FinLit does not give. Ask for the figures instead.`;
    ai.events = [{ type: "text", text: "You should buy" }, { type: "replace", text: refusal }, DONE];
    open();
    await sendTyped("Should I buy Reliance now?");
    expect(document.querySelector(".aif-a-one")!.textContent).toBe(refusal);
    expect(document.querySelector(".aif-a-one")!.closest(".aif-a")!.querySelector(".aif-a-pts")).toBeNull();
    expect(screen.queryByRole("button", { name: /Go deeper/ })).toBeNull();
    await waitFor(() => expect(screen.getByText(/RELIANCE's key figures from FinLit's data/)).toBeTruthy());
    expect(ask.mock.calls.map((c) => c[0])).toEqual(["C.6.Q22", "C.5.Q18"]);
    expect(document.querySelector(".aif-fdisc")!.getAttribute("title")).not.toMatch(/company's financial health/);
  });
});

describe("AnswerText (issues 1, 3, 4, 5, 9)", () => {
  it("while streaming, the line being written waits, and sources and the stance wait for the end", () => {
    const text = "Reliance grew.\nKey takeaways\n- Revenue rose 7% [results filing]\nSources: FinLit company pages, 8 Dec 2026\nStance: Mixed (growth)\nFinLit’s Prism is close: Reli";
    const { container, rerender } = render(<AnswerText text={text} streaming />);
    expect(container.textContent).not.toContain("Reli…");
    expect(container.textContent).not.toContain("is close: Reli");
    expect(container.querySelector(".aif-a-src")).toBeNull();
    expect(container.querySelector(".aif-a-st")).toBeNull();
    rerender(<AnswerText text={text + "ance is higher.\n"} />);
    expect(container.querySelector(".aif-a-src")).toBeTruthy();
  });
  it("a heading still being written is never drawn as a bullet (only the finished line shows)", () => {
    const { container } = render(<AnswerText text={"Lead line.\nKey take"} streaming />);
    expect([...container.querySelectorAll("li")].map((li) => li.textContent)).toEqual(["Lead line."]);
    expect(container.textContent).not.toContain("Key take");
  });
  it("prints a repeated Sources line once", () => {
    const { container } = render(<AnswerText text={"A line.\nAnother line.\nSources: FinLit company pages, 8 Dec 2026.\nSources: FinLit company pages, 8 Dec 2026"} />);
    expect(container.querySelectorAll(".aif-a-src")).toHaveLength(1);
  });
  it("puts the one-line summary before a table that came first (Brief mode)", () => {
    const t = "| Measure | Tata Motors | Maruti |\n|---|---|---|\n| P/E | 24.8× | 31.8× |\nTata Motors is lower than Maruti on valuation.\n- ROCE 24.7% against 15.2%.";
    const { container } = render(<AnswerText text={t} />);
    const lead = container.querySelector(".aif-a-lead")!, table = container.querySelector("table")!;
    expect(lead.textContent).toContain("Tata Motors is lower than Maruti");
    expect(lead.compareDocumentPosition(table) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();
  });
  it("bold: a whole bold sentence and bold dates read plain; an inline label stays bold, as the point's one emphasis", () => {
    const { container } = render(<AnswerText text={"**Revenue rose 7% to ₹2.4 L Cr on 17 Oct 2026, helped by retail.**\n- **Margins:** EBITDA margin was **18.2%** in **Q2 FY27**, against 17.1%."} />);
    const bold = [...container.querySelectorAll("b")].map((b) => b.textContent);
    expect(bold).not.toContain("Revenue rose 7% to ₹2.4 L Cr on 17 Oct 2026, helped by retail.");
    expect(bold).not.toContain("Q2 FY27");
    expect(bold).toContain("Margins:");
    expect(bold).not.toContain("18.2%");                                  // a point with a label has the label as its one emphasis
  });
  it("table cells carry their column's name for the stacked cards of a narrow panel", () => {
    const { container } = render(<AnswerText text={"Line.\n| Measure | TCS | Infosys |\n|---|---|---|\n| Revenue CAGR, 5 years | 10.1% | 11.2% |"} />);
    expect([...container.querySelectorAll("tbody td")].map((td) => td.getAttribute("data-label"))).toEqual(["TCS", "Infosys"]);
  });
});

describe("the CSS (issues 3, 4, 7, 8, 10, 11, 14)", () => {
  const css = readFileSync(join(__dirname, "..", "styles", "ask-ai.css"), "utf8");
  it("widens answers, keeps citations inline, stacks a table into cards in a narrow panel and left-aligns it", () => {
    expect(css).toMatch(/\.aif\.full \.bub\.bot:has\(\.aif-a\)\s*\{[^}]*max-width: 90%/);
    expect(css).toMatch(/\.aif \.aif-a-cite\s*\{[^}]*display: inline/);
    expect(css).toMatch(/@container aif-tbl \(max-width: 480px\)/);
    expect(css).toMatch(/td::before\s*\{[^}]*content: attr\(data-label\)/);
  });
  it("keeps New chat, History and the quota in every mode, the quota card in view, the page dimmed, and the topic cards 3 + 2", () => {
    expect(css).not.toMatch(/\.aif-new\s*\{\s*display:\s*none/);
    expect(css).not.toMatch(/\.aif-left\s*\{\s*display:\s*none/);
    expect(css).toMatch(/\.aif-side-ft\s*\{[^}]*position: sticky/);
    expect(css).toMatch(/\.aif-scrim\s*\{[^}]*backdrop-filter/);
    expect(css).toMatch(/grid-template-columns: repeat\(6, minmax\(0, 1fr\)\)/);
  });
});
