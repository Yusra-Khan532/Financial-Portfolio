// @vitest-environment jsdom
// Task #542 (M63b, M63c). Live, 1 Jun to 4 Dec 2026: FII read ₹13,753 Cr in one place and +₹16,888 Cr in another because 17 Jul had an FII figure and no DII
// figure (126 sessions against 125); the second figure now names that day. And every net flow shows its sign: the first figure had no "+".
import { cleanup, render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import type { FlowDay, Flows } from "../lib/flows";
import { commonSpan, gapText } from "../lib/flowsMath";
import sample from "../lib/fixtures/flows.sample.json";

const st = vi.hoisted(() => ({ data: null as unknown }));
vi.mock("../lib/flows", async (orig) => ({ ...(await orig<typeof import("../lib/flows")>()), useFlows: () => ({ data: st.data, isLoading: false, isError: false, error: null }) }));
vi.mock("../lib/ui", () => ({ useUI: () => ({ toast: vi.fn(), plan: "basic" }) }));
vi.mock("../lib/title", () => ({ useDocTitle: () => undefined }));
import { FiiDiiPage } from "./FiiDii";

// 1 Jun to 4 Dec 2026 on weekdays (134 days); FII +100 a day, DII +10; the 34th day (17 Jul) has FII and no DII, as the live data does
function series(): FlowDay[] {
  const out: FlowDay[] = [];
  for (let t = Date.UTC(2026, 5, 1); t <= Date.UTC(2026, 11, 4); t += 864e5) {
    const dt = new Date(t); if (dt.getUTCDay() === 0 || dt.getUTCDay() === 6) continue;
    const d = dt.toISOString().slice(0, 10);
    out.push({ d, fii: { buy: null, sell: null, net: d === "2026-07-17" ? -3135 : 100 }, dii: d === "2026-07-17" ? null : { buy: null, sell: null, net: 10 } });
  }
  return out;
}
const days = series(), n = days.length, last = days[n - 1].d;
const payload = (): Flows => ({
  ...(sample as unknown as Flows), today: last, days, index: null, correlation: null, periods: [], monthly: [], yearly: [],
  latest: { d: last, fii: days[n - 1].fii, dii: days[n - 1].dii, combinedNet: 110, fiiShareOfSelling: null, mood: "Balanced" },
  streaks: { fii: null, dii: null }, last30: { fii: 3000, dii: 300, days: 30 },
  coverage: { from: days[0].d, to: last, sessions: n, diiSessions: n - 1, diiFrom: days[0].d, diiPublishedFrom: days[0].d, diiReason: undefined },
});
beforeEach(() => { st.data = payload(); vi.stubGlobal("ResizeObserver", class { observe() {} unobserve() {} disconnect() {} }); });
afterEach(cleanup);

describe("the day with FII and no DII is named beside the second figure", () => {
  it("commonSpan lists it, gapText names it", () => {
    expect(commonSpan(days)!.gaps).toEqual(["2026-07-17"]);
    expect(gapText(["2026-07-17"])).toBe("no DII figure for 17 Jul 2026");
    expect(gapText(["2026-07-17", "2026-07-20"])).toBe("no DII figure for 17 Jul 2026 and 20 Jul 2026");
    expect(gapText(["2026-07-01", "2026-07-02", "2026-07-03", "2026-07-06", "2026-07-07"])).toBe("no DII figure for 1 Jul 2026, 2 Jul 2026, 3 Jul 2026 and 2 more days");
    expect(gapText([])).toBe("");
  });
  it("in the chart's totals and in the calendar", () => {
    render(<MemoryRouter><FiiDiiPage /></MemoryRouter>);
    const whole = (n - 1) * 100 - 3135, common = (n - 1) * 100;
    const sum = screen.getByLabelText("Totals for the range").textContent!;
    expect(sum).toContain(`FII (whole range) +₹${whole.toLocaleString("en-IN")} Cr`);
    expect(sum).toContain(`(${n - 1} sessions; no DII figure for 17 Jul 2026): FII +₹${common.toLocaleString("en-IN")} Cr`);
    const cal = screen.getByRole("region", { name: /Daily flow calendar/ }).textContent!;
    expect(cal).toContain(`FII since 1 Jun 2026: +₹${whole.toLocaleString("en-IN")} Cr`);          // M63c: the first figure has its + now
    expect(cal).toContain(`same ${n - 1} sessions as DII (no DII figure for 17 Jul 2026): +₹${common.toLocaleString("en-IN")} Cr`);
  });
});

describe("every net flow shows its sign", () => {
  it("no positive net flow on the page is written without + (gross buy and sell figures have none)", () => {
    const { container } = render(<MemoryRouter><FiiDiiPage /></MemoryRouter>);
    const t = container.textContent!.replace(/(Buy|Sell|gross buy \/ sell)[^·]*/gi, "");
    expect(t).toMatch(/\+₹/);
    expect(t).not.toMatch(/[▲:] ₹\d/);    // "▲ ₹13,753 Cr" and "FII since 1 Jun 2026: ₹13,753 Cr" before
  });
});
