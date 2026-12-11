// @vitest-environment jsdom
// Console > FinLit AI: the answer check (the founder, 25 Nov 2026). Runs in each style, side by side, and the switch to v2 only recommended when v2 is
// at least 3 points better with no more advice-like or failed answers.
import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { afterEach, describe, expect, it, vi } from "vitest";
import { AnswerCheck, engineLines, factLine, verdict, type CheckAnswer, type CheckRun } from "./AnswerCheck";

const sent: unknown[][] = [];
const run = (id: number, style: "v1" | "v2", score: number, status: CheckRun["status"] = "done"): CheckRun =>
  ({ id, style, started_at: "2026-11-25T10:00:00Z", finished_at: null, started_by: "admin@example.com", questions: 2, done: 2, score, status, note: null });
const ans = (qid: string, score: number, advice = false, answer = "An answer [FinLit, FY2026]."): CheckAnswer =>
  ({ qid, question: qid === "a" ? "How is TCS doing?" : "Should I buy ITC?", kind: "company", answer, score, seconds: 4, tokens_in: 100, tokens_out: 50, error: null,
     checks: { fixed: { score, notes: advice ? ["reads like advice"] : [], advice, problems: [] }, grade: { direct: 5, specific: 4, clear: 5, why: "fine" } } });
const DATA: Record<string, unknown> = {
  "/api/admin/ask-check": { runs: [run(2, "v2", 86), run(1, "v1", 72)], questions: 48, styleOn: "v1", gapSeconds: 12.5 },
  "/api/admin/ask-check/1": { run: run(1, "v1", 72), answers: [ans("a", 70), ans("b", 74)] },
  "/api/admin/ask-check/2": { run: run(2, "v2", 86), answers: [ans("a", 90, false, "TCS grew 6% [FinLit, FY2026]."), ans("b", 82)] },
};
vi.mock("../../lib/api", async (orig) => ({ ...(await orig<typeof import("../../lib/api")>()),
  apiGet: async (p: string) => DATA[p], apiSend: async (...a: unknown[]) => { sent.push(a); return { id: 3, questions: 48, minutes: 10 }; } }));
vi.mock("../../lib/ui", async (orig) => ({ ...(await orig<typeof import("../../lib/ui")>()), useUI: () => ({ toast: () => {} }) }));
afterEach(() => { cleanup(); sent.length = 0; });

const show = () => render(<QueryClientProvider client={new QueryClient()}><AnswerCheck /></QueryClientProvider>);

describe("the verdict", () => {
  const one = (score: number, answers: CheckAnswer[]) => ({ run: run(1, "v1", score), answers });
  it("recommends v2 only when it is 3 points better with no more advice or failures", () => {
    expect(verdict(one(72, [ans("a", 70)]), one(86, [ans("a", 90)]))?.better).toBe(true);
    expect(verdict(one(72, [ans("a", 70)]), one(74, [ans("a", 74)]))?.better).toBe(false);
    expect(verdict(one(72, [ans("a", 70)]), one(90, [ans("a", 90, true)]))?.better).toBe(false);   // more advice-like answers
    expect(verdict(undefined, one(90, []))).toBeNull();
  });
});

describe("Claude against ChatGPT", () => {
  it("compares the latest finished run of each engine, per style", () => {
    const r = (id: number, style: "v1" | "v2", engine: "claude" | "openai", score: number, status: CheckRun["status"] = "done"): CheckRun =>
      ({ ...run(id, style, score, status), engine, model: engine === "claude" ? "claude-haiku-5-5" : "gpt-6-luna" });
    expect(engineLines([r(4, "v2", "openai", 80), r(3, "v2", "claude", 84), r(2, "v1", "claude", 70)]))
      .toEqual(["v2: Claude 84 (claude-haiku-5-5) against ChatGPT 80 (gpt-6-luna), Claude ahead by 4.0."]);
    expect(engineLines([r(5, "v2", "openai", 90, "running"), r(3, "v2", "claude", 84)])).toEqual([]);   // a run still going is not compared
    expect(engineLines([run(1, "v1", 70)])).toEqual([]);                                                // older runs (no engine) count as Claude
  });
  it("compares Perplexity with Claude too (the owner, 7 Dec 2026)", () => {
    const p = (id: number, engine: "claude" | "openai" | "perplexity", score: number): CheckRun =>
      ({ ...run(id, "v2", score, "done"), engine, model: engine === "perplexity" ? "perplexity/sonar" : engine === "claude" ? "claude-haiku-5-5" : "gpt-6-luna" });
    expect(engineLines([p(6, "perplexity", 86), p(4, "openai", 80), p(3, "claude", 84)])).toEqual([
      "v2: Claude 84 (claude-haiku-5-5) against ChatGPT 80 (gpt-6-luna), Claude ahead by 4.0.",
      "v2: Claude 84 (claude-haiku-5-5) against Perplexity 86 (perplexity/sonar), Perplexity ahead by 2.0."]);
  });
});

describe("Console > FinLit AI", () => {
  it("shows both styles side by side with the change, and the answers on a click", async () => {
    show();
    expect(await screen.findByText(/v2 scores 86 against 72 \(\+14\.0\)/)).toBeTruthy();
    expect(screen.getByText("Today's answers (v1)", { selector: "b" })).toBeTruthy();
    expect(screen.getAllByText("+20.0").length).toBe(1);
    fireEvent.click(screen.getByRole("button", { name: "How is TCS doing?" }));
    expect(screen.getByText("TCS grew 6% [FinLit, FY2026].")).toBeTruthy();
    expect(screen.getAllByText(/Grade: direct 5\/5/).length).toBe(2);
  });
  it("starts a run and turns the switch", async () => {
    show();
    fireEvent.click(await screen.findByRole("button", { name: "Check the new shape (v2)" }));
    await waitFor(() => expect(sent).toContainEqual(["POST", "/api/admin/ask-check", { style: "v2", engine: "claude" }]));
    fireEvent.change(screen.getByRole("combobox", { name: "Engine for the check" }), { target: { value: "openai" } });
    fireEvent.click(screen.getByRole("button", { name: "Check today's answers (v1)" }));
    await waitFor(() => expect(sent).toContainEqual(["POST", "/api/admin/ask-check", { style: "v1", engine: "openai" }]));
    fireEvent.click(screen.getByRole("button", { name: "Switch members to v2" }));
    await waitFor(() => expect(sent).toContainEqual(["PUT", "/api/admin/features/ask_answer_v2", { enabled: true }]));
  });
});

describe("the correctness sets (task #617)", () => {
  it("says the share right and partly right", () => {
    expect(factLine({ overall: { n: 60, correctPct: 71.7, partialPct: 5, score: 74.2 }, byKind: {} }))
      .toBe("71.7% right, 5% partly right, over 60 questions (score 74.2 of 100)");
    expect(factLine(undefined)).toBe("not run yet");
  });
});
