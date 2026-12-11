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

describe("task #520: the year table and the key takeaways at the same level", () => {
  it("gives both cards one height (no more align-items: start) and the table card the full width when there are no takeaways", () => {
    expect(css).toMatch(/\.olv \.ol-pair \{ align-items: stretch; \}/);
    expect(css).toMatch(/\.olv \.ol-pair > :only-child \{ grid-column: 1 \/ -1; \}/);
  });
  it("sets the takeaways title at the table title's size (the smaller h3 size put it on a different line)", () => {
    expect(css).not.toMatch(/\.ol-take > h2 \{[^}]*font-size/);
  });
  it("frames the takeaways like the table, from its top edge to the end of the table card's note, as one shared grid from 1101px", () => {
    expect(css).toMatch(/\.olv \.ol-take-l \{ flex: 1;[^}]*border: 1px solid var\(--border\); border-radius: var\(--r-ctl\);/);
    expect(css).toMatch(/\.olv \.ol-take-l li \{[^}]*min-height: 40px; padding: 8px 12px; border-bottom: 1px solid var\(--border\); font-size: var\(--fs-12\);/);
    const sub = css.slice(css.indexOf("@supports (grid-template-rows: subgrid)"));
    expect(sub).toMatch(/@media \(min-width: 1101px\)/);
    expect(sub).toMatch(/\.olv \.ol-pair > \.card \{ display: grid; grid-row: span 3; grid-template-rows: subgrid;/);
    expect(sub).toMatch(/\.olv \.ol-pair \.ol-yy \{ margin-top: 0; \}/);
    expect(sub).toMatch(/\.olv \.ol-pair > \.ol-take > \.ol-take-l \{ grid-row: 2 \/ span 2; align-self: stretch; \}/);
  });
});
