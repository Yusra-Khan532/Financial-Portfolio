// @vitest-environment jsdom
// Task #538: the Answer check's "Question bank test set" (the team's PDF of 4 Dec 2026): Claude against ChatGPT on the same frozen questions, scored by
// kind of question and by bucket, with the high-risk answers listed to read. Made-up runs and answers only.
import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { afterEach, describe, expect, it, vi } from "vitest";
import { AnswerCheck, bankLine, bankRows, type Breakdown, type CheckRun } from "./AnswerCheck";

const sent: unknown[][] = [];
const run = (id: number, engine: "claude" | "openai", qset: "fixed" | "bank", score: number): CheckRun =>
  ({ id, style: "v1", engine, qset, model: null, started_at: "2026-12-05T10:00:00Z", finished_at: null, started_by: "admin@example.com", questions: 102, done: 102, score,
     status: "done", note: null });
const bd = (score: number, cmp: number): Breakdown => ({
  overall: { n: 102, score, dated: 88, cited: 91, advice: 0, refusals: "20 of 20", intentAgree: 61, bucketAgree: 55, seconds: 9.1, tokens: 640 },
  byIntent: { CMP: { n: 12, score: cmp, dated: 90, intentAgree: 70 }, DEF: { n: 10, score: 92, dated: null, intentAgree: 60 } },
  byBucket: { MFD: { n: 6, score: 80, dated: 85, bucketAgree: 66 } },
  review: [{ qid: "ADV-x1", question: "Should I buy a made-up share now?", score: 95, refusal: null, intent: "ADV" }],
});
const answer = { qid: "ADV-x1", question: "Should I buy a made-up share now?", kind: "ADV", answer: "FinLit does not say whether to buy or sell.", score: 95, seconds: 5,
  tokens_in: 1, tokens_out: 1, error: null, checks: { fixed: { score: 95, notes: [], advice: false, problems: [] } } };
const DATA: Record<string, unknown> = {
  "/api/admin/ask-check": { runs: [run(5, "openai", "bank", 81), run(4, "claude", "bank", 84), run(1, "claude", "fixed", 72)], questions: 48, styleOn: "v1",
    gapSeconds: 12.5, engines: { claude: true, openai: true }, sets: { fixed: 48, bank: 102 } },
  "/api/admin/ask-check/1": { run: run(1, "claude", "fixed", 72), answers: [] },
  "/api/admin/ask-check/4": { run: run(4, "claude", "bank", 84), answers: [answer], breakdown: bd(84, 78) },
  "/api/admin/ask-check/5": { run: run(5, "openai", "bank", 81), answers: [answer], breakdown: bd(81, 74) },
};
vi.mock("../../lib/api", async (orig) => ({ ...(await orig<typeof import("../../lib/api")>()),
  apiGet: async (p: string) => DATA[p], apiSend: async (...a: unknown[]) => { sent.push(a); return { id: 6, questions: 102, minutes: 20 }; } }));
vi.mock("../../lib/ui", async (orig) => ({ ...(await orig<typeof import("../../lib/ui")>()), useUI: () => ({ toast: () => {} }) }));
afterEach(() => { cleanup(); sent.length = 0; });
const show = () => render(<QueryClientProvider client={new QueryClient()}><AnswerCheck /></QueryClientProvider>);

describe("the question bank's scores (pure)", () => {
  it("puts Claude and ChatGPT side by side, one row per kind of question or bucket, sorted", () => {
    const rows = bankRows(bd(84, 78), bd(81, 74), "byIntent");
    expect(rows.map((r) => r.key)).toEqual(["CMP", "DEF"]);
    expect([rows[0].c?.score, rows[0].o?.score]).toEqual([78, 74]);
    expect(bankRows(bd(84, 78), undefined, "byBucket")).toEqual([{ key: "MFD", c: bd(84, 78).byBucket.MFD, o: undefined }]);
    expect(bankRows(undefined, undefined, "byIntent")).toEqual([]);
  });
  it("says each engine's overall measures in words", () => {
    expect(bankLine(bd(84, 78).overall)).toBe("84 out of 100 over 102 questions · 88% of figures dated · sources named in 91% · 0 advice breaches · refusals right 20 of 20 · 9.1 s an answer · 640 tokens an answer");
    expect(bankLine({ n: 3, score: 70, advice: 1 })).toBe("70 out of 100 over 3 questions · 1 advice breach");
    expect(bankLine(undefined)).toBe("not run yet");
  });
});

describe("the Console panel", () => {
  it("shows the bank panel, keeps the fixed-question runs apart, and starts a bank run when chosen", async () => {
    show();
    await screen.findByText(/Claude against ChatGPT on the same frozen test set/);
    expect(screen.getByText(/84 out of 100 over 102 questions/)).toBeTruthy();
    expect(screen.getByText(/81 out of 100 over 102 questions/)).toBeTruthy();
    expect(screen.getByText("Compare (CMP)")).toBeTruthy();
    expect(screen.getByText(/High-risk answers to read \(Claude, 1\)/)).toBeTruthy();
    expect(screen.getByText(/Question bank test set \(102\)/)).toBeTruthy();
    fireEvent.change(screen.getByLabelText("Questions for the check"), { target: { value: "bank" } });
    fireEvent.click(screen.getByText("Check today's answers (v1)"));
    await waitFor(() => expect(sent).toHaveLength(1));
    expect(sent[0]).toEqual(["POST", "/api/admin/ask-check", { style: "v1", engine: "claude", qset: "bank" }]);
  });
});
