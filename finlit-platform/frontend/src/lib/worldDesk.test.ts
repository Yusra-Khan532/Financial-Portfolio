// Global Desk Part 6 (docs/WORLD.md D69-D72, task #591): the desk's helpers. The keys ("/" search, j and k move, Enter opens, Alt+Shift+F filters,
// Esc closes) and that letters are left alone while the reader types; the filters kept in the address; the query sent to the routes; the count of
// filters in use; the relative time. Every time is fixed (no wall clock).
import { describe, expect, it } from "vitest";
import { activeCount, ago, apiQuery, deskKey, importanceText, listOf, partsText, toggle, type Importance } from "./worldDesk";

const el = (tag: string) => ({ tagName: tag.toUpperCase(), isContentEditable: false }) as unknown as EventTarget;

describe("the desk's keys", () => {
  it("maps the design's shortcuts", () => {
    const body = el("body");
    expect(deskKey({ key: "/", target: body })).toBe("search");
    expect(deskKey({ key: "j", target: body })).toBe("next");
    expect(deskKey({ key: "k", target: body })).toBe("prev");
    expect(deskKey({ key: "Enter", target: body })).toBe("open");
    expect(deskKey({ key: "Escape", target: body })).toBe("close");
    expect(deskKey({ key: "F", code: "KeyF", altKey: true, shiftKey: true, target: body })).toBe("filters");
    expect(deskKey({ key: "Ï", code: "KeyF", altKey: true, shiftKey: true, target: body })).toBe("filters");   // a Mac's Alt+Shift+F types a symbol
    expect(deskKey({ key: "x", target: body })).toBeNull();
  });

  it("leaves letters, '/' and Enter alone while typing or on a link or button; Esc and Alt+Shift+F still work", () => {
    for (const tag of ["input", "textarea", "select"]) {
      expect(deskKey({ key: "j", target: el(tag) })).toBeNull();
      expect(deskKey({ key: "/", target: el(tag) })).toBeNull();
      expect(deskKey({ key: "Enter", target: el(tag) })).toBeNull();
      expect(deskKey({ key: "Escape", target: el(tag) })).toBe("close");
      expect(deskKey({ key: "F", code: "KeyF", altKey: true, shiftKey: true, target: el(tag) })).toBe("filters");
    }
    expect(deskKey({ key: "Enter", target: el("a") })).toBeNull();
    expect(deskKey({ key: "Enter", target: el("button") })).toBeNull();
    expect(deskKey({ key: "j", ctrlKey: true, target: el("body") })).toBeNull();
    expect(deskKey({ key: "k", metaKey: true, target: el("body") })).toBeNull();
    expect(deskKey({ key: "F", code: "KeyF", altKey: true, shiftKey: true, ctrlKey: true, target: el("body") })).toBeNull();
  });
});

describe("the filters in the address", () => {
  it("adds and removes a chip's value and closes an open story", () => {
    let p = new URLSearchParams("tab=india&story=12");
    p = toggle(p, "driver", "fed");
    expect(p.toString()).toBe("tab=india&driver=fed");
    p = toggle(p, "driver", "rbi");
    expect(listOf(p, "driver")).toEqual(["fed", "rbi"]);
    p = toggle(p, "driver", "fed");
    expect(p.get("driver")).toBe("rbi");
    p = toggle(p, "driver", "rbi");
    expect(p.has("driver")).toBe(false);
    expect(listOf(new URLSearchParams("country=US,, IN ,"), "country")).toEqual(["US", "IN"]);
  });

  it("sends only the filters the routes read, plus the member's symbols when asked", () => {
    const p = new URLSearchParams("tab=us&market=rates&story=4&wl=1&sym=TCS&official=1&q=fed&hours=24&utm_source=x");
    expect(apiQuery(p)).toBe("tab=us&market=rates&official=1&q=fed&hours=24");
    expect(apiQuery(p, ["TCS"])).toBe("tab=us&market=rates&official=1&q=fed&hours=24&symbols=TCS");
    const many = Array.from({ length: 80 }, (_, i) => `S${i}`);
    expect(new URLSearchParams(apiQuery(new URLSearchParams(), many)).get("symbols")!.split(",")).toHaveLength(60);
  });

  it("counts the filters in use; the region tab and the time window are not counted", () => {
    expect(activeCount(new URLSearchParams("tab=china&hours=24"))).toBe(0);
    expect(activeCount(new URLSearchParams("country=US,JP&driver=fed&importance=high&official=1&q=rate"))).toBe(6);
    expect(activeCount(new URLSearchParams(""), 3)).toBe(1);
  });
});

describe("times and importance words", () => {
  const NOW = Date.parse("2032-03-10T06:00:00Z");
  it("says how long ago, from a fixed now", () => {
    expect(ago("2032-03-10T05:59:30Z", NOW)).toBe("just now");
    expect(ago("2032-03-10T05:48:00Z", NOW)).toBe("12 min ago");
    expect(ago("2032-03-10T03:00:00Z", NOW)).toBe("3 h ago");
    expect(ago("2032-03-07T06:00:00Z", NOW)).toBe("3 days ago");
    expect(ago("not a time", NOW)).toBe("");
  });
  it("reads the score and its four parts", () => {
    const i: Importance = { score: 71.4, level: "high", label: "High", parts: { official: 25, coverage: 18.2, india: 15, recency: 13.2 } };
    expect(importanceText(i)).toBe("Importance high, 71 of 100");
    expect(partsText(i)).toBe("Official release 25 · Coverage 18.2 · India 15 · Recency 13.2 = 71.4 of 100");
  });
});
