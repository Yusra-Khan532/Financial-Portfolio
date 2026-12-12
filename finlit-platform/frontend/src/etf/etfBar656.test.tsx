// @vitest-environment jsdom
// Task #656 (FinLit MF, ETF and SIP Pulse change list, 12 Dec 2026), ETFs, "Filters move to the top bar": "Move both into the top bar: Type becomes the
// quick screen chips, Category a multi-select dropdown with counts. The search box … stays as the wide search in the filter row." Filters per page for
// ETFs: quick Equity, Gold, Silver, Debt, International, Liquid; row Search, Type, Category, Fund house; More: Expense ratio, Traded a day, 1-year return,
// Premium to NAV. Hide filters kept.
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { cleanup, fireEvent, render, screen, within } from "@testing-library/react";
import { MemoryRouter, useLocation } from "react-router";
import { afterEach, describe, expect, it, vi } from "vitest";
import { DEFAULT_STATE, activeFilters, apiQuery, parseState, toParams, type EtfList as ListOut, type ListState } from "../lib/etf";
import { quickOn, withQuick } from "./EtfBar";

vi.mock("../lib/title", () => ({ useDocTitle: () => undefined }));
vi.mock("../components/PageHeader", () => ({ PageHeader: ({ title }: { title: string }) => <h1>{title}</h1> }));
const LIST: ListOut = {
  items: [], total: 12, universe: 368, hotCount: 0, offset: 0, limit: 40, excluded: 0,
  categories: [{ key: "factor", label: "Factor / strategy", group: "equity", count: 57 }, { key: "gold", label: "Gold", group: "gold", count: 26 },
    { key: "liquid", label: "Liquid / overnight", group: "debt", count: 20 }, { key: "hybrid", label: "Equity and debt blend", group: "hybrid", count: 1 }],
  groups: [{ key: "equity", label: "Equity", count: 268 }, { key: "gold", label: "Gold", count: 26 }, { key: "silver", label: "Silver", count: 20 }, { key: "debt", label: "Debt", count: 40 },
    { key: "international", label: "International", count: 6 }, { key: "hybrid", label: "Blend", count: 1 }],
  fundHouses: [{ name: "DSP", count: 25 }, { name: "Nippon India", count: 24 }],
  asOf: "2026-12-11", updatedAt: "2026-12-11T17:00:00Z", source: "AMFI", disclaimer: "Information only.",
};
vi.mock("../lib/etf", async (orig) => ({ ...(await orig<typeof import("../lib/etf")>()), useEtfList: () => ({ data: LIST, isLoading: false, isError: false, isFetching: false, refetch: () => undefined }) }));
import { EtfListPage } from "./List";

afterEach(() => { cleanup(); try { localStorage.clear(); } catch { /* jsdom */ } });
function Where() { return <output data-testid="where">{useLocation().search}</output>; }
const open = (at = "/etfs") => render(<MemoryRouter initialEntries={[at]}><EtfListPage /><Where /></MemoryRouter>);
const where = () => decodeURIComponent(screen.getByTestId("where").textContent!);
const bar = () => document.getElementById("fbar-etfs")!;
const S = (o: Partial<ListState>): ListState => ({ ...DEFAULT_STATE, ...o });

describe("task #656: the /etfs quick screens", () => {
  it("one row: Equity, Gold, Silver, Debt, International, Liquid, each with how many are listed, and What are these?", () => {
    open();
    const row = within(bar()).getByRole("group", { name: "Quick screens" });
    const chips = [...row.querySelectorAll<HTMLButtonElement>(".fb-qc")];
    expect(chips.map((b) => b.firstChild!.textContent)).toEqual(["Equity", "Gold", "Silver", "Debt", "International", "Liquid"]);
    expect(chips.map((b) => b.querySelector("small")!.textContent)).toEqual(["268", "26", "20", "40", "6", "20"]);
    fireEvent.click(within(row).getByRole("button", { name: "What are these?" }));
    expect(bar().querySelector(".fb-qinfo")!.textContent).toMatch(/Liquid is a category of the Debt type/);
  });
  it("a type chip asks for that type; Liquid asks for the Liquid / overnight category; one chip at a time; the chip on turns off", () => {
    open();
    fireEvent.click(screen.getByRole("button", { name: /^Gold\s*26/ }));
    expect(where()).toContain("asset=gold");
    expect(screen.getByRole("button", { name: /^Gold\s*26/ }).getAttribute("aria-pressed")).toBe("true");
    fireEvent.click(screen.getByRole("button", { name: /^Liquid\s*20/ }));
    expect(where()).toContain("category=liquid"); expect(where()).not.toContain("asset=");
    expect(screen.getByRole("button", { name: /^Liquid\s*20/ }).getAttribute("aria-pressed")).toBe("true");
    expect(screen.getByRole("button", { name: /^Gold\s*26/ }).getAttribute("aria-pressed")).toBe("false");
    fireEvent.click(screen.getByRole("button", { name: /^Liquid\s*20/ }));
    expect(where()).not.toContain("category=");
  });
  it("the rules: a type keeps the categories picked (they narrow it), Liquid replaces them; several types turn no chip on", () => {
    expect(quickOn(S({ asset: ["gold"] }))).toBe("gold");
    expect(quickOn(S({ category: ["liquid"] }))).toBe("liquid");
    expect(quickOn(S({ asset: ["gold", "silver"] }))).toBe("");
    expect(quickOn(S({ asset: ["hybrid"] }))).toBe("");                                 // Blend is in the Type drop-down, not a chip
    expect(withQuick(S({ category: ["factor"] }), "equity")).toEqual({ asset: ["equity"], category: ["factor"] });
    expect(withQuick(S({ category: ["liquid"] }), "equity")).toEqual({ asset: ["equity"], category: [] });
    expect(withQuick(S({ asset: ["gold"], category: ["factor"] }), "liquid")).toEqual({ asset: [], category: ["liquid"] });
    expect(withQuick(S({ asset: ["gold"] }), "gold")).toEqual({ asset: [] });
  });
});

describe("task #656: the /etfs filter row", () => {
  it("Search (the wide box), Type, Category and Fund house, then More filters, Reset and Hide filters", () => {
    open();
    const row = bar().querySelector(".fb-row")!;
    expect(within(row as HTMLElement).getByRole("search", { name: "Search ETFs" })).toBeTruthy();
    expect(within(row as HTMLElement).getByRole("searchbox", { name: "Search ETFs by name, symbol, fund house or ISIN" })).toBeTruthy();
    expect([...row.querySelectorAll(".fb-dbtn .fb-dl")].map((x) => x.textContent)).toEqual(["Type", "Category"]);
    expect(within(row as HTMLElement).getByRole("button", { name: /Fund house/ })).toBeTruthy();
    expect([...row.querySelectorAll(".fb-acts > button")].map((b) => b.textContent!.trim())).toEqual(["+ More filters", "Reset", "Hide filters"]);
  });
  it("Type lists every type with its count, Blend too, and takes several", () => {
    open();
    fireEvent.click(screen.getByRole("button", { name: /^Type/ }));
    const pop = bar().querySelector(".fb-pop") as HTMLElement;
    expect([...pop.querySelectorAll(".fb-o")].map((o) => o.textContent)).toEqual(["Equity268", "Gold26", "Silver20", "Debt40", "International6", "Blend1"]);
    fireEvent.click(within(pop).getByRole("checkbox", { name: /Gold/ }));
    fireEvent.click(within(bar().querySelector(".fb-pop") as HTMLElement).getByRole("checkbox", { name: /Silver/ }));
    expect(where()).toContain("asset=gold,silver");
  });
  it("Category is a multi-select with counts and a search box", () => {
    open();
    fireEvent.click(screen.getByRole("button", { name: /^Category/ }));
    const pop = bar().querySelector(".fb-pop.wide") as HTMLElement;
    expect([...pop.querySelectorAll(".fb-o")].map((o) => o.textContent)).toEqual(["Factor / strategy57", "Gold26", "Liquid / overnight20", "Equity and debt blend1"]);
    fireEvent.change(within(pop).getByRole("searchbox", { name: "Search categories" }), { target: { value: "liq" } });
    expect([...pop.querySelectorAll(".fb-o")].map((o) => o.textContent)).toEqual(["Liquid / overnight20"]);
    fireEvent.click(within(pop).getByRole("checkbox", { name: /Liquid/ }));
    fireEvent.change(within(bar().querySelector(".fb-pop.wide") as HTMLElement).getByRole("searchbox", { name: "Search categories" }), { target: { value: "" } });
    fireEvent.click(within(bar().querySelector(".fb-pop.wide") as HTMLElement).getByRole("checkbox", { name: /Factor/ }));
    expect(where()).toContain("category=liquid,factor");
  });
  it("Fund house lists each fund house with its number of ETFs; picking one asks the API for it", () => {
    open();
    fireEvent.click(within(bar()).getByRole("button", { name: /Fund house/ }));
    expect(screen.getByRole("option", { name: /DSP/ }).textContent).toContain("25");
    fireEvent.mouseDown(screen.getByRole("option", { name: /Nippon India/ }));   // the menu picks on mouse down (Pick)
    expect(new URLSearchParams(where()).get("house")).toBe("Nippon India");
    expect(within(bar()).getByRole("button", { name: "Remove Fund house: Nippon India" })).toBeTruthy();
  });
});

describe("task #656: the /etfs More filters", () => {
  it("Expense ratio, Traded a day, 1-year return, Premium to NAV, and the 5-year return the list already had", () => {
    open();
    fireEvent.click(within(bar()).getByRole("button", { name: /More filters/ }));
    const more = within(bar()).getByRole("group", { name: "More filters" });
    expect([...more.querySelectorAll("fieldset.fb-range > legend")].map((l) => l.textContent)).toEqual([
      "Expense ratio (% a year)", "Traded a day (₹ Cr)", "1-year price return (%)", "Premium to NAV (%)", "5-year price return (total) (%)"]);
    expect(more.textContent).toMatch(/An ETF with no figure for a chosen range is left out, and counted under the table/);
  });
  it("a range goes into the address and a pill; the pill's ✕ clears it", () => {
    open();
    fireEvent.click(within(bar()).getByRole("button", { name: /More filters/ }));
    const traded = screen.getByRole("textbox", { name: "Traded a day, at least" });
    fireEvent.change(traded, { target: { value: "5" } }); fireEvent.blur(traded);
    expect(where()).toContain("turnoverMin=5");
    const ter = screen.getByRole("textbox", { name: "Expense ratio, at most" });
    fireEvent.change(ter, { target: { value: "0.2" } }); fireEvent.blur(ter);
    expect(where()).toContain("terMax=0.2");
    expect(within(bar()).getByRole("button", { name: "Remove Traded a day: ₹5 Cr or more" })).toBeTruthy();
    fireEvent.click(within(bar()).getByRole("button", { name: "Remove Expense ratio: up to 0.2%" }));
    expect(where()).not.toContain("terMax");
  });
  it("an address with filters shows each as a pill, and the bar's count", () => {
    open("/etfs?asset=gold&category=gold&house=DSP&premiumMin=-1&premiumMax=1&ret1yMin=10");
    const pills = [...bar().querySelectorAll(".fb-pill")].map((p) => p.textContent!.replace("✕", ""));
    expect(pills).toEqual(["Type: Gold", "Gold", "Fund house: DSP", "1Y return: 10% or more", "Premium to NAV: -1% to 1%"]);
    expect(bar().querySelector(".fb-count")!.textContent).toBe("12 ETFs match");
  });
});

describe("task #656: the list state in the address", () => {
  it("round-trips the fund house and the new ranges, counts them, and sends them to the API", () => {
    const s = S({ house: "DSP", bounds: { ter: [null, 0.5], turnover: [5, null], premium: [-1, 1] } });
    expect(parseState(new URLSearchParams(toParams(s).toString()))).toEqual(s);
    expect(activeFilters(s)).toBe(4);
    expect(apiQuery(s)).toContain("house=DSP"); expect(apiQuery(s)).toContain("terMax=0.5"); expect(apiQuery(s)).toContain("turnoverMin=5");
    expect(parseState(new URLSearchParams("house=" + "x".repeat(300))).house.length).toBe(120);
  });
  it("the page has no left panel, its old search box or its range boxes any more", () => {
    const src = readFileSync(join(__dirname, "List.tsx"), "utf8");
    expect(src).not.toMatch(/etf-side|etf-drawer|function RangeBox|className="etf-search"/);
    expect(readFileSync(join(__dirname, "EtfBar.tsx"), "utf8")).toContain('<FilterBar id="etfs"');
    // the Fund house menu brings its own look (the ETF page does not load mf.css): the same rules as mf.css
    const pick = readFileSync(join(__dirname, "../styles/pick.css"), "utf8"), mf = readFileSync(join(__dirname, "../styles/mf.css"), "utf8");
    expect(readFileSync(join(__dirname, "../mf/Pick.tsx"), "utf8")).toContain('import "../styles/pick.css";');
    const noShadow = mf.replace(/ box-shadow: [^;]*;/g, "");                            // the shadow is the overlay token instead
    for (const line of pick.split("\n").filter((l) => l.startsWith(".mf-pick") && !l.includes("--ov-shadow"))) expect(noShadow).toContain(line);
    expect(pick).toContain(".mf-pick-pop { box-shadow: var(--ov-shadow); }");
  });
});
