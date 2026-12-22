// @vitest-environment jsdom
// Console > Data source (Part 13): the main switch (with its confirmation), each dataset's own switch, the switch log with undo, the refused-key
// banner and the compare view (differences over 0.5% marked). Part 13R: each figure's category and reason, the section grid, the lagging parts, and
// the "Download PDFs" panel (asks the server's report-pdfs job, follows it, then offers the zip).
import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { afterEach, describe, expect, it, vi } from "vitest";
import type { DataSourceState } from "./DataSourceAdmin";

const sent: { path: string; body: unknown }[] = [];
let STATE: DataSourceState;
let CATS = false;
let REPORT: Record<string, unknown> = { symbol: "TCS", state: "done", run: "20261201-101500", files: ["TCS-consolidated-1-finedge.pdf", "TCS-consolidated-2-finlit-data-platform.pdf", "TCS-consolidated-3-comparison.pdf"], generatedAt: "2026-12-01T10:15:00Z", platformKeySet: true };
const CAT_ANSWER = {
  symbol: "TCS", statement: "consolidated", fields: 3, off: 2, asOf: "2026-12-01",
  parts: [{ part: "pl_annual", dataset: "financials", finedgeSource: "FinEdge (live)", platformSource: "FinLit Data platform", fields: 3, off: 2, fdpSource: "platform" }],
  rows: [
    { part: "pl_annual", dataset: "financials", field: "financials[period_end=20160331].eps", finedge: 25, platform: 100, diffPct: 75, off: true, finedgeSource: "FinEdge (live)", platformSource: "FinLit Data platform",
      category: "differs", reasonCode: "eps_adjusted", reason: "Per-share figure adjusted for a later bonus, split or rights issue, FinEdge's way (×4)", explained: true, section: "financials", period: "2016-03-31" },
    { part: "pl_annual", dataset: "financials", field: "financials[period_end=20260630].sales", finedge: 5, platform: null, diffPct: null, off: true, finedgeSource: "FinEdge (live)", platformSource: "FinLit Data platform",
      category: "lagging", reasonCode: "platform_behind", reason: "Newer than the platform's newest period (2026-03-31)", explained: true, section: "financials", period: "2026-06-30" },
    { part: "pl_annual", dataset: "financials", field: "financials[period_end=20260331].sales", finedge: 5, platform: 5, diffPct: 0, off: false, finedgeSource: "FinEdge (live)", platformSource: "FinLit Data platform",
      category: "same", reasonCode: null, reason: null, explained: true, section: "financials", period: "2026-03-31" }],
  categories: { same: 1, differs: 1, missing_ours: 0, only_ours: 0, lagging: 1 },
  sections: { financials: { fields: 3, same: 1, differs: 1, differsUnexplained: 0, missing_ours: 0, only_ours: 0, lagging: 1 } },
  lagging: [{ part: "pl_quarterly", finedgeNewest: "2026-06-30", platformNewest: "2026-03-31", finedgeAgeDays: 154, platformAgeDays: 245, behindPeriods: 1 }],
};
vi.mock("../../lib/api", async (orig) => ({
  ...(await orig<typeof import("../../lib/api")>()),
  apiGet: async (path: string) => (path.includes("/reports/") ? REPORT : STATE),
  apiSend: async (_m: string, path: string, body?: unknown) => {
    sent.push({ path, body });
    if (path.endsWith("/reports")) return { ...REPORT, state: "queued", position: 1 };
    if (path.endsWith("/compare") && CATS) return CAT_ANSWER;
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
  it("says so plainly when FinEdge stopped answering without refusing the key (task #923)", async () => {
    STATE = { ...base(), refused: { since: "2026-12-27T00:05:00Z", status: null, kind: "dark", reason: "12 core answers in a row failed (last: no answer); then 3 of 3 checks: no answer" } }; open();
    const t = (await screen.findByRole("alert")).textContent || "";
    expect(t).toMatch(/FinEdge stopped answering .*3 of 3 checks: no answer\).*Visitors see no error page.*clears by itself/);
    expect(t).not.toMatch(/HTTP/);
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
  it("gives each figure its category and reason, the section grid and the lagging parts, and filters by category", async () => {
    STATE = base(); CATS = true; open();
    fireEvent.change(await screen.findByLabelText("Company symbol"), { target: { value: "tcs" } });
    fireEvent.click(screen.getByRole("button", { name: "Compare" }));
    await screen.findByText(/1 of 3 figures the same/);
    expect(screen.getByRole("table", { name: "Figures per section and category" }).textContent).toContain("Financials311 (0)0 (0)01");
    expect(screen.getByTestId("lag-pl_quarterly").textContent).toBe("pl_quarterly: FinEdge 2026-06-30 (154 days old), platform 2026-03-31 (245 days old); 1 period behind.");
    const body = () => [...document.querySelectorAll(".ds-cmp-table tbody tr")].map((r) => r.textContent);
    expect(body()).toHaveLength(2);                                          // only the differences (off)
    expect(body()[0]).toContain("Per-share figure adjusted for a later bonus");
    fireEvent.change(screen.getByLabelText("Category"), { target: { value: "same" } });
    expect(body()).toEqual(["pl_annualfinancials[period_end=20260331].sales2026-03-31550%Same—"]);
    fireEvent.change(screen.getByLabelText("Category"), { target: { value: "lagging" } });
    expect(body()[0]).toContain("Lagging");
    CATS = false;
  });
  it("asks for the report PDFs of the company in the box and offers the zip when they are made", async () => {
    STATE = base(); open();
    fireEvent.change(await screen.findByLabelText("Company symbol"), { target: { value: "tcs" } });
    fireEvent.click(screen.getByRole("button", { name: "Download PDFs" }));
    await waitFor(() => expect(sent.at(-1)).toEqual({ path: "/api/admin/data-source/reports", body: { symbol: "TCS", statement: "both" } }));
    expect((await screen.findByTestId("pdf-status")).textContent).toMatch(/^TCS: 3 files made/);
    expect(screen.getByRole("button", { name: "Save the zip" })).toBeTruthy();
  });
  it("shows the PDFs already made for the typed company without asking for new ones, and follows the box, not the last comparison", async () => {
    STATE = base(); CATS = false; open();
    const box = await screen.findByLabelText("Company symbol");
    fireEvent.change(box, { target: { value: "tcs" } });
    fireEvent.click(screen.getByRole("button", { name: "Compare" }));
    await screen.findByText(/1 of 2 figures differ/);
    fireEvent.change(box, { target: { value: "infy" } });
    REPORT = { symbol: "INFY", state: "none", platformKeySet: false };
    const before = sent.length;
    fireEvent.click(screen.getByRole("button", { name: "Latest PDFs" }));
    expect((await screen.findByTestId("pdf-status")).textContent).toMatch(/^INFY: no PDFs yet\..*platform key is not set/);
    expect(sent.length).toBe(before);                                       // nothing queued, no source asked
    fireEvent.click(screen.getByRole("button", { name: "Download PDFs" }));
    await waitFor(() => expect(sent.at(-1)).toEqual({ path: "/api/admin/data-source/reports", body: { symbol: "INFY", statement: "both" } }));
  });

  // Task #899: a dataset's own switch asks first when the dataset is not ready (the owner's browser check, 21 Dec 2026).
  const withAnnouncements = (): DataSourceState => {
    const st = base();
    st.datasets.push(ds("announcements", "Announcements"));
    st.readiness.push({ dataset: "announcements", label: "Announcements", cleanNights: 0, needed: 4, ready: false, lastNight: null, matchRate: null, compared: 0, failed: 0, liveMatchRate: null });
    return st;
  };
  const press = async (group: string, label: string) => {
    const g = await screen.findByRole("group", { name: `${group} mode` });
    fireEvent.click([...g.querySelectorAll("button")].find((b) => b.textContent === label)!);
  };
  it("asks before a not-ready dataset goes to FinLit Data, naming it and its readiness; Cancel changes nothing", async () => {
    STATE = withAnnouncements(); open();
    await press("Announcements", "FinLit Data");
    const dlg = screen.getByRole("alertdialog");
    expect(dlg.textContent).toContain("Announcements is not ready: 0 of 4 clean nights. Switch it to FinLit Data anyway?");
    expect(dlg.getAttribute("aria-modal")).toBe("true");
    expect(document.activeElement).toBe(screen.getByRole("button", { name: "Cancel" }));      // the safe choice has the focus
    fireEvent.click(screen.getByRole("button", { name: "Cancel" }));
    expect(screen.queryByRole("alertdialog")).toBeNull();
    await new Promise((res) => setTimeout(res, 20));
    expect(sent).toHaveLength(0);
    await press("Announcements", "Frozen");                                                    // Frozen asks too; Escape cancels
    expect(screen.getByRole("alertdialog").textContent).toContain("Announcements is not ready: 0 of 4 clean nights. Switch it to Frozen anyway?");
    fireEvent.keyDown(screen.getByRole("alertdialog"), { key: "Escape" });
    expect(screen.queryByRole("alertdialog")).toBeNull();
    await new Promise((res) => setTimeout(res, 20));
    expect(sent).toHaveLength(0);
  });
  it("Switch anyway sends one switch, marked as confirmed", async () => {
    STATE = withAnnouncements(); open();
    await press("Dividends", "FinLit Data");
    expect(screen.getByRole("alertdialog").textContent).toContain("Dividends is not ready: 1 of 4 clean nights. Switch it to FinLit Data anyway?");
    fireEvent.click(screen.getByRole("button", { name: "Switch anyway" }));
    await waitFor(() => expect(sent).toEqual([{ path: "/api/admin/data-source/mode", body: { dataset: "dividends", mode: "platform", confirmNotReady: true } }]));
    expect(screen.queryByRole("alertdialog")).toBeNull();
  });
  it("a ready dataset, or a switch to Shadow or FinEdge, goes through with no question", async () => {
    STATE = withAnnouncements(); open();
    await press("Company profile", "FinLit Data");
    expect(screen.queryByRole("alertdialog")).toBeNull();
    await waitFor(() => expect(sent).toEqual([{ path: "/api/admin/data-source/mode", body: { dataset: "profile", mode: "platform" } }]));
    await press("Announcements", "Shadow");
    expect(screen.queryByRole("alertdialog")).toBeNull();
    await waitFor(() => expect(sent[1]).toEqual({ path: "/api/admin/data-source/mode", body: { dataset: "announcements", mode: "shadow" } }));
    await press("Dividends", "FinEdge");
    expect(screen.queryByRole("alertdialog")).toBeNull();
    await waitFor(() => expect(sent[2]).toEqual({ path: "/api/admin/data-source/mode", body: { dataset: "dividends", mode: "finedge" } }));
  });
});
