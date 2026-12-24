// @vitest-environment jsdom
// The qualitative answer shape (the owner, 24 Dec 2026): the follow-up questions an answer brings (done.followups for a written answer,
// card.followups for an answer card) stand as chips under the latest answer only; one tap asks the question the same way as typing it; a refusal
// never shows them; an answer without them shows none.
import { act, cleanup, fireEvent, render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router";
import { afterEach, beforeAll, describe, expect, it, vi } from "vitest";
import { Assistant, OPEN_AI } from "./Assistant";
import type { AskEvent } from "../lib/askAi";

const ai = vi.hoisted(() => ({ user: null as null | { id: string }, planKey: "free", carded: [] as string[], sent: [] as string[],
  reply: null as unknown, events: [] as unknown[] }));
vi.mock("../lib/features", () => ({ useFeature: () => false }));
vi.mock("../lib/api", async (orig) => ({ ...(await orig<typeof import("../lib/api")>()), apiGet: async () => ({ fields: [], rows: [] }) }));
vi.mock("../lib/auth", async (orig) => ({ ...(await orig<typeof import("../lib/auth")>()),
  useAuth: () => ({ user: ai.user, plan: ai.planKey === "free" ? "basic" : "gold", planKey: ai.planKey, isAdmin: false, seesAll: false }) }));
vi.mock("../lib/askAi", async (orig) => ({ ...(await orig<typeof import("../lib/askAi")>()), useAskQuota: () => ({ data: undefined }),
  useCardsOpen: (enabled: boolean) => enabled,
  askAi: async (q: string, _h: unknown, _s: unknown, on: (e: AskEvent) => void) => { ai.sent.push(q); for (const e of ai.events) on(e as AskEvent); },
  askCard: async (q: string) => { ai.carded.push(q); return ai.reply; } }));
vi.mock("@tanstack/react-query", async (orig) => ({ ...(await orig<typeof import("@tanstack/react-query")>()), useQueryClient: () => ({ invalidateQueries: async () => {} }) }));
beforeAll(() => { Element.prototype.scrollIntoView = () => {}; });
afterEach(() => { cleanup(); ai.user = null; ai.planKey = "free"; ai.carded = []; ai.sent = []; ai.reply = null; ai.events = []; localStorage.clear(); });

const FU = ["How did Infosys's operating margin change in Q2 FY27?", "How does Infosys's revenue growth compare with TCS's?"];
const TEXT = "Infosys's revenue grew 8.6% in Q2 FY27 (Jul to Sep 2026) on a year earlier, to ₹44,490 Cr. [results filing, FinLit results page]\n\n" +
  "1. What it means\n- The company sold 8.6% more in the quarter than a year earlier.\n\n2. Context\n- It ranks third among IT companies that have declared. [results filing, FinLit results page]";
const CARD = (followups?: unknown) => ({ card: { kind: "group_results", text: TEXT, pages: [], label: "Answer card: FinLit's documents and data, no AI model",
  disclaimer: "General information; not a recommendation.", ...(followups ? { followups } : {}) }, used: 1, limit: 3, left: 2, per: "day" });
const open = () => { render(<MemoryRouter initialEntries={["/"]}><Assistant /></MemoryRouter>); act(() => { dispatchEvent(new Event(OPEN_AI)); }); };
const type = async (label: string, text: string) => {
  const box = screen.getByLabelText(label) as HTMLTextAreaElement;
  fireEvent.change(box, { target: { value: text } });
  await act(async () => { fireEvent.keyDown(box, { key: "Enter" }); });
};

describe("follow-up chips under the latest answer", () => {
  it("an answer card's follow-ups are chips; a tap asks the question as typed", async () => {
    ai.reply = CARD(FU);
    open();
    await type("Ask FinLit AI anything", "How fast did Infosys's revenue grow last quarter?");
    expect(screen.getByRole("group", { name: "You could ask next" })).toBeTruthy();
    // the sections of the shape are drawn as the answer's numbered sections
    expect(screen.getAllByText(/What it means/).length).toBeGreaterThan(0);
    expect(screen.getAllByText(/^\s*(?:2\.\s*)?Context\s*$/).length).toBeGreaterThan(0);
    await act(async () => { fireEvent.click(screen.getByRole("button", { name: FU[1] })); });
    expect(ai.carded).toEqual(["How fast did Infosys's revenue grow last quarter?", FU[1]]);
  });

  it("only the latest answer keeps its chips", async () => {
    ai.reply = CARD(FU);
    open();
    await type("Ask FinLit AI anything", "How fast did Infosys's revenue grow last quarter?");
    ai.reply = CARD(["What is operating margin?", "How is operating margin worked out?"]);
    await type("Search the listed questions", "Explain the growth drivers of dairy products");
    expect(ai.carded).toHaveLength(2);
    expect(screen.getAllByRole("group", { name: "You could ask next" })).toHaveLength(1);
    expect(screen.queryByRole("button", { name: FU[0] })).toBeNull();
    expect(screen.getByRole("button", { name: "What is operating margin?" })).toBeTruthy();
  });

  it("a written answer's done.followups are chips too", async () => {
    ai.user = { id: "g1" }; ai.planKey = "gold";
    ai.events = [{ type: "text", text: TEXT }, { type: "done", disclaimer: "d", sources: [], followups: FU }];
    open();
    await type("Your question for FinLit AI", "How fast did Infosys's revenue grow last quarter?");
    expect(screen.getByRole("button", { name: FU[0] })).toBeTruthy();
    ai.events = [{ type: "text", text: "Infosys's operating margin was 21.0% in Q2 FY27. [results filing]" }, { type: "done", disclaimer: "d", sources: [] }];
    await act(async () => { fireEvent.click(screen.getByRole("button", { name: FU[0] })); });
    expect(ai.sent).toEqual(["How fast did Infosys's revenue grow last quarter?", FU[0]]);
    expect(screen.queryByRole("group", { name: "You could ask next" })).toBeNull();          // the new answer brought none
  });

  it("a refusal never shows chips, and malformed follow-ups are dropped", async () => {
    ai.user = { id: "g1" }; ai.planKey = "gold";
    ai.events = [{ type: "text", text: "I can't tell you to buy, sell or hold a share." }, { type: "done", disclaimer: "d", sources: [], refusal: true, followups: FU }];
    open();
    await type("Your question for FinLit AI", "Should I buy Infosys?");
    expect(screen.queryByRole("group", { name: "You could ask next" })).toBeNull();
    ai.events = [{ type: "text", text: TEXT }, { type: "done", disclaimer: "d", sources: [], followups: ["no question mark", 7, null] }];
    await type("Your question for FinLit AI", "How fast did Infosys's revenue grow?");
    expect(screen.queryByRole("group", { name: "You could ask next" })).toBeNull();
  });
});
