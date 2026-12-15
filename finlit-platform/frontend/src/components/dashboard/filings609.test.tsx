// @vitest-environment jsdom
// Task #609 (team, 7 Dec 2026, /dashboard): "2nd image shows the current state of ipo and news in dashboard make it like the first image so that people
// understand what is being shown by score make proper alignment". Before: Filings and news was a half-width list with a bare score ("0.00", no word,
// no key) beside nothing or beside the Results today / IPO stack. After: the first image: the full row, a key for the score, a table with Company /
// Update, Sentiment and Time, the score as an arrow, the number and its word; Results today and IPO open now side by side above it.
import { readFileSync } from "node:fs";
import { afterEach, describe, expect, it, vi } from "vitest";
import { cleanup, render, screen, within } from "@testing-library/react";
import { MemoryRouter } from "react-router";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { WIDGETS, to609, normaliseLayout, DASH_V } from "../../lib/prefs";
import { cellsOf } from "../../pages/Dashboard";
import { bandOf } from "../../lib/sentiment";

vi.mock("../../lib/feed", async (orig) => ({ ...(await orig<typeof import("../../lib/feed")>()), useFeed: () => ({ isLoading: false, isError: false, data: [
  { id: "a", kind: "news", symbol: "SWIGGY", company: "Swiggy Ltd", date: new Date().toISOString().slice(0, 10), title: "News Verification", description: "News Verification: clarification sought", category: "Other", link: null, sentiment: { score: 0.72, band: "clearly_positive" } },
  { id: "b", kind: "news", symbol: "ONGC", company: "ONGC", date: new Date().toISOString().slice(0, 10), title: "Cessation", description: "Cessation of the Chairman", category: "Other", link: null, sentiment: { score: -0.36, band: "negative" } },
  { id: "c", kind: "news", symbol: "RAYMOND", company: "Raymond", date: new Date().toISOString().slice(0, 10), title: "Press release", description: "A press release", category: "Other", link: null, sentiment: { score: 0, band: "neutral" } },
  { id: "d", kind: "news", symbol: "NIITLTD", company: "NIIT", date: new Date().toISOString().slice(0, 10), title: "General update", description: "General update", category: "Other", link: null, sentiment: null, notScored: { why: "no_document" } },
] }) }));
const { Filings } = await import("./NewsBlocks");

const read = (p: string) => readFileSync(new URL(p, import.meta.url), "utf8");
const css = read("../../styles/filings609.css");
afterEach(cleanup);
const show = () => render(<QueryClientProvider client={new QueryClient()}><MemoryRouter><Filings symbols={[]} /></MemoryRouter></QueryClientProvider>);

describe("task #609: Filings and news as the team's first picture", () => {
  it("a key says what the score is and what each colour means, with the site's own band edges", () => {
    show();
    const key = screen.getByRole("note", { name: "Sentiment score key" });
    expect(key.textContent).toContain("Sentiment score: AI score from −1 to +1");
    expect(key.textContent).toContain("Positive (≥ +0.10)");
    expect(key.textContent).toContain("Neutral (−0.10 to +0.10)");
    expect(key.textContent).toContain("Negative (≤ −0.10)");
    // the key's edges are the bands the chips are coloured by (lib/sentiment bandOf)
    expect(bandOf(0.1)).toBe("positive"); expect(bandOf(0.0999)).toBe("neutral"); expect(bandOf(-0.0999)).toBe("neutral"); expect(bandOf(-0.1)).toBe("negative");
  });
  it("a table with the three columns of the picture, one row a filing", () => {
    show();
    const t = screen.getByRole("table");
    expect(within(t).getAllByRole("columnheader").map((h) => h.textContent?.trim())).toEqual(["Company / Update", "Sentiment", "Time"]);
    expect(within(t).getAllByRole("row")).toHaveLength(1 + 4);
    expect(screen.getByText("Exchange filings, press releases and key updates")).toBeTruthy();
  });
  it("the score shows its word beside the number (no bare 0.00), and an item not read yet a dash", () => {
    show();
    const rows = within(screen.getByRole("table")).getAllByRole("row").slice(1);
    expect(rows[0].textContent).toMatch(/\+0\.72Clearly positive/);
    expect(rows[1].textContent).toMatch(/−0\.36Negative/);
    expect(rows[2].textContent).toMatch(/0\.00Neutral/);
    expect(rows[3].querySelector(".dsh-ft-none")?.textContent).toBe("—");
    // task #736: the dash says the real reason, no longer "Not read yet" for every item without a score
    expect(rows[3].querySelector(".dsh-ft-none")?.getAttribute("title")).toMatch(/^The exchange published only a subject line, with no document attached/);
  });
  it("each score carries its direction arrow: up for positive, a dash for neutral, down for negative", () => {
    expect(css).toMatch(/\.dsh-ft \.snt-positive b::before, \.dsh-ft \.snt-clearly_positive b::before \{ content: "▲"; \}/);
    expect(css).toMatch(/\.dsh-ft \.snt-neutral b::before \{ content: "–"; \}/);
    expect(css).toMatch(/\.dsh-ft \.snt-negative b::before, \.dsh-ft \.snt-clearly_negative b::before \{ content: "▼"; \}/);
  });
  it("Filings and news takes the full row by default; a layout saved before moves once from half to full, nothing else changes", () => {
    expect(WIDGETS.find((w) => w.id === "filings")!.size).toBe("full");
    expect(DASH_V).toBe(3);
    const saved = normaliseLayout([{ id: "mystocks", on: true, size: "full" }, { id: "filings", on: true, size: "half" }, { id: "ipos", on: false, size: "full" }]);
    const moved = to609(saved);
    expect(moved.find((w) => w.id === "filings")!.size).toBe("full");
    expect(moved.map((w) => w.id)).toEqual(saved.map((w) => w.id));
    expect(moved.find((w) => w.id === "ipos")).toEqual({ id: "ipos", on: false, size: "full" });
    expect(to609([{ id: "filings", on: true, size: "third" }])[0].size).toBe("third");   // a width the member chose stays
  });
  it("beside a full-width Filings, Results today and IPO open now are two halves of one row; beside a half-width Filings, the stack as before", () => {
    const blocks = (fs: "full" | "half") => [{ id: "resultstoday", on: true, size: "full" as const }, { id: "filings", on: true, size: fs }, { id: "ipos", on: true, size: "full" as const }];
    expect(cellsOf(blocks("full")).map((c) => [c.key, c.size])).toEqual([["resultstoday", "half"], ["ipos", "half"], ["filings", "full"]]);
    expect(cellsOf(blocks("half")).map((c) => [c.key, c.size])).toEqual([["stack", "half"], ["filings", "half"]]);
  });
  it("the site's table fills (a sticky painted first column, the dark zebra) do not paint this table's cells on a phone", () => {
    expect(css).toMatch(/\.dsh-ft th, \.dsh-ft td \{ position: static; background: none; \}/);
    expect(css).toMatch(/:root \.dsh \.dsh-ft tbody tr:nth-child\(n\) > td \{ background-image: none; \}/);
  });
});
