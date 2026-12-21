// @vitest-environment jsdom
// Task #771 (FinLit AI B7, the owner 18 Dec 2026: "I don't want any kind of ways that our model fails … our model didn't answer"): the panel is
// never left blank and never at a dead end: every error offers "Ask again" (except a plan the member does not have, which links the plans), a
// "done" with no words says so with "Ask again", an answer from FinLit's own data says so under it, a Free member's one links the plans, and an
// answer withdrawn as advice whose facts the server added does not fetch the key figures a second time.
import { act, cleanup, fireEvent, render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router";
import { afterEach, beforeAll, describe, expect, it, vi } from "vitest";
import { Assistant, OPEN_AI, WITHDRAWN_START } from "./Assistant";
import { AskRefused, EMPTY_ANSWER, canRetry, fallbackLabel } from "../lib/askAi";

const ai = vi.hoisted(() => ({ runs: [] as unknown[][], sent: [] as string[], refuse: null as unknown, gets: [] as string[] }));
vi.mock("../lib/api", async (orig) => ({ ...(await orig<typeof import("../lib/api")>()),
  apiGet: async (path: string) => { ai.gets.push(path); return { fields: [], rows: [["RELIANCE", "Reliance Industries Ltd", null, 1]] }; } }));
vi.mock("../lib/auth", async (orig) => ({ ...(await orig<typeof import("../lib/auth")>()), useAuth: () => ({ user: { id: "u1" } }) }));
vi.mock("../lib/askAi", async (orig) => ({ ...(await orig<typeof import("../lib/askAi")>()),
  useAskQuota: () => ({ data: { enabled: true, signedIn: true, limit: 50, used: 1, left: 49, resets: "2026-12-01" } }),
  askAi: async (q: string, _h: unknown, _s: unknown, on: (e: unknown) => void) => {
    ai.sent.push(q);
    if (ai.refuse) { const r = ai.refuse; ai.refuse = null; throw r; }
    (ai.runs.shift() ?? []).forEach(on);
  } }));
vi.mock("@tanstack/react-query", async (orig) => ({ ...(await orig<typeof import("@tanstack/react-query")>()), useQueryClient: () => ({ invalidateQueries: async () => {} }) }));
beforeAll(() => { Element.prototype.scrollIntoView = () => {}; });
afterEach(() => { cleanup(); ai.runs = []; ai.sent = []; ai.refuse = null; ai.gets = []; });

const open = (path = "/") => {
  render(<MemoryRouter initialEntries={[path]}><Assistant /></MemoryRouter>);
  act(() => { dispatchEvent(new Event(OPEN_AI)); });
};
const typeAndSend = async (text: string) => {
  const box = screen.getByLabelText("Your question for FinLit AI");
  fireEvent.change(box, { target: { value: text } });
  await act(async () => { fireEvent.submit(box.closest("form")!); });
};
const Q = "What does the cement industry's capacity look like across the large makers this year?";
const DISC = "Information only, not investment advice.";

describe("the pure rules (task #771)", () => {
  it("every error can be asked again except a missing plan; the data rungs are named", () => {
    for (const c of ["busy", "unavailable", "failed", "refused", "slow", "empty", "interrupted", "timeout", "rate_limited", undefined]) expect(canRetry(c)).toBe(true);
    expect(canRetry("plan_required")).toBe(false);
    expect(fallbackLabel("data")).toBe("From FinLit's data · no written answer");
    expect(fallbackLabel("have")).toBe("What FinLit has on this · no written answer");
    expect(fallbackLabel("own")).toBe("Written by FinLit's own model from FinLit's data · every figure checked");   // task #814 part 2 (F6)
    expect(fallbackLabel("standin")).toBeUndefined();
  });
});

describe("the panel is never blank and never a dead end (task #771)", () => {
  it("a done with no words says so and offers Ask again, which asks the same question", async () => {
    ai.runs = [[{ type: "done", disclaimer: DISC, sources: [] }], [{ type: "text", text: "Cement capacity is about 690 MT." }, { type: "done", disclaimer: DISC, sources: [] }]];
    open();
    await typeAndSend(Q);
    expect(screen.getByText(EMPTY_ANSWER)).toBeTruthy();
    await act(async () => { fireEvent.click(screen.getByRole("button", { name: "Ask again" })); });
    expect(ai.sent).toEqual([Q, Q]);
    expect(screen.getByText("Cement capacity is about 690 MT.")).toBeTruthy();
  });

  it("an error with no text still shows words, with Ask again", async () => {
    ai.runs = [[{ type: "error", code: "failed", text: "" }]];
    open();
    await typeAndSend(Q);
    expect(screen.getByText(EMPTY_ANSWER)).toBeTruthy();
    expect(screen.getByRole("button", { name: "Ask again" })).toBeTruthy();
  });

  it("a request the server refused (not a plan) offers Ask again; a missing plan links the plans instead", async () => {
    ai.refuse = new AskRefused(429, "rate_limited", "Too many attempts. Please wait and try again.", {});
    open();
    await typeAndSend(Q);
    expect(screen.getByText("Too many attempts. Please wait and try again.")).toBeTruthy();
    expect(screen.getByRole("button", { name: "Ask again" })).toBeTruthy();
    cleanup();
    ai.refuse = new AskRefused(403, "plan_required", "AI summaries are part of every paid plan.", {});
    open();
    await typeAndSend(Q);
    expect(screen.queryByRole("button", { name: "Ask again" })).toBeNull();
    expect(screen.getByRole("link", { name: /See the plans/ })).toBeTruthy();
  });

  it("an answer from FinLit's own data says so under it; a Free member's links the plans", async () => {
    ai.runs = [[{ type: "text", text: "Here is what FinLit's own data shows on this:\n- Cement capacity 690 MT (FinLit Learn)" },
      { type: "done", disclaimer: DISC, sources: [], engine: "finlit-data", fallback: "data", reason: "free_plan", counted: false, upgrade: true }]];
    open();
    await typeAndSend(Q);
    expect(screen.getByText("From FinLit's data · no written answer")).toBeTruthy();
    expect(screen.getByRole("link", { name: /See the plans/ })).toBeTruthy();
    expect(screen.queryByRole("button", { name: "Ask again" })).toBeNull();      // an answer, not an error
  });

  it("a withdrawn answer whose facts the server added does not fetch the key figures again", async () => {
    const text = `${WITHDRAWN_START} …\n\nThe figures FinLit read for this question, to judge for yourself:\n- P/E 41.4x`;
    ai.runs = [[{ type: "meta", limit: 50, used: 2, left: 48, resets: "2027-01-01", cached: false, subject: { kind: "company", id: "RELIANCE" } },
      { type: "text", text }, { type: "done", disclaimer: DISC, sources: [], facts: true }]];
    open("/stocks/reliance");
    const before = ai.gets.length;
    await typeAndSend(Q);
    expect(screen.getByText(/to judge for yourself/)).toBeTruthy();
    expect(ai.gets.slice(before).filter((p) => /valuation|returns|stocks\/RELIANCE/i.test(p))).toEqual([]);
  });
});
