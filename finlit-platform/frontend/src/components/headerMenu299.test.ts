// Task #299 (the team, 21 Nov 2026: "in this we see too much content written about each and every feature … we shall provide an i button where a
// person can hover in order to get the information about that specific feature"): the header menus (My portfolio, Research, Markets …) show each
// item's name only. Task #553 (HEADER-SPEC "Footer line"): the line is no longer behind an i beside each row: the panel's footer line shows the menu's
// one-liner, and the hovered or focused row's line in its place; screen readers hear the line with the row (a visually hidden span inside the link).
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { describe, expect, it } from "vitest";
import { HEADER_ITEMS } from "../lib/nav";

const menus = readFileSync(join(__dirname, "header", "Menus.tsx"), "utf8");

describe("task #299 / #553: header menu items are names; the line is in the footer line", () => {
  it("never writes the line under the name; the footer line shows it on hover or focus, and the link carries it for screen readers", () => {
    expect(menus).not.toMatch(/<small>\{it\.sub\}<\/small>/);
    expect(menus).toMatch(/onMouseEnter=\{foot\} onFocus=\{foot\}/);
    expect(menus).toMatch(/<span className="flh-sr">\{it\.sub\}<\/span>/);
    expect(menus).toMatch(/<strong>\{shownFoot\.label\}:<\/strong> \{shownFoot\.sub\}/);
    expect(menus).not.toMatch(/ddq-t|InfoButton/);   // the old i and its tooltip are gone
  });
  it("every menu item still has its line to show", () => {
    expect(HEADER_ITEMS.length).toBeGreaterThan(20);
    expect(HEADER_ITEMS.filter((i) => !i.sub)).toEqual([]);
  });
});
