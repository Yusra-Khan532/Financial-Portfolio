import { readFileSync } from "node:fs";
import { join } from "node:path";
import { describe, expect, it } from "vitest";

// Task #84 set Rules, examples, query. Task #501 (2 Dec 2026) replaces that order with the brief's: guide, examples, Build your query, results,
// save, My saved baskets, then the rules; on a phone the examples are one column (the brief), no longer a sideways row.
const css = readFileSync(join(process.cwd(), "src/styles/qbuilder.css"), "utf8");
const page = readFileSync(join(process.cwd(), "src/pages/QueryBuilder.tsx"), "utf8");

describe("Query builder page flow (task #501)", () => {
  it("is the guide, then the examples, then Build your query, then the save panel, My saved baskets and last the rules", () => {
    const at = (s: string) => page.indexOf(s);
    const order = [at("<QbGuide "), at('className="card qb-examples"'), at('className="card qb-ed"'), at('className="card qb-res"'), at('className="card qb-save"'), at("<BasketsView "), at("<QueryRules ")];
    for (const i of order) expect(i).toBeGreaterThan(0);
    expect(order).toEqual([...order].sort((a, b) => a - b));
  });
  it("the examples are a grid: 3 even columns on a desktop (nine strategies, three rows), 2 on a tablet, 1 on a phone; the old sideways row is gone", () => {
    expect(css).toMatch(/\.qb-exgrid \{ display: grid; grid-template-columns: repeat\(3, minmax\(0, 1fr\)\); gap: 12px; \}/);
    expect(css).toMatch(/@media \(max-width: 900px\) \{ \.qb-exgrid \{ grid-template-columns: repeat\(2, minmax\(0, 1fr\)\); \}/);
    expect(css).toMatch(/@media \(max-width: 640px\) \{[^@]*\.qb-exgrid, [^{]*\{ grid-template-columns: minmax\(0, 1fr\); \}/);
    expect(css).not.toMatch(/\.qb-ex \{ flex: 0 0 78%;/);
  });
});
