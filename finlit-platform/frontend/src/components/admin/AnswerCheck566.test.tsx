// @vitest-environment jsdom
// Task #566: the Answer check's "Iris head-to-head" set (the 6 Dec 2026 head-to-head with Multibagg Iris): a pass, partial or fail per prompt next to
// that day's baseline, with the totals against FinLit's 7 / 9 / 10 and Iris's 12 / 9 / 5. Made-up runs and answers only.
import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { afterEach, describe, expect, it, vi } from "vitest";
import { AnswerCheck, irisLines, VERDICT, type CheckRun, type Iris } from "./AnswerCheck";

const sent: unknown[][] = [];
const run = (id: number, engine: "claude" | "openai", qset: "fixed" | "bank" | "iris", score: number): CheckRun =>
  ({ id, style: "v1", engine, qset, model: null, started_at: "2026-12-07T10:00:00Z", finished_at: null, started_by: "admin@example.com", questions: 2, done: 2, score,
     status: "done", note: null });
const IRIS: Iris = {
  prompts: [
    { qid: "Q5", question: "What is a made-up company's 5-year EPS CAGR?", group: "company", task: "#557", wording: "original", passIf: "9 to 10%, working shown",
      baseline: "fail", verdict: "pass", score: 86, notes: [], change: "better" },
    { qid: "T2", question: "Which made-up stocks saw fund ownership rise?", group: "market-wide", task: "#561", wording: "from the task text", passIf: null,
      baseline: "fail", verdict: "partial", score: 58, notes: ["no source named"], change: "better" },
  ],
  now: { pass: 1, partial: 1, fail: 0 }, baselineSame: { pass: 0, partial: 0, fail: 2 },
  baseline: { date: "2026-12-06", prompts: 26, finlit: { pass: 7, partial: 9, fail: 10 }, iris: { pass: 12, partial: 9, fail: 5 } },
  groups: {}, asked: 2, inFile: 13, inHeadToHead: 26, target: "Beat Iris's 12 passes.", rule: { pass: 75, partial: 45, note: "" }, better: 2, worse: 0,
};
const answer = (qid: string) => ({ qid, question: "q", kind: "CALC", answer: `A made-up answer for ${qid}.`, score: 86, seconds: 5, tokens_in: 1, tokens_out: 1, error: null,
  checks: { fixed: { score: 86, notes: [], advice: false, problems: [] } } });
const DATA: Record<string, unknown> = {
  "/api/admin/ask-check": { runs: [run(7, "claude", "iris", 72), run(1, "claude", "fixed", 70)], questions: 48, styleOn: "v1", gapSeconds: 12.5,
    engines: { claude: true, openai: true }, sets: { fixed: 48, bank: 102, iris: 13 } },
  "/api/admin/ask-check/1": { run: run(1, "claude", "fixed", 70), answers: [] },
  "/api/admin/ask-check/7": { run: run(7, "claude", "iris", 72), answers: [answer("Q5"), answer("T2")], iris: IRIS },
  "/api/admin/ask-check/8": { run: run(8, "claude", "iris", 72), answers: [answer("Q5"), answer("T2")],
    iris: { ...IRIS, handRead: { size: 20, sample: ["Q5"], read: 0, agree: 0, rate: null, disagree: [] } } },
};
vi.mock("../../lib/api", async (orig) => ({ ...(await orig<typeof import("../../lib/api")>()),
  apiGet: async (p: string) => DATA[p], apiSend: async (...a: unknown[]) => { sent.push(a); return { id: 8, questions: 13, minutes: 3 }; } }));
vi.mock("../../lib/ui", async (orig) => ({ ...(await orig<typeof import("../../lib/ui")>()), useUI: () => ({ toast: () => {} }) }));
afterEach(() => { cleanup(); sent.length = 0; });
const show = () => render(<QueryClientProvider client={new QueryClient()}><AnswerCheck /></QueryClientProvider>);

describe("the head-to-head totals (pure)", () => {
  it("puts this run against FinLit's baseline on the same prompts, and both against Iris", () => {
    expect(irisLines(IRIS)).toEqual([
      "This run: 1 pass, 1 partial, 0 fail over 2 prompts; on 2026-12-06 FinLit had 0 pass, 0 partial, 2 fail on the same prompts (2 better, 0 worse).",
      "Over all 26 prompts on 2026-12-06: FinLit 7 pass, 9 partial, 10 fail; Iris 12 pass, 9 partial, 5 fail.",
      "13 of the 26 prompts are in the set so far (the ones the fix tasks name); the rest are added when the team's file is in.",
    ]);
    expect(irisLines(undefined)).toEqual([]);
    expect(irisLines({ ...IRIS, inFile: 26 })).toHaveLength(2);
  });
  it("names the honest gaps apart (a 'FinLit does not hold...' reply: never a pass)", () => {
    expect(irisLines({ ...IRIS, gaps: { now: 3, bank: 2, m6: 0, groups: {} } })[1]).toBe(
      "3 more said FinLit does not hold the figure (2 more in the question bank): an honest gap, counted apart and never a pass.");
    expect(irisLines({ ...IRIS, gaps: { now: 0, bank: 0, m6: 0, groups: {} } })).toEqual(irisLines(IRIS));
    expect(VERDICT.gap).toBe("Honest gap");
  });
  it("counts the answers a card gave", () => {
    expect(irisLines({ ...IRIS, cards: { now: 1, bank: 2, m6: 0 } }).at(-1)).toBe("3 answered by an answer card first, as a member gets them (1 head-to-head, 2 question bank, 0 industry).");
    expect(irisLines({ ...IRIS, cards: { now: 0, bank: 0, m6: 0 } })).toEqual(irisLines(IRIS));
  });
  it("gives the hand-read agreement, or says it is not measured", () => {
    const h = { size: 20, sample: Array(20).fill("Q5"), read: 0, agree: 0, rate: null, disagree: [] };
    expect(irisLines({ ...IRIS, handRead: h }).at(-1)).toBe("Hand-read check: none of the 20 sampled answers read yet, so the grader's agreement is not measured for this run.");
    expect(irisLines({ ...IRIS, handRead: { ...h, read: 20, agree: 17, rate: 85 } }).at(-1)).toBe("Hand-read check: the grader agrees with a person on 17 of 20 sampled answers (85%).");
    expect(irisLines({ ...IRIS, handRead: { ...h, read: 20, agree: 17, rate: 85, local: 20 } }).at(-1)).toBe(
      "Hand-read check: the grader agrees with a person on 17 of 20 sampled answers (85%); 20 of the reads are local (a test database before the live run).");
  });
});

describe("the Console panel", () => {
  it("lets an administrator keep a hand verdict on a sampled answer", async () => {
    DATA["/api/admin/ask-check"] = { ...(DATA["/api/admin/ask-check"] as object), runs: [run(8, "claude", "iris", 72), run(1, "claude", "fixed", 70)] };
    try {
      show();
      await screen.findByText(/Iris head-to-head \(6 Dec 2026\)/);
      fireEvent.click(screen.getByText(/5-year EPS CAGR/));
      fireEvent.click(await screen.findByLabelText("Hand verdict: Fail"));
      await waitFor(() => expect(sent).toHaveLength(1));
      expect(sent[0]).toEqual(["POST", "/api/admin/ask-check/8/hand", { qid: "Q5", verdict: "fail" }]);
      fireEvent.click(screen.getByText(/made-up stocks saw fund ownership/));
      expect(screen.queryAllByLabelText("Hand verdict: Pass")).toHaveLength(0);      // T2 (now open, Q5 closed) is not in the sample: no buttons
    } finally {
      DATA["/api/admin/ask-check"] = { ...(DATA["/api/admin/ask-check"] as object), runs: [run(7, "claude", "iris", 72), run(1, "claude", "fixed", 70)] };
    }
  });
  it("shows each prompt's verdict next to 6 Dec, opens an answer, and starts an Iris run when chosen", async () => {
    show();
    await screen.findByText(/Iris head-to-head \(6 Dec 2026\)/);
    expect(screen.getByText(/Iris head-to-head, 6 Dec \(13\)/)).toBeTruthy();
    expect(screen.getByText("Pass").className).toBe("up");
    expect(screen.getByText("Partial").className).toBe("up");
    expect(screen.getAllByText("Fail")).toHaveLength(2);
    expect(screen.getByText(/Iris 12 pass, 9 partial, 5 fail/)).toBeTruthy();
    fireEvent.click(screen.getByText(/5-year EPS CAGR/));
    expect(screen.getByText("A made-up answer for Q5.")).toBeTruthy();
    expect(screen.getByText(/Passes if: 9 to 10%, working shown/)).toBeTruthy();
    expect(screen.getByText(/Iris head-to-head · Claude/)).toBeTruthy();
    fireEvent.change(screen.getByLabelText("Questions for the check"), { target: { value: "iris" } });
    fireEvent.click(screen.getByText("Check today's answers (v1)"));
    await waitFor(() => expect(sent).toHaveLength(1));
    expect(sent[0]).toEqual(["POST", "/api/admin/ask-check", { style: "v1", engine: "claude", qset: "iris" }]);
  });
});
