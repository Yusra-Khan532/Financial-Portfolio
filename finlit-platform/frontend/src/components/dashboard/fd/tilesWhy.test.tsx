// @vitest-environment jsdom
// 23 Dec 2026 (seen on the live dashboard before the open): "Today in five figures" said things it did not know. A refused results answer read "No results from
// your stocks today" and was never asked for again, "No results or IPO today" showed before the results were in, refused prices read "No price for your
// shares yet", and shares without a quantity left the amount at "–" with no reason.
import { act, cleanup, fireEvent, render, screen, within } from "@testing-library/react";
import { QueryClient, QueryClientProvider, focusManager } from "@tanstack/react-query";
import { MemoryRouter } from "react-router";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { FiveFigures, RESULTS_AGAIN_MS, moneySub, type TileMoney } from "./Frame";

const M: TileMoney = { today: 1200, todayPct: 0.1, rose: 3, shares: 4, known: 4, loading: false, total: 5000 };
const ok = (body: unknown) => new Response(JSON.stringify(body), { status: 200 });
const no = (status: number, wait?: number) => new Response("{}", { status, headers: wait ? { "Retry-After": String(wait) } : {} });
let feed: () => Response | Promise<Response>, asked = 0;
const show = () => render(<QueryClientProvider client={new QueryClient()}><MemoryRouter><FiveFigures money={M} alerts={{ unread: 0, own: 0, month: 0, ready: true }} follow={["TCS"]} shown={() => true} onGo={() => undefined} /></MemoryRouter></QueryClientProvider>);
const tile = () => screen.getByText("Results and IPO").closest(".fd-bt") as HTMLElement;
const pass = (ms: number) => act(async () => { await vi.advanceTimersByTimeAsync(ms); });

beforeEach(() => {
  vi.useFakeTimers(); asked = 0;
  vi.stubGlobal("fetch", vi.fn(async (u: RequestInfo | URL) => {
    const s = String(u);
    if (/\/api\/feed\?kind=result.*symbol=TCS/.test(s)) { asked++; return feed(); }
    return s.includes("/api/feed") ? ok({ items: [] }) : s.includes("/api/ipos") ? ok({ ipos: [] }) : no(404);
  }));
});
afterEach(() => { cleanup(); focusManager.setFocused(undefined); vi.useRealTimers(); vi.unstubAllGlobals(); });

describe("the Results and IPO tile", () => {
  it("a refusal is never read as no results: it says so, and Retry asks again", async () => {
    feed = () => no(503); show(); await pass(1500);
    expect(asked).toBe(2);   // the first try and its one repeat
    expect(tile().textContent).toContain("Results could not be loaded just now.");
    expect(tile().textContent).not.toMatch(/No results/);
    expect(tile().querySelector(".ls-note .ls-retry")).toBeTruthy();   // .ls-note lifts it over the tile's own go-to-section button (dash660z.css), so it can be pressed
    feed = () => ok({ items: [] });
    await act(async () => { fireEvent.click(within(tile()).getByRole("button", { name: "Retry" })); await vi.advanceTimersByTimeAsync(50); });
    expect(tile().textContent).toContain("No results from your stocks today");
    expect(tile().textContent).toContain("No results or IPO today");
  });
  it("asks again by itself, and never sooner than the server said", async () => {
    feed = () => no(503); show(); await pass(1500);
    feed = () => ok({ items: [] }); await pass(RESULTS_AGAIN_MS - 1000); expect(asked).toBe(2);
    await pass(1500); expect(asked).toBe(3); expect(tile().textContent).toContain("No results from your stocks today");
    cleanup(); asked = 0;
    feed = () => no(429, 90); show(); await pass(1500); const first = asked;
    await pass(85_000); expect(asked).toBe(first);
    await pass(5_000); expect(asked).toBeGreaterThan(first);
  });
  it("does not say there are none while the answer is on its way, nor while a background tab holds back the second try", async () => {
    feed = () => new Promise<Response>(() => undefined); show(); await pass(500);
    expect(tile().textContent).toContain("Loading results…");
    expect(tile().textContent).not.toMatch(/No results/);
    cleanup(); focusManager.setFocused(false);
    feed = () => no(503); show(); await pass(5000);
    expect(tile().textContent).toContain("Loading results…");
    expect(tile().textContent).not.toMatch(/No results/);
  });
});

describe("the line under Your money today", () => {
  it("refused prices are not a missing price", () => {
    expect(moneySub({ ...M, today: null, total: null, known: 0, failed: true })).toBe("Prices could not be loaded just now");
    expect(moneySub({ ...M, today: null, total: null, known: 0 })).toBe("No price for your shares yet");
    expect(moneySub({ ...M, today: null, total: null, known: 0, loading: true, failed: true })).toBe("Loading prices…");
  });
  it("shares with no quantity: says why there is no amount", () => {
    expect(moneySub({ ...M, today: null, total: null })).toBe("3 of your 4 shares are up · add how many you hold to see the amount");
    expect(moneySub(M)).toBe("3 of your 4 shares are up · total ₹5,000");
  });
});
