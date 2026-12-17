// Task #742 (Chinmay Jain, 15 Dec 2026: "There exist only darkmode of the insight and blog page ... make light mode of the same and no changes in
// alignment or sizes of text ... Don't change anything in dark mode just make changes in light mode and follow the colour combination that is present
// in website for light mode"). The blog home (/blog, "Insights & blog") and the article's "Keep reading" band were drawn on the night greens in both
// themes. These checks read the stylesheets: every dark surface of the home and the band has a light rule, the light rules only ever apply under
// data-theme="light" (dark untouched), they change colours only (no size, spacing or border width, so nothing moves), their colours are the site's
// light tokens, and every text pair is WCAG AA. The browser checks (0 changed pixels in dark, identical boxes in light) are in the pull request.
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { describe, expect, it } from "vitest";

const src = (p: string) => readFileSync(join(__dirname, "..", p), "utf8").replace(/\/\*[\s\S]*?\*\//g, "");
const site = src("styles/blog594-site.css");
const blog = src("content/blog594/blog594.css");
const luxe = src("styles/luxe.css");
const rules = (css: string) => [...css.matchAll(/([^{}]+)\{([^{}]*)\}/g)].map((m) => ({ sel: m[1].trim(), body: m[2].trim() }));
const light = rules(site).filter((r) => r.sel.startsWith(":root[data-theme=\"light\"]"));

const hex = (h: string) => [1, 3, 5].map((i) => parseInt(h.slice(i, i + 2), 16));
const lum = (c: number[]) => { const [r, g, b] = c.map((x) => x / 255).map((x) => (x <= 0.03928 ? x / 12.92 : ((x + 0.055) / 1.055) ** 2.4)); return 0.2126 * r + 0.7152 * g + 0.0722 * b; };
const ratio = (a: string, b: string) => { const [x, y] = [lum(hex(a)), lum(hex(b))].sort((m, n) => n - m); return (x + 0.05) / (y + 0.05); };
/** the blog's own light tokens (blog594.css, `.blg{...}`) */
const tok = (name: string) => { const m = blog.match(new RegExp(`--${name}:(#[0-9a-f]{6})`, "i")); expect(m, name).not.toBeNull(); return m![1].toLowerCase(); };

describe("task #742: the blog home and Keep reading have a light theme", () => {
  it("every dark surface of the blog home and the Keep reading band has a light rule (the page was dark in both themes)", () => {
    const darkSurfaces = [".blg.blg-home", ".blg .blg-hero", ".blg .blg-filters", ".blg .blg-chip", ".blg .blg-chip[aria-selected=\"true\"]", ".blg .blg-seg",
      ".blg .blg-seg button[aria-pressed=\"true\"]", ".blg .blg-search", ".blg .blg-listing", ".blg .blg-see-all", ".blg.blg-home .blg-news .blg-box", ".blg .blg-keep",
      ".blg .blg-tabs button", ".blg .blg-tabs button[aria-selected=\"true\"]"];
    for (const s of darkSurfaces) {
      expect(blog, s).toMatch(new RegExp(`(^|[},])${s.replace(/[.*+?^${}()|[\]\\]/g, "\\$&")}\\{[^}]*var\\(--(night|forest|chip-on|on-dark)`, "m"));   // dark in blog594.css
      expect(light.some((r) => r.sel.split(",").some((x) => x.trim() === `:root[data-theme="light"] ${s}`)), s).toBe(true);
    }
    // the texts that were cream on the night greens
    for (const s of [".blg .blg-hero h1", ".blg .blg-hero p", ".blg .blg-eyebrow", ".blg .blg-count", ".blg .blg-listing .blg-sec-head h2", ".blg .blg-listing .blg-sec-head p",
      ".blg .blg-keep .blg-sec-head h2", ".blg .blg-keep .blg-sec-head p", ".blg .blg-empty p", ".blg.blg-home .blg-news h2", ".blg.blg-home .blg-news p", ".blg .blg-search::placeholder"])
      expect(light.some((r) => r.sel.split(",").some((x) => x.trim() === `:root[data-theme="light"] ${s}`)), s).toBe(true);
  });

  it("dark stays as it was: every new rule needs data-theme=\"light\", and the dark-only red of the home's band is kept off the light page", () => {
    const at = site.indexOf(':root[data-theme="light"] .blg.blg-home {');
    expect(at).toBeGreaterThan(0);
    for (const r of rules(site.slice(at))) for (const one of r.sel.split(",")) expect(one.trim(), one).toMatch(/^:root\[data-theme="light"\] \.blg[ .]/);
    expect(site).toContain(':root:not([data-theme="light"]) .blg.blg-home .blg-msg.blg-bad {');
    expect(site).not.toMatch(/(^|\})\s*\.blg\.blg-home \.blg-msg\.blg-bad \{/);
    // the article's dark theme is untouched
    expect(site).toMatch(/:root\[data-theme="dark"\] \.blg\.blg-article \{\s*--bg: #0f1d17;/);
  });

  it("only colours change in light: no size, spacing, font or border width, so every box keeps its place", () => {
    expect(light.length).toBeGreaterThan(25);
    const allowed = new Set(["background", "color", "border-color", "border-top-color", "fill", "stroke", "outline-color"]);
    for (const r of light) for (const decl of r.body.split(";").map((d) => d.trim()).filter(Boolean)) {
      const prop = decl.split(":")[0].trim();
      expect(allowed.has(prop), `${r.sel} { ${decl} }`).toBe(true);
      if (prop === "background") expect(decl, r.sel).toMatch(/^background: (var\(--[\w-]+\)|linear-gradient\(180deg, var\(--surface-2\), var\(--bg\)\));?$/);
      else expect(decl, r.sel).toMatch(/: var\(--[\w-]+\)$/);   // tokens only, never a new colour
    }
  });

  it("the light colours are the site's light theme (luxe.css) and every text pair reads at WCAG AA (4.5:1)", () => {
    const siteLight = luxe.match(/:root\[data-theme="light"\] \{([^}]*)\}/)![1].toLowerCase();
    for (const [mine, theirs] of [["bg", "bg"], ["surface", "s1"], ["surface-2", "s2"], ["border", "border"], ["border-strong", "border-strong"]] as const)
      expect(siteLight, mine).toContain(`--${theirs}: ${tok(mine)}`);
    const [bg, surface, band, text, text2, text3, green, loss, goldInk] = ["bg", "surface", "surface-2", "text", "text-2", "text-3", "green", "loss", "gold-ink"].map(tok);
    const pairs: [string, string, string][] = [
      ["title, chips, See all on the page", text, bg], ["chips and search", text, surface], ["hero and newsletter copy", text2, band], ["empty state", text2, bg],
      ["count, section notes", text3, bg], ["Keep reading note", text3, band], ["search placeholder", text3, surface], ["eyebrow and drawing words on the hero", green, band],
      ["selected chip, tab, switch, green buttons", surface, green], ["newsletter error", loss, band], ["focus ring", goldInk, bg],
    ];
    for (const [what, fg, on] of pairs) expect(ratio(fg, on), what).toBeGreaterThanOrEqual(4.5);
    // before: the page kept the night greens' cream ink; on the light paper that ink would be unreadable, which is why every text has its light rule
    expect(ratio(tok("on-dark"), bg)).toBeLessThan(1.5);
  });
});
