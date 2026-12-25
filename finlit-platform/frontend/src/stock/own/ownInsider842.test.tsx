// @vitest-environment jsdom
// Task #842 (FinLit AI A10): the Ownership section's "Insider & SAST trades" tab shows each trade as filed (who, acquired or disposed, how,
// shares, holding before and after, the filing's link), says so when none is held, and says so when the request fails.
import { cleanup, render, screen, within } from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

const st = vi.hoisted(() => ({ body: null as unknown, fail: false }));
vi.mock("../../lib/api", async (orig) => ({ ...(await orig<typeof import("../../lib/api")>()),
  apiGet: vi.fn(async () => { if (st.fail) throw new Error("down"); return st.body; }) }));

import { OwnInsider, type InsiderResp } from "./OwnInsider";

const BODY: InsiderResp = { symbol: "DABUR", total: 2, since: "2026-12-01", note: "x", rows: [
  { id: 1, form: "pit_form_c", formName: "Form C", person: "Mukesh Kumar Mishra", category: "employee", promoter: false, direction: "acquired",
    how: "esop", mode: "ESOP", shares: 3500, valueRs: 1965250, beforePct: 0.01, afterPct: 0.01, tradeFrom: "2026-12-09", tradeTo: "2026-12-09",
    filed: "2026-12-10", link: "https://nsearchives.nseindia.com/corporate/DABUR_1.pdf" },
  { id: 2, form: "sast_29_2", formName: "Reg 29(2)", person: "Visan Holdings Private Limited", category: "promoter", promoter: true, direction: "disposed",
    how: "pledge", mode: "encumbrance", shares: 6000000, valueRs: null, beforePct: 67.03, afterPct: 64.72, tradeFrom: "2026-12-01", tradeTo: null,
    filed: "2026-12-02", link: null }] };

const open = () => render(<QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}><OwnInsider symbol="DABUR" /></QueryClientProvider>);
beforeEach(() => { st.body = BODY; st.fail = false; });
afterEach(cleanup);

describe("the Insider & SAST trades tab", () => {
  it("lists each trade as filed, with the filing's link", async () => {
    open();
    const table = await screen.findByRole("table");
    const rows = within(table).getAllByRole("row");
    expect(rows).toHaveLength(3);
    expect(rows[1].textContent).toContain("Mukesh Kumar Mishra");
    expect(rows[1].textContent).toContain("Employee");
    expect(rows[1].textContent).toContain("Acquired");
    expect(rows[1].textContent).toContain("ESOP");
    expect(rows[1].textContent).not.toContain("ESOP · ESOP");                // how and mode saying the same thing are shown once
    expect(rows[1].textContent).toContain("3,500");
    expect(within(rows[1]).getByRole("link").getAttribute("href")).toBe("https://nsearchives.nseindia.com/corporate/DABUR_1.pdf");
    expect(rows[2].textContent).toContain("Disposed");
    expect(rows[2].textContent).toContain("Pledge");
    expect(rows[2].textContent).toContain("67.03% → 64.72%");
    expect(screen.getByText(/not a recommendation/)).toBeTruthy();
    expect(document.body.textContent).not.toMatch(/\b(buy signal|sell signal|bullish|bearish)\b/i);
  });
  it("says so when none is held, or when the request fails", async () => {
    st.body = { ...BODY, rows: [], total: 0, since: null };
    open();
    expect(await screen.findByText(/has read no insider-trading/)).toBeTruthy();
    cleanup();
    st.fail = true;
    open();
    expect(await screen.findByText(/could not be loaded/, undefined, { timeout: 5000 })).toBeTruthy();   // after the tab's one retry
  });
});
