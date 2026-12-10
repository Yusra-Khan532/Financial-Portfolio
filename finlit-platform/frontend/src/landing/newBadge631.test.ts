// Task #631 DS5 (same cause elsewhere): the "New" badge's 12px text was white on the dark theme's mint (#4fc08c), 2.27:1 (AA needs 4.5:1 for small
// text). In the dark theme its text is dark green. The audit's muted-caption contrast itself measured 6.8:1 or better on live in both themes.
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { describe, expect, it } from "vitest";

const lum = (hex: string) => {
  const [r, g, b] = [0, 2, 4].map((i) => parseInt(hex.slice(i, i + 2), 16) / 255).map((x) => (x <= 0.03928 ? x / 12.92 : ((x + 0.055) / 1.055) ** 2.4));
  return 0.2126 * r + 0.7152 * g + 0.0722 * b;
};
const ratio = (a: string, b: string) => { const [x, y] = [lum(a), lum(b)].sort((m, n) => n - m); return (x + 0.05) / (y + 0.05); };

describe("the New badge reads at AA in the dark theme (task #631 DS5)", () => {
  const css = readFileSync(join(__dirname, "landing-overrides.css"), "utf8");
  it("sets the dark theme's text-on-mint colour on the badge, in the dark theme only", () => {
    expect(css).toContain(':root[data-theme="dark"] .lp-new{color:var(--action-on-primary)}');
    const green = readFileSync(join(__dirname, "../styles/site-green.css"), "utf8");
    const m = green.match(/:root\[data-theme="dark"\] \{[^}]*--action-on-primary: #([0-9A-Fa-f]{6});/);
    expect(m).not.toBeNull();
    expect(ratio(m![1].toLowerCase(), "4fc08c")).toBeGreaterThanOrEqual(4.5);
    expect(ratio("ffffff", "4fc08c")).toBeLessThan(4.5);   // why: white on the mint was 2.27:1
  });
});
