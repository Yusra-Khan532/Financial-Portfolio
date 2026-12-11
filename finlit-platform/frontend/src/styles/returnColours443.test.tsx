// @vitest-environment jsdom
// Task #443 (team, 28 Nov 2026, the Mutual funds list): "i see colour coding issues it is not uniform accross and is not following a pattern. if red is
// to be given then it has to be given properly". In dark, a return on a Growth row (a tinted cell) was drawn in cream while the same return on an IDCW
// row (no tint) was drawn green or red, so a fall of 2.30% read white on one row and red on the next. Now a return figure takes its sign colour in
// every row and both themes, and stays at 4.5:1 or better on its cell's strongest tint.
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { render } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { Fig } from "../mf/Bits";

const SRC = join(__dirname, "..");
const noComments = (s: string) => s.replace(/\/\*[\s\S]*?\*\//g, "");
const mf = noComments(readFileSync(join(SRC, "styles/mf.css"), "utf8"));

type RGB = [number, number, number];
const hex = (h: string): RGB => [1, 3, 5].map((i) => parseInt(h.slice(i, i + 2), 16)) as RGB;
const mix = (a: RGB, b: RGB, p: number): RGB => a.map((v, i) => v * p + b[i] * (1 - p)) as RGB;
const lum = (c: RGB) => { const f = (v: number) => { v /= 255; return v <= 0.03928 ? v / 12.92 : Math.pow((v + 0.055) / 1.055, 2.4); }; return 0.2126 * f(c[0]) + 0.7152 * f(c[1]) + 0.0722 * f(c[2]); };
const cr = (a: RGB, b: RGB) => { const x = lum(a), y = lum(b); return (Math.max(x, y) + 0.05) / (Math.min(x, y) + 0.05); };
// site-green.css (dark surfaces, text) and finlit.css (--gain / --loss, light surfaces)
const D = { s1: hex("#0D1B15"), gain: hex("#4FC08C"), loss: hex("#F2878F"), scale: 0.66 };
const L = { s1: hex("#FCFAF5"), text: hex("#1C1A15"), gain: hex("#1F6B49"), loss: hex("#A12E26"), scale: 1 };
const STRONGEST = 0.30;   // FundTable's tint: 8% + k * 22%, k = 1 for the column's largest move

describe("task #443: a return figure keeps its sign colour in every row and both themes", () => {
  it("no rule turns a tinted return figure cream (the dark override is gone)", () => {
    expect(mf).not.toMatch(/td\.mf-tinted\s*:is\(\.pos,\s*\.neg\)\s*\{\s*color:\s*var\(--text\)/);
    expect(mf).not.toMatch(/td\.mf-tinted \.(pos|neg) \{ color: var\(--text\)/);
  });
  it("in light a tinted cell's figure is its sign colour deepened a quarter toward --text", () => {
    expect(mf).toContain(':root[data-theme="light"] .mf-table td.mf-tinted .pos { color: color-mix(in srgb, var(--gain) 75%, var(--text)); }');
    expect(mf).toContain(':root[data-theme="light"] .mf-table td.mf-tinted .neg { color: color-mix(in srgb, var(--loss) 75%, var(--text)); }');
  });
  it("every figure reads 4.5:1 or more on the strongest tint of its own colour", () => {
    expect(cr(D.gain, mix(D.gain, D.s1, STRONGEST * D.scale))).toBeGreaterThanOrEqual(4.5);
    expect(cr(D.loss, mix(D.loss, D.s1, STRONGEST * D.scale))).toBeGreaterThanOrEqual(4.5);
    expect(cr(mix(L.gain, L.text, 0.75), mix(L.gain, L.s1, STRONGEST))).toBeGreaterThanOrEqual(4.5);
    expect(cr(mix(L.loss, L.text, 0.75), mix(L.loss, L.s1, STRONGEST))).toBeGreaterThanOrEqual(4.5);
    expect(cr(L.gain, mix(L.gain, L.s1, STRONGEST))).toBeLessThan(4.5);   // why light deepens the ink
  });
  it("a fall is marked red and a rise green by the same helper on every row (own figure or the Growth option's)", () => {
    const { container } = render(<><Fig v={-2.3} /><Fig v={11.82} /><Fig v={0} /></>);
    const spans = [...container.querySelectorAll("span")];
    expect(spans.map((s) => s.className)).toEqual(["neg", "pos", ""]);
    expect(spans[0].textContent).toBe("−2.30%");
  });
});
