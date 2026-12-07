import { readFileSync } from "node:fs";
import { join } from "node:path";
import { describe, expect, it } from "vitest";

// Task #583 (team, 7 Dec 2026, the mutual fund list /funds: "there is a slight gap and is transparent completely makes it a major issue").
// The table's header rows ("Returns" above the column names) stick one by one inside the scroll box, the second at --hr1. Where a row ends
// part-way through a screen pixel (a 45.19 px row; Windows at 125 or 150 %) the soft edges of the two rows left a thin slit between them and the
// fund rows scrolling underneath showed through it (measured live: up to 56/255 on /funds, 33/255 on the stock screener; 8-12 and 3-4 with this).
// The cure, as Discover's tables have it (discover.css, task #505): the upper row is raised over the lower one, and the lower row lays a strip of
// its own colour over the seam, under the raised row. These tests lock that in, and fail on the CSS before the fix.
const SRC = new URL("../", import.meta.url).pathname;
const css = readFileSync(join(SRC, "styles/frozen.css"), "utf8").replace(/\/\*[\s\S]*?\*\//g, "");
const rule = (sel: string) => {
  for (const m of css.matchAll(/([^{}]*)\{([^{}]*)\}/g)) if (m[1].trim() === sel) return m[2];
  return null;
};
const z = (sel: string) => Number(rule(sel)?.match(/z-index:\s*(\d+)/)?.[1]);

describe("task #583: no slit between the sticky header rows of a tall table", () => {
  it("each header row is its own layer, and every upper row sits above the row below it", () => {
    const base = rule(".tw-tall thead tr");
    expect(base, "the header rows are not their own layers (the bug: the rows under the header showed through the slit)").not.toBeNull();
    expect(base).toMatch(/position:\s*relative/);
    expect(z(".tw-tall thead tr:nth-last-child(2)")).toBeGreaterThan(z(".tw-tall thead tr"));                     // two rows: the group row over the column names
    expect(z(".tw-tall thead tr:nth-last-child(3)")).toBeGreaterThan(z(".tw-tall thead tr:nth-last-child(2)"));   // three rows (the Advanced screen)
    expect(z(".tw-tall thead tr")).toBeGreaterThanOrEqual(3);   // above the frozen body cells (z-index 2), as the sticky header cells were
  });

  it("each lower row lays a strip of its own colour across the seam, reaching into its own top padding", () => {
    const d = rule(".tw-tall thead tr + tr th::after");
    expect(d, "the strip over the seam is missing").not.toBeNull();
    expect(d).toMatch(/content:\s*""/);
    expect(d).toMatch(/position:\s*absolute/);
    expect(d).toMatch(/top:\s*-3px/);                // 3 px above its top edge, under the raised row: covers a slit of up to 3 px
    expect(d).toMatch(/height:\s*6px/);              // and 3 px inside its own top padding, so the strip has no edge of its own at the seam
    expect(d).toMatch(/left:\s*0/);
    expect(d).toMatch(/right:\s*0/);
    expect(d).toMatch(/background:\s*inherit/);      // the cell's own colour, light and dark alike
    expect(d).toMatch(/pointer-events:\s*none/);     // never takes a click meant for the sort buttons
  });

  it("the header cells stay sticky and opaque, and the second row still sticks at the first row's measured height", () => {
    const th = rule(".tw-tall thead th");
    expect(th).toMatch(/position:\s*sticky/);        // positioned, so the strip is placed against its own cell
    expect(th).toMatch(/background:\s*var\(--s1\)/);
    expect(rule(".tw-tall thead tr:nth-child(2) th")).toMatch(/top:\s*var\(--hr1/);
    expect(css).not.toMatch(/thead tr:first-child th::after/);   // the top row gets no strip: nothing hangs above the header
  });
});
