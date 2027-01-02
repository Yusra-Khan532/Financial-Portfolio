import { describe, expect, it } from "vitest";
import { publicPrism, unlistedPart, unlistedSignals } from "./prismPublic";
import full from "./__fixtures__/prismReport.json";
import { stage3_cap_binds as tech } from "./__fixtures__/prismTechnicalBuilt.json";
import example from "./prismExample.json";

type R = { rating: { metrics: { part: string; metric: string }[]; unlisted: Record<string, { lean: string }> }; technicalAssessment: Record<"shortTerm" | "longTerm", { factors: { key: string; detail: string }[]; unlisted: string | null }> };
const cut = publicPrism({ ...full, technicalAssessment: tech }) as unknown as R;

describe("what a Prism report shows (25 Dec 2026)", () => {
  it("lists fewer measures and signals than the calculation sends, and says so for every part it cut", () => {
    const sent = (full as unknown as R).rating.metrics;
    for (const p of ["fundamental", "valuation", "quality", "risk"]) {
      const shown = cut.rating.metrics.filter((m) => m.part === p).length;
      expect(shown, p).toBeGreaterThan(0);
      expect(shown, p).toBeLessThan(sent.filter((m) => m.part === p).length);
      expect(unlistedPart(cut.rating.unlisted[p] as never), p).toMatch(/^They count in this score\. Together they/);
    }
    for (const h of ["shortTerm", "longTerm"] as const) { expect(cut.technicalAssessment[h].factors).toHaveLength(8); expect(unlistedSignals(cut.technicalAssessment[h].unlisted as never)).toMatch(/^They count in this score\. Together they/); }
  });
  it("a signal's line carries none of the model's settings", () => {
    for (const h of ["shortTerm", "longTerm"] as const) for (const f of cut.technicalAssessment[h].factors) expect(f.detail, f.key).not.toMatch(/EMA|SMA|MACD|RSI|ADX|OBV|regime|sessions|\bbars\b/);
  });
  it("runs twice without changing anything, and leaves an answer that is not a report alone", () => {
    expect(publicPrism(cut)).toEqual(cut);
    expect(publicPrism({ status: "none" })).toEqual({ status: "none" });
  });
  it("the public example is already cut", () => { expect(publicPrism(example)).toEqual(example); });
});
