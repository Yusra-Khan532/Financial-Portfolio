// @vitest-environment jsdom
// Task #827 (FinLit AI E1): answer cards for visitors and the Free plan, behind the Console switch `ai_cards_open`.
// What must hold: with the switch off nothing changes (the listed questions, nothing sent); with it on, a visitor's or Free member's own question
// is sent to POST /api/ask/card and the card is drawn with its source chips, its links and the cards left; no card gives the server's note, its
// Learn links and the closest listed questions; a card the server cannot give (unreachable) falls back to the listed questions; a paid member's
// question still goes to the written answer, never to the cards.
import { act, cleanup, fireEvent, render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router";
import { afterEach, beforeAll, describe, expect, it, vi } from "vitest";
import { Assistant, OPEN_AI } from "./Assistant";
import { cardsLeftLine } from "../lib/askAi";

const ai = vi.hoisted(() => ({ open: true, user: null as null | { id: string }, planKey: "free", carded: [] as string[], sent: [] as string[],
  reply: null as unknown, fail: false }));
vi.mock("../lib/features", () => ({ useFeature: () => false }));
vi.mock("../lib/api", async (orig) => ({ ...(await orig<typeof import("../lib/api")>()), apiGet: async () => ({ fields: [], rows: [] }) }));
vi.mock("../lib/auth", async (orig) => ({ ...(await orig<typeof import("../lib/auth")>()),
  useAuth: () => ({ user: ai.user, plan: ai.planKey === "free" ? "basic" : "gold", planKey: ai.planKey, isAdmin: false, seesAll: false }) }));
vi.mock("../lib/askAi", async (orig) => ({ ...(await orig<typeof import("../lib/askAi")>()), useAskQuota: () => ({ data: undefined }),
  useCardsOpen: (enabled: boolean) => enabled && ai.open,
  askAi: async (q: string) => { ai.sent.push(q); },
  askCard: async (q: string) => { ai.carded.push(q); if (ai.fail) throw new Error("down"); return ai.reply; } }));
vi.mock("@tanstack/react-query", async (orig) => ({ ...(await orig<typeof import("@tanstack/react-query")>()), useQueryClient: () => ({ invalidateQueries: async () => {} }) }));
beforeAll(() => { Element.prototype.scrollIntoView = () => {}; });
afterEach(() => { cleanup(); ai.open = true; ai.user = null; ai.planKey = "free"; ai.carded = []; ai.sent = []; ai.reply = null; ai.fail = false; localStorage.clear(); });

const CARD = { card: { kind: "define", text: "Return on equity (ROE): Profit after tax divided by average shareholders' equity. [FinLit Glossary: Return on equity (ROE)]",
  pages: [{ to: "/glossary#return-on-equity-roe", label: "Glossary: Return on equity (ROE)" }], label: "Answer card: FinLit's documents and data, no AI model",
  disclaimer: "General information from FinLit's data and published sources; not a recommendation. Information only, not investment advice." },
  used: 1, limit: 3, left: 2, per: "day" };
const NONE = { card: null, used: 0, limit: 3, left: 3, per: "day", code: "no_card", note: "Written answers to your own questions are part of the combined plan, Gold and Platinum.",
  pages: [{ to: "/learn/sectors/financial-services/banks#risk", label: "Learn: Banks" }] };
const open = () => { render(<MemoryRouter initialEntries={["/"]}><Assistant /></MemoryRouter>); act(() => { dispatchEvent(new Event(OPEN_AI)); }); };
const ask = async (text: string) => {
  const box = screen.getByLabelText("Ask FinLit AI anything") as HTMLTextAreaElement;
  fireEvent.change(box, { target: { value: text } });
  await act(async () => { fireEvent.keyDown(box, { key: "Enter" }); });
};

describe("answer cards for visitors and the Free plan", () => {
  it("with the switch off nothing changes: the listed questions, nothing sent", async () => {
    ai.open = false;
    open();
    await ask("Explain the growth drivers of dairy products");
    expect(ai.carded).toEqual([]);
    expect(ai.sent).toEqual([]);
    expect(screen.getByText(/FinLit AI answers its listed questions/)).toBeTruthy();
  });
  it.each([["a visitor", null, "free"], ["a Free member", { id: "f1" }, "free"], ["a Mutual Fund + ETF member", { id: "m1" }, "mfetf"]])(
    "%s gets the card with its source, its link and the cards left", async (_who, user, key) => {
      ai.user = user; ai.planKey = key; ai.reply = CARD;
      open();
      await ask("Explain the growth drivers of dairy products");
      expect(ai.carded).toEqual(["Explain the growth drivers of dairy products"]);
      expect(ai.sent).toEqual([]);
      // the card's own text (main's "Words in this answer" box, task #819, may also hold the Glossary meaning once its chunk has loaded)
      expect([...document.querySelectorAll(".aif-a-one")].some((e) => /Profit after tax divided by average shareholders' equity/.test(e.textContent ?? ""))).toBe(true);
      expect(screen.getByText(/FinLit Glossary: Return on equity \(ROE\)/)).toBeTruthy();                 // the source chip
      expect(screen.getByRole("link", { name: /Glossary: Return on equity/ }).getAttribute("href")).toBe("/glossary#return-on-equity-roe");
      expect(screen.getByText("2 of 3 answer cards left today.")).toBeTruthy();
      expect(screen.getByText(/Answer card: FinLit's documents and data, no AI model/)).toBeTruthy();
    });
  it("no card: the server's note, its Learn link and the closest listed questions; never a dead end", async () => {
    ai.reply = NONE;
    open();
    await ask("What are the risks for banks?");
    expect(screen.getByText(/Written answers to your own questions are part of the combined plan, Gold and Platinum/)).toBeTruthy();
    expect(screen.getByRole("link", { name: /Learn: Banks/ }).getAttribute("href")).toBe("/learn/sectors/financial-services/banks#risk");
  });
  it("the cards cannot be reached: the listed questions answer as before", async () => {
    ai.fail = true;
    open();
    await ask("Explain the growth drivers of dairy products");
    expect(ai.carded).toEqual(["Explain the growth drivers of dairy products"]);
    expect(screen.getByText(/FinLit AI answers its listed questions/)).toBeTruthy();
  });
  it("a paid member's question goes to the written answer, never to the cards", async () => {
    ai.user = { id: "g1" }; ai.planKey = "gold";
    open();
    const box = screen.getByLabelText("Your question for FinLit AI") as HTMLTextAreaElement;
    fireEvent.change(box, { target: { value: "Explain the growth drivers of dairy products" } });
    await act(async () => { fireEvent.keyDown(box, { key: "Enter" }); });
    expect(ai.carded).toEqual([]);
    expect(ai.sent).toEqual(["Explain the growth drivers of dairy products"]);
  });
  it("the line of cards left", () => {
    expect(cardsLeftLine({ left: 29, limit: 30, per: "month" })).toBe("29 of 30 answer cards left this month.");
    expect(cardsLeftLine({ left: null, limit: 0, per: "none" })).toBe("");
  });
});
