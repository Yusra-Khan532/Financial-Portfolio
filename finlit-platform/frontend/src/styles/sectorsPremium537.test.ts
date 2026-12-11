// Task #537 (dev pack 47, version 4.4): the Sector Pulse and Sector Rotation design system (README Part A) as the pack's stylesheet, scoped to the
// pages' own wrapper and loaded after every sheet it adjusts.
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { describe, expect, it } from "vitest";

const css = readFileSync(join(__dirname, "sectors-premium.css"), "utf8");
const page = (f: string) => readFileSync(join(__dirname, "../pages", f), "utf8");
const rules = css.replace(/\/\*[\s\S]*?\*\//g, "");
const topLevel = (sel: string) => { const out: string[] = []; let d = 0, cur = ""; for (const ch of sel) { if (ch === "(") d++; if (ch === ")") d--; if (ch === "," && d === 0) { out.push(cur); cur = ""; } else cur += ch; } return [...out, cur]; };

describe("sectors-premium.css (dev-47 4.4)", () => {
  it("every rule is scoped to the sector pages' wrapper (.wrap.sx.sp.sx-new), so no other page changes", () => {
    const sels = (rules.match(/(^|[;}])\s*([^@{};][^{};]*)\{/g) ?? []).map((m) => m.replace(/^[;}]?\s*/, "").replace(/\{$/, "").trim())
      .filter((s) => s && !s.startsWith("@") && !/^(from|to|\d+%)$/.test(s));
    expect(sels.length).toBeGreaterThan(1000);
    for (const sel of sels) for (const part of topLevel(sel)) expect(part.trim(), sel).toMatch(/^html(\[data-theme=(dark|light)\])? \.wrap\.sx\.sp\.sx-new\b/);
  });
  it("the preview's own switch pill is not shipped", () => { expect(rules).not.toContain(".spx-pv2"); });
  it("A1-A5: page tabs as underline tabs, steps as pills, one surface, serif titles, weights to 600 (700 in three numerals)", () => {
    expect(rules).toMatch(/\.sp-head-bar \.sp-tabs a\.ui-tab\.active,[^{]*\{[^}]*border-bottom-color: var\(--spx-gold\)/);
    expect(rules).toMatch(/\.sp-head h1\.ui-title \{ font: 500 var\(--ui-fs-34\)\/1\.12 var\(--font-serif\)/);
    expect(rules).not.toMatch(/font(-weight)?:\s*(800|900)\b/);   // the pack keeps 700 only for three small numerals (map ring, momentum list, sorted arrow)
  });
  it("4.3f: dark mode draws cards in the site's own tokens", () => {
    expect(rules).toMatch(/html\[data-theme=dark\] \.wrap\.sx\.sp\.sx-new \{/);
  });
  it("both pages load it after every other sheet, and carry the scope class", () => {
    for (const f of ["SectorPulse.tsx", "SectorRotation.tsx"]) {
      const imports = page(f).split("\n").filter((l) => l.startsWith('import "../styles/'));
      // task #542 (R10): the team's 4.4.2 patch follows it, so the patch's fixes win
      expect(imports.slice(-2).map((l) => l.match(/styles\/([\w.-]+\.css)/)?.[1]), f).toEqual(["sectors-premium.css", "sectors-premium-4.4.2.css"]);
      expect(page(f), f).toMatch(/className=\{?"wrap sx sp[^"]*sx-new/);
    }
  });
});
