// @vitest-environment jsdom
// Task #551: "Summarise my portfolio (SWOT)" sits next to "What's new in my holdings?" under "Try asking" for a member with written answers, and a tap
// sends it to FinLit AI as typed (the server answers it from the member's cached summary, without the model). A visitor does not see it.
import { act, cleanup, fireEvent, render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router";
import { afterEach, beforeAll, describe, expect, it, vi } from "vitest";
import { Assistant, OPEN_AI, SWOT_Q, WHATS_NEW_Q } from "./Assistant";

const ai = vi.hoisted(() => ({ asked: [] as string[], user: { id: "u1" } as { id: string } | null,
  quota: { enabled: true, signedIn: true, limit: 50, used: 1, left: 49, resets: "2026-12-01" } as Record<string, unknown> }));
vi.mock("../lib/api", async (orig) => ({ ...(await orig<typeof import("../lib/api")>()), apiGet: async () => ({ fields: [], rows: [] }) }));
vi.mock("../lib/auth", async (orig) => ({ ...(await orig<typeof import("../lib/auth")>()), useAuth: () => ({ user: ai.user, plan: ai.user ? "silver" : null }) }));
vi.mock("../lib/askAi", async (orig) => ({ ...(await orig<typeof import("../lib/askAi")>()),
  useAskQuota: () => ({ data: ai.quota }),
  askAi: async (q: string, _h: unknown, _s: unknown, on: (e: unknown) => void) => {
    ai.asked.push(q);
    [{ type: "text", text: "**A well-spread list, but two funds hold mostly the same stocks.**" }, { type: "done", disclaimer: "General information, not investment advice.", sources: [] }].forEach(on);
  } }));
vi.mock("@tanstack/react-query", async (orig) => ({ ...(await orig<typeof import("@tanstack/react-query")>()), useQueryClient: () => ({ invalidateQueries: async () => {} }) }));
beforeAll(() => { Element.prototype.scrollIntoView = () => {}; });
afterEach(() => { cleanup(); ai.asked = []; ai.user = { id: "u1" }; ai.quota = { enabled: true, signedIn: true, limit: 50, used: 1, left: 49, resets: "2026-12-01" }; });

const open = () => {
  render(<MemoryRouter initialEntries={["/"]}><Assistant /></MemoryRouter>);
  act(() => { dispatchEvent(new Event(OPEN_AI)); });
};
const chips = () => [...(document.querySelector(".aif-try") as HTMLElement).querySelectorAll("button")].map((b) => b.textContent);

describe("Summarise my portfolio (SWOT) in FinLit AI (task #551)", () => {
  it("is offered right after What's new in my holdings?, and asks FinLit AI as typed", async () => {
    open();
    expect(SWOT_Q).toBe("Summarise my portfolio (SWOT)");
    expect(chips().slice(0, 2)).toEqual([WHATS_NEW_Q, SWOT_Q]);
    await act(async () => { fireEvent.click(screen.getByRole("button", { name: SWOT_Q })); });
    expect(ai.asked).toEqual([SWOT_Q]);
    expect(document.body.textContent).toContain("A well-spread list, but two funds hold mostly the same stocks.");
  });
  it("is not offered to a visitor", () => {
    ai.user = null;
    ai.quota = { enabled: true, signedIn: false };
    open();
    expect(screen.queryByRole("button", { name: SWOT_Q })).toBeNull();
  });
});
