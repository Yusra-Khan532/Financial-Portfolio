// @vitest-environment jsdom
// Task #794 (F2): Console > Data health > FinLit AI modes: a row per AI feature with outside / local / off, and the global outside-AI switch.
import { act, cleanup, fireEvent, render, screen } from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { afterEach, describe, expect, it, vi } from "vitest";
import { AiModes, nowText, type AiFeatureRow } from "./AiModes";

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
