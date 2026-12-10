// @vitest-environment jsdom
// Global Desk Part 24 (docs/WORLD.md): Console > Data health > Offloaded work. Each offloaded task with where it runs, its state (the same row as
// /api/jobs/status), the results held, every run with its reason, the setup (secret and dispatch key), and the two actions (POST).
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { cleanup, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { OffloadAdmin, actionText, stateText, type OffloadRun, type OffloadView } from "./OffloadAdmin";
import { bannerLines, type JobsStatus } from "../../lib/jobsStatus";

const NOW = Date.now();
const iso = (minAgo: number) => new Date(NOW - minAgo * 60_000).toISOString();
const run = (o: Partial<OffloadRun>): OffloadRun => ({ runId: "github-202612072300-a1b2c3", runner: "github", runnerLabel: "GitHub Actions", scope: "full", status: "ok", statusText: "results stored",
  createdAt: iso(120), dispatchedAt: iso(120), deadlineAt: iso(-60), exportedAt: iso(118), inputs: 2140, finishedAt: iso(115), rows: 17096, computeSeconds: 3.42, error: "", note: "", ...o });
const VIEW: OffloadView = {
  asOf: iso(0), setup: { secret: true, dispatchKey: false, repo: "Yusra-Khan532/Financial-Portfolio", ref: "main" },
  tasks: [{
    name: "world-betas", title: "World betas of Indian companies", what: "how each listed company's daily price moved with the US 10-year yield, the dollar index, Brent crude and the rupee",
    runner: "github", runnerLabel: "GitHub Actions", workflow: "offload-world-betas.yml", deadlineMin: 180, everyH: 20, freshH: 30, staleH: 54,
    fallback: "the betas of the 100 largest companies by market value",
    job: { name: "world-betas", state: "failed", reason: "failed: compute failed: MemoryError; the previous results stay in place", ageHours: 26, slaHours: 30, late: false, overdue: false,
      consecutiveFailures: 1, disabledByConfig: false, disabledReason: null, lastSuccessAt: iso(26 * 60), nextDueAt: null, class: "offload", runner: "github", offloaded: true },
    runs: [run({ runId: "github-202612072300-ffffff", status: "failed", statusText: "failed", rows: null, finishedAt: iso(10), error: "compute failed: MemoryError" }),
      run({ runId: "server-202612070200-abcdef", runner: "server", runnerLabel: "the server (fallback)", scope: "reduced", rows: 800, inputs: 100, note: "fallback: the run expired" }), run({})],
    results: { rows: 17096, companies: 2140, asOf: "2026-12-04", computedAt: iso(26 * 60), fullCompanies: 2040, reducedCompanies: 100, factors: { brent: "Brent crude" }, windows: [60, 250],
      examples: [{ factor: "brent", label: "Brent crude", highest: [{ symbol: "ONGC", beta: 0.41, corr: 0.38, n: 248 }], lowest: [{ symbol: "INDIGO", beta: -0.52, corr: -0.31, n: 249 }] }],
      note: "Computed by FinLit: how each company's daily price moved with each world series over the last 60 and 250 sessions. A description of the past, not a forecast." },
  }],
};
const calls = vi.hoisted(() => [] as [string, string][]);
vi.mock("../../lib/api", async (orig) => {
  const real = await orig<typeof import("../../lib/api")>();
  return { ...real, apiGet: async () => VIEW,
    apiSend: async (method: string, url: string) => { calls.push([method, url]); return url.endsWith("/fallback")
      ? { status: "partial", tasks: { "world-betas": { action: "fallback", fallback: { status: "stored", rows: 800 } } } }
      : { status: "partial", tasks: { "world-betas": { action: "dispatch", runId: "github-x", sent: false, why: "no-key: OFFLOAD_GH_TOKEN is not set", fallback: { status: "stored", rows: 800 } } } }; } };
});
afterEach(() => { cleanup(); calls.length = 0; });

const show = () => render(<QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}><OffloadAdmin /></QueryClientProvider>);

describe("Console > Data health > Offloaded work (Part 24)", () => {
  it("shows each task, where it runs, its state, the results held and every run with its reason", async () => {
    show();
    expect(await screen.findByRole("heading", { level: 2, name: "Offloaded work" })).toBeTruthy();
    expect(screen.getByText(/not set: nothing is sent to GitHub, and the server computes the reduced version each night/)).toBeTruthy();
    const box = screen.getByRole("region", { name: "World betas of Indian companies" }), g = within(box);
    expect(g.getByText("Last run failed")).toBeTruthy();
    expect(g.getByText(/the previous results stay in place/)).toBeTruthy();
    expect(g.getByText(/2,140 companies · 17,096 figures · Data to 2026-12-04/)).toBeTruthy();
    expect(g.getByText(/100 from the server's reduced run/)).toBeTruthy();
    expect(g.getByText("offload-world-betas.yml")).toBeTruthy();
    const rows = box.querySelectorAll(".wd-off-runs tbody tr");
    expect(rows.length).toBe(3);
    expect(rows[0].textContent).toContain("compute failed: MemoryError");
    expect(rows[1].textContent).toMatch(/the server \(fallback\) · Reduced/);
    expect(g.getByText(/ONGC 0.38 \(beta 0.41\)/)).toBeTruthy();
    expect(g.getByText(/A description of the past, not a forecast/)).toBeTruthy();
  });

  it("sends a task now or runs the reduced version here, and says what happened", async () => {
    show();
    const box = await screen.findByRole("region", { name: "World betas of Indian companies" });
    fireEvent.click(within(box).getByRole("button", { name: "Send to GitHub Actions now" }));
    await waitFor(() => expect(within(box).getByRole("status").textContent).toMatch(/^Not sent: no-key: OFFLOAD_GH_TOKEN is not set\. The server computed the reduced version: 800 figures stored\.$/));
    fireEvent.click(within(box).getByRole("button", { name: "Run the reduced version here now" }));
    await waitFor(() => expect(calls).toEqual([["POST", "/api/world/admin/offload/world-betas/dispatch"], ["POST", "/api/world/admin/offload/world-betas/fallback"]]));
  });

  it("says when each task is sent and by which job (Part 14a's factor statistics: weekday nights, the impact-stats job)", async () => {
    const factor = { ...VIEW.tasks[0], name: "factor-betas", title: "Factor statistics of sectors and companies", workflow: "offload-factor-betas.yml", deadlineMin: 150,
      fallback: "the statistics of the 35 sectors and the 100 largest companies", dispatchJob: "impact-stats",
      when: "Sent on weekday nights (Monday to Friday, from 23:00 IST; the sector job has the mornings and the weekend nights) by the impact-stats job",
      job: { ...VIEW.tasks[0].job, name: "factor-betas", state: "idle", reason: "" }, runs: [] };
    VIEW.tasks.push(factor);
    try {
      show();
      const fb = await screen.findByRole("region", { name: "Factor statistics of sectors and companies" });
      expect(within(fb).getByText(/^Sent on weekday nights \(Monday to Friday, from 23:00 IST; .*\) by the impact-stats job; results due within 2.5 h, or the server computes the statistics of the 35 sectors and the 100 largest companies\.$/)).toBeTruthy();
      expect(within(fb).getByText("offload-factor-betas.yml")).toBeTruthy();
      const wb = screen.getByRole("region", { name: "World betas of Indian companies" });
      expect(within(wb).getByText(/^Sent in the NIGHT window \(from 23:00 IST\) by the offload-dispatch job; results due within 3 h/)).toBeTruthy();   // no `when`: the Part 24 default
    } finally {
      VIEW.tasks.pop();
    }
  });

  it("words states and actions plainly", () => {
    expect(stateText({ state: "idle", late: false, overdue: false })).toEqual({ label: "Up to date", tone: "ok" });
    expect(stateText({ state: "degraded", late: false, overdue: false }).label).toBe("Reduced (on the server)");
    expect(stateText({ state: "idle", late: true, overdue: true })).toEqual({ label: "Overdue", tone: "bad" });
    expect(actionText({ status: "ok", tasks: { t: { action: "dispatch", runId: "github-1", sent: true } } }, "t")).toBe("Sent to the runner as github-1.");
    expect(actionText({ status: "ok", tasks: { t: { action: "outstanding" } } }, "t")).toMatch(/already on its way/);
    expect(actionText({ status: "ok", tasks: { t: { action: "fresh" } } }, "t")).toBe("Nothing to do.");
  });

  it("an overdue offloaded task reaches the Data health banner like any other job", () => {
    const s = { healthy: false, overdue: ["world-betas"], resultsDelayed: false, dataFresh: true, supervisor: { alive: true, heartbeatAgeSeconds: 5 },
      pause: { paused: false, until: null, untilIST: null, resumesAutomatically: true }, disabledByConfig: [], degraded: [], nearLimit: [],
      jobs: [{ ...VIEW.tasks[0].job, overdue: true, ageHours: 60 }], offloaded: ["world-betas"],
      data: { checkedAt: iso(1), dataFresh: false, datasets: [{ key: "offload_world_betas", label: "World betas of Indian companies (offloaded)", status: "stale", expected: "newer than 30 h", actual: "5 Dec", lag: 60, lagUnit: "hours", jobs: ["offload-dispatch"], detail: "the previous results stay in place" }] },
      canary: { checkedAt: null, ok: null, mismatches: [] } } as JobsStatus;
    const lines = bannerLines(s).map((l) => `${l.level}: ${l.text}`);
    expect(lines.some((l) => l.startsWith("bad: world-betas is overdue: last success 60.0 h ago, promised every 30 h."))).toBe(true);
    expect(lines.some((l) => l.startsWith("bad: World betas of Indian companies (offloaded) is stale"))).toBe(true);
  });
});
