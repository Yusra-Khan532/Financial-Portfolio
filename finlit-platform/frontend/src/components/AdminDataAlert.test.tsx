// @vitest-environment jsdom
import { afterEach, describe, expect, it, vi, beforeEach } from "vitest";
import { cleanup, render, screen } from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { MemoryRouter } from "react-router";

let admin = true;
vi.mock("../lib/auth", async (orig) => {
  const real = await orig<typeof import("../lib/auth")>();
  const auth = () => ({ user: { id: "1", email: "a@b.c", name: "A", role: admin ? "admin" : "investor" }, isAdmin: admin, planKey: "gold", plan: "gold" });
  return { ...real, useAuth: auth, useAuthMaybe: auth };
});
const status = vi.fn();
vi.mock("../lib/api", async (orig) => ({ ...(await orig<typeof import("../lib/api")>()), apiGet: (...a: unknown[]) => status(...a) }));

import { AdminDataAlert } from "./AdminDataAlert";
import { bannerLines, type JobsStatus } from "../lib/jobsStatus";

const base = (over: Partial<JobsStatus> = {}): JobsStatus => ({
  healthy: false, overdue: [], resultsDelayed: false, dataFresh: true, supervisor: { alive: true, heartbeatAgeSeconds: 2 },
  pause: { paused: false, until: null, untilIST: null, resumesAutomatically: true }, disabledByConfig: [], degraded: [], nearLimit: [], jobs: [],
  data: { checkedAt: null, dataFresh: true, datasets: [] }, canary: { checkedAt: null, ok: true, mismatches: [] }, ...over,
});

const show = () => render(<QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}><MemoryRouter><AdminDataAlert /></MemoryRouter></QueryClientProvider>);

describe("task #928: the admin data strip on every page", () => {
  beforeEach(() => { admin = true; status.mockReset(); });
  afterEach(() => cleanup());

  it("shows the most serious problem, the count and a link to Data health for an administrator", async () => {
    status.mockResolvedValue(base({ starved: { count: 2, oldestWaitH: 31.6, over24h: [{ job: "data-checks", waitedH: 31.6 }, { job: "score-mf", waitedH: 27.4 }] },
      data: { checkedAt: null, dataFresh: false, datasets: [{ key: "fund_portfolios", label: "Fund portfolios", status: "stale", expected: "Nov 2026", actual: "35 of 44", lag: 9, lagUnit: "houses", jobs: ["portfolios"], detail: "" }] } }));
    show();
    const strip = await screen.findByTestId("admin-data-alert");
    expect(strip.textContent).toContain("Data needs attention (3 problems, admins only)");
    expect(strip.textContent).toContain("Fund portfolios is stale");
    expect(strip.textContent).toContain("And 2 more.");
    expect(screen.getByRole("link", { name: "Open Data health" }).getAttribute("href")).toBe("/console?tab=data");
  });

  it("shows nothing when all is well", async () => {
    status.mockResolvedValue(base());
    show();
    await new Promise((r) => setTimeout(r, 20));
    expect(screen.queryByTestId("admin-data-alert")).toBeNull();
  });

  it("a member never sees it and never asks for the status", async () => {
    admin = false;
    show();
    await new Promise((r) => setTimeout(r, 20));
    expect(screen.queryByTestId("admin-data-alert")).toBeNull();
    expect(status).not.toHaveBeenCalled();
  });

  it("a job that has not run for a day is a problem, listed once (not again as degraded)", () => {
    const lines = bannerLines(base({ starved: { count: 1, oldestWaitH: 31.6, over24h: [{ job: "data-checks", waitedH: 31.6 }] },
      degraded: [{ name: "data-checks", reason: "starved 31.6 h: no run for more than a day (every job runs every day)" }] }));
    expect(lines.filter((l) => l.text.includes("data-checks"))).toEqual([{ level: "bad", text: "data-checks has not run for 31.6 h: it is waiting for its turn (memory or another job)." }]);
  });
});
