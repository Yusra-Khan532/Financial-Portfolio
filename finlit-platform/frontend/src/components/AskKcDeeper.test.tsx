// @vitest-environment jsdom
// The Knowledge Centre list under a FinLit AI answer (the coordinator, 27 Dec 2026): carried in /api/ask's own "done" event (ask/deeper_stream.py).
import { act, cleanup, fireEvent, render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router";
import { afterEach, beforeAll, describe, expect, it, vi } from "vitest";
import type { AskTurn } from "../lib/askAi";
import { Assistant, OPEN_AI } from "./Assistant";

const ai = vi.hoisted(() => ({ calls: [] as { q: string; history: AskTurn[]; opts: { fresh?: boolean; depth?: string } }[], runs: [] as unknown[][] }));
vi.mock("../lib/api", async (orig) => ({ ...(await orig<typeof import("../lib/api")>()), apiGet: async () => ({ fields: [], rows: [] }) }));
vi.mock("../lib/auth", async (orig) => ({ ...(await orig<typeof import("../lib/auth")>()), useAuth: () => ({ user: { id: "u1" }, plan: "gold" }) }));
vi.mock("../lib/askAi", async (orig) => ({ ...(await orig<typeof import("../lib/askAi")>()),
  useAskQuota: () => ({ data: { enabled: true, signedIn: true, limit: 100, used: 1, left: 99, resets: "2026-12-01" } }),
  askAi: async (q: string, history: AskTurn[], _s: unknown, on: (e: unknown) => void, _sig: unknown, _t: unknown, opts: { fresh?: boolean; depth?: string }) => {
    ai.calls.push({ q, history, opts }); (ai.runs.shift() ?? []).forEach(on); } }));
vi.mock("@tanstack/react-query", async (orig) => ({ ...(await orig<typeof import("@tanstack/react-query")>()), useQueryClient: () => ({ invalidateQueries: async () => {} }) }));
beforeAll(() => { Element.prototype.scrollIntoView = () => {}; });
afterEach(() => { cleanup(); ai.calls = []; ai.runs = []; try { localStorage.clear(); } catch { /* none */ } });

const open = () => { render(<MemoryRouter initialEntries={["/stocks/reliance"]}><Assistant /></MemoryRouter>); act(() => { dispatchEvent(new Event(OPEN_AI)); }); };
const askIt = async (q: string) => {
  const box = screen.getByLabelText("Your question for FinLit AI");
  fireEvent.change(box, { target: { value: q } });
  await act(async () => { fireEvent.submit(box.closest("form")!); });
};

describe("the Knowledge Centre list under an answer (27 Dec 2026)", () => {
  it("comes in the answer's own done event, apart from the answer, and makes no request of its own", async () => {
    ai.runs = [[{ type: "text", text: "An index fund follows an index." }, { type: "done", disclaimer: "Information only, not investment advice.", sources: [],
      go_deeper: [{ doc_id: "K057", title: "Index Funds", question: "What is an index fund?", as_of: "2026-12-26", link: "/learn/knowledge/mutual-funds/index-funds#faq" }] }]];
    open();
    await askIt("What is an index fund?");
    const row = document.querySelector(".aif-kc-deeper")!;
    expect(row.textContent).toContain("In the Knowledge Centre");
    const link = screen.getByRole("link", { name: /Index Funds › What is an index fund\? · 26 Dec 2026/ });
    expect(link.getAttribute("href")).toBe("/learn/knowledge/mutual-funds/index-funds#faq");
  });
  it("shows nothing when the done event carries no list", async () => {
    ai.runs = [[{ type: "text", text: "An answer." }, { type: "done", disclaimer: "Information only, not investment advice.", sources: [] }]];
    open();
    await askIt("What is an index fund?");
    expect(document.querySelector(".aif-kc-deeper")).toBeNull();
  });
});
