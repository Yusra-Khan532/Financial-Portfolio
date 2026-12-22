// @vitest-environment jsdom
// Task #907 (21 Dec 2026): a period whose figures are exactly an earlier period's arrives blank from the API, with its reason in the table's `blanked`
// list; the company page says why each blank is blank, and "vs year ago" / "vs last quarter" are found by date, not by counting columns (Timken's stored
// quarters skip Jun and Sep 2025, so four columns back from Sep 2026 was Mar 2025). Fixture: Timken's served quarters of 21 Dec 2026 with the Mar 2026
// quarter blanked as the backend now serves it.
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { cleanup, render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import type { Financials, Table } from "../lib/api";

vi.mock("../lib/auth", () => ({ useAuth: () => ({ showcase: [], user: null }) }));
vi.mock("../lib/ui", async (orig) => ({ ...(await orig<typeof import("../lib/ui")>()), useUI: () => ({ plan: "basic", has: () => true, upgrade: () => undefined, toast: () => undefined }), useThemeKey: () => "light" }));
import { blankedNotes } from "./Sections";
import { QuarterSection, quarterIdx } from "./Sections4";

beforeEach(() => {
  globalThis.ResizeObserver = globalThis.ResizeObserver || class { observe() {} unobserve() {} disconnect() {} } as unknown as typeof ResizeObserver;
  vi.stubGlobal("fetch", vi.fn(async () => new Response("{}", { status: 404 })));
});
afterEach(() => { cleanup(); vi.unstubAllGlobals(); });

const TIMKEN_Q: Table = {
  unit: "Cr", period: "quarterly", periods: ["Mar 2025", "Dec 2025", "Mar 2026", "Jun 2026", "Sep 2026"],
  periodEnds: ["2025-03-31", "2025-12-31", "2026-03-31", "2026-06-30", "2026-09-30"],
  rows: { revenue: [1089.83, 779.67, null, 943.32, 986.04], net_profit: [158.31, 54.56, null, 119.66, 120.89], operating_profit: [241.78, 100.77, null, 177.62, 184.22], eps: [21.05, 7.25, null, 15.91, 16.07] },
  blanked: [{ period: "Mar 2026", periodEnd: "2026-03-31", sameAs: "Mar 2025", sameAsEnd: "2025-03-31", rule: "later period", reason: "Same figures as Mar 2025; being checked" }],
};

describe("task #907: blanked periods on the company page", () => {
  it("finds the year-ago and previous quarter by date, not by counting columns", () => {
    expect(quarterIdx(TIMKEN_Q)).toEqual({ last: 4, prev: 3, yoy: -1 });          // Sep 2025 is not held: no "vs year ago", never Mar 2025
    const even = { periods: ["a", "b", "c", "d", "e"], periodEnds: ["2025-09-30", "2025-12-31", "2026-03-31", "2026-06-30", "2026-09-30"] };
    expect(quarterIdx(even)).toEqual({ last: 4, prev: 3, yoy: 0 });
    expect(quarterIdx({ periods: ["a", "b", "c", "d", "e"], periodEnds: [] })).toEqual({ last: 4, prev: 3, yoy: 0 });   // no dates: as before
  });

  it("says why each blank is blank", () => {
    expect(blankedNotes(TIMKEN_Q)).toEqual(["No figures shown for Mar 2026: same figures as Mar 2025; being checked against the company's own filing, so nothing on this page is worked out from it."]);
    expect(blankedNotes({})).toEqual([]);
    const f = { meta: { symbol: "TIMKEN", statement: "consolidated" }, unit: "Cr", yearly: { pl: { ...TIMKEN_Q, periods: [], periodEnds: [], rows: {} }, bs: { periods: [], rows: {} }, cf: { periods: [], rows: {} } }, quarterly: { pl: TIMKEN_Q } } as unknown as Financials;
    render(<QueryClientProvider client={new QueryClient()}><MemoryRouter><QuarterSection f={f} /></MemoryRouter></QueryClientProvider>);
    expect(screen.getByText(/No figures shown for Mar 2026: same figures as Mar 2025/)).toBeTruthy();
    expect(document.body.textContent).not.toContain("(year ago)");             // no year-ago column: Sep 2025 is not in the data
  });
});
