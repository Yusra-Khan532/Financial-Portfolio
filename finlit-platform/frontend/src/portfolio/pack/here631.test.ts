// Task #631 PO3: "'You are here' label at 2.57:1." On the equity portfolio's view cards the open view's pill was the dark theme's surface colour
// (#0D1B15) on the view colour, 2.6:1 (teal), 2.7:1 (indigo). In dark it is now the page's text on the view colour mixed 70% with the surface, as
// the fund and ETF cards already do (mf389.css). Q1: the query builder's checkbox was the browser's 13px box; it is 18px as the site's forms.
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { describe, expect, it } from "vitest";

const src = (p: string) => readFileSync(join(process.cwd(), "src", p), "utf8");
const hex = (h: string) => [1, 3, 5].map((i) => parseInt(h.slice(i, i + 2), 16));
const lum = (c: number[]) => { const [r, g, b] = c.map((x) => x / 255).map((x) => (x <= 0.03928 ? x / 12.92 : ((x + 0.055) / 1.055) ** 2.4)); return 0.2126 * r + 0.7152 * g + 0.0722 * b; };
const ratio = (a: number[], b: number[]) => { const [x, y] = [lum(a), lum(b)].sort((m, n) => n - m); return (x + 0.05) / (y + 0.05); };
const mix = (a: number[], b: number[], p: number) => a.map((v, i) => Math.round(v * p + b[i] * (1 - p)));
// the live dark theme's surface and text (measured on finlitventures.com, 11 Dec 2026)
const S1 = hex("#0D1B15"), TEXT = hex("#F3EEE2");
const views = Object.values(JSON.parse(src("portfolio/ViewKit.tsx").match(/export const VIEW_COLOR = (\{[^}]+\})/)![1].replace(/(\w+):/g, '"$1":'))) as string[];

describe("task #631 PO3: the dark 'You are here' pill reads at 4.5:1 or more", () => {
  const css = src("portfolio/pack/eq385.css");
  it("the old pill (surface colour on the view colour) was under 4.5:1 for two of the three views: the audit's case", () => {
    expect(views.filter((v) => ratio(S1, hex(v)) < 4.5).length).toBeGreaterThanOrEqual(2);
  });
  it("dark: the page's text on the view colour mixed 70% with the surface", () => {
    const rule = css.match(/:root\[data-theme="dark"\] \.eq \.eqc-here \{([^}]*)\}/);
    expect(rule, "a dark rule for .eqc-here").toBeTruthy();
    expect(rule![1]).toMatch(/background: color-mix\(in srgb, var\(--vc[^)]*\)\) 70%, var\(--s1\)\)/);
    expect(rule![1]).toMatch(/color: var\(--text\)/);
    for (const v of views) expect(ratio(TEXT, mix(hex(v), S1, 0.7)), v).toBeGreaterThanOrEqual(4.5);
  });
  it("light is unchanged and already reads at 4.5:1 or more", () => {
    expect(css).toContain(".eq .eqc-here { padding: 3px 8px; border-radius: var(--ui-r-pill); background: var(--vc, var(--text)); color: var(--s1); }");
    for (const v of views) expect(ratio(hex("#FDFBF6"), hex(v)), v).toBeGreaterThanOrEqual(4.5);
  });
});

describe("task #631 Q1: the query builder's checkbox", () => {
  it("is 18px, as the site's forms, not the browser's 13px", () => {
    const rule = src("styles/qbuilder.css").match(/\.qb-check input \{([^}]*)\}/)![1];
    expect(rule).toMatch(/width: 18px/); expect(rule).toMatch(/height: 18px/); expect(rule).toMatch(/flex: none/);
  });
});
