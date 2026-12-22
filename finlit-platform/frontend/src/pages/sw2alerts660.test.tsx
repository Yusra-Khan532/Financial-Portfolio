// @vitest-environment jsdom
// Task #660 (SW-2, Alerts part; the coordinator's row): with a Gold member and the alert calls held, the page showed "0 / 300 alerts used", "0 Active
// alerts" and "0 Unread" and a skeleton for ever; with them failing (503) it said "Your alerts could not be loaded. Please try again shortly." with no
// Retry, no link to the site status, and the counts still 0. The real hooks run here, over a mocked apiGet.
import { act, cleanup, fireEvent, render, screen, within } from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { MemoryRouter } from "react-router";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

const st = vi.hoisted(() => ({ mode: "hold" as "hold" | "fail" | "ok", calls: [] as string[] }));
vi.mock("../lib/auth", async (orig) => ({ ...(await orig<typeof import("../lib/auth")>()), useAuth: () => ({ user: { id: "u" } }) }));
vi.mock("../lib/ui", async (orig) => ({ ...(await orig<typeof import("../lib/ui")>()), useUI: () => ({ has: () => true, toast: vi.fn(), upgrade: vi.fn(), plan: "gold" }) }));
vi.mock("../lib/title", () => ({ useDocTitle: () => undefined }));
vi.mock("../lib/features", async (orig) => ({ ...(await orig<typeof import("../lib/features")>()), useFeature: () => false }));
vi.mock("../lib/api", async (orig) => {
  const real = await orig<typeof import("../lib/api")>();
  const get = async (path: string) => {
    st.calls.push(path);
    const p = path.split("?")[0];
    if (p !== "/api/alerts" && p !== "/api/notifications") throw new real.ApiError(404, {});
    if (st.mode === "hold") return new Promise(() => undefined);
    if (st.mode === "fail") throw new real.ApiError(503, {});
    return p === "/api/alerts" ? { alerts: [], limit: 300 } : { notifications: [], unread: 0 };
  };
  return { ...real, apiGet: vi.fn(get) };
});
import { AlertsPage, STATUS_LINK } from "./Alerts";
import { InfoProvider } from "../components/Info";

beforeEach(() => { st.calls = []; });
afterEach(() => { cleanup(); vi.useRealTimers(); });
const open = () => render(<QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retryDelay: 0 } } })}><InfoProvider><MemoryRouter initialEntries={["/alerts"]}><AlertsPage /></MemoryRouter></InfoProvider></QueryClientProvider>);
const kpi = (label: string) => screen.getByText(label).previousElementSibling!.textContent;

describe("task #660 (SW-2, Alerts part)", () => {
  it("held: no 0 counts while waiting, and after 10 s the slow note with Retry", async () => {
    vi.useFakeTimers({ shouldAdvanceTime: true });
    st.mode = "hold";
    open();
    const wait = await screen.findByText("Loading your alerts…", { selector: "p.alx-wait" });
    expect(wait.getAttribute("role")).toBe("status");
    expect(kpi("Active alerts")).toBe("–");
    expect(kpi("Unread")).toBe("–");
    expect(kpi("Triggered this week")).toBe("–");
    expect(document.querySelector(".alx-used")!.textContent).toMatch(/^– \/ 300 alerts used/);
    expect(screen.queryByText("No alerts yet")).toBeNull();
    expect(wait.textContent).not.toContain("Taking longer");
    await act(async () => { vi.advanceTimersByTime(10_000); });
    expect(wait.textContent).toContain("Taking longer than usual.");
    expect(within(wait).getByRole("button", { name: "Retry" })).toBeTruthy();
    fireEvent.click(screen.getByRole("tab", { name: /History/ }));
    expect(screen.getByText("Loading the history…", { selector: "p.alx-wait" })).toBeTruthy();
    expect(screen.queryByText("All quiet")).toBeNull();
  });
  it("failed (503): the error says so, with Retry and the site status, and the counts are not 0; Retry asks again and the list comes", async () => {
    st.mode = "fail";
    open();
    const err = await screen.findByText(/Your alerts could not be loaded\./, { selector: ".alx-err" }, { timeout: 5000 });
    expect(err.getAttribute("role")).toBe("alert");
    expect(within(err).getByRole("link", { name: STATUS_LINK }).getAttribute("href")).toBe("/status");
    expect(within(err).getAllByRole("link").filter((a) => a.getAttribute("href") === "/status")).toHaveLength(1);   // one status link, not the shared Retry's as well
    expect(kpi("Active alerts")).toBe("–");
    expect(kpi("Unread")).toBe("–");
    expect(screen.queryByText("Loading your alerts…")).toBeNull();          // nothing stays on "Loading…"
    expect(screen.queryByText("No alerts yet")).toBeNull();
    const n = st.calls.filter((c) => c === "/api/alerts").length;
    st.mode = "ok";
    fireEvent.click(within(err).getByRole("button", { name: "Retry" }));
    await screen.findByText("No alerts yet", undefined, { timeout: 5000 });
    expect(st.calls.filter((c) => c === "/api/alerts").length).toBeGreaterThan(n);
    expect(kpi("Active alerts")).toBe("0");
    expect(screen.queryByText(/could not be loaded/)).toBeNull();
  });
  it("failed history: says so with Retry instead of 'All quiet'", async () => {
    st.mode = "fail";
    open();
    fireEvent.click(screen.getByRole("tab", { name: /History/ }));
    const err = await screen.findByText(/Your alert history could not be loaded\./, { selector: ".alx-err" }, { timeout: 5000 });
    expect(within(err).getByRole("button", { name: "Retry" })).toBeTruthy();
    expect(screen.queryByText("All quiet")).toBeNull();
  });
});
