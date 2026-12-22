// Task #715 send-back of 17 Dec 2026 (Discover): the Themes cards show every name and figure in full at 1024 and 1440 px, the same kind of cut is gone from
// every Discover view, and company names drop a trailing "Ltd" / "Limited" with the full name on hover (team note of 17 Dec).
import { readFileSync } from "node:fs";
import { describe, expect, it } from "vitest";
import { CARD_MIN, CARD_MIN_GOLD } from "./v715/Themes";
import { coName } from "./v715/figures";
import { shown } from "./v715b/format";

const css = (f: string) => readFileSync(new URL(`../../styles/${f}`, import.meta.url), "utf8");
const src = (f: string) => readFileSync(new URL(f, import.meta.url), "utf8");
const cols = (min: number, box: number) => Math.max(2, Math.min(5, Math.floor((box + 10) / (min + 10))));   // as store.ts useCols

describe("points 1-3: theme cards, every value in full", () => {
  it("3 cards a row at 1024 px (856 px of room) for Free and Gold; a Gold card fits 4 figures of 60 px, also at 1280 px", () => {
    expect(cols(CARD_MIN, 856)).toBe(3);
    expect(cols(CARD_MIN_GOLD, 856)).toBe(3);
    expect(cols(CARD_MIN_GOLD, 1204)).toBe(4);                             // 1440 px: 294 px cards, "+140.4%" on one row with the other three
    for (const box of [856, 1000, 1112, 1204, 1400]) {                      // every desktop width: the figures of a card fit their columns
      const n = cols(CARD_MIN_GOLD, box), c = (box - 10 * (n - 1)) / n; expect(c - 26, `gold ${box}`).toBeGreaterThanOrEqual(4 * 60 + 3 * 4);
      const m = cols(CARD_MIN, box), d = (box - 10 * (m - 1)) / m; expect(d - 26, `free ${box}`).toBeGreaterThanOrEqual(3 * 60 + 2 * 4);
    }
    const card = (box: number, n: number) => (box - 10 * (n - 1)) / n;
    expect(card(1204, cols(CARD_MIN_GOLD, 1204)) - 26).toBeGreaterThanOrEqual(4 * 60 + 3 * 4);
    expect(card(856, cols(CARD_MIN, 856)) - 26).toBeGreaterThanOrEqual(3 * 60 + 2 * 4);
  });
  it("the card's name, companies line and figures have no ellipsis or line clamp", () => {
    const s = css("discover715.css");
    for (const sel of [".d715 .d7-tc h3", ".d715 .d7-tc-n span {", ".d715 .d7-tc-f .d7-v {"]) {
      const rule = s.slice(s.indexOf(sel), s.indexOf("}", s.indexOf(sel)));
      expect(rule, sel).not.toMatch(/ellipsis|line-clamp|overflow: hidden/);
    }
    expect(s).toMatch(/\.d715 \.d7-tc-f \{[^}]*repeat\(auto-fit, minmax\(var\(--d7-figw, 60px\), 1fr\)\)/);
  });
});

describe("same-kind sweep: nothing on /discover is cut with an ellipsis or a 2-line clamp", () => {
  it("no ellipsis or line clamp left in the Discover styles", () => {
    for (const f of ["discover715.css", "discover715b.css"]) expect(css(f), f).not.toMatch(/text-overflow:\s*ellipsis|line-clamp/);
  });
  it("drop-downs size to their chosen value", () => {
    expect(css("discover715b.css")).toMatch(/\.d7b-fsel select \{[^}]*max-width: 100%/);
  });
});

describe("team note of 17 Dec: names drop a trailing Ltd / Limited, the full name on hover", () => {
  it("both Discover helpers drop only the end of the name", () => {
    for (const fn of [coName, shown]) {
      expect(fn("Shakti Pumps (India) Ltd")).toBe("Shakti Pumps (India)");
      expect(fn("Larsen & Toubro Limited")).toBe("Larsen & Toubro");
      expect(fn("Limited Brands Ltd.")).toBe("Limited Brands");
      expect(fn("Ltd")).toBe("Ltd");                                     // never an empty name
    }
  });
  it("every short name on Discover carries the full name on hover", () => {
    expect(src("./v715/Changes.tsx")).toMatch(/<b title=\{f\.n\}>\{coName\(f\.n\)\}<\/b>/);
    expect(src("./v715/Themes.tsx")).toMatch(/<b title=\{f\.n\}>\{coName\(f\.n\)\}<\/b>/);
    expect(src("./v715/Names.tsx")).toMatch(/title=\{x\.f\}/);
    expect(src("./v715/Shell.tsx")).toMatch(/<b title=\{h\.full\}>/);
    expect(src("./v715b/EarningsCalls715.tsx")).toMatch(/<b title=\{r\.company\}>\{shown\(r\.company\)\}/);
  });
});
