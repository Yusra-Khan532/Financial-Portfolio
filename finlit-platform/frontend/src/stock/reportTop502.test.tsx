// @vitest-environment jsdom
// Task #502, Part D (developer file 44, 2 Dec 2026): R1 the five-line summary first, R2 the section bar marks the section on screen and numbers Scores,
// R3 the section order. The tops below are the live page's own (RELIANCE, 1440 x 900, 3 Dec 2026, a section's top placed 300 px down): the old rule
// (a top above 230 px) marked the previous section every time, "on DuPont it shows Ratios, on Peers it shows Shareholding".
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { describe, expect, it, vi } from "vitest";
// a signed-out visitor: no plan, no Prism (the header's own hook says so)
vi.mock("../lib/ui", async (orig) => ({ ...(await orig<typeof import("../lib/ui")>()), useUI: () => ({ plan: "basic", has: () => false, upgrade: () => undefined, toast: () => undefined }) }));
const hdr = vi.hoisted(() => ({ v: { two: false, seesAll: false, prismIn: { kind: "loading" } as { kind: string } } }));
vi.mock("./useReportHeader", () => ({ useReportHeader: () => hdr.v }));
import { render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { activeSection } from "../lib/scrollSpy";
import { NAV, sectionNo } from "../lib/sectionNav";
import { findingsLine, priceLine, quarterLine, ratingLine, valuationLine } from "../lib/reportSummary";
import type { Financials, PeerItem } from "../lib/api";

const page = readFileSync(join(__dirname, "StockPage.tsx"), "utf8");
const hero = readFileSync(join(__dirname, "Hero.tsx"), "utf8");

describe("R2: the section bar marks the section on screen", () => {
  const LAND = Number(/export const LAND = (\d+);/.exec(page)![1]);
  // a section whose top sits 300 px down, with the one before it ending above
  const at300 = (prev: string, cur: string) => [{ id: prev, top: -900 }, { id: cur, top: 300 }, { id: "next", top: 1400 }];
  it("on DuPont it shows DuPont, on Peers it shows Peers (the old 230 px line showed Ratios and Shareholding)", () => {
    expect(activeSection(at300("ratios", "dupont"), LAND, 900)).toBe("dupont");
    expect(activeSection(at300("ownership", "peers"), LAND, 900)).toBe("peers");
    const old = (t: { id: string; top: number }[]) => t.filter((x) => x.top < 230).pop()?.id;
    expect(old(at300("ratios", "dupont"))).toBe("ratios");   // the fault the team saw, kept as a check of the old rule
  });
  it("a section a click lands under the bar is the marked one; one still well below the line is not", () => {
    expect(activeSection([{ id: "price", top: -200 }, { id: "notes", top: LAND }], LAND, 900)).toBe("notes");
    expect(activeSection([{ id: "price", top: -200 }, { id: "notes", top: 700 }], LAND, 900)).toBe("price");
  });
  it("the page uses the reading line, and a click lands a heading at LAND", () => {
    expect(page).toContain("setActive(activeSection(tops, LAND, innerHeight)");
    expect(page).not.toContain("getBoundingClientRect().top < 230");
    expect(page).toContain("scrollY - LAND");
  });
  it("Scores carries a number like every section, on the bar and on the Prism card", () => {
    expect(NAV.every(([id]) => sectionNo(id))).toBe(true);
    expect(sectionNo("prism")).toBe("02");
    expect(readFileSync(join(__dirname, "PrismCompare.tsx"), "utf8")).toContain('<span className="dk-no" aria-hidden="true">{sectionNo("prism")}</span>');
  });
});

describe("R3: the order", () => {
  it("Summary → Price → Strengths and weaknesses → Quarter → Peers → Financials → Dividends → Shareholding → Industry → News and Community", () => {
    const ids = NAV.map(([id]) => id), at = (id: string) => ids.indexOf(id);
    const named = ["summary", "price", "notes", "quarter", "peers", "financials", "dividends", "ownership", "sector", "news", "community"];
    expect(named.map(at)).toEqual([...named.map(at)].sort((a, b) => a - b));
    expect(at("summary")).toBe(0);
  });
  it("the summary is drawn first in the header area, before the Prism card", () => {
    expect(hero.indexOf("{summary}")).toBeGreaterThan(0);
    expect(hero.indexOf("{summary}")).toBeLessThan(hero.indexOf("<PrismCompare"));
    expect(page).toContain("summary={<ErrorBoundary section=\"Summary\"><ReportSummary");
  });
  it("Financials starts closed on a desktop with one button that opens it, and a link to it opens it", () => {
    expect(page).toContain('useState(false);   // task #502 R3: "Financials (collapsed)" on a desktop');
    expect(page).toContain(">Show the statements</button>");
    expect(page).toContain('if (id === "financials" && !finOpen) setFinOpen(true);');
  });
});

describe("R1: the five lines", () => {
  it("price: the figure, its change and the last trade; no price says why", () => {
    expect(priceLine(1380, 12.3, 0.9, "15:29 IST")).toEqual({ k: "Price", v: "₹1,380.00 · +12.30 (+0.9%) on the day", src: "NSE · last trade 15:29 IST" });
    expect(priceLine(null, null, null, null, "trading is suspended").why).toBe("No price: trading is suspended.");
  });
  it("rating: a visitor is asked to sign in; a plan without Prism is told which plan has it; a rated company shows its score and word", () => {
    expect(ratingLine({ kind: "visitor" }).v).toBe("Sign in free to see it");
    expect(ratingLine({ kind: "locked", plan: "Gold" }).v).toBe("Comes with the Gold plan");
    expect(ratingLine({ kind: "rated", score: 57.25, word: "Average" }).v).toBe("57.3 / 100 · Average");   // one decimal, like the header
    expect(ratingLine({ kind: "not-rated", why: null }).why).toBe("FinLit Prism has not rated this company yet.");
  });
  it("strengths and flags: the first three strengths, the first red flag and how many more", () => {
    const l = findingsLine([{ title: "A" }, { title: "B" }, { title: "C" }, { title: "D" }], [{ title: "X" }, { title: "Y" }], null);
    expect(l.v).toBe("Strengths: A; B; C · Flags: X (+1 more)");
    expect(findingsLine([], [], null).why).toMatch(/no strength and no red flag/);
    expect(findingsLine(null, null, "Gold").v).toBe("Come with the Gold plan");
  });
  it("valuation: P/E against the peers' median; too few peers says why", () => {
    const peers = [{ symbol: "SELF", pe: 20 }, { symbol: "A", pe: 10 }, { symbol: "B", pe: 12 }, { symbol: "C", pe: 14 }] as PeerItem[];
    expect(valuationLine(20, "SELF", peers, "2026-12-02T10:00:00Z").v).toBe("P/E 20.0×, above the peer median of 12.0× (3 peers)");
    expect(valuationLine(20, "SELF", peers.slice(0, 2), null).why).toMatch(/Fewer than two peers/);
    expect(valuationLine(-4, "SELF", peers, null).why).toMatch(/made a loss/);
  });
  it("latest quarter: sales and net profit against the same quarter a year earlier, with the quarter's end", () => {
    const f = { quarterly: { pl: { unit: "cr", period: "q", periods: ["Q2 FY26", "Q3", "Q4", "Q1 FY27", "Q2 FY27"], periodEnds: ["2025-09-30", "", "", "", "2026-09-30"], rows: { revenue: [100, 0, 0, 0, 110], net_profit: [10, 0, 0, 0, 9] } } } } as unknown as Financials;
    const l = quarterLine(f);
    expect(l.v).toBe("Q2 FY27: sales +10.0%, net profit −10.0% against a year earlier");
    expect(l.src).toMatch(/quarter ended 30 Sept? 2026/);
    expect(quarterLine({ quarterly: { pl: { ...f.quarterly.pl, periods: ["Q1"], periodEnds: [""], rows: {} } } } as unknown as Financials).why).toMatch(/Fewer than five quarters/);
  });
  it("no line advises", () => {
    const all = [priceLine(1, 1, 1, null), ratingLine({ kind: "visitor" }), findingsLine([{ title: "a" }], [], null), valuationLine(5, "S", [{ symbol: "A", pe: 4 }, { symbol: "B", pe: 6 }] as PeerItem[], null)].map((l) => `${l.v} ${l.why ?? ""}`).join(" ");
    expect(all).not.toMatch(/\b(buy|sell|hold|target|best|avoid|accumulate)\b/i);
  });
});

describe("R1: the summary as a visitor sees it", () => {
  it("draws five lines, asks a visitor to sign in for the rating and keeps the disclaimer", async () => {
    const { ReportSummary } = await import("./ReportSummary");
    const s = {
      meta: { symbol: "TEST", statement: "consolidated" }, profile: { symbol: "TEST", name: "Test Ltd" }, quote: { price: 100, change: 1, changePct: 1, asOf: null },
      keyMetrics: [{ key: "pe", value: 20, unit: "x", label: "P/E", period: "latest" }], strengths: [], watchouts: [], dataQuality: {},
    } as never;
    const qc = new QueryClient({ defaultOptions: { queries: { retry: false, enabled: false } } });
    render(<QueryClientProvider client={qc}><MemoryRouter><ReportSummary s={s} found={{ good: [], flags: [] }} jump={() => {}} /></MemoryRouter></QueryClientProvider>);
    expect(screen.getAllByRole("term").map((t) => t.textContent)).toEqual(["Price", "Rating", "Strengths and flags", "Valuation against peers", "Latest quarter"]);
    expect(screen.getByText("Sign in free to see it")).toBeTruthy();
    expect(screen.getByText(/not a recommendation\. Information only, not investment advice\./)).toBeTruthy();
    expect(screen.getByText("Come with the Gold plan")).toBeTruthy();   // the findings follow the plan, as section "Strengths and weaknesses" does
    expect(screen.getByText("Reading the peers…")).toBeTruthy();         // still loading: says so, never a bare dash
    expect(screen.getByText("Reading the results…")).toBeTruthy();
  });
  it("on the open example company the server still says 'locked' to a visitor: the line asks to sign in, never 'Not rated yet'", async () => {
    hdr.v = { two: true, seesAll: false, prismIn: { kind: "locked" } };   // RELIANCE, 3 Dec 2026: the first local build showed "Not rated yet" here
    const { ReportSummary } = await import("./ReportSummary");
    const s = { meta: { symbol: "RELIANCE", statement: "consolidated" }, profile: { symbol: "RELIANCE", name: "Reliance" }, quote: { price: 1, change: 0, changePct: 0, asOf: null }, keyMetrics: [], strengths: [], watchouts: [], dataQuality: {} } as never;
    const qc = new QueryClient({ defaultOptions: { queries: { retry: false, enabled: false } } });
    render(<QueryClientProvider client={qc}><MemoryRouter><ReportSummary s={s} found={null} jump={() => {}} /></MemoryRouter></QueryClientProvider>);
    expect(screen.getAllByText("Sign in free to see it").length).toBeGreaterThan(0);
    expect(screen.queryByText("Not rated yet")).toBeNull();
  });
});
