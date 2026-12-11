// Task #631 G1 (UI/UX audit, 9 Dec 2026): "Chart builder uses 11px text and 13px checkboxes; four input placeholders clipped". On live (10 Dec):
// the charts' axis and label text was 11px; the measure ticks 13px; at 1023 and 1440px "Add a company or index (1/2 companies)" (382px in a
// 290px box) and "Search measures (revenue, P/E, ROE…)" (319px) were cut; at 1023px the four charts' type lists were 95px wide, cutting "Column".
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { describe, expect, it } from "vitest";

const read = (f: string) => readFileSync(join(process.cwd(), "src", f), "utf8");
const page = read("pages/GraphStudio.tsx"), charts = read("components/GraphCharts.tsx"), css = read("styles/graphs.css");

describe("task #631 G1: chart builder", () => {
  it("the charts' text is at least 12px, the type scale's smallest", () => {
    expect(charts).not.toMatch(/fontSize="(?:[0-9]|1[01])"/);
    expect(charts).not.toMatch(/fontSize=\{(?:[0-9]|1[01])\}/);
  });
  it("the two search boxes have placeholders that fit their 290px box, and the company count is its own line", () => {
    expect(page).toContain('placeholder="Add a company or index" aria-describedby="gx-co-n"');
    expect(page).toContain('placeholder="Search: revenue, P/E, ROE…"');
    expect(page).not.toContain("companies)`}");
    expect(page).toMatch(/<p className="faint gx-hint" id="gx-co-n">\{nCo\(companies\)\} of \{lim\.companies\} companies<\/p>/);
    // about 9px a character at the box's 16px: both stay well inside 290px less its padding and the filter button
    for (const ph of ["Add a company or index", "Search: revenue, P/E, ROE…"]) expect(ph.length).toBeLessThanOrEqual(26);
  });
  it("the measure ticks are 18px, like the query builder's", () => {
    expect(css).toMatch(/\.gx-list li label input\[type=checkbox\] \{ width: 18px; height: 18px;/);
  });
  it("in a chart narrower than 350px the type list takes its own row, so its choices are not cut", () => {
    expect(css).toMatch(/@media \(min-width: 641px\) \{\s*@container gxcell \(max-width: 350px\) \{\s*\.gx-cell header select \{ order: 1; flex: 1 0 100%; \}/);
  });
});
