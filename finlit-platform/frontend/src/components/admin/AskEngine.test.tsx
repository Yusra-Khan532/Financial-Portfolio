// @vitest-environment jsdom
// Console > FinLit AI > engine (the founder, 3 Dec 2026): Claude only / ChatGPT only / both, ChatGPT locked until its key is on the server, saved for the team.
import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { afterEach, describe, expect, it, vi } from "vitest";
import { AskEngine, costNote, sayMode, type EngineState } from "./AskEngine";

const sent: unknown[][] = [];
const base: EngineState = { mode: "claude", share: 50, fallback: true, openaiModel: "", claudeSelected: "", keys: { claude: true, openai: true }, claudeModel: "claude-sonnet-5-5",
  claudeDefault: "claude-sonnet-5-5", claudeModels: ["claude-haiku-5-5", "claude-sonnet-5-5", "claude-opus-5-5"],
  openaiModels: ["gpt-6-luna", "gpt-5.6-luna"], openaiDefault: "gpt-6-luna", openaiModelInUse: "gpt-6-luna",
  prices: { "claude-haiku-5-5": [0.1, 0.01, 0.5], "claude-sonnet-5-5": [2, 0.1, 10], "claude-opus-5-5": [4, 0.2, 20], "gpt-6-luna": [0.1, 0.01, 0.5] },
  today: { claude: { questions: 4, input: 12000, output: 3000, cache_read: 40000, web_searches: 1, model: "claude-haiku-5-5", cost: 0.03 }, openai: { model: null, cost: 0 } } };
let state: EngineState = base;
vi.mock("../../lib/api", async (orig) => ({ ...(await orig<typeof import("../../lib/api")>()),
  apiGet: async () => state, apiSend: async (...a: unknown[]) => { sent.push(a); return { ...state, ...(a[2] as object) }; } }));
vi.mock("../../lib/ui", async (orig) => ({ ...(await orig<typeof import("../../lib/ui")>()), useUI: () => ({ toast: () => {} }) }));
afterEach(() => { cleanup(); sent.length = 0; state = base; });
const show = () => render(<QueryClientProvider client={new QueryClient()}><AskEngine /></QueryClientProvider>);

describe("what the switch says", () => {
  const s = { claudeDefault: "claude-haiku-5-5", openaiModelInUse: "gpt-6-luna" };
  it("names the engine, the share and the stand-in", () => {
    expect(sayMode({ mode: "claude", share: 50, fallback: true, openaiModel: "", claudeSelected: "" }, s)).toMatch(/^Every member's question is answered by Claude \(claude-haiku-5-5\)\. If one engine fails/);
    expect(sayMode({ mode: "openai", share: 50, fallback: false, openaiModel: "gpt-5.6-luna", claudeSelected: "" }, s)).toMatch(/ChatGPT \(gpt-5\.6-luna\)\. No stand-in/);
    expect(sayMode({ mode: "both", share: 30, fallback: true, openaiModel: "", claudeSelected: "" }, s)).toMatch(/About 30% of members get ChatGPT \(gpt-6-luna\) and 70% get Claude/);
  });
  it("names the Claude model the form picks, else the server's (5 Dec 2026)", () => {
    expect(sayMode({ mode: "claude", share: 50, fallback: true, openaiModel: "", claudeSelected: "claude-opus-5-5" }, s)).toMatch(/Claude \(claude-opus-5-5\)/);
  });
  it("says what each Claude model costs against Haiku", () => {
    expect(costNote("claude-haiku-5-5", base.prices)).toBe(" (lowest cost)");
    expect(costNote("claude-sonnet-5-5", base.prices)).toBe(" (20× Haiku's cost)");
    expect(costNote("claude-opus-5-5", base.prices)).toBe(" (40× Haiku's cost)");
    expect(costNote("claude-x", base.prices)).toBe("");
  });
});

describe("Console > FinLit AI > engine", () => {
  it("picks the Claude model (Haiku, Sonnet or Opus) and saves it; the server default is Sonnet", async () => {
    show();
    const pick = await screen.findByRole("combobox", { name: /Claude model/ }) as HTMLSelectElement;
    expect(pick.value).toBe("");
    expect(screen.getByRole("option", { name: "Server default (claude-sonnet-5-5)" })).toBeTruthy();
    expect(screen.getByRole("option", { name: "claude-haiku-5-5 (lowest cost)" })).toBeTruthy();
    fireEvent.change(pick, { target: { value: "claude-haiku-5-5" } });
    expect(screen.getByText(/answered by Claude \(claude-haiku-5-5\)/)).toBeTruthy();
    expect(screen.getByText(/claude-haiku-5-5: \$0\.1 in/)).toBeTruthy();
    fireEvent.click(screen.getByRole("button", { name: "Save" }));
    await waitFor(() => expect(sent).toContainEqual(["PUT", "/api/admin/ask-engine", { mode: "claude", share: 50, fallback: true, openaiModel: "", claudeSelected: "claude-haiku-5-5" }]));
  });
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
    await waitFor(() => expect(sent).toContainEqual(["PUT", "/api/admin/ask-engine", { mode: "both", share: 20, fallback: true, openaiModel: "", claudeSelected: "" }]));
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
