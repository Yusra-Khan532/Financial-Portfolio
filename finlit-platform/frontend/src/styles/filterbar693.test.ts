// Task #693 (Chinmay, 13 Dec 2026, /funds): "make these headers in bright green colour and ther big red box shows how size of boxes are not aligned so
// correct that". Two causes, both tested here:
//  1. each control of the shared filter bar's row kept its own height from its own stylesheet (44, 42, 38 px), so the boxes and their labels sat at three
//     heights; now one height (--fb-h) for every control and one size for every label, in the bar's bright green;
//  2. the filter bar (filterbar656.css) and the Feedback page (feedback.css) both styled the same unscoped class names (.fb-q, .fb-row, .fb-seg, .fb-pill,
//     .fb-count, .fb-err, .fb-chip, .fb-done): after a visit to /feedback the /funds search became a box inside a box, Plan and Option became pills and the
//     row broke (and the other way round). Each side's rules are now scoped to its own root.
import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { describe, expect, it } from "vitest";

const read = (f: string) => readFileSync(resolve(__dirname, f), "utf8").replace(/\/\*[\s\S]*?\*\//g, "");
const bar = read("filterbar656.css"), feedback = read("feedback.css");

/** Every class name a stylesheet styles at the start of a selector (unscoped): ".fb-row {", ", .fb-q legend". */
function unscoped(css: string): Set<string> {
  const out = new Set<string>();
  for (const block of css.split("}")) {
    const sel = block.split("{")[0];
    if (!sel || sel.trim().startsWith("@")) continue;
    for (const s of topLevel(sel)) { const m = s.trim().match(/^\.(fb-[\w-]+)/); if (m) out.add(m[1]); }
  }
  return out;
}
/** A selector list split at its own commas, not at those inside :is( ... ). */
function topLevel(sel: string): string[] {
  const parts: string[] = []; let depth = 0, cur = "";
  for (const ch of sel) {
    if (ch === "(") depth++; else if (ch === ")") depth--;
    if (ch === "," && depth === 0) { parts.push(cur); cur = ""; } else cur += ch;
  }
  return [...parts, cur];
}
const classes = (css: string) => new Set([...css.matchAll(/\.(fb-[\w-]+)/g)].map((m) => m[1]));

describe("task #693: the filter bar and the Feedback page never style each other's elements", () => {
  it("no class name is styled unscoped by one sheet while the other sheet also uses it", () => {
    const inBar = classes(bar), inFeedback = classes(feedback);
    const shared = [...inBar].filter((c) => inFeedback.has(c));
    expect(shared.length).toBeGreaterThan(0);                                   // the same names are still used on both sides ...
    for (const c of shared) {
      expect(unscoped(feedback), `feedback.css styles .${c} outside .fb`).not.toContain(c);       // ... but only under each side's own root
      expect(unscoped(bar), `filterbar656.css styles .${c} outside the bar`).not.toContain(c);
    }
  });
  it("the Feedback page's rules sit under its root (.wrap.fb), the bar's under .fbar / .fb-sheet / .fb-tools", () => {
    expect(feedback).toMatch(/\.fb \.fb-q \{/);
    expect(feedback).toMatch(/\.fb \.fb-row \{/);
    expect(bar).toMatch(/:is\(\.fbar, \.fb-sheet\) \.fb-row \{ display: flex; flex-wrap: wrap; align-items: flex-end;/);
    expect(bar).toMatch(/\.fb-tools \.fb-chip \{/);
  });
});

describe("task #693: the row's labels are bright green and its boxes one height", () => {
  it("the labels: one size, the action green in light, the gain green in dark, on the bar and in the phone's sheet", () => {
    expect(bar).toMatch(/:is\(\.fbar, \.fb-sheet\) \{ --fb-head: var\(--btn-bg\); --fb-h: 40px; \}/);
    expect(bar).toMatch(/:root:not\(\[data-theme="light"\]\) :is\(\.fbar, \.fb-sheet\) \{ --fb-head: var\(--gain\); \}/);
    expect(bar).toMatch(/:is\(\.fbar, \.fb-sheet\) :is\(\.fb-sl, \.fb-range legend, \.mf-pick > \.label\) \{[^}]*color: var\(--fb-head\);[^}]*font: 700 var\(--fs-12\)\/16px/);
  });
  it("every control of the row is --fb-h tall: the search, the Fund house menu, the drop-downs, Plan and Option, and the action buttons", () => {
    expect(bar).toMatch(/\.fbar \.fb-row \.mf-search \{ height: var\(--fb-h\); min-height: var\(--fb-h\);/);
    expect(bar).toMatch(/\.fbar \.fb-row \.mf-pick-b, \.fbar \.fb-row \.fb-dbtn \{ height: var\(--fb-h\); min-height: var\(--fb-h\);/);
    expect(bar).toMatch(/\.fbar \.fb-row \.fb-seg \.seg \{ height: var\(--fb-h\);/);
    expect(bar).toMatch(/\.fbar \.fb-acts \.btn, \.fbar \.fb-show \{ min-height: var\(--fb-h\); height: var\(--fb-h\); \}/);
  });
  it("the phone's bottom sheet keeps its 44 px buttons (the bar's 30 px segment rule does not reach it)", () => {
    expect(bar).toMatch(/^\.fbar \.fb-seg \.seg button \{ min-height: 30px; \}/m);
    expect(bar).toMatch(/\.fb-sheet \.seg button, \.fb-sheet \.fb-range input[^{]*\{ min-height: 44px; \}/);
  });
});
