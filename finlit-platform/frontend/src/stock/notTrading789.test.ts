// Task #789: a listing that no longer trades says so on its page, with since when and why (GET /api/stocks/{symbol}/trading notTrading).
import { readFileSync } from "node:fs";
import { describe, expect, it } from "vitest";

describe("a listing that no longer trades (task #789)", () => {
  const hero = readFileSync(new URL("./Hero.tsx", import.meta.url), "utf8");
  const lib = readFileSync(new URL("../lib/trading.ts", import.meta.url), "utf8");
  it("the trading facts carry the not-trading record", () => {
    expect(lib).toMatch(/notTrading\?: \{ since: string \| null; missingSince: string; source: string \} \| null/);
  });
  it("the price block names since when and why, and that its figures are left out", () => {
    expect(hero).toMatch(/useTrading\(s\.profile\.symbol\)\.data\?\.notTrading/);
    expect(hero).toMatch(/Not trading since \{fmtDate\(gone\.since \|\| gone\.missingSince\)\}: \{gone\.source\}/);
    expect(hero).toMatch(/left out of FinLit's counts, sums and screens/);
  });
});
