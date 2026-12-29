// @vitest-environment jsdom
// Console > Monitoring, "Errors today" (task #672): the day's errors by fingerprint, most frequent first, server and browser apart, and an
// earlier day chosen from the last 14. The errors and figures here are made up.
import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { afterEach, describe, expect, it, vi } from "vitest";
import type { ErrorsReport } from "./ErrorsToday";

const asked: string[] = [];
let REPORT: ErrorsReport;
vi.mock("../../lib/api", async (orig) => ({ ...(await orig<typeof import("../../lib/api")>()), apiGet: async (url: string) => { asked.push(url); return REPORT; } }));
import { ErrorsToday } from "./ErrorsToday";

const zero = { server: 0, browser: 0, other: 0, kinds: 0 };
const base = (): ErrorsReport => ({
  day: "2026-12-18", totals: { server: 5, browser: 2, other: 0, kinds: 2 }, keptDays: 30, note: "Counted as they happen. Nothing identifies a person.",
  errors: [
    { id: "a1", count: 5, source: "server", kind: "KeyError", status: 500, route: "GET /api/stocks/{symbol}/report", where: "finlit/api.py:812", message: "'…'", first: "09:14", last: "17:02" },
    { id: "b2", count: 2, source: "browser", kind: "chunk", status: 0, route: "/stocks/*", where: "CompanyReport.js:1:23456", message: "Failed to fetch dynamically imported module", first: "11:00", last: "11:00" },
  ],
  recent: [{ day: "2026-12-18", server: 5, browser: 2, other: 0, kinds: 2 }, { day: "2026-12-17", ...zero, server: 1, kinds: 1 },
           ...Array.from({ length: 12 }, (_, i) => ({ day: `2026-12-${String(16 - i).padStart(2, "0")}`, ...zero }))],
});
const open = () => render(<QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}><ErrorsToday /></QueryClientProvider>);
afterEach(() => { cleanup(); asked.length = 0; });

describe("Console > Monitoring, errors today", () => {
  it("shows the totals and each error with where it happened, its place in the code and when", async () => {
    REPORT = base(); open();
    await screen.findByText("server answers of 500 or more");
    const t = document.body.textContent!;
    expect(t).toMatch(/7\s*errors of 2 kinds/);
    expect(t).toMatch(/5\s*server answers of 500 or more/);
    expect(t).toMatch(/2\s*errors in visitors' browsers/);
    expect(t).toContain("Nothing identifies a person.");
    const rows = screen.getAllByRole("table")[0].querySelectorAll("tbody tr");
    expect(rows[0].textContent).toBe("5Server 500 GET /api/stocks/{symbol}/reportKeyError '…' finlit/api.py:81209:14, 17:02");
    expect(rows[1].textContent).toContain("Browser /stocks/*");
    expect(rows[1].textContent).toContain("11:00");
    expect(rows[1].textContent).not.toContain("11:00, 11:00");
  });

  it("opens an earlier day from the last 14", async () => {
    REPORT = base(); open();
    await screen.findByText("server answers of 500 or more");
    expect(asked[0]).toBe("/api/admin/errors?day=");
    fireEvent.click(screen.getByRole("button", { name: "Thu, 17 Dec" }));
    await vi.waitFor(() => expect(asked).toContain("/api/admin/errors?day=2026-12-17"));
  });

  it("says plainly when nothing was counted", async () => {
    REPORT = { ...base(), totals: zero, errors: [] }; open();
    await screen.findByText("server answers of 500 or more");
    expect(document.body.textContent).toContain("No errors counted today.");
  });
});
