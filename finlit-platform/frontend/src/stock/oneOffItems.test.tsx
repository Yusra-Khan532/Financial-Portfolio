// @vitest-environment jsdom
// Coordinator, 27 Dec 2026 (#2828 points 3 and 4): an unrated ("unproven") ratio says why, with a mark leading there; the list under the meters
// is one item per one-off and period (backend oneoff.period_items), and every ratio's mark still leads to its item. Vodafone Idea's shape.
import { afterEach, describe, expect, it, vi } from "vitest";
import { cleanup, render } from "@testing-library/react";
import type { Ratios } from "../lib/api";
import { METERS, Meter, OneOffLines, sayOf } from "./Sections3";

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

const WHY = "FinLit can't rebuild this figure from the statements it holds, and one-off items fell in its period, so it isn't rated.";
const GAIN = "A one-off gain of ₹59,718 crore in the four quarters to Sep 2026 is inside: P/E, ROA, net margin, EBIT margin and EV/EBITDA. Without it: profit before tax would have been a loss of ₹22,740 crore, profit before interest and tax ₹1,260 crore, EBITDA ₹24,588 crore.";
const e = (label: string, value: number, period = "TTM", group = "returns") => ({ value, unit: "%", period, label, better: "higher", group });
const ratios = (): Ratios => ({
  meta: { symbol: "IDEA" }, notes: [],
  latest: { pe: e("P/E", 3.15), roce: e("ROCE", 38.47, "FY26"), roa: e("ROA", 9), net_margin: e("Net margin", 30), ebit_margin: e("EBIT margin", 90), ev_ebitda: e("EV/EBITDA", 3.29), roe: e("ROE", 25) },
  groups: [{ id: "returns", label: "Returns", pillar: "q", keys: ["roce", "roe"] }], history: { periods: [], rows: {} }, valuationHistory: { periods: [], rows: { pe: [], pb: [], ps: [], average_price: [] } },
  glossary: {},
  oneOff: { pe: { kind: "gain", level: "most", line: "x" }, roce: { kind: "gain", level: "unproven", line: WHY },
    ratios: { roe: { kind: "charge", level: "most", base: "net_profit", line: "y" } },
    items: [{ keys: ["pe", "roa", "net_margin", "ebit_margin", "ev_ebitda"], label: null, text: GAIN }, { keys: ["roe"], label: "ROE", text: "y" }, { keys: ["roce"], label: "ROCE", text: WHY }] },
} as unknown as Ratios);
const meter = (k: string) => METERS.find((m) => m.key === k)!;

describe("the one-off list and the unrated mark", () => {
  it("one item per one-off and period, each ratio's anchor inside it", () => {
    const { container } = render(<OneOffLines r={ratios()} />);
    const li = container.querySelectorAll(".oneoff-lines li");
    expect(li).toHaveLength(3);
    expect(li[0].textContent).toBe(GAIN);
    for (const k of ["pe", "roa", "net_margin", "ebit_margin", "ev_ebitda"]) expect(li[0].querySelector(`#oneoff-${k}`) ?? (li[0].id === `oneoff-${k}` ? li[0] : null)).not.toBeNull();
    expect(li[2].textContent).toBe(`ROCE ${WHY}`);
    expect(li[2].id).toBe("oneoff-roce");
  });
  it("an unrated ROCE's grey badge has a mark leading to why", () => {
    const { container } = render(<Meter m={meter("roce")} r={ratios()} on={false} onSel={() => {}} />);
    expect(container.querySelector(".mtr-pill")!.textContent).toBe("Not rated");
    const a = container.querySelector(".oneoff-mark") as HTMLAnchorElement;
    expect(a.textContent).toBe("Why not rated ↓");
    expect(a.getAttribute("href")).toBe("#oneoff-roce");
  });
  it("a large one-off charge inside ROE is called a charge", () => {
    expect(sayOf(meter("roe"), ratios())).toBe("It earned ₹25.0 for every ₹100 of shareholders' money, after a large one-off charge.");
  });
});
