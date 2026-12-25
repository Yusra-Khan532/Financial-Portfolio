// @vitest-environment jsdom
// Task #922: fund, ETF, IPO, Learn, company-list, investor and Discover pages keep the server's own text while /api is slow, busy (429) or failing, so no two
// of them look the same to a search engine; a real "not found" stays one, and a page opened inside the app keeps its own message. Names are made up.
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { act, cleanup, fireEvent, render, screen } from "@testing-library/react";
import type { ReactElement } from "react";
import { MemoryRouter, Route, Routes } from "react-router";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
vi.mock("../lib/auth", async (orig) => ({ ...(await orig<typeof import("../lib/auth")>()), useAuth: () => ({ showcase: [], user: null }), useAuthMaybe: () => null }));
vi.mock("../lib/ui", async (orig) => ({ ...(await orig<typeof import("../lib/ui")>()), useUI: () => ({ has: () => false, plan: "free", theme: "light", toast: () => undefined, upgrade: () => undefined }) }));
import { FundReportPage } from "../mf/report/FundReport";
import { EtfDetailPage } from "../etf/Detail";
import { IpoReportPage } from "../pages/IpoReport";
import { LearnDocPage } from "../learn/LearnDoc";
import { CompaniesPage } from "../pages/Companies";
import { SuperinvestorPage } from "../pages/Superinvestors";
import { DiscoveryPage } from "../pages/Discovery";
import { forgetServerPage, keepServerPage, serverPage } from "../lib/serverPage";
import { KEPT_TRIES, keptDelay, quickDelay, quickRetry } from "../lib/retryRules";

const PAGES: { path: string; route: string; el: ReactElement; data: string; inApp: RegExp }[] = [
  { path: "/funds/152645", route: "/funds/:id", el: <FundReportPage />, data: "/api/mf/152645", inApp: /This scheme is unavailable right now/ },
  { path: "/etfs/MADEUP", route: "/etfs/:symbol", el: <EtfDetailPage />, data: "/api/etf/MADEUP", inApp: /This ETF is unavailable right now/ },
  { path: "/ipo/77", route: "/ipo/:id", el: <IpoReportPage />, data: "/api/ipos/record/77", inApp: /This IPO could not be loaded just now/ },
  { path: "/learn/sectors/madeup", route: "/learn/sectors/*", el: <LearnDocPage />, data: "/api/learn/doc", inApp: /This doc could not be loaded/ },
  { path: "/companies/m", route: "/companies/:letter", el: <CompaniesPage />, data: "/api/stocks/search-index", inApp: /The company list is unavailable right now/ },
  { path: "/superinvestors/madeup-person", route: "/superinvestors/:key", el: <SuperinvestorPage />, data: "/api/superinvestors", inApp: /madeup person/ },
  { path: "/discover/themes/madeup", route: "/discover/*", el: <DiscoveryPage />, data: "/api/discovery/board", inApp: /Discover could not be loaded just now/ },
];
let answer: () => Response | Promise<Response>, asked: number[];
const reply = (status: number, headers: Record<string, string> = {}) => new Response(JSON.stringify({ detail: "x" }), { status, headers: { "Content-Type": "application/json", ...headers } });

function serverSent(path: string, canonical = path) {
  window.history.replaceState({}, "", path);
  document.title = `Server title ${path} | FinLit`;
  document.head.innerHTML += `<link rel="canonical" href="https://finlitventures.com${canonical}">`;
  document.body.innerHTML = `<div id="root"><main data-seo="1"><h1>Server heading ${path}</h1><p>SERVER-FACT ${path}</p></main></div>`;
  keepServerPage();
  document.body.innerHTML = "";
}
const open = (p: (typeof PAGES)[number]) => render(
  <QueryClientProvider client={new QueryClient()}><MemoryRouter initialEntries={[p.path]}><Routes><Route path={p.route} element={p.el} /></Routes></MemoryRouter></QueryClientProvider>);
const settle = async (ms: number) => { await act(async () => { await vi.advanceTimersByTimeAsync(ms); }); };

beforeEach(() => {
  vi.useFakeTimers(); asked = []; document.head.innerHTML = "";
  vi.stubGlobal("fetch", vi.fn(async (url: string) => {
    const at = PAGES.find((p) => window.location.pathname === p.path);
    if (at && String(url).split("?")[0] === at.data) { asked.push(Date.now()); return answer(); }
    return reply(404);
  }));
});
afterEach(() => { cleanup(); forgetServerPage(); vi.useRealTimers(); vi.unstubAllGlobals(); });

describe.each(PAGES)("$path", (p) => {
  it.each([["busy (429)", () => reply(429, { "Retry-After": "40" })], ["failing (500)", () => reply(500)], ["unreachable", () => { throw new TypeError("Failed to fetch"); }]] as [string, () => Response][])(
    "%s: the server's text and h1 stay, with a status line, Try again and the server's title", async (_n, how) => {
      answer = how; serverSent(p.path); open(p); await settle(50);
      expect(screen.getByText(`SERVER-FACT ${p.path}`)).toBeTruthy();
      expect(document.querySelectorAll("h1")).toHaveLength(1);
      expect(document.querySelector("[data-server-copy] main")).toBeNull();   // the layout has the page's one <main>
      expect(screen.getByRole("heading", { level: 1 }).textContent).toBe(`Server heading ${p.path}`);
      expect(screen.getByRole("status").textContent).toMatch(/^The live page could not load just now\. Below is what we hold on /);
      expect(screen.getByRole("button", { name: "Try again" })).toBeTruthy();
      if (!p.path.startsWith("/discover")) expect(document.title).toBe(`Server title ${p.path} · FinLit`);
      // and it never gives way to a loading or failure view while the page asks again
      for (let i = 0; i < 30; i++) { await settle(4000); expect(screen.getByText(`SERVER-FACT ${p.path}`)).toBeTruthy(); }
    });
  it("a 429 is not asked again before Retry-After, by itself", async () => {
    answer = () => reply(429, { "Retry-After": "40" }); serverSent(p.path); open(p);
    await settle(39_000); expect(asked).toHaveLength(1);
    await settle(3000); expect(asked).toHaveLength(2);
    expect(asked[1] - asked[0]).toBeGreaterThanOrEqual(40_000);
  });
  it("Try again asks at once", async () => {
    answer = () => reply(429, { "Retry-After": "40" }); serverSent(p.path); open(p); await settle(50);
    fireEvent.click(screen.getByRole("button", { name: "Try again" })); await settle(50);
    expect(asked).toHaveLength(2);
  });
  it("a slow answer: nothing flashes for 4 s, then the server's text", async () => {
    answer = () => new Promise<Response>(() => undefined); serverSent(p.path); open(p);
    await settle(3500); expect(screen.queryByText(`SERVER-FACT ${p.path}`)).toBeNull();
    await settle(1000); expect(screen.getByText(`SERVER-FACT ${p.path}`)).toBeTruthy();
    expect(screen.getByRole("status").textContent).toMatch(/still loading/);
  });
  it("not found stays not found, with no server text", async () => {
    answer = () => reply(404); serverSent(p.path); open(p); await settle(8000);
    expect(screen.queryByText(`SERVER-FACT ${p.path}`)).toBeNull();
  });
  it("opened inside the app (no server text for it): the page's own message, never another page's text", async () => {
    answer = () => reply(429, { "Retry-After": "40" });
    serverSent("/funds/1"); window.history.replaceState({}, "", p.path); open(p); await settle(8000);
    expect(screen.queryByText(/SERVER-FACT/)).toBeNull();
    expect(screen.getAllByText(p.inApp).length).toBeGreaterThan(0);
  });
});

describe("an IPO we do not have", () => {
  const ipo = PAGES[2];
  it("says so on a 404 only", async () => {
    answer = () => reply(404); window.history.replaceState({}, "", ipo.path); open(ipo); await settle(3000);
    expect(screen.getByText("This IPO is not in our records.")).toBeTruthy();
  });
  it("a refusal says it could not be loaded", async () => {
    answer = () => reply(429); window.history.replaceState({}, "", ipo.path); open(ipo); await settle(3000);
    expect(screen.queryByText("This IPO is not in our records.")).toBeNull();
    expect(screen.getByText("This IPO could not be loaded just now.")).toBeTruthy();
  });
});

describe("the data arrives", () => {
  it("the normal page replaces the server's text", async () => {
    const p = PAGES[4];
    answer = () => reply(429, { "Retry-After": "5" }); serverSent(p.path); open(p); await settle(50);
    answer = () => new Response(JSON.stringify({ fields: [], rows: [["MADEUP", "Madeup Works Ltd", null, 0]] }), { status: 200 });
    await settle(6000);
    expect(screen.queryByText(/SERVER-FACT/)).toBeNull();
    expect(screen.getByRole("heading", { level: 1 }).textContent).toBe("Companies starting with M");
    expect(document.title).toBe("Indian companies starting with M · FinLit");
  });
});

describe("whose text it is", () => {
  it("text whose canonical address is another page's is never kept (the service worker's offline copy of the last page)", () => {
    serverSent("/funds/1", "/funds/2");
    expect(serverPage("/funds/1")).toBeNull(); expect(serverPage("/funds/2")).toBeNull();
  });
  it("case and an ending slash do not matter; no canonical, no text", () => {
    serverSent("/etfs/madeup/", "/etfs/MADEUP"); expect(serverPage("/etfs/madeup")).not.toBeNull();
    document.head.innerHTML = ""; document.body.innerHTML = '<div id="root"><main data-seo="1"><h1>x</h1></main></div>'; keepServerPage();
    expect(serverPage("/etfs/madeup")).toBeNull();
  });
});

describe("lib/retryRules", () => {
  it("quick repeats: never a 404, a 429 or a long wait; the server's own seconds otherwise", () => {
    const r = quickRetry(1);
    expect([r(0, { status: 500 }), r(1, { status: 500 }), r(0, { status: 404 }), r(0, { status: 429 }), r(0, { status: 503, body: { retryAfter: 60 } }), r(0, new TypeError("x"))]).toEqual([true, false, false, false, false, true]);
    expect(quickDelay(1, { status: 500 })).toBe(2000);
    const w = quickDelay(0, { status: 503, body: { retryAfter: 5 } }); expect(w >= 5000 && w < 6000, String(w)).toBe(true);   // and up to a second by chance
  });
  it("slow repeats: as told, else 15 s doubling to a minute, and an end", () => {
    expect([keptDelay(0, { status: 429, body: { retryAfter: 120 } }), keptDelay(0, { status: 500 }), keptDelay(5, { status: 500 }), keptDelay(KEPT_TRIES, { status: 500 }), keptDelay(0, { status: 403 })]).toEqual([120_000, 15_000, 60_000, null, null]);
  });
});
