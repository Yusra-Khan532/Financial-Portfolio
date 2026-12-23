// @vitest-environment jsdom
// Task #867: the Answer check's set "Owner recheck": the recheck questions that need no member's own data, each answer graded by code against
// the recheck prompt's rule; the block shows each check's verdict, the fails with their reason, and the checks left to the owner. Made-up runs only.
import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { afterEach, expect, it, vi } from "vitest";
import { AnswerCheck, type CheckRun } from "./AnswerCheck";

const sent: unknown[][] = [];
const run = (id: number, qset: "fixed" | "recheck"): CheckRun =>
  ({ id, style: "v1", engine: "claude", qset, model: null, started_at: "2026-12-23T10:00:00Z", finished_at: "2026-12-23T10:03:00Z", started_by: "admin@example.com",
     questions: 9, done: 9, score: 80, status: "done", note: null });
const DATA: Record<string, unknown> = {
  "/api/admin/ask-check": { runs: [run(12, "recheck"), run(1, "fixed")], questions: 48, styleOn: "v1", gapSeconds: 12.5, engines: { claude: true },
    sets: { fixed: 48, bank: 102, recheck: 9 } },
  "/api/admin/ask-check/1": { run: run(1, "fixed"), answers: [] },
  "/api/admin/ask-check/12": { run: run(12, "recheck"), answers: [],
    recheck: { asked: 9, pass: 8, fail: 1, unmeasured: 0, byCheck: { "5": "FAIL", "14": "PASS", "9": "PASS" },
      fails: [{ qid: "R5", question: "What was HDFC Bank's latest net profit?", check: "5", why: "one amount at two scales: ₹19.5 billion and ₹195.1 billion" }],
      ownerOnly: ["f", "g", "f2", "e", "7"] } },
};
vi.mock("../../lib/api", async (orig) => ({ ...(await orig<typeof import("../../lib/api")>()),
  apiGet: async (p: string) => DATA[p], apiSend: async (...a: unknown[]) => { sent.push(a); return { id: 13, questions: 9, minutes: 2 }; } }));
vi.mock("../../lib/ui", async (orig) => ({ ...(await orig<typeof import("../../lib/ui")>()), useUI: () => ({ toast: () => {} }) }));
afterEach(() => { cleanup(); sent.length = 0; });

it("offers the recheck set, shows each check's verdict and the fails, and starts it when chosen", async () => {
  render(<QueryClientProvider client={new QueryClient()}><AnswerCheck /></QueryClientProvider>);
  expect(await screen.findByText(/Owner recheck \(#867\): the checks that need no member data \(9\)/)).toBeTruthy();
  expect(await screen.findByText(/8 of 9 answers pass, 1 fails/)).toBeTruthy();
  expect(screen.getByText(/one amount at two scales: ₹19.5 billion and ₹195.1 billion/)).toBeTruthy();
  expect(screen.getByText(/Left to the owner's signed-in check: f, g, f2, e, 7/)).toBeTruthy();
  expect(screen.getByText("5: FAIL")).toBeTruthy();
  fireEvent.change(screen.getByLabelText("Questions for the check"), { target: { value: "recheck" } });
  fireEvent.click(screen.getByText("Check today's answers (v1)"));
  await waitFor(() => expect(sent).toHaveLength(1));
  expect(sent[0]).toEqual(["POST", "/api/admin/ask-check", { style: "v1", engine: "claude", qset: "recheck" }]);
});
