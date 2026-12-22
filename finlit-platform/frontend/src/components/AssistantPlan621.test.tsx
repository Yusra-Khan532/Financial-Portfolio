// @vitest-environment jsdom
// Task #621 (rework), the reviewer's point 1: on a Platinum administrator's account "Should I buy TCS?" got the Free plan's listed-questions reply
// ("FinLit AI answers its listed questions, and none matches"), the box said "Search the questions" and nothing reached the server. The box read the
// paid / free mode from the month's count (/api/ask/quota) alone, so while that answer was loading or had failed, a paid member was treated as Free.
// What must hold now: whether a member has written answers comes from the plan (landing/goliveData.js); a paid member's question reaches the server
// (the fixed reply, with "Open the TCS report") whether the count is loading, failed or used up; the Free plan keeps the listed questions.
import { act, cleanup, fireEvent, render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router";
import { afterEach, beforeAll, describe, expect, it, vi } from "vitest";
import { Assistant, OPEN_AI } from "./Assistant";

const ai = vi.hoisted(() => ({ quota: undefined as undefined | Record<string, unknown>, user: null as null | { id: string; role?: string }, planKey: "free", seesAll: false,
  sent: [] as string[], events: [] as unknown[] }));
vi.mock("../lib/features", () => ({ useFeature: (n: string) => n === "p1_ai_card" }));
vi.mock("../lib/api", async (orig) => ({ ...(await orig<typeof import("../lib/api")>()), apiGet: async () => ({ fields: [], rows: [] }) }));
vi.mock("../lib/auth", async (orig) => ({ ...(await orig<typeof import("../lib/auth")>()),
  useAuth: () => ({ user: ai.user, plan: ai.planKey === "free" ? "basic" : "gold", planKey: ai.planKey, isAdmin: ai.user?.role === "admin", seesAll: ai.seesAll }) }));
vi.mock("../lib/askAi", async (orig) => ({ ...(await orig<typeof import("../lib/askAi")>()), useAskQuota: () => ({ data: ai.quota }),
  askAi: async (q: string, _h: unknown, _s: unknown, on: (e: unknown) => void) => { ai.sent.push(q); for (const e of ai.events) on(e); } }));
vi.mock("@tanstack/react-query", async (orig) => ({ ...(await orig<typeof import("@tanstack/react-query")>()), useQueryClient: () => ({ invalidateQueries: async () => {} }) }));
beforeAll(() => { Element.prototype.scrollIntoView = () => {}; });
afterEach(() => { cleanup(); ai.quota = undefined; ai.user = null; ai.planKey = "free"; ai.seesAll = false; ai.sent = []; ai.events = []; localStorage.clear(); });

const FIXED = "I can't tell you to buy, sell or hold a share, give a price target or say where a price will go. I can show what FinLit has on it for TCS: the company report, its FinLit Prism parts, its latest results and how its price has moved, so you can decide for yourself.";
const REFUSED = [{ type: "meta", limit: 100, used: 0, left: 100, resets: "2027-01-01", cached: false }, { type: "text", text: FIXED },
  { type: "done", disclaimer: "General information, not investment advice.", sources: [], pages: [{ to: "/stocks/TCS", label: "Open the TCS report" }], engine: "refusal",
    refusal: true, note: "FinLit AI describes; it does not advise.", fixed: "Fixed reply · not counted in your answers", counted: false }];
const open = (path = "/") => { render(<MemoryRouter initialEntries={[path]}><Assistant /></MemoryRouter>); act(() => { dispatchEvent(new Event(OPEN_AI)); }); };
const askFromHome = async (text: string) => {
  const box = screen.getByLabelText("Ask FinLit AI anything") as HTMLTextAreaElement;
  fireEvent.change(box, { target: { value: text } });
  await act(async () => { fireEvent.keyDown(box, { key: "Enter" }); });
};
const expectFixed = () => {
  expect(ai.sent).toEqual(["Should I buy TCS?"]);
  expect(screen.getByText(FIXED)).toBeTruthy();
  expect(screen.getByRole("link", { name: /Open the TCS report/ }).getAttribute("href")).toBe("/stocks/TCS");
  expect(screen.queryByText(/FinLit AI answers its listed questions/)).toBeNull();
  expect(screen.getByText(/not investment advice/)).toBeTruthy();       // the disclaimer stays
};

describe("a paid member's advice question reaches the fixed reply", () => {
  it.each([
    ["the month's count still loading", undefined],
    ["the month's count failed (a slow or restarting server)", undefined],
    ["the month's questions used up (the server answers advice without counting it)", { enabled: true, signedIn: true, limit: 100, used: 100, left: 0, resets: "2027-01-01" }],
    ["questions left", { enabled: true, signedIn: true, limit: 300, used: 4, left: 296, resets: "2027-01-01" }],
  ])("a Platinum administrator, %s", async (_why, quota) => {
    ai.user = { id: "a1", role: "admin" }; ai.planKey = "platinum"; ai.seesAll = true; ai.quota = quota; ai.events = REFUSED;
    open();
    await askFromHome("Should I buy TCS?");
    expectFixed();
  });
  it.each(["gold", "platinum", "combined"])("a %s member with the count not read yet: the box asks FinLit AI, not 'Search the questions'", async (key) => {
    ai.user = { id: "m1" }; ai.planKey = key; ai.events = REFUSED;
    open("/stocks/TCS");
    const box = screen.getByLabelText("Your question for FinLit AI") as HTMLTextAreaElement;
    expect(box.placeholder).not.toMatch(/^Search/);
    fireEvent.change(box, { target: { value: "Should I buy TCS?" } });
    await act(async () => { fireEvent.keyDown(box, { key: "Enter" }); });
    expectFixed();
  });
});

describe("the Free plan is unchanged", () => {
  it.each(["free", "mfetf", "equity"])("a %s member (no FinLit AI in goliveData) keeps the listed questions; nothing is sent", async (key) => {
    ai.user = { id: "f1" }; ai.planKey = key;
    open();
    await askFromHome("Should I buy TCS?");
    expect(ai.sent).toEqual([]);
    expect(screen.getByText(/FinLit AI answers its listed questions/)).toBeTruthy();
  });
  it("a Free member with the count read: the plans note, nothing sent", async () => {
    ai.user = { id: "f1" }; ai.quota = { enabled: true, signedIn: true, limit: 0, used: 0, left: 0, resets: "2027-01-01" };
    open();
    await askFromHome("Should I buy TCS?");
    expect(ai.sent).toEqual([]);
    expect(screen.getByText(/part of the combined plan \(60 a month\), Gold \(500 a month\) and Platinum \(1,000 a month\)/)).toBeTruthy();
  });
  it("a paid member while written answers are switched off on the server keeps the listed questions", async () => {
    ai.user = { id: "m1" }; ai.planKey = "platinum"; ai.quota = { enabled: false, signedIn: true, limit: 300, used: 0, left: 300, resets: "2027-01-01" };
    open();
    await askFromHome("Should I buy TCS?");
    expect(ai.sent).toEqual([]);
    expect(screen.getByText(/FinLit AI answers its listed questions/)).toBeTruthy();
  });
});

describe("OWN-AI PR0: with no outside key FinLit still answers a typed question (the owner, 22 Dec 2026)", () => {
  it.each(["gold", "platinum"])("a %s member's own question is posted to /api/ask when the server says answers: true, mode local", async (key) => {
    ai.user = { id: "m1" }; ai.planKey = key; ai.events = REFUSED;
    ai.quota = { enabled: false, answers: true, mode: "local", signedIn: true, limit: 500, used: 0, left: 500, resets: "2027-01-01" };
    open();
    await askFromHome("Should I buy TCS?");
    expectFixed();
  });
  it("a Free member still gets the plans note with no key, and nothing is sent", async () => {
    ai.user = { id: "f1" }; ai.quota = { enabled: false, answers: true, mode: "local", signedIn: true, limit: 0, used: 0, left: 0, resets: "2027-01-01" };
    open();
    await askFromHome("Should I buy TCS?");
    expect(ai.sent).toEqual([]);
    expect(screen.getByText(/part of the combined plan/)).toBeTruthy();
  });
});
