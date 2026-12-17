// @vitest-environment jsdom
// Task #660 (UI/UX pack of 13 Dec 2026, SW-28 / A1d, SW-2, 01-1): "One shared LoadState: skeleton; after 10 s 'Taking longer than usual.' + Retry;
// on error 'Couldn't load this.' + Retry; never 0/empty when the call failed." Before this, a wait had no end: the Dashboard cards, the portfolios,
// Discover and Superinvestors stayed on "Loading…" or the logo while the server answered 503/524 (the queries kept retrying for minutes).
import { act, cleanup, fireEvent, render, screen } from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { LoadFailed, LoadState, SLOW_MS, Waiting } from "./LoadState";
import { PageLoading } from "./LogoLoader";

const src = (f: string) => readFileSync(resolve(__dirname, "..", f), "utf8");

describe("task #660 (SW-28): a wait that runs long says so and offers Retry", () => {
  beforeEach(() => { vi.useFakeTimers(); });
  afterEach(() => { cleanup(); vi.useRealTimers(); });

  it("a waiting line adds 'Taking longer than usual.' and Retry after 10 s, not before", () => {
    const retry = vi.fn();
    render(<Waiting className="fd-wnone" retry={retry}>Loading the chart…</Waiting>);
    expect(screen.getByText("Loading the chart…")).toBeTruthy();
    act(() => { vi.advanceTimersByTime(SLOW_MS - 100); });
    expect(screen.queryByText(/Taking longer than usual/)).toBeNull();
    act(() => { vi.advanceTimersByTime(200); });
    expect(screen.getByText(/Taking longer than usual\./)).toBeTruthy();
    fireEvent.click(screen.getByRole("button", { name: "Retry" }));
    expect(retry).toHaveBeenCalledTimes(1);
    // the press is answered, and the clock starts over: no second Retry until another 10 s have passed
    expect(screen.getByText("Trying again…")).toBeTruthy();
    expect(screen.queryByRole("button", { name: "Retry" })).toBeNull();
    act(() => { vi.advanceTimersByTime(SLOW_MS + 10); });
    expect(screen.getByRole("button", { name: "Retry" })).toBeTruthy();
  });

  it("the page and section loader (the logo) says the same after 10 s, and Retry asks again for what is still waiting", () => {
    const client = new QueryClient();
    const refetch = vi.spyOn(client, "refetchQueries").mockResolvedValue(undefined);
    void client.prefetchQuery({ queryKey: ["slow"], queryFn: () => new Promise(() => {}) });   // never answers, like a 524
    render(<QueryClientProvider client={client}><PageLoading label="Loading the page" /></QueryClientProvider>);
    act(() => { vi.advanceTimersByTime(SLOW_MS + 10); });
    expect(screen.getByText(/Taking longer than usual\./)).toBeTruthy();
    fireEvent.click(screen.getByRole("button", { name: "Retry" }));
    expect(refetch).toHaveBeenCalledTimes(1);
    client.clear();
  });
});

describe("task #660 (SW-28): a failed call is never shown as 0 or empty", () => {
  afterEach(() => { cleanup(); });
  it("LoadState: waiting, failed ('Couldn't load this.' + Retry, no content), and the content", () => {
    const refetch = vi.fn();
    const view = (q: { data?: number[]; isError?: boolean }) => <LoadState q={{ ...q, refetch }}>{(rows) => <p>{rows.length} rows</p>}</LoadState>;
    const { rerender } = render(view({}));
    expect(screen.getByText("Loading…")).toBeTruthy();
    rerender(view({ isError: true }));
    expect(screen.getByText(/Couldn't load this\./)).toBeTruthy();
    expect(screen.queryByText(/rows/)).toBeNull();          // never "0 rows"
    fireEvent.click(screen.getByRole("button", { name: "Retry" }));
    expect(refetch).toHaveBeenCalledTimes(1);
    rerender(view({ data: [1, 2, 3] }));
    expect(screen.getByText("3 rows")).toBeTruthy();
  });
  it("LoadFailed names what did not load when asked", () => {
    render(<LoadFailed what="your funds" retry={() => {}} />);
    expect(screen.getByText(/Couldn't load your funds\./)).toBeTruthy();
  });
});

describe("task #660 (SW-28): where it is used", () => {
  it("the Dashboard's waits and failures, the portfolios, Discover and Superinvestors", () => {
    for (const f of ["Alerts", "Flows", "Funds", "Global", "Heat", "Income", "Market", "News", "Sectors", "Week"]) {   // task #748: Learn and Screens are no longer sections
      const s = src(`components/dashboard/fd/${f}.tsx`);
      expect(s, f).toMatch(/from "\.\.\/\.\.\/LoadState"/);
      expect(s, f).not.toMatch(/<p className="fd-wnone">Loading[^<]*<\/p>/);           // no bare waiting line left
      expect(s, f).not.toContain("could not be loaded. Try again in a moment.");        // a failure offers Retry instead
    }
    for (const f of ["MfPortfolio", "EtfPortfolio", "Superinvestors"]) expect(src(`pages/${f}.tsx`), f).toMatch(/<Waiting[ >]/);
    expect(src("components/discover/v715/Shell.tsx"), "Discover (task #715)").toMatch(/<Waiting[ >]/);
  });
});
