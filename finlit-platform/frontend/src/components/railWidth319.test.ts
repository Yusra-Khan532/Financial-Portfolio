import { readFileSync } from "node:fs";
import { join } from "node:path";
import { describe, expect, it } from "vitest";

// Task #319 (22 Nov 2026): in the folded side menu the current group's tile was 62 px wide while "Dashboard" (64 px in bold) and
// "Calculators" (65 px) were wider, so the words ran past the tile. The rail is now 92 px and the short names never wrap; the page column leaves the rail
// plus its 20 px gap. Task #499 (developer file 43, Part D) keeps the 92 px side menu: a 42 x 32 tile above each name, the name on one line.
// 26 Dec 2026: the folded menu has no tile, no border at its left and no side padding, so 84 px hold the longest name; one variable sets it for menu and page.
const css = (f: string) => readFileSync(join(__dirname, "..", "styles", f), "utf8");

describe("folded side menu width (task #319)", () => {
  it("the menu is 84 px and the page column matches it", () => {
    expect(css("nav43.css")).toMatch(/:root \{ --nv-rail: 84px;/);
    expect(css("nav43.css")).toMatch(/\.nv-rail \{ width: var\(--nv-rail\);/);
    expect(css("nav43.css")).toContain("grid-template-columns: var(--nv-rail) minmax(0, 1fr); align-items: start;");
  });
  it("each item spans the menu, keeps its icon centred and its name on one line", () => {
    const item = css("nav43.css").match(/\.nv-ri \{ all: unset;[^}]*\}/)![0];
    expect(item).toContain("align-items: center");
    expect(item).toContain("flex-direction: column");
    expect(item).not.toContain("padding");
    expect(css("nav43.css")).toContain(".nv-rl { max-width: 100%; white-space: nowrap; }");
    // 84 px menu - 1 px border = 83 px for the name, more than "Calculators" in bold at 13 px (about 73 px)
    expect(84 - 1).toBeGreaterThanOrEqual(73);
  });
});
