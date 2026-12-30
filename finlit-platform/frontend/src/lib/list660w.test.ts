// Task #660 (list of 28 Dec 2026): the faults that live in a stylesheet or in a page engine's click order. Each line fails on the code before the fix.
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { describe, expect, it } from "vitest";

const read = (f: string) => readFileSync(join(__dirname, "..", f), "utf8");
describe("task #660, 28 Dec list", () => {
  it("X1: the SIP ring has a fixed width with a limit (Safari 26 dropped min() here)", () => {
    expect(read("styles/sip.css")).toMatch(/\.sip-donut \{ position: relative; width: 240px; max-width: 100%;/);
  });
  it("X8: a company name is read before the sector it carries", () => {
    const s = read("sectorPages/engine.js"), co = s.indexOf(" if(d.co){"), sec = s.indexOf(" if(d.sec){goSec");
    expect(co).toBeGreaterThan(0);
    expect(co).toBeLessThan(sec);
  });
  it("X9: on a phone the open Trends chart keeps its place", () => {
    expect(read("styles/tools.css")).toMatch(/@media \(max-width: 760px\) \{ section\.block \.tr-c\.big \{ order: 0; \} \}/);
  });
  it("W9: the sector pages and Market mood say when they are updated", () => {
    expect(read("sectorPages/engine.js").match(/updated every morning, with the last close/g)).toHaveLength(2);
    expect(read("sectorPages/engine.js")).not.toContain("updated daily");
    expect(read("pages/MarketsToday.tsx")).toContain("Updated every morning, with the last close");
  });
  it("W3: a day to come is asked for by its board meetings", () => {
    expect(read("components/results/v710b/CalendarView710.tsx")).toContain('day > today ? { status: "upcoming" } : {}');
  });
});
