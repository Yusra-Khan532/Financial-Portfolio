// @vitest-environment jsdom
// Task #616 rework 2 (the signed-in live check of Sat 12 Dec 2026): one test or more per point the check found.
// (a) the first POST after the page loaded answered 403 bad_csrf (week-ahead, money-periods): it went before the session answer carried the token.
// (b) while the fund and ETF lists failed, section 01 said "0 funds" and showed a smaller total, and the money tile copied it.
// (c) 02's meets / record dates stayed on "could not be loaded" with no new request; the results lines said "Loading" for up to 40 s.
// (d) the Alerts tile said "Loading" while 03 said "0 new".
// (e) the summary card's Overall / Mutual funds / Stocks tabs disappeared after a failure.
// (f) on a phone the money table's Today column was cut.
// (g) on Saturday the heatmap and Sectors said "12 Dec" for the prices of the 11 Dec close.
import { cleanup, render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router";
import { afterEach, describe, expect, it, vi } from "vitest";
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { apiSend, sessionReading, setCsrf, SESSION_WAIT_MS, ApiError } from "../../../lib/api";
import { missingLine, missingShort, RELOAD_MS } from "./Money";
import { moneySub, type TileMoney } from "./Frame";
import { AlertsBody, type AlertsData } from "./Alerts";
import { againOnError, retryQuick, RETRY_MS } from "../../../lib/resultsCalendar";
import { priceDay } from "../heatmapLogic";

afterEach(() => { cleanup(); vi.unstubAllGlobals(); vi.useRealTimers(); sessionReading(false); setCsrf(null); });
const read = (f: string) => readFileSync(join(__dirname, "..", "..", "..", f), "utf8");
const ok = () => Promise.resolve(new Response(JSON.stringify({ status: "ok" }), { status: 200, headers: { "Content-Type": "application/json" } }));

describe("(a) a POST waits for the session's token", () => {
  it("holds a POST sent while the session is being read, then sends it with the token", async () => {
    const fetchMock = vi.fn(ok);
    vi.stubGlobal("fetch", fetchMock);
    sessionReading(true);
    const sent = apiSend("POST", "/api/week-ahead", { syms: ["TCS"] });
    await new Promise((r) => setTimeout(r, 20));
    expect(fetchMock).not.toHaveBeenCalled();                   // not before the session has answered
    setCsrf("tok-1");
    sessionReading(false);
    await sent;
    expect(fetchMock).toHaveBeenCalledTimes(1);
    const init = (fetchMock.mock.calls[0] as unknown[])[1] as RequestInit;
    expect((init.headers as Record<string, string>)["X-CSRF-Token"]).toBe("tok-1");
  });
  it("does not wait when no session is being read, or the token is already there", async () => {
    const fetchMock = vi.fn(ok);
    vi.stubGlobal("fetch", fetchMock);
    await apiSend("POST", "/api/x");
    expect(fetchMock).toHaveBeenCalledTimes(1);
    setCsrf("tok-2");
    sessionReading(true);
    await apiSend("POST", "/api/x");
    expect(fetchMock).toHaveBeenCalledTimes(2);
  });
  it("waits no longer than SESSION_WAIT_MS when the session never answers", async () => {
    vi.useFakeTimers();
    const fetchMock = vi.fn(ok);
    vi.stubGlobal("fetch", fetchMock);
    sessionReading(true);
    const sent = apiSend("POST", "/api/x");
    await vi.advanceTimersByTimeAsync(SESSION_WAIT_MS - 1);
    expect(fetchMock).not.toHaveBeenCalled();
    await vi.advanceTimersByTimeAsync(2);
    await sent;
    expect(fetchMock).toHaveBeenCalledTimes(1);
  });
  it("the session reader opens the wait while /api/auth/me is pending and closes it when it settles", () => {
    const auth = read("lib/auth.tsx");
    expect(auth).toMatch(/if \(!DEMO && q\.isPending\) sessionReading\(true\)/);
    expect(auth).toMatch(/setCsrf\(m\.csrf\); sessionReading\(false\)/);
    expect(auth).toMatch(/if \(!q\.isPending\) sessionReading\(false\)/);
  });
});

describe("(b) a fund or ETF list that failed is said, and the total waits for it", () => {
  const none = { eq: false, mf: false, etf: false }, mf = { ...none, mf: true }, both = { ...none, mf: true, etf: true };
  it("says which list could not be loaded, for section 01 and the tile", () => {
    expect(missingLine(none)).toBeNull();
    expect(missingShort(none)).toBeNull();
    expect(missingLine(mf)).toBe("Your mutual funds could not be loaded just now, so the total waits for it. This tries again by itself every 30 seconds.");
    expect(missingLine(both)).toBe("Your mutual funds and ETFs could not be loaded just now, so the total waits for them. This tries again by itself every 30 seconds.");
    expect(missingShort({ ...none, etf: true })).toBe("Your ETFs could not be loaded");
    expect(RELOAD_MS).toBe(30_000);
  });
  it("the money tile gives the reason instead of a smaller figure", () => {
    const m: TileMoney = { today: null, todayPct: null, rose: 52, shares: 114, known: 113, loading: false, missing: "Your mutual funds could not be loaded" };
    expect(moneySub(m)).toBe("Your mutual funds could not be loaded");
    expect(moneySub({ ...m, missing: null, today: -57081, todayPct: -0.4 })).toContain("52 of your 114 shares are up");
  });
  it("section 01 blanks the total and the shares, says 'Could not be loaded' on the row, and asks again by itself", () => {
    const money = read("components/dashboard/fd/Money.tsx"), dash = read("pages/Dashboard.tsx");
    expect(money).toMatch(/mf: fundsOn && mf\.isError && !mf\.data, etf: fundsOn && etf\.isError && !etf\.data/);
    expect(money).toMatch(/total: \{ \.\.\.classes\.total, value: null, today: null, todayPct: null, week: null, month: null, y1: null \}/);
    expect(money).toMatch(/share: null/);
    expect(money).toMatch(/setInterval\(\(\) => \{ if \(failed\.mf\) void refetchMf\(\); if \(failed\.etf\) void refetchEtf\(\); \}, RELOAD_MS\)/);
    expect(money).toMatch(/d\.failed\[k\] \? "Could not be loaded"/);
    expect(money).toMatch(/\{d\.missing && <p className="fd-wnone" role="status">\{d\.missing\}<\/p>\}/);
    expect(money).toMatch(/if \(d\.failed\.mf\) return .*Your mutual funds could not be loaded just now/);
    expect(money).toMatch(/if \(d\.failed\.etf\) return .*Your ETFs could not be loaded just now/);
    expect(dash).toMatch(/missing: missingShort\(moneyAll\.failed\)/);   // all portfolios (task #748, 18 Dec)
  });
});

describe("(c) the week's filings ask again by themselves, and the results lines do not wait 40 s", () => {
  const err = (s: number) => new ApiError(s, { detail: "x" } as never);
  it("retries a gateway error once at once, never a busy answer or a refusal", () => {
    expect(retryQuick(0, err(502))).toBe(true);
    expect(retryQuick(1, err(502))).toBe(false);
    expect(retryQuick(0, err(503))).toBe(false);                 // the server said busy: asked again in RETRY_MS, not at once
    expect(retryQuick(0, err(429))).toBe(false);
    expect(retryQuick(0, err(403))).toBe(false);
    expect(retryQuick(0, new Error("timeout") as never)).toBe(false);
  });
  it("asks again every RETRY_MS while the answer is an error, and not otherwise", () => {
    expect(againOnError({ state: { status: "error" } } as never)).toBe(RETRY_MS);
    expect(againOnError({ state: { status: "success" } } as never)).toBe(false);
    expect(againOnError({ state: { status: "pending" } } as never)).toBe(false);
  });
  it("the week-ahead request uses the same rule as the calendar", () => {
    const week = read("components/dashboard/fd/Week.tsx"), cal = read("lib/resultsCalendar.ts");
    expect(week).toMatch(/retry: retryQuick, refetchInterval: againOnError/);
    expect(cal).toMatch(/retry: retryQuick,/);
    expect(cal).toMatch(/refetchInterval: againOnError/);
    expect(week).toContain("Your week's filings could not be loaded just now. This tries again by itself every 30 seconds.");
  });
});

describe("(d) section 02 follows the same state as the Alerts tile (task #748 P3: the summary bar)", () => {
  const base: AlertsData = { list: [], nNew: 0, own: 0, ready: true, failed: false, inds: { state: "none", n: 0, changed: [], total: 0, week: null } as never };
  const draw = (d: AlertsData) => render(<MemoryRouter><AlertsBody d={d} h={{ value: new Map(), names: new Map() }} /></MemoryRouter>);
  const cells = () => [...document.querySelectorAll(".fd-asum .fd-sumc")].map((c) => c.textContent);
  it("says Loading, never 0, before the alerts arrive", () => {
    draw({ ...base, ready: false });
    expect(cells()).toEqual(["Results−Loading…", "Industry moves−Loading…", "Set by you−Loading…", "Newest−Loading…"]);
    expect(screen.getByText("Loading your alerts…")).toBeTruthy();
    expect(screen.queryByText(/No alert has triggered yet/)).toBeNull();
    expect(screen.getByRole("button", { name: "All" })).toBeTruthy();   // no count before they arrive
  });
  it("says Could not be loaded when they failed, and the counts once they arrived", () => {
    draw({ ...base, failed: true });
    expect(cells()[0]).toBe("Results−Could not be loaded");
    cleanup();
    draw(base);
    expect(cells()[0]).toBe("Results0None this time");
    expect(screen.getByRole("button", { name: "All · 0" })).toBeTruthy();
  });
});

describe("(e) the summary card keeps its tabs after a failure", () => {
  it("keeps the last answer's tabs, read before any early return", () => {
    const card = read("swot/AiSummaryCard.tsx");
    expect(card).toMatch(/const tabs = s\?\.tabs \?\? lastTabs\.current \?\? \[start\]/);
    const ref = card.indexOf("const lastTabs = useRef"), early = card.indexOf("if (!allowed) return null");
    expect(ref).toBeGreaterThan(0);
    expect(ref).toBeLessThan(early);                            // a hook after an early return would break the rules of hooks
  });
});

describe("(f) the phone money table fits", () => {
  it("narrows the cell padding at phone width so Today is not cut", () => {
    const css = read("components/dashboard/fd/fd.css");
    expect(css).toMatch(/\.fd \.fd-mt th, \.fd \.fd-mt td \{ padding-left: 6px; padding-right: 6px; \}/);
    expect(css).toMatch(/\.fd \.fd-mt :is\(th, td\):first-child \{ padding-left: 0; \}/);
  });
});

describe("(g) the heatmap, Sectors and Market say the prices' trading day", () => {
  it("on Saturday 12 Dec the 11 Dec prices read '11 Dec close'", () => {
    expect(priceDay("2026-12-11", new Date("2026-12-12T05:30:00Z"))).toBe("11 Dec close");
  });
  it("takes the day from the index feed, not from the screener list's score date", () => {
    const dash = read("pages/Dashboard.tsx");
    expect(dash).toMatch(/const priceOn = asOf \? asOf\.slice\(0, 10\) : null/);
    expect(dash).toMatch(/<HeatBody [^>]*asOf=\{priceOn\}/);
    expect(dash).toMatch(/<SectorsBody rows=\{rows\} asOf=\{priceOn\}/);
    expect(dash).toMatch(/marketNote\(rows, priceOn, /);
  });
});
