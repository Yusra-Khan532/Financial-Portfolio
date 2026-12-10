// @vitest-environment jsdom
// Global Desk Part 8 (docs/WORLD.md, task #582): Console > World calendar. The counts and the job's last run, one event added (POST) with the
// server's problems shown when a check fails, a row edited (PUT, the form filled from the row in IST) and removed or cancelled (DELETE), and the
// yearly list checked first (dry run) and saved only once the check passes.
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { cleanup, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { WorldCalendarAdmin, draftOf } from "./WorldCalendarAdmin";
import type { CalEvent } from "../../lib/worldCalendar";

const EV = { id: 7, key: "us-fomc:2026-12-09", country: "US", countryName: "United States", code: "us-fomc", title: "FOMC rate decision", at: "2026-12-09T19:00:00+00:00",
  day: "2026-12-10", ist: "Thu 10 Dec, 00:30 IST", time: "00:30", allDay: false, timeNote: null, importance: 3, importanceLabel: "High for India", category: "policy",
  categoryLabel: "Central banks", driver: "us-fed", driverName: "US Federal Reserve", driverHref: "/world/drivers/us-fed", eventType: "cb-rate-decision",
  angle: "Fed decisions move the dollar.", angleWhy: null, actual: null, actualWhy: "Not released yet", prior: "3.75%", priorWhy: null,
  forecast: { value: "3.50%", kind: "consensus", label: "Consensus", source: "Nasdaq", asOf: "2026-12-08", url: null }, forecastWhy: null, surprise: null,
  valuesSource: "Nasdaq", valuesAt: "2026-12-08T02:00:00+00:00", source: { id: "fomc-calendar", name: "Federal Reserve", url: "https://www.federalreserve.gov/", credit: null },
  status: "scheduled", edited: false, note: null } as CalEvent;
const PEER = { ...EV, id: 8, key: "editor:peer-results-ir:2026-12-18:accenture-quarterly-results", title: "Accenture quarterly results", allDay: true, edited: true,
  source: { id: "peer-results-ir", name: "Company's investor-relations page", url: null, credit: null } } as CalEvent;
const VIEW = { from: "2026-12-06", to: "2026-12-20", events: [EV, PEER], counts: { total: 120, edited: 4, ahead: 90, last: null }, ran: "2026-12-07T01:00:00+00:00",
  problems: ["Nasdaq 2026-12-07: no answer within 15 s"],
  catalogue: { codes: ["in-rbi-policy", "us-fomc"], official: ["us-fomc", "in-rbi-policy"], categories: { policy: "Central banks", earnings: "Results", other: "Other" },
    drivers: { "us-fed": "US Federal Reserve", "it-peers": "Global IT peers" }, countries: { IN: "India", US: "United States" }, zones: ["Asia/Kolkata", "America/New_York"],
    sources: [{ id: "rbi-mpc-schedule", name: "RBI Monetary Policy Committee schedule" }, { id: "peer-results-ir", name: "Peer results" }],
    forecastSources: [{ id: "rbi-spf", name: "RBI Survey of Professional Forecasters" }], peers: [], csvHeader: "date,time,tz,country,title,code,importance,category,driver,source_id,source_url,note,india_angle" } };

const calls = vi.hoisted(() => ({ sent: [] as [string, string, unknown][], reject: false, dryOk: true }));
vi.mock("../../lib/api", async (orig) => {
  const real = await orig<typeof import("../../lib/api")>();
  return { ...real, apiGet: async () => VIEW,
    apiSend: async (method: string, url: string, body?: unknown) => {
      calls.sent.push([method, url, body]);
      if (url.endsWith("/import")) {
        const dry = (body as { dry_run: boolean }).dry_run;
        return calls.dryOk ? { ok: true, saved: dry ? 0 : 2, rows: 2, problems: [] } : { ok: false, saved: 0, rows: 2, problems: ["row 2: date '2027-13-40' is not a real day"] };
      }
      if (calls.reject) throw new real.ApiError(422, { status: "calendar_problems", detail: "x", problems: ["title reads like advice (buy); describe, never advise"] } as never);
      return method === "DELETE" ? { ok: true, outcome: url.endsWith("/8") ? "deleted" : "cancelled" } : { event: EV };
    } };
});
afterEach(() => { cleanup(); calls.sent.length = 0; calls.reject = false; calls.dryOk = true; });
const show = () => render(<QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}><WorldCalendarAdmin /></QueryClientProvider>);

describe("Console > World calendar (Part 8)", () => {
  it("shows the counts, the job's problems and the rows", async () => {
    show();
    expect(await screen.findByText(/120 rows stored, 90 ahead, 4 entered or changed by an editor/)).toBeTruthy();
    expect(screen.getByText("Nasdaq 2026-12-07: no answer within 15 s")).toBeTruthy();
    const t = screen.getByRole("table");
    expect(within(t).getByText("FOMC rate decision")).toBeTruthy();
    expect(within(t).getByText(/Editor's row/)).toBeTruthy();
    expect(within(t).getByRole("button", { name: "Remove" })).toBeTruthy();     // an editor's row goes
    expect(within(t).getByRole("button", { name: "Cancel" })).toBeTruthy();     // a fetched row is kept as cancelled
  });

  it("adds one event, and shows the server's reasons when a check fails", async () => {
    show();
    await screen.findByRole("heading", { name: "Add one event" });
    fireEvent.change(screen.getByLabelText("Title"), { target: { value: "RBI repo rate decision (MPC)" } });
    fireEvent.change(screen.getByLabelText("Date"), { target: { value: "2027-02-05" } });
    fireEvent.change(screen.getByLabelText("Time (local, optional)"), { target: { value: "10:00" } });
    calls.reject = true;
    fireEvent.click(screen.getByRole("button", { name: "Add the event" }));
    expect(await screen.findByText(/title reads like advice \(buy\); describe, never advise/)).toBeTruthy();
    calls.reject = false;
    fireEvent.click(screen.getByRole("button", { name: "Add the event" }));
    await waitFor(() => expect(calls.sent.filter(([m]) => m === "POST").length).toBe(2));
    const [, url, body] = calls.sent[1];
    expect(url).toBe("/api/world/admin/calendar");
    expect(body).toMatchObject({ title: "RBI repo rate decision (MPC)", date: "2027-02-05", time: "10:00", tz: "Asia/Kolkata", country: "IN", source_id: "rbi-mpc-schedule" });
  });

  it("edits a row from its IST time, and cancels a fetched row", async () => {
    show();
    const t = await screen.findByRole("table");
    fireEvent.click(within(t).getAllByRole("button", { name: "Edit" })[0]);
    expect(await screen.findByRole("heading", { name: "Change this row" })).toBeTruthy();
    expect((screen.getByLabelText("Date") as HTMLInputElement).value).toBe("2026-12-10");
    expect((screen.getByLabelText("Time (local, optional)") as HTMLInputElement).value).toBe("00:30");
    fireEvent.click(screen.getByRole("button", { name: "Save the change" }));
    await waitFor(() => expect(calls.sent[0]).toEqual(["PUT", "/api/world/admin/calendar/7", expect.objectContaining({ title: "FOMC rate decision", code: "us-fomc", consensus: "3.50%" })]));
    vi.spyOn(window, "confirm").mockReturnValue(true);
    fireEvent.click(within(screen.getByRole("table")).getByRole("button", { name: "Cancel" }));
    await waitFor(() => expect(calls.sent.some(([m, u]) => m === "DELETE" && u === "/api/world/admin/calendar/7")).toBe(true));
  });

  it("checks the yearly list before it can be saved, and saves only a sound list", async () => {
    show();
    await screen.findByRole("heading", { name: "The yearly list (CSV)" });
    const save = screen.getByRole("button", { name: "Save every row" }) as HTMLButtonElement;
    fireEvent.change(screen.getByLabelText("Rows"), { target: { value: "date,time,tz,country,title,code,importance,category,driver,source_id\n2027-13-40,,UTC,US,Bad,,2,other,,peer-results-ir" } });
    calls.dryOk = false;
    fireEvent.click(screen.getByRole("button", { name: "Check the list" }));
    expect(await screen.findByText("row 2: date '2027-13-40' is not a real day")).toBeTruthy();
    expect(save.disabled).toBe(true);
    calls.dryOk = true;
    fireEvent.click(screen.getByRole("button", { name: "Check the list" }));
    expect(await screen.findByText(/2 rows checked; nothing wrong found/)).toBeTruthy();
    expect(save.disabled).toBe(false);
    fireEvent.click(save);
    await waitFor(() => expect(calls.sent.some(([, u, b]) => u.endsWith("/import") && (b as { dry_run: boolean }).dry_run === false)).toBe(true));
  });

  it("turns a stored row into the form's draft in IST", () => {
    expect(draftOf(EV)).toMatchObject({ date: "2026-12-10", time: "00:30", tz: "Asia/Kolkata", code: "us-fomc", consensus: "3.50%", prior: "3.75%" });
    expect(draftOf(PEER).time).toBe("");
  });
});
