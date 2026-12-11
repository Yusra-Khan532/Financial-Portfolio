// @vitest-environment jsdom
// Task #631 I1: "Grey-market premium ('How close GMP came') shown on every IPO without a source or disclaimer beside it."
// When a card on /ipo shows a GMP, a visible line beside the cards names the source (InvestorGain, linked) and says it is an informal, unofficial
// price, not an exchange or company figure, and not a forecast or advice; the page's bottom line names it too. No GMP on screen: no line.
import { cleanup, render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import type { Ipo } from "../lib/ipo";

const st = vi.hoisted(() => ({ data: [] as unknown[] }));
const HIST = vi.hoisted(() => ({ items: [] as unknown[], asOf: "2026-10-20", updatedAt: null, note: "",
  sources: { issue: { name: "InvestorGain", url: "https://www.investorgain.com/", what: "" }, nse: { name: "NSE", url: null, what: "" }, prices: { name: "NSE", url: null, what: "" } } }));
vi.mock("../lib/deals", async (orig) => ({ ...(await orig<typeof import("../lib/deals")>()), useIpoDeals: () => ({ data: undefined, isLoading: true, isError: false }) }));
vi.mock("../lib/ipo", async (orig) => ({ ...(await orig<typeof import("../lib/ipo")>()), useIpos: () => ({ data: st.data, isLoading: false, isError: false }),
  useGmpRecord: () => ({ data: undefined, isLoading: false, isError: false }) }));
vi.mock("../lib/title", () => ({ useDocTitle: () => undefined }));
vi.mock("../lib/ipoHistory", async (orig) => ({ ...(await orig<typeof import("../lib/ipoHistory")>()), useIpoHistory: () => ({ data: HIST, isLoading: false, isError: false }) }));
vi.mock("../components/ChartHelp", () => ({ ChartHelp: () => null }));
import { IpoPage } from "./Ipo";

const mk = (o: Partial<Ipo>): Ipo => ({ id: 1, name: "Acme Ltd", symbol: null, kind: "mainboard", sector: null, status: "open", openDate: "2026-10-19", closeDate: "2026-10-22",
  listingDate: null, priceLow: 95, priceHigh: 100, lotSize: 150, issueSizeCr: 600, listingPrice: null, updatedAt: "2026-10-20T10:00:00+00:00", source: "FinEdge", ...o } as Ipo);
const withGmp = mk({ id: 2, name: "Grey Co", details: { gmp: { rupees: 12, pct: 12, source: "InvestorGain" } } as Ipo["details"] });
const noGmp = mk({ id: 3, name: "Plain Co", status: "upcoming", openDate: "2026-10-26", closeDate: "2026-10-28" });

beforeEach(() => { vi.useFakeTimers({ toFake: ["Date"] }); vi.setSystemTime(new Date("2026-10-20T12:00:00")); });
afterEach(() => { cleanup(); vi.useRealTimers(); });

describe("GMP source beside the IPO cards (task #631 I1)", () => {
  it("a card shows a GMP: the source and what GMP is are visible beside the cards, before the first card section", () => {
    st.data = [withGmp, noGmp];
    render(<IpoPage />, { wrapper: MemoryRouter });
    expect(screen.getAllByText("Latest GMP (unofficial)").length).toBeGreaterThan(0);
    const note = screen.getByTestId("gmp-note");
    expect(note.textContent).toMatch(/grey-market premium/);
    expect(note.textContent).toMatch(/informal, unofficial price/);
    expect(note.textContent).toMatch(/not an exchange or company figure/);
    expect(note.textContent).toMatch(/not a forecast or advice/);
    expect(note.textContent).not.toMatch(/\b(buy|sell|should|recommend|apply now)\b/i);
    const a = note.querySelector("a")!;
    expect(a.textContent).toBe("InvestorGain");
    expect(a.getAttribute("href")).toBe("https://www.investorgain.com/");
    expect(a.getAttribute("rel")).toContain("noopener");
    const first = screen.getByRole("region", { name: "Open now" });
    expect(note.compareDocumentPosition(first) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();   // the line sits above the cards it describes
    expect(document.querySelector(".ipo-asof")!.textContent).toContain("GMP: InvestorGain (unofficial)");
  });
  it("no GMP on screen: no line, and the bottom line does not name a GMP source", () => {
    st.data = [noGmp];
    render(<IpoPage />, { wrapper: MemoryRouter });
    expect(screen.queryByTestId("gmp-note")).toBeNull();
    expect(document.querySelector(".ipo-asof")!.textContent).not.toContain("GMP");
  });
});
