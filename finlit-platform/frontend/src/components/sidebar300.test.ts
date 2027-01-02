// Task #300 (the team, 21 Nov 2026: "why are the i hidden for sub feature of a feature … when we hover over the subfeature then i is seen but i shall
// be present all the time"): every page row's i in the menus shows at all times. Task #499 (developer file 43, Part H) keeps that: the i's glyph is always
// readable (--faint, 6.1:1) and only its ring turns stronger on a hovered or focused row; page names stay on one line (Part E's "Fit").
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { describe, expect, it } from "vitest";

const css = readFileSync(join(__dirname, "..", "styles", "nav43.css"), "utf8").replace(/\/\*[\s\S]*?\*\//g, "");

describe("task #300: the menus' i and page names (task #499's menus)", () => {
  it("never hides a row's i until hover", () => {
    expect(css).not.toMatch(/\.nv-i(?![\w-])[^{]*\{[^}]*(opacity:\s*0|visibility:\s*hidden|display:\s*none)/);
    expect(css).toMatch(/\.nv-i \{[^}]*color: var\(--ui-info-ink\)/);   // task #508: the clearer i colour everywhere
  });
  it("keeps a page name on one line", () => {
    expect(css).toMatch(/\.nv-row-t \{ min-width: 0; white-space: nowrap;/);
  });
});
