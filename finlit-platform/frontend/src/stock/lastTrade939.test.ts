// Task #939: a company that has long not traded says the day of its last trade in FinLit's price records, once, and gives no reason.
import { readFileSync } from "node:fs";
import { describe, expect, it } from "vitest";

describe("a company that has long not traded (task #939)", () => {
  const hero = readFileSync(new URL("./Hero.tsx", import.meta.url), "utf8");
  it("the trading facts carry the day, and the price block says it when the not-trading line does not", () => {
    expect(readFileSync(new URL("../lib/trading.ts", import.meta.url), "utf8")).toMatch(/lastTrade\?: string \| null;/);
    expect(hero).toContain("{last && !gone && <span className=\"cov-note\" role=\"note\">The last trade in FinLit&apos;s price records is of {fmtDate(last)}.</span>}");
  });
  it("calls its codes codes, not a listing", () => {
    expect(hero).toContain('{useTrading(symbol).data?.lastTrade ? "Codes" : "Listed as"}');
    expect(hero).toContain('<div className="hx-list"><CodesLabel symbol={p.symbol} />');
  });
  it("names no reason", () => {
    expect(hero).not.toMatch(/delisted|suspended/i);
  });
});
