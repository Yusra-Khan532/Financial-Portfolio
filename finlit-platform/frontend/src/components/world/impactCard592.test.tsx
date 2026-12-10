// @vitest-environment jsdom
// Task #592, Global Desk Part 10 (docs/WORLD.md D75): the story impact card "How this reaches India" (components/world/ImpactCard.tsx) and its
// toggle under each story of "Stories in the news". The card shows each matched driver (linked to its library card) with the strength of the match
// and what matched, the channels and the sector lines (line, why, caveat, Sector Pulse link, listed-company count); the companies classified in a
// sector only for signed-in members (a visitor reads the sign-in note); "No India link found" with its reason when nothing matched; "Not read yet"
// for a story the rules have not read; the caveats, as-of and disclaimer always. It is asked only when opened, from a story id or shown from a
// payload, and never shows a company-level direction.
import { cleanup, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { MemoryRouter } from "react-router";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import type { StoryImpact } from "../../lib/worldImpact";
import { impactWhen, ruleCount } from "../../lib/worldImpact";

const calls: string[] = [];
let impact: unknown = null;
let fail: { status: number } | null = null;
vi.mock("../../lib/api", async (orig) => {
  const real = await orig<typeof import("../../lib/api")>();
  return {
    ...real,
    apiGet: async (url: string) => {
      calls.push(url);
      if (url.startsWith("/api/world/status")) return { desk: true, adminOnly: true };
      if (/^\/api\/world\/stories\/\d+\/impact$/.test(url)) {
        if (fail) throw new real.ApiError(fail.status, { status: "desk_closed", detail: "closed" });
        return impact;
      }
      if (url.startsWith("/api/world/stories")) return STORIES;
      throw new Error("unexpected " + url);
    },
  };
});
import { ImpactCard } from "./ImpactCard";
import { StoriesLatest } from "./StoriesLatest";

const PAINTS = { level: "basic_industry", levelLabel: "Basic industry", name: "Paints", sector: "Consumer Durables", effect: "headwind" as const,
  effectLabel: "Headwind", strength: "strong" as const, strengthLabel: "Direct link",
  line: "When crude oil prices rise, companies in Paints tend to face higher raw-material costs.",
  why: "Crude-linked solvents and monomers are a large part of paint makers' raw materials.", caveat: "Price increases can pass part of the cost on.",
  pulse: { slug: "consumer-durables", name: "Consumer Durables", show: "" }, companies: 12 };
const OMCS = { ...PAINTS, level: "sector", levelLabel: "Sector", name: "Oil, Gas & Consumable Fuels", sector: "Oil, Gas & Consumable Fuels",
  effect: "mixed" as const, effectLabel: "Mixed", strength: "moderate" as const, strengthLabel: "Clear link", line: "When crude oil prices rise, companies in Oil, Gas & Consumable Fuels tend to see mixed effects.",
  why: "Producers gain, refiners and marketers can lose.", caveat: "", pulse: null, companies: null };
const CRUDE = { code: "crude-oil", name: "Crude oil", familyLabel: "Commodities", move: "crude oil prices rise", moveLine: "When crude oil prices rise",
  score: 0.88, match: "strong" as const, matchLabel: "Strong match", items: 2, href: "/world/drivers/crude-oil", sectors: ["Consumer Durables", "Oil, Gas & Consumable Fuels"],
  because: [
    { method: "keyword" as const, label: "Words in the headlines", items: ["brent crude", "oil prices"], line: "Words in the headlines: “brent crude”, “oil prices”" },
    { method: "gdelt-theme" as const, label: "GDELT's article themes", items: ["ECON_OILPRICE"], line: "GDELT's article themes: ECON_OILPRICE" },
    { method: "provider" as const, label: "The publisher's own topic", items: ["U.S. EIA Today in Energy"], line: "The publisher's own topic: U.S. EIA Today in Energy" },
  ],
  channels: [{ code: "input-cost", name: "Input costs", line: "Raw materials priced off the driver", mechanismLabel: "Costs", rules: [PAINTS, OMCS] }] };
const OPEC = { ...CRUDE, code: "opec", name: "OPEC+ decisions", score: 0.66, match: "some" as const, matchLabel: "Some match", href: "/world/drivers/opec",
  because: [{ method: "entity" as const, label: "Names in the reports", items: ["OPEC"], line: "Names in the reports: OPEC" }],
  channels: [{ ...CRUDE.channels[0], rules: [PAINTS] }] };
const BASE: StoryImpact = { storyId: 11, title: "How this reaches India", state: "linked", drivers: [CRUDE, OPEC], noLink: null, signedIn: false,
  companiesNote: "Sign in to see the companies classified in this sector.",
  caveats: ["The links are matched by rules, not read by a person.", "Each sector line reads for the move named on the driver.", ""],
  disclaimer: "Information only, not investment advice.",
  asOf: { taggedAt: "2026-12-07T06:00:00+00:00", rules: "2026-12-07.1:abc", library: "2026-12-07T06:00:00+00:00" } };
const MEMBER: StoryImpact = { ...BASE, signedIn: true, companiesNote: "Companies classified in this sector by FinLit's NSE classification, largest by market value first.",
  drivers: [{ ...CRUDE, channels: [{ ...CRUDE.channels[0], rules: [{ ...PAINTS, companyList: [
    { symbol: "ASIANPAINT", name: "Asian Paints", href: "/stocks/ASIANPAINT" }, { symbol: "BERGEPAINT", name: "Berger Paints", href: "/stocks/BERGEPAINT" }] }, OMCS] }] }] };
const NONE: StoryImpact = { ...BASE, state: "none", drivers: [], noLink: { title: "No India link found", why: "FinLit's rules did not match this story." } };
const PENDING: StoryImpact = { ...NONE, state: "pending", noLink: { title: "Not read yet", why: "This story has not been read yet." }, asOf: { taggedAt: null, rules: null, library: null } };

const LEAD = { url: "https://www.reuters.com/x", outlet: "Reuters", kind: "media", kindLabel: "News report", credit: "", publishedAt: "2026-12-07T00:00:00+00:00",
  language: "en", translation: null };
const S = { id: 11, title: "Brent crude jumps as OPEC+ extends output cuts", lead: LEAD, summary: null, facts: "Reported by 1 outlet.", outlets: 1, items: 1,
  outletsText: "1 outlet", firstSeen: "", lastSeen: "", firstSeenText: "", official: false, officialSource: null, hiddenTips: 0, hiddenText: null, languages: ["en"],
  region: null, status: "open", version: 1, entities: [] };
const STORIES = { stories: [S, { ...S, id: 12, title: "Local cricket club elects a new captain" }], count: 2, filters: {},
  totals: { open: 2, mediaItems24h: 2, outlets24h: 1, heldBack24h: 0, updated: "" }, note: "", asOf: "" };

const wrap = (ui: React.ReactNode) => render(
  <QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}><MemoryRouter>{ui}</MemoryRouter></QueryClientProvider>);

describe("the story impact card (task #592)", () => {
  beforeEach(() => { calls.length = 0; impact = BASE; fail = null; });
  afterEach(cleanup);

  it("shows each driver, what matched, the channels and the sector lines", async () => {
    wrap(<ImpactCard storyId={11} />);
    expect(await screen.findByRole("heading", { level: 3, name: "How this reaches India" })).toBeTruthy();
    expect(calls).toEqual(["/api/world/stories/11/impact"]);
    const crude = screen.getByRole("link", { name: "Crude oil" });
    expect(crude.getAttribute("href")).toBe("/world/drivers/crude-oil");
    expect(screen.getByText("Strong match")).toBeTruthy();
    expect(screen.getByText("Some match")).toBeTruthy();
    expect(screen.getAllByText("Matched because")).toHaveLength(2);
    expect(screen.getByText("brent crude")).toBeTruthy();
    expect(screen.getByText("ECON_OILPRICE").className).toContain("wim-chip-code");
    expect(screen.getByText("U.S. EIA Today in Energy")).toBeTruthy();
    expect(screen.getAllByText(/The lines below read for one move: when crude oil prices rise\. 2 sector lines through 1 channel\./)).toHaveLength(1);
    expect(screen.getAllByText(PAINTS.line)).toHaveLength(2);
    expect(screen.getAllByText(PAINTS.why).length).toBeGreaterThan(0);
    expect(screen.getAllByText(PAINTS.caveat).length).toBeGreaterThan(0);
    expect(screen.getAllByText("12 listed companies").length).toBeGreaterThan(0);
    expect(screen.getAllByRole("link", { name: "Consumer Durables on Sector Pulse" })[0].getAttribute("href")).toBe("/sectors/consumer-durables");
    expect(screen.getAllByText("Headwind")[0].closest("li")!.className).toContain("wim-r-headwind");
    expect(screen.getByText("Mixed").className).toContain("wim-eff-mixed");
    expect(screen.getAllByText("Basic industry in Consumer Durables")).toHaveLength(2);
    expect(screen.getAllByText("Sector").length).toBeGreaterThan(0);
  });

  it("shows a visitor the count and a sign-in note, never the names", async () => {
    wrap(<ImpactCard storyId={11} />);
    await screen.findByText(BASE.companiesNote);
    expect(screen.queryByRole("button", { name: /Companies classified here/ })).toBeNull();
    expect(screen.getByRole("link", { name: "Sign in" }).getAttribute("href")).toBe("/login");
  });

  it("lists the companies classified in a sector for a signed-in member, behind a button", async () => {
    impact = MEMBER;
    wrap(<ImpactCard storyId={11} />);
    const btn = await screen.findByRole("button", { name: "Companies classified here (2 of 12)" });
    expect(btn.getAttribute("aria-expanded")).toBe("false");
    fireEvent.click(btn);
    expect(btn.getAttribute("aria-expanded")).toBe("true");
    const list = screen.getByRole("list", { name: "Companies classified in Paints" });
    expect(within(list).getByRole("link", { name: "Asian Paints" }).getAttribute("href")).toBe("/stocks/ASIANPAINT");
    expect(screen.queryByRole("link", { name: "Sign in" })).toBeNull();
    fireEvent.click(screen.getByRole("button", { name: "Hide the companies" }));
    expect(screen.queryByRole("list", { name: "Companies classified in Paints" })).toBeNull();
  });

  it("counts the shown companies alone when the total is not larger", async () => {
    impact = { ...MEMBER, drivers: [{ ...MEMBER.drivers[0], channels: [{ ...MEMBER.drivers[0].channels[0],
      rules: [{ ...MEMBER.drivers[0].channels[0].rules[0], companies: 2 }] }] }] };
    wrap(<ImpactCard storyId={11} />);
    expect(await screen.findByRole("button", { name: "Companies classified here (2)" })).toBeTruthy();
  });

  it("says plainly when no India link was found, with the reason", async () => {
    impact = NONE;
    wrap(<ImpactCard storyId={12} />);
    const p = await screen.findByText(/No India link found\./);
    expect(p.closest("p")!.textContent).toContain(NONE.noLink!.why);
    expect(p.closest("p")!.className).toContain("wim-none-none");
    expect(screen.queryByText("Matched because")).toBeNull();
    expect(screen.queryByText(NONE.companiesNote)).toBeNull();
  });

  it("says when the rules have not read the story yet", async () => {
    wrap(<ImpactCard impact={PENDING} heading={2} />);
    expect(screen.getByRole("heading", { level: 2, name: "How this reaches India" })).toBeTruthy();
    expect(screen.getByText(/Not read yet\./).closest("p")!.className).toContain("wim-none-pending");
    expect(screen.getByText(/Not read by FinLit's rules yet/)).toBeTruthy();
    expect(calls).toEqual([]);                                     // a payload in hand: nothing is asked
  });

  it("falls back to the plain title when a payload has no reason", () => {
    wrap(<ImpactCard impact={{ ...NONE, noLink: null }} />);
    expect(screen.getByText(/No India link found\./)).toBeTruthy();
  });

  it("always shows the caveats, the as-of and the disclaimer", async () => {
    wrap(<ImpactCard storyId={11} />);
    await screen.findByText(BASE.caveats[0]);
    expect(screen.getByText(BASE.caveats[1])).toBeTruthy();
    expect(screen.getAllByRole("listitem").filter((li) => li.textContent === "")).toHaveLength(0);   // an empty caveat is left out
    const asof = screen.getByText(/Read by FinLit's rules on/);
    expect(asof.textContent).toContain("7 Dec 2026, 11:30 am IST");
    expect(asof.textContent).toContain("rules 2026-12-07.1:abc");
    expect(asof.textContent).toContain("not investment advice");
  });

  it("never shows a company-level direction", async () => {
    impact = MEMBER;
    const { container } = wrap(<ImpactCard storyId={11} />);
    await screen.findByText(MEMBER.companiesNote);
    fireEvent.click(screen.getByRole("button", { name: /Companies classified here/ }));
    const text = container.textContent!.toLowerCase();
    for (const w of [" buy", " sell", " hold ", "target", "accumulate", " avoid", "multibagger", "top pick"]) expect(text).not.toContain(w);
  });

  it("shows a loading state, then an error, and a closed desk says so", async () => {
    fail = { status: 500 };
    wrap(<ImpactCard storyId={11} />);
    expect(screen.getByLabelText("Loading how this reaches India")).toBeTruthy();
    expect((await screen.findByRole("alert")).textContent).toContain("could not be loaded");
    cleanup();
    fail = { status: 403 };
    wrap(<ImpactCard storyId={11} />);
    expect((await screen.findByRole("alert")).textContent).toContain("not open to members yet");
  });

  it("asks nothing without a story id", () => {
    wrap(<ImpactCard />);
    expect(calls).toEqual([]);
  });

  it("formats the as-of time and counts the lines", () => {
    expect(impactWhen(null)).toBeNull();
    expect(impactWhen("not a date")).toBeNull();
    expect(impactWhen("2026-12-07T06:00:00Z")).toBe("7 Dec 2026, 11:30 am IST");
    expect(ruleCount(CRUDE)).toBe(2);
  });
});

describe("How this reaches India under each story (task #592)", () => {
  beforeEach(() => { calls.length = 0; impact = BASE; fail = null; });
  afterEach(cleanup);

  it("opens the card for one story at a time, asked only when opened", async () => {
    wrap(<StoriesLatest />);
    const btns = await screen.findAllByRole("button", { name: "How this reaches India" });
    expect(btns).toHaveLength(2);
    expect(calls.some((u) => u.includes("/impact"))).toBe(false);
    fireEvent.click(btns[0]);
    expect(btns[0].getAttribute("aria-expanded")).toBe("true");
    expect(btns[0].getAttribute("aria-controls")).toBe("wd-story-impact-11");
    await screen.findByRole("heading", { level: 4, name: "How this reaches India" });
    expect(calls.filter((u) => u.includes("/impact"))).toEqual(["/api/world/stories/11/impact"]);
    impact = NONE;
    fireEvent.click(screen.getAllByRole("button", { name: "How this reaches India" })[0]);   // the second story's: the first closes
    await screen.findByText(/No India link found\./);
    expect(screen.getAllByRole("heading", { level: 4 })).toHaveLength(1);
    await waitFor(() => expect(calls.filter((u) => u.includes("/impact"))).toEqual(["/api/world/stories/11/impact", "/api/world/stories/12/impact"]));
    fireEvent.click(screen.getByRole("button", { name: "Hide how this reaches India" }));
    expect(screen.queryByRole("heading", { level: 4 })).toBeNull();
  });
});
