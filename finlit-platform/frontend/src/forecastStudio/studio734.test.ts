// Task #734 (14 Dec 2026): "UI DESIGN REFINEMENT — REVENUE, PROFIT & EPS FORECAST PAGE": the forecast page follows the Mutual funds page's design
// system. The page's sheet reads the /funds design values through the site's tokens (surfaces, lines, text, accent, the site's 18px / 12px corners, type and
// hover colours), keeps every hover, selection and motion rule it had, and the chart keeps its own warning and loss colours. No /funds file is touched
// (data722.test.ts: no other file names .fcs). Would have caught: a pack hex surface coming back, the pack's 12/8/7/9px corners, a dropped hover or
// selection rule, a field painted by the site's global dark field rule instead of the /funds field look.
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { describe, expect, it } from "vitest";

const SRC = join(__dirname, "..");
const strip = (s: string) => s.replace(/\/\*[\s\S]*?\*\//g, "");
const css = strip(readFileSync(join(SRC, "forecastStudio/studio.css"), "utf8"));
const sheet = (p: string) => strip(readFileSync(join(SRC, p), "utf8"));
/** the declarations of the first rule whose selector is exactly `sel` */
const rule = (text: string, sel: string) => {
  const i = text.indexOf(sel + " {");
  expect(i, sel).toBeGreaterThanOrEqual(0);
  return text.slice(i, text.indexOf("}", i));
};

describe("task #734: the forecast page reads the /funds design values", () => {
  it("surfaces, lines and text are the site tokens /funds paints with (s1 boxes and fields, s2 nested strips, s3 table head, its row hover)", () => {
    const base = rule(css, ".fcs");
    for (const [k, v] of [["--fcs-bg", "var(--s1)"], ["--fcs-panel", "var(--s1)"], ["--fcs-raise", "var(--s2)"], ["--fcs-thead", "var(--s3)"], ["--fcs-line", "var(--border)"],
      ["--fcs-line2", "var(--border-strong)"], ["--fcs-tx", "var(--text)"], ["--fcs-tx2", "var(--muted)"], ["--fcs-tx3", "var(--faint)"], ["--fcs-acc", "var(--btn-bg)"],
      ["--fcs-accTx", "var(--btn-fg)"], ["--fcs-hov", "color-mix(in srgb, var(--row-tint) 6%, var(--s1))"], ["--fcs-lineH", "var(--gold)"]]) expect(base, k).toContain(`${k}: ${v};`);
    expect(sheet("styles/mf341.css")).toContain("color-mix(in srgb, var(--row-tint) 6%, var(--s1))");
  });
  it("the theme blocks keep only the chart's warning, loss and pulse colours: no surface, line or text is a hand-typed hex any more", () => {
    const blocks = [...css.matchAll(/:root[^{]*\.fcs \{([^}]*)\}/g)].map((m) => m[1]);
    expect(blocks.length).toBeGreaterThanOrEqual(3);
    const hexed = blocks.flatMap((b) => [...b.matchAll(/(--fcs-[\w-]+):\s*(#|rgba)/g)].map((m) => m[1]));
    expect(hexed.filter((k) => !/^--fcs-(warn|warnT|neg|pulse)$/.test(k))).toEqual([]);
  });
  it("the site's own corners (18px cards, 12px controls) as /funds: the pack's 12 / 8 / 7 / 9px overrides are gone", () => {
    expect(sheet("styles/ui-tokens.css")).toMatch(/--r-card: 18px;/);
    expect(sheet("styles/ui-tokens.css")).toMatch(/--r-ctl: 12px;/);
    expect(css).not.toMatch(/--r-card:\s*\d/);
    expect(css).not.toMatch(/--r-ctl:\s*\d/);
  });
  it("containers follow the /funds hierarchy: cards and the intro are the /funds card, the control bar and side panels its filter-bar box, the measures its overview box", () => {
    expect(rule(css, ".fcs .fcs-card")).toMatch(/background: var\(--fcs-card-bg\); border: 1px solid var\(--fcs-card-line\); border-radius: var\(--r-card\); box-shadow: var\(--fcs-card-sh\)/);
    expect(rule(css, ".fcs .fcs-intro")).toMatch(/padding: 14px 18px 16px; background: var\(--fcs-card-bg\)/);
    expect(rule(css, ".fcs .fcs-controls")).toMatch(/padding: 14px 16px;.*background: var\(--fcs-panel\); border-color: var\(--fcs-line\); box-shadow: none/);
    expect(sheet("styles/filterbar656.css")).toMatch(/\.fbar \{[^}]*padding: 14px 16px; background: var\(--s1\); border: 1px solid var\(--border\); border-radius: var\(--r-card\)/);
    expect(rule(css, ".fcs .fcs-panel")).toMatch(/background: var\(--fcs-panel\); border-color: var\(--fcs-line\); box-shadow: none/);
    expect(rule(css, ".fcs .fcs-mt")).toMatch(/padding: 16px 18px;.*background: var\(--fcs-panel\); border-color: var\(--fcs-line2\)/);
    expect(rule(css, ".fcs .fcs-note")).toMatch(/background: var\(--fcs-raise\); border: 1px solid var\(--fcs-line\); border-radius: var\(--r-ctl\)/);
  });
  it("controls: the switches are the /funds switch, the fields its filter fields (also over the site's global dark field rule), the links its gold heading links", () => {
    expect(rule(css, ".fcs .fcs-seg")).toMatch(/padding: 0;.*gap: 0; overflow: hidden/);
    expect(rule(css, ".fcs .fcs-seg button.on")).toMatch(/background: var\(--ui-on-bg\); color: var\(--ui-on-fg\)/);
    expect(rule(css, ".fcs .fcs-fl > .fcs-sel")).toMatch(/background-color: var\(--fcs-panel\); border-color: var\(--fcs-line2\)/);
    expect(css).toMatch(/\.fcs \.fcs-numin input\[type="number"\]:not\(\[type="checkbox"\]\):not\(\[type="radio"\]\):not\(\[type="range"\]\) \{ background: none; \}/);
    expect(rule(css, ".fcs .fcs-lnks .fcs-btn")).toMatch(/background: color-mix\(in srgb, var\(--gold\) 10%, transparent\); border-color: color-mix\(in srgb, var\(--gold\) 60%, transparent\)/);
    expect(sheet("styles/page-header.css")).toMatch(/color-mix\(in srgb, var\(--gold\) 10%/);
  });
  it("type: the /funds title (serif 32/500), section titles (serif, the h2 size; 20 in the side panels), labels (12px capitals), figures (20/700)", () => {
    expect(rule(css, ".fcs .fcs-h2")).toMatch(/font-family: var\(--font-serif\); font-size: var\(--ui-fs-h2\); font-weight: 500/);
    expect(css).toMatch(/font-family: var\(--font-serif\); font-size: var\(--fs-32\); font-weight: 500/);
    expect(rule(css, ".fcs .fcs-lbl")).toMatch(/font-size: var\(--fs-12\); font-weight: 700;.*text-transform: uppercase/);
    expect(rule(css, ".fcs .fcs-mt-v span:first-child")).toMatch(/font-size: var\(--fs-20\); font-weight: 700/);
  });
  it("every hover, selection and motion rule the page had is still there (only its colours follow /funds)", () => {
    expect(css).toMatch(/\.fcs button\.fcs-mt:hover \{ transform: translateY\(-2px\)/);
    expect(css).toMatch(/\.fcs \.fcs-mt\.on \{ border-color: var\(--fcs-acc\); box-shadow: 0 0 0 1px var\(--fcs-acc\); \}/);
    expect(css).toMatch(/\.fcs \.fcs-mt\.on \.fcs-bar, \.fcs button\.fcs-mt:hover \.fcs-bar \{ transform: scaleX\(1\); \}/);
    expect(css).toMatch(/\.fcs \.fcs-tip:hover \.fcs-tb, \.fcs \.fcs-tip:focus-within \.fcs-tb \{ display: block; \}/);
    expect(css).toMatch(/\.fcs \.fcs-ch \.fcs-fut \{[^}]*animation: fcs-dash/);
    expect(css).toMatch(/\.fcs \.fcs-play\.on svg \{ animation: fcs-pulse/);
    expect(css).toMatch(/\.fcs \.fcs-wrow:hover, \.fcs \.fcs-wrow\.on \{ background: var\(--fcs-hov\); \}/);
    expect(css).toMatch(/\.fcs \.fcs-t tbody tr:hover td, \.fcs \.fcs-t tbody tr\.on td \{ background: var\(--fcs-hov\); \}/);
  });
});
