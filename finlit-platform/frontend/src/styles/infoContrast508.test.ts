// Task #508 ("make i buttons everywhere darker so people can see"): every (i) button on the site takes its letter and ring from two tokens that follow the
// theme, instead of the faint --faint letter and the 2.1:1 / 2.5:1 --border-strong ring it had.
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { describe, expect, it } from "vitest";

const css = (f: string) => readFileSync(join(process.cwd(), "src", f), "utf8");
const rule = (text: string, sel: string) => { const i = text.indexOf("\n" + sel + " {");   /* the rule that starts a line, not .chip.info */ expect(i, sel).toBeGreaterThan(-1); return text.slice(i, text.indexOf("}", i)); };

// [file, selector] of every (i) button's resting style
const ALL: [string, string][] = [
  ["styles/finlit.css", ".info"], ["discovery/discover.css", ".dsc-ib"], ["styles/prism-card.css", ".pai2-i"], ["styles/fundcompare548.css", ".mfc .mfc-ib"],
  ["styles/task374.css", ".mf-na-i"], ["styles/qbuilder.css", ".qbv .info"], ["styles/revenue-cash.css", ".rcx-i"], ["styles/presets.css", ".psx-i"],
  ["styles/presets.css", "button.psx-i"], ["styles/nav43.css", ".nv-i"], ["styles/sectors-pack.css", ".sp-i"], ["styles/dth.css", ".dth-i"],
];

describe("task #508: every i button reads clearly", () => {
  it("the two tokens exist, follow the theme's secondary text colour, and keep the ring above 3:1", () => {
    const t = css("styles/ui-tokens.css");
    expect(t).toMatch(/--ui-info-ink: var\(--muted\);/);
    expect(t).toMatch(/--ui-info-ring: color-mix\(in srgb, var\(--muted\) 72%, transparent\);/);
  });
  it.each(ALL)("%s %s takes its ring and letter from the tokens", (f, sel) => {
    const r = rule(css(f), sel);
    expect(r).toMatch(/border(-color)?:[^;]*var\(--ui-info-ring\)/);
    if (sel !== ".dth-i") expect(r).toMatch(/color: var\(--ui-info-ink\)/);   // Discover themes' i already used the full text colour
    expect(r).not.toMatch(/color: var\(--faint\)/);
  });
  it("task #553: the old header menus' i (.ddq-b) is gone with them; the one header shows a row's line in its footer line", () => {
    expect(css("styles/tools.css")).not.toMatch(/\.ddq-b/);
  });
  it("no other (i) button style is left on the faint colours", () => {
    for (const [f, sel] of ALL) expect(rule(css(f), sel)).not.toMatch(/border: 1px solid var\(--border(-strong)?\)[;,]/);
  });
});
