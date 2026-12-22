// @vitest-environment jsdom
// The company report's sticky bar trigger. The section bar was meant to stick with the slim company bar (MiniBar) above its tabs, and 200 px later
// fold that away into a small company chip (task #216, README 1.8). The trigger read the header's ".idr" row, which the header no longer has, so neither
// ever showed. It now reads the section bar itself: how far the page has scrolled past the point where the bar sticks.
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { describe, expect, it } from "vitest";
import { barState, FOLD_AFTER, UNFOLD_BELOW } from "./StockPage";

const src = (f: string) => readFileSync(join(__dirname, f), "utf8");

describe("barState: the section bar's company bar and chip from how far the page is past the stick point", () => {
  it("still in its place (0 or less): not stuck, nothing shows", () => {
    expect(barState(-300)).toEqual({ stuck: false, folded: false });
    expect(barState(0)).toEqual({ stuck: false, folded: false });
    expect(barState(0.4)).toEqual({ stuck: false, folded: false });
  });
  it("stuck: the slim company bar shows for the first 200 px, then folds into the chip", () => {
    expect(FOLD_AFTER).toBe(200);
    expect(barState(1)).toEqual({ stuck: true, folded: false });
    expect(barState(200)).toEqual({ stuck: true, folded: false });
    expect(barState(201)).toEqual({ stuck: true, folded: true });
    expect(barState(5000)).toEqual({ stuck: true, folded: true });
  });
  it("once folded it opens again only 60 px back, so taking the 50 px bar away never makes it flicker at the fold", () => {
    expect(UNFOLD_BELOW).toBe(140);
    expect(FOLD_AFTER - UNFOLD_BELOW).toBeGreaterThan(51);   // more than the company bar's 50 px and its border
    expect(barState(170, true).folded).toBe(true);
    expect(barState(141, true).folded).toBe(true);
    expect(barState(139, true).folded).toBe(false);
    expect(barState(170, false).folded).toBe(false);
  });
  it("a phone, an upright tablet or a short screen (task #660's bar rule): the chip at once, never the 50 px company bar", () => {
    expect(barState(1, false, true)).toEqual({ stuck: true, folded: true });
    expect(barState(60, false, true)).toEqual({ stuck: true, folded: true });
    expect(barState(0, false, true)).toEqual({ stuck: false, folded: false });
  });
});

describe("the trigger reads the section bar, not a header row", () => {
  const p = src("StockPage.tsx");
  it("no lookup of the removed .idr row is left", () => {
    expect(p).not.toMatch(/querySelector\(\s*["']\.idr/);
  });
  it("past = the bar's bottom (less a #660 slide) minus the top of the row right under it; #660's rule decides compact", () => {
    expect(p).toContain('<div className={"secnav" + (stuck ? " stuck" : "")} id="secnav" ref={secnav}>');
    expect(p).toMatch(/<\/div>\n      <div className="wrap">\n        <div ref=\{idrow\} \/>/);   // the row right under the bar
    expect(p).toContain("const moved = parseFloat(bar.style.translate.split(\" \")[1] ?? \"\") || 0;");
    expect(p).toContain("barState(bar.getBoundingClientRect().bottom - moved - under.getBoundingClientRect().top, wasFolded.current, modeFor(innerWidth, innerHeight) !== null)");
  });
  it("read again on scroll, on resize and each time task #660 has moved the bars", () => {
    expect(p).toContain("addEventListener(BARS_MOVED, fold);");
    expect(p).toContain("removeEventListener(BARS_MOVED, fold);");
    expect(p).toContain("<MiniBar s={s} on={stuck && !folded} />");
  });
});

describe("the old header row and section-bar price block leave no styles behind", () => {
  // nothing draws ".idr" (the header's old identity row) or ".mini" (the section bar's old price block, which the slim company bar replaced) any more;
  // a generic ".mini" with opacity 0 would hide any later element given that name
  const css = (f: string) => readFileSync(join(__dirname, "../styles", f), "utf8");
  it("finlit.css has no .idr or .mini rule", () => {
    const f = css("finlit.css");
    expect(f).not.toMatch(/(^|[\s,}])\.idr\b/m);
    expect(f).not.toMatch(/(^|[\s,}])\.mini\b(?!-)/m);
  });
  it("premium.css keeps the .badge rule without the old .mini .bd", () => {
    const f = css("premium.css");
    expect(f).not.toContain(".mini .bd");
    expect(f).toMatch(/^\.badge \{ background: var\(--s3\);/m);
  });
});

