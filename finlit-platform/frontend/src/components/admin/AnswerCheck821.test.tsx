// @vitest-environment jsdom
// Task #821 (FinLit AI plan D9, the learning loop): the Answer check's set "What members missed": the bank questions nearest to members'
// thumbs-downs and unanswered questions, started like the bank's test set, its score shown in its own block. Made-up runs only.
import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { afterEach, expect, it, vi } from "vitest";
import { AnswerCheck, type CheckRun } from "./AnswerCheck";

const sent: unknown[][] = [];
const run = (id: number, qset: "fixed" | "members"): CheckRun =>
  ({ id, style: "v1", engine: "claude", qset, model: null, started_at: "2026-12-18T10:00:00Z", finished_at: null, started_by: "admin@example.com", questions: 7, done: 7,
     score: 66, status: "done", note: null });
const DATA: Record<string, unknown> = {
  "/api/admin/ask-check": { runs: [run(9, "members"), run(1, "fixed")], questions: 48, styleOn: "v1", gapSeconds: 12.5, engines: { claude: true }, sets: { fixed: 48, bank: 102, members: 7 } },
  "/api/admin/ask-check/1": { run: run(1, "fixed"), answers: [] },
  "/api/admin/ask-check/9": { run: run(9, "members"), answers: [], breakdown: { overall: { n: 7, score: 66 }, byIntent: {}, byBucket: {}, review: [] } },
};
vi.mock("../../lib/api", async (orig) => ({ ...(await orig<typeof import("../../lib/api")>()),
  apiGet: async (p: string) => DATA[p], apiSend: async (...a: unknown[]) => { sent.push(a); return { id: 10, questions: 7, minutes: 2 }; } }));
vi.mock("../../lib/ui", async (orig) => ({ ...(await orig<typeof import("../../lib/ui")>()), useUI: () => ({ toast: () => {} }) }));
afterEach(() => { cleanup(); sent.length = 0; });

it("offers the members' set with its size, shows its last score and starts it when chosen", async () => {
  render(<QueryClientProvider client={new QueryClient()}><AnswerCheck /></QueryClientProvider>);
  expect(await screen.findByText(/What members missed: the nearest bank questions \(7\)/)).toBeTruthy();
  expect(await screen.findByText(/66 out of 100 over 7 questions/)).toBeTruthy();
  expect(screen.getByText(/never a member's words/)).toBeTruthy();
  fireEvent.change(screen.getByLabelText("Questions for the check"), { target: { value: "members" } });
  fireEvent.click(screen.getByText("Check today's answers (v1)"));
  await waitFor(() => expect(sent).toHaveLength(1));
  expect(sent[0]).toEqual(["POST", "/api/admin/ask-check", { style: "v1", engine: "claude", qset: "members" }]);
});
