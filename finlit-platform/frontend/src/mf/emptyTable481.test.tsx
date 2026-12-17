// @vitest-environment jsdom
// Task #481 (team, 29 Nov 2026, /funds?amc=360+ONE+Mutual+Fund&option=Other&plan=Regular: "the column is missing out here the borders are missing").
// When no scheme matches, the list used to be a loose box with a faint dashed edge and no table. Now the table keeps its card (solid edge), its
// Columns button and its column names, and the reason sits under the head. The same for "Tick at least one category" and an empty wishlist.
import { cleanup, render, screen } from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { MemoryRouter } from "react-router";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { EMPTY_QUERY, type ColId } from "../lib/mf";
import { UIProvider } from "../lib/ui";
import { FundTable } from "./FundTable";
// task #660 part S: a heading now holds its i (an "i" button) and, for a phone, an aria-hidden short word; the heading's name is the rest
const headText = (th: Element) => { const c = th.cloneNode(true) as Element; c.querySelectorAll(".info, [aria-hidden=true]").forEach((x) => x.remove()); return c.textContent!; };

vi.mock("../lib/auth", async (orig) => ({ ...(await orig<typeof import("../lib/auth")>()),
  useAuth: () => ({ ready: true, user: null, plan: "basic", limits: {}, isAdmin: false, seesAll: false, showcase: [], prismReportsPerDay: null, refresh: async () => {}, signOut: async () => {} }) }));

const src = (f: string) => readFileSync(resolve(process.cwd(), "src", f), "utf8");
const COLS: ColId[] = ["category", "score", "nav", "r1y", "r3y", "r5y", "aum"];
const fetchMock = vi.fn(async () => new Response(JSON.stringify({ items: [] }), { status: 200, headers: { "content-type": "application/json" } }));
beforeEach(() => { vi.stubGlobal("ResizeObserver", class { observe() {} unobserve() {} disconnect() {} }); vi.stubGlobal("fetch", fetchMock); fetchMock.mockClear(); });
afterEach(() => { cleanup(); vi.unstubAllGlobals(); });
const draw = () => render(
  <MemoryRouter><QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}><UIProvider>
    <FundTable rows={[]} cols={COLS} q={EMPTY_QUERY} onSort={() => {}} picked={[]} onPick={() => {}} empty={<div className="mf-empty"><b>No schemes match.</b><p>Try fewer filters.</p></div>} />
  </UIProvider></QueryClientProvider></MemoryRouter>);

describe("#481 an empty Mutual funds list keeps its columns and its edges", () => {
  it("the column names are still there (Scheme, Category, Mutual Fund Score, NAV, the returns), with the Returns group heading", () => {
    const { container } = draw();
    // task #624 MF-11: the first row holds Scheme and the columns outside a group (each over both rows) and the Returns heading over its three
    // columns; the second row holds those three
    const [top, sub] = [...container.querySelectorAll("thead tr")].map((r) => [...r.querySelectorAll("th")].map((t) => headText(t).trim()));
    expect(top.slice(0, 5)).toEqual(["Scheme", "Category", "Mutual Fund Score", "NAV", "Returns"]);
    expect(sub).toEqual(["1 year", "3 yrs p.a.", "5 yrs p.a."]);
    expect(container.querySelector(".mf-retgrp")!.textContent).toBe("Returns");
    expect(container.querySelector<HTMLTableCellElement>(".mf-retgrp")!.colSpan).toBe(3);
    expect(container.querySelectorAll("tbody tr")).toHaveLength(0);
  });
  it("the reason is said under the head, as a status, and no score note or score request is made for an empty list", () => {
    const { container } = draw();
    expect(screen.getByRole("status").textContent).toContain("No schemes match.");
    expect(container.querySelector('[data-testid="plan-note"]')).toBeNull();
    expect(fetchMock.mock.calls.some((c) => String((c as unknown[])[0]).includes("/api/mf/scores"))).toBe(false);
  });
  it("the Mutual funds page draws every empty list (no match, no category ticked, empty wishlist) inside the table card, not the dashed pm-empty box", () => {
    const page = src("pages/Funds.tsx");
    for (const w of ["No schemes match.", "Tick at least one category.", "Your wishlist is empty."]) expect(page).not.toMatch(new RegExp("pm-empty[^\"]*\"><b>" + w.replace(".", "\\.")));
    expect(page.match(/emptyTable\(/g)!.length).toBe(3);   // its three uses
    expect(page).toMatch(/<div className="card mf-tablecard mf-tableempty">[\s\S]*?<ColumnPicker[\s\S]*?<FundTable rows=\{\[\]\}[^>]*empty=\{words\}/);
    for (const w of ["No schemes match.", "Tick at least one category.", "Your wishlist is empty."]) expect(page).toMatch(new RegExp("emptyTable\\(<div className=\"mf-empty[^\"]*\"><b>" + w.replace(".", "\\.")));
  });
});
