// Task #631 (founder, 10 Dec 2026): "shorten those 13 phone descriptions to fit 2 lines". On a phone the page header's description is clamped to
// two lines (page-header.css, founder rule of 22 Nov); 13 pages had longer lines (and 2 more Global Desk pages found after), so their ends were cut. At the phone's 14px body size two lines
// hold about 80 characters (Sortino's 80 and the SIP calculator's 81 fit; the old 100+ did not). Long sentences stay the pages' search descriptions.
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { describe, expect, it } from "vitest";

const read = (f: string) => readFileSync(join(process.cwd(), "src", f), "utf8");
// Task #709: /timeline left this list: News sentiments has no page header now; its title card is the V3 "Filing desk" pack's masthead.
const HEADS: [string, string, string][] = [   // page, file, the header's line
  // /ipo and /deals: task #716 (the team's IPO dashboard pack) replaced the header box with the pack's breadcrumb and title, so there is no description line
  ["/funds/compare", "pages/FundHeadToHead.tsx", "Two funds of one category on returns, risk, consistency and cost, 1–10 years."],
  ["/learn/fno-academy", "pages/FnoAcademy.tsx", "Indian futures and options in ten modules, with rupee examples and quizzes."],
  ["/markets", "pages/MarketsToday.tsx", "Indices, sectors, FII and DII money, IPO, results and world markets, live."],
  ["/sharpe-ratio-calculator", "pages/RiskRatioCalculators.tsx", "Measure the return above the risk-free rate for each unit of volatility."],
  ["/sip-pulse", "sippulse/SipPulse.tsx", "Last month's mutual fund flows in India, by fund type and sector funds (AMFI)."],
  ["/world/calendar", "pages/WorldCalendar.tsx", "This fortnight's releases and decisions, India and world, in IST, with figures."],
  ["/world/drivers", "pages/WorldDrivers.tsx", "How world and India drivers reach Indian sectors: channel, direction and why."],
  ["/world/gauges", "pages/WorldGauges.tsx", "Gauges FinLit works out from public sources, each with its inputs to check."],
  ["/world/markets", "pages/WorldMarkets.tsx", "World indices, US futures, currencies, rates, commodities and crypto, sourced."],
  ["/world (Global Desk)", "lib/worldDesk.ts", "Market-moving world news, ranked by how it reaches Indian sectors and shares."],
  ["/world/sources", "pages/WorldSources.tsx", "Every Global Desk source: its use, whether it is working, and its backups."],
  ["/xirr-calculator", "pages/XirrCalculator.tsx", "The yearly return on money put in and taken out on different dates."],
];

describe("task #631: the phone header descriptions fit the two-line clamp (15; 14 since task #709 took /timeline's page header away)", () => {
  it.each(HEADS)("%s: the header's line is in the page and at most 80 characters", (_, file, line) => {
    expect(read(file)).toContain(line);
    expect(line.length).toBeLessThanOrEqual(80);
  });
  it("the Global Desk pages give the header the short line and keep the full sentence for search", () => {
    for (const [f, head, full] of [["pages/WorldCalendar.tsx", "CALENDAR_HEAD", "CALENDAR_LINE"], ["pages/WorldDrivers.tsx", "DRIVERS_HEAD", "DRIVERS_LINE"],
      ["pages/WorldGauges.tsx", "GAUGES_HEAD", "GAUGES_LINE"], ["pages/WorldSources.tsx", "SOURCES_HEAD", "SOURCES_LINE"],
      ["pages/WorldMarkets.tsx", "MARKETS_HEAD", "MARKETS_LINE"], ["pages/WorldDesk.tsx", "DESK_HEAD", "DESK_LINE"]]) {
      const t = read(f);
      expect(t).toContain(`description={${head}}`);
      expect(t).toMatch(new RegExp(`useDocTitle\\("[^"]+", ${full}\\)`));
    }
  });
  it("the phone clamp itself is unchanged (two lines)", () => {
    expect(read("styles/page-header.css")).toContain(":root:root main .ph-desc { display: -webkit-box; -webkit-line-clamp: 2;");
  });
});
