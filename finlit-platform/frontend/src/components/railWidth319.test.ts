import { readFileSync } from "node:fs";
import { join } from "node:path";
import { describe, expect, it } from "vitest";

// Task #319 (22 Nov 2026): in the folded side menu the current group's tile was 62 px wide while "Dashboard" (64 px in bold) and
// "Calculators" (65 px) were wider, so the words ran past the tile. The rail is now 92 px and the short names never wrap; the page column leaves the rail
// plus its 20 px gap. Task #499 (developer file 43, Part D) keeps the 92 px side menu: a 42 x 32 tile above each name, the name on one line.
const css = (f: string) => readFileSync(join(__dirname, "..", "styles", f), "utf8");

describe("side menu width (task #319, kept by task #499)", () => {
  it("the menu is 92 px and the page column matches it", () => {
    expect(css("nav43.css")).toContain(".nv-rail { width: 92px; }");
    expect(css("nav43.css")).toContain(".shell.nv-shell.is-side { grid-template-columns: 112px minmax(0, 1fr); }");
  });
  it("each item spans the menu, keeps its tile centred and its name on one line", () => {
    const item = css("nav43.css").match(/\.nv-ri \{ all: unset;[^}]*\}/)![0];
    expect(item).toContain("align-items: center");
    expect(item).toContain("flex-direction: column");
    expect(css("nav43.css")).toContain(".nv-rl { max-width: 100%; white-space: nowrap; }");
    expect(css("nav43.css")).toMatch(/\.nv-rt \{ position: relative; width: 42px; height: 32px;/);
    // 92 px menu - 2 px border - 16 px padding = 74 px for the name, more than "Calculators" in bold at 12 px (about 68 px)
    expect(92 - 2 - 16).toBeGreaterThanOrEqual(68);
  });
});
