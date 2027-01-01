import { readFileSync } from "node:fs";
import { describe, expect, it } from "vitest";

// Task #428 (27 Nov 2026): "i want this much gap for every page present in the website this much gap between the all pages box and the header that opens
// for every page". The All pages box sits 22px under the top bar at rest AND while the page scrolls (it was sticky 12px under the bar), and the main column's
// first card starts 30px under the bar on every page with the side menu (it was anywhere from 12 to 40px).
// 26 Dec 2026 (the owner's rework of the menus): the side menu is no longer a box beside the page: it is docked to the header and to the window's left edge,
// one sheet with the header, so there is no gap over it any more. The page's own first card keeps its place.
const side = readFileSync(new URL("./sidebar.css", import.meta.url), "utf8");
const flh = readFileSync(new URL("./flh.css", import.meta.url), "utf8");
const block = side.slice(side.indexOf("task #428"));
const desk = block.slice(block.indexOf("@media (min-width: 861px)"));
const px = (name: string) => Number((block.match(new RegExp(`${name}: (\\d+)px`)) ?? [])[1]);

describe("task #428: every page's first card starts at the same place under the top bar", () => {
  it("the gap tokens: the top bar's own height, 22px for the box, 18px + the card's 12px for the first card", () => {
    // task #553: the one header is 64px and its 1px border (HEADER-SPEC); the token follows it
    expect(px("--shell-top-h")).toBe(65);
    expect(flh).toMatch(/\.flh \.flh-bar \{[^}]*height: 64px;/);
    expect(flh).toMatch(/^\.flh \{[^}]*border-bottom: 1px solid var\(--line\)/m);
    expect(px("--shell-gap")).toBe(22);
    expect(px("--shell-first")).toBe(18);
  });

  it("the side menu is docked under the header, at rest and while the page scrolls, and reaches the foot of the window; it scrolls inside", () => {
    expect(desk).toMatch(/\.nv-panel:not\(\.is-float\) \{ top: var\(--shell-top-h\); height: calc\(100dvh - var\(--shell-top-h\) - var\(--nv-dock, 0px\)\); \}/);
    const nav = readFileSync(new URL("./nav43.css", import.meta.url), "utf8");
    expect(nav).toMatch(/\.nv-panel \{ position: sticky;[^}]*margin: 0;/);
    expect(nav).toMatch(/\.nv-scroll \{[^}]*overflow-y: auto;/);
  });

  it("the first card starts at the same place on every page: shared rule in the shell, not page by page", () => {
    expect(desk).toContain(".shell-main > :first-child:has(> :first-child:is(.card, .gate)) { padding-top: var(--shell-first) !important; }");
    expect(desk).toContain(".shell-main > :first-child:has(> :first-child:has(> :first-child:is(.card, .gate))) { padding-top: 0 !important; }");   // an outer wrapper adds none
    expect(desk).toContain(".shell-main > :first-child > :first-child:has(> :first-child:is(.card, .gate)) { padding-top: var(--shell-first) !important; }");
    expect(desk).toContain(".shell-main > :first-child > .gate:first-child > :first-child > .card:first-child { margin-top: 12px; }");
  });

  it("phones: nothing of this applies at 860px and below (they have no side menu: the phone app's Menu sheet)", () => {
    expect(block).toMatch(/\.shell \{ --shell-top-h: 65px; --shell-gap: 22px; --shell-first: 18px; \}\n@media \(min-width: 861px\) \{/);
    expect(side).not.toMatch(/max-width: 860px/);
  });
});
