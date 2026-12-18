// @vitest-environment jsdom
// Task #850 (FinLit AI D11, questions without a meter): with the switch ask_no_meter on, an answer from FinLit's own data without an outside AI
// model says plainly under it that it was free and did not use a question; the allowance box says such answers are free; with the switch off,
// nothing changes (no tag, no line). The fixed advice reply keeps its own line, never this tag.
import { act, cleanup, fireEvent, render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router";
import { afterEach, beforeAll, describe, expect, it, vi } from "vitest";
import { Assistant, OPEN_AI } from "./Assistant";
import { isFreeAnswer } from "../lib/askAi";

const ai = vi.hoisted(() => ({ runs: [] as unknown[][], noMeter: true as boolean | undefined }));
vi.mock("../lib/api", async (orig) => ({ ...(await orig<typeof import("../lib/api")>()), apiGet: async () => ({ fields: [], rows: [] }) }));
vi.mock("../lib/auth", async (orig) => ({ ...(await orig<typeof import("../lib/auth")>()), useAuth: () => ({ user: { id: "u1" } }) }));
vi.mock("../lib/askAi", async (orig) => ({ ...(await orig<typeof import("../lib/askAi")>()),
  useAskQuota: () => ({ data: { enabled: true, signedIn: true, limit: 50, used: 1, left: 49, resets: "2027-01-01", noMeter: ai.noMeter } }),
  askAi: async (_q: string, _h: unknown, _s: unknown, on: (e: unknown) => void) => { (ai.runs.shift() ?? []).forEach(on); } }));
vi.mock("@tanstack/react-query", async (orig) => ({ ...(await orig<typeof import("@tanstack/react-query")>()), useQueryClient: () => ({ invalidateQueries: async () => {} }) }));
beforeAll(() => { Element.prototype.scrollIntoView = () => {}; });
afterEach(() => { cleanup(); ai.runs = []; ai.noMeter = true; });

const TAG = "Free answer · did not use a question";
const DISC = "Information only, not investment advice.";
const open = () => {
  render(<MemoryRouter initialEntries={["/"]}><Assistant /></MemoryRouter>);
  act(() => { dispatchEvent(new Event(OPEN_AI)); });
};
const send = async (text: string) => {
  const box = screen.getByLabelText("Your question for FinLit AI");
  fireEvent.change(box, { target: { value: text } });
  await act(async () => { fireEvent.submit(box.closest("form")!); });
};
const Q = "What does the FinLit Prism score measure across the five parts?";

describe("the rule (task #850)", () => {
  it("free when the server says so, or not counted with the switch on; never the advice reply", () => {
    expect(isFreeAnswer({ meter: "free" }, undefined)).toBe(true);
    expect(isFreeAnswer({ counted: false }, true)).toBe(true);
    expect(isFreeAnswer({ counted: false }, false)).toBe(false);
    expect(isFreeAnswer({ counted: false, refusal: true }, true)).toBe(false);
    expect(isFreeAnswer({}, true)).toBe(false);
  });
});

describe("the panel says which answers are free (task #850)", () => {
  it("a ready answer shows the tag, and the allowance box says such answers are free", async () => {
    ai.runs = [[{ type: "text", text: "FinLit Prism describes a company's financial health on five measures." },
      { type: "done", disclaimer: DISC, sources: [], engine: "own-writer", meter: "free", free: "ready", counted: false }]];
    open();
    await send(Q);
    fireEvent.click(screen.getByRole("button", { name: "About FinLit AI's answers" }));     // the ⓘ note under the panel
    expect(screen.getByText(/Each such answer says so/)).toBeTruthy();
    expect(screen.getByText(TAG)).toBeTruthy();
  });

  it("a written answer has no tag", async () => {
    ai.runs = [[{ type: "text", text: "Prism has five parts." }, { type: "done", disclaimer: DISC, sources: [], engine: "claude" }]];
    open();
    await send(Q);
    expect(screen.getByText("Prism has five parts.")).toBeTruthy();
    expect(screen.queryByText(TAG)).toBeNull();
  });

  it("with the switch off nothing changes: no tag on an answer from FinLit's data, no line in the box", async () => {
    ai.noMeter = false;
    ai.runs = [[{ type: "text", text: "Here is what FinLit's own data shows on this." },
      { type: "done", disclaimer: DISC, sources: [], engine: "finlit-data", fallback: "data", counted: false }]];
    open();
    await send(Q);
    fireEvent.click(screen.getByRole("button", { name: "About FinLit AI's answers" }));
    expect(screen.getByText("Here is what FinLit's own data shows on this.")).toBeTruthy();
    expect(screen.queryByText(TAG)).toBeNull();
    expect(screen.queryByText(/without an outside AI model, are free/)).toBeNull();
  });
});
