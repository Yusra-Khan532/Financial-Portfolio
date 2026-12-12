// @vitest-environment jsdom
// Task #656 (FinLit MF, ETF and SIP Pulse change list, 12 Dec 2026), ETF detail, the team's words:
// 3. "The fund page's 'Unusual AUM move' card has a Hide button; the ETF page's AUM Watch card has only an expand icon. Add the same Hide button and
//    remember the choice."
// 4. "The ETF page should follow the fund page's order and look, with numbered section headings (1, 2, 3) and a section strip like SIP Pulse's",
//    new order: 1 Overview (header with price and price chart side by side), 2 Key numbers strip, 3 AUM Watch with Hide, 4 Returns, 5 Tracking,
//    6 Risk, 7 NAV and premium, 8 What it invests in, 9 Key facts and data.
// The page is drawn from the recorded NIFTYBEES answer in demoData.json (the live API, 21 Oct 2026).
import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { MemoryRouter, Route, Routes } from "react-router";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import * as api from "../lib/api";
import { demoGet } from "./demo";
import type { EtfDetail } from "../lib/etf";
import { AumWatchView, type AumWatchFull } from "../mf/AumWatch";

vi.mock("../lib/title", () => ({ useDocTitle: () => undefined }));
vi.mock("./Holdings", () => ({ EtfHoldings: ({ title }: { title?: string }) => <section className="card"><h3>{title}</h3></section> }));
vi.mock("../components/world/GlobalLinksSlot", () => ({ GlobalLinksSlot: () => null }));
const det: { d: EtfDetail | null } = { d: null };
const trk: { t: unknown } = { t: undefined };
vi.mock("../lib/etf", async (orig) => ({ ...(await orig<typeof import("../lib/etf")>()),
  useEtf: () => ({ data: det.d, isLoading: false, isError: false, error: null, refetch: () => undefined }),
  useEtfTracking: () => ({ data: trk.t, isLoading: false, isError: false }) }));
import { EtfDetailPage } from "./Detail";

const CLEAR: AumWatchFull = {
  status: "clear", asOf: "2026-11-01", asOfLabel: "Nov 2026", group: "Index Funds ETFs", source: "AMFI fund performance (Daily AUM, month end)", sourceUrl: "https://www.amfiindia.com/",
  why: "In line now: its last unusual month was Mar 2025, more than 6 months ago.", flag: null,
  series: [{ month: "2026-10-01", crore: 74000, index: 380, peerIndex: 190 }, { month: "2026-11-01", crore: 75716, index: 390, peerIndex: 192 }],
} as unknown as AumWatchFull;
globalThis.ResizeObserver ??= class { observe() {} unobserve() {} disconnect() {} } as unknown as typeof ResizeObserver;   // jsdom has none (the chart)
afterEach(() => { cleanup(); vi.restoreAllMocks(); });
beforeEach(() => { localStorage.clear(); });

async function open(aum: AumWatchFull | "404" = CLEAR) {
  det.d = await demoGet<EtfDetail>("/api/etf/NIFTYBEES?range=1Y");
  trk.t = { symbol: "NIFTYBEES", index: null, why: "The index this ETF follows could not be told.", disclaimer: "" };
  vi.spyOn(api, "apiGet").mockImplementation((async (path: string) => {
    if (path.includes("/aum-watch")) { if (aum === "404") throw new api.ApiError(404, { detail: "Not Found" }); return aum; }
    return {};
  }) as never);
  const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  render(<QueryClientProvider client={qc}><MemoryRouter initialEntries={["/etfs/NIFTYBEES"]}><Routes><Route path="/etfs/:symbol" element={<EtfDetailPage />} /></Routes></MemoryRouter></QueryClientProvider>);
  await waitFor(() => expect(document.getElementById("etf-p-aum") ?? (aum === "404" ? document.getElementById("etf-p-facts") : null)).toBeTruthy());
}
const partHeads = () => [...document.querySelectorAll(".etf-part")].map((p) => p.querySelector(".etf-ph")!.textContent!.replace(/i$/, "").trim());   // the (i) button reads "i"

describe("task #656: the ETF page in the fund page's order, numbered", () => {
  it("nine parts in the team's order, numbered 1 to 9", async () => {
    await open();
    expect(partHeads()).toEqual(["1Overview", "2Key numbers", "3AUM watch", "4Returns", "5Tracking: how closely it follows its index", "6Risk, in plain words",
      "7NAV and premium", "8What it invests in", "9Key facts and data"]);
  });
  it("the section strip lists the same parts with their numbers and links to each", async () => {
    await open();
    const links = [...screen.getByRole("navigation", { name: "Sections of this page" }).querySelectorAll("a")];
    expect(links.map((a) => a.textContent)).toEqual(["1Overview", "2Key numbers", "3AUM watch", "4Returns", "5Tracking", "6Risk", "7NAV and premium", "8What it invests in", "9Key facts and data"]);
    for (const a of links) expect(document.getElementById(a.getAttribute("href")!.slice(1))).toBeTruthy();
  });
  it("1 Overview: the header and the price chart side by side in one card, before the strip", async () => {
    await open();
    const hero = document.querySelector("#etf-p-overview .etf-hero")!;
    expect(hero.querySelector("h1")!.textContent).toBe("Nippon India ETF Nifty 50 BeES");
    expect(hero.querySelector(".etf-price")).toBeTruthy();
    expect(hero.querySelector(".etf-hchart #h-chart")!.textContent).toContain("Price chart");
    expect(hero.compareDocumentPosition(document.querySelector(".etf-strip")!) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();
  });
  it("2 Key numbers holds the strip of six; 4 Returns holds the price returns and the other periods; 6 Risk the three risk cards", async () => {
    await open();
    expect(document.querySelectorAll("#etf-p-key .etf-glance .etf-g")).toHaveLength(6);
    expect([...document.querySelectorAll("#etf-p-returns h3")].map((h) => h.textContent!.replace(/i$/, "").trim())).toEqual(["Price returns", "Other periods"]);
    expect([...document.querySelectorAll("#etf-p-risk h3")].map((h) => h.textContent!.replace(/i$/, "").trim())).toEqual(["Volatility", "Largest fall", "52-week range"]);
  });
  it("an ETF with no AUM history (404) has no AUM part and the numbers close up", async () => {
    await open("404");
    expect(partHeads().map((h) => h.replace(/^\d+/, ""))).not.toContain("AUM watch");
    expect(partHeads()[2]).toBe("3Returns");
    expect(partHeads()).toHaveLength(8);
  });
});

describe("task #656: Hide on the ETF page's AUM watch box, remembered", () => {
  it("the box has Hide; Hide folds it and is remembered for this ETF on this device; Show opens it again", async () => {
    await open();
    const box = () => document.getElementById("aum-watch")!;
    expect(box().querySelector("h3")!.textContent).toContain("No unusual move");          // a sub-heading under the part, without the part's name again
    expect(box().querySelector("h3")!.textContent).not.toMatch(/AUM watch/i);
    fireEvent.click(screen.getByRole("button", { name: "Hide" }));
    expect(box().classList.contains("mf-awr-hidden")).toBe(true);
    expect(box().textContent).toContain("Hidden on this device. Show opens it again.");
    expect(localStorage.getItem("finlit.aumHide.INF204KB14I2.clear")).toBe("1");
    cleanup();
    await open();                                                                       // a new visit: still folded
    expect(document.getElementById("aum-watch")!.classList.contains("mf-awr-hidden")).toBe(true);
    fireEvent.click(screen.getByRole("button", { name: "Show" }));
    expect(document.getElementById("aum-watch")!.classList.contains("mf-awr-hidden")).toBe(false);
    expect(localStorage.getItem("finlit.aumHide.INF204KB14I2.clear")).toBeNull();
  });
  it("the fund page's box is unchanged: no Hide while there is no alert, its title still reads AUM watch", () => {
    render(<AumWatchView w={CLEAR} code={120} />);
    expect(screen.queryByRole("button", { name: "Hide" })).toBeNull();
    expect(document.querySelector("#aum-watch h2")!.textContent).toMatch(/^AUM watch/);
  });
});
