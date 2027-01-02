// @vitest-environment jsdom
// #899 (22 Dec 2026): a December company's statements (ABB's live answer of 16 Nov 2026, years named as the server now names them: the year to
// Dec 2025 is FY25) and a September company's ratio history show "year to <month year>" under each year; a March company shows nothing extra.
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { cleanup, render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router";
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import stand from "./__fixtures__/abb-financials-standalone.json";
import type { Financials, Ratios } from "../lib/api";

vi.mock("../lib/auth", () => { const auth = () => ({ showcase: [], user: null }); return { useAuth: auth, useAuthMaybe: auth }; });
vi.mock("../lib/ui", async (orig) => ({ ...(await orig<typeof import("../lib/ui")>()), useUI: () => ({ plan: "basic", has: () => true, upgrade: () => undefined, toast: () => undefined }), useThemeKey: () => "light" }));
import { FinancialsSection } from "./Sections";
import { HistoryTable } from "./Sections3";
import { resetReportView } from "../lib/reportView";

beforeEach(() => {
  resetReportView();
  vi.stubGlobal("fetch", vi.fn(async () => new Response("{}", { status: 404, headers: { "Content-Type": "application/json" } })));
  globalThis.ResizeObserver = globalThis.ResizeObserver || class { observe() {} unobserve() {} disconnect() {} } as unknown as typeof ResizeObserver;
  window.matchMedia = window.matchMedia || ((() => ({ matches: false, addEventListener() {}, removeEventListener() {}, addListener() {}, removeListener() {} })) as unknown as typeof window.matchMedia);
});
afterEach(() => { cleanup(); vi.unstubAllGlobals(); });

const renamed = (f: Financials): Financials => {
  const re = (t: Financials["yearly"]["pl"]) => ({ ...t, periods: (t.periodEnds || []).map((e) => `FY${String(e).slice(2, 4)}`) });
  return { ...f, yearly: { pl: re(f.yearly.pl), bs: re(f.yearly.bs), cf: re(f.yearly.cf) } };
};

describe("year ends shown beside a non-March year", () => {
  it("a December company's statement table names each year's end, and the section says how its years are named", () => {
    render(<QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}>
      <MemoryRouter><FinancialsSection f={renamed(stand as unknown as Financials)} /></MemoryRouter></QueryClientProvider>);
    expect(screen.getAllByRole("columnheader").map((h) => h.textContent)).toContain("FY25");
    expect(screen.getAllByText("year to Dec 2025").length).toBeGreaterThan(0);   // on each of the three statements
    expect(screen.getAllByText("year to Dec 2018").length).toBeGreaterThan(0);
    expect(screen.getByText("This company's financial year ends in December, not March: each year is named by the year it ends in (FY25 is the year to Dec 2025).")).toBeTruthy();
  });

  it("a September company's ratio history names each year's end; a March company's shows nothing extra", () => {
    const r = JSON.parse(readFileSync(join(__dirname, "../../public/demo/RELIANCE/ratios.json"), "utf8")) as Ratios;
    const { unmount } = render(<HistoryTable r={r} profile={{ sector: "Energy", industry: "Refineries" }} />);
    expect(screen.queryByText(/^year to /)).toBeNull();
    unmount();
    const n = r.history.periods.length;
    const sep: Ratios = { ...r, history: { ...r.history, periods: r.history.periods.map((_, i) => `FY${26 - n + 1 + i}`), periodEnds: r.history.periods.map((_, i) => `20${26 - n + 1 + i}-09-30`) } };
    render(<HistoryTable r={sep} profile={{ sector: "Energy", industry: "Refineries" }} />);
    expect(screen.getByText("year to Sep 2026")).toBeTruthy();
  });
});
