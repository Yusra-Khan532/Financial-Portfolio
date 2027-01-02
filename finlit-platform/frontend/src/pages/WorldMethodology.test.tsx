// @vitest-environment jsdom
// Methodology and corrections (/world/methodology; Global Desk Part 12, task #637, docs/WORLD.md D77 to D80). The page explains how stories are
// formed, tagged and linked to India; lists every lane with its promise, limits, state and last good read (with the check's time and the lane
// count); shows the gold set's scores with their time, N and versions, who labelled it and the team's second labels; lists the corrections with
// what was wrong, what changed, when and by whom; and makes no claim about markets. The figures here are made up for the test.
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { cleanup, render, screen, within } from "@testing-library/react";
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { MemoryRouter, Route, Routes } from "react-router";
import { afterEach, describe, expect, it, vi } from "vitest";
import { hoursText, laneState, scoreLine, share, shownScore, type Methodology } from "../lib/worldQuality";
import { WorldMethodologyPage } from "./WorldMethodology";

const S = (tp: number, fp: number, fn: number, precision: number, recall: number) => ({ tp, fp, fn, precision, recall, n: 300 });
const M: Methodology = {
  asOf: "2026-12-10T19:16:00+00:00",
  freshness: { checkedAt: "2026-12-10T19:15:00+00:00", lanes: [
    { key: "world_wire", lane: "Official wire", label: "", promise: "every 30 minutes", freshH: 0.5, staleH: 2, basis: "", jobs: ["world-wire"],
      status: "fresh", actual: "11 Dec 00:40 IST", lag: 0.1, lagUnit: "hours", detail: "" },
    { key: "world_calendar", lane: "Economic calendar", label: "", promise: "daily", freshH: 24, staleH: 30, basis: "", jobs: ["world-calendar"],
      status: "stale", actual: "10 Dec 05:00 IST", lag: null, lagUnit: null, detail: "Nasdaq economic calendar has not given a good read yet (HTTP 403 from api.nasdaq.com)" },
    { key: "world_tags", lane: "Driver labels", label: "", promise: "every hour", freshH: 1, staleH: 3, basis: "", jobs: ["world-tag"],
      status: null, actual: null, lag: null, lagUnit: null, detail: "" },
  ] },
  gold: {
    version: "2026-12-10.1", taxonomyVersion: "27:c25da8d5", rulesVersion: "2026-12-07.1:48735aa798", stories: 300, drivers: 27, india: 253, withDriver: 188,
    labellers: { drivers: { "auto-592": 188, "auto-637": 112 }, entities: { "auto-637": 217, "auto-569": 83 }, india: { "auto-637": 300 } },
    floors: { drivers: { precision: 0.93, recall: 0.86 }, entities: { precision: 0.93, recall: 0.95 }, india: { precision: 0.96, recall: 0.87 } },
    measured: { on: "2026-12-10", rules: "2026-12-07.1:48735aa798", how: "tests/test_world_gold.py", drivers: S(173, 9, 22, 0.951, 0.887),
      entities: S(439, 22, 9, 0.952, 0.98), india: S(227, 4, 26, 0.983, 0.897) },
    live: null,
    second: { rows: 0, stories: 0, people: 0, agreement: { drivers: { n: 0, stories: 0, exact: null, overlap: null, kappa: null },
      entities: { n: 0, stories: 0, exact: null, overlap: null, kappa: null }, india: { n: 0, stories: 0, exact: null, overlap: null, kappa: null } } },
  },
  corrections: [{ id: 3, createdAt: "2026-12-10T10:00:00+00:00", wrongSince: "2026-12-09T04:00:00+00:00", whatWrong: "The card said the rupee fell 2% on 9 Dec",
    whatChanged: "It now says 0.2%, the RBI reference rate", concernsKind: "story", concernsName: "Story", concernsRef: "story 4411", concernsUrl: "/world/stories/4411",
    byName: "FinLit desk" }],
};
const data = vi.hoisted(() => ({ m: null as Methodology | null, fail: false, desk: true }));
vi.mock("../lib/api", async (orig) => {
  const real = await orig<typeof import("../lib/api")>();
  return { ...real, apiGet: async (url: string) => {
    if (url === "/api/world/status") return { desk: data.desk };
    if (data.fail) throw new real.ApiError(503, { status: "updating" } as never);
    if (url === "/api/world/methodology") return data.m ?? M;
    throw new Error(url);
  } };
});
afterEach(() => { cleanup(); data.m = null; data.fail = false; data.desk = true; });
const show = () => render(
  <QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}>
    <MemoryRouter initialEntries={["/world/methodology"]}><Routes><Route path="/world/methodology" element={<WorldMethodologyPage />} /></Routes></MemoryRouter>
  </QueryClientProvider>);

describe("Methodology and corrections page (task #637)", () => {
  it("explains how a story is formed, tagged and linked to India", async () => {
    show();
    expect(await screen.findByRole("heading", { level: 1, name: "Methodology and corrections" })).toBeTruthy();
    const how = (await screen.findByRole("heading", { level: 2, name: "How the desk works" })).closest("section")!;
    for (const h of ["A story", "Its driver labels", "Its link to India"]) expect(within(how).getByRole("heading", { level: 3, name: h })).toBeTruthy();
    expect(within(how).getByText(/No AI decides a label/)).toBeTruthy();
    expect((await within(how).findByRole("link", { name: "driver library" })).getAttribute("href")).toBe("/world/drivers");
  });
  it("task #660 (P14): while the Global Desk is closed the driver library is named, not linked", async () => {
    data.desk = false; show();
    const how = (await screen.findByRole("heading", { level: 2, name: "How the desk works" })).closest("section")!;
    expect(how.textContent).toContain("driver library");
    expect(within(how).queryByRole("link", { name: "driver library" })).toBeNull();
  });

  it("lists every lane with its promise, limits, state and last good read, and when the states were checked", async () => {
    show();
    const lanes = (await screen.findByRole("heading", { level: 2, name: "Sources and lanes" })).closest("section")!;
    expect(within(lanes).getByText(/States as of 11 Dec 2026, 12:45 am IST/)).toBeTruthy();
    expect(within(lanes).getByText(/3 lanes/)).toBeTruthy();
    const rows = within(lanes).getAllByRole("row").slice(1);
    expect(rows).toHaveLength(3);
    expect(within(rows[0]).getByText("30 minutes")).toBeTruthy();
    expect(within(rows[0]).getByText("On time")).toBeTruthy();
    expect(within(rows[1]).getByText("Behind")).toBeTruthy();
    expect(within(rows[1]).getByText(/Nasdaq economic calendar has not given a good read yet/)).toBeTruthy();
    expect(within(rows[1]).getByText("10 Dec 05:00 IST")).toBeTruthy();
    expect(within(rows[2]).getByText("Not checked yet")).toBeTruthy();
    expect(within(lanes).getByRole("link", { name: "Global Desk sources" }).getAttribute("href")).toBe("/world/sources");
  });

  it("shows the gold set's scores with their time, N, versions and floors, and says honestly who labelled it", async () => {
    show();
    const g = (await screen.findByRole("heading", { level: 2, name: /the gold set/ })).closest("section")!;
    // task #660 (SW-15): the versions read as dates, not ISO ("gold set 2026-12-10.1")
    expect(within(g).getByText(/Measured in FinLit's build checks on 10 Dec 2026 · N = 300 stories · gold set of 10 Dec 2026 \(v1\)/)).toBeTruthy();
    expect(within(g).getByText(/rules of 7 Dec 2026 \(v1, 48735aa798\)/)).toBeTruthy();
    expect(g.textContent).not.toMatch(/\b20\d\d-\d\d-\d\d\b/);
    expect(within(g).getByText(/taxonomy 27:c25da8d5/)).toBeTruthy();
    const d = within(g).getByRole("heading", { level: 3, name: "Driver labels" }).closest("article")!;
    expect(within(d).getByText("95.1%")).toBeTruthy();
    expect(within(d).getByText("88.7%")).toBeTruthy();
    expect(within(d).getByText(/173 right, 9 extra, 22 missed labels/)).toBeTruthy();
    expect(within(d).getByText(/The build fails under 93.0% precision or 86.0% recall/)).toBeTruthy();
    expect(within(g).getByText(/not by a person/)).toBeTruthy();
    expect(within(g).getByText(/task #592: 188 · task #637: 112/)).toBeTruthy();
    expect(within(g).getByText(/None has been added yet/)).toBeTruthy();
    expect(within(g).getByText(/It is not a measure of markets, prices or returns/)).toBeTruthy();
  });

  it("uses the server's live score when there is one, and the team's agreement once second labels exist", async () => {
    data.m = { ...M, gold: { ...M.gold, live: { runAt: "2026-12-10T16:10:00+00:00", goldVersion: "2026-12-10.1", rulesVersion: "2026-12-07.1:48735aa798",
      taxonomyVersion: "27:c25da8d5", dictionary: 41000, stories: 300, below: [], startedBy: "job",
      metrics: { drivers: S(170, 8, 25, 0.955, 0.872), entities: S(430, 30, 18, 0.935, 0.96), india: S(225, 4, 28, 0.983, 0.889) } },
    second: { rows: 40, stories: 20, people: 2, agreement: { drivers: { n: 20, stories: 20, exact: 0.85, overlap: 0.9, kappa: null },
      entities: { n: 10, stories: 10, exact: 0.8, overlap: 0.88, kappa: null }, india: { n: 10, stories: 10, exact: 1, overlap: 1, kappa: null } } } } };
    show();
    const g = (await screen.findByRole("heading", { level: 2, name: /the gold set/ })).closest("section")!;
    expect(within(g).getByText(/Scored on the server on 10 Dec 2026, 9:40 pm IST · N = 300 stories/)).toBeTruthy();
    expect(within(g).getByText("95.5%")).toBeTruthy();
    expect(within(g).getByText(/40 second labels on 20 stories \(2 people\).*85.0% of driver labels \(N = 20\)/)).toBeTruthy();
  });

  it("lists each correction with what was wrong, what changed, when and by whom, linked to what it concerns", async () => {
    show();
    const c = (await screen.findByRole("heading", { level: 2, name: "Corrections" })).closest("section")!;
    const item = within(c).getByRole("listitem");
    expect(within(item).getByText("The card said the rupee fell 2% on 9 Dec")).toBeTruthy();
    expect(within(item).getByText("It now says 0.2%, the RBI reference rate")).toBeTruthy();
    expect(within(item).getByText(/Wrong from 9 Dec 2026, 9:30 am IST; corrected 10 Dec 2026, 3:30 pm IST by FinLit desk/)).toBeTruthy();
    expect(within(item).getByRole("link", { name: "story 4411" }).getAttribute("href")).toBe("/world/stories/4411");
    expect(screen.getByRole("link", { name: "Corrections (1)" }).getAttribute("href")).toBe("#corrections");
  });

  it("says so when nothing has been corrected, and when the page cannot load", async () => {
    data.m = { ...M, corrections: [] };
    show();
    expect(await screen.findByText("No corrections have been logged yet.")).toBeTruthy();
    cleanup();
    data.fail = true;
    show();
    expect(await screen.findByRole("alert")).toBeTruthy();
  });

  it("describes and never advises, and publishes no market or performance claim", async () => {
    show();
    await screen.findByRole("heading", { level: 2, name: "Corrections" });
    const text = document.body.textContent || "";
    expect(text).not.toMatch(/\b(buy|sell|hold|accumulate|target|top pick|multibagger|hit rate|outperform|beat the market|returns? of)\b/i);
    expect(text).toMatch(/not investment advice/);
  });
});

describe("lib/worldQuality", () => {
  it("writes the figures", () => {
    expect(share(0.951)).toBe("95.1%");
    expect(share(null)).toBe("—");
    expect(hoursText(0.5)).toBe("30 minutes");
    expect(hoursText(1)).toBe("1 hour");
    expect(hoursText(30)).toBe("30 hours");
    expect(laneState("stale")).toEqual({ word: "Behind", tone: "wd-t-bad" });
    expect(laneState(null).word).toBe("Not checked yet");
    expect(scoreLine("india", S(1, 2, 3, 0, 0))).toBe("1 right, 2 extra, 3 missed stories");
    expect(shownScore(M.gold)).toMatchObject({ source: "ci", n: 300, when: "10 Dec 2026" });
  });
});

describe("links to the page", () => {
  it("from /world/sources and from the impact card", () => {
    const src = readFileSync(join(__dirname, "WorldSources.tsx"), "utf8");
    expect(src).toContain('to="/world/methodology"');
    const card = readFileSync(join(__dirname, "../components/world/ImpactCard.tsx"), "utf8");
    expect(card).toContain('to="/world/methodology"');
  });
});
