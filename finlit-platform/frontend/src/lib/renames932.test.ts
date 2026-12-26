// Task #932: an old symbol's row stays in the search list (a saved symbol is still looked up in it) but is never offered or counted as one more company.
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { expect, it } from "vitest";
import type { SearchIndex } from "./api";
import { NO_FILTER, currentRows, filteredRows, indexFacets, passes } from "./searchFilters";
import { norm, scoreStock, stocksFromIndex } from "./searchPanel";

const idx: SearchIndex = {
  fields: ["symbol", "name", "bse", "ready", "nse"],
  rows: [["NEWCO", "Made Up Ltd", "599999", 1], ["OLDCO", "Made Up Ltd", null, 1], ["599999", "Made Up Ltd", "599999", 1], ["OTHER", "Other Ltd", "500001", 1], ["^NSEI", "Nifty 50", null, 1]],
  sectors: ["Energy"], sec: [0, 0, 0, 0, -1], mc: [5000, 5000, 5000, 100, 0],
  was: { OLDCO: "NEWCO", "599999": "NEWCO" },
};
const plain: SearchIndex = { ...idx, was: undefined };

it("lists people choose from hold a company once", () => {
  expect(currentRows(idx).map((r) => r[0])).toEqual(["NEWCO", "OTHER", "^NSEI"]);
  expect(filteredRows(idx, NO_FILTER).map((r) => r[0])).toEqual(["NEWCO", "OTHER", "^NSEI"]);
  expect(filteredRows(idx, { ...NO_FILTER, sector: "Energy" }).map((r) => r[0])).toEqual(["NEWCO", "OTHER"]);
  expect(indexFacets(idx).sectors[0].n).toBe(2);
  expect(passes(idx, 1, NO_FILTER)).toBe(false);
  expect(passes(idx, 0, NO_FILTER)).toBe(true);
});

it("with no old symbols sent, the list is the very same array", () => {
  expect(currentRows(plain)).toBe(plain.rows);
  expect(filteredRows(plain, NO_FILTER)).toBe(plain.rows);
  expect(currentRows(undefined)).toEqual([]);
});

it("the search finds the company by an old symbol or BSE code, once, and knows it is held under one", () => {
  const stocks = stocksFromIndex(idx, () => undefined, new Set(["OLDCO"]));
  expect(stocks.map((s) => s.sym)).toEqual(["NEWCO", "OTHER"]);
  expect(stocks[0].olds).toEqual(["599999", "OLDCO"]);
  expect(stocks[0].held).toBe(true);
  expect(stocks[1].held).toBe(false);
  const score = (q: string, i: number) => scoreStock(stocks[i], norm(q), norm(q).split(" "));
  expect(score("oldco", 0)).toBeGreaterThanOrEqual(990);
  expect(score("oldco", 1)).toBe(0);
  expect(score("599999", 0)).toBeGreaterThanOrEqual(1000);
});

it("the A to Z, Prism, Graph Studio and Advanced Charts leave the old rows out", () => {
  for (const f of ["../pages/Companies.tsx", "../components/prism/pzr/Landing.tsx", "../pages/GraphStudio.tsx", "../pages/AdvancedCharts.tsx"])
    expect(readFileSync(join(__dirname, f), "utf8"), f).toMatch(/\.was/);
});
