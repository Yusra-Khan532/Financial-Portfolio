// @vitest-environment jsdom
// Console > Monitoring, the load test card (27 Dec 2026): the nightly k6 report carries each page's p95 and max, shown under the overall reading.
// Older readings have no pages and show as before. The numbers here are made up.
import { cleanup, render, screen } from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { afterEach, describe, expect, it, vi } from "vitest";
import type { Monitoring as Mon } from "../../lib/account";

let DATA: Mon;
vi.mock("../../lib/account", async (orig) => ({ ...(await orig<typeof import("../../lib/account")>()), adminMonitoring: async () => DATA }));
vi.mock("./CrawlerVisits", () => ({ CrawlerVisits: () => null }));
vi.mock("./GuardCounts", () => ({ GuardCounts: () => null }));
vi.mock("./ErrorsToday", () => ({ ErrorsToday: () => null }));
import { Monitoring } from "./Monitoring";

const base: Mon = { checks: [], note: null, incidents: [], failingJobs: [], outside: null, outsideRecent: [], kumaUrl: null, asOf: "2026-12-27T00:30:00Z",
  k6: { run: "smoke", passed: false, requests: 72, p95Ms: 4414, avgMs: 821, errorPct: 0, vus: 2, runUrl: null, at: "2026-12-27T00:24:00Z" } };
const open = () => render(<QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}><Monitoring /></QueryClientProvider>);
afterEach(cleanup);

describe("Console > Monitoring: the load test by page", () => {
  it("shows each page's 95% and slowest time under the overall reading", async () => {
    DATA = { ...base, k6: { ...base.k6!, pages: { "/api/health": { p95Ms: 480.4, maxMs: 15300 }, "/api/jobs/status": { p95Ms: 4400, maxMs: null } } } };
    open();
    expect(await screen.findByText("By page (95% within, slowest): /api/health 480 ms, 15300 ms · /api/jobs/status 4400 ms, —.")).toBeTruthy();
    expect(document.body.textContent).toContain("95% answered within 4414 ms");
  });
  it("shows an older reading without pages as before", async () => {
    DATA = base;
    open();
    expect(await screen.findByText(/95% answered within 4414 ms/)).toBeTruthy();
    expect(document.body.textContent).not.toContain("By page");
  });
});
