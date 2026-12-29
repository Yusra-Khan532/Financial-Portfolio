// @vitest-environment jsdom
// Task #616 rework (the owner's note of 11 Dec 2026, live 5401836): one test or more per point the team found.
// (1) "Today in five figures" said −₹385 and "1 of 114 rose" while section 01 said −₹57,081 −0.40%: the tile now shows section 01's own total and counts.
// (2) 02 "Loading your companies' results dates…" and "Loading the results calendar…" never ended: the calendar no longer waits for the week's filings,
//     every request has a time limit and a failure says so, and the calendar asks again by itself.
// (3) the Alerts tile said "79 new" while section 03 said "0 new": both now count the same triggered alerts (GET /api/notifications?kind=alert).
// (4) Global markets said "open" beside figures of the day before: an open market now says its figure is the last close.
import { cleanup, render, screen } from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
/** Task #748 (18 Dec): the rows name companies from the price universe; here it is given, with no request. */
const uq = () => { const c = new QueryClient({ defaultOptions: { queries: { retry: false } } }); c.setQueryData(["universe"], { rows: [] }); return c; };
import { MemoryRouter } from "react-router";
import { afterEach, describe, expect, it, vi } from "vitest";
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { FiveFigures, moneySub, type TileMoney } from "./Frame";
import { calState, weekOf, WeekBody, type WeekData } from "./Week";
import { AlertsBody } from "./Alerts";
import { placeLine } from "../../../lib/fdGlobal";
import { RETRY_MS, WAIT_MS, againOnError } from "../../../lib/resultsCalendar";
import type { GmRow } from "../GlobalMarkets";

vi.mock("../../../lib/auth", async (orig) => ({ ...(await orig<typeof import("../../../lib/auth")>()),
  useAuth: () => ({ user: { id: "u1", email: "asha@example.com", name: "Asha Rao", role: "investor", plan: "gold", verified: true }, ready: true, seesAll: false }) }));

afterEach(() => { cleanup(); vi.unstubAllGlobals(); });
const read = (f: string) => readFileSync(join(__dirname, "..", "..", "..", f), "utf8");
const M: TileMoney = { today: -57081, todayPct: -0.4, rose: 52, shares: 114, known: 113, loading: false };

function drawTiles(money: TileMoney, alerts = { unread: 0, own: 3, month: 0, ready: true, failed: false }) {
  vi.stubGlobal("fetch", vi.fn(() => new Promise(() => undefined)));    // the other tiles stay on their own loading line
  const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  render(<QueryClientProvider client={qc}><MemoryRouter><FiveFigures money={money} alerts={alerts} follow={[]} shown={() => true} onGo={() => undefined} /></MemoryRouter></QueryClientProvider>);
}

describe("(1) the money tile is section 01's figure", () => {
  it("shows section 01's total for today and how many of the shares rose", () => {
    drawTiles(M);
    const tile = screen.getByText("Your money today").closest("a, button, div")!;
    expect(tile.textContent).toContain("57,081");
    expect(tile.textContent).toContain("0.40%");
    expect(tile.textContent).toContain("52 of your 114 shares are up · 1 without a figure today");
    expect(screen.queryByText("Your shares today")).toBeNull();
  });
  it("says why when there is no figure", () => {
    expect(moneySub({ ...M, shares: 0, today: null })).toBe("Add your investments to see this");
    expect(moneySub({ ...M, shares: 0, today: 120 })).toBe("Your funds and ETFs");
    expect(moneySub({ ...M, known: 0, loading: true })).toBe("Loading prices…");
    expect(moneySub({ ...M, known: 0 })).toBe("No price for your shares yet");
    expect(moneySub({ ...M, rose: 1, shares: 1, known: 1 })).toBe("1 of your 1 share is up");   // task #748: the pack's words ("43 of your 114 shares are up")
  });
  it("is fed from section 01's own rows on the page, not from a second price list", () => {
    const dash = read("pages/Dashboard.tsx"), frame = read("components/dashboard/fd/Frame.tsx");
    expect(dash).toMatch(/today: moneyAll\.classes\.total\.today, todayPct: moneyAll\.classes\.total\.todayPct/);   // task #748 (18 Dec, point 1): section 01\'s figures for all portfolios
    expect(dash).toMatch(/<FiveFigures money=\{tileMoney\}/);
    expect(frame).not.toMatch(/useQuotesFor|useNotices\(/);
  });
});

describe("(2) the results panels never stay on Loading", () => {
  it("asks for the same week as the server without waiting for it: today and the six days after it (task #748 rework, 17 Dec)", () => {
    expect(weekOf("2026-12-17")).toEqual(["2026-12-17", "2026-12-23"]);   // Thursday: never 14 to 20 Dec, days already past
    expect(weekOf("2026-12-15")).toEqual(["2026-12-15", "2026-12-21"]);   // the pack's "15 to 21 Dec" on Tue 15 Dec
    expect(weekOf("2026-12-13")).toEqual(["2026-12-13", "2026-12-19"]);   // Sunday
    expect(weekOf("2026-12-28")).toEqual(["2026-12-28", "2027-01-03"]);   // across the year end
  });
  it("is loading only while an answer is on its way; a failed or stopped request says so", () => {
    expect(calState({ isError: true, isFetching: true }, true)).toBe("failed");
    expect(calState({ isError: false, isFetching: true }, true)).toBe("loading");
    expect(calState({ isError: false, isFetching: false, data: { days: [] } }, true)).toBe("ok");
    expect(calState({ isError: false, isFetching: false }, true)).toBe("failed");
  });
  it("stops each request after 20 s and asks the calendar again by itself every 30 s after a failure", () => {
    expect(WAIT_MS).toBe(20_000);
    expect(RETRY_MS).toBe(30_000);
    const week = read("components/dashboard/fd/Week.tsx"), cal = read("lib/resultsCalendar.ts");
    expect(week).toMatch(/\{ timeoutMs: WAIT_MS \}/);
    expect(week).toMatch(/from = d\?\.from \?\? wf/);                      // the calendar does not wait for the week's filings
    expect(cal).toMatch(/AbortSignal\.timeout\(WAIT_MS\)/);
    expect(cal).toMatch(/refetchInterval: againOnError/);
    expect(againOnError({ state: { status: "error" } })).toBe(RETRY_MS);
    expect(againOnError({ state: { status: "success" } })).toBe(false);
  });
});

describe("(3) the alerts tile and section 03 count the same alerts", () => {
  it("reads only the member's triggered alerts, so other notices cannot push them out or swell the count", () => {
    const lib = read("lib/alerts.ts"), sec = read("components/dashboard/fd/Alerts.tsx");
    expect(lib).toMatch(/\/api\/notifications\?limit=50&kind=alert/);
    expect(sec).toMatch(/const notes = useAlertNotices\(\)/);
    expect(read("pages/Dashboard.tsx")).toMatch(/alerts=\{\{ unread: bell\.unread, own: al\.own, month: alMonth, ready: al\.ready && \(bell\.ready \|\| bell\.failed\), failed: al\.failed \|\| bell\.failed \}\}/);
  });
  it("shows the unread count (the bell's and the Alerts page's, task #660 W7) on the tile and says when it could not be loaded", () => {
    drawTiles(M, { unread: 0, own: 3, month: 4, ready: true, failed: false });
    expect(screen.getByText("Alerts").closest("a, button, div")!.textContent).toContain("0 unread");
    expect(screen.getByText("4 this month · 3 set by you")).toBeTruthy();   // task #748 (pack 01 §1.4): this month's alert groups, and the alerts the member set
    cleanup();
    drawTiles(M, { unread: 0, own: 3, month: 4, ready: true, failed: true });
    expect(screen.getByText("Could not be loaded")).toBeTruthy();
  });
  it("says so in the section when the triggered alerts could not be loaded", () => {
    const d = { list: [], nNew: 0, own: 0, ready: true, failed: true, inds: { state: "none" as const, n: 0, changed: [], total: 0, week: null } };
    render(<QueryClientProvider client={uq()}><MemoryRouter><AlertsBody d={d} h={{ value: new Map(), names: new Map() }} /></MemoryRouter></QueryClientProvider>);
    expect(screen.getByText("Your triggered alerts could not be loaded.")).toBeTruthy();
    expect(screen.queryByText("No alert has triggered yet.")).toBeNull();   // task #748 P3: the list says it failed, never "none"
  });
});

describe("(4) an open market says its figure is the last close", () => {
  const row = (open: boolean): GmRow => ({ key: "sp500", label: "S&P 500", group: "US", unit: "", last: 6800, asOf: "2026-12-10", d1: -0.5, w1: null, m1: null, line: [], why: null,
    place: { city: "New York", open } as GmRow["place"], source: "FRED" });
  it("open: 'open now · figure is the 10 Dec close'; closed: 'closed · close of 10 Dec'", () => {
    expect(placeLine(row(true))).toBe("New York · open now · figure is the 10 Dec close");
    expect(placeLine(row(false))).toBe("New York · closed · close of 10 Dec");
  });
});

describe("(2) section 04 says the same as 02 when the calendar is not ready", () => {
  it("uses the retry wording in both places", () => {
    // task #748 P3: the whole market's calendar is only in 04 (03 lists your companies), which offers Retry; 03 tries again by itself
    expect(read("components/dashboard/fd/Week.tsx")).toContain("Your companies' results dates could not be loaded just now. This tries again by itself every 30 seconds.");
    expect(read("components/dashboard/fd/News.tsx")).toContain("Results could not be loaded just now. <RetryButton />");
    for (const f of ["components/dashboard/fd/News.tsx", "components/dashboard/fd/Week.tsx"]) expect(read(f)).not.toContain("Try again in a moment.");
  });
});

describe("(2) a slow or failed filings answer never hides the results", () => {
  const W: WeekData = { d: undefined, loading: true, failed: false, mine: [{ key: "a", date: "2026-12-14", name: "Sva India Ltd", more: 0 }], mineN: 1, market: [], marketN: 0,
    mineState: "ok", marketState: "ok", n: 3 };
  it("shows the results calendar while the meets and record dates wait, and says why each filings panel is empty", () => {
    render(<QueryClientProvider client={uq()}><MemoryRouter><WeekBody w={W} /></MemoryRouter></QueryClientProvider>);
    expect(screen.getByText("Sva India").getAttribute("title")).toBe("Sva India Ltd");   // task #748 (18 Dec): no Ltd, the full name on hover
    expect(screen.getAllByText("Loading your week…")).toHaveLength(2);
    cleanup();
    render(<QueryClientProvider client={uq()}><MemoryRouter><WeekBody w={{ ...W, loading: false, failed: true }} /></MemoryRouter></QueryClientProvider>);
    expect(screen.getByText("Sva India").getAttribute("title")).toBe("Sva India Ltd");
    cleanup();
    render(<QueryClientProvider client={uq()}><MemoryRouter><WeekBody w={{ ...W, loading: false, failed: true, mineState: "failed" }} /></MemoryRouter></QueryClientProvider>);
    expect(screen.getAllByText("Your week's filings could not be loaded just now. This tries again by itself every 30 seconds.")).toHaveLength(2);
    expect(screen.getByText(/Your companies' results dates could not be loaded just now/)).toBeTruthy();
  });
});
