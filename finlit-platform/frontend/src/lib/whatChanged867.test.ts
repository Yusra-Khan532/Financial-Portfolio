// Task #867 (the owner's check of 22 Dec 2026): the watchlist page showed "Reliable Ventures India Ltd (532124)", a bare BSE code beside the name.
// A BSE-only company's code reads "BSE 532124" wherever it is printed beside a name; an NSE symbol is unchanged.
import { describe, expect, it } from "vitest";
import { footnote } from "./whatChanged";
import { filingSummary } from "../newsSentiments/summary";

const data = (notPlaced: { s: string; n: string }[]) => ({ days: 90, events: [], companies: [], notPlaced }) as never;

describe("a BSE code is never shown bare (task #867)", () => {
  it("the What changed note names a BSE-only company with 'BSE <code>', an NSE one with its symbol", () => {
    const t = footnote(data([{ s: "532124", n: "Reliable Ventures India Ltd" }, { s: "WHEELS", n: "Wheels India" }, { s: "526775", n: "526775" }]), () => undefined);
    expect(t).toContain("Reliable Ventures India Ltd (BSE 532124)");
    expect(t).toContain("Wheels India (WHEELS)");
    expect(t).toContain("BSE 526775");
    expect(t).not.toMatch(/\(\d{6}\)/);
    expect(t).not.toMatch(/(?<!BSE )\b\d{6}\b/);
  });
  it("a filing's summary names a BSE-only company with 'BSE <code>'", () => {
    const first = filingSummary({ company: "Reliable Ventures India Ltd", symbol: "532124", topic: "other", type: "General", subtype: "", headline: "Board meeting",
                                   date: "2026-12-20", score: 0, tone: "neu", routine: false, pdfUrl: null }, "2026-12-22")[0];
    expect(first).toContain("Reliable Ventures India Ltd (BSE 532124)");
    expect(first).not.toContain("(532124)");
  });
});
