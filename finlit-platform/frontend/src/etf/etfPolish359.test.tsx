// @vitest-environment jsdom
// Task #359 (team, 23 Nov 2026), the ETF page: (1) named just "ETFs"; (2) Hide filters inside the Filters box (Show filters in the toolbar as before);
// (3) the panel's scrollbar inside the rounded box; (4) the toolbar band, which read as a black strip, a card like the rest.
// Task #656 replaced the panel and the toolbar with the shared filter bar above the table; (2) to (4) now check the bar.
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { cleanup, fireEvent, render, screen, within } from "@testing-library/react";
import { MemoryRouter } from "react-router";
import { afterEach, describe, expect, it, vi } from "vitest";
import type { EtfList as ListOut } from "../lib/etf";

vi.mock("../lib/title", () => ({ useDocTitle: () => undefined }));
vi.mock("../components/PageHeader", () => ({ PageHeader: ({ title }: { title: string }) => <h1>{title}</h1> }));
const LIST: ListOut = { items: [], total: 0, universe: 359, hotCount: 0, offset: 0, limit: 40, excluded: 0, categories: [], groups: [{ key: "equity", label: "Equity", count: 261 }], asOf: "2026-11-20", updatedAt: "2026-11-20T17:00:00Z", source: "AMFI", disclaimer: "Information only." };
vi.mock("../lib/etf", async (orig) => ({ ...(await orig<typeof import("../lib/etf")>()), useEtfList: () => ({ data: LIST, isLoading: false, isError: false, isFetching: false, refetch: () => undefined }) }));
import { EtfListPage } from "./List";

const css = readFileSync(join(__dirname, "../styles/task359.css"), "utf8");
afterEach(() => { cleanup(); try { localStorage.clear(); } catch { /* jsdom */ } });
const open = () => render(<MemoryRouter><EtfListPage /></MemoryRouter>);

describe("task #359: the ETF page", () => {
  it("is named just ETFs", () => { open(); expect(screen.getByRole("heading", { level: 1 }).textContent).toBe("ETFs"); });
  // task #656: the Filters box is now the shared filter bar above the table; Hide filters is in it and folds it to one line (no slim column any more)
  it("has Hide filters inside the filter bar (task #656), folding it to one Filters line", () => {
    open();
    const bar = document.getElementById("fbar-etfs")!;
    const hide = within(bar).getByRole("button", { name: "Hide filters" });
    expect(document.querySelector(".etf-tools .etf-ftog, .etf-showf")).toBeNull();
    fireEvent.click(hide);
    expect(document.getElementById("fbar-etfs")!.classList.contains("fb-min")).toBe(true);
    expect(within(document.getElementById("fbar-etfs")!).getByRole("button", { name: /^Filters \(0\)/ })).toBeTruthy();
  });
  it("task #656: no side panel to scroll and no toolbar band; the filters are one card above the table and Columns sits on the count line", () => {
    open();
    expect(document.getElementById("etf-filters")).toBeNull();
    expect(document.querySelector(".etf-tools")).toBeNull();
    expect(document.querySelector(".fbar .fb-row")).toBeTruthy();
    expect(document.querySelector(".etf-countrow .etf-colwrap")).toBeTruthy();
    expect(css).toContain(".etf-list .etf-side-in::-webkit-scrollbar");   // the old rules stay in their file (loaded, scoped to classes no longer drawn)
  });
});
