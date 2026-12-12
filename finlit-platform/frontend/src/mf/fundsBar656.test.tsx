// @vitest-environment jsdom
// Task #656 (FinLit MF, ETF and SIP Pulse change list, 12 Dec 2026), Mutual funds page (/funds), "2. Move filters to the top": "The current left panel
// holds Search, Frequently visited funds, Fund type, Fund house, Plan, Option, Return range and Status; all of them move into the bar." The page's
// row per "Filters per page": quick screens ELSS, Large-Cap, Flexi Cap, Small-Cap, Money Market, Corporate Bonds; filter row Search, Fund type, Fund house,
// Plan, Option, Return range; More filters Status, Risk-o-meter, Fund size, Expense ratio, Fund age (and Score range, Gold). "State in the URL".
// "1. White fade on the right side of the table ... Keep it narrow (about 24 px) and match the card background, not white."
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { MemoryRouter } from "react-router";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { EMPTY_QUERY, PAGE_DEFAULTS, listPath, parseQuery, queryToParams, type FundFilters, type ListQuery } from "../lib/mf";
import { FundsBar } from "./FundsBar";
import { UIProvider } from "../lib/ui";

vi.mock("../lib/auth", async (orig) => ({ ...(await orig<typeof import("../lib/auth")>()),
  useAuth: () => ({ ready: true, user: null, plan: "basic", limits: {}, isAdmin: false, seesAll: false, showcase: [], prismReportsPerDay: null, refresh: async () => {}, signOut: async () => {} }) }));

const read = (f: string) => readFileSync(join(__dirname, "..", f), "utf8");
const FILTERS = {
  categories: [
    { name: "Equity Scheme - ELSS", group: "Equity Schemes", type: "Open Ended", tab: "equity", key: "elss", label: "ELSS", active: 120, total: 130, growth: 60, direct: 30, regular: 30 },
    { name: "Debt Scheme - Money Market Fund", group: "Debt Schemes", type: "Open Ended", tab: "debt", key: "money-market", label: "Money Market", active: 50, total: 55, growth: 20, direct: 10, regular: 10 },
  ],
  amcs: [{ name: "HDFC Mutual Fund", active: 100, total: 110 }], plans: [], options: [], totals: { schemes: 185, active: 170, withHistory: 90 },
  dataDate: "2026-12-11", updatedAt: null, source: "AMFI", disclaimer: "",
} as unknown as FundFilters;
beforeEach(() => { localStorage.clear(); vi.stubGlobal("matchMedia", (q: string) => ({ matches: false, media: q, addEventListener() {}, removeEventListener() {} })); });
afterEach(() => { cleanup(); vi.unstubAllGlobals(); });

function draw(q: ListQuery, set = vi.fn(), canScore = false) {
  const qc = new QueryClient({ defaultOptions: { queries: { retry: false, enabled: false } } });
  render(<QueryClientProvider client={qc}><MemoryRouter><UIProvider><FundsBar q={q} set={set} text={q.q} setText={() => undefined} filters={FILTERS} subs={[]} loading={false} total={142} canScore={canScore}
    onReset={() => undefined} atStart={false} onScore={() => undefined} /></UIProvider></MemoryRouter></QueryClientProvider>);
  return set;
}

describe("task #656: /funds filters in the bar above the table", () => {
  it("the page has the bar and no left filter panel", () => {
    const page = read("pages/Funds.tsx");
    expect(page).toContain("<FundsBar ");
    expect(page).not.toMatch(/<aside className="mf-side"/);
    expect(page).not.toContain("finlit-mf-filters");
  });

  it("quick screens: the six frequently visited categories as one row of chips with What are these?", () => {
    draw({ ...PAGE_DEFAULTS });
    const row = screen.getByRole("group", { name: "Quick screens" });
    const chips = [...row.querySelectorAll(".mf-freq-b")].map((b) => b.textContent);
    expect(chips).toHaveLength(6);
    expect(chips.join(" ")).toMatch(/ELSS.*Large.Cap.*Flexi Cap.*Small.Cap.*Money Market.*Corporate Bond/);
    expect(row.textContent).toContain("What are these?");
  });

  it("the filter row: Search, Fund type (with counts), Fund house, Plan, Option (Growth · IDCW · All), Return range, then More filters, Reset, Hide filters", () => {
    const set = draw({ ...PAGE_DEFAULTS });
    expect(screen.getByRole("search", { name: "Search schemes" })).toBeTruthy();
    fireEvent.click(screen.getByRole("button", { name: /Fund type/ }));
    expect(screen.getByRole("radio", { name: /Equity/ }).closest("label")!.textContent).toMatch(/Equity130/);
    fireEvent.click(screen.getByRole("radio", { name: /Debt/ }));
    expect(set).toHaveBeenCalledWith(expect.objectContaining({ tab: "debt", cats: null }));
    expect(screen.getByText("Fund house")).toBeTruthy();
    expect([...screen.getByRole("group", { name: "Plan" }).querySelectorAll("button")].map((b) => b.textContent)).toEqual(["Direct", "Regular", "All"]);
    expect([...screen.getByRole("group", { name: "Option" }).querySelectorAll("button")].map((b) => b.textContent)).toEqual(["Growth", "IDCW", "All"]);
    expect(screen.getByRole("button", { name: /Return range/ })).toBeTruthy();
    for (const b of [/More filters/, /^Reset$/, /Hide filters/]) expect(screen.getByRole("button", { name: b })).toBeTruthy();
  });

  it("More filters: Status with counts, Fund size, Expense ratio, Fund age, the score (Gold), and Risk-o-meter named as not available", () => {
    draw({ ...PAGE_DEFAULTS });
    fireEvent.click(screen.getByRole("button", { name: /More filters/ }));
    const more = screen.getByRole("group", { name: "More filters" });
    expect(more.textContent).toMatch(/Still publishing170.*Stopped15.*All185/);
    for (const t of ["Fund size", "Expense ratio", "Fund age", "Mutual Fund Score", "Risk-o-meter"]) expect(more.textContent).toContain(t);
    expect(more.textContent).toContain("A Gold filter");
    expect(more.textContent).toContain("AMFI's files carry no risk-o-meter");
  });

  it("each filter in use is a removable pill, with the match count", () => {
    const set = draw({ ...PAGE_DEFAULTS, tab: "equity", cats: ["elss"], plan: "Direct", minter: "", maxter: "1", status: "active" });
    const pills = [...document.querySelectorAll(".fb-pill")].map((p) => p.textContent);
    expect(pills).toEqual(["ELSS (Tax Savings)✕", "Plan: Direct✕", "Status: Still publishing✕", "Expense ratio: up to 1%✕"]);
    fireEvent.click(screen.getByRole("button", { name: "Remove Plan: Direct" }));
    expect(set).toHaveBeenCalledWith({ plan: "" });
    expect(screen.getByRole("status").textContent).toBe("142 schemes match");
  });
});

describe("task #656: the new filters live in the page address and reach the API", () => {
  it("fund size, expense ratio, fund age and score round-trip through the address and go to the API as rng / sc", () => {
    const q = parseQuery(new URLSearchParams("minaum=500&maxter=1.2&minage=5&minsc=70"));
    expect([q.minaum, q.maxter, q.minage, q.minsc]).toEqual(["500", "1.2", "5", "70"]);
    expect(queryToParams(q).toString()).toBe("minaum=500&maxter=1.2&minage=5&minsc=70");
    const api = new URL("http://x" + listPath(q));
    expect(api.searchParams.getAll("rng")).toEqual(["aum:500:", "ter::1.2", "age:5:"]);
    expect(api.searchParams.get("sc")).toBe("total:70:");
    expect(parseQuery(new URLSearchParams("minsc=140")).minsc).toBe("");   // a score is 0 to 100
    expect(queryToParams({ ...EMPTY_QUERY, option: "All" }).toString()).toBe("");
  });
});

describe("task #656: the right-edge fade", () => {
  it("is about 24 px, never fully hides a figure, and shows only while more columns are to the right", () => {
    const css = read("styles/funds656.css");
    expect(css).toMatch(/\.mf-tw\.has-more \{[^}]*black calc\(100% - 24px\), color-mix\(in srgb, black 35%, transparent\)/);
    expect(read("components/HScroll.tsx")).toContain('(max > 4 && pos < max - 1 ? " has-more" : "")');
  });
});
