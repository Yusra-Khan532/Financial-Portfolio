// @vitest-environment jsdom
// Task #935: a company whose share count was settled from its filing after a bonus or split. The DCF and the reverse valuation divide by THAT count (the
// server sends it as `implied`, with no diluted count), and while it is being checked there is no value per share but the reason.
import { cleanup, render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter } from "react-router";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { afterEach, describe, expect, it, vi } from "vitest";

const st = vi.hoisted(() => ({ co: null as unknown }));
vi.mock("../lib/ui", () => ({ useUI: () => ({ has: () => true, upgrade: vi.fn(), toast: vi.fn() }), TIER: { gold: { n: "Gold" } } }));
vi.mock("../lib/auth", () => ({ useAuth: () => ({ user: { id: "1" } }) }));
vi.mock("../components/Info", () => ({ Info: () => null }));
vi.mock("../components/Gate", () => ({ Gate: ({ children }: { children: React.ReactNode }) => <>{children}</>, TierChip: () => null, LockTier: () => null, usePlanLocked: () => false }));
vi.mock("../components/PageHeader", () => ({ PageHeader: () => <header /> }));
vi.mock("../charts/With3D", () => ({ With3D: () => null }));
vi.mock("../components/SearchFilters", () => ({
  SearchFilters: () => null, FilterNote: () => null,
  useIndexFilter: () => ({ idx: { data: {} }, search: () => [], facets: [], filter: {}, setFilter: () => {}, count: 0, on: false, hidden: () => 0 }),
}));
vi.mock("../lib/api", async (orig) => ({
  ...(await orig<typeof import("../lib/api")>()),
  apiGet: (u: string) => Promise.resolve(u.includes("/api/dcf/company/") ? st.co : { scenarios: [], max: 50 }),
  useSection: () => ({ data: { yearly: { pl: { unit: "Cr", period: "year", periods: ["FY21", "FY22", "FY23", "FY24", "FY25", "FY26"], periodEnds: [], rows: { revenue: [600, 700, 820, 950, 1100, 1250], operating_profit: [100, 125, 150, 175, 205, 240] } } } }, isFetching: false }),
}));
import { DcfPage } from "./Dcf";
import { ReverseValuationPage } from "./ReverseValuation";

const WORDS = "20,00,00,000 fully paid shares x the price (filing of 24 Dec 2026).", WHY = "Not available, being checked: the share count could not be settled.";
const base = { symbol: "ABC", name: "ABC Ltd", sector: "Auto", statement: "consolidated", isBank: false, price: 100, priceAsOf: "2026-12-24", netDebt: { value: 500, borrowings: 600, cash: 100, investments: 0, period: "FY26" },
  fcf: { history: [{ period: "FY26", fcf: 90, operating: 120, capex: -30 }], latest: { period: "FY26", fcf: 90 }, avg3: null, avg5: null, cagr3: null, cagr5: null } };
const SETTLED = { ...base, marketCap: 2000, shares: { diluted: null, period: null, implied: 20, note: WORDS }, notes: [`Shares: ${WORDS}`] };
const CHECKING = { ...base, marketCap: null, shares: { diluted: null, period: null, implied: null, note: WHY }, notes: [`No value per share can be worked out. ${WHY}`] };
afterEach(cleanup);
const show = (el: React.ReactElement, at: string) => render(<QueryClientProvider client={new QueryClient()}><MemoryRouter initialEntries={[at]}>{el}</MemoryRouter></QueryClientProvider>);

describe("a settled share count (#935)", () => {
  it("reverse valuation: today's price is market value over the settled count, and the words are beside the shares", async () => {
    st.co = SETTLED;
    show(<ReverseValuationPage />, "/reverse-valuation?sym=ABC");
    await waitFor(() => expect(screen.getByRole("heading", { name: /Result:/ }).textContent).toMatch(/Required revenue CAGR/));
    expect(document.body.textContent).toContain("shares 20.00 crore");
    expect(document.body.textContent).toContain(WORDS);
    expect(document.body.textContent).toMatch(/equal to today's ₹100\.00/);
  });
  it("reverse valuation: while it is being checked there is no value per share, and the reason is said", async () => {
    st.co = CHECKING;
    show(<ReverseValuationPage />, "/reverse-valuation?sym=ABC");
    await waitFor(() => expect(document.body.textContent).toContain(`No value per share can be worked out for this company. ${WHY}`));
    expect(document.querySelectorAll(".rv-heat tbody tr").length).toBe(0);
    expect(document.body.textContent).not.toMatch(/₹NaN|₹0\.00 per share/);
  });
  it("DCF: the shares box is empty, so the value per share is over market value ÷ price, the settled count", async () => {
    st.co = SETTLED;
    show(<DcfPage />, "/dcf?sym=ABC&load=1");
    await waitFor(() => expect(document.body.textContent).toContain("5 of 5 figures loaded"));
    expect(document.querySelector<HTMLInputElement>("input[id*=marketCap]")!.value).toMatch(/^2,?000$/);
    expect(document.querySelector<HTMLInputElement>("input[id*=shares]")!.value).toBe("");
  });
  it("DCF: while it is being checked market value and shares stay empty: fewer figures loaded, nothing worked out", async () => {
    st.co = CHECKING;
    show(<DcfPage />, "/dcf?sym=ABC&load=1");
    await waitFor(() => expect(document.body.textContent).toContain("3 of 5 figures loaded"));
    expect(document.querySelector<HTMLInputElement>("input[id*=marketCap]")!.value).toBe("");
    expect(document.body.textContent).toContain(`No value per share can be worked out for this company. ${WHY}`);
    expect(document.body.textContent).not.toMatch(/NaN|Infinity/);
  });
});
