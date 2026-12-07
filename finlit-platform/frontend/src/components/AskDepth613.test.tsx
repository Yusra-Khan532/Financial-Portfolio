// @vitest-environment jsdom
// Task #613 (the owner, 7 Dec 2026: "remove the limit of answer content ... have proper strategies of answering level"): the member picks the answer
// level (Auto, Brief or Detailed; remembered on this device) and can ask "Go deeper" under an answer that was not already Detailed.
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

const answer = (text: string, level?: string) => [{ type: "text", text }, { type: "done", disclaimer: "Information only, not investment advice.", sources: [], ...(level ? { level } : {}) }];
const open = () => { render(<MemoryRouter initialEntries={["/stocks/reliance"]}><Assistant /></MemoryRouter>); act(() => { dispatchEvent(new Event(OPEN_AI)); }); };
const askIt = async (q: string) => {
  const box = screen.getByLabelText("Your question for FinLit AI");
  fireEvent.change(box, { target: { value: q } });
  await act(async () => { fireEvent.submit(box.closest("form")!); });
};

describe("the answer level (task #613)", () => {
  it("offers Auto, Brief and Detailed, Auto first; the choice goes with the question and is remembered", async () => {
    open();
    await askIt("How is Reliance doing?");
    const group = screen.getByRole("radiogroup", { name: "Answer length" });
    const radios = Array.from(group.querySelectorAll("[role=radio]")) as HTMLButtonElement[];
    expect(radios.map((r) => r.textContent)).toEqual(["Auto", "Brief", "Detailed"]);
    expect(radios[0].getAttribute("aria-checked")).toBe("true");
    expect(ai.calls[0].opts.depth).toBe("auto");
    fireEvent.click(radios[2]);
    expect(radios[2].getAttribute("aria-checked")).toBe("true");
    expect(localStorage.getItem("finlit-ai-depth")).toBe("deep");
    await askIt("And its debt?");
    expect(ai.calls[1].opts.depth).toBe("deep");
  });
  it("Go deeper asks the same question again at Detailed, with the answer so far, and is not offered under a Detailed answer", async () => {
    ai.runs = [answer("Reliance grew 8% in FY26.", "standard"), answer("1. Key takeaways\n- A full analysis.", "deep")];
    open();
    await askIt("How is Reliance doing?");
    const deeper = screen.getByRole("button", { name: /Go deeper/ });
    await act(async () => { fireEvent.click(deeper); });
    expect(ai.calls[1]).toMatchObject({ q: "How is Reliance doing?", opts: { fresh: true, depth: "deep" } });
    expect(ai.calls[1].history).toEqual([{ role: "user", content: "How is Reliance doing?" }, { role: "assistant", content: "Reliance grew 8% in FY26." }]);
    expect(screen.getAllByRole("button", { name: /Go deeper/ })).toHaveLength(1);             // only under the first (Standard) answer
  });
  it("an answer with no level (an older server) shows no Go deeper", async () => {
    ai.runs = [answer("P/E is price over earnings.")];
    open();
    await askIt("What is P/E?");
    expect(screen.queryByRole("button", { name: /Go deeper/ })).toBeNull();
  });
});

describe("a Detailed answer's key takeaways (task #613)", () => {
  it("draws the unnumbered Key takeaways heading as its own highlighted section, before the numbered ones", async () => {
    const { AnswerText } = await import("./AnswerText");
    const text = ["Reliance is growing on Jio and retail.", "Key takeaways", "- Revenue rose 7.1% [FinLit company page, 7 Dec 2026]",
      "- Net debt fell [presentation, 17 Oct 2026, p.22]", "1. Growth", "- Revenue grew 9.6% a year [FinLit company page, 7 Dec 2026]", "2. Valuation",
      "- P/E of 24.1 [FinLit company page, 7 Dec 2026]"].join("\n");
    const { container } = render(<AnswerText text={text} />);
    const secs = Array.from(container.querySelectorAll("section.aif-a-sec"));
    expect(secs.map((x) => x.getAttribute("aria-label"))).toEqual(["Key takeaways", "1. Growth", "2. Valuation"]);
    expect(secs[0].classList.contains("aif-a-key")).toBe(true);
    expect(secs[0].querySelectorAll("li")).toHaveLength(2);
  });
});
