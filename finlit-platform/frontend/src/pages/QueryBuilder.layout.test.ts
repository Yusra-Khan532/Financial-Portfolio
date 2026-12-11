// The Rules panel opened above the query box (owner, Nov 2026). Task #501 (2 Dec 2026): the guide sits above the examples and the box, and the full
// rules move below the box ("retain the detailed Rules for writing a query section, but move it ... below the main query editor").
import { readFileSync } from "node:fs";
import { describe, expect, it } from "vitest";

describe("query builder layout", () => {
  it("the guide comes before the query box and the full rules after it (task #501)", () => {
    const src = readFileSync(new URL("./QueryBuilder.tsx", import.meta.url), "utf8");
    const guide = src.indexOf("<QbGuide "), rules = src.indexOf("<QueryRules "), box = src.indexOf('className="card qb-ed"');
    expect(guide).toBeGreaterThan(0); expect(box).toBeGreaterThan(guide); expect(rules).toBeGreaterThan(box);
  });
});

describe("rules box state", () => {
  it("starts closed on every visit and is not remembered", () => {
    const src = readFileSync(new URL("./QueryBuilder.tsx", import.meta.url), "utf8");
    expect(src).toContain("[rulesOpen, setRulesOpen] = useState(false)");
    expect(src).not.toMatch(/localStorage[^\n]*rules/i);
  });
});
