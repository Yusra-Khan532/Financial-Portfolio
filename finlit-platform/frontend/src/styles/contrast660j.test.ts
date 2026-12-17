// Task #660 J (UI/UX pack of 13 Dec 2026: SW-n8 / N-14 text under 4.5:1, SW-n9 / N-15 empty space at the bottom of boxes, 01-n3 / 01-d3 / 15-d2 /
// 18-d3 / 37-d1 / 19-2 / 04-3 / 05-2 / 01-2). Each rule is read from its stylesheet and its colours are measured the way the audit did: the text
// colour over its background, see-through backgrounds blended onto the surface under them. The surfaces are the live site's (finlitventures.com,
// 13 Dec 2026, measured in the browser): light page #F5F0E4, card #FDFBF6, bar #EFE9DB; dark page #0F1D17, card #13241C.
// Each case also checks the old colour was under 4.5:1, so the test would have caught the audit's finding.
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { describe, expect, it } from "vitest";
import { heat } from "../lib/macro";
import { VIEW_COLOR } from "../portfolio/ViewKit";

const src = (p: string) => readFileSync(join(process.cwd(), "src", p), "utf8");
const hex = (h: string) => [1, 3, 5].map((i) => parseInt(h.slice(i, i + 2), 16));
const lum = (c: number[]) => { const [r, g, b] = c.map((x) => x / 255).map((x) => (x <= 0.03928 ? x / 12.92 : ((x + 0.055) / 1.055) ** 2.4)); return 0.2126 * r + 0.7152 * g + 0.0722 * b; };
const ratio = (a: number[], b: number[]) => { const [x, y] = [lum(a), lum(b)].sort((m, n) => n - m); return (x + 0.05) / (y + 0.05); };
/** a share `p` of colour a laid over b (color-mix(in srgb, a p, b), or a see-through colour over its surface) */
const mix = (a: number[], b: number[], p: number) => a.map((v, i) => v * p + b[i] * (1 - p));
const PAGE = hex("#F5F0E4"), CARD = hex("#FDFBF6"), BAR = hex("#EFE9DB"), DPAGE = hex("#0F1D17"), DCARD = hex("#13241C");
const TEXT_L = hex("#1C1A15");
const rule = (css: string, sel: string) => { const i = css.indexOf(sel + " {"); expect(i, sel).toBeGreaterThanOrEqual(0); return css.slice(i, css.indexOf("}", i) + 1); };

describe("task #660 J: text at 4.5:1 or more (SW-n8)", () => {
  it("India macro: the hottest heat-map cell keeps its bold dark figure at 4.5:1 or more (75% read 4.06:1 at 19.1%)", () => {
    const LOSS = hex("#A8392F");
    expect(ratio(TEXT_L, mix(LOSS, CARD, 0.75))).toBeLessThan(4.5);                    // the old cap: the audit's case
    expect(heat(19.1).bg).toContain("calc(60% * var(--ui-heat-scale))");                 // the share now stops at 60%
    expect(heat(9).bg).toContain("calc(59% * var(--ui-heat-scale))");                    // unchanged below the cap
    expect(ratio(TEXT_L, mix(LOSS, CARD, 0.6))).toBeGreaterThanOrEqual(4.5);
  });

  it("Fund page: 'Unusual since' takes the band's ink tone (3.75:1 before)", () => {
    const css = src("mf/aumWatch.css");
    expect(rule(css, ".mf-awr .mf-awr-row > div.u dt")).toContain("color: var(--band-lo-ink)");
    const tint = mix(hex("#D33A3F"), CARD, 0.14);
    expect(ratio(hex("#D33A3F"), tint)).toBeLessThan(4.5);
    expect(ratio(hex("#B82A30"), tint)).toBeGreaterThanOrEqual(4.5);
    expect(ratio(hex("#FF7A7F"), mix(hex("#E5484D"), DCARD, 0.14))).toBeGreaterThanOrEqual(4.5);
  });

  it("Fund page: the mint chips, badges and section numbers use the deeper mint (4.06 to 4.47:1 before)", () => {
    const css = src("styles/mfreport546.css");
    for (const sel of [".msr .msr-chip.on", ".msr .msr-badge", ".msr .msr-secbar button i"]) expect(rule(css, sel)).toContain("color: var(--msr-mint-h)");
    const MINT = hex("#1f7a55"), DEEP = hex("#186346"), tint = mix(MINT, CARD, 0.1);
    expect(Math.min(ratio(MINT, tint), ratio(MINT, BAR))).toBeLessThan(4.5);
    expect(ratio(DEEP, tint)).toBeGreaterThanOrEqual(4.5);
    expect(ratio(DEEP, BAR)).toBeGreaterThanOrEqual(4.5);
    expect(ratio(hex("#a6e4c6"), mix(hex("#8FD9B5"), DPAGE, 0.13))).toBeGreaterThanOrEqual(4.5);   // dark: the lighter mint
  });

  it("Correlation charts: the 'Ready' word is the green darkened toward the text colour (2.3:1 before)", () => {
    expect(rule(src("styles/advcharts.css"), ".adv-st.ready")).toContain("color: color-mix(in srgb, var(--k3) 45%, var(--text))");
    expect(ratio(hex("#1baf7a"), BAR)).toBeLessThan(4.5);
    expect(ratio(mix(hex("#1baf7a"), TEXT_L, 0.45), BAR)).toBeGreaterThanOrEqual(4.5);
    expect(ratio(mix(hex("#199e70"), hex("#F9F8F5"), 0.45), DPAGE)).toBeGreaterThanOrEqual(4.5);
  });

  // task #709: the News sentiments page was rebuilt (newsSentiments/); its colours are the pack's tokens, checked at 4.5:1 in newsSentiments/tone709.test.tsx
  it("Why we exist and Services: the step numbers 01 to 04 are in the faint text colour (2.08:1 before)", () => {
    expect(rule(src("styles/premium.css"), ".feat .num")).toContain("color: var(--faint)");
    expect(ratio(hex("#BCB093"), CARD)).toBeLessThan(4.5);
    expect(ratio(hex("#675F50"), CARD)).toBeGreaterThanOrEqual(4.5);
  });

  it("SIP calculator: the selected tab is black, not dark text on the gold gradient", () => {
    const r = rule(src("styles/sip.css"), ".sip-tabs button.on");
    expect(r).toContain("background: var(--ui-on-bg)"); expect(r).toContain("color: var(--ui-on-fg)"); expect(r).not.toContain("gradient");
    expect(ratio(hex("#1A1405"), hex("#7A5B16"))).toBeLessThan(4.5);                    // --on-gold on --gold, the gradient's middle
    expect(ratio(CARD, TEXT_L)).toBeGreaterThanOrEqual(4.5);
  });

  it("MF and ETF portfolio: the risk view's colour reads 4.5:1 or more as text on its own tint (4.24:1, 3.86:1 on phone before)", () => {
    expect(VIEW_COLOR.risk).toBe("#a24a17");                                             // the Equity portfolio's own risk colour (EquityPack)
    expect(ratio(hex("#b5541c"), mix(hex("#b5541c"), PAGE, 0.07))).toBeLessThan(4.5);
    for (const v of Object.values(VIEW_COLOR)) {
      expect(ratio(hex(v), mix(hex(v), PAGE, 0.07)), v).toBeGreaterThanOrEqual(4.5);
      expect(ratio(hex(v), BAR), v).toBeGreaterThanOrEqual(4.5);
    }
  });

  it("Results: the 'Yours' label (3.58:1) is darkened toward the text colour (the old companies table's band names left with task #710)", () => {
    expect(rule(src("styles/results-pack.css"), ".rs-yours")).toContain("color: color-mix(in srgb, var(--k1) 60%, var(--text))");
    const K1 = hex("#2a78d6");
    expect(ratio(K1, mix(K1, CARD, 0.11))).toBeLessThan(4.5);
    // every band colour of the table (blue, green, gold, muted), light and dark, on its own 11% tint
    for (const [l, d] of [["#2a78d6", "#3987e5"], ["#1baf7a", "#199e70"], ["#7A5B16", "#D4B26A"], ["#4A463B", "#D2CEC4"]]) {
      expect(ratio(mix(hex(l), TEXT_L, 0.6), mix(hex(l), CARD, 0.11)), l).toBeGreaterThanOrEqual(4.5);
      expect(ratio(mix(hex(d), hex("#F9F8F5"), 0.6), mix(hex(d), DCARD, 0.11)), d).toBeGreaterThanOrEqual(4.5);
    }
    expect(ratio(mix(K1, TEXT_L, 0.6), mix(K1, CARD, 0.14))).toBeGreaterThanOrEqual(4.5);
  });

  it("Prism company page: the four band colours, the chip counts and the open tab's name read 4.5:1 or more (4.16 to 4.48:1 before)", () => {
    const css = src("styles/prism.css");
    expect(css).toContain("--pz-strong: #176B45; --pz-healthy: #3F6A18; --pz-average: #7A5B16; --pz-weak: #9A470A;");
    for (const [old, now] of [["#1B7A4F", "#176B45"], ["#4B7A1E", "#3F6A18"], ["#8A6A12", "#7A5B16"], ["#B2540A", "#9A470A"]]) {
      expect(ratio(hex(old), BAR), old).toBeLessThan(4.5);                                // the audit's case, on the bars
      for (const bg of [PAGE, CARD, BAR]) expect(ratio(hex(now), bg), now).toBeGreaterThanOrEqual(4.5);
    }
    expect(rule(css, ".pzr-chip small")).not.toContain("opacity");
    expect(src("styles/prism220.css")).toContain(".pzn nav a.active { color: color-mix(in srgb, #2a78d6 80%, var(--text));");
    expect(ratio(hex("#2a78d6"), CARD)).toBeLessThan(4.5);
    expect(ratio(mix(hex("#2a78d6"), TEXT_L, 0.8), CARD)).toBeGreaterThanOrEqual(4.5);
    expect(rule(src("styles/prism-card.css"), ".dk-st.pcx-chip")).toContain("color: color-mix(in srgb, var(--tc) 72%, var(--text))");
    for (const tc of ["#176B45", "#3F6A18", "#7A5B16", "#9A470A", "#A12E26"]) expect(ratio(mix(hex(tc), TEXT_L, 0.72), mix(hex(tc), CARD, 0.13)), tc).toBeGreaterThanOrEqual(4.5);
  });

  it("the small line on a green button is at full strength (4.24:1 at 85% before)", () => {
    const GREEN = hex("#1F7A55"), INK = hex("#FFFDF7");
    expect(ratio(mix(INK, GREEN, 0.85), GREEN)).toBeLessThan(4.5);
    expect(ratio(INK, GREEN)).toBeGreaterThanOrEqual(4.5);
    expect(rule(src("styles/mfreport546.css"), ".msr .msr-cmp-btn small")).not.toContain("opacity");
    expect(rule(src("styles/mobile-app.css"), "  .ma-door-t small")).not.toContain("opacity");
  });

  it("Dashboard: no text under 12 px (11 and 11.5 px read as 12 px inside the Dashboard)", () => {
    const css = src("components/dashboard/fd/fd.css");
    expect(css).toContain(".fd, .fd-tourw { --ui-fs-11: var(--fs-12); --ui-fs-11-5: var(--fs-12); }");
  });
});

describe("task #660 J: no empty space at the bottom of boxes in a row (SW-n9)", () => {
  // stretched to the tallest box in the row, the shorter boxes ended with 47 to 236 px of nothing (Dashboard 81/81/236/47, fund page 55 to 165,
  // ETF "Your portfolios" 87, EPS growth 85); each row now lets every box end with its own content
  it.each([
    ["styles/mfOtherHoldings635.css", ".msr .msr-oh-cards"],
    ["styles/mfOtherHoldings635.css", ".msr .msr-oh-three"],
    ["styles/eps.css", ".eps-top"],
    ["portfolio/kit/kit.css", ".ptk-top2"],
  ])("%s %s: align-items: start", (file, sel) => {
    const r = rule(src(file), sel);
    expect(r).toContain("display: grid");
    expect(r).toContain("align-items: start");
    expect(r).not.toContain("align-items: stretch");
  });
  // Task #748 P3 (the Dashboard developer pack of 16 Dec, 01 §03/§04 and U-09 "Equal-height columns, lists that fill spare height"): the Dashboard's
  // week and news columns are equal height again, and the space is never empty: See all sits at the foot, a column with one row fills the rest with
  // a quiet note, and an empty column puts its icon and line in the middle.
  it("the Dashboard's week and news columns are equal height and fill their space (task #748 P3)", () => {
    const css = src("components/dashboard/fd/fd.css");
    for (const sel of [".fd .fd-wk", ".fd .fd-nw"]) expect(rule(css, sel)).toContain("align-items: stretch");
    expect(rule(css, ".fd .fd-wp > .fd-seeall")).toContain("margin-top: auto");
    expect(rule(css, ".fd .fd-wempty")).toContain("flex: 1");
    expect(rule(css, ".fd .fd-nfill")).toContain("flex: 1");
  });
});
