// @vitest-environment jsdom
// Task #473: the section on a fund's page reads "Other plans and similar funds", shows five rows (Same AMC and Different AMC marked), each with fund name,
// plan and option, AMC, NAV, NAV date and a Compare button into the site's compare, then the wide "View all plans and similar funds" button. Blanks say why.
import { cleanup, render, screen, within } from "@testing-library/react";
import { MemoryRouter } from "react-router";
import { afterEach, describe, expect, it, vi } from "vitest";
import type { FundDetail } from "../lib/mf";
import type { SimItem, Similar } from "../lib/mfSimilar";

const state = vi.hoisted(() => ({ v: { data: null as unknown, loading: false, failed: false, retry: () => {} } }));
vi.mock("../lib/mfSimilar", async (orig) => ({ ...(await orig<typeof import("../lib/mfSimilar")>()), useSimilar: () => state.v }));
import { makeBasis } from "../lib/mfSimilar";
import { SimilarFunds } from "./SimilarFunds";
import { viewRows } from "../pages/FundSimilar";

afterEach(cleanup);
const D = { code: 122639, name: "Parag Parikh Flexi Cap Fund", amc: "PPFAS Mutual Fund", category: "Equity Scheme - Flexi Cap Fund", plan: "Direct", optionClass: "Growth", option: "Growth", family: [] } as unknown as FundDetail;
const it_ = (o: Partial<SimItem>): SimItem => ({ code: 1, name: "F", amc: "A Mutual Fund", plan: "Direct", option: "Growth", optionClass: "Growth", category: D.category, nav: 10, navDate: "2026-11-27",
  active: true, aum: 100, aumAsOf: null, r1y: null, r3y: null, noReturns: null, rel: "different", kind: "similar", dist: 0, ...o });
const SAME = [it_({ code: 122640, name: D.name, amc: D.amc, plan: "Regular", rel: "same", kind: "plan" }), it_({ code: 153964, name: D.name, amc: D.amc, option: "Monthly IDCW Payout", optionClass: "IDCW", rel: "same", kind: "plan" }),
  it_({ code: 153965, name: D.name, amc: D.amc, plan: "Regular", option: "Monthly IDCW Payout", optionClass: "IDCW", rel: "same", kind: "plan", nav: null, navDate: null })];
const DIFF = [it_({ code: 118955, name: "HDFC Flexi Cap Fund", amc: "HDFC Mutual Fund", nav: 2410.362 }), it_({ code: 112090, name: "Kotak Flexicap Fund", amc: "Kotak Mahindra Mutual Fund" }), it_({ code: 3, name: "Third" })];
const data = (same: SimItem[], diff: SimItem[]): Similar => ({ same, diff, basis: makeBasis(D, 147064, []), truncated: false });
const show = () => render(<MemoryRouter><SimilarFunds d={D} /></MemoryRouter>);

describe("Other plans and similar funds", () => {
  it("is renamed, and shows only five rows: three Same AMC, two Different AMC", () => {
    state.v = { ...state.v, data: data(SAME, DIFF) };
    show();
    expect(screen.getByRole("heading", { level: 3 }).textContent).toContain("Other plans and similar funds");
    expect(screen.queryByText("Other plans and options of this fund")).toBeNull();
    const rows = screen.getAllByRole("row").slice(1);
    expect(rows).toHaveLength(5);
    expect(rows.map((r) => r.querySelector(".fsim-rel")!.textContent)).toEqual(["Same AMC", "Same AMC", "Same AMC", "Different AMC", "Different AMC"]);
    expect(screen.queryByText("Top 5")).toBeNull();   // task #542 R3: no TOP 5 badge on fund pages
    expect(document.querySelector(".fsim-top")).toBeNull();
  });
  it("each row: fund name, plan and option, AMC, NAV, NAV date and Compare into the site's compare", () => {
    state.v = { ...state.v, data: data(SAME, DIFF) };
    show();
    const r = screen.getAllByRole("row")[4];
    expect(within(r).getByRole("link", { name: "HDFC Flexi Cap Fund" }).getAttribute("href")).toBe("/funds/118955");
    expect(r.textContent).toContain("Direct · Growth");
    expect(r.textContent).toContain("HDFC Mutual Fund");
    expect(r.textContent).toContain("₹2,410.362");
    expect(r.textContent).toContain("27 Nov 2026");
    expect(within(r).getByRole("link", { name: /^Compare Parag Parikh Flexi Cap Fund with HDFC Flexi Cap Fund/ }).getAttribute("href")).toBe("/funds/compare?ids=122639,118955");
  });
  it("a missing NAV says why", () => {
    state.v = { ...state.v, data: data(SAME, DIFF) };
    show();
    expect(screen.getByLabelText("No figure. No NAV on file for this scheme")).toBeTruthy();
    expect(screen.getByLabelText("No figure. No NAV date on file")).toBeTruthy();
  });
  it("the wide button opens the full list with filters", () => {
    state.v = { ...state.v, data: data(SAME, DIFF) };
    show();
    const cta = screen.getByRole("link", { name: /View all plans and similar funds/ });
    expect(cta.getAttribute("href")).toBe("/funds/122639/similar");
    expect(cta.textContent).toContain("See the complete list with filters (AMC, plan type, option and more).");
  });
  it("the (i) explains how the rows are chosen, and an empty Different AMC side says why", () => {
    state.v = { ...state.v, data: data(SAME, []) };
    show();
    expect(screen.getByRole("button", { name: /closest in fund size/ })).toBeTruthy();
    expect(screen.getByText("No fund from another fund house in Flexi Cap has this plan and option and is still publishing a NAV.")).toBeTruthy();
  });
  it("loading shows placeholders; a failure keeps this fund's plans and offers to try again", () => {
    state.v = { ...state.v, data: null, loading: true };
    show();
    expect(screen.getByLabelText("Loading other plans and similar funds")).toBeTruthy();
    cleanup();
    state.v = { ...state.v, data: data(SAME, []), loading: false, failed: true };
    show();
    expect(screen.getAllByRole("row")).toHaveLength(4);
    expect(screen.getByRole("button", { name: "Try again" })).toBeTruthy();
    state.v = { ...state.v, failed: false };
  });
});

describe("the full list's filters and order", () => {
  const all = [...SAME, ...DIFF.map((r, i) => ({ ...r, aum: [500, 50, null][i], r3y: [12, null, 15][i] }))];
  const f = { rel: "", amc: "", plan: "", opt: "", q: "", sort: "" as const, dir: "desc" as const };
  it("filters by Same or Different AMC, AMC, plan, option and name", () => {
    expect(viewRows(all, { ...f, rel: "same" }, 1).every((r) => r.rel === "same")).toBe(true);
    expect(viewRows(all, { ...f, rel: "different" }, 1)).toHaveLength(3);
    expect(viewRows(all, { ...f, amc: "HDFC Mutual Fund" }, 1).map((r) => r.code)).toEqual([118955]);
    expect(viewRows(all, { ...f, plan: "Regular" }, 1).map((r) => r.code)).toEqual([122640, 153965]);
    expect(viewRows(all, { ...f, opt: "IDCW" }, 1).map((r) => r.code)).toEqual([153964, 153965]);
    expect(viewRows(all, { ...f, q: "kotak" }, 1).map((r) => r.code)).toEqual([112090]);
  });
  it("sorts by a column, blanks always last", () => {
    expect(viewRows(all, { ...f, sort: "r3y", dir: "desc" }, 1).slice(0, 2).map((r) => r.code)).toEqual([3, 118955]);
    expect(viewRows(all, { ...f, sort: "r3y", dir: "asc" }, 1).slice(0, 2).map((r) => r.code)).toEqual([118955, 3]);
    expect(viewRows(all, { ...f, sort: "aum", dir: "desc" }, 1)[0].code).toBe(118955);
    expect(viewRows(all, f, 1).map((r) => r.code)).toEqual(all.map((r) => r.code));   // no sort: the given order (this fund's plans first)
  });
});
