// Task #710 (pack 01 §4-§7): the filters in the page address, the server query, the sort order rules and the More filters count.
import { describe, expect, it } from "vitest";
import { EMPTY, FREE_SORTS, QUICK_FILLS, SORTS, applyFill, arrowOf, dirLabel, filtersFrom, filtersTo, firstDir, headClick, nFilters, nMore, resetFilters, toQuery, type Filters } from "./model";

const sp = (s: string) => new URLSearchParams(s);

describe("filters in the address", () => {
  it("a clean address stays clean, and other parameters stay", () => {
    expect(filtersTo(sp("view=companies&quarter=2026-09"), EMPTY).toString()).toBe("view=companies&quarter=2026-09");
  });
  it("round-trips every filter, the sort and a non-default order", () => {
    const f: Filters = { ...EMPTY, q: "tata", co: "NIFTY50", sector: "Energy", cap: "Mid", verdict: "Not judged", status: "awaiting", flagged: true, industry: "Cement", sort: "revY", dir: "asc" };
    const out = filtersTo(sp("view=companies"), f);
    expect(out.get("sort")).toBe("revenueYoY");
    expect(out.get("dir")).toBe("asc");
    expect(out.get("index")).toBe("NIFTY50");
    expect(filtersFrom(out)).toEqual(f);
  });
  it("writes the order only when it is not the sort's first order", () => {
    expect(filtersTo(sp(""), { ...EMPTY, sort: "name", dir: "asc" }).toString()).toBe("sort=company");
    expect(filtersTo(sp(""), { ...EMPTY, sort: "mcap", dir: "desc" }).toString()).toBe("sort=marketCap");
  });
  it("ignores unknown values", () => {
    const f = filtersFrom(sp("cap=Huge&verdict=Great&status=x&sort=nope&dir=up"));
    expect([f.cap, f.verdict, f.status, f.sort, f.dir]).toEqual(["", "", "", "date", "desc"]);
  });
  it("watchlist and portfolio go in scope, indices in index", () => {
    expect(filtersFrom(sp("scope=watchlist")).co).toBe("watchlist");
    expect(toQuery({ ...EMPTY, co: "portfolio" }, undefined, 0, 25)).toMatchObject({ scope: "portfolio", index: undefined });
    expect(toQuery({ ...EMPTY, co: "NIFTY100" }, "2026-09", 50, 50)).toMatchObject({ scope: "all", index: "NIFTY100", quarter: "2026-09", offset: 50, limit: 50 });
  });
  it("the server query carries the sort's server name and order, and leaves empty filters out", () => {
    const q = toQuery({ ...EMPTY, sort: "below52", dir: "asc", q: "  " }, undefined, 0, 25);
    expect(q).toMatchObject({ sort: "below52", dir: "asc", q: undefined, sector: undefined, flagged: undefined });
  });
});

describe("sorting", () => {
  it("17 options; Free keeps names, dates and market value", () => {
    expect(SORTS).toHaveLength(17);
    expect(FREE_SORTS).toEqual(["date", "name", "mcap"]);
  });
  it("first click high to low (name A to Z); a second click turns it round", () => {
    expect(firstDir("rev")).toBe("desc");
    expect(firstDir("name")).toBe("asc");
    expect(headClick({ sort: "date", dir: "desc" }, "rev")).toEqual({ sort: "rev", dir: "desc" });
    expect(headClick({ sort: "rev", dir: "desc" }, "rev")).toEqual({ sort: "rev", dir: "asc" });
  });
  it("labels the order button in words", () => {
    expect([dirLabel("date", "desc"), dirLabel("date", "asc"), dirLabel("name", "asc"), dirLabel("verdict", "desc"), dirLabel("rev", "asc")])
      .toEqual(["Newest first", "Oldest first", "A to Z", "Best first", "Low to high"]);
  });
  it("arrows: ↕ off, ↓ the first order", () => {
    expect(arrowOf({ sort: "date", dir: "desc" }, "rev")).toBe("↕");
    expect(arrowOf({ sort: "rev", dir: "desc" }, "rev")).toBe("↓");
    expect(arrowOf({ sort: "name", dir: "asc" }, "name")).toBe("↓");
    expect(arrowOf({ sort: "rev", dir: "asc" }, "rev")).toBe("↑");
  });
});

describe("More filters and Reset", () => {
  it("counts quick-fill boxes, status and Only flagged; Reset keeps the order", () => {
    const both = QUICK_FILLS.find((q) => q.id === "both")!;
    const f = { ...applyFill(EMPTY, both), status: "declared", flagged: true, sector: "Energy", sort: "rev" as const, dir: "asc" as const };
    expect(nMore(f)).toBeGreaterThanOrEqual(3);
    expect(nFilters(f)).toBe(nMore(f) + 1);
    const r = resetFilters(f);
    expect(nFilters(r)).toBe(0);
    expect([r.sort, r.dir]).toEqual(["rev", "asc"]);
  });
});
