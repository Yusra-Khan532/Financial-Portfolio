// @vitest-environment jsdom
// Task #660 (E23): after a hung page file and a reload, Stress Lab's company list stayed on "Loading…" for ever. The quick-picks call now gives up after
// PICKS_WAIT_MS and the list says it did not load, with Try again; the plain "appear here once ready" line stays for a list that loaded empty.
import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter } from "react-router";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { afterEach, describe, expect, it, vi } from "vitest";

const st = vi.hoisted(() => ({ calls: 0, aborters: [] as AbortController[], answer: false }));
vi.mock("../lib/ui", () => ({ useUI: () => ({ has: () => true, upgrade: vi.fn(), toast: vi.fn() }), TIER: { gold: { n: "Gold" }, silver: { n: "Silver" } } }));
vi.mock("../components/PageHeader", () => ({ PageHeader: () => <header /> }));
vi.mock("../components/SearchFilters", () => ({ useIndexFilter: () => ({ search: () => [], idx: { data: null } }) }));
vi.mock("../lib/screener", () => ({ useUniverse: () => ({ data: { rows: [] } }) }));
vi.mock("../components/CoLogo", () => ({ CoLogo: () => null }));
vi.mock("../lib/api", async (orig) => ({ ...(await orig<typeof import("../lib/api")>()), apiGet: vi.fn((path: string, init?: RequestInit) => {
  if (!path.endsWith("/quick-picks")) return new Promise(() => {});
  st.calls++;
  if (st.answer) return Promise.resolve({ picks: [{ symbol: "TCS", name: "Tata Consultancy Services Ltd" }] });
  // the server never answers: only the page's own time limit ends the call, as a hung request did in the report
  return new Promise((_, reject) => init?.signal?.addEventListener("abort", () => reject(new DOMException("timed out", "TimeoutError"))));
}) }));
import { StressLabIndexPage } from "./StressLab";
import { OutlookPicker } from "../components/OutlookPicker";

const realTimeout = AbortSignal.timeout;
afterEach(() => { cleanup(); AbortSignal.timeout = realTimeout; st.calls = 0; st.aborters = []; st.answer = false; });
const wrap = (ui: React.ReactNode) => render(<QueryClientProvider client={new QueryClient()}><MemoryRouter>{ui}</MemoryRouter></QueryClientProvider>);

describe("Stress Lab quick picks never stay on Loading… (task #660 E23)", () => {
  it("a quick-picks call that never answers is given up and the list says so, with Try again that asks again", async () => {
    const waits: number[] = [];
    AbortSignal.timeout = (ms: number) => { waits.push(ms); const c = new AbortController(); st.aborters.push(c); return c.signal; };
    wrap(<StressLabIndexPage />);
    expect(await screen.findByText("Loading…")).toBeTruthy();
    expect(waits).toEqual([15_000]);                                   // the call carries the time limit
    st.aborters[0].abort();                                            // the limit passes
    expect(await screen.findByText(/Quick picks did not load\. Search for a company above, or/)).toBeTruthy();
    expect(screen.queryByText("Loading…")).toBeNull();
    expect(screen.queryByText(/appear here once company pages are ready/)).toBeNull();
    st.answer = true;
    fireEvent.click(screen.getByRole("button", { name: "try again" }));
    await waitFor(() => expect(st.calls).toBe(2));
    expect(await screen.findByText("Tata Consultancy Services")).toBeTruthy();
    expect(screen.queryByText(/did not load/)).toBeNull();
  });
  it("a list that loaded empty keeps its own line, with no Try again", () => {
    wrap(<OutlookPicker intro base="/research/stress-lab" picks={[]} recents={false} />);
    expect(screen.getByText("Quick picks appear here once company pages are ready. Search for a company above.")).toBeTruthy();
    expect(screen.queryByRole("button", { name: "try again" })).toBeNull();
  });
});
