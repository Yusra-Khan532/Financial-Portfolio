// @vitest-environment jsdom
// The owner, 22 Dec 2026 (PR #2163): Console > Feature switches, the ai_outside row: while it is on it carries the legal pages' warning, and
// switching it on asks for confirmation with the same text. Other switches are unchanged (no question asked).
import { act, cleanup, fireEvent, render, screen, within } from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { MemoryRouter } from "react-router";
import { afterEach, describe, expect, it, vi } from "vitest";
import { AI_OUTSIDE_WARNING } from "../components/admin/AiModes";
import { Features } from "./Console";

const api = vi.hoisted(() => ({ sent: [] as unknown[][], body: null as unknown }));
vi.mock("../lib/api", async (orig) => ({ ...(await orig<typeof import("../lib/api")>()),
  apiGet: async () => api.body, apiSend: async (...a: unknown[]) => { api.sent.push(a); return {}; } }));
vi.mock("../lib/ui", async (orig) => ({ ...(await orig<typeof import("../lib/ui")>()), useUI: () => ({ toast: () => {} }) }));
afterEach(() => { cleanup(); api.sent = []; vi.restoreAllMocks(); });

const flag = (name: string, enabled: boolean) => ({ name, enabled, updatedAt: "2026-12-22T03:00:00Z", updatedBy: null });
const show = () => render(<MemoryRouter><QueryClientProvider client={new QueryClient()}><Features /></QueryClientProvider></MemoryRouter>);
const rowOf = async (label: RegExp) => (await screen.findByText(label)).parentElement as HTMLElement;

describe("Console > Feature switches: the ai_outside row", () => {
  it("carries the warning while it is on, and only on that row", async () => {
    api.body = { features: [flag("ai_outside", true), flag("leadership", true)] };
    show();
    const row = await rowOf(/^Outside AI models/);
    expect(within(row).getByRole("alert").textContent).toBe(AI_OUTSIDE_WARNING);
    expect(screen.getAllByRole("alert")).toHaveLength(1);
  });

  it("no warning while it is off; switching it on asks first, and a No sends nothing", async () => {
    api.body = { features: [flag("ai_outside", false)] };
    const ask = vi.spyOn(window, "confirm").mockReturnValueOnce(false).mockReturnValueOnce(true);
    show();
    const row = await rowOf(/^Outside AI models/);
    expect(within(row).queryByRole("alert")).toBeNull();
    const on = within(row).getByRole("button", { name: "Switch on for everyone" });
    await act(async () => { fireEvent.click(on); });
    expect(ask).toHaveBeenLastCalledWith(`Switch outside AI on? ${AI_OUTSIDE_WARNING}`);
    expect(api.sent).toEqual([]);
    await act(async () => { fireEvent.click(on); });
    expect(api.sent).toEqual([["PUT", "/api/admin/features/ai_outside", { enabled: true }]]);
  });

  it("another switch, and switching ai_outside off, ask nothing", async () => {
    api.body = { features: [flag("ai_outside", true), flag("leadership", false)] };
    const ask = vi.spyOn(window, "confirm");
    show();
    await act(async () => { fireEvent.click(within(await rowOf(/^Leader \/ In line/)).getByRole("button", { name: "Switch on for everyone" })); });
    await act(async () => { fireEvent.click(within(await rowOf(/^Outside AI models/)).getByRole("button", { name: "Switch off" })); });
    expect(ask).not.toHaveBeenCalled();
    expect(api.sent).toEqual([["PUT", "/api/admin/features/leadership", { enabled: true }], ["PUT", "/api/admin/features/ai_outside", { enabled: false }]]);
  });
});
