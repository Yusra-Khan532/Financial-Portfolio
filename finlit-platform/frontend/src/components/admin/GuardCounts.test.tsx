// @vitest-environment jsdom
// Console > Monitoring, readers turned away by the company limit (task #720; finlit/guardcount.py). The numbers here are made up.
import { cleanup, render, screen, within } from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { afterEach, describe, expect, it, vi } from "vitest";
import type { GuardReport } from "./GuardCounts";

let REPORT: GuardReport | Error;
const asked: string[] = [];
vi.mock("../../lib/api", async (orig) => ({ ...(await orig<typeof import("../../lib/api")>()), apiGet: async (url: string) => { asked.push(url); if (REPORT instanceof Error) throw REPORT; return REPORT; } }));
import { GuardCounts } from "./GuardCounts";

const open = () => render(<QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}><GuardCounts /></QueryClientProvider>);
afterEach(cleanup);

describe("Console > Monitoring: turned away by the company limit", () => {
  it("shows a row per day and kind of reader, and whether visitors have more room", async () => {
    REPORT = { room: false, days: [{ date: "2026-12-25", refused: { visitor4: { day: 1200, minute: 30, addresses: 45 }, bot: { day: 0, minute: 7, addresses: 1 } } }, { date: "2026-12-24", refused: {} }] };
    open();
    const rows = within(await screen.findByRole("table")).getAllByRole("row").slice(1).map((r) => within(r).getAllByRole("cell").map((c) => c.textContent));
    expect(rows).toEqual([["2026-12-25", "Visitors, address that can be shared (IPv4)", "45", "1,200", "30"], ["2026-12-25", "Named bots", "1", "0", "7"]]);
    expect(asked).toEqual(["/api/admin/model-guard?days=7"]);
    expect(document.body.textContent).toContain("More room for visitors: off");
  });
  it("says so when nobody was turned away, and when the counts cannot be read", async () => {
    REPORT = { room: true, days: [{ date: "2026-12-25", refused: {} }] };
    open();
    expect(await screen.findByText("Nobody has been turned away in this period.")).toBeTruthy();
    expect(document.body.textContent).toContain("More room for visitors: on");
    cleanup();
    REPORT = new Error("boom"); open();
    expect(await screen.findByText("The counts could not be loaded.")).toBeTruthy();
  });
});
