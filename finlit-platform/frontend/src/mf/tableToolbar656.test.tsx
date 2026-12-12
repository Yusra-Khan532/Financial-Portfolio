// @vitest-environment jsdom
// Task #656 (FinLit MF, ETF and SIP Pulse change list, 12 Dec 2026), "New layout, top to bottom", item 6: "Table toolbar and table. Sort dropdown on
// the left; Columns and full-screen on the right. Table at full width, with a # column numbering rows 1, 2, 3."
import { cleanup, render } from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { MemoryRouter } from "react-router";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { EMPTY_QUERY, type FundRow } from "../lib/mf";
import { UIProvider } from "../lib/ui";
import { FundTable } from "./FundTable";

vi.mock("../lib/auth", async (orig) => ({ ...(await orig<typeof import("../lib/auth")>()),
  useAuth: () => ({ ready: true, user: null, plan: "basic", limits: {}, isAdmin: false, seesAll: false, showcase: [], prismReportsPerDay: null, refresh: async () => {}, signOut: async () => {} }) }));

beforeEach(() => { vi.stubGlobal("ResizeObserver", class { observe() {} unobserve() {} disconnect() {} }); vi.stubGlobal("fetch", vi.fn(async () => new Response(JSON.stringify({ items: [] }), { status: 200, headers: { "content-type": "application/json" } }))); });
afterEach(() => { cleanup(); vi.unstubAllGlobals(); });

const row = (code: number) => ({ code, name: `Scheme ${code}`, amc: "PPFAS Mutual Fund", category: "Equity Scheme - Flexi Cap Fund", plan: "Direct", option: "Growth", optionClass: "Growth",
  nav: 97.05, navDate: "2026-12-08", change: null, active: true, r1y: 2.37, noReturns: null, aum: 147064 }) as unknown as FundRow;
const table = (start?: number) => render(<MemoryRouter><QueryClientProvider client={new QueryClient()}><UIProvider>
  <FundTable rows={[row(1), row(2), row(3)]} cols={["aum"]} q={EMPTY_QUERY} onSort={() => {}} picked={[]} onPick={() => {}} start={start} />
</UIProvider></QueryClientProvider></MemoryRouter>).container;

describe("task #656: the table numbers its rows and its toolbar has Sort on the left", () => {
  it("rows read 1, 2, 3 under a # heading, inside the frozen Scheme cell so the number stays in view while the table slides", () => {
    const c = table(0);
    expect([...c.querySelectorAll("tbody th.mf-name .mf-rn")].map((e) => e.textContent)).toEqual(["1", "2", "3"]);
    expect(c.querySelector("thead th.fp-l .mf-rnh")?.textContent).toBe("#");
  });
  it("page 2 of 50 a page carries on from 51; a table drawn without a start (the wishlist, the ready list, elsewhere) has no numbers", () => {
    expect([...table(50).querySelectorAll(".mf-rn")].map((e) => e.textContent)).toEqual(["51", "52", "53"]);
    cleanup();
    const c = table();
    expect(c.querySelector(".mf-rn")).toBeNull();
    expect(c.querySelector(".mf-rnh")).toBeNull();
  });
  it("the list passes its page start, and Sort sits inside the table card's toolbar line, on the left, with Columns and enlarge on the right", () => {
    const page = readFileSync(resolve(__dirname, "../pages/Funds.tsx"), "utf8");
    expect(page).toContain("start={(d.page - 1) * d.size}");
    expect(page).toMatch(/<div className="card mf-tablecard">\s*<div className="mf-tbar">[\s\S]*?<ColumnPicker[\s\S]*?<div className="mf-tbar-sort"><SortPills /);
    expect(page.match(/<SortPills /g)?.length).toBe(1);   // no longer above the card as well
    const css = readFileSync(resolve(__dirname, "../styles/funds656.css"), "utf8");
    expect(css).toMatch(/\.mf-tablecard > \.mf-tbar-sort \{ position: absolute; top: 8px; left: 10px;/);
    expect(css).toMatch(/max-width: 760px\) \{ \.mf-list \.mf-tablecard > \.mf-tbar-sort \{ position: static; padding: 44px/);
  });
});
