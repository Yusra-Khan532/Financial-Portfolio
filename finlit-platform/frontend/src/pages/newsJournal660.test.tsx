// @vitest-environment jsdom
// Task #660 (28-d1): the News Journal's "Live from the exchanges" list showed all 10 rows (about 1,100 px); it shows the newest 5 and "Show 5 more".
import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router";
import { afterEach, describe, expect, it, vi } from "vitest";

const rows = Array.from({ length: 10 }, (_, i) => ({ id: i + 1, kind: "news", title: `Filing ${i + 1}`, symbol: "SBIN", company: "State Bank Of India", date: "2026-12-16", link: null, source: "NSE" }));
vi.mock("../lib/feed", async (orig) => ({ ...(await orig<typeof import("../lib/feed")>()), useFeed: () => ({ data: rows, isLoading: false, isError: false }) }));
vi.mock("../lib/dashboard", () => ({ filingLine: (x: { title: string }) => x.title }));
import { LiveFeed, LIVE_FIRST } from "./NewsJournal";

afterEach(cleanup);

describe("28-d1: the live list", () => {
  it("shows 5, then all on Show 5 more, and back on Show fewer", () => {
    const { container } = render(<MemoryRouter><LiveFeed /></MemoryRouter>);
    expect(LIVE_FIRST).toBe(5);
    expect(container.querySelectorAll(".nj-live-l li")).toHaveLength(5);
    const more = screen.getByRole("button", { name: "Show 5 more" });
    expect(more.getAttribute("aria-expanded")).toBe("false");
    fireEvent.click(more);
    expect(container.querySelectorAll(".nj-live-l li")).toHaveLength(10);
    fireEvent.click(screen.getByRole("button", { name: "Show fewer" }));
    expect(container.querySelectorAll(".nj-live-l li")).toHaveLength(5);
    expect(screen.getByRole("link", { name: "All news & filings →" })).toBeTruthy();
  });
});
