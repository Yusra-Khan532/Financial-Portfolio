// @vitest-environment jsdom
// Task #614 (the owner, 7 Dec 2026: "it didn't even read result page"): the panel sends the address of the page the question is asked from, so "these results" is read from it. Harness copied from AskDepth613:
import { act, cleanup, fireEvent, render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router";
import { afterEach, beforeAll, describe, expect, it, vi } from "vitest";
import type { AskTurn } from "../lib/askAi";
import { Assistant, OPEN_AI } from "./Assistant";

const ai = vi.hoisted(() => ({ calls: [] as { q: string; history: AskTurn[]; opts: { fresh?: boolean; depth?: string; page?: string } }[], runs: [] as unknown[][] }));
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

import { pageOf } from "../lib/askAi";

describe("the page the question is asked from (task #614)", () => {
  it("sends the address of the page the member is on", async () => {
    render(<MemoryRouter initialEntries={["/results"]}><Assistant /></MemoryRouter>);
    act(() => { dispatchEvent(new Event(OPEN_AI)); });
    await act(async () => { fireEvent.change(screen.getAllByLabelText("Ask FinLit AI anything")[0], { target: { value: "which of these results were strong?" } }); });
    await act(async () => { fireEvent.submit(screen.getAllByLabelText("Ask FinLit AI anything")[0].closest("form")!); });
    expect(ai.calls[0]).toMatchObject({ q: "which of these results were strong?", opts: { page: "/results" } });
  });
  it("sends only a plain site path", () => {
    expect(pageOf("/results/quarter")).toBe("/results/quarter");
    expect(pageOf("/stocks/M&M")).toBe("/stocks/M&M");
    expect(pageOf("https://evil.example/x")).toBeUndefined();
    expect(pageOf("/a<script>")).toBeUndefined();
    expect(pageOf("/" + "x".repeat(250))).toBeUndefined();
    expect(pageOf(undefined)).toBeUndefined();
  });
});
