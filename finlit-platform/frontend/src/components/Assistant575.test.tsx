// @vitest-environment jsdom
// Task #575 (the founder's signed-in live test of 7 Dec 2026): the FinLit AI panel's Popular Questions listed the retired score's question
// ("What is the <retired score>?") first, and so did "Explore FinLit Tools", although the score was retired (task #283).
// What should happen: no list the panel offers names the retired score; a member who types the question still gets the retirement note.
import { act, cleanup, fireEvent, render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router";
import { afterEach, beforeAll, describe, expect, it, vi } from "vitest";
import { PLATFORM_QUESTIONS, writtenAnswer } from "../lib/askFlow";
import { searchListed } from "../lib/askAnswers";
import { SHOWN_STARTERS, STARTERS } from "../lib/questionBank";
import { RETIRED_SCORE_ANSWER, RETIRED_SCORE_NAME, asksRetiredScore } from "../lib/retiredScore";
import { Assistant, OPEN_AI } from "./Assistant";

vi.mock("../lib/api", async (orig) => ({ ...(await orig<typeof import("../lib/api")>()), apiGet: async () => ({ fields: [], rows: [] }) }));
vi.mock("../lib/auth", async (orig) => ({ ...(await orig<typeof import("../lib/auth")>()), useAuth: () => ({ user: { id: "u1" }, plan: "gold" }) }));
vi.mock("../lib/askAi", async (orig) => ({ ...(await orig<typeof import("../lib/askAi")>()),
  useAskQuota: () => ({ data: { enabled: true, signedIn: true, limit: 300, used: 1, left: 299, resets: "2027-01-01" } }), askAi: async () => {} }));
vi.mock("@tanstack/react-query", async (orig) => ({ ...(await orig<typeof import("@tanstack/react-query")>()), useQueryClient: () => ({ invalidateQueries: async () => {} }) }));
beforeAll(() => { Element.prototype.scrollIntoView = () => {}; });
afterEach(() => { cleanup(); try { localStorage.clear(); } catch { /* none */ } });

const RETIRED_Q = `What is the ${RETIRED_SCORE_NAME}?`;

function openFull() {
  try { localStorage.setItem("finlit-ai-full", "1"); } catch { /* none */ }
  render(<MemoryRouter initialEntries={["/"]}><Assistant /></MemoryRouter>);
  act(() => { dispatchEvent(new Event(OPEN_AI)); });
}

describe("task #575: the retired score is never offered", () => {
  it("Popular Questions shows four questions and none names the retired score", () => {
    openFull();
    const items = Array.from(document.querySelectorAll(".aif-pop li")).map((li) => li.textContent ?? "");
    expect(items).toHaveLength(4);
    expect(items.filter(asksRetiredScore)).toEqual([]);
    expect(items[0]).toBe("What does FinLit Prism describe?");
  });

  it("Explore FinLit Tools lists only what FinLit has now", () => {
    openFull();
    fireEvent.click(screen.getAllByText("Explore FinLit Tools")[0]);
    expect(screen.queryByText(RETIRED_Q)).toBeNull();
    expect(screen.getAllByText("What does FinLit Prism describe?").length).toBeGreaterThan(0);
    expect(PLATFORM_QUESTIONS.map((q) => q.text).filter(asksRetiredScore)).toEqual([]);
  });

  it("the shown starters and the typed suggestions never name it", () => {
    expect(SHOWN_STARTERS.filter((x) => asksRetiredScore(x.q))).toEqual([]);
    expect(SHOWN_STARTERS.length).toBe(STARTERS.length - 1);
    for (const typed of ["finlit", RETIRED_SCORE_NAME, "which finlit tools", "iq"])
      expect(searchListed(typed, null, 10, true).map((q) => q.text).filter(asksRetiredScore)).toEqual([]);
  });

  it("a member who types the question still gets the retirement note", () => {
    expect(writtenAnswer(RETIRED_Q)).toBe(RETIRED_SCORE_ANSWER);
  });
});
