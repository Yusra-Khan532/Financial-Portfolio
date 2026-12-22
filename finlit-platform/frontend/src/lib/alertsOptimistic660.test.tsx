// @vitest-environment jsdom
// Task #660 (07-ab5, signed-in view, checked with fixtures): Pause and Delete change the member's list at once (they took 4–5 s with no sign), and a
// refused change puts the list back. Also (07-ab4) the current value tells loading and failure apart from "no value".
import { act, cleanup, renderHook, waitFor } from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import type { ReactNode } from "react";
import { afterEach, describe, expect, it, vi } from "vitest";

const st = vi.hoisted(() => ({ send: [] as { resolve: (v: unknown) => void; reject: (e: unknown) => void }[], get: vi.fn() }));
vi.mock("./auth", () => ({ useAuth: () => ({ user: { id: "u" } }) }));
vi.mock("./ui", () => ({ useUI: () => ({ plan: "gold", toast: vi.fn(), upgrade: vi.fn(), has: () => true }) }));
vi.mock("./api", () => ({
  apiGet: (url: string) => st.get(url),
  apiSend: () => new Promise((resolve, reject) => st.send.push({ resolve, reject })),
}));
import { useAlerts, useCurrentValue, type AlertRow } from "./alerts";

const row = (id: string, status: AlertRow["status"] = "active") => ({ id, symbol: "RELIANCE", metric: "price", label: "Price", unit: "₹", op: "above", value: 1300, keyword: null,
  channels: ["app"], repeat: "once", status, note: null, lastValue: 1285, met: false, lastCheckedAt: null, lastFiredAt: null, firedCount: 0, createdAt: "2026-12-01T00:00:00Z" });
const wrap = () => {
  const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  return ({ children }: { children: ReactNode }) => <QueryClientProvider client={qc}>{children}</QueryClientProvider>;
};
afterEach(() => { cleanup(); st.send = []; st.get.mockReset(); });

describe("useAlerts: optimistic Pause and Delete", () => {
  it("Pause shows Paused before the server answers; Delete removes the card at once; a failure restores the list", async () => {
    st.get.mockImplementation(async () => ({ alerts: [row("a"), row("b")], limit: 300 }));
    const { result } = renderHook(() => useAlerts(), { wrapper: wrap() });
    await waitFor(() => expect(result.current.alerts).toHaveLength(2));
    act(() => { result.current.patch.mutate({ id: "a", status: "paused" }); });
    await waitFor(() => expect(result.current.alerts.find((a) => a.id === "a")!.status).toBe("paused"));
    expect(st.send).toHaveLength(1);   // still waiting for the server
    act(() => { result.current.remove.mutate("b"); });
    await waitFor(() => expect(result.current.alerts.map((a) => a.id)).toEqual(["a"]));
    st.get.mockImplementation(() => new Promise(() => undefined));   // keep the refetch after settling from overwriting what we check
    await act(async () => { st.send[1].reject(new Error("refused")); });
    await waitFor(() => expect(result.current.alerts.map((a) => a.id)).toEqual(["a", "b"]));
  });
});

describe("useCurrentValue: states", () => {
  it("loading, then the value; an error is its own state", async () => {
    let done!: (v: unknown) => void;
    st.get.mockImplementation(() => new Promise((r) => { done = r; }));
    const { result } = renderHook(() => useCurrentValue("RELIANCE", "price"), { wrapper: wrap() });
    expect(result.current).toEqual({ value: null, state: "loading" });
    await act(async () => { done({ value: 1285 }); });
    await waitFor(() => expect(result.current).toEqual({ value: 1285, state: "ready" }));
    st.get.mockImplementation(async () => { throw new Error("403"); });
    const b = renderHook(() => useCurrentValue("TCS", "pe"), { wrapper: wrap() });
    await waitFor(() => expect(b.result.current).toEqual({ value: null, state: "error" }));
  });
});
