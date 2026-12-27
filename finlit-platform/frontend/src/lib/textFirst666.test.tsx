// @vitest-environment jsdom
// Task #666 (the owner, 27 Dec 2026): a company page opens with the text the server sent, not with the opening logo, and keeps it in its place until the
// report is there. Every company and figure here is made up.
import { readFileSync } from "node:fs";
import { createRequire } from "node:module";
import { join } from "node:path";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { act, cleanup, render, screen } from "@testing-library/react";
import { MemoryRouter, Route, Routes, useNavigate } from "react-router";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

vi.mock("./auth", () => ({ useAuth: () => ({ showcase: [], user: null }) }));
import { useKeptText } from "../components/KeptText";
import { PageLoading } from "../components/LogoLoader";
import { StockPage } from "../stock/StockPage";
import { useRouteTop } from "./keepPlace";
import { chipFor } from "./mobileNav";
import { forgetServerPage, keepServerPage } from "./serverPage";
import { SPLASH_MIN_MS, splashWait } from "./splash";
import { forgetFirstPlace, noLogoWait, textFirst } from "./textFirst";

const FE = join(__dirname, "..", ".."), read = (p: string) => readFileSync(join(FE, p), "utf8");
const init = read("public/theme-init.js"), css = read("src/styles/logo-loader.css");
const { JSDOM } = createRequire(import.meta.url)("jsdom") as { JSDOM: new (html: string, o: object) => { window: Window & typeof globalThis } };

/** The page as a browser reads it: theme-init.js runs in the head, above the canonical link the server put there. */
const opened = async (path: string, canonical: string | null, script = init) => {
  vi.useRealTimers();
  const { window } = new JSDOM(`<html><head><script>${script}</script>${canonical ? `<link rel="canonical" href="https://finlitventures.com${canonical}">` : ""}</head><body><div id="root"><main data-seo="1"><h1>Madeup</h1></main></div><div id="ll-boot"></div></body></html>`,
    { url: `https://finlitventures.com${path}`, runScripts: "dangerously" });
  await new Promise((r) => setTimeout(r, 20));
  return window.document.documentElement.getAttribute("data-text-first");
};

describe("which pages open with their text (public/theme-init.js)", () => {
  it("a company, a fund, an IPO, a Glossary term and a Learn doc whose text is its own; the other kinds of page keep the logo until their turn", async () => {
    expect(await opened("/stocks/MADEUP", "/stocks/MADEUP")).toBe("page");
    expect(await opened("/stocks/M%26M", "/stocks/M&M")).toBe("page");
    expect(await opened("/funds/900001", "/funds/900001")).toBe("page");
    expect(await opened("/ipo/900001", "/ipo/900001")).toBe("page");
    for (const p of ["/glossary/roe", "/learn/sectors/chemicals", "/learn/sectors/chemicals/paints", "/learn/economy/gdp"]) expect(await opened(p, p)).toBe("page");
    expect(await opened("/", "/")).toBe("home");   // landing/r926/homePage666.test.tsx
    for (const p of ["/glossary", "/learn", "/learn/sectors", "/learn/paths/x", "/screener", "/ipo", "/ipo/year/2026", "/funds", "/funds/house/madeup", "/funds/900001/similar", "/stocks", "/stocks/MADEUP/annual-report"]) expect(await opened(p, p)).toBe("on");
  });
  it("never another page's text: offline, the last good page answers any address", async () => {
    expect(await opened("/stocks/MADEUP", "/stocks/OTHER")).toBe("on");
    expect(await opened("/stocks/MADEUP", null)).toBe("on");
  });
  it("one switch brings the logo screen and its minimum time back", async () => {
    const off = init.replace(/var TEXT_FIRST = .*;/, "var TEXT_FIRST = null;");
    expect(off).not.toBe(init);
    expect(await opened("/stocks/MADEUP", "/stocks/MADEUP", off)).toBe("off");
  });
});

describe("the room kept for the header's section chips", () => {
  const room = async (path: string) => { const { window } = new JSDOM(`<html><head><script>${init}</script></head></html>`, { url: `https://finlitventures.com${path}`, runScripts: "dangerously" }); return window.document.documentElement.hasAttribute("data-text-chips"); };
  it("is kept where the page has them, as the app says (lib/mobileNav chipFor)", async () => {
    for (const p of ["/stocks/MADEUP", "/funds/900001", "/ipo/900001", "/glossary/roe", "/learn/sectors/chemicals", "/learn/economy/gdp"]) expect([p, await room(p)]).toEqual([p, !!chipFor(p)]);
  });
});

describe("the style that shows the text", () => {
  it("hides the logo only over a page's own text, and adds no movement: header room, no fade, no late font, the table's size", () => {
    expect(css).toContain('html[data-text-first="page"] #root:has(> main[data-seo]) ~ #ll-boot { display: none; }');
    expect(css).toContain('html[data-text-first="page"] main > * { animation: none; }');   // the server's <main> and the app's: the text never fades twice
    expect(css).toContain('html[data-text-first="page"] .ph { animation: none; }');   // nor does the page that takes its place
    expect(css).toContain('html[data-text-first="page"] [data-seo] :is(h1, h2, h3) { font-family: inherit; }');
    for (const px of [65, 57, 116, 108]) expect(css).toContain(`calc(${px}px + env(safe-area-inset-top, 0px))`);
    expect(read("src/styles/preparing.css")).toContain(".server-copy :is(th, td) { white-space: normal; padding: 8px 6px; }");   // the same rule for both
    expect(css).toContain('html[data-text-first="page"] [data-seo] :is(th, td) { white-space: normal; padding: 8px 6px; }');
  });
});

const json = (status: number, body: unknown) => new Response(JSON.stringify(body), { status, headers: { "Content-Type": "application/json" } });
let summary: () => Response | Promise<Response>;
const serverSent = (path: string, mark: string | null) => {
  window.history.replaceState({}, "", path);
  document.head.innerHTML = `<link rel="canonical" href="https://finlitventures.com${path}">`;
  document.body.innerHTML = '<div id="root"><main data-seo="1"><h1>Madeup Works Ltd share price</h1><p>SERVER-FACT-LINE</p></main></div>';
  if (mark) document.documentElement.setAttribute("data-text-first", mark); else document.documentElement.removeAttribute("data-text-first");
  keepServerPage(); document.body.innerHTML = "";
};
const settle = async (ms: number) => { await act(async () => { await vi.advanceTimersByTimeAsync(ms); }); };
const open = () => render(
  <QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retryDelay: 10 } } })}>
    <MemoryRouter initialEntries={["/stocks/500002"]}><Routes><Route path="/stocks/:symbol" element={<StockPage />} /></Routes></MemoryRouter>
  </QueryClientProvider>).container;

beforeEach(() => {
  vi.useFakeTimers(); forgetFirstPlace();
  vi.stubGlobal("fetch", vi.fn(async (url: string) => /\/api\/stocks\/500002(\?|$)/.test(String(url)) ? summary() : json(404, {})));
  serverSent("/stocks/500002", "page");
});
afterEach(() => { cleanup(); forgetServerPage(); document.documentElement.removeAttribute("data-text-first"); vi.useRealTimers(); vi.unstubAllGlobals(); });

describe("the app keeps the text until the report is there", () => {
  it("while the page's code loads: the text, no logo over it; elsewhere the loading logo as before", async () => {
    const text = render(<PageLoading label="Loading the page" route />).container;
    expect([text.querySelector("[data-server-copy] h1")?.textContent, text.querySelector(".ll-full")]).toEqual(["Madeup Works Ltd share price", null]);
    await settle(10_500);
    expect(text.querySelector(".prep-toast button")?.textContent).toBe("Retry");   // late: the same words and Retry as under the loading logo
    expect(css).toContain(read("src/styles/preparing.css").match(/^\.prep-toast \{.*\}/m)![0]);
    cleanup();
    expect(render(<PageLoading label="Loading" />).container.querySelector(".ll-full")).toBeTruthy();   // a part of a page
    cleanup(); serverSent("/stocks/500002", "on");
    expect(render(<PageLoading label="Loading the page" route />).container.querySelector(".ll-full")).toBeTruthy();
  });
  it("while the report opens: the text alone, one h1, nothing above it; after 4 s a line at the foot of the screen says so", async () => {
    summary = () => new Promise<Response>(() => {});
    const page = open(); await settle(1000);
    expect(page.firstElementChild?.hasAttribute("data-server-copy")).toBe(true);
    expect(page.querySelectorAll("h1").length).toBe(1);
    expect([page.querySelector(".prep"), page.querySelector(".prep-toast")]).toEqual([null, null]);
    expect(screen.getByRole("status").textContent).toBe("Opening the report. One moment.");   // said to screen readers from the start
    await settle(3500);
    expect(page.querySelector(".prep-toast")?.textContent).toBe("Opening the report. One moment.");
    expect(page.firstElementChild?.hasAttribute("data-server-copy")).toBe(true);
  });
  it("a report still being built, or a busy server: the text stays, and the line says how far it is", async () => {
    summary = () => json(202, { status: "queued", done: 2, total: 16, company: { name: "Madeup Works Ltd" } });
    const page = open(); await settle(10);
    expect(page.querySelector(".prep-toast")?.textContent).toBe("Preparing this report. Reading statements, ratios and prices… 2 of 16 parts ready");
    expect([page.querySelectorAll("h1").length, page.querySelector(".prep")]).toEqual([1, null]);
    cleanup(); summary = () => json(429, { status: "busy" });
    const busy = open(); await settle(10);
    expect(busy.querySelector(".prep-toast")?.textContent).toContain("Many reports are being prepared right now.");
  });
  it("a report that cannot be built: the card with its words and buttons comes, as before", async () => {
    summary = () => json(503, { status: "build_failed" });
    open(); await settle(100);
    expect([screen.getByText("We could not build this report right now"), screen.getByText("SERVER-FACT-LINE")].every(Boolean)).toBe(true);
  });
});

describe("a page that waits for one answer (components/KeptText: the fund page)", () => {
  type Q = Parameters<typeof useKeptText>[0];
  const q = (o: Partial<Q>): Q => ({ data: null, error: null, failureReason: null, isError: false, isFetching: true, errorUpdatedAt: 0, refetch: () => {}, ...o });
  const Page = ({ s }: { s: Partial<Q> }) => <div data-testid="p">{useKeptText(q(s), "this scheme").view ?? "PAGE"}</div>;
  const at = (s: Partial<Q>) => <MemoryRouter initialEntries={["/funds/900001"]}><Page s={s} /></MemoryRouter>;
  it("the text stands alone from the start, says so after 4 s, and gives way to the page with its data", async () => {
    serverSent("/funds/900001", "page");
    const { rerender } = render(at({})), p = screen.getByTestId("p");
    expect([p.firstElementChild?.hasAttribute("data-server-copy"), p.querySelectorAll("h1").length, p.querySelector(".prep-toast"), p.querySelector("button")]).toEqual([true, 1, null, null]);
    await settle(4100);
    expect(p.querySelector(".prep-toast")?.textContent).toBe("The live page is still loading.");
    rerender(at({ data: {}, isFetching: false }));
    expect(p.textContent).toBe("PAGE");
  });
  it("an answer that fails brings the note and Try again, as before; with the switch off nothing shows for 4 s", async () => {
    serverSent("/funds/900001", "page");
    render(at({ failureReason: { status: 500 } }));
    expect(screen.getByRole("button", { name: "Try again" })).toBeTruthy();
    cleanup(); serverSent("/funds/900001", null);
    render(at({})); expect(screen.getByTestId("p").textContent).toBe("PAGE");
  });
});

describe("the logo's minimum time and the reader's place", () => {
  it("no minimum time over a page whose text the server sent; the usual one elsewhere, and everywhere with the switch off", () => {
    expect(noLogoWait("/stocks/500002")).toBe(true);
    expect([splashWait(300, { text: true }), splashWait(300, { text: false })]).toEqual([0, SPLASH_MIN_MS - 300]);
    expect(noLogoWait("/stocks/OTHER")).toBe(false);
    serverSent("/funds/900001", "on");
    expect([noLogoWait("/funds/900001"), textFirst("/funds/900001")]).toEqual([true, null]);
    serverSent("/funds/900001", null);
    expect(noLogoWait("/funds/900001")).toBe(false);
  });
  it("a reader who scrolled the text before the app was there is not put back at the top; any other page still opens at the top", () => {
    const to = vi.fn(); vi.stubGlobal("scrollTo", to); window.scrollTo = to as never;
    const Top = () => { useRouteTop(); return null; };
    const at = (p: string) => render(<MemoryRouter initialEntries={[p]}><Top /></MemoryRouter>);
    at("/stocks/500002"); expect(to).not.toHaveBeenCalled();
    cleanup(); at("/stocks/500002"); expect(to).toHaveBeenCalledTimes(1);   // only the page the visit opened with
    cleanup(); forgetFirstPlace(); serverSent("/screener", "on"); at("/screener"); expect(to).toHaveBeenCalledTimes(2);
  });
  it("the next page opened inside the app comes in as pages always do", async () => {
    window.scrollTo = vi.fn() as never;
    let go: (p: string) => void = () => {};
    const Top = () => { useRouteTop(); go = useNavigate(); return null; };
    render(<MemoryRouter initialEntries={["/stocks/500002"]}><Top /></MemoryRouter>);
    expect(document.documentElement.getAttribute("data-text-first")).toBe("page");
    await act(async () => { go("/stocks/OTHER"); });
    expect(document.documentElement.getAttribute("data-text-first")).toBe("on");
  });
});
