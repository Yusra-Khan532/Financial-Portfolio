// @vitest-environment jsdom
// Global Desk Part 22 (docs/WORLD.md): Console > World sources. Each group with the source serving it and since when, what the last check tried,
// the newest items with their source, each source's state, last success, newest item, last error and rest, the switch (PUT) and "Check now" (POST).
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { cleanup, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { WorldSourcesAdmin, ago } from "./WorldSourcesAdmin";

const NOW = Date.now();
const iso = (minAgo: number) => new Date(NOW - minAgo * 60_000).toISOString();
const src = (o: Record<string, unknown>) => ({ id: "fed-h15", name: "Federal Reserve H.15 data download", priority: 1, status: "active", part: 1, method: "Data file (CSV)",
  endpoint: "https://www.federalreserve.gov/datadownload/Output.aspx", relay: false, keyEnv: null, keySet: null, refresh: "Every 6 hours", delay: "Daily", maxAgeH: 96,
  enabled: true, health: "ok", adapter: "Federal Reserve Board data download (H.15)", lastSuccess: iso(20), lastError: null, lastErrorAt: null, lastAttempt: iso(20),
  newestItem: iso(60 * 30), items: 2, failCount: 0, retryAt: null, backoffS: 900, attribution: "Source: Board of Governors of the Federal Reserve System (H.15).", ...o });
const VIEW = {
  asOf: iso(0), counts: { groups: 3, byJob: 1, sources: 4, withAdapter: 2, off: 0 },
  groups: [
    { group: "rates-us", topic: "US 2-year and 10-year yields", area: "rates", serving: "treasury-yield-curve", servingSince: iso(15), checkedAt: iso(15), newestAt: iso(60 * 50), note: "US Treasury daily par yield curve took over from fed-h15",
      tried: [{ id: "fed-h15", outcome: "failed", detail: "answered HTTP 500" }, { id: "treasury-yield-curve", outcome: "ok", detail: "2 item(s)" }],
      items: [{ source_id: "treasury-yield-curve", kind: "value", key: "us10y", title: "US 10-year Treasury yield", value: 4.94, unit: "%", as_of: iso(60 * 50), extra: { prev: 4.85 } }],
      itemCount: 2, built: true, active: true, byJob: true,
      sources: [src({ health: "failing", lastError: "answered HTTP 500", lastErrorAt: iso(15), failCount: 1, retryAt: new Date(NOW + 10 * 60_000).toISOString() }),
        src({ id: "treasury-yield-curve", name: "US Treasury daily par yield curve", priority: 2, adapter: "US Treasury daily par yield curve" })] },
    { group: "wire-us-fed", serving: null, servingSince: null, checkedAt: null, newestAt: null, note: "", tried: [], items: [], itemCount: 0, built: true, active: false, byJob: false,
      sources: [src({ id: "fed-press", name: "Federal Reserve press releases", status: "planned", part: 3, health: "waiting", lastSuccess: null, newestItem: null, items: null, adapter: "RSS / Atom feed" })] },
    { group: "px-world-indices", serving: null, servingSince: null, checkedAt: null, newestAt: null, note: "", tried: [], items: [], itemCount: 0, built: false, active: true, byJob: false,
      sources: [src({ id: "yahoo-chart", name: "Yahoo Finance chart", adapter: null, health: "waiting" })] },
  ],
};
const calls = vi.hoisted(() => [] as [string, string, unknown][]);
vi.mock("../../lib/api", async (orig) => {
  const real = await orig<typeof import("../../lib/api")>();
  return { ...real, apiGet: async () => VIEW,
    apiSend: async (method: string, url: string, body?: unknown) => { calls.push([method, url, body]); return url.endsWith("/check") ? { group: "rates-us", serving: "fed-h15", answered: true, switched: true, note: "" } : { ok: true }; } };
});
afterEach(() => { cleanup(); calls.length = 0; });

const show = () => render(<QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}><WorldSourcesAdmin /></QueryClientProvider>);

describe("Console > World sources (Part 22)", () => {
  it("shows the source serving each group, the last check and the newest items with their source", async () => {
    show();
    expect(await screen.findByRole("heading", { level: 2, name: "World sources" })).toBeTruthy();
    expect(screen.getByText(/1 group\(s\) are\s+served by the world-sources job every 15 minutes; 2 of 4 sources have an adapter; 0 switched off/)).toBeTruthy();
    const box = screen.getByRole("region", { name: "US 2-year and 10-year yields rates-us" }), g = within(box);
    expect(box.querySelector(".wd-adm-serving")!.textContent).toMatch(/^In use: US Treasury daily par yield curve since .+ · Last checked 15 min ago · US Treasury daily par yield curve took over from fed-h15$/);
    expect(g.getByText("fed-h15: failed").getAttribute("title")).toBe("answered HTTP 500");
    expect(g.getByText("treasury-yield-curve: answered")).toBeTruthy();
    expect(g.getByText(/US 10-year Treasury yield: 4.94% \(previous 4.85%\)/)).toBeTruthy();
    expect(g.getByText(/· treasury-yield-curve$/)).toBeTruthy();
    const primary = g.getByText("Federal Reserve H.15 data download").closest("tr")!;
    expect(within(primary).getByText("Not answering")).toBeTruthy();
    expect(within(primary).getByText("answered HTTP 500")).toBeTruthy();
    expect(within(primary).getByText(/1 in a row · Next try in 10 min/)).toBeTruthy();
    const second = g.getByText("US Treasury daily par yield curve", { selector: "td b" }).closest("tr")!;
    expect(second.getAttribute("class")).toBe("wd-adm-in");
    expect(within(second).getByText("In use now")).toBeTruthy();
  });

  it("separates groups not in use yet and groups without an adapter", async () => {
    show();
    const planned = within(await screen.findByRole("region", { name: "wire-us-fed" }));
    expect(planned.getByText("Not in use yet (check by hand)")).toBeTruthy();
    expect(planned.getByText("Not checked yet")).toBeTruthy();
    expect(planned.getByText("No source has served this group yet.")).toBeTruthy();
    expect(screen.queryByRole("region", { name: "px-world-indices" })).toBeNull();
    expect(screen.getByText("Groups without an adapter yet (1)")).toBeTruthy();
    expect(screen.getByText("Yahoo Finance chart (Part 1, in use by its own job)")).toBeTruthy();
  });

  it("switches a source off with the reason, and checks a group now", async () => {
    show();
    const g = within(await screen.findByRole("region", { name: "US 2-year and 10-year yields rates-us" }));
    fireEvent.change(g.getByLabelText("Reason for a switch (kept in the audit log)"), { target: { value: "drill" } });
    fireEvent.click(g.getByRole("button", { name: "Switch off Federal Reserve H.15 data download" }));
    await waitFor(() => expect(calls).toContainEqual(["PUT", "/api/world/admin/sources/fed-h15", { enabled: false, note: "drill" }]));
    fireEvent.click(g.getByRole("button", { name: "Check now" }));
    await waitFor(() => expect(calls.some(([m, u]) => m === "POST" && u === "/api/world/admin/groups/rates-us/check")).toBe(true));
    expect((await g.findByRole("status")).textContent).toBe("Checked: served by fed-h15 (switched).");
  });

  it("says times in plain words", () => {
    expect(ago(null)).toBe("—");
    expect(ago(new Date(NOW - 30_000).toISOString(), NOW)).toBe("just now");
    expect(ago(iso(12), NOW)).toBe("12 min ago");
    expect(ago(iso(300), NOW)).toBe("5 h ago");
    expect(ago(iso(3 * 1440), NOW)).toBe("3 days ago");
    expect(ago(new Date(NOW + 10 * 60_000).toISOString(), NOW)).toBe("in 10 min");
  });
});
