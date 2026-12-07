// Global Desk Part 8 (task #582): the calendar's pure helpers. Filters read from the address, the country filter's "Other", grouping by IST day,
// the week from its Monday, the span asked of the server, the macro tiles' level and move text, and the chart markers' placement.
import { describe, expect, it } from "vitest";
import { place } from "../components/world/EventMarkers";
import { addDays, byDay, filterEvents, levelText, mondayOf, moveText, readFilter, spanOf, weekOf, type CalEvent, type Marker } from "./worldCalendar";

const e = (id: number, country: string, importance: 1 | 2 | 3, category: string, day: string) => ({ id, country, importance, category, day }) as CalEvent;
const FOCUS = ["IN", "US", "EA", "GB", "JP", "CN"];

describe("the economic calendar's helpers", () => {
  it("reads the filters from the address, with medium-and-high by default", () => {
    expect(readFilter(new URLSearchParams(""))).toEqual({ countries: [], min: 2, category: "", view: "list", from: "" });
    expect(readFilter(new URLSearchParams("c=in,US,x,OT&min=1&cat=pmi&view=week&from=2026-12-09"))).toEqual(
      { countries: ["IN", "US", "OT"], min: 1, category: "pmi", view: "week", from: "2026-12-09" });
    expect(readFilter(new URLSearchParams("min=9&from=nope")).min).toBe(2);
    expect(readFilter(new URLSearchParams("from=nope")).from).toBe("");
  });

  it("filters by importance, category and country; Other keeps every country outside the focus list", () => {
    const all = [e(1, "IN", 3, "policy", "2026-12-09"), e(2, "US", 2, "pmi", "2026-12-09"), e(3, "ZA", 1, "pmi", "2026-12-10"), e(4, "BR", 2, "pmi", "2026-12-10")];
    const f = readFilter(new URLSearchParams("min=1"));
    expect(filterEvents(all, f, FOCUS).map((x) => x.id)).toEqual([1, 2, 3, 4]);
    expect(filterEvents(all, { ...f, min: 2 }, FOCUS).map((x) => x.id)).toEqual([1, 2, 4]);
    expect(filterEvents(all, { ...f, countries: ["IN"] }, FOCUS).map((x) => x.id)).toEqual([1]);
    expect(filterEvents(all, { ...f, countries: ["OT"] }, FOCUS).map((x) => x.id)).toEqual([3, 4]);
    expect(filterEvents(all, { ...f, countries: ["US", "OT"], category: "pmi" }, FOCUS).map((x) => x.id)).toEqual([2, 3, 4]);
  });

  it("groups by IST day in order, keeping the server's order within a day", () => {
    const g = byDay([e(2, "US", 2, "pmi", "2026-12-10"), e(1, "IN", 3, "policy", "2026-12-09"), e(3, "US", 1, "pmi", "2026-12-10")]);
    expect(g.map(([d, l]) => [d, l.map((x) => x.id)])).toEqual([["2026-12-09", [1]], ["2026-12-10", [2, 3]]]);
  });

  it("finds the week's Monday, its seven days and the span to ask for, across a month and a year", () => {
    expect(mondayOf("2026-12-09")).toBe("2026-12-07");
    expect(mondayOf("2026-12-07")).toBe("2026-12-07");
    expect(mondayOf("2027-01-03")).toBe("2026-12-28");
    expect(weekOf("2026-12-28")).toEqual(["2026-12-28", "2026-12-29", "2026-12-30", "2026-12-31", "2027-01-01", "2027-01-02", "2027-01-03"]);
    expect(addDays("2026-03-28", 2)).toBe("2026-03-30");      // across a summer-time change: dates, not clocks
    expect(spanOf(readFilter(new URLSearchParams("view=week")), "2026-12-09")).toEqual({ from: "2026-12-07", to: "2026-12-13" });
    expect(spanOf(readFilter(new URLSearchParams("view=week")), "")).toEqual({ from: "", to: "" });
    expect(spanOf(readFilter(new URLSearchParams("")), "2026-12-09")).toEqual({ from: "", to: "" });     // the server's default window
    expect(spanOf(readFilter(new URLSearchParams("from=2026-12-14")), "2026-12-09")).toEqual({ from: "2026-12-14", to: "2026-12-28" });
  });

  it("writes levels and moves: points for a rate, % for the rest, a sign always", () => {
    expect(levelText(4.123, "%")).toBe("4.12%");
    expect(levelText(88.45, "₹")).toBe("₹88.45");
    expect(levelText(2650.5, "US$/oz")).toBe("$2,650.5");
    expect(levelText(121.3, "index")).toBe("121.3");
    expect(levelText(null, "%")).toBe("—");
    expect(moveText(-0.03, "%")).toBe("−0.03 pts");
    expect(moveText(1.234, "US$/bbl")).toBe("+1.23%");
    expect(moveText(0, "index")).toBe("0.00%");
    expect(moveText(null, "%")).toBe("");
  });

  it("places chart markers along the chart's range and leaves out the ones outside it", () => {
    const m = (id: number, day: string) => ({ id, day, ist: "", country: "US", title: "T", importance: 3, actual: null, driver: null }) as Marker;
    const got = place([m(1, "2026-12-01"), m(2, "2026-12-06"), m(3, "2026-12-11"), m(4, "2026-12-12")], "2026-12-01", "2026-12-11");
    expect(got.map((x) => [x.id, x.x])).toEqual([[1, 0], [2, 50], [3, 100]]);
    expect(place([m(1, "2026-12-01")], "2026-12-01", "2026-12-01").map((x) => x.x)).toEqual([0]);
  });
});
