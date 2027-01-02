// @vitest-environment jsdom
// Task #621, pack 07 (FinLit AI card), what must hold in the window:
// 1 "add one card under the greeting, above the ask box": FinLit AI can (5 lines, NEW) / It does not (4 lines), in the full window and the small one;
// 2 a question asking to buy, sell, hold, for a target or a price direction gets the fixed reply: the report linked, no "Go deeper", and the line
//   "Fixed reply · not counted in your answers" with "FinLit AI describes; it does not advise.";
// 3 the switch p1_ai_card off: the window exactly as before (no card, no line), and other answers as today.
import { act, cleanup, fireEvent, render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router";
import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { afterEach, beforeAll, describe, expect, it, vi } from "vitest";
import { Assistant, OPEN_AI } from "../../components/Assistant";
import { CAN, CANNOT, FIXED_LINE } from "./AiCard";

const ai = vi.hoisted(() => ({ quota: undefined as undefined | Record<string, unknown>, user: null as null | { id: string }, events: [] as unknown[], on: true }));
vi.mock("../../lib/features", () => ({ useFeature: (n: string) => n === "p1_ai_card" && ai.on }));
vi.mock("../../lib/api", async (orig) => ({ ...(await orig<typeof import("../../lib/api")>()), apiGet: async () => ({ fields: [], rows: [] }) }));
vi.mock("../../lib/auth", async (orig) => ({ ...(await orig<typeof import("../../lib/auth")>()), useAuth: () => ({ user: ai.user }) }));
vi.mock("../../lib/askAi", async (orig) => ({ ...(await orig<typeof import("../../lib/askAi")>()), useAskQuota: () => ({ data: ai.quota }),
  askAi: async (_q: string, _h: unknown, _s: unknown, on: (e: unknown) => void) => { for (const e of ai.events) on(e); } }));
vi.mock("@tanstack/react-query", async (orig) => ({ ...(await orig<typeof import("@tanstack/react-query")>()), useQueryClient: () => ({ invalidateQueries: async () => {} }) }));
beforeAll(() => { Element.prototype.scrollIntoView = () => {}; });
afterEach(() => { cleanup(); ai.quota = undefined; ai.user = null; ai.events = []; ai.on = true; localStorage.clear(); });

const member = () => { ai.user = { id: "u1" }; ai.quota = { enabled: true, signedIn: true, limit: 100, used: 0, left: 100, resets: "2027-01-01" }; };
const open = (path = "/stocks/TCS") => { render(<MemoryRouter initialEntries={[path]}><Assistant /></MemoryRouter>); act(() => { dispatchEvent(new Event(OPEN_AI)); }); };
const box = () => screen.getByLabelText("Your question for FinLit AI") as HTMLTextAreaElement;
const send = async (text: string) => { fireEvent.change(box(), { target: { value: text } }); await act(async () => { fireEvent.keyDown(box(), { key: "Enter" }); }); };
const FIXED = "I can't tell you to buy, sell or hold a share, give a price target or say where a price will go. I can show what FinLit has on it for TCS: the company report, its FinLit Prism parts, its latest results and how its price has moved, so you can decide for yourself.";
const REFUSED = [{ type: "meta", limit: 100, used: 0, left: 100, resets: "2027-01-01", cached: false }, { type: "text", text: FIXED },
  { type: "done", disclaimer: "General information, not investment advice.", sources: [], pages: [{ to: "/stocks/TCS", label: "Open the TCS report" }], engine: "refusal",
    refusal: true, note: "FinLit AI describes; it does not advise.", fixed: FIXED_LINE, counted: false }];

describe("the can / cannot card", () => {
  it("sits under the greeting and above the ask box, with the pack's words", () => {
    open("/");
    const card = screen.getByRole("note", { name: "What FinLit AI can and cannot do" });
    expect([...card.querySelectorAll("li")].map((l) => l.textContent)).toEqual([...CAN, ...CANNOT]);
    expect(card.textContent).toContain("FinLit AI can");
    expect(card.textContent).toContain("It does not");
    expect(card.querySelector(".p1-new")).toBeNull();   // task #660 (C10): its 14 days are over
    const hi = document.querySelector(".aif-hi")!, ask = screen.getByLabelText("Ask FinLit AI anything");
    expect(hi.compareDocumentPosition(card) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();        // after the greeting
    expect(card.compareDocumentPosition(ask) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();       // before the ask box
    expect(card.closest(".p1-root")!.getAttribute("data-p1")).toBe("ai");
  });
  it("is in the full window too, between the greeting and the ask box", () => {
    const src = readFileSync(resolve(__dirname, "../../components/Assistant.tsx"), "utf8");
    expect(src).toMatch(/Your investing &amp; market research assistant<\/p><\/div>\s*<AiCanCard \/>[^\n]*\n\s*\{askBox\}/);
    expect(src).toMatch(/How can I help you today\?<\/span><\/div>\s*<AiCanCard narrow \/>[^\n]*\n\s*\{askBox\}/);
  });
  it("is not there with the switch off: the window as before", () => {
    ai.on = false;
    open("/");
    expect(document.querySelector(".aif-hi")).toBeTruthy();
    expect(screen.queryByRole("note", { name: "What FinLit AI can and cannot do" })).toBeNull();
    expect(document.querySelector(".p1-root")).toBeNull();
  });
  it("never words advice as FinLit's own: buy, sell or hold appear only in what it does not do", () => {
    expect(CAN.join(" ")).not.toMatch(/\b(buy|sell|hold|target|best|recommend)/i);
    expect(CANNOT[0]).toBe("Tell you to buy, sell or hold");
  });
});

describe("the fixed reply", () => {
  it("links the company report, has no Go deeper, and says it was not counted", async () => {
    member();
    ai.events = REFUSED;
    open();
    await send("Should I buy TCS?");
    expect(screen.getByText(FIXED)).toBeTruthy();
    expect(screen.getByRole("link", { name: /Open the TCS report/ }).getAttribute("href")).toBe("/stocks/TCS");
    expect(screen.queryByRole("button", { name: /Go deeper/ })).toBeNull();
    const line = document.querySelector(".p1-fixed")!;
    expect(line.textContent).toBe("FinLit AI describes; it does not advise." + FIXED_LINE);
  });
  it("with the switch off the line is not drawn; an ordinary answer never has it", async () => {
    member();
    ai.on = false;
    ai.events = REFUSED;
    open();
    await send("Should I buy TCS?");
    expect(document.querySelector(".p1-fixed")).toBeNull();
    cleanup();
    ai.on = true;
    ai.events = [{ type: "text", text: "TCS's P/E is 24.1." }, { type: "done", disclaimer: "General information, not investment advice.", sources: [], level: "standard" }];
    open();
    await send("What is TCS's P/E?");
    expect(document.querySelector(".p1-fixed")).toBeNull();
    expect(screen.getByRole("button", { name: /Go deeper/ })).toBeTruthy();
  });
});
