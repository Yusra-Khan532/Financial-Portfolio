// @vitest-environment jsdom
// Task #521: the Query Builder's Columns menu always opened upwards (CSS bottom: 48px), so near the top of the page it went under the sticky header and
// off screen. It now opens downwards by default and flips upwards only when there is not enough room below (viewport boundary detection).
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { describe, expect, it } from "vitest";
import { placeDrop, viewportRoom } from "./dropPlace";

const room = { top: 62, bottom: 900 };   // a 900px desktop window under the 62px sticky header
const H = 471;                           // the Columns menu's height on the live page

describe("placeDrop: down by default, up only when there is no room below", () => {
  it("the bug's case: button just under the header, scrolled toward the top -> opens DOWN, fully on screen", () => {
    const p = placeDrop({ top: 128, bottom: 164 }, H, room);
    expect(p).toEqual({ up: false, max: null });
    expect(164 + 8 + H).toBeLessThanOrEqual(900);
  });
  it("room below for the whole menu -> down, even when there is more room above", () => {
    expect(placeDrop({ top: 500, bottom: 536 }, 300, room)).toEqual({ up: false, max: null });   // 348px below, 422px above: still down
  });
  it("button near the bottom of the window (not enough room below, enough above) -> flips UP", () => {
    expect(placeDrop({ top: 824, bottom: 860 }, H, room)).toEqual({ up: true, max: null });
  });
  it("exactly enough room below still opens down (the boundary)", () => {
    const btn = { top: 300, bottom: 336 };
    const below = room.bottom - 8 - (btn.bottom + 8);
    expect(placeDrop(btn, below, room).up).toBe(false);
    expect(placeDrop(btn, below + 1, room).up).toBe(below + 1 <= btn.top - 8 - (room.top + 8));
  });
  it("fits neither way (a short phone window) -> the roomier side, with a max height so it scrolls inside instead of leaving the screen", () => {
    const small = { top: 56, bottom: 600 };
    const down = placeDrop({ top: 250, bottom: 294 }, 700, small);
    expect(down.up).toBe(false); expect(down.max).toBe(600 - 8 - (294 + 8));
    const up = placeDrop({ top: 420, bottom: 464 }, 700, small);
    expect(up.up).toBe(true); expect(up.max).toBe(420 - 8 - (56 + 8));
  });
  it("never squeezes the menu below 160px", () => {
    expect(placeDrop({ top: 100, bottom: 136 }, 700, { top: 0, bottom: 260 }).max).toBe(160);
  });
});

describe("viewportRoom", () => {
  it("a test DOM without layout: the whole window", () => {
    expect(viewportRoom(10)).toEqual({ top: 0, bottom: window.innerHeight });
  });
});

describe("the Columns menu uses it", () => {
  const page = readFileSync(join(process.cwd(), "src/pages/QueryBuilder.tsx"), "utf8");
  const css = readFileSync(join(process.cwd(), "src/styles/qbuilder.css"), "utf8");
  it("the CSS opens it below the button; only .qb-cm-up opens it above; the old always-up rule and the phone's fixed sheet are gone", () => {
    expect(css).toMatch(/\.qb-colmenu \{ position: absolute; right: 0; top: calc\(100% \+ 8px\); bottom: auto;/);
    expect(css).toMatch(/\.qb-colmenu\.qb-cm-up \{ top: auto; bottom: calc\(100% \+ 8px\); \}/);
    expect(css).not.toMatch(/\.qb-colmenu \{[^}]*bottom: 48px/);
    expect(css).not.toMatch(/\.qb-colmenu \{ position: fixed/);
  });
  it("the page measures it with useDropPlace and sets the class and max height from it", () => {
    expect(page).toContain("useDropPlace(colMenu, colBtn, colPop)");
    expect(page).toContain('className={"qb-colmenu card" + (colPlace.up ? " qb-cm-up" : "")}');
    expect(page).toContain("style={colPlace.max ? { maxHeight: colPlace.max } : undefined}");
  });
});
