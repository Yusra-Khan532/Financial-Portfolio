// @vitest-environment jsdom
// Task #643, Global Desk Part 15 (docs/WORLD.md D97 to D104): the impact card v2 (components/world/ImpactCardV2.tsx) above the v1 card, in the
// reading pane and on the story page (both through ImpactCard). What must hold: with no v2 part the v1 card is exactly as before; a v2 card shows
// the event type and magnitude, the channel of each sector line, FinLit's rule line, the AI-written sentence labelled as such, each line's tier with
// its reasons, the tier criteria, "Companies with disclosed exposure" with the disclosed fact and a link to the filing, the evidence list, and the
// label "AI-assisted · reviewed" or "· not reviewed"; the plan decides the parts (Free: the sector part; company rows from the Equity plans up;
// the evidence detail on Gold and Platinum), and a locked part names the plans that open it. "Insufficient evidence" shows a notice above the v1
// card. Console > Impact cards: the review queue (approve; reject only with a reason), the kill switch and the spend. Never an advice word.
import { cleanup, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { MemoryRouter } from "react-router";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import type { ImpactV2Card, ImpactV2Insufficient, StoryImpact } from "../../lib/worldImpact";
import { filingHref, filingWords } from "../../lib/worldImpact";
import { STRICT_ADVICE } from "../../lib/worldWording";

const calls: string[] = [];
const sent: { method: string; url: string; body: unknown }[] = [];
let impact: unknown = null;
let board: unknown = null;
vi.mock("../../lib/api", async (orig) => {
  const real = await orig<typeof import("../../lib/api")>();
  return {
    ...real,
    apiGet: async (url: string) => {
      calls.push(url);
      if (/^\/api\/world\/stories\/\d+\/impact$/.test(url)) return impact;
      if (url === "/api/world/admin/impact-cards") return board;
      throw new Error("unexpected " + url);
    },
    apiSend: async (method: string, url: string, body: unknown) => { sent.push({ method, url, body }); return board; },
  };
});
import { ImpactCard } from "./ImpactCard";
import { ImpactReviewAdmin, spendLine, statusTone, type ImpactBoard } from "../admin/ImpactReviewAdmin";

const PAINTS = { level: "basic_industry", levelLabel: "Basic industry", name: "Paints", sector: "Consumer Durables", effect: "headwind" as const,
  effectLabel: "Headwind", strength: "strong" as const, strengthLabel: "Direct link",
  line: "When crude oil prices rise, companies in Paints tend to face higher raw-material costs.",
  why: "Crude-linked solvents and monomers are a large part of paint makers' raw materials.", caveat: "Price increases can pass part of the cost on.",
  pulse: { slug: "consumer-durables", name: "Consumer Durables", show: "" }, companies: 12 };
const CRUDE = { code: "crude-oil", name: "Crude oil", familyLabel: "Commodities", move: "crude oil prices rise", moveLine: "When crude oil prices rise",
  score: 0.88, match: "strong" as const, matchLabel: "Strong match", items: 2, href: "/world/drivers/crude-oil", sectors: ["Consumer Durables"],
  because: [{ method: "keyword" as const, label: "Words in the headlines", items: ["brent crude"], line: "Words in the headlines: “brent crude”" }],
  channels: [{ code: "input-cost", name: "Input costs", line: "Raw materials priced off the driver", mechanismLabel: "Costs", rules: [PAINTS] }] };
const V1: StoryImpact = { storyId: 11, title: "How this reaches India", state: "linked", drivers: [CRUDE], noLink: null, signedIn: false,
  companiesNote: "Sign in to see the companies classified in this sector.", caveats: ["The links are matched by rules, not read by a person."],
  disclaimer: "Information only, not investment advice.", asOf: { taggedAt: "2026-12-07T06:00:00+00:00", rules: "2026-12-07.1:abc", library: null }, v2: null };

const EVENT = { type: "opec-decision", name: "OPEC+ output decision", family: "commodity", priority: true, scheduled: true, scheduledLabel: "Scheduled release or meeting",
  novelty: "new", noveltyLabel: "New", figure: "4%", magnitudeLabel: "Large move",
  magnitude: { key: "brent", label: "Brent crude", line: "Brent crude: +3.92% on 2026-12-09, 2.4 standard deviations of its last 250 sessions", z: 2.4, level: "large", date: "2026-12-09" } };
const FILING = { url: "https://example.com/fixture/annual-report.pdf", title: "Annual report 2025-26", page: 112 };
const GOLD_CARD: ImpactV2Card = {
  engine: "2026-12-10.1", title: "Impact card", state: "card", storyId: 11, event: EVENT, move: { basis: "factor", line: "Read from the driver's own series on its latest session." },
  sectors: [{ id: "R1", driver: "crude-oil", driverName: "Crude oil", channel: "input-cost", channelName: "Input costs", target: "Paints", level: "basic_industry",
    levelLabel: "Basic industry", sector: "Consumer Durables", effect: "headwind", effectLabel: "Headwind", ruleLine: PAINTS.line, why: PAINTS.why, caveat: PAINTS.caveat,
    text: "This event reaches Paints through the input cost channel FinLit's rule describes: crude-linked raw materials.", tier: "medium", tierLabel: "Medium confidence",
    tierWhy: ["Channel rule: direct link", "Co-movement over 250 sessions agrees with the rule (t of 2.6)"], cites: ["R1", "S1"],
    stats: [{ id: "S1", kindLabel: "Co-movement", line: "Over 248 sessions, Paints moved -0.31% for each 1% move in Brent crude (t -2.6)." }], pulse: PAINTS.pulse }],
  companies: [{ id: "X1", symbol: "ASIANPAINT", name: "Asian Paints", href: "/stocks/ASIANPAINT", rule: "R1", target: "Paints",
    text: "Asian Paints disclosed that it buys crude-linked inputs from abroad, the cost the rule describes.", cites: ["X1", "R1"],
    fact: { line: "Imported raw materials: 38% of purchases (FY26)", source: FILING } }],
  evidence: [{ id: "R1", kind: "rule", kindLabel: "Channel rule", line: PAINTS.line }, { id: "S1", kind: "beta", kindLabel: "Co-movement", line: "Over 248 sessions, Paints moved -0.31% for each 1% move in Brent crude (t -2.6)." },
    { id: "X1", kind: "exposure", kindLabel: "Company filing", line: "Asian Paints: Imported raw materials: 38% of purchases (FY26)", source: FILING }],
  tier: "medium", tierLabel: "Medium confidence",
  criteria: ["High: a direct link in FinLit's channel rules, and the sector moved with the driver's series.", "Medium: the rule plus one agreeing figure.", "Low: the rule alone, with no agreeing figure yet."],
  caveats: ["Written with the AI router from FinLit's evidence only.", "The figures describe the past; they are not a forecast."],
  disclaimer: "Describes how this kind of event has tended to reach Indian sectors; not a recommendation. Information only, not investment advice.",
  label: "AI-assisted · reviewed", reviewed: true, cardId: 7, writtenAt: "2026-12-10T04:00:00+00:00", reviewedAt: "2026-12-10T05:00:00+00:00", level: "gold", locked: {} };
const EQUITY_CARD: ImpactV2Card = { ...GOLD_CARD, level: "equity", evidence: [], sectors: GOLD_CARD.sectors.map((s) => ({ ...s, stats: [], cites: [] })),
  companies: GOLD_CARD.companies.map((c) => ({ ...c, cites: [] })), locked: { evidence: { count: 3, plans: "gold" } } };
const FREE_CARD: ImpactV2Card = { ...EQUITY_CARD, level: "free", companies: [], label: "AI-assisted · not reviewed", reviewed: false, reviewedAt: null,
  locked: { companies: { count: 1, plans: "equity" }, evidence: { count: 3, plans: "gold" } } };
const INSUF: ImpactV2Insufficient = { engine: "2026-12-10.1", title: "Insufficient evidence", state: "insufficient", storyId: 11, event: EVENT,
  why: "FinLit could not write an evidenced card for this story: no statement passed every check. The rule-based card below is complete.",
  reason: "the direction of a statement differs from FinLit's rule for this move", disclaimer: GOLD_CARD.disclaimer };

const ADVICE = STRICT_ADVICE;   // Part 16: the shared list (lib/worldWording.ts, held equal to the server's); it holds every word this test had
const wrap = (ui: React.ReactNode) => render(
  <QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}><MemoryRouter>{ui}</MemoryRouter></QueryClientProvider>);

describe("the impact card v2 (task #643)", () => {
  beforeEach(() => { calls.length = 0; sent.length = 0; impact = V1; });
  afterEach(cleanup);

  it("with no v2 part, shows the v1 card exactly as before", async () => {
    const { container } = wrap(<ImpactCard storyId={11} />);
    expect(await screen.findByRole("heading", { level: 3, name: "How this reaches India" })).toBeTruthy();
    expect(container.querySelector(".wim2, .wim2-stack")).toBeNull();
    expect(container.querySelectorAll("section.wim")).toHaveLength(1);
    expect(screen.queryByText(/AI-assisted/)).toBeNull();
    impact = { ...V1 };
    delete (impact as Partial<StoryImpact>).v2;   // an older server: no v2 key at all
    cleanup();
    const again = wrap(<ImpactCard storyId={11} />);
    await screen.findByRole("heading", { name: "How this reaches India" });
    expect(again.container.querySelector(".wim2")).toBeNull();
  });

  it("shows a Gold reader the whole card: event, magnitude, channel, rule, AI text, tiers, companies with the filing, evidence", async () => {
    impact = { ...V1, v2: GOLD_CARD };
    const { container } = wrap(<ImpactCard storyId={11} />);
    const card = (await screen.findByRole("heading", { level: 3, name: "Impact card" })).closest("section")!;
    const v = within(card);
    expect(v.getByText("AI-assisted · reviewed").className).toContain("wim2-label-rev");
    expect(v.getAllByText("Medium confidence").length).toBe(2);   // the card and its one line
    expect(v.getByText("OPEC+ output decision")).toBeTruthy();
    expect(v.getByText("Scheduled release or meeting")).toBeTruthy();
    expect(v.getByText("Large move")).toBeTruthy();
    expect(v.getByText(/2\.4 standard deviations/)).toBeTruthy();
    expect(v.getByText("Figure in the headline:").parentElement!.textContent).toContain("4%");
    expect(v.getByText("Crude oil · Input costs", { exact: false })).toBeTruthy();
    expect(v.getAllByText("AI-written")).toHaveLength(2);
    expect(v.getByText(GOLD_CARD.sectors[0].text)).toBeTruthy();
    expect(v.getByText("FinLit's rule").parentElement!.textContent).toContain(PAINTS.line);
    expect(v.getByRole("list", { name: "Why medium confidence" }).textContent).toContain("t of 2.6");
    expect(v.getByRole("list", { name: "The figures this line cites" }).textContent).toContain("Co-movement");
    expect(v.getByRole("heading", { level: 4, name: "Companies with disclosed exposure" })).toBeTruthy();
    expect(v.getByRole("link", { name: "Asian Paints" }).getAttribute("href")).toBe("/stocks/ASIANPAINT");
    expect(v.getByText("Disclosed").parentElement!.textContent).toContain("38% of purchases");
    const filings = v.getAllByRole("link", { name: "Annual report 2025-26, page 112" });
    expect(filings.length).toBe(2);
    expect(filings[0].getAttribute("href")).toBe(FILING.url);
    expect(filings[0].getAttribute("rel")).toContain("noopener");
    expect(v.getByRole("heading", { level: 4, name: "Evidence" })).toBeTruthy();
    expect(container.querySelector("#wim2-ev-S1")!.textContent).toContain("Over 248 sessions");
    expect(v.getAllByRole("link", { name: "S1" })[0].getAttribute("href")).toBe("#wim2-ev-S1");
    fireEvent.click(v.getByText("How the confidence tiers are set"));
    expect(v.getByText(/Low: the rule alone/)).toBeTruthy();
    expect(v.queryByText(/are on/)).toBeNull();   // nothing locked
    expect(v.getByText(/reviewed by the FinLit team on/)).toBeTruthy();
    // and the v1 card follows, unchanged
    expect(screen.getByRole("heading", { level: 3, name: "How this reaches India" })).toBeTruthy();
    expect(container.querySelector(".wim2-stack")!.children).toHaveLength(2);
    const said = (card.textContent ?? "").replace(GOLD_CARD.disclaimer, "");   // the fixed disclaimer ("not a recommendation") is the one allowed mention
    expect(said, said.match(ADVICE)?.[0]).not.toMatch(ADVICE);
  });

  it("shows an Equity plan the company rows; the evidence detail names Gold and Platinum", async () => {
    impact = { ...V1, v2: EQUITY_CARD };
    wrap(<ImpactCard storyId={11} />);
    const card = (await screen.findByRole("heading", { name: "Impact card" })).closest("section")!;
    const v = within(card);
    expect(v.getByRole("link", { name: "Asian Paints" })).toBeTruthy();
    expect(v.queryByRole("heading", { name: "Evidence" })).toBeNull();
    expect(v.queryByRole("list", { name: "The figures this line cites" })).toBeNull();
    expect(v.queryByText("Cites")).toBeNull();
    const lock = v.getByText("The evidence detail (3)").closest("p")!;
    expect(lock.textContent).toContain("are on Gold and Platinum.");
    expect(within(lock).getByRole("link", { name: "See the plans" }).getAttribute("href")).toBe("/plans");
  });

  it("shows Free the sector part; companies and evidence name the plans that open them", async () => {
    impact = { ...V1, v2: FREE_CARD };
    wrap(<ImpactCard storyId={11} />);
    const card = (await screen.findByRole("heading", { name: "Impact card" })).closest("section")!;
    const v = within(card);
    expect(v.getByText("AI-assisted · not reviewed").className).not.toContain("wim2-label-rev");
    expect(v.getByText(GOLD_CARD.sectors[0].text)).toBeTruthy();
    expect(v.queryByRole("link", { name: "Asian Paints" })).toBeNull();
    expect(v.getByRole("heading", { name: "Companies with disclosed exposure" })).toBeTruthy();
    expect(v.getByText("Companies with disclosed exposure (1)").closest("p")!.textContent).toContain("is on Equity Portfolio, Combined, Gold and Platinum.");
    expect(v.getByText("The evidence detail (3)").closest("p")!.textContent).toContain("Gold and Platinum");
    expect(v.queryByText(/reviewed by the FinLit team/)).toBeNull();
  });

  it("puts the Insufficient evidence notice above the v1 card", async () => {
    impact = { ...V1, v2: INSUF };
    const { container } = wrap(<ImpactCard storyId={11} />);
    const n = (await screen.findByRole("heading", { level: 3, name: "Insufficient evidence" })).closest("section")!;
    expect(n.textContent).toContain("The rule-based card below is complete.");
    expect(n.textContent).toContain("OPEC+ output decision");
    expect(n.textContent).not.toContain("AI-written");
    const sections = container.querySelectorAll("section.wim");
    expect(sections).toHaveLength(2);
    expect(sections[0]).toBe(n);
    expect(within(sections[1] as HTMLElement).getByRole("heading", { name: "How this reaches India" })).toBeTruthy();
  });

  it("opens only plain https filing links", () => {
    expect(filingHref(FILING)).toBe(FILING.url);
    expect(filingHref({ ...FILING, url: "javascript:alert(1)" })).toBeNull();
    expect(filingHref({ ...FILING, url: "http://example.com/a.pdf" })).toBeNull();
    expect(filingHref({ ...FILING, url: "not a url" })).toBeNull();
    expect(filingHref(null)).toBeNull();
    expect(filingWords(FILING)).toBe("Annual report 2025-26, page 112");
    expect(filingWords({ url: null, title: null, page: null })).toBe("The company's filing");
  });
});

const QCARD = { id: 41, storyId: 11, storyVersion: 2, title: "Brent crude jumps 4% as OPEC+ extends output cuts", status: "review", statusLabel: "Waiting for review",
  topTier: true, tier: "medium", engine: "2026-12-10.1", provider: "stand-in", promptHash: "0123456789abcdef", evidenceIds: ["R1", "S1", "X1"], reason: "",
  lintOk: true, lintProblems: [], reviewer: null, reviewedAt: null, reviewReason: null, createdAt: "2026-12-10T04:00:00+00:00", card: GOLD_CARD, href: "/world/story/11" };
const BOARD: ImpactBoard = {
  asOf: "2026-12-10T06:00:00+00:00", engine: "2026-12-10.1", queue: [QCARD], recent: [QCARD, { ...QCARD, id: 40, status: "insufficient", statusLabel: "Insufficient evidence", card: INSUF }],
  counts24h: { review: 1, insufficient: 1 }, events24h: { n: 120, rules: 96, router: 20, rules_only: 4, gated: 9, top: 1, dropped: 2 },
  runs: [{ runAt: "2026-12-10T05:30:00+00:00", status: "ok", waiting: "", stories: 14, rules: 11, router: 3, rulesOnly: 0, dropped: 1, gated: 2, cards: { review: 1 },
    calls: { classify: 1, impact_card: 1 }, ms: 4200 }],
  spend: { day: "2026-12-10", caps: { classify: 40, impact_card: 60 }, used: { classify: 3, impact_card: 2 }, runCap: { classify: 2, impact_card: 6 }, killed: null },
  gate: { relevance: 0.6, sigma: 1.5, sigmaTop: 2, importanceTop: 55, priorityTypes: ["cb-rate-decision"] }, criteria: GOLD_CARD.criteria,
  gold: { floors: { events: { accuracy: 0.95 }, links: { precision: 0.97 }, cards: { cited: 1, lint: 1 } },
    measured: { events: { accuracy: 0.977 }, links: { precision: 0.993, recall: 0.98 }, cards: { cited: 1, lint: 1 } }, live: null, liveAt: null },
  types: { "opec-decision": "OPEC+ output decision" },
};

describe("Console > Impact cards (task #643)", () => {
  beforeEach(() => { calls.length = 0; sent.length = 0; board = BOARD; });
  afterEach(cleanup);

  it("lists the queue with the card as a reader would see it; approve, and reject only with a reason", async () => {
    wrap(<ImpactReviewAdmin />);
    expect(await screen.findByRole("heading", { name: "Review queue (1)" })).toBeTruthy();
    expect(screen.getByText("Top tier")).toBeTruthy();
    expect(screen.getByText("Waiting for review", { selector: ".wim2-label" })).toBeTruthy();
    expect(screen.getByText(/prompt 0123456789abcdef/)).toBeTruthy();
    expect(screen.getByText(/Evidence ids: R1, S1, X1 · linter: passed/)).toBeTruthy();
    const reject = screen.getByRole("button", { name: "Reject" }) as HTMLButtonElement;
    expect(reject.disabled).toBe(true);
    fireEvent.change(screen.getByPlaceholderText("What is wrong with the card"), { target: { value: "The channel is the wrong one" } });
    expect(reject.disabled).toBe(false);
    fireEvent.click(screen.getByRole("button", { name: "Approve" }));
    await waitFor(() => expect(sent).toHaveLength(1));
    expect(sent[0]).toEqual({ method: "POST", url: "/api/world/admin/impact-cards/41/approve", body: { reason: "The channel is the wrong one" } });
    fireEvent.click(reject);
    await waitFor(() => expect(sent).toHaveLength(2));
    expect(sent[1].url).toBe("/api/world/admin/impact-cards/41/reject");
  });

  it("shows the spend, the gate, the gold figures and the kill switch", async () => {
    wrap(<ImpactReviewAdmin />);
    await screen.findByRole("heading", { name: "Spend and the kill switch" });
    expect(screen.getByText("AI calls allowed")).toBeTruthy();
    expect(screen.getByText("3 of 40")).toBeTruthy();
    expect(screen.getByText(/India relevance at least 0.6/)).toBeTruthy();
    expect(screen.getByText("97.7%")).toBeTruthy();
    fireEvent.click(screen.getByRole("button", { name: "Stop all AI calls now" }));
    await waitFor(() => expect(sent).toHaveLength(1));
    expect(sent[0]).toEqual({ method: "POST", url: "/api/world/admin/impact-cards/kill", body: { on: true, reason: "" } });
  });

  it("reads its helpers plainly", () => {
    expect(spendLine(3, 40)).toBe("3 of 40");
    expect(spendLine(null, 40)).toContain("Redis did not answer");
    expect(statusTone("approved")).toBe("wd-t-ok");
    expect(statusTone("review")).toBe("wd-t-warn");
    expect(statusTone("lint_failed")).toBe("wd-t-bad");
  });
});
