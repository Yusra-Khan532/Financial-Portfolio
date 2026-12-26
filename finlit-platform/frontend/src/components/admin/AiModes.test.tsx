// @vitest-environment jsdom
// Task #794 (F2): Console > Data health > FinLit AI modes: a row per AI feature with outside / local / off, and the global outside-AI switch.
import { act, cleanup, fireEvent, render, screen } from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { afterEach, describe, expect, it, vi } from "vitest";
import { AI_OUTSIDE_WARNING, AiModes, nowText, type AiFeatureRow } from "./AiModes";

const api = vi.hoisted(() => ({ sent: [] as unknown[][], body: null as unknown }));
vi.mock("../../lib/api", async (orig) => ({ ...(await orig<typeof import("../../lib/api")>()),
  apiGet: async () => api.body, apiSend: async (...a: unknown[]) => { api.sent.push(a); return {}; } }));
vi.mock("../../lib/ui", () => ({ useUI: () => ({ toast: () => {} }) }));
afterEach(() => { cleanup(); api.sent = []; });

const row = (o: Partial<AiFeatureRow>): AiFeatureRow => ({ key: "rerank", label: "Document search re-ranker", provider: "Claude Haiku", local: "the fused keyword and vector order",
  mode: "outside", now: "outside", updatedBy: null, updatedAt: null, blocked: 0, ...o });

describe("FinLit AI modes (task #794)", () => {
  it("says what each feature runs as now", () => {
    expect(nowText(row({}), true)).toBe("Outside: Claude Haiku");
    expect(nowText(row({ mode: "local", now: "local" }), true)).toBe("Local: the fused keyword and vector order");
    expect(nowText(row({ now: "local" }), false)).toBe("Local: the fused keyword and vector order (outside AI is off)");
    expect(nowText(row({ mode: "off", now: "off" }), false)).toBe("Off: nothing new is made");
  });

  it("lists the features with their modes and sets a mode and the global switch", async () => {
    api.body = { outside: true, outsideBy: null, outsideAt: null, features: [row({}), row({ key: "doc_kpis", label: "Industry KPIs", mode: "local", now: "local", local: "statement rows only", blocked: 3 })] };
    render(<QueryClientProvider client={new QueryClient()}><AiModes /></QueryClientProvider>);
    expect(await screen.findByText("Outside AI: on")).toBeTruthy();
    expect(screen.getByText(/Local: statement rows only · 3 refused/)).toBeTruthy();
    const kpis = screen.getByRole("radiogroup", { name: "Industry KPIs: mode" });
    expect(kpis.querySelector('[aria-checked="true"]')?.textContent).toBe("Local");
    await act(async () => { fireEvent.click(screen.getAllByRole("radio", { name: "Off" })[0]); });
    expect(api.sent[0]).toEqual(["PUT", "/api/admin/ai-modes/rerank", { mode: "off" }]);
    await act(async () => { fireEvent.click(screen.getByRole("button", { name: "Switch outside AI off" })); });
    expect(api.sent[1]).toEqual(["PUT", "/api/admin/ai-modes/outside", { enabled: false }]);
  });
});

describe("outside AI on: the legal pages' warning, and a confirmation before switching it on (the owner, 22 Dec 2026, PR #2163)", () => {
  const body = (outside: boolean) => ({ outside, outsideBy: null, outsideAt: null, features: [row({})] });

  it("shows the warning while outside AI is on, and none while it is off", async () => {
    api.body = body(true);
    render(<QueryClientProvider client={new QueryClient()}><AiModes /></QueryClientProvider>);
    expect((await screen.findByRole("alert")).textContent).toBe(AI_OUTSIDE_WARNING);
    expect(AI_OUTSIDE_WARNING).toBe("The Privacy page says that questions in the FinLit AI chat and on the Global Desk may be sent to an outside AI service, and that account data is never sent. "
      + "Every other feature must stay on Local. Set a daily budget first.");
    cleanup();
    api.body = body(false);
    render(<QueryClientProvider client={new QueryClient()}><AiModes /></QueryClientProvider>);
    expect(await screen.findByText("Outside AI: off (every feature local)")).toBeTruthy();
    expect(screen.queryByRole("alert")).toBeNull();
  });

  it("asks before switching it on, with the same text; a No sends nothing", async () => {
    api.body = body(false);
    const ask = vi.spyOn(window, "confirm").mockReturnValueOnce(false).mockReturnValueOnce(true);
    render(<QueryClientProvider client={new QueryClient()}><AiModes /></QueryClientProvider>);
    const on = await screen.findByRole("button", { name: "Switch outside AI on" });
    await act(async () => { fireEvent.click(on); });
    expect(ask).toHaveBeenLastCalledWith(`Switch outside AI on? ${AI_OUTSIDE_WARNING}`);
    expect(api.sent).toEqual([]);
    await act(async () => { fireEvent.click(on); });
    expect(api.sent).toEqual([["PUT", "/api/admin/ai-modes/outside", { enabled: true }]]);
    ask.mockRestore();
  });

  it("switching it off asks nothing", async () => {
    api.body = body(true);
    const ask = vi.spyOn(window, "confirm");
    render(<QueryClientProvider client={new QueryClient()}><AiModes /></QueryClientProvider>);
    await act(async () => { fireEvent.click(await screen.findByRole("button", { name: "Switch outside AI off" })); });
    expect(ask).not.toHaveBeenCalled();
    expect(api.sent).toEqual([["PUT", "/api/admin/ai-modes/outside", { enabled: false }]]);
    ask.mockRestore();
  });
});
