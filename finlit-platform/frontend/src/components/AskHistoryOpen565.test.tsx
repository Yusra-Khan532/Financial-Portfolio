// @vitest-environment jsdom
// Task #565 (6 Dec 2026 head-to-head): "Clicking a past question in the FinLit AI History sidebar asks it again: a new answer is generated and one
// of the month's written answers is used up. It should open the saved conversation instead."
// These click History rows (the side list of the full window and the Chat History view) and count the calls that write an answer.
import { act, cleanup, fireEvent, render, screen, within } from "@testing-library/react";
import { MemoryRouter } from "react-router";
import { afterEach, beforeAll, describe, expect, it, vi } from "vitest";
import { NOT_KEPT } from "../lib/askChats";
import { Assistant, OPEN_AI } from "./Assistant";

const ai = vi.hoisted(() => ({ calls: [] as string[], runs: [] as unknown[][] }));
vi.mock("../lib/api", async (orig) => ({ ...(await orig<typeof import("../lib/api")>()), apiGet: async () => ({ fields: [], rows: [] }) }));
vi.mock("../lib/auth", async (orig) => ({ ...(await orig<typeof import("../lib/auth")>()), useAuth: () => ({ user: { id: "u1" }, plan: "basic" }) }));
vi.mock("../lib/askAi", async (orig) => ({ ...(await orig<typeof import("../lib/askAi")>()),
  useAskQuota: () => ({ data: { enabled: true, signedIn: true, limit: 300, used: 1, left: 299, resets: "2027-01-01" } }),
  askAi: async (q: string, _h: unknown, _s: unknown, on: (e: unknown) => void) => { ai.calls.push(q); (ai.runs.shift() ?? []).forEach(on); } }));
vi.mock("@tanstack/react-query", async (orig) => ({ ...(await orig<typeof import("@tanstack/react-query")>()), useQueryClient: () => ({ invalidateQueries: async () => {} }) }));
beforeAll(() => { Element.prototype.scrollIntoView = () => {}; });
afterEach(() => { cleanup(); ai.calls = []; ai.runs = []; try { localStorage.clear(); } catch { /* none */ } });

const Q1 = "Why did the Nifty fall this week compared with last month?";
const A1 = "The Nifty 50 fell 2.1% this week, led by banks and IT.";
const Q2 = "And how did the midcap index do over the same week?";
const A2 = "The Nifty Midcap 150 fell 1.4% over the same week.";
const answer = (text: string) => [{ type: "meta", limit: 300, used: 2, left: 298, resets: "2027-01-01", cached: false }, { type: "text", text },
  { type: "done", disclaimer: "For information only, not investment advice.", sources: [] }];

function open(full: boolean) {
  try { localStorage.setItem("finlit-ai-full", full ? "1" : "0"); } catch { /* none */ }
  render(<MemoryRouter initialEntries={["/"]}><Assistant /></MemoryRouter>);
  act(() => { dispatchEvent(new Event(OPEN_AI)); });
}
async function ask(q: string) {
  const box = screen.getByLabelText("Your question for FinLit AI");
  fireEvent.change(box, { target: { value: q } });
  await act(async () => { fireEvent.submit(box.closest("form")!); });
}
const bubbles = () => [...document.querySelectorAll(".bub")].map((b) => (b.textContent || "").trim());
const newChat = async () => { await act(async () => { fireEvent.click(screen.getAllByTitle(/Start a new chat/)[0]); }); };

describe("task #565: a History click opens the saved conversation and sends nothing", () => {
  it("the side list: the whole conversation comes back as it was, at no cost", async () => {
    ai.runs = [answer(A1), answer(A2)];
    open(true);
    await ask(Q1);
    await ask(Q2);
    expect(ai.calls).toEqual([Q1, Q2]);
    await newChat();
    expect(bubbles()).toEqual([]);
    const side = screen.getByRole("list", { name: "Your recent questions" });
    await act(async () => { fireEvent.click(within(side).getByTitle(Q1)); });
    expect(ai.calls).toEqual([Q1, Q2]);                                         // nothing was sent: no new answer, nothing counted
    const b = bubbles();
    expect(b[0]).toContain(Q1); expect(b[1]).toContain(A1); expect(b[2]).toContain(Q2); expect(b[3]).toContain(A2);
    expect(b).toHaveLength(4);                                                   // the conversation once, not the question appended again
    expect((screen.getByLabelText("Your question for FinLit AI") as HTMLTextAreaElement).value).toBe("");
  });

  it("the Chat History view: same, and a follow-up continues that conversation", async () => {
    ai.runs = [answer(A1), answer(A2)];
    open(false);
    await ask(Q1);
    await newChat();
    await act(async () => { fireEvent.click(screen.getByRole("button", { name: /History/ })); });
    const list = screen.getByRole("list", { name: "Recent questions" });
    await act(async () => { fireEvent.click(within(list).getByText(Q1)); });
    expect(ai.calls).toEqual([Q1]);
    expect(bubbles()[1]).toContain(A1);
    await ask(Q2);                                                               // asked on purpose: this one is sent
    expect(ai.calls).toEqual([Q1, Q2]);
    expect(bubbles()).toHaveLength(4);
  });

  it("an answer not saved on this device is not asked again by the click: the question waits in the box until Send", async () => {
    try { localStorage.setItem("finlit-ai-recent", JSON.stringify([Q1])); } catch { /* none */ }
    ai.runs = [answer(A1)];
    open(true);
    const side = screen.getByRole("list", { name: "Your recent questions" });
    await act(async () => { fireEvent.click(within(side).getByTitle(Q1)); });
    expect(ai.calls).toEqual([]);
    expect(bubbles()[1]).toBe(NOT_KEPT);
    const box = screen.getByLabelText("Your question for FinLit AI") as HTMLTextAreaElement;
    expect(box.value).toBe(Q1);
    await act(async () => { fireEvent.submit(box.closest("form")!); });         // the member chooses to ask again
    expect(ai.calls).toEqual([Q1]);
    // and from now on that answer is saved: the next click opens it
    await newChat();
    await act(async () => { fireEvent.click(within(screen.getByRole("list", { name: "Your recent questions" })).getByTitle(Q1)); });
    expect(ai.calls).toEqual([Q1]);
    expect(bubbles().some((t) => t.includes(A1))).toBe(true);
  });

  it("a failed answer is not saved as the answer: its question still asks before sending again", async () => {
    ai.runs = [[{ type: "error", text: "FinLit AI could not finish this answer." }]];
    open(true);
    await ask(Q1);
    await newChat();
    await act(async () => { fireEvent.click(within(screen.getByRole("list", { name: "Your recent questions" })).getByTitle(Q1)); });
    expect(ai.calls).toEqual([Q1]);
    expect(bubbles()[1]).toBe(NOT_KEPT);
  });
});
