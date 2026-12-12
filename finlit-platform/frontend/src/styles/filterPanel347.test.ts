// Task #347 (23 Nov 2026): the categories and filters as one filter panel on the left of the table, with a search box at the top; "Hide filters" folds
// it to a "Show filters" handle in the same place (never on the table); the fund types as sections; the choice remembered in this browser.
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { describe, expect, it } from "vitest";

const page = readFileSync(join(__dirname, "..", "pages", "Funds.tsx"), "utf8");
const dash = readFileSync(join(__dirname, "..", "mf", "Dashboard.tsx"), "utf8");

describe("Mutual funds filter panel (task #347)", () => {
  // Task #656 (team review, 12 Dec 2026): "Filters move from a left column into a full-width bar above the table". The panel's parts (search, the
  // frequently visited funds, the fund types, the other filters) are all in the bar now, and Hide filters folds it to one line, remembered as before.
  it("task #656: the filters are one bar above the list, with search, the quick screens, the fund types and the other filters", () => {
    const bar = page.indexOf("<FundsBar "), main = page.indexOf('<div className="mf-main mf-full">');
    expect(bar).toBeGreaterThan(0); expect(main).toBeGreaterThan(bar);
    expect(page).not.toContain('<aside className="mf-side"');
    const fb = readFileSync(join(__dirname, "..", "mf", "FundsBar.tsx"), "utf8");
    for (const part of ['role="search"', "<FrequentFunds bar", '<FbDrop label="Fund type"', '<Pick label="Fund house"', '<FbSeg label="Plan"', '<FbSeg label="Option"', '<FbDrop label="Return range"', '<FbChoices name="Status"']) expect(fb).toContain(part);
    expect(page.slice(main)).not.toMatch(/Show filters|<CategoryPicker|<Controls /);   // nothing of the filters inside the list or on the table
  });
  it("task #656: Hide filters folds the bar to one line in the same place; remembered in this browser", () => {
    const fb = readFileSync(join(__dirname, "..", "components", "filterbar", "FilterBar.tsx"), "utf8");
    expect(fb).toContain("onClick={() => { setMoreOpen(false); setHidden(true); }}>Hide filters</button>");
    expect(fb).toContain('localStorage.setItem(KEY(id), h ? "hidden" : "open")');
    expect(readFileSync(join(__dirname, "..", "mf", "FundsBar.tsx"), "utf8")).toContain('<FilterBar id="funds"');
  });
  it("the fund types as sections; opening one shows that type (task #362: all start closed, one open at a time)", () => {
    expect(dash).toContain('<section className="mf-catpick mf-catside" aria-label="Choose categories">');
    expect(dash).toMatch(/aria-expanded=\{open\}[^>]*onClick=\{\(\) => \{ if \(open\) \{ setExp\(null\); return; \} if \(!used\) onTab\(t\.key\); setExp\(t\.key\); \}\}/);
  });
});
