// @vitest-environment jsdom
// Task #789 (data faults; the coordinator's decision on the PR, 21 Dec 2026): the latest-quarter card with a negative revenue. Rrp Semiconductor's
// Jul-Sep 2025 quarter (revenue -6.82 Cr, as its results filing printed it) is the newest column here: the revenue is shown as reported, with the
// note, and its margins and revenue growth are left out, "not meaningful with negative revenue". A positive company is unchanged.
import { cleanup, render } from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { afterEach, describe, expect, it, vi } from "vitest";
import type { Financials } from "../lib/api";
import { QuarterSection } from "./Sections4";

(globalThis as { ResizeObserver?: unknown }).ResizeObserver ??= class { observe() {} unobserve() {} disconnect() {} };

const P = ["Sep 2024", "Dec 2024", "Mar 2025", "Jun 2025", "Sep 2025"], E = ["2024-09-30", "2024-12-31", "2025-03-31", "2025-06-30", "2025-09-30"];
function fin(rev: number[], flagged = false): Financials {
  const q = { unit: "Cr", period: "quarterly", periods: P, periodEnds: E,
    rows: { revenue: rev, expenses: [4.03, 8.4, 4.63, 0.3, 0.35], operating_profit: [1.63, 6.42, 1.46, -0.14, rev[4] - 0.11], net_profit: [1.82, 6.56, -1.59, -0.29, -7.15], eps: [1.34, 4.81, -1.16, -0.21, -5.21] },
    ...(flagged ? { flagged: [{ period: "Sep 2025", periodEnd: "2025-09-30", rule: "negative_revenue", note: "negative revenue as reported by the company", ratios: "not meaningful with negative revenue" }] } : {}) };
  return { meta: { symbol: "504346", statement: "standalone", generatedAt: "", version: 1, scoreModel: "" }, unit: "Cr", yearly: { pl: { ...q, period: "yearly", periods: [], periodEnds: [], rows: {} } },
    quarterly: { pl: q } } as unknown as Financials;
}
const mount = (f: Financials) => render(<QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}><QuarterSection f={f} /></QueryClientProvider>);

describe("latest quarter with a negative revenue (#789)", () => {
  afterEach(() => { cleanup(); vi.restoreAllMocks(); });
  it("shows the revenue as reported, the note, and no margin or revenue growth", () => {
    vi.spyOn(globalThis, "fetch").mockImplementation(async () => ({ ok: false, status: 503, headers: new Headers(), json: async () => ({}), text: async () => "" }) as Response);
    const { container } = mount(fin([5.66, 14.82, 6.0, 0.01, -6.82], true));
    const text = container.textContent || "";
    expect(text).toMatch(/Revenue−₹7 Cr/); expect(text).not.toMatch(/Revenue−₹7 Cr[^A-Z]*%/);                    // the revenue tile, as reported (rounded), no growth
    expect(text).toContain("Sep 2025: negative revenue as reported by the company; its margins and growth rates are not meaningful with negative revenue.");
    expect(text).not.toMatch(/% margin/);                                                     // no operating or net margin under the tiles
    const revRow = [...container.querySelectorAll("tbody tr")].find((r) => r.querySelector("td")?.textContent === "Revenue")!;
    expect(revRow.querySelectorAll('[aria-label*="not meaningful with negative revenue"]').length).toBe(2);   // vs last quarter and vs year ago
    expect(revRow.textContent?.startsWith("Revenue−7")).toBe(true);                         // −6.82 shown as reported (0 places: −7)
  });
  it("leaves a positive company exactly as before", () => {
    vi.spyOn(globalThis, "fetch").mockImplementation(async () => ({ ok: false, status: 503, headers: new Headers(), json: async () => ({}), text: async () => "" }) as Response);
    const { container } = mount(fin([5.66, 14.82, 6.0, 0.01, 6.82]));
    const text = container.textContent || "";
    expect(text).toMatch(/% margin/);
    expect(text).not.toContain("negative revenue");
  });
});
