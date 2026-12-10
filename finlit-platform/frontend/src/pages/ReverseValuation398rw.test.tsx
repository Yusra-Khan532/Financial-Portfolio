// @vitest-environment jsdom
// Task #398 rework (reopened 29 Nov, "no changes are done till now"): the page opened empty, so none of the redesigned sections showed until a company was
// chosen. A Gold reader now lands on the company last opened here, else the first quick pick; a ?sym= link still wins; a visitor's page asks for nothing.
// The company card sits beside the search with the share price large, its date, market cap and enterprise value (with its explanation).
import { cleanup, render, screen, waitFor, within } from "@testing-library/react";
import { MemoryRouter } from "react-router";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { readFileSync } from "node:fs";
import { join } from "node:path";

const st = vi.hoisted(() => ({ asked: [] as string[], gold: true }));
vi.mock("../lib/ui", () => ({ useUI: () => ({ has: () => st.gold, upgrade: vi.fn(), toast: vi.fn() }), TIER: { gold: { n: "Gold" } } }));
vi.mock("../components/Gate", () => ({ Gate: ({ children }: { children: React.ReactNode }) => <>{children}</>, TierChip: () => null, usePlanLocked: () => false }));
vi.mock("../components/PageHeader", () => ({ PageHeader: () => <header /> }));
vi.mock("../components/CoLogo", () => ({ CoLogo: () => null }));
vi.mock("../components/SearchFilters", () => ({
  SearchFilters: () => null, FilterNote: () => null,
  useIndexFilter: () => ({ idx: { data: {} }, search: () => [], facets: [], filter: {}, setFilter: () => {}, count: 0, on: false, hidden: () => 0 }),
}));
vi.mock("../lib/api", async (orig) => ({
  ...(await orig<typeof import("../lib/api")>()),
  apiGet: async (path: string) => { const s = decodeURIComponent(path.split("/").pop()!); if (path.startsWith("/api/dcf/company/")) st.asked.push(s); /* the company requests only, not the page's switches (task #621) */ return { symbol: s, name: s === "RELIANCE" ? "Reliance Industries Ltd" : s + " Ltd", sector: "Oil & Gas", price: 1380, priceAsOf: "2026-12-03", marketCap: 1867000, shares: { diluted: 1353, implied: 1353 }, netDebt: { value: 117000, period: "FY26" } }; },
  useSection: () => ({ data: null, isFetching: false }),
}));
import { ReverseValuationPage } from "./ReverseValuation";

beforeEach(() => { localStorage.clear(); st.asked = []; st.gold = true; });
afterEach(cleanup);
const open = (q = "") => render(<QueryClientProvider client={new QueryClient()}><MemoryRouter initialEntries={["/reverse-valuation" + q]}><ReverseValuationPage /></MemoryRouter></QueryClientProvider>);

describe("#398 rework: the page opens on a company", () => {
  it("lands on the first quick pick when nothing was opened here before", async () => {
    open();
    await waitFor(() => expect(st.asked).toEqual(["RELIANCE"]));
    expect(screen.queryByText(/Choose a listed company to start/)).toBeNull();
    expect(within(screen.getByRole("list", { name: "Quick picks" })).getByRole("button", { name: /Reliance/ }).getAttribute("aria-pressed")).toBe("true");
  });
  it("lands on the company last opened here", async () => {
    localStorage.setItem("finlit.reverse.recent", JSON.stringify([{ symbol: "ITC", name: "ITC Ltd" }, { symbol: "WIPRO", name: "Wipro Ltd" }]));
    open();
    await waitFor(() => expect(st.asked).toContain("ITC"));
    expect(st.asked).not.toContain("RELIANCE");
  });
  it("a link with ?sym= opens that company, not the default", async () => {
    open("?sym=TCS");
    await waitFor(() => expect(st.asked).toContain("TCS"));
    expect(st.asked).toEqual(["TCS"]);
  });
  it("a reader without Gold gets no company request and the plain start text", async () => {
    st.gold = false;
    open();
    await new Promise((r) => setTimeout(r, 30));
    expect(st.asked).toEqual([]);
    expect(screen.getByText(/Choose a listed company to start/)).toBeTruthy();
  });
});

describe("#398 rework: the company card beside the search", () => {
  it("shows the name, sector, the share price with its date, market cap and enterprise value with its explanation", async () => {
    open("?sym=RELIANCE");
    const card = await screen.findByRole("complementary", { name: "Reliance Industries Ltd: price and value" });
    expect(card.closest(".rv-co")!.classList.contains("has-co")).toBe(true);
    expect(card.querySelector(".rv-cc-n b")!.textContent).toBe("Reliance Industries Ltd");
    expect(card.querySelector(".rv-cc-n small")!.textContent).toBe("Oil & Gas");
    expect(card.querySelector(".rv-cc-p b")!.textContent).toBe("₹1,380.00");
    expect(card.querySelector(".rv-cc-p small")!.textContent).toBe("Share price · 3 Dec 2026");
    const rows = [...card.querySelectorAll(".rv-cc-d > div")].map((d) => d.querySelector("dt")!.textContent!.replace(/\s+/g, " ").trim());
    expect(rows[0]).toBe("Market cap");
    expect(rows[1]).toMatch(/^Enterprise value/);
    expect(card.querySelector(".rv-cc-d dd")!.textContent).toMatch(/^₹18,67,000 Cr$|^₹1,867,000 Cr$/);
    expect(within(card).getByRole("button", { name: "What is Enterprise value?" })).toBeTruthy();
  });
  it("the card sits in a second column from 1024px and stacks under the search below that; the old one-line strip is gone", () => {
    const css = readFileSync(join(__dirname, "../styles/reverse.css"), "utf8");
    expect(css).toMatch(/@media \(min-width: 1024px\) \{ \.rv-co\.has-co \{ grid-template-columns: minmax\(0, 1fr\) minmax\(280px, 340px\)/);
    expect(css).not.toMatch(/^\.rv-head \{/m);
  });
});
