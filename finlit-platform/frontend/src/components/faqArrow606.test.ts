// Task #606 (Chinmay, 7 Dec 2026, /dashboard): "remove this arrow". The "Questions about this page" box (PageFaqs' card, .pfq-card) showed the
// plain fold's ▾ (ai-top.css) while open: `.pfq-fold[open] > summary::before` outranked the card's `content: none`, and the arrow also pushed
// the title to the middle. The card now has no ▸/▾ open or shut; its Show ▾ / Hide ▴ says it.
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { describe, expect, it } from "vitest";

const css = readFileSync(join(__dirname, "..", "styles", "ai-top.css"), "utf8");
const rule = (sel: string) => new RegExp(`(^|[},\\s])${sel.replace(/[.[\]>()*+?^$|\\]/g, "\\$&")}\\s*[,{]`, "m");

describe("task #606: no arrow on the Questions about this page box", () => {
  it("the open card clears the plain fold's ▾ with a rule at least as specific", () => {
    expect(css).toMatch(/\.pfq-fold\[open\] > summary::before \{ content: "▾"; \}/);   // the plain fold keeps its arrow
    expect(css).toMatch(rule(".pfq-card[open] > summary::before"));
    const at = css.indexOf(".pfq-card[open] > summary::before");
    expect(css.slice(at, css.indexOf("}", at))).toMatch(/content: none/);
    expect(at).toBeGreaterThan(css.indexOf('.pfq-fold[open] > summary::before { content: "▾"; }'));
  });
  it("the shut card has no arrow either, and still says Show ▾ / Hide ▴", () => {
    expect(css).toMatch(/\.pfq-card > summary::before, \.pfq-card\[open\] > summary::before \{ content: none; \}/);
    expect(css).toMatch(/\.pfq-card \.pfq-show::after \{ content: "Show ▾";/);
    expect(css).toMatch(/\.pfq-card\[open\] \.pfq-show::after \{ content: "Hide ▴"; \}/);
  });
});
