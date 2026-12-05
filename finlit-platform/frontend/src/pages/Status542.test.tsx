// @vitest-environment jsdom
// Task #542 item 1: members and visitors see the services they use; the internal checks (background jobs, API health) are for admins only.
import { describe, it, expect, vi, beforeEach, afterEach } from "vitest";
import { cleanup, render, screen } from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";

const auth = vi.hoisted(() => ({ value: null as null | { isAdmin: boolean; seesAll: boolean } }));
vi.mock("../lib/auth", async (orig) => ({ ...(await orig<typeof import("../lib/auth")>()), useAuthMaybe: () => auth.value }));
const calls = vi.hoisted(() => [] as string[]);
vi.mock("../lib/api", async (orig) => ({
  ...(await orig<typeof import("../lib/api")>()),
  apiGet: async (path: string) => {
    calls.push(path);
    if (path === "/api/status/public")
      return { checks: [{ name: "Stock screener data", up: true, goodPct: 99, checks: 100, checkedAt: "2026-12-05T21:18:46Z" }], allUp: true, note: null, asOf: "2026-12-05T21:23:34Z" };
    if (path === "/api/admin/monitoring")
      return { checks: [
        { key: "api_stock-screener-data", name: "Stock screener data", group: "api", up: true, latencyMs: 900, checkedAt: null, goodPct: 99, checks: 100, errors: [], public: true },
        { key: "jobs_background-jobs", name: "Background jobs", group: "jobs", up: false, latencyMs: 90, checkedAt: null, goodPct: 0, checks: 100, errors: [], public: false },
        { key: "internal_site-health-(api)", name: "Site health (API)", group: "internal", up: true, latencyMs: 40, checkedAt: null, goodPct: 100, checks: 100, errors: [], public: false },
      ], note: null, incidents: [], failingJobs: [], outside: null, outsideRecent: [], k6: null, kumaUrl: null, asOf: "2026-12-05T21:23:34Z" };
    throw new Error("unexpected " + path);
  },
}));
import { StatusPage } from "./Status";

const show = () => render(<QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}><StatusPage /></QueryClientProvider>);

describe("Status page: internal checks for admins only (task #542 item 1)", () => {
  beforeEach(() => { calls.length = 0; });
  afterEach(cleanup);
  it("a visitor or member sees the services only, and never asks for the admin view", async () => {
    for (const who of [null, { isAdmin: false, seesAll: false }]) {
      auth.value = who;
      const v = show();
      expect(await screen.findByText("Stock screener data")).toBeTruthy();
      expect(screen.queryByText("Background jobs")).toBeNull();
      expect(screen.queryByText(/Internal checks/)).toBeNull();
      expect(calls).not.toContain("/api/admin/monitoring");
      v.unmount();
    }
  });
  it("an admin also sees the internal checks, once, under their own heading", async () => {
    auth.value = { isAdmin: true, seesAll: true };
    show();
    expect(await screen.findByText("Internal checks (admins only)")).toBeTruthy();
    expect(screen.getByText("Background jobs")).toBeTruthy();
    expect(screen.getByText("Site health (API)")).toBeTruthy();
    expect(screen.getAllByText("Stock screener data")).toHaveLength(1);   // a public check is not listed twice
  });
  it("an admin previewing a plan sees the page as that plan's members do", async () => {
    auth.value = { isAdmin: true, seesAll: false };
    show();
    expect(await screen.findByText("Stock screener data")).toBeTruthy();
    expect(screen.queryByText("Background jobs")).toBeNull();
    expect(calls).not.toContain("/api/admin/monitoring");
  });
});
