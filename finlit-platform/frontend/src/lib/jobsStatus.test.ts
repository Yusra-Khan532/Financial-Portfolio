import { describe, expect, it } from "vitest";
import { bannerLines, resultsDelayedNote, type JobsStatus } from "./jobsStatus";

const ok: JobsStatus = { healthy: true, overdue: [], resultsDelayed: false, dataFresh: true, supervisor: { alive: true, heartbeatAgeSeconds: 20 }, pause: { paused: false, until: null, untilIST: null, resumesAutomatically: true },
  disabledByConfig: [], jobs: [], data: { checkedAt: "2026-10-31T08:00:00Z", dataFresh: true, datasets: [] }, canary: { checkedAt: null, ok: null, mismatches: [] } };
const job = (o: object) => ({ name: "technicals", state: "waiting", reason: "waiting for memory", ageHours: 456, slaHours: 12, late: true, overdue: true, consecutiveFailures: 0, disabledByConfig: false, disabledReason: null, lastSuccessAt: null, nextDueAt: null, ...o });

describe("results line", () => {
  it("is neutral and only appears when the results jobs are late", () => {
    expect(resultsDelayedNote({ resultsDelayed: true })).toBe("Results refresh is delayed; we are retrying.");
    expect(resultsDelayedNote({ resultsDelayed: false })).toBeNull();
    expect(resultsDelayedNote(undefined)).toBeNull();
  });
});

describe("admin banner lines", () => {
  it("is empty when everything is fine", () => expect(bannerLines(ok)).toEqual([]));
  it("lists overdue jobs, stale datasets, a dead supervisor and refused keys as problems", () => {
    const lines = bannerLines({ ...ok, supervisor: { alive: false, heartbeatAgeSeconds: 900 }, credentials: [{ provider: "dhan", detail: "HTTP 401" }], jobs: [job({}) as never],
      data: { checkedAt: null, dataFresh: false, datasets: [{ key: "technicals", label: "Technical views", status: "stale", expected: "2026-10-30", actual: "2026-10-12", lag: 18, lagUnit: "days", jobs: ["technicals"], detail: "506 of 510 behind" }] } });
    expect(lines.every((l) => l.level === "bad")).toBe(true);
    expect(lines.map((l) => l.text).join("\n")).toMatch(/supervisor is not reporting[\s\S]*Dhan key is not accepted[\s\S]*technicals is overdue: last success 456\.0 h ago, promised every 12 h[\s\S]*Technical views is stale: expected 2026-10-30, found 2026-10-12/);
  });
  it("lists the pause and config switches as notes, not problems", () => {
    const lines = bannerLines({ ...ok, pause: { paused: true, until: "x", untilIST: "31 Oct 14:35 IST", resumesAutomatically: true }, disabledByConfig: [{ name: "mf", reason: "ETF and fund loads are switched off: set FUND_LOADS_ENABLED=1" }] });
    expect(lines.map((l) => l.level)).toEqual(["warn", "warn"]);
    expect(lines[1].text).toContain("paused until 31 Oct 14:35 IST; they resume automatically");
  });
  it("shows a degraded job as a note and a results dataset with buckets as before", () => {
    const lines = bannerLines({ ...ok, degraded: [{ name: "facts", reason: "ter step failed: ConnectTimeout" }], canary: { checkedAt: null, ok: null, mismatches: [], watching: [{ symbol: "TCS", field: "price", diffPercent: 1 }] },
      data: { checkedAt: null, dataFresh: true, datasets: [{ key: "results", label: "Quarterly results", status: "fresh", expected: null, actual: "323 of 946", lag: 0, lagUnit: "days", jobs: ["results"], detail: "Nothing for us to fix",
        buckets: { filled: { count: 623, oldest: null }, waiting_for_provider: { count: 323, oldest: "2026-10-30" }, queued: { count: 0, oldest: null }, gave_up: { count: 0, oldest: null }, ours_to_fix: { count: 0, oldest: null } } }] } });
    expect(lines).toEqual([{ level: "warn", text: "facts finished degraded (the last good figures stay in use): ter step failed: ConnectTimeout" }]);
  });

  it("names a stored-reports shortfall as a problem with the largest missing, and an old count as a note", () => {
    const top = (n: number, stored: number, minPct: number) => ({ top: n, companies: n, reports: stored, stored, pct: Math.round((1000 * stored) / n) / 10, minPct, ok: (100 * stored) / n >= minPct });
    const cov = { at: "2026-12-21T13:51:00Z", ok: false, reason: "x", tops: [top(1000, 990, 98), top(2500, 2016, 95)],
      missing: { top: 2500, count: 484, largest: ["RBLBANK", "METROBRAND", "GODIGIT", "ASTRAZEN", "BIKAJI", "KSB"].map((symbol, i) => ({ rank: i + 1, symbol, name: null, report: false })) },
      lenders: { top: 2500, afterInterest: { top: 40, all: 90 }, pending: { top: 5, all: 120 } } };
    expect(bannerLines({ ...ok, storedCoverage: cov })).toEqual([{ level: "bad",
      text: "Stored company reports are below the minimum: top 2,500 has 2,016 of 2,500 (80.6%, minimum 95%). Largest missing: RBLBANK, METROBRAND, GODIGIT, ASTRAZEN, BIKAJI." }]);
    expect(bannerLines({ ...ok, storedCoverage: { ...cov, ok: true, old: true, ageHours: 60, tops: [top(1000, 990, 98), top(2500, 2400, 95)] } }))
      .toEqual([{ level: "warn", text: "The stored-reports count is 60 h old: the nightly refresh or the prune has not measured it since." }]);
    expect(bannerLines({ ...ok, storedCoverage: { at: null, ok: null, reason: null, tops: [], missing: null, lenders: null } })).toEqual([]);
  });

  it("warns before a job fails: close to its time limit, or it reached the limit recently", () => {
    const lines = bannerLines({ ...ok, nearLimit: [{ name: "coverage", usePct: 76, limitMin: 22, timedOut: false }, { name: "logos", usePct: 100, limitMin: 30, timedOut: true }] });
    expect(lines).toEqual([
      { level: "warn", text: "coverage is using 76% of its 22-minute time limit: it needs attention before it starts failing." },
      { level: "warn", text: "logos reached its 30-minute time limit recently: it needs its work split or its limit raised before it starts failing." },
    ]);
    expect(bannerLines({ ...ok, nearLimit: [] })).toEqual([]);
  });

  it("says as information, last, that a job stopped itself by design; any other long run stays a warning", () => {
    const quotes = { name: "quotes", usePct: 78, limitMin: 10, timedOut: false, ownDeadlineMin: 7, byDesign: true, longestMin: 7.8, leftMin: 2.2 };
    const docs = { name: "doc-search-test", usePct: 85, limitMin: 35, timedOut: false, ownDeadlineMin: 25, byDesign: false, longestMin: 29.8, leftMin: 5.2 };
    expect(bannerLines({ ...ok, nearLimit: [quotes, docs] })).toEqual([
      { level: "warn", text: "doc-search-test is using 85% of its 35-minute time limit: it needs attention before it starts failing." },
      { level: "info", text: "quotes stops itself at 7 of its 10 minutes by design; its longest recent run took 7.8, 2.2 minutes left to the limit." },
    ]);
    expect(bannerLines({ ...ok, nearLimit: [{ ...quotes, timedOut: true }] })[0].level).toBe("warn");
  });
});
