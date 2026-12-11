import { readFileSync } from "node:fs";
import { describe, expect, it } from "vitest";

const adv = readFileSync(new URL("./AdvancedScoreScreener.tsx", import.meta.url), "utf8");

// Task #93 named the total "Prism Fundamental score". The 13 Nov screeners handover (task #64, V-7) replaces it: the band reads
// "FinLit Prism · 0–100, higher is better" (not "PRISM FUNDAMENTAL SCORE") and the columns Prism score, Growth & Profitability, Valuation,
// Quality, Risk, Short term, Long term.
describe("Prism names in the Advanced screener (task #64, V-7; task #555)", () => {
  it("the band is FinLit Prism, the total column is Prism Fundamental, and the technical columns are Short term and Long term", () => {
    // task #504 (file 45, S17): one FinLit Prism band over the score, the 4 fundamental pillars and the 2 technical pillars. Task #555 (advanced-screener v6,
    // A3/A4): the band has no date and no second row of parts, and the total column is "Prism Fundamental", built from the 4 pillars
    expect(adv).toContain('{ g: "prism", n: 7, label: "FinLit Prism", own: true, info: <GroupTip name="FinLit Prism" text={PRISM_TIP} /> }');
    expect(adv).not.toContain("parts:");
    expect(adv).toContain('k="prism_final" label="Prism Fundamental"');
    expect(adv).toContain('label="Short term"');
    expect(adv).toContain('label="Long term"');
    expect(adv).not.toContain("Prism Fundamental score");
    expect(adv).not.toContain('label: "Prism score"');
  });
});
