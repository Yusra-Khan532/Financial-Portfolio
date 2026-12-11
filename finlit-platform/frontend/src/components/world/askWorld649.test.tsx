// @vitest-environment jsdom
// Global Desk Part 20 (task #649, docs/WORLD.md D121-D124): FinLit AI opened from a world page knows what it was opened about. A story's
// pre-answered questions answer at once (every plan, never counted, with the desk page they came from); a written question carries the
// subject's page so the server reads the desk first; a written answer that read the desk shows D5's fixed label. Harness as AskPage614.
import { act, cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { MemoryRouter } from "react-router";
import { afterEach, beforeAll, describe, expect, it, vi } from "vitest";
import type { AskTurn } from "../../lib/askAi";
import { Assistant, OPEN_AI } from "../Assistant";
import { askContext, clearAskContext, openAiAbout } from "../assistantEvents";
import { AskAboutStory, AskWorldBlock } from "./AskWorld";
import { ASK_NOTE, BLOCK_NOTE, aboutLine, pageForAsk, suggestedFor } from "../../lib/worldAsk";
import { LABEL_AI_NOT_REVIEWED, STRICT_ADVICE } from "../../lib/worldWording";

const QS = { storyId: 501, title: "Questions about this story", story: "OPEC+ agrees deeper output cuts", note: "Answered at once.", disclaimer: "Information only, not investment advice.",
  questions: [
    { id: "reach", q: "How does this story reach India?", a: "Crude oil: Strong match, through Input cost.", cite: { to: "/world/story/501", label: "Open the story on the Global Desk" } },
    { id: "evidence", q: "What is the evidence behind the impact card?", a: "Confidence: Medium.", label: "AI-assisted · not reviewed", cite: { to: "/world/story/501", label: "Open the story on the Global Desk" } },
  ] };
const ai = vi.hoisted(() => ({ calls: [] as { q: string; opts: { page?: string } }[], runs: [] as unknown[][], gets: [] as string[] }));
vi.mock("../../lib/api", async (orig) => ({ ...(await orig<typeof import("../../lib/api")>()),
  apiGet: async (p: string) => { ai.gets.push(p); return p.includes("/questions") ? QS : { fields: [], rows: [] }; } }));
vi.mock("../../lib/auth", async (orig) => ({ ...(await orig<typeof import("../../lib/auth")>()), useAuth: () => ({ user: { id: "u1" }, plan: "gold" }) }));
vi.mock("../../lib/askAi", async (orig) => ({ ...(await orig<typeof import("../../lib/askAi")>()),
  useAskQuota: () => ({ data: { enabled: true, signedIn: true, limit: 100, used: 1, left: 99, resets: "2026-12-01" } }),
  askAi: async (q: string, _h: AskTurn[], _s: unknown, on: (e: unknown) => void, _sig: unknown, _t: unknown, opts: { page?: string }) => {
    ai.calls.push({ q, opts }); (ai.runs.shift() ?? []).forEach(on); } }));
beforeAll(() => { Element.prototype.scrollIntoView = () => {}; });
afterEach(() => { cleanup(); clearAskContext(); ai.calls = []; ai.runs = []; ai.gets = []; try { localStorage.clear(); } catch { /* none */ } });

const wrap = (path: string, node: React.ReactNode) => (
  <QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}><MemoryRouter initialEntries={[path]}>{node}</MemoryRouter></QueryClientProvider>);

describe("the words (pure)", () => {
  it("names the subject and offers questions that describe, never advise", () => {
    expect(aboutLine({ kind: "story", label: "OPEC+ cuts" })).toBe("About this story: OPEC+ cuts");
    expect(aboutLine({ kind: "heat", label: "x" })).toBe("About sector heat from world events");
    for (const kind of ["story", "driver", "heat", "links"] as const) {
      const qs = suggestedFor({ kind, label: "Asian Paints" });
      expect(qs.length).toBeGreaterThanOrEqual(2);
      for (const q of qs) expect(STRICT_ADVICE.test(q)).toBe(false);
    }
    expect(STRICT_ADVICE.test(ASK_NOTE) || STRICT_ADVICE.test(BLOCK_NOTE)).toBe(false);
    expect(BLOCK_NOTE).toContain(LABEL_AI_NOT_REVIEWED);
  });
  it("sends the subject's page only while the reader stays where they opened it", () => {
    const c = { kind: "story" as const, id: "501", label: "x", page: "/world/story/501", from: "/world" };
    expect(pageForAsk(c, "/world")).toBe("/world/story/501");
    expect(pageForAsk(c, "/results")).toBe("/results");
    expect(pageForAsk(null, "/world/sectors")).toBe("/world/sectors");
  });
});

describe("Ask FinLit AI about this story (the reading pane)", () => {
  it("lists the story's pre-answered questions and opens the panel with the one picked", async () => {
    const opened = vi.fn();
    addEventListener(OPEN_AI, opened);
    render(wrap("/world", <AskAboutStory id={501} title="OPEC+ agrees deeper output cuts" />));
    expect(await screen.findByRole("button", { name: "How does this story reach India?" })).toBeTruthy();
    expect(ai.gets).toContain("/api/world/stories/501/questions");
    fireEvent.click(screen.getByRole("button", { name: "What is the evidence behind the impact card?" }));
    expect(opened).toHaveBeenCalledTimes(1);
    expect(askContext()).toMatchObject({ kind: "story", id: "501", page: "/world/story/501", from: "/world",
      answer: { q: "What is the evidence behind the impact card?", label: "AI-assisted · not reviewed" } });
    fireEvent.click(screen.getByRole("button", { name: "Ask your own question" }));
    expect(askContext()?.answer).toBeUndefined();
    removeEventListener(OPEN_AI, opened);
  });
});

describe("the panel, opened about a world subject", () => {
  it("shows the pre-answered question at once with its label and page, then sends the story's page with a written question", async () => {
    render(wrap("/world", <Assistant />));
    act(() => { openAiAbout({ kind: "story", id: "501", label: "OPEC+ agrees deeper output cuts", page: "/world/story/501", from: "/world",
      answer: { q: QS.questions[1].q, a: QS.questions[1].a, cite: QS.questions[1].cite, label: QS.questions[1].label } }); });
    expect(await screen.findByText("Confidence: Medium.")).toBeTruthy();
    expect(screen.getByText(LABEL_AI_NOT_REVIEWED)).toBeTruthy();
    expect(screen.getByRole("link", { name: /Open the story on the Global Desk/ }).getAttribute("href")).toBe("/world/story/501");
    expect(ai.calls).toEqual([]);                                             // answered at once: nothing written, nothing counted
    ai.runs.push([{ type: "meta", limit: 100, used: 2, left: 98, resets: "2026-12-01", cached: false }, { type: "text", text: "It reaches India through input cost." },
      { type: "done", disclaimer: "Information only, not investment advice.", sources: ["get_world_story"], pages: [{ to: "/world/story/501", label: "Global Desk story" }], label: LABEL_AI_NOT_REVIEWED }]);
    await act(async () => { fireEvent.change(screen.getAllByLabelText(/Ask FinLit AI anything|Your question for FinLit AI/)[0], { target: { value: "Which channel matters most here?" } }); });
    await act(async () => { fireEvent.submit(screen.getAllByLabelText(/Ask FinLit AI anything|Your question for FinLit AI/)[0].closest("form")!); });
    expect(ai.calls[0]).toMatchObject({ q: "Which channel matters most here?", opts: { page: "/world/story/501" } });
    await waitFor(() => expect(screen.getAllByText(LABEL_AI_NOT_REVIEWED).length).toBe(2));
  });
  it("lists the subject's questions on its start screen and can leave the subject", async () => {
    render(wrap("/world/sectors", <Assistant />));
    act(() => { openAiAbout({ kind: "heat", id: "heat", label: "Sector heat", page: "/world/sectors", from: "/world/sectors" }); });
    expect(await screen.findByText("About sector heat from world events")).toBeTruthy();
    expect(screen.getAllByRole("button", { name: suggestedFor({ kind: "heat", label: "" })[0] }).length).toBe(1);
    fireEvent.click(screen.getByRole("button", { name: "Back to all questions" }));
    await waitFor(() => expect(screen.queryByText("About sector heat from world events")).toBeNull());
  });
  it("keeps no subject on another page", async () => {
    render(wrap("/results", <Assistant />));
    act(() => { openAiAbout({ kind: "driver", id: "crude-oil", label: "Crude oil", page: "/world/drivers/crude-oil", from: "/world/drivers/crude-oil" }); });
    await act(async () => {});
    expect(screen.queryByText("About the driver: Crude oil")).toBeNull();
  });
});

describe("the block inside the panel", () => {
  it("answers a story's questions at once and sends the others to FinLit AI", async () => {
    const onAnswer = vi.fn(), onAsk = vi.fn(), onLeave = vi.fn();
    render(wrap("/world", <AskWorldBlock ctx={{ kind: "story", id: "501", label: "OPEC+", page: "/world/story/501", from: "/world" }} onAnswer={onAnswer} onAsk={onAsk} onLeave={onLeave} />));
    fireEvent.click(await screen.findByRole("button", { name: "How does this story reach India?" }));
    expect(onAnswer).toHaveBeenCalledWith(expect.objectContaining({ q: "How does this story reach India?", a: QS.questions[0].a }));
    fireEvent.click(screen.getByRole("button", { name: suggestedFor({ kind: "story", label: "" })[0] }));
    expect(onAsk).toHaveBeenCalledWith(suggestedFor({ kind: "story", label: "" })[0]);
  });
});
