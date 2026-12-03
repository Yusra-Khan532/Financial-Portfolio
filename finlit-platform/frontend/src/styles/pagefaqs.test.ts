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
  it("starts after the side menu exactly as the page does (task #499: 112px, the 92px menu plus its 20px margin; 320px with All pages open; none with the top bar), and not at all on a phone", () => {
    expect(css).toMatch(/main:has\(\.shell\.is-side\) > \.pfq \{ padding-left: 112px/);
    expect(css).toMatch(/main:has\(\.nv-side\.is-all\) > \.pfq \{ padding-left: 320px/);
    expect(css).toMatch(/max-width: 860px\) \{ main:has\(\.shell\) > \.pfq \{ padding-left: 0 !important/);
  });
  it("uses the phone gutter of .wrap (14px) up to 760px", () => {
    expect(css).toMatch(/max-width: 760px\) \{ \.pfq-in \{ width: calc\(100% - 28px\)/);
  });
});
