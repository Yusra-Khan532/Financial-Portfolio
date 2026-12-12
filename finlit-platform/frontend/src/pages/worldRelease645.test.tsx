// @vitest-environment jsdom
// Global Desk Part 16 (task #645, docs/WORLD.md D105-D108).
//   * The fixed disclaimer, verbatim, on every Global Desk page: the layout's Disclaimer box leads with it on every /world address, and each world
//     page's own disclaimer line ends with it (printed from lib/pageDisclaimer.ts, the one source).
//   * world_public_metrics: the impact engine v2's gold-set scores are absent from /world/methodology while the server leaves them out (switch
//     off), present once it sends them (switch on), and marked "administrators only" for an administrator's preview.
//   * Console > World health > Release switches: each switch with what it releases, its state and a toggle (PUT /api/admin/features/{name}), and
//     the desk's retention with last night's housekeeping.
// The figures here are made up for the test.
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { cleanup, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { readFileSync, readdirSync } from "node:fs";
import { join } from "node:path";
import { MemoryRouter, Route, Routes } from "react-router";
import { afterEach, describe, expect, it, vi } from "vitest";
import { WorldHealthAdmin, type Health } from "../components/admin/WorldHealthAdmin";
import { PageDisclaimer } from "../components/PageDisclaimer";
import { FIXED_DISCLAIMER, disclaimerFor, withFixed } from "../lib/pageDisclaimer";
import { v2Figures, v2Shown, type Methodology } from "../lib/worldQuality";
import { WorldMethodologyPage } from "./WorldMethodology";

const SRC = join(process.cwd(), "src");
const S = (tp: number, fp: number, fn: number, precision: number, recall: number) => ({ tp, fp, fn, precision, recall, n: 300 });
const NONE = { n: 0, stories: 0, exact: null, overlap: null, kappa: null };
const GOLD = {
  version: "2026-12-10.1", taxonomyVersion: "27:c25da8d5", rulesVersion: "2026-12-07.1:48735aa798", stories: 300, drivers: 27, india: 253, withDriver: 188,
  labellers: { drivers: { "auto-592": 188 }, entities: { "auto-637": 300 }, india: { "auto-637": 300 } },
  floors: { drivers: { precision: 0.93, recall: 0.86 }, entities: { precision: 0.93, recall: 0.95 }, india: { precision: 0.96, recall: 0.87 } },
  measured: { on: "2026-12-10", rules: "2026-12-07.1:48735aa798", how: "", drivers: S(173, 9, 22, 0.951, 0.887), entities: S(439, 22, 9, 0.952, 0.98),
    india: S(227, 4, 26, 0.983, 0.897) },
  live: null,
  second: { rows: 0, stories: 0, people: 0, agreement: { drivers: NONE, entities: NONE, india: NONE } },
};
const V2_MEASURED = { events: { n: 300, correct: 293, accuracy: 0.977, byRules: 215, byRouter: 85 }, links: { tp: 439, fp: 3, fn: 9, precision: 0.993, recall: 0.98 },
  cards: { cases: 200, cited: 1, lint: 1 } };
const V2_FLOORS = { events: { accuracy: 0.95 }, links: { precision: 0.97 }, cards: { cited: 1, lint: 1 } };
const OFF = { asOf: "2026-12-10T19:16:00+00:00", freshness: { checkedAt: null, lanes: [] }, gold: GOLD, corrections: [],
  publicMetrics: { shown: false, adminOnly: false } } as unknown as Methodology;
const withV2 = (adminOnly: boolean) => ({ ...OFF, publicMetrics: { shown: true, adminOnly },
  gold: { ...GOLD, measured: { ...GOLD.measured, ...V2_MEASURED }, floors: { ...GOLD.floors, ...V2_FLOORS } } }) as unknown as Methodology;

const FLAGS = [
  { name: "world_desk", label: "Global Desk for members", releases: "The World menu and the desk's pages for members.", enabled: true, known: true, updatedAt: "2026-12-01T10:00:00+00:00" },
  { name: "world_company_stats", label: "Company-level statistics", releases: "Statistics about single companies: each company's betas and its own event-study figures.",
    enabled: false, known: true, updatedAt: null },
  { name: "world_alerts", label: "Global Desk alerts", releases: "Alerts from the Global Desk (Part 19).", enabled: false, known: true, updatedAt: null },
  { name: "world_public_metrics", label: "New public metrics", releases: "The impact engine v2's scores on the gold set on the Methodology page.", enabled: false, known: true, updatedAt: null },
];
const HEALTH = {
  asOf: "2026-12-10T19:16:00+00:00", freshness: { checkedAt: null, lanes: [] },
  gold: { ...GOLD, runs: [], misses: [], agreement: { drivers: NONE, entities: NONE, india: NONE }, secondLabels: { rows: 0, people: [], stories: 0 } },
  corrections: [], kinds: [], offload: [],
  ai: { asOf: "2026-12-10T19:16:00+00:00", istDay: "2026-12-11", calls: 0, fallbacks: 0, factsOnlyTotal: 0, factsOnly: null, providers: [] },
  flags: FLAGS,
  retention: { rules: [
    { table: "impact_cards", days: 400, kind: "audit", keeps: "the card each story shows now and every card waiting for review" },
    { table: "world_classify_runs", days: 90, kind: "run log", keeps: "the newest run" },
    { table: "world_briefs", days: 400, kind: "audit", keeps: "the newest morning and evening edition" }],
    last: { status: "ok", at: "2026-12-10T16:10:00+00:00", deleted: { impact_cards: 0, world_classify_runs: 12 }, skipped: { world_briefs: "no such table" }, problems: [] } },
} as unknown as Health;

const data = vi.hoisted(() => ({ m: null as unknown, sent: [] as [string, string, unknown][] }));
vi.mock("../lib/api", async (orig) => {
  const real = await orig<typeof import("../lib/api")>();
  return { ...real,
    apiGet: async (url: string) => {
      if (url === "/api/world/methodology") return data.m;
      if (url === "/api/world/admin/health") return HEALTH;
      if (url === "/api/world/admin/gold") return { version: "x", taxonomyVersion: "x", stories: [], drivers: [], done: 0, agreement: { drivers: NONE, entities: NONE, india: NONE } };
      throw new Error(url);
    },
    apiSend: async (method: string, url: string, body?: unknown) => { data.sent.push([method, url, body]); return { ok: true }; },
  };
});
afterEach(() => { cleanup(); data.m = null; data.sent = []; });
const client = () => new QueryClient({ defaultOptions: { queries: { retry: false } } });

describe("the fixed disclaimer on every Global Desk page (task #645)", () => {
  const app = readFileSync(join(SRC, "App.tsx"), "utf8");
  const routes = [...app.matchAll(/<Route path="(world[^"]*)"/g)].map((m) => "/" + m[1].replace(/:(\w+)/g, "x"));

  it("the layout's Disclaimer box leads with it, verbatim, on every /world address", () => {
    expect(routes.length).toBeGreaterThanOrEqual(10);
    for (const r of ["/world", ...routes]) expect(disclaimerFor(r)?.lead, r).toBe(FIXED_DISCLAIMER);
    render(<MemoryRouter initialEntries={["/world/brief"]}><PageDisclaimer /></MemoryRouter>);
    expect(screen.getByText(FIXED_DISCLAIMER, { selector: "b" })).toBeTruthy();
  });

  it("every world page's own disclaimer line is printed through the one source", () => {
    const pages = readdirSync(join(SRC, "pages")).filter((f) => /^World\w*\.tsx$/.test(f) && !f.includes(".test."));
    expect(pages.length).toBeGreaterThanOrEqual(10);
    for (const f of pages) {
      const src = readFileSync(join(SRC, "pages", f), "utf8");
      const own = /(?:disclaimer|DISCLAIMER|-disc")/.test(src);
      if (f === "WorldStory.tsx") { expect(src).toContain("<ReadingPane"); continue; }   // its line is ReadingPane's, checked below
      expect(own, f).toBe(true);
      expect(/withFixed\(|\{FIXED_DISCLAIMER\}/.test(src), f).toBe(true);
      expect(src.includes('"Information only, not investment advice."'), f).toBe(false);      // never a copy of its own
    }
    for (const f of ["CoverageStrip.tsx", "ImpactCard.tsx", "ImpactCardV2.tsx", "ReadingPane.tsx"]) {
      expect(readFileSync(join(SRC, "components", "world", f), "utf8"), f).toMatch(/withFixed\(/);
    }
  });

  it("withFixed keeps a page's own words and ends with the fixed line once", () => {
    expect(withFixed("Describes the desk; not a recommendation.")).toBe(`Describes the desk; not a recommendation. ${FIXED_DISCLAIMER}`);
    expect(withFixed(`Describes. ${FIXED_DISCLAIMER}`)).toBe(`Describes. ${FIXED_DISCLAIMER}`);
    expect(withFixed(null)).toBe(FIXED_DISCLAIMER);
  });

  it("the methodology page prints it verbatim", async () => {
    data.m = OFF;
    render(<QueryClientProvider client={client()}><MemoryRouter initialEntries={["/world/methodology"]}>
      <Routes><Route path="/world/methodology" element={<WorldMethodologyPage />} /></Routes></MemoryRouter></QueryClientProvider>);
    expect(await screen.findByText((_t, el) => el?.className === "wd-disc" && (el.textContent ?? "").endsWith(FIXED_DISCLAIMER))).toBeTruthy();
  });
});

describe("world_public_metrics on /world/methodology (task #645, D107)", () => {
  const show = () => render(<QueryClientProvider client={client()}><MemoryRouter initialEntries={["/world/methodology"]}>
    <Routes><Route path="/world/methodology" element={<WorldMethodologyPage />} /></Routes></MemoryRouter></QueryClientProvider>);

  it("while the switch is off the v2 scores are absent; Part 12's three scores stay", async () => {
    data.m = OFF;
    show();
    expect(await screen.findByRole("heading", { level: 3, name: "Driver labels" })).toBeTruthy();
    expect(screen.queryByTestId("wq-v2")).toBeNull();
    expect(screen.queryByText("The impact engine v2 on the same stories")).toBeNull();
    expect(screen.queryByText("97.7%")).toBeNull();
  });

  it("once on, they are present with their floors", async () => {
    data.m = withV2(false);
    show();
    const box = await screen.findByTestId("wq-v2");
    expect(within(box).getByRole("heading", { level: 3, name: "The impact engine v2 on the same stories" })).toBeTruthy();
    for (const h of ["Event types", "Entity links after v2", "Impact cards"]) expect(within(box).getByRole("heading", { level: 3, name: h })).toBeTruthy();
    expect(within(box).getByText("97.7%")).toBeTruthy();
    expect(within(box).getByText("99.3%")).toBeTruthy();
    expect(within(box).getByText("The build fails under 95.0% of event types right.")).toBeTruthy();
    expect(within(box).queryByText(/administrators only/)).toBeNull();
  });

  it("an administrator's preview says visitors do not see it yet", async () => {
    data.m = withV2(true);
    show();
    expect(within(await screen.findByTestId("wq-v2")).getByRole("note").textContent).toMatch(/Shown to administrators only: the world_public_metrics switch/);
  });

  it("the helpers read the live run first and leave out what the server did not send", () => {
    expect(v2Shown(OFF.gold)).toBeNull();
    const g = withV2(false).gold;
    expect(Object.keys(v2Shown(g)!.scores)).toEqual(["events", "links", "cards"]);
    const live = { ...g, live: { metrics: { ...GOLD.measured, events: { accuracy: 0.9, n: 300 } } } } as unknown as Methodology["gold"];
    expect(v2Shown(live)!.scores).toEqual({ events: { accuracy: 0.9, n: 300 } });
    expect(v2Figures("cards", V2_MEASURED.cards)).toEqual([["Cite their evidence", "100.0%"], ["Pass the linter", "100.0%"]]);
  });
});

describe("Console > World health > Release switches (task #645, D106-D108)", () => {
  const show = () => render(<QueryClientProvider client={client()}><WorldHealthAdmin /></QueryClientProvider>);

  it("lists each switch with what it releases and its state, and switches one on", async () => {
    show();
    const list = await screen.findByRole("list", { name: "Global Desk release switches" });
    const rows = within(list).getAllByRole("listitem");
    expect(rows.map((r) => r.getAttribute("data-flag"))).toEqual(["world_desk", "world_company_stats", "world_alerts", "world_public_metrics"]);
    expect(within(rows[1]).getByText("Company-level statistics")).toBeTruthy();
    expect(within(rows[1]).getByText(/Statistics about single companies/)).toBeTruthy();
    expect(within(rows[1]).getByText("Off: administrators only")).toBeTruthy();
    expect(within(rows[0]).getByText("On for everyone")).toBeTruthy();
    fireEvent.click(within(rows[3]).getByRole("button", { name: "Switch on: New public metrics" }));
    await waitFor(() => expect(data.sent).toContainEqual(["PUT", "/api/admin/features/world_public_metrics", { enabled: true }]));
  });

  it("shows how long each table is kept, what is never deleted and last night's housekeeping", async () => {
    show();
    const box = (await screen.findByRole("heading", { level: 3, name: "Release switches" })).closest("section")!;
    const t = within(box).getByRole("table");
    expect(within(t).getByText("impact_cards")).toBeTruthy();
    expect(within(t).getAllByText("400 days")).toHaveLength(2);
    expect(within(t).getByText("90 days")).toBeTruthy();
    expect(within(t).getByText("12 removed")).toBeTruthy();
    expect(within(t).getByText("skipped")).toBeTruthy();
    expect(within(box).getByText(/Last housekeeping .* \(the world-gold job, 21:40 IST\): ok\./)).toBeTruthy();
  });
});
