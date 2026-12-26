// Task #631 (UI/UX audit, 9 Dec 2026), Low and Medium points still seen on live on 10 Dec:
// H3 off-scale home type (11.5px "Scroll to explore" and the Combined chip, the launch card's 21px and 13.5px), H10 the sample report offered two ways,
// M2 the Markets rows' hidden scrollbar with no sign of more, M4 a 16px "Open my alerts", S3 "₹ Cr" above "₹17.31 L Cr", S4 17px sort buttons,
// SIP3 three SIP boxes of three widths; H6 "plan" alone on a line, H7 the trend alignment mark alone with no word beside it.
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { describe, expect, it } from "vitest";
import { CR_UNIT } from "../pages/ScreenerPro";
import { fmtMetric } from "../lib/proscreen";

const read = (p: string) => readFileSync(join(process.cwd(), "src", p), "utf8");
const noComments = (s: string) => s.replace(/\/\*[\s\S]*?\*\//g, "");

describe("task #631 H3: the home page's own text is on the type scale", () => {
  it("Scroll to explore and the Combined chip are 12px, the launch card 20px and 14px", () => {
    const over = noComments(read("landing/landing-overrides.css")), soon = noComments(read("landing/launch-soon.css"));
    expect(over).toMatch(/\.hh-top \.fl-cue\{[^}]*font:600 var\(--fs-12\)\/1 var\(--sans\)/);
    expect(over).toContain(".lq-head .lq-p .lq-sub em{padding:3px 9px;font-size:var(--fs-12)}");
    expect(soon).toMatch(/\.fls-t \{ margin: 0; font: 600 var\(--fs-20\)\/1\.2/);
    expect(soon).toMatch(/\.fls-b \{ margin: 6px 0 0; font-size: var\(--fs-14\);/);
    // ("Launching soon", the other 11.5px on the page, is PL3's: landing-overrides.css sets it to 12px further down)
    expect(soon).not.toMatch(/var\(--ui-fs-(11-5|13-5|21)\)/);
    for (const l of over.split("\n").filter((x) => /\.fl-cue\{|\.lq-sub em\{/.test(x))) expect(l).not.toContain("--ui-fs-");
  });
});

describe("task #631 H10: one way to offer the sample report", () => {
  const markup = read("landing/r926/page.html"), css = read("landing/golive.css");
  it("the closing section has the hero's link with the arrow, not an outlined button", () => {
    const links = markup.match(/<a class="[^"]*" href="\/stocks\/RELIANCE">See a sample company report[^<]*(<span aria-hidden="true"> →<\/span>)?<\/a>/g) ?? [];
    expect(links).toHaveLength(2);
    for (const a of links) expect(a).toBe('<a class="lp-sample" href="/stocks/RELIANCE">See a sample company report<span aria-hidden="true"> →</span></a>');
    expect(markup).not.toContain('class="btn lg hh-ghost" href="/stocks/RELIANCE"');
  });
  it("the link style covers both rows", () => {
    expect(css).toContain(":is(.hh-top,.lp-cta) .cta-row .lp-sample{display:inline-flex;align-items:center;gap:2px;font:600 var(--fs-16)/1.3 var(--sans);color:var(--gain);text-decoration:underline;");
    expect(css).toContain(":is(.hh-top,.lp-cta) .cta-row .lp-sample:focus-visible{");
  });
});

describe("task #631 M2: the Markets rows show there is more", () => {
  const css = noComments(read("styles/markets-today.css"));
  it("a mouse gets a thin scrollbar", () => {
    expect(css).toMatch(/@media \(hover: hover\) and \(pointer: fine\) \{\s*\.mkt-hs \{ scrollbar-width: thin;/);
    expect(css).toContain(".mkt-hs::-webkit-scrollbar { display: block; height: 6px; }");
  });
  it("the right edge fades while there is more, and not at the end or when nothing overflows", () => {
    expect(css).toContain('@property --mkt-fade { syntax: "<length>"; inherits: false; initial-value: 0px; }');
    expect(css).toMatch(/@keyframes mkt-hs-end \{ from \{ --mkt-fade: 48px; \} 92% \{ --mkt-fade: 48px; \} to \{ --mkt-fade: 0px; \} \}/);
    expect(css).toMatch(/animation-timeline: scroll\(self inline\);\s*mask-image: linear-gradient\(to right, var\(--text\) calc\(100% - var\(--mkt-fade\)\), transparent\);/);
  });
});

describe("task #631 M4, S4: small targets", () => {
  it("Open my alerts is 32px tall in the toast and the notice card", () => {
    expect(noComments(read("styles/account.css"))).toContain(".alx-tf .alx-link, .acct-notice-f .alx-link { min-height: 32px; }");
  });
  it("the stock screener's sort buttons are at least 24px tall", () => {
    expect(noComments(read("styles/task364b.css"))).toContain(".wrap.ssw .ssw-t.scr-t thead tr.ssw-hd th button { min-height: 24px; }");
  });
});

describe("task #631 S3: the crore columns' unit line names the L", () => {
  it("a value over ₹1,00,000 Cr is written in L, and the line under the header says what L is", () => {
    expect(fmtMetric({ unit: "Cr", digits: 0, key: "market_cap" }, 1731000)).toBe("₹17.31 L Cr");
    expect(CR_UNIT).toBe("₹ Cr · L = lakh");
    const src = read("pages/ScreenerPro.tsx");
    expect(src).toContain('Cr: CR_UNIT,');
    expect(src).toContain('k === "market_cap" ? CR_UNIT :');
    expect(src).not.toMatch(/k === "market_cap" \? "₹ Cr"/);
  });
});

describe("task #631 SIP3: the three SIP boxes are one width", () => {
  const css = noComments(read("styles/sip.css"));
  it("224px, 168px at 720px and below, the number taking the room the unit leaves", () => {
    expect(css).toContain(".sip-page .sip-f-h .sip-box { box-sizing: border-box; width: 224px; flex: none; }");
    expect(css).toContain('.sip-page .sip-f-h .sip-box input:not([type="checkbox"]):not([type="radio"]):not([type="range"]) { flex: 1 1 0; width: auto; min-width: 0; }');
    expect(css).toContain("@media (max-width: 720px) { .sip-page .sip-f-h .sip-box { width: 168px; } }");
  });
});

describe("task #631 H6, H7: the home page's example scores", () => {
  const markup = read("landing/r926/page.html"), css = read("landing/golive.css");
  it("H7: the trend alignment's mark leads its verdict, not alone at the right of the heading", () => {
    expect(markup.replace(/ data-r[xg]="[^"]*"/g, "")).toMatch(/<span class="nx-pn">Trend alignment<small>Short against long<\/small><\/span><\/div><p class="nx-al-b"><i [^>]*class="nx-dia"[^>]*><\/i>Bounce in a downtrend<\/p>/);
    expect(css).toContain(".lp-sh2 .nx-al-b { display: flex; align-items: center; gap: 10px; }");
  });
  it("H6: a fact's last word does not wrap alone", () => {
    expect(css).toContain(".lp-sh2 .nx-facts dd { text-wrap: pretty; }");
  });
});
