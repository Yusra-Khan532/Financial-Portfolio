// @vitest-environment jsdom
// Coordinator, 27 Dec 2026 (#2786 point 1): a one-off CHARGE of at least half the profit without it is "most" too, but the profit left has no
// one-off in it: a charge cut it. So it is never called "mostly one-off items"; it says a large one-off charge is inside. Not rated stays.
// Real companies, from FinLit's stored statements: Biocon's P/E (a charge of ₹394 crore in the four quarters to Sep 2026, profit before tax
// ₹756 crore without it) and Tilaknagar Industries' ROCE (a charge of ₹232 crore in FY26, ₹253 crore without it).
import { afterEach, describe, expect, it, vi } from "vitest";
import { cleanup, render } from "@testing-library/react";
import type { Ratios } from "../lib/api";
import { METERS, Meter, sayOf } from "./Sections3";
import { notRated, oneOffMarkText, peNotCompared, peNotComparedWithPast } from "./oneOffMark";

vi.mock("../lib/auth", async (orig) => {
  const real = await orig<typeof import("../lib/auth")>();
  const auth = () => ({ user: null, planKey: "gold", isAdmin: false, ready: true, plan: "gold", limits: real.LIMITS.gold, seesAll: true, features: [], signOut: async () => undefined });
  return { ...real, useAuth: auth, useAuthMaybe: auth };
});
vi.mock("../lib/ui", async (orig) => {
  const ui = () => ({ theme: "light", toggleTheme: () => undefined, plan: "gold", setPlan: () => undefined, has: () => true, upgrade: () => undefined });
  return { ...(await orig<typeof import("../lib/ui")>()), useUI: ui, useUIMaybe: ui };
});
vi.stubGlobal("ResizeObserver", class { observe() {} unobserve() {} disconnect() {} });
afterEach(cleanup);

const meter = (k: string) => METERS.find((m) => m.key === k)!;
const BIOCON = "One-off items are inside this figure: a charge of ₹394 crore in the four quarters to Sep 2026. Without it, profit before tax would have been ₹756 crore.";
const TI = "One-off items are inside this figure: a charge of ₹232 crore in FY26. Without it, profit before tax would have been ₹253 crore.";
const ratios = (oneOff: Ratios["oneOff"], pe = 98.4, roce = 7.1): Ratios => ({
  meta: { symbol: "BIOCON" }, notes: [],
  latest: { pe: { value: pe, unit: "x", period: "TTM", label: "P/E", better: "lower", group: "valuation" }, roce: { value: roce, unit: "%", period: "FY26", label: "ROCE", better: "higher", group: "returns" } },
  groups: [{ id: "valuation", label: "Valuation", pillar: "v", keys: ["pe"] }, { id: "returns", label: "Returns", pillar: "q", keys: ["roce"] }],
  history: { periods: ["FY25", "FY26"], rows: {} }, valuationHistory: { periods: [], rows: { pe: [], pb: [], ps: [], average_price: [] } },
  glossary: { pe: { key: "pe", label: "P/E" }, roce: { key: "roce", label: "ROCE" } }, oneOff,
} as unknown as Ratios);
const CHARGE = { pe: { kind: "charge" as const, level: "most" as const, exceptionalCr: 394, period: "the four quarters to Sep 2026", pbtWithoutCr: 756.1, line: BIOCON },
  roce: { kind: "charge" as const, level: "most" as const, exceptionalCr: 231.97, period: "FY26", pbtWithoutCr: 252.55, line: TI } };

describe("a large one-off charge is called a charge, never 'mostly one-off items'", () => {
  it("the mark", () => {
    expect(oneOffMarkText(ratios(CHARGE), "pe")).toBe("Large one-off charge inside");
    expect(oneOffMarkText(ratios(CHARGE), "roce")).toBe("Large one-off charge inside");
    const { container } = render(<Meter m={meter("pe")} r={ratios(CHARGE)} on={false} onSel={() => {}} />);
    expect(container.querySelector(".oneoff-mark")!.textContent).toBe("Large one-off charge inside ↓");
    expect(container.querySelector(".mtr-pill")!.textContent).toBe("Not rated");       // not rated stays, for a charge as for a gain
    expect(container.textContent).not.toMatch(/mostly one-off/i);
  });
  it("the sentences under the meters", () => {
    expect(sayOf(meter("pe"), ratios(CHARGE))).toBe("You pay ₹98.4 for every ₹1 of last year's profit, after a large one-off charge.");
    expect(sayOf(meter("roce"), ratios(CHARGE))).toBe("It earned ₹7.1 for every ₹100 of all capital used, after a large one-off charge.");
  });
  it("the P/E is not compared, and says why", () => {
    expect(notRated(ratios(CHARGE), "pe")).toBe("most");
    expect(peNotCompared(ratios(CHARGE))).toBe("Not compared: a large one-off charge is inside this P/E (see the line under Ratios).");
    expect(peNotComparedWithPast(ratios(CHARGE))).toBe(peNotCompared(ratios(CHARGE)));
  });
  it("a large gain keeps its words", () => {
    const gain = { pe: { ...CHARGE.pe, kind: "gain" as const }, roce: null };
    expect(oneOffMarkText(ratios(gain), "pe")).toBe("Mostly one-off items");
    expect(sayOf(meter("pe"), ratios(gain))).toBe("You pay ₹98.4 for every ₹1 of last year's profit, most of it one-off.");
    expect(peNotCompared(ratios(gain))).toBe("Not compared: this P/E is mostly one-off items (see the line under Ratios).");
  });
});
