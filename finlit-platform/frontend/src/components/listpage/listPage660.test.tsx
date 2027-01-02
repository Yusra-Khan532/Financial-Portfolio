// @vitest-environment jsdom
// Task #660 (F1): the shared filter bar of a list page on a phone: one bar, one sheet with three tabs, its button says how many are left.
import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { cleanup, fireEvent, render, screen, within } from "@testing-library/react";
import { MemoryRouter } from "react-router";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { FilterBar } from "../filterbar/FilterBar";
import { ListRow, SortList } from "./ListPage";

beforeEach(() => vi.stubGlobal("matchMedia", () => ({ matches: true, addEventListener() {}, removeEventListener() {} })));
afterEach(() => { cleanup(); vi.unstubAllGlobals(); });
const sort = vi.fn(), off = vi.fn();
const bar = (columns = true) => render(<FilterBar id="t" pills={[{ key: "a", label: "Type: Gold", onRemove: off }]} onReset={() => {}} canReset search={<input aria-label="Search ETFs" />} row={<p>row</p>} more={<p>more</p>}
  list={{ show: "Show 26 ETFs", sort: <SortList value="name" dir="asc" onPick={sort} items={[{ v: "name", label: "Name" }, { v: "ter", label: "Expense ratio" }]} />, columns: columns ? <p>columns</p> : undefined }} />);

it("opens the same sheet at the tab that was pressed", () => {
  bar();
  const g = screen.getByRole("group", { name: "Filter, sort and columns" });
  expect(within(g).getByRole("button", { name: /Filters/ }).textContent).toBe("Filters1");
  fireEvent.click(within(g).getByRole("button", { name: "Sort" }));
  const s = screen.getByRole("dialog");
  expect(within(s).getByRole("button", { name: /Name/ }).textContent).toContain("A to Z");
  fireEvent.click(within(s).getByRole("button", { name: "Expense ratio" })); expect(sort).toHaveBeenCalledWith("ter");
  fireEvent.click(within(s).getByRole("button", { name: "Columns" })); expect(s.textContent).toContain("columns");
  fireEvent.click(within(s).getByRole("button", { name: "Filters" })); expect(within(s).getByLabelText("Search ETFs")).toBeTruthy();
  fireEvent.click(within(s).getByRole("button", { name: "Show 26 ETFs" })); expect(screen.queryByRole("dialog")).toBeNull();
  fireEvent.click(screen.getByRole("button", { name: "Remove Type: Gold" })); expect(off).toHaveBeenCalled();
});
it("has no Columns where the page has none, and closes on Escape", () => {
  bar(false);
  expect(screen.queryByRole("button", { name: "Columns" })).toBeNull();
  fireEvent.click(screen.getByRole("button", { name: "Sort" })); fireEvent.keyDown(document, { key: "Escape" });
  expect(screen.queryByRole("dialog")).toBeNull();
});
it("a row's tick box is beside the link, not inside it", () => {
  render(<MemoryRouter><ul><ListRow to="/etfs/X" name="X" value="₹1" small="s" lead={<input type="checkbox" aria-label="Compare X" />} /></ul></MemoryRouter>);
  expect(screen.getByRole("link").querySelector("input")).toBeNull();
  expect(screen.getByRole("checkbox", { name: "Compare X" })).toBeTruthy();
});

describe("task #660 (F1): on a phone the list comes before the summary cards, a computer keeps its order", () => {
  const src = (f: string) => readFileSync(resolve(process.cwd(), "src", f), "utf8");
  it("Block deals: the deals, then the snapshot", () => {
    const s = src("pages/BlockBulkDeals.tsx");
    expect(s.indexOf("{!phone && <DealsSnap")).toBeLessThan(s.indexOf("<DealsDesk />")); expect(s.indexOf("{phone && <DealsSnap")).toBeGreaterThan(s.indexOf("<DealsDesk />"));
  });
  it("Results: the views, then the quarter's summary and the links", () => {
    const s = src("pages/Results.tsx");
    expect(s.indexOf("{!phone && summary}")).toBeLessThan(s.indexOf("<TabBox view")); expect(s.indexOf("{phone && <>{summary}<ResultsFoot")).toBeGreaterThan(s.indexOf("<TabBox view"));
  });
  it("Concalls: the calls, then Ready to read and the help", () => {
    const s = src("concallMonitor/ConcallMonitorPage.tsx"), a = s.slice(s.indexOf("if (list) return ("));
    expect(a.indexOf("{body}")).toBeGreaterThan(0); expect(a.indexOf("{body}")).toBeLessThan(a.indexOf("<ReadyToRead"));
  });
});
