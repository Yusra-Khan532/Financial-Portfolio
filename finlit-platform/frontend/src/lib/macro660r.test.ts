// Task #660 part R (23-cr3): "Build your own chart" at 1Y said "Not enough months in common" for CPI against the repo rate. The repo rate had a
// December point and CPI ended in November; each series was cut back 12 months from its own newest point, so only 11 months were common and the
// correlation (which needs 12) gave up. alignedCut keeps the last 12 months the two have in common.
import { describe, expect, it } from "vitest";
import { align, alignedCut, correlation, type Pt } from "./macro";

const monthly = (from: [number, number], n: number, f: (i: number) => number): Pt[] =>
  Array.from({ length: n }, (_, i) => { const m = from[1] - 1 + i; return [`${from[0] + Math.floor(m / 12)}-${String((m % 12) + 1).padStart(2, "0")}-01`, f(i)] as Pt; });

describe("task #660 R: alignedCut", () => {
  const cpi = monthly([2023, 1], 35, (i) => 5 + Math.sin(i / 3));          // Jan 2023 .. Nov 2025
  const repo = monthly([2023, 1], 36, (i) => 6 + Math.sin(i / 3 + 0.4));   // Jan 2023 .. Dec 2025, one month ahead
  it("1Y: twelve common months even when one series runs a month ahead, so the correlation is worked out", () => {
    const cut = (p: Pt[], m: number) => p.slice(-m);                        // the old way: each series cut from its own newest point
    expect(align(cut(cpi, 12), cut(repo, 12))).toHaveLength(11);
    expect(correlation(align(cut(cpi, 12), cut(repo, 12)))).toBeNull();
    const pairs = alignedCut(cpi, repo, 12);
    expect(pairs).toHaveLength(12);
    expect(pairs[0][2]).toBe("2024-12-01"); expect(pairs[11][2]).toBe("2025-11-01");
    expect(correlation(pairs)).not.toBeNull();
  });
  it("0 months keeps every common month; a cut never invents a pair", () => {
    expect(alignedCut(cpi, repo, 0)).toHaveLength(35);
    expect(alignedCut(cpi, repo, 36)).toHaveLength(35);
    expect(alignedCut([], repo, 12)).toEqual([]);
  });
});
