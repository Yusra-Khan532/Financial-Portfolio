// @vitest-environment jsdom
// Global Desk Part 23 (docs/WORLD.md): Console > AI quotas. Calls used and left per provider, the brief's reserve, the order per task with the
// provider in use, canary scores and demotion, key names (never values), and the provider table editor (PUT, audited on the server).
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { cleanup, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { AiQuotasAdmin, bodyOf, leftText, stateText, usedText, type Provider, type QuotaState, type Usage } from "./AiQuotasAdmin";

const U = (o: Partial<Usage> = {}): Usage => ({ day: "2026-12-07", nextReset: "2026-12-08T00:00:00+00:00", cap: 300, minuteCap: 60, reserve: 60, reserveHeld: false,
  used: 12, left: 288, leftNow: 288, minuteUsed: 1, outcomes: { ok: 11, quota: 0, error: 1, invalid: 0 }, headers: null, counters: true, ...o });
const P = (o: Partial<Provider>): Provider => ({ id: "workers-ai", provider: "workers-ai", providerLabel: "Cloudflare Workers AI", label: "Cloudflare Workers AI", modelId: "test-model",
  dailyCap: 300, minuteCap: 60, resetClock: "utc-midnight", dataClass: "public", memberAllowed: false, kindNote: "Public text only (the plan's data rule).",
  priorities: { card: 3, classify: 2 }, enabled: true, note: "", keyEnv: ["CLOUDFLARE_AI_TOKEN", "CLOUDFLARE_ACCOUNT_ID"], keySet: true, built: true, state: "ready",
  stateDetail: "", usage: U(), demoted: false, demotedReason: "", canary: { score: 1, prev: 1, at: "2026-12-07T08:40:00+00:00" }, updatedBy: null, updatedAt: null, ...o });
const STATE: QuotaState = {
  asOf: "2026-12-07T09:00:00+00:00", nowIst: "07 Dec 14:30",
  providers: [
    P({ id: "groq", provider: "groq", providerLabel: "Groq", label: "Groq (free plan)", dataClass: "member", memberAllowed: true, resetClock: "headers", keyEnv: ["GROQ_API_KEY"],
      state: "exhausted", stateDetail: "All 1000 calls of the day used", priorities: { card: 1, ask: 1 }, usage: U({ cap: 1000, reserve: 200, used: 1000, left: 0, leftNow: 0,
        headers: { remaining: 0, limit: 1000, resetAt: null } }) }),
    P({ id: "gemini-card", provider: "gemini", providerLabel: "Google Gemini (free tier)", label: "Gemini, card model (free tier)", resetClock: "pacific-midnight",
      keyEnv: ["WORLD_GEMINI_API_KEY"], keySet: false, state: "no-key", stateDetail: "Not set on the server: WORLD_GEMINI_API_KEY", modelId: "", priorities: { card: 2 },
      demoted: true, demotedReason: "Canary score fell from 100% to 20%", canary: { score: 0.2, prev: 1, at: null }, usage: U({ cap: 20, reserve: 4, reserveHeld: true, used: 3, left: 17, leftNow: 13 }) }),
    P({}),
  ],
  tasks: [
    { task: "card", label: "Impact-card prose (Part 15)", memberData: false, inUse: "workers-ai", order: [
      { id: "groq", label: "Groq (free plan)", priority: 1, state: "exhausted", demoted: false }, { id: "workers-ai", label: "Cloudflare Workers AI", priority: 3, state: "ready", demoted: false },
      { id: "gemini-card", label: "Gemini, card model (free tier)", priority: 2, state: "no-key", demoted: true }] },
    { task: "ask", label: "Member questions about world stories (Part 20)", memberData: true, inUse: null, order: [
      { id: "groq", label: "Groq (free plan)", priority: 1, state: "exhausted", demoted: false }] },
  ],
  clocks: { "pacific-midnight": "Midnight Pacific (13:30 IST in winter, 12:30 IST in summer)", "utc-midnight": "Midnight UTC (05:30 IST)", "ist-midnight": "Midnight IST", headers: "From the provider's response headers (counted per UTC day)" },
  taskLabels: { card: "Impact-card prose (Part 15)", classify: "Batched classification", brief: "Brief prose", extract: "Exposure extraction", ask: "Member questions" },
  brief: { lastRun: null, reserveShare: 0.2 },
  canary: { lastRun: "2026-12-07T08:40:00+00:00", runs: [{ run_at: "2026-12-07T08:40:00+00:00", provider_id: "gemini-card", score: 0.2, passed: 1, total: 5, demoted: true, note: "Canary score fell from 100% to 20%" },
    { run_at: "2026-12-06T08:40:00+00:00", provider_id: null, score: null, passed: null, total: null, demoted: false, note: "no provider configured" }] },
  cache: { cards: 14, factsOnly: 2 }, counts: { providers: 3, ready: 1, keys: ["CLOUDFLARE_ACCOUNT_ID", "CLOUDFLARE_AI_TOKEN", "GROQ_API_KEY", "WORLD_GEMINI_API_KEY"] },
};
const calls = vi.hoisted(() => [] as [string, string, unknown][]);
vi.mock("../../lib/api", async (orig) => {
  const real = await orig<typeof import("../../lib/api")>();
  return { ...real, apiGet: async () => STATE,
    apiSend: async (method: string, url: string, body?: unknown) => { calls.push([method, url, body]); return url.endsWith("/canary") ? { ...STATE, result: { status: "ok", note: "no provider configured" } } : { ...STATE, changed: ["modelId"] }; } };
});
vi.mock("../../lib/ui", () => ({ useUI: () => ({ toast: () => undefined }) }));
afterEach(() => { cleanup(); calls.length = 0; });

const show = () => render(<QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}><AiQuotasAdmin /></QueryClientProvider>);

describe("Console > AI quotas (Part 23)", () => {
  it("shows calls used and left per provider, the reserve, resets and canary scores", async () => {
    show();
    expect(await screen.findByRole("heading", { level: 2, name: "AI quotas" })).toBeTruthy();
    const t = within(screen.getByRole("region", { name: "Calls in each provider's day" }));
    const groq = t.getByText("Groq (free plan)").closest("tr")!;
    expect(within(groq).getByText("1,000 of 1,000")).toBeTruthy();
    expect(within(groq).getAllByText("Day's calls used").length).toBeGreaterThan(0);
    expect(within(groq).getByText("provider says 0 left")).toBeTruthy();
    const gem = t.getByText("Gemini, card model (free tier)").closest("tr")!;
    expect(within(gem).getByText("+ 4 held for the brief")).toBeTruthy();
    expect(within(gem).getByText(/Demoted: Canary score fell from 100% to 20%/)).toBeTruthy();
    expect(gem.className).toBe("aqp-dem");
    expect(within(gem).getByText(/No model id · Public text only/)).toBeTruthy();
    const cf = t.getByText("Cloudflare Workers AI", { selector: "b" }).closest("tr")!;
    expect(within(cf).getByText("12 of 300")).toBeTruthy();
    expect(within(cf).getByText("Midnight UTC (05:30 IST)")).toBeTruthy();
    expect(within(cf).getByText("8 Dec, 5:30 am")).toBeTruthy();                 // the next reset, in IST
  });

  it("names the keys, never their values, and shows the order per task with the provider in use", async () => {
    show();
    const keys = await screen.findByRole("list", { name: "Keys on the server (names only)" });
    expect(within(keys).getByText("GROQ_API_KEY").parentElement!.textContent).toBe("GROQ_API_KEY set");
    expect(within(keys).getByText("WORLD_GEMINI_API_KEY").parentElement!.textContent).toBe("WORLD_GEMINI_API_KEY not set");
    const order = within(screen.getByRole("region", { name: "Order per task" }));
    expect(order.getByText(/in use now:/).textContent).toContain("in use now: Cloudflare Workers AI");
    expect(order.getByText("no provider ready: facts only", { exact: false })).toBeTruthy();
    expect(order.getByText("member data")).toBeTruthy();
    expect(order.getByText("demoted", { exact: false })).toBeTruthy();
    expect(screen.getByText(/Card cache: 14 card\(s\), 2 facts-only/)).toBeTruthy();
    const runs = within(screen.getByRole("region", { name: "Canary runs" }));
    expect(runs.getByText("no provider configured")).toBeTruthy();
    expect(runs.getByText("1 of 5")).toBeTruthy();
  });

  it("edits a row: the model id and priorities go to the server, member data only where allowed", async () => {
    show();
    const table = within(await screen.findByRole("region", { name: "Provider table" }));
    fireEvent.click(table.getByText("Edit Cloudflare Workers AI"));
    const edit = table.getByText("Edit Cloudflare Workers AI").closest("details")!;
    const member = within(edit).getByRole("option", { name: /Member data too \(not for this provider\)/ }) as HTMLOptionElement;
    expect(member.disabled).toBe(true);
    fireEvent.change(within(edit).getByLabelText("Model id"), { target: { value: "test-model-b" } });
    fireEvent.change(within(edit).getByLabelText("Place in the order for Brief prose"), { target: { value: "4" } });
    fireEvent.change(within(edit).getByLabelText("Reason for the change (kept in the audit log)"), { target: { value: "drill" } });
    fireEvent.click(within(edit).getByRole("button", { name: "Save" }));
    await waitFor(() => expect(calls.length).toBe(1));
    const [m, url, body] = calls[0];
    expect([m, url]).toEqual(["PUT", "/api/admin/ai-router/providers/workers-ai"]);
    expect(body).toEqual({ modelId: "test-model-b", dailyCap: 300, minuteCap: 60, resetClock: "utc-midnight", dataClass: "public", priorities: { card: 3, classify: 2, brief: 4 },
      enabled: true, note: "", reason: "drill" });
    const groqEdit = table.getByText("Edit Groq (free plan)").closest("details")!;
    expect((within(groqEdit).getByRole("option", { name: "Member data too" }) as HTMLOptionElement).disabled).toBe(false);
  });

  it("runs the canary on request", async () => {
    show();
    fireEvent.click(await screen.findByRole("button", { name: "Run the canary now" }));
    await waitFor(() => expect(calls).toEqual([["POST", "/api/admin/ai-router/canary", undefined]]));
  });

  it("reads states and quotas in plain words", () => {
    expect(stateText("reserve")).toEqual(["Reserve held for the brief", "warn"]);
    expect(stateText("public-only")[0]).toBe("Public text only");
    expect(stateText("something-new")).toEqual(["something-new", "idle"]);
    expect(usedText(U({ cap: 0, used: 5 }))).toBe("5 (no cap)");
    expect(usedText(U({ used: null }))).toBe("—");
    expect(leftText(U({ cap: 0, left: null }))).toEqual(["No cap", ""]);
    expect(leftText(U({ reserveHeld: true, left: 3, leftNow: 0, reserve: 60 }))).toEqual(["0", "+ 3 held for the brief"]);
    expect(leftText(U())).toEqual(["288", ""]);
    expect(bodyOf({ modelId: " m ", dailyCap: "5", minuteCap: "0", resetClock: "headers", dataClass: "member", priorities: { card: "1", ask: "" }, enabled: false, note: "n", reason: "r" }))
      .toEqual({ modelId: "m", dailyCap: 5, minuteCap: 0, resetClock: "headers", dataClass: "member", priorities: { card: 1 }, enabled: false, note: "n", reason: "r" });
  });
});
