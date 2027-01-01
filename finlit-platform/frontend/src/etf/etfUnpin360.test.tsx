// Task #360 (team, 23 Nov 2026): the ETF toolbar (search, Columns) no longer slides over the table while scrolling; with the filters hidden, a slim
// vertical Show filters sits in its own 44px column, in view while scrolling and covering nothing (as on the Mutual funds page and the screener).
// Task #656: the filters are the shared filter bar above the table; hidden, the bar is one Filters line that sticks under the site header.
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { describe, expect, it } from "vitest";

const css = readFileSync(join(__dirname, "../styles/task360.css"), "utf8");
const page = readFileSync(join(__dirname, "List.tsx"), "utf8");
describe("task #360: the ETF toolbar stays put; Show filters in its own column", () => {
  it("the toolbar is not pinned", () => { expect(css).toMatch(/\.etf-list \.etf-tools \{ position: static; \}/); });
  it("task #656: hidden filters leave one Filters line that sticks under the site header, covering nothing; no slim column and no toolbar Filters button", () => {
    const bar = readFileSync(join(__dirname, "../styles/filterbar656.css"), "utf8");
    expect(bar).toMatch(/\.fbar\.fb-min \{ position: sticky; top: var\(--fb-top, 64px\);/);
    expect(page).not.toContain("etf-showf");
    expect(page).not.toContain("etf-ftog");
    expect(page).toContain('<EtfBar state={state} data={data} update={update} onReset={resetFilters} list=');   // task #660 (F1): on a phone its sheet also holds the sort and the columns
  });
});
