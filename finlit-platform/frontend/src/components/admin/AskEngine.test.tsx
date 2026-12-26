// @vitest-environment jsdom
// Console > FinLit AI > engine (the founder, 3 Dec 2026: Claude only / ChatGPT only / both; the owner, 7 Dec 2026: Perplexity as a third engine, a split by
// members, the engine by kind of question, the fallback order and a daily budget per engine). An engine is locked until its key is on the server.
import { cleanup, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { afterEach, describe, expect, it, vi } from "vitest";
import { AskEngine, costNote, enginesUsed, formOf, formProblem, sayMode, type EngineState, type Form } from "./AskEngine";

const sent: unknown[][] = [];
const base: EngineState = { mode: "claude", share: 50, fallback: true, openaiModel: "", claudeSelected: "", perplexityModel: "",
  shares: { claude: 50, openai: 50, perplexity: 0 }, routes: {}, order: ["claude", "openai", "perplexity"], budgets: {},
  keys: { claude: true, openai: true, perplexity: true }, claudeModel: "claude-sonnet-5-5",
  claudeDefault: "claude-sonnet-5-5", claudeModels: ["claude-haiku-5-5", "claude-sonnet-5-5", "claude-opus-5-5"],
  openaiModels: ["gpt-6-luna", "gpt-5.6-luna"], openaiDefault: "gpt-6-luna", openaiModelInUse: "gpt-6-luna",
  perplexityModels: ["perplexity/sonar", "openai/gpt-6-luna"], perplexityDefault: "perplexity/sonar", perplexityModelInUse: "perplexity/sonar",
  prices: { "claude-haiku-5-5": [0.1, 0.01, 0.5], "claude-sonnet-5-5": [2, 0.1, 10], "claude-opus-5-5": [4, 0.2, 20], "gpt-6-luna": [0.1, 0.01, 0.5], "perplexity/sonar": [0.25, 0.0625, 2.5] },
  webPrices: { claude: 0.01, openai: 0.01, perplexity: 0.0025 }, routeTypes: ["company", "economy", "financials", "news", "concept"],
  today: { claude: { questions: 4, input: 12000, output: 3000, cache_read: 40000, web_searches: 1, model: "claude-haiku-5-5", cost: 0.03 }, openai: { model: null, cost: 0 },
    perplexity: { questions: 2, model: "perplexity/sonar", cost: 0.006 } } };
let state: EngineState = base;
vi.mock("../../lib/api", async (orig) => ({ ...(await orig<typeof import("../../lib/api")>()),
  apiGet: async () => state, apiSend: async (...a: unknown[]) => { sent.push(a); return { ...state, ...(a[2] as object) }; } }));
vi.mock("../../lib/ui", async (orig) => ({ ...(await orig<typeof import("../../lib/ui")>()), useUI: () => ({ toast: () => {} }) }));
afterEach(() => { cleanup(); sent.length = 0; state = base; });
const show = () => render(<QueryClientProvider client={new QueryClient()}><AskEngine /></QueryClientProvider>);
const form = (p: Partial<Form>): Form => ({ ...formOf(base), ...p });
const saved = () => sent.find((a) => a[0] === "PUT")?.[2] as Form;

describe("what the switch says", () => {
  const s = { claudeDefault: "claude-haiku-5-5", openaiModelInUse: "gpt-6-luna", perplexityModelInUse: "perplexity/sonar" };
  it("names the engine, the share and the stand-in", () => {
    expect(sayMode({ mode: "claude", share: 50, fallback: true, openaiModel: "", claudeSelected: "" }, s)).toMatch(/^Every member's question is answered by Claude \(claude-haiku-5-5\)\. If one engine fails/);
    expect(sayMode({ mode: "openai", share: 50, fallback: false, openaiModel: "gpt-5.6-luna", claudeSelected: "" }, s)).toMatch(/ChatGPT \(gpt-5\.6-luna\)\. No stand-in/);
    expect(sayMode({ mode: "both", share: 30, fallback: true, openaiModel: "", claudeSelected: "" }, s)).toMatch(/About 30% of members get ChatGPT \(gpt-6-luna\) and 70% get Claude/);
  });
  it("says Perplexity, the split, the routes, the order and the budgets", () => {
    expect(sayMode(form({ mode: "perplexity" }), s)).toMatch(/answered by Perplexity \(perplexity\/sonar\)\. If an engine fails .* \(Claude, then ChatGPT, then Perplexity\)/);
    expect(sayMode(form({ mode: "split", shares: { claude: 40, openai: 30, perplexity: 30 } }), s)).toMatch(/About 40% get Claude .*, 30% get ChatGPT .*, 30% get Perplexity/);
    expect(sayMode(form({ mode: "route", routes: { news: "perplexity", default: "claude" } }), s)).toMatch(/news and today's events: Perplexity\); everything else: Claude/);
    expect(sayMode(form({ mode: "claude", budgets: { perplexity: 2 } }), s)).toMatch(/Daily budgets: Perplexity \$2; at its budget an engine rests until midnight/);
    expect(sayMode(form({ mode: "claude", budgets: { claude: 2, total: 2 } as never }), s)).toMatch(/Daily budgets: Claude \$2; .* All engines together stop at \$2 a day\./);
    expect(sayMode(form({ mode: "claude", budgets: {} }), s)).toMatch(/No daily budget is set, so no engine answers: set a daily budget first\./);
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
  it("knows which engines a form uses and why it cannot be saved", () => {
    expect(enginesUsed(form({ mode: "split", shares: { claude: 70, openai: 0, perplexity: 30 } }))).toEqual(["claude", "perplexity"]);
    expect(enginesUsed(form({ mode: "route", routes: { news: "perplexity", default: "openai" } }))).toEqual(["openai", "perplexity"]);
    expect(formProblem(form({ mode: "split", shares: { claude: 70, openai: 20, perplexity: 0 } }), base.keys)).toBe("The shares add up to 90%; they must add up to 100%.");
    expect(formProblem(form({ mode: "perplexity" }), { claude: true, openai: true, perplexity: false })).toMatch(/Perplexity cannot answer yet: PERPLEXITY_API_KEY/);
    expect(formProblem(form({ mode: "claude" }), base.keys)).toBe("");
  });
  it("reads the older Both as a split", () => {
    expect(formOf({ ...base, mode: "both", share: 30 }).mode).toBe("split");
    expect(formOf({ ...base, mode: "both", share: 30 }).shares).toEqual({ claude: 70, openai: 30, perplexity: 0 });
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
    await waitFor(() => expect(saved()).toMatchObject({ mode: "claude", claudeSelected: "claude-haiku-5-5" }));
  });
  it("shows the three keys and today's use per engine", async () => {
    show();
    expect(await screen.findByText(/Claude: key set/)).toBeTruthy();
    expect(screen.getByText(/Perplexity: key set · perplexity\/sonar/)).toBeTruthy();
    expect(screen.getByText("$0.0300")).toBeTruthy();
    expect(screen.getByText("12k")).toBeTruthy();
    expect(screen.getByText("$0.0060")).toBeTruthy();
    expect((screen.getByRole("button", { name: "Save" }) as HTMLButtonElement).disabled).toBe(true);
  });
  it("switches every answer to Perplexity with its model", async () => {
    show();
    fireEvent.click(await screen.findByRole("radio", { name: /^Perplexity only/ }));
    fireEvent.change(screen.getByRole("combobox", { name: /Perplexity model/ }), { target: { value: "openai/gpt-6-luna" } });
    expect(screen.getByText(/answered by Perplexity \(openai\/gpt-6-luna\)/)).toBeTruthy();
    fireEvent.click(screen.getByRole("button", { name: "Save" }));
    await waitFor(() => expect(saved()).toMatchObject({ mode: "perplexity", perplexityModel: "openai/gpt-6-luna" }));
  });
  it("splits members over the three engines and will not save shares that do not add up to 100%", async () => {
    show();
    fireEvent.click(await screen.findByRole("radio", { name: /^Split by members/ }));
    fireEvent.change(screen.getByRole("slider", { name: "Share of members on Perplexity" }), { target: { value: "20" } });
    expect(screen.getByText(/Total 120% \(must be 100%\)/)).toBeTruthy();
    expect((screen.getByRole("button", { name: "Save" }) as HTMLButtonElement).disabled).toBe(true);
    fireEvent.click(screen.getByRole("button", { name: "Split evenly" }));
    expect(screen.getByText("Total 100%")).toBeTruthy();
    fireEvent.click(screen.getByRole("button", { name: "Save" }));
    await waitFor(() => expect(saved()).toMatchObject({ mode: "split", shares: { claude: 34, openai: 33, perplexity: 33 } }));
  });
  it("routes each kind of question, starting from the suggested routes", async () => {
    show();
    fireEvent.click(await screen.findByRole("radio", { name: /^By kind of question/ }));
    expect((screen.getByRole("combobox", { name: "Engine for News and today's events" }) as HTMLSelectElement).value).toBe("perplexity");
    fireEvent.change(screen.getByRole("combobox", { name: "Engine for A company's financials" }), { target: { value: "openai" } });
    fireEvent.click(screen.getByRole("button", { name: "Save" }));
    await waitFor(() => expect(saved()).toMatchObject({ mode: "route", routes: { news: "perplexity", economy: "perplexity", financials: "openai", default: "claude" } }));
  });
  it("orders the stand-ins and sets a daily budget", async () => {
    show();
    const order = await screen.findByRole("list", { name: "Fallback order" });
    fireEvent.click(within(order).getByRole("button", { name: "Move Perplexity up" }));
    expect(within(order).getAllByRole("listitem").map((li) => li.textContent?.slice(0, 13))).toEqual(["1. Claude↑↓", "2. Perplexity", "3. ChatGPT↑↓"]);
    fireEvent.change(screen.getByRole("spinbutton", { name: "Daily budget for Perplexity in dollars" }), { target: { value: "2.5" } });
    expect(screen.getByText(/spent today \$0\.0060 of \$2\.5/)).toBeTruthy();
    fireEvent.click(screen.getByRole("button", { name: "Save" }));
    await waitFor(() => expect(saved()).toMatchObject({ order: ["claude", "perplexity", "openai"], budgets: { perplexity: 2.5 } }));
  });
  it("without a key, that engine cannot be chosen and the card names the key to add", async () => {
    state = { ...base, keys: { claude: true, openai: false, perplexity: false } };
    show();
    expect(await screen.findByText("OPENAI_API_KEY")).toBeTruthy();
    expect(screen.getByText("PERPLEXITY_API_KEY")).toBeTruthy();
    expect((screen.getByRole("radio", { name: /^ChatGPT only/ }) as HTMLInputElement).disabled).toBe(true);
    expect((screen.getByRole("radio", { name: /^Perplexity only/ }) as HTMLInputElement).disabled).toBe(true);
    expect((screen.getByRole("radio", { name: /^Claude only/ }) as HTMLInputElement).disabled).toBe(false);
  });
});
