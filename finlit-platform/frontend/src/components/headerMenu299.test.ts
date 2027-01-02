// Task #299 (the team, 21 Nov 2026: "in this we see too much content written about each and every feature … we shall provide an i button where a
// person can hover in order to get the information about that specific feature"): the header menus (My portfolio, Research, Markets …) show each
// item's name only. Task #553 (HEADER-SPEC "Footer line"): the line is no longer behind an i beside each row: the panel's footer line shows the menu's
// one-liner, and the hovered or focused row's line in its place; screen readers hear the line with the row (a visually hidden span inside the link).
// 26 Dec 2026 (the owner: "do not write anything below the tool or header, see on the live page we have use I button"): the line is behind an i beside each
// row again, in every menu, with one row component (nav/Row.tsx); the panel's foot no longer repeats it.
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { describe, expect, it } from "vitest";
import { HEADER_ITEMS } from "../lib/nav";

const menus = readFileSync(join(__dirname, "header", "Menus.tsx"), "utf8"), row = readFileSync(join(__dirname, "nav", "Row.tsx"), "utf8");

describe("task #299: a menu row is the page's name; its line is behind the (i)", () => {
  it("one row for the top menu, the side menu and its flyouts: never the line under the name, always an (i) that carries it", () => {
    expect(menus + row).not.toMatch(/<small>|className="flh-sr">\{it\.sub\}/);
    expect(row).toMatch(/<InfoButton k=\{[^\n]*text=\{text \?\? it\.sub\}/);
    expect(menus).toMatch(/import \{ Crown, Row, usePins \} from "\.\.\/nav\/Row";/);
    expect(readFileSync(join(__dirname, "nav", "SideNav.tsx"), "utf8")).toMatch(/import \{ Row, usePins \} from "\.\/Row";/);
    expect(menus).not.toMatch(/shownFoot|flh-foot p/);   // the foot is for the marks and the plans only
  });
  it("every menu item still has its line to show", () => {
    expect(HEADER_ITEMS.length).toBeGreaterThan(20);
    expect(HEADER_ITEMS.filter((i) => !i.sub)).toEqual([]);
  });
});
