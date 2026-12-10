// Task #612 (team, 8 Dec 2026, the Mutual fund screener): "the number shall be bigger and proerly shown like it was before this seems very small".
// Task #542 made the score column's score the shared badge at its small size: a 12px number. Before, task #378 had it at 20px. These checks keep the
// badge (number then word) with the number at 20px in that column, and the badge elsewhere unchanged.
import { readFileSync } from "node:fs";
import { describe, expect, it } from "vitest";

const read = (p: string) => readFileSync(new URL(p, import.meta.url), "utf8");
const css = read("../../styles/score612.css").replace(/\/\*[\s\S]*?\*\//g, "");
const badge = read("../../styles/scorebadge.css");

describe("task #612: the score's number as big as before in the screener's score column", () => {
  it("the number is 20px (task #378's size) and the word 13px, only inside the score column", () => {
    expect(css).toMatch(/:root \.mfs-table td\.mfs-hs \.mfs-cell \.sbx \.sbx-n \{ font-size: var\(--fs-20\);/);
    expect(css).toMatch(/:root \.mfs-table td\.mfs-hs \.mfs-cell \.sbx \{[^}]*font-size: var\(--fs-13\);/);
    for (const rule of css.match(/[^{}]+\{/g) ?? []) expect(rule).toMatch(/\.mfs-table td\.mfs-hs/);
  });
  it("the screener's results table loads the rule", () => {
    expect(read("./Results.tsx")).toMatch(/import "\.\.\/\.\.\/styles\/score612\.css";/);
  });
  it("the shared badge itself keeps its sizes (Prism, fund pages and lists are not changed)", () => {
    expect(badge).toMatch(/\.sbx\.sbx-sm \{ padding: 1px 8px; font-size: var\(--fs-12, 12px\); gap: 4px; \}/);
  });
});
