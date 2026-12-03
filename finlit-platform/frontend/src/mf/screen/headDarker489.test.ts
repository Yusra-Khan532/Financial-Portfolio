// Task #489 (team, 1 Dec 2026, red box on the Mutual Fund Screener's heading row): "make this darker and it shall feel that it is column".
// jsdom does not apply imported CSS, so the rules are read from the style files; the colours are checked in a browser on the live page.
import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { describe, expect, it } from "vitest";

const css = (f: string) => readFileSync(resolve(__dirname, "../../styles", f), "utf8");
const classes = (sel: string) => (sel.match(/\./g) ?? []).length;
// hex -> relative luminance, for "darker than the rows"
const lum = (hex: string) => {
  const c = [1, 3, 5].map((i) => parseInt(hex.slice(i, i + 2), 16) / 255).map((v) => (v <= 0.03928 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4));
  return 0.2126 * c[0] + 0.7152 * c[1] + 0.0722 * c[2];
};

describe("task #489: the screener's heading row is darker, so it reads as the column headings", () => {
  const t = css("task489.css");

  it("1, 3: the whole heading row (the pinned Fund cell too) takes its own header colour", () => {
    expect(t).toMatch(/\.mfs-table\.mfs-table thead th,\s*\.mfs-table\.mfs-table thead th\.mfs-n\s*\{[^}]*background:\s*var\(--mfs-head\)/);
  });

  it("3: it outranks the old var(--s2) rules by weight, not by load order", () => {
    const sel = /([^{}]*)\{[^}]*var\(--mfs-head\)/.exec(t)![1].split(",").map((s) => s.trim());
    expect(classes(sel[0])).toBeGreaterThan(classes(".mfs-table thead th"));
    expect(classes(sel[1])).toBeGreaterThan(classes(".mfs-table thead th.mfs-n"));
    expect(css("mfscreen.css")).toContain(".mfs-table thead th, .mfs-table thead th.mfs-n { background: var(--s2); }");
  });

  it("4: light, one step darker than today: --s3, under rows of --s1", () => {
    expect(t).toMatch(/^\.mfs-table\s*\{\s*--mfs-head:\s*var\(--s3\);\s*\}/m);
    const light = /:root\[data-theme="light"\]\s*\{[^}]*--s1:\s*(#[0-9A-Fa-f]{6});\s*--s2:\s*(#[0-9A-Fa-f]{6});\s*--s3:\s*(#[0-9A-Fa-f]{6})/.exec(css("luxe.css"))!;
    const [s1, s2, s3] = [light[1], light[2], light[3]];
    expect(lum(s3)).toBeLessThan(lum(s2));   // darker than the old header
    expect(lum(s3)).toBeLessThan(lum(s1));   // darker than the rows
  });

  it("1, 2: dark, darker than the rows (the old header was lighter than them and read as one more row)", () => {
    expect(t).toMatch(/:root:not\(\[data-theme="light"\]\) \.mfs-table\s*\{\s*--mfs-head:\s*var\(--thead-deep, var\(--s2\)\);/);
    const green = css("site-green.css");
    const g = /--s1:\s*(#[0-9A-Fa-f]{6});\s*--s2:\s*(#[0-9A-Fa-f]{6})/.exec(green)!;
    const head = /--thead-deep:\s*(#[0-9A-Fa-f]{6});/.exec(green)![1];
    expect(lum(head)).toBeLessThan(lum(g[1]));
    expect(lum(g[2])).toBeGreaterThan(lum(g[1]));   // the cause: --s2 sat above the rows
  });

  it("3: opaque colours only (the header is sticky, the figures scroll under it)", () => {
    expect(t).not.toMatch(/transparent|rgba\(/);
  });

  it("5, 6: only the heading row changes, nothing in the rows or the figures' colours", () => {
    expect(t).not.toMatch(/tbody|mfs-t-pos|mfs-t-neg|width|height|padding/);
    expect(readFileSync(resolve(__dirname, "Results.tsx"), "utf8")).toContain('import "../../styles/task489.css";');
  });
});
