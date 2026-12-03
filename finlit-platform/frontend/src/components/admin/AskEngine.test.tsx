// @vitest-environment jsdom
// Console > FinLit AI > engine (the founder, 3 Dec 2026): Claude only / ChatGPT only / both, ChatGPT locked until its key is on the server, saved for the team.
import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { afterEach, describe, expect, it, vi } from "vitest";
import { AskEngine, sayMode, type EngineState } from "./AskEngine";

const sent: unknown[][] = [];
const base: EngineState = { mode: "claude", share: 50, fallback: true, openaiModel: "", keys: { claude: true, openai: true }, claudeModel: "claude-haiku-5-5",
  openaiModels: ["gpt-6-luna", "gpt-5.6-luna"], openaiDefault: "gpt-6-luna", openaiModelInUse: "gpt-6-luna",
  prices: { "claude-haiku-5-5": [0.1, 0.01, 0.5], "gpt-6-luna": [0.1, 0.01, 0.5] },
  today: { claude: { questions: 4, input: 12000, output: 3000, cache_read: 40000, web_searches: 1, model: "claude-haiku-5-5", cost: 0.03 }, openai: { model: null, cost: 0 } } };
let state: EngineState = base;
vi.mock("../../lib/api", async (orig) => ({ ...(await orig<typeof import("../../lib/api")>()),
  apiGet: async () => state, apiSend: async (...a: unknown[]) => { sent.push(a); return { ...state, ...(a[2] as object) }; } }));
vi.mock("../../lib/ui", async (orig) => ({ ...(await orig<typeof import("../../lib/ui")>()), useUI: () => ({ toast: () => {} }) }));
afterEach(() => { cleanup(); sent.length = 0; state = base; });
const show = () => render(<QueryClientProvider client={new QueryClient()}><AskEngine /></QueryClientProvider>);

describe("what the switch says", () => {
  const s = { claudeModel: "claude-haiku-5-5", openaiModelInUse: "gpt-6-luna" };
  it("names the engine, the share and the stand-in", () => {
    expect(sayMode({ mode: "claude", share: 50, fallback: true, openaiModel: "" }, s)).toMatch(/^Every member's question is answered by Claude \(claude-haiku-5-5\)\. If one engine fails/);
    expect(sayMode({ mode: "openai", share: 50, fallback: false, openaiModel: "gpt-5.6-luna" }, s)).toMatch(/ChatGPT \(gpt-5\.6-luna\)\. No stand-in/);
    expect(sayMode({ mode: "both", share: 30, fallback: true, openaiModel: "" }, s)).toMatch(/About 30% of members get ChatGPT \(gpt-6-luna\) and 70% get Claude/);
  });
});

describe("Console > FinLit AI > engine", () => {
  it("shows the keys, today's use, and saves a new choice", async () => {
    show();
    expect(await screen.findByText(/Claude: key set/)).toBeTruthy();
    expect(screen.getByText("$0.0300")).toBeTruthy();
    expect(screen.getByText("12k")).toBeTruthy();
    expect((screen.getByRole("button", { name: "Save" }) as HTMLButtonElement).disabled).toBe(true);
    fireEvent.click(screen.getByRole("radio", { name: /^Both/ }));
    fireEvent.change(screen.getByRole("slider", { name: "Share of members on ChatGPT" }), { target: { value: "20" } });
    expect(screen.getByText(/About 20% of members get ChatGPT/)).toBeTruthy();
    fireEvent.click(screen.getByRole("button", { name: "Save" }));
    await waitFor(() => expect(sent).toContainEqual(["PUT", "/api/admin/ask-engine", { mode: "both", share: 20, fallback: true, openaiModel: "" }]));
  });
  it("without the OpenAI key, ChatGPT and Both cannot be chosen and the card says what to do", async () => {
    state = { ...base, keys: { claude: true, openai: false } };
    show();
    expect(await screen.findByText(/OPENAI_API_KEY/)).toBeTruthy();
    expect((screen.getByRole("radio", { name: /^ChatGPT only/ }) as HTMLInputElement).disabled).toBe(true);
    expect((screen.getByRole("radio", { name: /^Both/ }) as HTMLInputElement).disabled).toBe(true);
    expect((screen.getByRole("radio", { name: /^Claude only/ }) as HTMLInputElement).disabled).toBe(false);
  });
});
