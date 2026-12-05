// @vitest-environment jsdom
// The industry page and a sector's page (/sectors/:slug) on Finance at the 6 Nov 2026 close, as the server sends it to a Free member (the stock list locked).
// Task #537 (dev pack 47 v4.4, K5 and L7) redrew the page in the pack's design system; these keep what the earlier page proved: the header with its state, box
// and rank and the counts, never advising, the locked stock list with the not-counted count, Add to watch, the blank for a missing page, and the Sectors view's
// words and disclaimer. The new page's parts are tested in sectorPage537.test.tsx.
import { cleanup, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { MemoryRouter, Route, Routes } from "react-router";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import page from "../lib/__fixtures__/industry-6nov/finance.json";
import year from "../lib/__fixtures__/industry-6nov/finance-year.json";
import rot from "../lib/__fixtures__/industry-6nov/finance-rot.json";
import { ApiError } from "../lib/api";
import { prefs } from "../lib/prefs";

const st = vi.hoisted(() => ({ page: null as unknown, user: null as unknown }));
const q = (d: unknown) => (d instanceof Error ? { data: undefined, isLoading: false, isError: true, error: d, refetch: () => {} } : { data: d, isLoading: false, isError: false, error: null, refetch: () => {} });
const row = (name: string, slug: string, sector: string, n: number) => ({ name, slug, sector, kind: "industry", stocks_counted: n, state_code: "washout", rotation: { corner: "behind_slipping", rank: 20 } });
const BOARDS = vi.hoisted(() => ({}) as Record<string, unknown>);
BOARDS["/api/sectors?show=sectors"] = { rows: [{ name: "Financial Services", slug: "financial-services", sector: "Financial Services", kind: "sector", stocks_counted: 153, state_code: "washout", rotation: null }] };
BOARDS["/api/sectors"] = { rows: [row("Finance", "finance", "Financial Services", 67), row("Banks", "banks", "Financial Services", 40), row("Capital Markets", "capital-markets", "Financial Services", 30), row("Insurance", "insurance", "Financial Services", 9), row("Realty", "realty", "Realty", 35)] };
vi.mock("../lib/sectors", async (orig) => ({ ...(await orig<typeof import("../lib/sectors")>()), useSectorPage: () => q(st.page) }));
vi.mock("../lib/sectorExtra", async (orig) => ({ ...(await orig<typeof import("../lib/sectorExtra")>()), useIndustryYear: () => q(year) }));
vi.mock("../lib/rotation", async (orig) => ({ ...(await orig<typeof import("../lib/rotation")>()), useRotationCard: () => q(rot) }));
vi.mock("../lib/auth", () => ({ useAuth: () => ({ user: st.user }) }));
vi.mock("../lib/api", async (orig) => ({
  ...(await orig<typeof import("../lib/api")>()),
  apiGet: (u: string) => (u in BOARDS ? Promise.resolve(BOARDS[u]) : Promise.reject(new Error("not in this test"))),
  useSearchIndex: () => ({ data: undefined }), useSearchQuotes: () => ({ data: undefined }),
}));
vi.mock("../lib/ui", () => ({ useUI: () => ({ toast: vi.fn(), plan: "basic", upgrade: vi.fn(), has: () => true }), TIER: { basic: { n: "Basic", ic: "sprout", tc: "--t-basic" }, silver: { n: "Silver", ic: "medal", tc: "--t-silver" }, gold: { n: "Gold", ic: "crown", tc: "--t-gold" } } }));
vi.mock("../lib/title", () => ({ useDocTitle: () => undefined }));
import { SectorIndustryPage } from "./SectorIndustry";

beforeEach(() => { localStorage.clear(); prefs.set({ sectorWatch: [] }, true); vi.stubGlobal("ResizeObserver", class { observe() {} unobserve() {} disconnect() {} }); st.page = page; st.user = { id: "u" }; });
afterEach(cleanup);
const at = (path = "/sectors/finance") => render(<QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}><MemoryRouter initialEntries={[path]}><Routes><Route path="/sectors/:slug" element={<SectorIndustryPage />} /></Routes></MemoryRouter></QueryClientProvider>);
const BANNED = /\b(buy|sell(?!-off)|hold|reduce|avoid|accumulate|target|best(?! \d)|multibagger|top pick|should|careful)\b/i;   // "best 9, worst 32" is the rank range the pack writes
const said = () => (document.body.textContent ?? "").replace(document.querySelector(".sp-disclaimer")?.textContent ?? "", "");

describe("an industry page (task #537, L7)", () => {
  it("has the header with the state, the box and the rank, and the counts", () => {
    at();
    expect(screen.getByRole("heading", { level: 1, name: "Finance" })).toBeTruthy();
    expect(document.querySelector("[data-testid=sector-industry]")?.getAttribute("data-kind")).toBe("industry");
    const head = document.querySelector("header.spx-sh")!.textContent!;
    expect(head).toContain("Bouncing back after a deep fall"); expect(head).toContain("since 5 Nov"); expect(head).toContain("Behind and slowing"); expect(head).toContain("rank 27 of 37");
    expect(document.querySelector(".spx-sh-k")?.textContent).toBe("NSE industry · in Financial Services · 67 counted stocks · data to Fri 6 Nov 2026");
  });
  it("its breadcrumb leads to Sector Pulse · Industries", () => {
    at();
    const crumb = within(screen.getByRole("navigation", { name: "Breadcrumb" }));
    expect(crumb.getByRole("link", { name: "Sector Pulse · Industries" }).getAttribute("href")).toBe("/sectors?show=industries");
    expect(crumb.getByRole("link", { name: "Markets" }).getAttribute("href")).toBe("/markets");
  });
  it("never advises", () => {
    at();
    expect(said()).not.toMatch(BANNED);
    expect(document.querySelector(".sp-disclaimer")?.textContent).toMatch(/^Describes price data for NSE industries; not a recommendation/);
  });
  it("for a Free member the stock list is locked in words; the count of the stocks not counted stays, with why", () => {
    at();
    expect(screen.getByText("The stocks of each industry are part of every paid plan")).toBeTruthy();
    expect(document.querySelector(".spx-nc")?.textContent).toBe("105 more finance stocks are not counted: too small, too thinly traded or too recently listed for a steady reading.");
    expect(document.querySelector("table.spx-st")).toBeNull();
    expect(document.querySelector("#spx-s-subs .spx-faint")?.textContent).toBe("The sub-industries are read from the stock list, which is part of every paid plan.");
  });
  it("Add to watch saves the industry for its alerts, and again removes it", () => {
    at();
    fireEvent.click(screen.getByRole("button", { name: "Add to watch" }));
    expect(prefs.get().sectorWatch).toEqual(["finance"]);
    expect(screen.getByRole("button", { name: "Watching ✓" }).getAttribute("aria-pressed")).toBe("true");
    fireEvent.click(screen.getByRole("button", { name: "Watching ✓" }));
    expect(prefs.get().sectorWatch).toEqual([]);
  });
  it("signed out, Add to watch leads to sign in and back to this industry page", () => {
    st.user = null;
    at();
    expect(screen.getByRole("link", { name: "Add to watch" }).getAttribute("href")).toBe("/login?next=%2Fsectors%2Ffinance%3Fshow%3Dindustries");
  });
  it("says why when the industry is not there", () => {
    st.page = new ApiError(404, { detail: "There is no industry with this address." } as never);
    at();
    expect(screen.getByText("No such industry")).toBeTruthy();
    expect(screen.getByRole("link", { name: "Back to Sector Pulse" }).getAttribute("href")).toBe("/sectors?show=industries");
  });
});

describe("a sector's page in the Sectors view (task #192, S1: ?show=sectors; task #537, K5)", () => {
  const fs = () => ({ ...(page as object), name: "Financial Services", slug: "financial-services", kind: "sector", sector: "Financial Services", industries: ["Banks", "Finance", "Capital Markets", "Insurance"] });
  it("is named a sector, keeps the view on its links and offers no industry alerts", async () => {
    st.page = fs();
    at("/sectors/financial-services?show=sectors");
    expect(screen.getByRole("heading", { level: 1, name: "Financial Services" })).toBeTruthy();
    expect(document.querySelector("[data-testid=sector-industry]")?.getAttribute("data-kind")).toBe("sector");
    expect(document.querySelector(".spx-sh-k")?.textContent).toMatch(/^NSE sector · 4 industries · 67 counted stocks · data to/);
    expect(within(screen.getByRole("navigation", { name: "Breadcrumb" })).getByRole("link", { name: "Sector Pulse" }).getAttribute("href")).toBe("/sectors?show=sectors");
    expect(screen.queryByRole("button", { name: /Add to watch|Watching/ })).toBeNull();            // the weekly alerts follow industry groups
    await waitFor(() => expect(document.querySelectorAll(".spx-indl-page li").length).toBe(4));   // its industries are named on purpose (L3 up)
    // outside the list of its industries and the sub-industries (NSE's own words), the page speaks of sectors
    const c = document.body.cloneNode(true) as HTMLElement;
    c.querySelectorAll(".spx-indl, #spx-s-subs").forEach((e) => e.remove());
    const text = (c.textContent ?? "").replace(/average (industry|group)/gi, "").replace(/\d+ industries ·/, "").replace(/sub-industr(y|ies)/gi, "");
    expect(text.match(/\bindustr(y|ies)\b/gi) ?? []).toEqual([]);
    expect(document.querySelector(".sp-disclaimer")?.textContent).toMatch(/^Describes price data for NSE sectors;/);
  });
  it("the pack's ?kind=sector opens the sector page too", () => {
    st.page = fs();
    at("/sectors/financial-services?kind=sector");
    expect(document.querySelector("[data-testid=sector-industry]")?.getAttribute("data-kind")).toBe("sector");
  });
});
