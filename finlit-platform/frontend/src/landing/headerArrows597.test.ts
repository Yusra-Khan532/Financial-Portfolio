// Task #597 (Chinmay, 7 Dec 2026): "remove these arrows from the landing page" (six header menus; More kept its arrow). It was a landing-only CSS rule.
// Task #651 (11 Dec 2026): the same six arrows are removed on every page, in the header itself (lib/nav.ts: only More has \`arrow\`), so the landing
// page needs no rule of its own and none is left behind.
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { describe, expect, it } from "vitest";
import { HEADER_MENUS } from "../lib/nav";

const css = readFileSync(join(__dirname, "landing-overrides.css"), "utf8").replace(/\/\*[\s\S]*?\*\//g, "");

describe("task #597 / #651: no arrows beside the six marked header menus, the landing page included", () => {
  it("the marked six have no arrow in the header's own data; More keeps it", () => {
    const byLabel = Object.fromEntries(HEADER_MENUS.map((m) => [m.label, m]));
    for (const l of ["My portfolio", "Research", "Markets", "Results & news", "MF & ETF", "Plans"]) expect(byLabel[l].arrow, l).toBeFalsy();
    expect(byLabel["More"].arrow).toBe(true);
  });
  it("the header draws the arrow only where the data asks, and every menu keeps aria-haspopup", () => {
    const hdr = readFileSync(join(__dirname, "..", "components", "header", "SiteHeader.tsx"), "utf8");
    expect(hdr).toContain('{m.label}{m.arrow && <HIcon name="chevron" size={16} className="flh-chev" />}');
    expect(hdr).toContain('aria-haspopup="true"');
  });
  it("the landing page keeps no separate rule hiding header arrows", () => {
    expect(css).not.toMatch(/\.flh-chev\s*\{\s*display:\s*none/);
  });
});
