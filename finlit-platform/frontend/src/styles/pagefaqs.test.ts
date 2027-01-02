// The per-page FAQ panel lines up with the page's .wrap content column on every page.
import { describe, expect, it } from "vitest";
import { readFileSync } from "node:fs";
import { join } from "node:path";

const css = readFileSync(join(__dirname, "pagefaqs.css"), "utf8").replace(/\/\*[\s\S]*?\*\//g, "");
const wrap = readFileSync(join(__dirname, "finlit.css"), "utf8").match(/\n\.wrap \{([^}]*)\}/)![1];

describe("page FAQ panel alignment", () => {
  it("is as wide as the content of a .wrap (max 1260 less a 20px gutter on each side), centred", () => {
    expect(wrap).toMatch(/max-width: 1260px/);
    expect(css).toMatch(/\.pfq-in \{[^}]*width: min\(1220px, calc\(100% - 40px\)\)[^}]*margin: 0 auto/);
  });
  it("starts after the side menu exactly as the page does (26 Dec 2026: page, disclaimer and questions stand in the same column of main, styles/nav43.css), and not at all on a phone", () => {
    const nav = readFileSync(join(__dirname, "nav43.css"), "utf8");
    expect(css).not.toMatch(/\.pfq \{ padding-left: (112|320)px/);   // no second copy of the menu's width
    expect(nav).toMatch(/main:has\(> \.shell\.is-side\) > \* \{ grid-column: 2;/);
    expect(nav).toMatch(/main:has\(> \.shell\.is-side\) > :is\(\.pgd593, \.pfq\) \{ width: 100%; max-width: none; margin-left: 0; margin-right: 0; \}/);
    expect(css).toMatch(/max-width: 860px\) \{ main:has\(\.shell\) > \.pfq \{ padding-left: 0 !important/);
  });
  it("uses the phone gutter of .wrap (14px) up to 760px", () => {
    expect(css).toMatch(/max-width: 760px\) \{ \.pfq-in \{ width: calc\(100% - 28px\)/);
  });
});
