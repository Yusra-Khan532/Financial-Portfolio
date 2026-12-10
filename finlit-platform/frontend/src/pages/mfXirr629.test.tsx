// @vitest-environment jsdom
// Task #629 (team, 8 Dec 2026): "we need to have xirr calculator here and whenever user clicks on add and he/she adds the information then xirr shall be
// calculated automatically as this is a self calculated thing and it shall calcualte in background and show the value just like in other platforms".
// The MF portfolio draws the server's XIRR: a fourth figure in the FUNDS card (the account picked) and a column in Your funds; a dash with its reason when
// there is none; "Working out…" while a change is saved; the new figure after Add (the add's read of the list) and after an edit of a buy. The Equity and
// ETF pages' money box keeps its three figures.
import { cleanup, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { MemoryRouter } from "react-router";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import type { Holding, Line, MfPortfolio, Summary } from "../lib/mfPortfolio";

const st = vi.hoisted(() => ({ server: null as unknown, next: null as unknown, sends: [] as { method: string; path: string; body: unknown }[], gets: 0 }));
vi.mock("../lib/api", async (orig) => ({
  ...(await orig<typeof import("../lib/api")>()),
  apiGet: vi.fn(async (path: string) => {
    if (path === "/api/me/mf-portfolio") { st.gets++; return st.server; }
    if (path === "/api/me/mf-portfolio/book") return { portfolios: [] };
    return new Promise(() => {});
  }),
  apiSend: vi.fn(async (method: string, path: string, body: unknown) => {
    if (!path.startsWith("/api/me/mf-portfolio")) return {};                // the visit counter and the like
    st.sends.push({ method, path, body }); if (st.next) st.server = st.next; return { status: "saved", id: "h2", merged: false };
  }),
}));
vi.mock("../lib/mfPortfolio", async (orig) => ({ ...(await orig<typeof import("../lib/mfPortfolio")>()), useMfSpread: () => ({ data: undefined, isPending: false, isError: false, error: null }) }));
vi.mock("../lib/ui", () => ({ useUI: () => ({ toast: vi.fn(), plan: "gold", upgrade: vi.fn(), has: () => true }), TIER: { basic: { n: "Basic", ic: "sprout", tc: "--t-basic" }, silver: { n: "Silver", ic: "medal", tc: "--t-silver" }, gold: { n: "Gold", ic: "crown", tc: "--t-gold" } } }));
vi.mock("../lib/title", () => ({ useDocTitle: () => undefined }));
vi.mock("../lib/auth", async (orig) => ({ ...(await orig<typeof import("../lib/auth")>()), useAuth: () => ({ user: { id: 1 } }) }));
import { MfPortfolioPage } from "./MfPortfolio";
import { PlanOptionDialog, groupFunds, type FundHit } from "../mf/pack/MfAdd";
import { XIRR_SHORT, shortSpan, summaryLine, xirrText } from "../mf/pack/MfXirr";
import { TopMoney } from "../portfolio/kit/TopMoney";
import { moneyOf } from "../lib/ledger";

const buy = (id: string, units: number, invested: number | null, boughtOn: string | null): Line => ({ id, units, invested, boughtOn, pf: "main", side: "buy" });
const H = (id: string, code: number, name: string, nav: number, lines: Line[], x: Partial<Holding> = {}): Holding => ({
  id, code, folio: "", units: lines.reduce((a, l) => a + l.units, 0), lots: [], lines, name, amc: "Alpha Mutual Fund", plan: "Direct", option: "Growth",
  category: "Equity Scheme - Large Cap Fund", categoryLabel: "Large Cap", active: true, nav, navDate: "2026-12-09", navStale: false, navNote: null,
  change: { abs: 0.1, pct: 0.1, since: "2026-12-08" }, invested: null, investedWhy: null, current: null, currentWhy: null, gain: null, gainPct: null, gainWhy: null,
  xirr: null, xirrWhy: null, xirrKind: "cagr", xirrCode: null, xirrDays: null,
  returns: { r1y: 5, r3y: 12, r5y: 14, asOf: "2026-12-09", why: null }, ter: 0.5, terDate: null, terWhy: null, aum: 100, aumAsOf: null, aumWhy: null, weight: null, weightWhy: null,
  score: { locked: false, final: null, label: null, status: null, reason: null, runDate: null, parts: null, inherited: null }, ...x,
});
const SUM = (x: Partial<Summary>): Summary => ({ funds: 1, valued: 1, withCost: 1, gainFunds: 1, invested: null, current: null, gain: null, gainPct: null, navFrom: null, navTo: null, notes: [],
  xirr: null, xirrFunds: 0, xirrOf: 1, xirrWhy: null, xirrCode: null, xirrDays: null, score: { locked: false, value: null, label: null, why: null }, ...x });
const LIST = (holdings: Holding[], summary: Summary) => ({ plan: "gold", scoreLocked: false, limit: 500, count: holdings.length, dataDate: "2026-12-09", holdings, sold: [], summary,
  allocation: { byCategory: [], byAmc: [] }, concentration: { level: null, text: "", top1Pct: null, top3Pct: null }, disclaimer: "", scoreDisclaimer: "" }) as unknown as MfPortfolio;

const ALPHA = H("a1", 1, "Alpha Bluechip Fund - Direct Plan - Growth", 150, [buy("l1", 100, 10000, "2023-12-09")], { xirr: 14.67, xirrKind: "cagr", xirrDays: 1096 });
const BETA = H("b2", 2, "Beta Flexi Cap Fund - Direct Plan - Growth", 120, [buy("l2", 50, 5000, "2026-08-09")], { xirr: 9.84, xirrKind: "cagr", xirrDays: 122 });
const BEFORE = LIST([ALPHA], SUM({ xirr: 14.67, xirrFunds: 1, xirrOf: 1, xirrDays: 1096 }));
const AFTER_ADD = LIST([ALPHA, BETA], SUM({ funds: 2, valued: 2, withCost: 2, xirr: 12.31, xirrFunds: 2, xirrOf: 2, xirrDays: 1096 }));

let qc: QueryClient;
beforeEach(() => { st.server = BEFORE; st.next = null; st.sends = []; st.gets = 0; qc = new QueryClient({ defaultOptions: { queries: { retry: false } } }); vi.stubGlobal("ResizeObserver", class { observe() {} unobserve() {} disconnect() {} }); });
afterEach(cleanup);
const show = (extra?: React.ReactNode) => render(<QueryClientProvider client={qc}><MemoryRouter initialEntries={["/mf-portfolio"]}><MfPortfolioPage />{extra}</MemoryRouter></QueryClientProvider>);
const tile = () => screen.getByTestId("mf-xirr");
const cellOf = (name: RegExp) => within(screen.getAllByRole("row").find((r) => name.test(r.textContent || "") && r.querySelector("[data-testid=mf-xirr-cell]"))!).getByTestId("mf-xirr-cell");

describe("task #629: the XIRR on the MF portfolio", () => {
  it("shows the XIRR beside Invested, Today and Gain or loss in the FUNDS card, labelled plainly, with one decimal", async () => {
    show();
    await waitFor(() => expect(tile().textContent).toContain("14.7%"));
    const sub = tile().closest(".ptk-sub3")!;
    expect(sub.classList.contains("ptk-sub4")).toBe(true);
    expect([...sub.querySelectorAll(":scope > div > .ptk-k")].map((k) => k.firstChild!.textContent)).toEqual(["Invested", "Today", "Gain or loss", "XIRR"]);
    expect(tile().textContent).toMatch(/XIRR.*14\.7%a yearly return on your dated buys$/);
    expect(tile().querySelector("b")!.className).toBe("x-up");
    expect(screen.getByRole("button", { name: "About XIRR" })).toBeTruthy();
  });

  it("shows each fund's XIRR in Your funds, after Gain or loss, with a heading that says what it is", async () => {
    show();
    await waitFor(() => expect(cellOf(/Alpha Bluechip/).textContent).toBe("14.7%a year"));
    expect(screen.getByRole("columnheader", { name: /XIRR/ }).textContent).toMatch(/^XIRR.*a year, on your dated buys$/);
    const heads = [...document.querySelectorAll(".mff-t thead tr:last-child th")].map((t) => t.querySelector("button")?.textContent);
    expect(heads.slice(8, 11)).toEqual(["%", "XIRR", "Score"]);
  });

  it("adding a fund with its units, buy NAV and date brings back the new XIRR with the list, with no button to press", async () => {
    const hit: FundHit = { code: 2, name: "Beta Flexi Cap Fund", amc: "Beta Mutual Fund", category: "Flexi Cap Fund", plan: "Direct", option: "Growth", active: true, navDate: "2026-12-09" };
    show(<PlanOptionDialog g={groupFunds([hit])[0]} pf="main" onClose={() => undefined} onDone={() => undefined} />);
    await waitFor(() => expect(tile().textContent).toContain("14.7%"));
    expect(screen.getByText(/With all three, FinLit works out the fund’s XIRR \(a yearly return on your dated buys\) as soon as you add it\./)).toBeTruthy();
    st.next = AFTER_ADD;                                                       // what the server answers once the fund is stored
    fireEvent.change(screen.getByLabelText(/Quantity/), { target: { value: "50" } });
    fireEvent.change(screen.getByLabelText(/Average buy NAV/), { target: { value: "100" } });
    fireEvent.change(screen.getByLabelText(/Bought on/), { target: { value: "2026-08-09" } });
    const before = st.gets;
    fireEvent.click(screen.getByRole("button", { name: "Add fund" }));
    await waitFor(() => expect(tile().textContent).toContain("12.3%"));
    expect(st.sends[0]).toEqual({ method: "POST", path: "/api/me/mf-portfolio", body: { code: 2, units: "50", avgCost: "100", boughtOn: "2026-08-09", pf: "main" } });
    expect(st.gets).toBeGreaterThan(before);                                    // the list was read again by itself
    await waitFor(() => expect(cellOf(/Beta Flexi Cap/).textContent).toBe("9.8%annualised from 4 months"));
  });

  it("an edit of a buy says Working out… while it is saved, then shows the figure the server worked out", async () => {
    show();
    await waitFor(() => expect(tile().textContent).toContain("14.7%"));
    st.next = LIST([{ ...ALPHA, lines: [buy("l1", 120, 10000, "2023-12-09")], xirr: 21.5 }], SUM({ xirr: 21.5, xirrFunds: 1, xirrOf: 1, xirrDays: 1096 }));
    fireEvent.click(screen.getByRole("button", { name: /^Show the 1 buy of/ }));
    fireEvent.change(screen.getByRole("spinbutton", { name: /^Units in this buy of/ }), { target: { value: "120" } });
    await waitFor(() => expect(tile().textContent).toContain("Working out your change…"));
    expect(cellOf(/Alpha Bluechip/).textContent).toBe("Working out…");
    await waitFor(() => expect(tile().textContent).toContain("21.5%"), { timeout: 4000 });
    await waitFor(() => expect(tile().textContent).not.toContain("Working out"));
    expect(st.sends.at(-1)!.method).toBe("PUT");
  });

  it("no XIRR: a dash with the server's reason in the card, and a dash with a short reason in each row (the full one read out)", async () => {
    st.server = LIST([
      H("c3", 3, "Gamma Small Cap Fund - Direct Plan - Growth", 60, [buy("l3", 10, 500, null)], { xirrCode: "no_date", xirrWhy: "Add the date of this buy to see the XIRR." }),
      H("d4", 4, "Delta Liquid Fund - Direct Plan - Growth", 60, [], { followed: true, xirrCode: "no_units", xirrWhy: "No units were added for this fund, so its value is not worked out." }),
      H("e5", 5, "Epsilon Value Fund - Direct Plan - Growth", 60, [buy("l5", 10, 500, "2026-12-07")], { xirrCode: "short", xirrWhy: "The first buy is under a week before the latest NAV: too short a time for a yearly rate." }),
    ], SUM({ funds: 3, xirr: null, xirrFunds: 0, xirrOf: 2, xirrCode: "mixed", xirrWhy: "No fund has every buy dated and priced, with a NAV, yet: add the dates and buy NAVs to see the XIRR." }));
    show();
    await waitFor(() => expect(tile().querySelector("b")!.textContent).toBe("−"));
    expect(tile().textContent).toContain("No fund has every buy dated and priced, with a NAV, yet: add the dates and buy NAVs to see the XIRR.");
    expect(tile().querySelector("b")!.className).toBe("");
    const gamma = cellOf(/Gamma Small Cap/);
    expect(gamma.textContent).toBe("−add buy datesNo XIRR: Add the date of this buy to see the XIRR.");
    expect(gamma.querySelector(".mfx-none")!.getAttribute("title")).toBe("Add the date of this buy to see the XIRR.");
    expect(gamma.querySelector(".sr-only")).toBeTruthy();
    expect(cellOf(/Delta Liquid/).textContent).toMatch(/^−add units/);
    expect(cellOf(/Epsilon Value/).textContent).toMatch(/^−under a week/);
  });

  it("says when the card's XIRR covers only some funds, and when it is annualised from under a year", () => {
    expect(summaryLine({ xirr: 11.2, xirrWhy: null, xirrFunds: 2, xirrOf: 3, xirrDays: 800 })).toBe("a yearly return on the dated buys of 2 of 3 funds");
    expect(summaryLine({ xirr: 11.2, xirrWhy: null, xirrFunds: 1, xirrOf: 1, xirrDays: 150 })).toBe("a yearly return on your dated buys · annualised from 4 months");
    expect(summaryLine({ xirr: null, xirrWhy: "Add the date of each buy to see the XIRR.", xirrFunds: 0, xirrOf: 1 })).toBe("Add the date of each buy to see the XIRR.");
  });

  it("formats en-IN with one decimal and a minus sign only below zero; short spans in weeks or months", () => {
    expect(xirrText(14.67)).toBe("14.7%");
    expect(xirrText(-4.04)).toBe("−4.0%");
    expect(xirrText(1234.56)).toBe("1,234.6%");
    expect(xirrText(null)).toBe("−");
    expect(shortSpan(400)).toBeNull();
    expect(shortSpan(9)).toBe("annualised from 1 week");
    expect(shortSpan(40)).toBe("annualised from 5 weeks");
    expect(shortSpan(200)).toBe("annualised from 6 months");
    expect(Object.keys(XIRR_SHORT)).toEqual(expect.arrayContaining(["no_units", "no_nav", "no_date", "no_price", "future", "nothing_paid", "short", "no_fit"]));
  });

  it("the Equity and ETF pages' money box (no XIRR given) keeps its three figures", () => {
    const t = moneyOf([], "all", () => null, () => null);
    render(<TopMoney t={t} all={[]} noun={["ETF", "ETFs"]} pick={{ list: [], cur: "all", onPick: () => undefined, figs: () => ({ n: 0, now: 0, withQty: 0, gainPct: null }), noun: ["ETF", "ETFs"] }}
      onAddQty={() => undefined} onAddPf={() => undefined} onRename={() => null} onRemove={() => undefined} />);
    const sub = document.querySelector(".ptk-sub3")!;
    expect(sub.classList.contains("ptk-sub4")).toBe(false);
    expect(sub.children).toHaveLength(3);
    expect(document.body.textContent).not.toMatch(/XIRR/);
  });
});
