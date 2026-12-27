// /funds on a phone (the coordinator, 26 Dec 2026, measured by AI-CONTENT in Chromium): the "What are these?" box was 617 px wide in a 336 px bar at
// 390 px and opened inside the quick screens' sideways-scrolling strip (left −614 px), out of view. The bar's one column may shrink to its width, and on
// a phone the chips row scrolls by itself, so the strip does not and the box opens in view, its cards in one column. Layout itself is measured in
// Chromium (360, 390, 430 px: box = bar width; 768 and 1280 px pixel-identical); these pin the two rules that do it.
import { describe, expect, it } from "vitest";
import { readFileSync } from "node:fs";
import { join } from "node:path";

const css = readFileSync(join(__dirname, "..", "styles", "funds656.css"), "utf8");

describe("the quick screens' What are these? box on a phone", () => {
  it("the bar's one column shrinks to the bar, so the box is never wider than it", () => {
    expect(css).toMatch(/\.mf-freq-bar \{[^}]*grid-template-columns: minmax\(0, 1fr\);/);
  });
  it("on a phone the chips row scrolls by itself, so the box below it stays in view", () => {
    expect(css).toMatch(/\.fb-phone \.mf-freq-bar \.mf-freq-row \{[^}]*flex-wrap: nowrap;[^}]*overflow-x: auto;[^}]*scrollbar-width: none;/);
    expect(css).toMatch(/\.fb-phone \.mf-freq-bar \.mf-freq-row::-webkit-scrollbar \{ display: none; \}/);
  });
});
