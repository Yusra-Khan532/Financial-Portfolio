// @vitest-environment jsdom
// Task #656 (F, "Data freshness and validation rules"): a return the nightly fund check could not work out again from the stored NAVs is hidden on the
// list ("Hide the cell, list in report"), and the cell says why; an expense ratio that is not published shows — with "Not published yet".
import { cleanup, render } from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { MemoryRouter } from "react-router";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { EMPTY_QUERY, type FundRow } from "../lib/mf";
import { COLUMNS, whyBlank, type EtfItem } from "../lib/etf";
import { UIProvider } from "../lib/ui";
import { FundTable } from "./FundTable";

vi.mock("../lib/auth", async (orig) => ({ ...(await orig<typeof import("../lib/auth")>()),
  useAuth: () => ({ ready: true, user: null, plan: "basic", limits: {}, isAdmin: false, seesAll: false, showcase: [], prismReportsPerDay: null, refresh: async () => {}, signOut: async () => {} }) }));
beforeEach(() => { vi.stubGlobal("ResizeObserver", class { observe() {} unobserve() {} disconnect() {} }); vi.stubGlobal("fetch", vi.fn(async () => new Response(JSON.stringify({ items: [] }), { status: 200, headers: { "content-type": "application/json" } }))); });
afterEach(() => { cleanup(); vi.unstubAllGlobals(); });

const WHY = "Held back: worked out again from the stored NAVs, this return did not match, so it is being checked (the nightly fund check).";
const row = (code: number, over: Partial<FundRow> = {}) => ({ code, name: `ZZ Flexi Cap Fund ${code}`, amc: "ZZ Mutual Fund", category: "Equity Scheme - Flexi Cap Fund", plan: "Direct", option: "Growth", optionClass: "Growth",
  nav: 97.05, navDate: "2026-12-08", change: null, active: true, r1y: 12.5, r3y: 14.2, r5y: 16.1, noReturns: null, ter: 0.6, ...over }) as unknown as FundRow;
const table = (rows: FundRow[]) => render(<MemoryRouter><QueryClientProvider client={new QueryClient()}><UIProvider>
  <FundTable rows={rows} cols={["r1y", "r3y", "ter"]} q={EMPTY_QUERY} onSort={() => {}} picked={[]} onPick={() => {}} wish={{ has: () => false, toggle: () => {} }} />
</UIProvider></QueryClientProvider></MemoryRouter>);

describe("the list hides a held-back return and says why", () => {
  it("the held cell is blank with the check's reason; the others show", () => {
    const { container } = table([row(1, { r1y: null, retHeld: ["r1y"], retHeldWhy: WHY }), row(2)]);
    const [held, fine] = Array.from(container.querySelectorAll("tbody tr"));
    expect(held.innerHTML).toContain("Held back: worked out again from the stored NAVs");
    expect(held.textContent).toContain("14.2");
    expect(held.textContent).not.toContain("12.5");
    expect(fine.textContent).toContain("12.5");
    expect(fine.innerHTML).not.toContain("Held back");
  });

  it("a missing expense ratio is a dash with “Not published yet”, on the fund list and the ETF list", () => {
    const { container } = table([row(3, { ter: null })]);
    expect(container.querySelector('[aria-label="No expense ratio"]')!.getAttribute("title")).toMatch(/^Not published yet/);
    const ter = COLUMNS.find((c) => c.key === "ter")!;
    expect(whyBlank({ ter: null, why: {} } as unknown as EtfItem, ter)).toMatch(/^Not published yet/);
    expect(whyBlank({ ter: null, why: { ter: "Not published yet. Not found in AMFI's list of schemes." } } as unknown as EtfItem, ter)).toBe("Not published yet. Not found in AMFI's list of schemes.");
  });
});
