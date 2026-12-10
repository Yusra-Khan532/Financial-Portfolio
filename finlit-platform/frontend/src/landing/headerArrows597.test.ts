// Task #597 (Chinmay, 7 Dec 2026): "remove these arrows from the landing page". The six marked header menus lose their drop-down arrow on the
// landing page only (landing-overrides.css, guarded by the landing page's own hero so other pages keep theirs); More keeps its arrow.
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { describe, expect, it } from "vitest";
import { HEADER_MENUS } from "../lib/nav";

const css = readFileSync(join(__dirname, "landing-overrides.css"), "utf8").replace(/\/\*[\s\S]*?\*\//g, "");

describe("task #597: no arrows beside the six marked header menus on the landing page", () => {
  const rule = css.match(/([^{}]*\.flh-chev)\{display:none\}/);
  it("hides the arrow of exactly the six marked menus, by the ids the header uses", () => {
    expect(rule).not.toBeNull();
    const ids = [...rule![1].matchAll(/\[data-menu=([a-z]+)\]/g)].map((m) => m[1]);
    const byLabel = Object.fromEntries(HEADER_MENUS.map((m) => [m.label, m.id]));
    expect(ids).toEqual(["My portfolio", "Research", "Markets", "Results & news", "MF & ETF", "Plans"].map((l) => byLabel[l]));
    expect(ids).not.toContain(byLabel["More"]);   // not marked: More keeps its arrow
  });
  it("only on the landing page: the rule needs the landing hero (main .hh > .hh-top), so the header elsewhere is unchanged", () => {
    expect(rule![1].trim().startsWith(":root:has(main .hh>.hh-top) .flh .flh-mb:is(")).toBe(true);
  });
  it("the header still draws every menu's arrow (the button keeps aria-haspopup and its chevron)", () => {
    const hdr = readFileSync(join(__dirname, "..", "components", "header", "SiteHeader.tsx"), "utf8");
    expect(hdr).toContain('{m.label}<HIcon name="chevron" size={16} className="flh-chev" />');   // task #626: the set's chevronDown at 16 px
    expect(hdr).toContain('aria-haspopup="true"');
  });
});
