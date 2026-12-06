import { readFileSync } from "node:fs";
import { describe, expect, it } from "vitest";

// Task #428 (27 Nov 2026): "i want this much gap for every page present in the website this much gap between the all pages box and the header that opens
// for every page". The All pages box sits 22px under the top bar at rest AND while the page scrolls (it was sticky 12px under the bar), and the main column's
// first card starts 30px under the bar on every page with the side menu (it was anywhere from 12 to 40px).
const side = readFileSync(new URL("./sidebar.css", import.meta.url), "utf8");
const flh = readFileSync(new URL("./flh.css", import.meta.url), "utf8");
const block = side.slice(side.indexOf("task #428"));
const desk = block.slice(block.indexOf("@media (min-width: 861px)"));
const px = (name: string) => Number((block.match(new RegExp(`${name}: (\\d+)px`)) ?? [])[1]);

describe("task #428: one gap under the top bar on every page with the side menu", () => {
  it("the gap tokens: the top bar's own height, 22px for the box, 18px + the card's 12px for the first card", () => {
    // task #553: the one header is 64px and its 1px border (HEADER-SPEC); the token follows it
    expect(px("--shell-top-h")).toBe(65);
    expect(flh).toMatch(/\.flh \.flh-bar \{[^}]*height: 64px;/);
    expect(flh).toMatch(/^\.flh \{[^}]*border-bottom: 1px solid var\(--line\)/m);
    expect(px("--shell-gap")).toBe(22);
    expect(px("--shell-first")).toBe(18);
  });

  it("the side menu and All pages keep the same gap while scrolling: sticky top = bar + gap (87px: task #553's 65px header + 22px), the same gap above it at rest", () => {
    expect(desk).toMatch(/\.nv-panel \{[^}]*top: calc\(var\(--shell-top-h\) \+ var\(--shell-gap\)\)/);
    expect(desk).toMatch(/\.nv-panel \{[^}]*margin-top: var\(--shell-gap\)/);
    expect(desk).toMatch(/\.nv-panel \{[^}]*max-height: calc\(100dvh - 100px\)/);   // task #499: file 43's height limit; the panel scrolls inside
    expect(px("--shell-top-h") + px("--shell-gap")).toBe(87);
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
