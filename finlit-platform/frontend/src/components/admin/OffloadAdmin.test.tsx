// @vitest-environment jsdom
// Global Desk Part 24 (docs/WORLD.md): Console > Data health > Offloaded work. Each offloaded task with where it runs, its state (the same row as
// /api/jobs/status), the results held, every run with its reason, the setup (secret and dispatch key), and the two actions (POST).
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { cleanup, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { OffloadAdmin, actionText, heldText, stateText, type OffloadRun, type OffloadView } from "./OffloadAdmin";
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

  it("shows Part 14b's analogs and event studies: episodes per rule and events per kind, with the figures that have N of 8 or more", async () => {
    const an = { ...VIEW.tasks[0], name: "analog-stats", title: "Analogs and event studies of sectors", workflow: "offload-analog-stats.yml", deadlineMin: 150,
      fallback: "the 35 sectors' analogs and event studies (no single companies, 100 placebo draws)", dispatchJob: "impact-stats",
      when: "Sent on weekday nights (Monday to Friday, from 23:00 IST; the sector job has the mornings and the weekend nights) by the impact-stats job, after the factor statistics",
      job: { ...VIEW.tasks[0].job, name: "analog-stats", state: "degraded", reason: "the server computed the 35 sectors' analogs" },
      runs: [run({ runId: "server-202612082330-0a1b2c", runner: "server", runnerLabel: "the server (fallback)", scope: "reduced", inputs: 35, rows: 1056 })],
      results: { rows: 1056, companies: 0, asOf: "2026-12-04", computedAt: iso(30), fullCompanies: 0, reducedCompanies: 0, factors: {}, windows: [1, 5, 20], examples: [],
        snapshotId: "an-20261204-0123456789ab", scope: "reduced" as const, nTooSmall: 640,
        note: "Computed by FinLit ... Past co-movement, not a forecast. Snapshot an-20261204-0123456789ab: 71 episodes, 158 events, 35 sectors.",
        analogs: { sectors: 35, episodes: 71, eventCount: 158,
          triggers: [{ key: "brent_up_5pct_week", label: "Brent up 5% or more in a week", episodes: 11, open: 1, first: "2023-09-04", last: "2026-10-16", figures: 35 },
            { key: "us10y_down_25bp_week", label: "US 10-year yield down 25 bp or more in a week", episodes: 3, open: 0, first: "2024-08-02", last: "2025-04-11", figures: 0 }],
          events: [{ key: "tariff", label: "tariff announcements", events: 96, used: 96, first: "2023-09-12", last: "2026-12-01", figures: 35, identification: "checked" },
            { key: "peer_guidance_cut", label: "guidance cuts by global peers", events: 0, used: 0, first: null, last: null, figures: 0, identification: "unverified" }] } } };
    VIEW.tasks.push(an);
    try {
      show();
      const box = await screen.findByRole("region", { name: "Analogs and event studies of sectors" }), g = within(box);
      expect(g.getByText("71 episodes · 158 events · 35 sectors · 1,056 figures (640 with N too small) · Data to 2026-12-04 · Stored 30 min ago · from the server's reduced run")).toBeTruthy();
      expect(g.getByText("offload-analog-stats.yml")).toBeTruthy();
      expect(box.querySelector(".wd-off-runs thead")?.textContent).toContain("Sectors in");
      const trig = box.querySelectorAll(".wd-off-analogs tbody tr");
      expect(trig.length).toBe(2);
      expect(trig[0].textContent).toBe("Brent up 5% or more in a week11 (+1 still open)2023-09-04 to 2026-10-1635");
      const ev = box.querySelectorAll(".wd-off-events tbody tr");
      expect(ev[0].textContent).toBe("tariff announcements96962023-09-12 to 2026-12-0135");
      expect(ev[1].textContent).toContain("matching rule not yet checked by hand");
      expect(ev[1].textContent).toContain("—");
      expect(g.getByText(/Past co-movement, not a forecast/)).toBeTruthy();
    } finally {
      VIEW.tasks.pop();
    }
  });

  it("shows our own writer's answers (task #814): kept, dropped, packs sent to the model, and the facts-only version said plainly", () => {
    const base = VIEW.tasks[0].results;
    const r = { ...base, ownWriter: true as const, packs: 150, toWrite: 41, kept: 23, dropped: { unsupported: 9, untraced: 4 }, writer: "model" as const,
      model: "Qwen/Qwen3-1.7B-GGUF@90862c4b9d27/Qwen3-1.7B-Q8_0.gguf", licence: "Apache-2.0", score: null, live: { ready: false, daysPassed: 0, daysNeeded: 14 } };
    expect(heldText(r)).toMatch(/^23 answers kept · 13 dropped · 150 packs \(41 sent to the model\) · Data to 2026-12-04/);
    expect(heldText({ ...r, writer: "facts" })).toContain("the server's facts-only version (no model)");
    expect(heldText(base)).toMatch(/^2,140 companies/);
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
