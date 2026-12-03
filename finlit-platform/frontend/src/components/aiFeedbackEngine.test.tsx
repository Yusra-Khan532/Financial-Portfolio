// @vitest-environment jsdom
// Console > FinLit AI > engine: a thumbs vote on an Ask answer carries the engine that wrote it (the `done` event), so the team can compare Claude and ChatGPT.
import { act, cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { AiFeedback } from "./AiFeedback";
import { engineOf } from "../lib/aiFeedback";

const sent: Record<string, unknown>[] = [];
vi.mock("../lib/api", () => ({ apiSend: vi.fn(async (_m: string, _p: string, body: Record<string, unknown>) => { sent.push(body); return { status: "saved" }; }) }));
beforeEach(() => { sent.length = 0; localStorage.clear(); });
afterEach(cleanup);

describe("the vote names the engine", () => {
  it("sends the engine with an Ask vote, and nothing when it is not known", async () => {
    render(<AiFeedback surface="ask" refKey="X|q" text="Answer." question="q" engine="openai" />);
    await act(async () => { fireEvent.click(screen.getByRole("button", { name: "Good answer" })); });
    expect(sent.at(-1)).toMatchObject({ surface: "ask", rating: 1, engine: "openai" });
    cleanup();
    render(<AiFeedback surface="ask" refKey="Y|q" text="Answer." question="q" />);
    await act(async () => { fireEvent.click(screen.getByRole("button", { name: "Good answer" })); });
    expect(sent.at(-1)).not.toHaveProperty("engine");
  });
  it("keeps only the two known engines from the server's event", () => {
    expect(engineOf("claude")).toBe("claude");
    expect(engineOf("openai")).toBe("openai");
    expect(engineOf("gemini")).toBeUndefined();
    expect(engineOf(undefined)).toBeUndefined();
  });
  it("the chat reads the engine from the done event and passes it to the thumbs", () => {
    const src = readFileSync(join(__dirname, "Assistant.tsx"), "utf8");
    expect(src).toContain("engine: engineOf(e.engine)");
    expect(src).toContain("engine={m.ai.engine}");
  });
});
