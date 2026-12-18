// Task #766 (the team's comparison of the deep reports, 18 Dec 2026): the Learn table and source-note rules behind three fixes, so a later
// clean-up cannot undo them. A numeric column's header wraps (two Banks tables were 18 and 38 px wider than the desktop column); a wide table's
// caption reads from the left (cut off on a phone); the source notes under a table are 13 px on their own line spacing (12 px was reported).
import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { describe, expect, it } from "vitest";

const css = readFileSync(resolve(__dirname, "styles", "learn640.css"), "utf8").replace(/\/\*[\s\S]*?\*\//g, "");

describe("task #766: deep report tables fit the desktop column and read on a phone", () => {
  it("a numeric column's header may wrap; its figures still do not", () => {
    expect(css).toMatch(/\.lk \.kd-t th\.kd-r \{ white-space: normal; \}/);
    expect(css).toMatch(/\.lk \.kd-t :is\(td, th\)\.kd-r, [^{]*\{ white-space: nowrap; \}/);
  });
  it("a table's caption reads from the left", () => {
    expect(css).toMatch(/\.lk \.kd-t caption \{ text-align: left;/);
  });
  it("source notes are 13 px with their own line spacing", () => {
    expect(css).toMatch(/\.lk p > small:only-child \{ display: inline-block; font-size: var\(--fs-13\); line-height: 1\.5; \}/);
  });
});
