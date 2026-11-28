import { readFileSync } from "node:fs";
import { join } from "node:path";
import { describe, expect, it } from "vitest";

const css = readFileSync(join(process.cwd(), "src/styles/outlook.css"), "utf8");

describe("outlook layout with Build your own growth model (task #395: the assumptions full width above the charts, the charts side by side)", () => {
  it("no longer puts the assumptions in a sticky column beside the charts (tasks #55, #99 and #184 replaced by the brief's order)", () => {
    expect(css).not.toMatch(/\.ol-top\.ol-split/);
    expect(css).not.toMatch(/\.ol-assume \{[^}]*position: sticky/);
    expect(readFileSync(join(process.cwd(), "src/pages/Outlook.tsx"), "utf8")).not.toMatch(/ol-top|ol-split/);
  });
  it("lays the two charts out as two equal columns, stacked under 1100px, and the two assumption groups the same way", () => {
    expect(css).toMatch(/\.olv \.ol-charts \{ grid-template-columns: repeat\(2, minmax\(0, 1fr\)\); gap: 12px;/);
    expect(css).toMatch(/\.ol-asgs \{ display: grid; grid-template-columns: repeat\(2, minmax\(0, 1fr\)\);/);
    expect(css).toMatch(/@media \(max-width: 1100px\) \{[^@]*\.olv \.ol-charts, \.ol-asgs, \.olv \.ol-pair \{ grid-template-columns: minmax\(0, 1fr\); \}/);
  });
  it("never uses the site's sidebar class (.side): it made the whole top section sticky, height-limited and clipped, so the tables slid over the charts (task #99)", () => {
    expect(css).not.toMatch(/\.ol-top\.side/);
    expect(readFileSync(join(process.cwd(), "src/pages/Outlook.tsx"), "utf8")).not.toMatch(/ol-top[^\n]*" side"/);
  });
});
