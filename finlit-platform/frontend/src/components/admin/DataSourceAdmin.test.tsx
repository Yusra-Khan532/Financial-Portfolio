// @vitest-environment jsdom
// Console > Data source (Part 13): the main switch (with its confirmation), each dataset's own switch, the switch log with undo, the refused-key
// banner and the compare view (differences over 0.5% marked).
import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { afterEach, describe, expect, it, vi } from "vitest";
import type { DataSourceState } from "./DataSourceAdmin";

const sent: { path: string; body: unknown }[] = [];
let STATE: DataSourceState;
vi.mock("../../lib/api", async (orig) => ({
  ...(await orig<typeof import("../../lib/api")>()),
  apiGet: async () => STATE,
  apiSend: async (_m: string, path: string, body?: unknown) => {
    sent.push({ path, body });
    if (path.endsWith("/compare")) {
      return { symbol: "TCS", statement: "consolidated", fields: 2, off: 1, parts: [{ part: "profile", dataset: "profile", finedgeSource: "FinEdge (live)", platformSource: "FinLit Data platform", fields: 2, off: 1, fdpSource: "finedge-copy" }],
        rows: [{ part: "profile", dataset: "profile", field: "data.market_cap", finedge: 100, platform: 102, diffPct: 1.961, off: true, finedgeSource: "FinEdge (live)", platformSource: "FinLit Data platform" },
          { part: "profile", dataset: "profile", field: "data.name", finedge: "TCS", platform: "TCS", diffPct: null, off: false, finedgeSource: "FinEdge (live)", platformSource: "FinLit Data platform" }] };
    }
    return { ...STATE, changed: ["profile"] };
  },
}));
import { DataSourceAdmin } from "./DataSourceAdmin";

const ds = (dataset: string, label: string, mode: "finedge" | "shadow" | "platform" | "frozen" = "finedge") => ({ dataset, label, mode, live: mode === "finedge" ? "FinEdge" : "FinEdge (platform compared)", changedBy: null, changedAt: null });
const base = (): DataSourceState => ({
  datasets: [ds("profile", "Company profile"), ds("dividends", "Dividends", "shadow")], live: "mixed", refused: null, platformKeySet: true,
  platformUrl: "https://data.finlitventures.com/compat/finedge/v1", readyNights: 4,
  readiness: [{ dataset: "profile", label: "Company profile", cleanNights: 4, needed: 4, ready: true, lastNight: "2026-12-04", matchRate: 99.9, compared: 5000, failed: 2, liveMatchRate: 100 },
    { dataset: "dividends", label: "Dividends", cleanNights: 1, needed: 4, ready: false, lastNight: "2026-12-04", matchRate: 98.1, compared: 4000, failed: 10, liveMatchRate: null }],
  log: [{ id: 7, at: "2026-12-01T10:00:00Z", actor: "owner@example.com", dataset: "dividends", from_mode: "finedge", to_mode: "shadow", via: "dataset", undo_of: null }],
  worstDiffs: { dividends: [{ night: "2026-12-04", source: "night", req_key: "/dividend/TCS?", symbol: "TCS", field: "data[0].amount", finedge: "24", platform: "25", diff_pct: 4 }] },
  replaces: [{ job: "candles", what: "daily price files" }],
});
const open = () => render(<QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}><DataSourceAdmin /></QueryClientProvider>);
afterEach(() => { cleanup(); sent.length = 0; vi.restoreAllMocks(); });

describe("Console > Data source", () => {
  it("shows what is live, each dataset's mode and how ready it is", async () => {
    STATE = base(); open();
    expect((await screen.findByTestId("ds-live")).textContent).toBe("mixed");
    const profile = screen.getByRole("group", { name: "Company profile mode" });
    expect(profile.querySelector("[aria-pressed=true]")?.textContent).toBe("FinEdge");
    expect(screen.getByRole("group", { name: "Dividends mode" }).querySelector("[aria-pressed=true]")?.textContent).toBe("Shadow");
    expect(document.body.textContent).toMatch(/1 of 2datasets ready \(4 clean shadow nights\)/);
    expect(document.body.textContent).toMatch(/1 of 4/);
  });
  it("the main switch asks first, then switches every dataset (not-ready ones only when ticked)", async () => {
    STATE = base(); open();
    const confirm = vi.spyOn(window, "confirm").mockReturnValueOnce(false).mockReturnValueOnce(true);
    fireEvent.click(await screen.findByRole("button", { name: "FinLit Data platform" }));
    expect(confirm).toHaveBeenCalledWith("Switch all datasets to FinLit Data platform? Datasets not ready yet stay where they are.");
    expect(sent).toHaveLength(0);
    fireEvent.click(screen.getByLabelText("include not-ready datasets"));
    fireEvent.click(screen.getByRole("button", { name: "FinLit Data platform" }));
    await waitFor(() => expect(sent).toEqual([{ path: "/api/admin/data-source/main", body: { target: "platform", includeNotReady: true } }]));
  });
  it("switches one dataset and undoes a switch from the log", async () => {
    STATE = base(); open();
    const group = await screen.findByRole("group", { name: "Company profile mode" });
    fireEvent.click([...group.querySelectorAll("button")].find((b) => b.textContent === "Shadow")!);
    await waitFor(() => expect(sent[0]).toEqual({ path: "/api/admin/data-source/mode", body: { dataset: "profile", mode: "shadow" } }));
    fireEvent.click(screen.getByRole("button", { name: "Undo" }));
    await waitFor(() => expect(sent[1]).toEqual({ path: "/api/admin/data-source/undo", body: { id: 7 } }));
  });
  it("says so plainly when FinEdge refused the key", async () => {
    STATE = { ...base(), refused: { since: "2026-12-20T00:05:00Z", status: 401 } }; open();
    expect((await screen.findByRole("alert")).textContent).toMatch(/FinEdge refused the key \(HTTP 401.*Visitors see no error page/);
  });
  it("compares a company side by side and marks the differences over 0.5%", async () => {
    STATE = base(); open();
    fireEvent.change(await screen.findByLabelText("Company symbol"), { target: { value: "tcs" } });
    fireEvent.click(screen.getByRole("button", { name: "Compare" }));
    await screen.findByText(/1 of 2 figures differ/);
    expect(sent.at(-1)).toEqual({ path: "/api/admin/data-source/compare", body: { symbol: "TCS", statement: "consolidated" } });
    const off = document.querySelectorAll(".ds-cmp-table tbody tr.ds-off");
    expect(off).toHaveLength(1);
    expect(off[0].textContent).toBe("profiledata.market_cap1001021.961%");
    expect(screen.getByRole("button", { name: "Download as CSV" })).toBeTruthy();
    expect(screen.getByTestId("fdp-profile").textContent).toBe("X-FDP-Source: finedge-copy");      // where the platform's answer came from
  });
});
