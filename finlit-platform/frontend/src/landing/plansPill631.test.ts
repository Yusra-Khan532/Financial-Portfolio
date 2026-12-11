// Task #631 PL3 (UI/UX audit, 9 Dec 2026): "'Launching soon' at 11.5px wraps to two lines; the Platinum colour dot is nearly invisible on dark".
// On live (10 Dec): the pill was 11.5px and two lines tall from 761px to 1099px; on the dark page Platinum's mark (#3e4a5c) read 1.97:1 and
// Equity Portfolio's (#6b43b0) 2.58:1 against #0d1b15.
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { describe, expect, it } from "vitest";

const read = (f: string) => readFileSync(join(process.cwd(), "src", f), "utf8");
const css = read("landing/landing-overrides.css"), tokens = read("styles/ui-tokens.css");
const lum = (h: string) => { const c = [1, 3, 5].map((i) => parseInt(h.slice(i, i + 2), 16) / 255).map((v) => (v <= 0.03928 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4)); return 0.2126 * c[0] + 0.7152 * c[1] + 0.0722 * c[2]; };
const ratio = (a: string, b: string) => { const [x, y] = [lum(a), lum(b)].sort((m, n) => n - m); return (x + 0.05) / (y + 0.05); };

describe("task #631 PL3: the plan table's Launching soon pill and plan marks", () => {
  it("the pill is 12px and, in the header, compact enough to stay on one line from 1000px", () => {
    expect(css).toContain(".lq-pr-soon em{font-size:var(--fs-12)}");
    expect(css).toContain(".lq-head .lq-pr-soon em{padding:4px 6px;letter-spacing:0}");
    expect(css).toContain("@media (min-width:1000px) and (max-width:1099px){.lq-head .lq-pr-soon em{white-space:nowrap;max-width:none}}");
  });
  it("on the dark page Platinum's and Equity Portfolio's marks use the menu's dark plan colours, at 3:1 or more", () => {
    const plat = tokens.match(/--ui-plan-platinum-dk: (#[0-9a-f]{6});/)![1], eq = tokens.match(/--ui-plan-equity-dk: (#[0-9a-f]{6});/)![1];
    expect(ratio("#3e4a5c", "#0d1b15")).toBeLessThan(3);   // the old marks
    expect(ratio("#6b43b0", "#0d1b15")).toBeLessThan(3);
    expect(ratio(plat, "#0d1b15")).toBeGreaterThanOrEqual(3);
    expect(ratio(eq, "#0d1b15")).toBeGreaterThanOrEqual(3);
    expect(css).toContain(':root[data-theme="dark"] .lq-head .lq-p i[style*="3e4a5c"]{background:var(--ui-plan-platinum-dk)!important}');
    expect(css).toContain(':root[data-theme="dark"] .lq-head .lq-p i[style*="6b43b0"]{background:var(--ui-plan-equity-dk)!important}');
    expect(css).toContain(':root[data-theme="dark"] :is(.lq-pv, .lq-bun-pl span)[style*="6b43b0"]{--pc:var(--ui-plan-equity-dk)!important}');
  });
});
