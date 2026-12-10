// @vitest-environment jsdom
// Console > World health (Global Desk Part 12, task #637, docs/WORLD.md D77 to D80): the lanes with their full detail and the offloaded tasks'
// last results; the gold set's scores with the floors, the runs and "Score now"; the labelling view, blind until this person's own label is saved,
// with the agreement as figures; the corrections log (add, withdraw); and the AI router's counts for today, with no key name or model id.
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { cleanup, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { WorldHealthAdmin, agreementLine, istInput, type Health } from "./WorldHealthAdmin";

const S = (tp: number, fp: number, fn: number, precision: number, recall: number) => ({ tp, fp, fn, precision, recall, n: 300 });
const NONE = { n: 0, stories: 0, exact: null, overlap: null, kappa: null };
const RUN = { id: 2, runAt: "2026-12-10T16:10:00+00:00", goldVersion: "2026-12-10.1", rulesVersion: "2026-12-07.1:48735aa798", taxonomyVersion: "27:c25da8d5",
  dictionary: 41000, stories: 300, below: ["entities.precision"], startedBy: "job", misses: null, seconds: 2.1,
  metrics: { drivers: S(173, 9, 22, 0.951, 0.887), entities: S(430, 40, 18, 0.915, 0.96), india: S(227, 4, 26, 0.983, 0.897) } };
const H: Health = {
  asOf: "2026-12-10T19:16:00+00:00",
  freshness: { checkedAt: "2026-12-10T19:15:00+00:00", lanes: [
    { key: "world_calendar", lane: "Economic calendar", label: "", promise: "daily", freshH: 24, staleH: 30, basis: "", jobs: ["world-calendar"], status: "stale",
      actual: "10 Dec 05:00 IST", lag: null, lagUnit: null, detail: "Nasdaq economic calendar has not given a good read yet (HTTP 403)" }] },
  gold: { version: "2026-12-10.1", taxonomyVersion: "27:c25da8d5", rulesVersion: "2026-12-07.1:48735aa798", stories: 300, drivers: 27, india: 253, withDriver: 188,
    labellers: { drivers: { "claude-592": 188, "claude-637": 112 }, entities: { "claude-637": 217, "claude-569": 83 }, india: { "claude-637": 300 } },
    floors: { drivers: { precision: 0.93, recall: 0.86 }, entities: { precision: 0.93, recall: 0.95 }, india: { precision: 0.96, recall: 0.87 } },
    measured: { on: "2026-12-10", rules: "2026-12-07.1:48735aa798", how: "", drivers: S(173, 9, 22, 0.951, 0.887), entities: S(439, 22, 9, 0.952, 0.98), india: S(227, 4, 26, 0.983, 0.897) },
    live: RUN, runs: [RUN, { ...RUN, id: 1, runAt: "2026-12-09T16:10:00+00:00", below: [] }],
    misses: [{ id: "g017", title: "RBA keeps its cash rate", drivers: { expected: [], got: ["rbi-policy"] }, entities: null, india: { expected: false, got: true } }],
    agreement: { drivers: { n: 4, stories: 4, exact: 0.75, overlap: 0.875, kappa: null }, entities: NONE, india: { n: 4, stories: 4, exact: 1, overlap: 1, kappa: 1 } },
    secondLabels: { rows: 8, people: ["Asha"], stories: 4 } },
  corrections: [
    { id: 5, createdAt: "2026-12-10T10:00:00+00:00", wrongSince: null, whatWrong: "The card said the rupee fell 2%", whatChanged: "It now says 0.2%", concernsKind: "story",
      concernsName: "Story", concernsRef: "story 4411", concernsUrl: "", byName: "Asha", withdrawnAt: null, withdrawnReason: "" },
    { id: 4, createdAt: "2026-12-09T10:00:00+00:00", wrongSince: null, whatWrong: "Added twice by mistake", whatChanged: "Added twice by mistake", concernsKind: "other",
      concernsName: "Other", concernsRef: "", concernsUrl: "", byName: "Asha", withdrawnAt: "2026-12-09T11:00:00+00:00", withdrawnReason: "added twice" }],
  kinds: [{ code: "story", name: "Story" }, { code: "driver", name: "Driver tag" }],
  ai: { asOf: "2026-12-10T19:16:00+00:00", istDay: "2026-12-11", calls: 41, fallbacks: 3, factsOnlyTotal: 2, factsOnly: { card: 2 }, providers: [
    { id: "groq", label: "Groq free tier", kind: "Groq", state: "no-key", stateWord: "Not set up", used: 0, ok: 0, fallbacks: 0, quota: 0, errors: 0, invalid: 0, cap: 1000,
      left: 1000, day: "2026-12-10", nextReset: "2026-12-11T08:00:00+00:00", counters: true },
    { id: "gemini-card", label: "Gemini cards", kind: "Google Gemini", state: "ready", stateWord: "Ready", used: 41, ok: 38, fallbacks: 3, quota: 1, errors: 2, invalid: 0,
      cap: 250, left: 209, day: "2026-12-10", nextReset: "2026-12-11T08:00:00+00:00", counters: true }] },
  offload: [{ name: "world-betas", title: "World betas of Indian companies", runner: "github", state: "failed", reason: "not sent: no-key: a key is not set on the server",
    lastSuccessAt: null, ageHours: null, slaHours: 30, late: true, lastStatus: "not-sent", lastScope: null, rows: null }],
};
const BOARD = { version: "2026-12-10.1", taxonomyVersion: "27:c25da8d5", done: 0, agreement: H.gold.agreement,
  drivers: [{ code: "us-fed", name: "US Federal Reserve" }, { code: "rupee", name: "Rupee" }],
  stories: [{ id: "g001", title: "Fed holds rates; dollar slips", indiaOutlet: false, source: "", mine: {}, first: {}, firstBy: {}, others: 1 },
    { id: "g002", title: "Monsoon arrives over Kerala", indiaOutlet: true, source: "", mine: {}, first: {}, firstBy: {}, others: 0 }] };

const calls = vi.hoisted(() => ({ sent: [] as [string, string, unknown][], reject: false }));
vi.mock("../../lib/api", async (orig) => {
  const real = await orig<typeof import("../../lib/api")>();
  return { ...real,
    apiGet: async (url: string) => (url === "/api/world/admin/health" ? H : BOARD),
    apiSend: async (method: string, url: string, body?: unknown) => {
      calls.sent.push([method, url, body]);
      if (calls.reject) throw new real.ApiError(422, { status: "invalid", detail: "What changed reads as advice (should buy); describe what happened instead." } as never);
      if (url.includes("/label")) {
        const b = body as { field: string; value: string[] };
        return { story: { ...BOARD.stories[0], mine: { [b.field]: b.value }, first: { [b.field]: ["us-fed", "broad-dollar"] }, firstBy: { [b.field]: "claude-592" } },
          done: 0, agreement: H.gold.agreement };
      }
      return H;
    } };
});
afterEach(() => { cleanup(); calls.sent.length = 0; calls.reject = false; });
const show = () => render(<QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}><WorldHealthAdmin /></QueryClientProvider>);
const box = async (name: string | RegExp) => (await screen.findByRole("heading", { level: 3, name })).closest("section")!;

describe("Console > World health (Part 12)", () => {
  it("shows each lane with its full detail and the offloaded tasks' last results", async () => {
    show();
    const l = await box("Lanes");
    expect(within(l).getByText(/Nasdaq economic calendar has not given a good read yet/)).toBeTruthy();
    expect(within(l).getByText("Behind")).toBeTruthy();
    expect(within(l).getByText("24 h / 30 h")).toBeTruthy();
    expect(within(l).getByText("World betas of Indian companies")).toBeTruthy();
    expect(within(l).getByText("none yet")).toBeTruthy();
  });

  it("shows the gold set's scores against the floors, the runs and what the last run got wrong; Score now runs it", async () => {
    show();
    const g = await box(/Gold set 2026-12-10.1/);
    expect(within(g).getByText("91.5%").className).toBe("wq-below");          // under its 93% floor
    expect(within(g).getByText(/under the floor: entities.precision/)).toBeTruthy();
    expect(within(g).getByText(/Second labels: exact 75.0% · overlap 87.5% · N = 4/)).toBeTruthy();
    expect(within(g).getAllByRole("row")).toHaveLength(3);
    expect(within(g).getByText(/RBA keeps its cash rate/)).toBeTruthy();
    fireEvent.click(within(g).getByRole("button", { name: "Score now" }));
    await waitFor(() => expect(calls.sent).toContainEqual(["POST", "/api/world/admin/gold/check", undefined]));
  });

  it("labels blind: the first label shows only after this person's own is saved", async () => {
    show();
    const lab = await box("Label the gold set");
    expect(within(lab).getByText("Fed holds rates; dollar slips")).toBeTruthy();
    expect(within(lab).queryByText(/First label/)).toBeNull();
    fireEvent.click(within(lab).getByRole("button", { name: "US Federal Reserve" }));
    expect(within(lab).getByRole("button", { name: "US Federal Reserve" }).getAttribute("aria-pressed")).toBe("true");
    fireEvent.click(within(lab).getByRole("button", { name: "Save drivers" }));
    await waitFor(() => expect(calls.sent).toContainEqual(["POST", "/api/world/admin/gold/g001/label", { field: "drivers", value: ["us-fed"] }]));
    expect(await within(lab).findByText(/First label \(claude-592\)/)).toBeTruthy();
    fireEvent.click(within(lab).getByRole("button", { name: "Next not labelled" }));
    expect(within(lab).getByText("Monsoon arrives over Kerala")).toBeTruthy();
  });

  it("adds a correction with the time typed in IST, shows the server's reason when the words advise, and withdraws an entry", async () => {
    show();
    const c = await box("Corrections log");
    fireEvent.change(within(c).getByLabelText("What was wrong"), { target: { value: "The card said the rupee fell 2% on 9 Dec" } });
    fireEvent.change(within(c).getByLabelText("What changed"), { target: { value: "It now says 0.2%, the RBI reference rate" } });
    fireEvent.change(within(c).getByLabelText("Wrong from (IST, if known)"), { target: { value: "2026-12-09T09:30" } });
    fireEvent.click(within(c).getByRole("button", { name: "Add to the log" }));
    await waitFor(() => expect(calls.sent[0]?.[1]).toBe("/api/world/admin/corrections"));
    expect(calls.sent[0][2]).toMatchObject({ whatWrong: "The card said the rupee fell 2% on 9 Dec", concernsKind: "story", wrongSince: "2026-12-09T09:30:00+05:30" });
    calls.reject = true;
    fireEvent.change(within(c).getByLabelText("What was wrong"), { target: { value: "The card said the rupee fell 2% on 9 Dec" } });
    fireEvent.change(within(c).getByLabelText("What changed"), { target: { value: "Readers should buy gold now" } });
    fireEvent.click(within(c).getByRole("button", { name: "Add to the log" }));
    expect(await within(c).findByText(/reads as advice/)).toBeTruthy();
    calls.reject = false;
    expect(within(c).getAllByRole("button", { name: "Withdraw" })).toHaveLength(1);           // the withdrawn entry has none
    expect(within(c).getByText(/withdrawn .*: added twice/)).toBeTruthy();
    fireEvent.change(within(c).getByLabelText("Reason to withdraw"), { target: { value: "added in error" } });
    fireEvent.click(within(c).getByRole("button", { name: "Withdraw" }));
    await waitFor(() => expect(calls.sent).toContainEqual(["POST", "/api/world/admin/corrections/5/withdraw", { reason: "added in error" }]));
  });

  it("shows the AI router's counts for today, never a key name or a model id", async () => {
    show();
    const a = await box("AI usage today");
    expect(within(a).getByText(/41 calls, 3 moved on to the next provider, 2 ended on the facts-only result \(IST day 2026-12-11\)/)).toBeTruthy();
    expect(within(a).getByText("Not set up")).toBeTruthy();
    expect(within(a).getByText("209 of 250")).toBeTruthy();
    expect(within(a).getByText(/Facts-only today by task: card 2/)).toBeTruthy();
    expect(a.textContent).not.toMatch(/_API_KEY|_TOKEN|modelId/);
  });
});

describe("helpers", () => {
  it("reads an IST time and writes an agreement line", () => {
    expect(istInput("2026-12-09T09:30")).toBe("2026-12-09T09:30:00+05:30");
    expect(istInput("")).toBeNull();
    expect(agreementLine(NONE)).toBe("no second labels yet");
    expect(agreementLine({ n: 4, stories: 4, exact: 1, overlap: 1, kappa: 1 })).toBe("exact 100.0% · overlap 100.0% · kappa 1.00 · N = 4");
  });
});
