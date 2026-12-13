// Task #660, the team's add-on of 13 Dec (part M): the panel that stops at the screen's edge (2), dark text under 4.5:1 (3), the tablet and wide
// screen in the guards (5), "A TWICE label" (6) and "₹ Cr" in the Learn sector table. The Equity table (1) is in portfolio/pack/eq385.test.tsx and
// the header logo (4) in components/header/header553.test.tsx. Colours are read from the stylesheets and the contrast is worked out as WCAG does.
import { readFileSync, readdirSync } from "node:fs";
import { join } from "node:path";
import { describe, expect, it } from "vitest";
import { GAP, KEEP_TOP, ROOM, fitHeight, lift } from "./fitBelow";
import { heat } from "../p1/season/data";
import { modeFor } from "./stuckBars";

const SRC = join(__dirname, "..");
const read = (p: string) => readFileSync(join(SRC, p), "utf8");
type RGB = [number, number, number];
const hex = (h: string): RGB => { const x = h.replace("#", ""); return [0, 2, 4].map((i) => parseInt(x.slice(i, i + 2), 16)) as RGB; };
const lum = (c: RGB) => { const [r, g, b] = c.map((v) => { const s = v / 255; return s <= 0.03928 ? s / 12.92 : ((s + 0.055) / 1.055) ** 2.4; }); return 0.2126 * r + 0.7152 * g + 0.0722 * b; };
const ratio = (a: RGB, b: RGB) => { const [x, y] = [lum(a), lum(b)].sort((m, n) => m - n); return (y + 0.05) / (x + 0.05); };
const mix = (a: RGB, b: RGB, f: number): RGB => a.map((v, i) => Math.round(f * v + (1 - f) * b[i])) as RGB;
/** A token's value in the first block of a stylesheet that defines it after `from`. */
const token = (css: string, name: string, from = 0) => { const m = new RegExp(`--${name}:\\s*(#[0-9A-Fa-f]{6})`).exec(css.slice(from)); if (!m) throw new Error(name); return m[1]; };

describe("2: a drop-down panel stops at the screen's bottom edge, its footer in view", () => {
  it("the height is the room under its top; the page moves up so the whole panel fits when it can", () => {
    expect(fitHeight(685, 867)).toBe(867 - 685 - GAP);           // live before: the open screen's panel was 648 px from 685 on an 867 px screen
    expect(fitHeight(850, 867)).toBe(160);                         // never squeezed to nothing
    // button at 647, panel at 685 and 648 px tall on 867: move up so it fits (bounded so the button stays under the sticky bars)
    const up = lift(685, 647, 867, 648);
    expect(up).toBe(648 - (867 - 685 - GAP));
    expect(685 - up + 648).toBeLessThanOrEqual(867 - GAP);
    expect(lift(200, 160, 867, 300)).toBe(0);                      // already fits: no move
    expect(lift(500, 150, 700, 900)).toBe(150 - KEEP_TOP);          // too tall to fit: moves only as far as the sticky bars allow
    expect(lift(600, 560, 700, 100)).toBe(ROOM - (700 - 600 - GAP)); // a short panel still gets ROOM
  });
  it("both Prism score panels use it, and the open screen's panel has a list that scrolls and a footer outside it", () => {
    expect(read("components/screener/presets/ScreenParts.tsx")).toMatch(/useFitBelow\(open, panel, btn\)/);
    expect(read("components/screener/AdvFilterBar.tsx")).toMatch(/useFitBelow\(on, pop, btn\)/);
    const menu = read("components/screener/presets/AdvScreenFilters.tsx");
    expect(menu).toMatch(/<div className="afx afx-in">\s*\{\/\*[^]*?\*\/\}\s*<div className="fx-list afx-sf">/);
    expect(menu).toMatch(/<\/section>\s*<\/div>\s*<div className="fx-pf">/);
    const css = read("styles/advfx.css");
    expect(css).toMatch(/\.psx3-ddp:has\(> \.afx-in\) \{ display: flex; flex-direction: column; overflow: hidden; width: min\(460px/);
    expect(css).toMatch(/\.psx3-ddp > \.afx\.afx-in > \.fx-list \{ flex: 1 1 auto; min-height: 0; \}/);
    expect(css).toMatch(/\.psx3-ddp > \.afx\.afx-in > \.fx-pf \{ flex: none;/);
  });
});

describe("3: dark text of at least 4.5:1", () => {
  const finlit = read("styles/finlit.css"), light = finlit.indexOf(':root[data-theme="light"] {');
  const DARK = { text: hex(token(finlit, "text")), gain: hex(token(finlit, "gain")), loss: hex(token(finlit, "loss")), bg: hex(token(finlit, "bg")), s1: hex(token(finlit, "s1")) };
  it("text on a gain or loss fill uses --on-gain / --on-loss: dark in dark, white in light (white on the dark theme's green was 2.3:1)", () => {
    expect(ratio([255, 255, 255], DARK.gain)).toBeLessThan(4.5);   // the old pairing (Alerts "85 new", Reverse valuation "If it falls short")
    expect(ratio(hex(token(finlit, "on-gain")), DARK.gain)).toBeGreaterThanOrEqual(4.5);
    expect(ratio(hex(token(finlit, "on-loss")), DARK.loss)).toBeGreaterThanOrEqual(4.5);
    expect(ratio(hex(token(finlit, "on-gain", light)), hex(token(finlit, "gain", light)))).toBeGreaterThanOrEqual(4.5);
    expect(ratio(hex(token(finlit, "on-loss", light)), hex(token(finlit, "loss", light)))).toBeGreaterThanOrEqual(4.5);
  });
  it("no stylesheet puts white text on the gain or loss colour any more (the check that would have caught it)", () => {
    const bad: string[] = [];
    const walk = (d: string) => { for (const e of readdirSync(d, { withFileTypes: true })) { const p = join(d, e.name);
      if (e.isDirectory()) walk(p); else if (e.name.endsWith(".css")) { const s = readFileSync(p, "utf8");
        for (const m of s.matchAll(/[^{}]*\{[^}]*background(?:-color)?:\s*var\(--(?:gain|loss)\)[^}]*\}/g)) if (/(^|[;{\s])color:\s*(#fff\b|#ffffff\b|white\b)/i.test(m[0])) bad.push(p.slice(SRC.length) + ": " + m[0].trim().slice(0, 80)); } } };
    walk(SRC);
    expect(bad).toEqual([]);
    expect(read("styles/account.css")).toMatch(/\.alx-tabs span\.hot \{ background: var\(--gain\); color: var\(--on-gain\); \}/);
    expect(read("styles/reverse.css")).toMatch(/\.rv-seg button\.on \{ background: var\(--gain\); color: var\(--on-gain, #fff\); \}/);
  });
  it("Learn sector signals: white on the strong-bounce chip is 4.5:1 or more in dark (was #1F9A5E, 3.6:1)", () => {
    const css = read("styles/sectors.css");
    expect(ratio([255, 255, 255], hex("#1F9A5E"))).toBeLessThan(4.5);
    expect(ratio(hex(token(css, "sx-cap-fg")), hex(token(css, "sx-cap-bg")))).toBeGreaterThanOrEqual(4.5);
    expect(ratio(hex("#F3EEE2"), hex(token(css, "sx-cap-bg")))).toBeGreaterThanOrEqual(4.5);   // the page's cream text beside it
  });
  it("Seasonality: the strongest heat cell in dark is 4.5:1 or more with --p1-heat 0.8; the year so far is no longer faded", () => {
    expect(heat(20)).toBe("color-mix(in srgb, var(--gain) calc(62% * var(--p1-heat, 1)), var(--s1))");
    const css = read("p1/season/season.css");
    expect(css).toMatch(/:root:not\(\[data-theme="light"\]\) \.p1-root \{ --p1-heat: \.8; \}/);
    expect(css).not.toMatch(/tr\.p1m-part (td|th)[^{]*\{[^}]*opacity/);
    const f = 0.62 * 0.8;
    expect(ratio(DARK.text, mix(DARK.gain, DARK.bg, 0.62))).toBeLessThan(4.6);                   // before
    expect(ratio(DARK.text, mix(DARK.gain, DARK.bg, f))).toBeGreaterThanOrEqual(4.5);
    expect(ratio(DARK.text, mix(DARK.loss, DARK.bg, f))).toBeGreaterThanOrEqual(4.5);
  });
  it("India macro: '4% target' has the panel's own background and sits under the CPI marker; Dashboard 'Prism Healthy' mixes toward the text", () => {
    const macro = read("styles/macro.css");
    expect(macro).toMatch(/\.mc-g-bar u span \{ top: 30px; padding: 0 4px; border-radius: var\(--ui-r-mark\); background: var\(--s1\); color: var\(--muted\); \}/);
    expect(macro).toMatch(/\.mc-g-bar u \{ z-index: 1; \}/);
    const dash = read("styles/dash316.css");
    expect(dash).toMatch(/\.dsh \.dx-watch \.band-dot\.healthy \{ color: color-mix\(in srgb, var\(--d-up, var\(--gain\)\) 58%, var\(--text\)\); \}/);
    const s3 = hex(token(finlit, "s3"));
    expect(ratio(mix(DARK.gain, DARK.s1, 0.58), s3)).toBeLessThan(4.5);                         // before: 2.9 on its pill
    expect(ratio(mix(DARK.gain, DARK.text, 0.58), s3)).toBeGreaterThanOrEqual(4.5);
  });
});

describe("5 and 6, and the Learn table's unit", () => {
  it("the width guard checks 768 and 1920 by default; the bar check takes 768 x 1024 as upright; a tablet held upright slides its bars away", () => {
    expect(readFileSync(join(SRC, "../e2e/width_guard.mjs"), "utf8")).toMatch(/process\.env\.WG_WIDTHS \|\| "360,375,768,1440,1920"/);
    expect(readFileSync(join(SRC, "../e2e/phone_bars.mjs"), "utf8")).toMatch(/process\.env\.PB_DIMS \|\| "375x812,740x360,768x1024"/);
    expect(modeFor(768, 1024)).toBe("portrait");
    expect(modeFor(1024, 768)).toBeNull();
  });
  it("Your ETFs says 'A TWICE label', not 'tag'; the Learn companies table says ₹ Cr", () => {
    expect(read("etf/pack/EtfList.tsx")).toMatch(/A TWICE label: two ETFs follow the same index\./);
    expect(read("etf/pack/EtfList.tsx")).not.toMatch(/A TWICE tag/);
    expect(read("lib/etfTop.ts")).toMatch(/A TWICE label: two ETFs follow one index/);
    expect(read("learn/LiveBlock.tsx")).toMatch(/Market value \(₹ Cr\)/);
  });
});
