// @vitest-environment jsdom
// Task #758 (soft 404s): when the live report of a company cannot load, the stock page keeps the server's own text for it (the copy the server
// put in #root for search engines) instead of an empty "unavailable" page, and the tab title names the company, not its bare code.
// Every company and figure here is made up.
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { act, cleanup, render, screen } from "@testing-library/react";
import { MemoryRouter, Route, Routes } from "react-router";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

vi.mock("../lib/auth", () => ({ useAuth: () => ({ showcase: [], user: null }) }));
import { StockPage } from "./StockPage";
import { forgetServerPage, keepServerPage, serverPage } from "../lib/serverPage";

const json = (status: number, body: unknown) => new Response(JSON.stringify(body), { status, headers: { "Content-Type": "application/json" } });
let summary: () => Response | Promise<Response>;

function serverSent(path: string) {
  window.history.replaceState({}, "", path);
  document.head.innerHTML = `<link rel="canonical" href="https://finlitventures.com${path}">`;   // the server names the page its text is for
  document.title = "Madeup Works Share Price, Financials & Results | FinLit";
  document.body.innerHTML = '<div id="root"><main data-seo="1"><h1>Madeup Works Ltd (500002) share analysis</h1><p>SERVER-FACT-LINE market cap 1,234 crore.</p></main></div>';
  keepServerPage();
  document.body.innerHTML = "";
}

beforeEach(() => {
  vi.useFakeTimers();
  vi.stubGlobal("fetch", vi.fn(async (url: string) => {
    if (String(url).includes("search-index")) return json(200, { fields: [], rows: [["500002", "Madeup Works Ltd", null, 0]] });
    if (/\/api\/stocks\/500002(\?|$)/.test(String(url))) return summary();
    return json(404, {});
  }));
  serverSent("/stocks/500002");
});
afterEach(() => { cleanup(); forgetServerPage(); vi.useRealTimers(); vi.unstubAllGlobals(); });

const open = () => render(
  <QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retryDelay: 10 } } })}>
    <MemoryRouter initialEntries={["/stocks/500002"]}><Routes><Route path="/stocks/:symbol" element={<StockPage />} /></Routes></MemoryRouter>
  </QueryClientProvider>);
const settle = async (ms: number) => { await act(async () => { await vi.advanceTimersByTimeAsync(ms); }); };

describe("the server's text when the live report cannot load", () => {
  it("a call that fails (a time-out in Google's renderer) shows the server's facts and Try again, never the empty 'unavailable' page", async () => {
    summary = () => { throw new TypeError("Failed to fetch"); };
    open(); await settle(60_000);
    expect(screen.getByText(/SERVER-FACT-LINE/)).toBeTruthy();
    expect(screen.getByRole("heading", { name: "Madeup Works Ltd (500002) share analysis" })).toBeTruthy();
    expect(screen.getByText(/The live report could not load just now/)).toBeTruthy();
    expect(screen.getByRole("button", { name: "Try again" })).toBeTruthy();
    expect(screen.queryByText("This report is unavailable right now")).toBeNull();
    expect(document.title).toBe("Madeup Works Share Price, Financials & Results · FinLit");   // the server's title, not "500002 research"
  });
  it("while an unstored report is built, the facts sit under the waiting card at once", async () => {
    summary = () => json(202, { status: "queued", done: 2, total: 16, company: { name: "Madeup Works Ltd" } });
    open(); await settle(10);
    expect(screen.getByText("Preparing this report")).toBeTruthy();
    expect(screen.getByText(/SERVER-FACT-LINE/)).toBeTruthy();
  });
  it("the facts come right after the card, with no empty placeholder box before them (Search Console's live test, 22 Dec 2026)", async () => {
    summary = () => json(429, { status: "busy" });
    open(); await settle(10);
    const card = screen.getByText("Many reports are being prepared right now").closest(".prep")!;
    expect(card.nextElementSibling?.hasAttribute("data-server-copy")).toBe(true);
    expect(card.querySelectorAll(".skeleton").length).toBe(0);
    expect(card.contains(screen.getByText(/SERVER-FACT-LINE/))).toBe(false);   // outside the live region, so a screen reader is not read the whole page
  });
  it("a provider failure keeps its message and adds the facts", async () => {
    summary = () => json(503, { status: "build_failed" });
    open(); await settle(100);
    expect(screen.getByText("We could not build this report right now")).toBeTruthy();
    expect(screen.getByText(/SERVER-FACT-LINE/)).toBeTruthy();
  });
  it("while a stored report opens, the facts wait 4 seconds so a quick load never flashes them", async () => {
    summary = () => new Promise<Response>(() => {});
    open(); await settle(1000);
    expect(screen.getByText("Opening the report")).toBeTruthy();
    expect(screen.queryByText(/SERVER-FACT-LINE/)).toBeNull();
    expect(document.querySelectorAll(".prep .skeleton").length).toBeGreaterThan(0);   // the report's shape stands in until then
    await settle(3500);
    expect(screen.getByText(/SERVER-FACT-LINE/)).toBeTruthy();
    expect(document.querySelectorAll(".prep .skeleton").length).toBe(0);
  });
  it("a code we do not know still says so (404), with no server text", async () => {
    summary = () => json(404, { detail: "not found" });
    open(); await settle(100);
    expect(screen.getByText(/We couldn.t find/)).toBeTruthy();
    expect(screen.queryByText(/SERVER-FACT-LINE/)).toBeNull();
  });
  it("with no server copy (a page reached inside the app) the old message stays, and the title takes the name from the company list", async () => {
    forgetServerPage();
    summary = () => { throw new TypeError("Failed to fetch"); };
    open(); await settle(60_000);
    expect(screen.getByText("This report is unavailable right now")).toBeTruthy();
    expect(document.title).toBe("Madeup Works Ltd research · FinLit");
  });
});

describe("lib/serverPage", () => {
  it("keeps the copy only for the address the visit started on, with the title's brand ending removed", () => {
    expect(serverPage("/stocks/500002")?.title).toBe("Madeup Works Share Price, Financials & Results");
    expect(serverPage("/stocks/500002/")).not.toBeNull();
    expect(serverPage("/stocks/OTHER")).toBeNull();
  });
  it("keeps nothing when the server sent no text", () => {
    window.history.replaceState({}, "", "/stocks/500002");
    document.body.innerHTML = '<div id="root"></div>';
    keepServerPage();
    expect(serverPage("/stocks/500002")).toBeNull();
  });
});
