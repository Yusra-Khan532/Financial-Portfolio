// Task #341 PR D (the Mutual Funds refinement prompt, section 14): the scheme table keeps its header in view while it scrolls down (desktop), names at
// most two lines with the full name on hover, figures at 13px, a raised header; the pager's current page clearly marked (aria-current, not .on).
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { describe, expect, it } from "vitest";

const tsx = readFileSync(join(__dirname, "..", "mf", "FundTable.tsx"), "utf8");
const css = readFileSync(join(__dirname, "mf341.css"), "utf8").replace(/\/\*[\s\S]*?\*\//g, "");

describe("Mutual funds scheme table (task #341 PR D)", () => {
  it("the table box is the tall one, so the header sticks; a phone keeps one page scroll", () => {
    // task #624 (MF-10): the header now follows the page (pinned under the top bar) instead of a tall inner box; one page scroll at every width
    expect(tsx).toMatch(/<HScroll label="schemes table" className="mf-tw" pinBelow="header\.top, \.ma-hub[^"]*"[^>]* pinCells>/);   // task #656: also under the sticky filter bar
    expect(css).toMatch(/@media \(max-width: 760px\) \{ \.mf-list \.tw\.tw-tall \{ max-height: none; \} \}/);
    expect(css).toMatch(/\.mf-list \.tw-tall thead th:first-child \{ z-index: 5; \}/);
  });
  it("scheme names at most two lines with the full name on hover; figures at 13px", () => {
    expect(tsx).toContain("<Link to={`/funds/${r.code}`} title={displayName(r.name)}>{displayName(r.name)}</Link>");   // task #542 item 12: names in capitals, for display
    expect(css).toMatch(/\.mf-list \.mf-table \.mf-nm > a \{ display: -webkit-box; -webkit-line-clamp: 2;/);
    expect(css).toMatch(/\.mf-list \.mf-table td\.num \{ font-size: var\(--fs-13\); \}/);
  });
  it("pager: 36px buttons, the current page marked by aria-current", () => {
    expect(css).toMatch(/\.mf-list \.mf-pages \.btn\[aria-current="page"\] \{/);
    expect(css).toMatch(/\.mf-list \.mf-pages \.btn \{ min-width: 36px; min-height: 36px;/);
  });
});
