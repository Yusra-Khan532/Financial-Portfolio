// Task #660 part Z (the UI/UX pack of 13 Dec 2026, row 16-ph4): /sectors/finance at 375 px had 12 tap targets under 24 px. The page's own links (the
// breadcrumb, the sub-industry links, "Open Sector Rotation →", 17 to 18 px of text) get 4 px of padding above and below, taken back by a matching
// negative margin, so each is 25 px or taller and nothing on the page moves. Its i buttons' tap area (42 px measured, the site's ::after sits inside the border) grows to 44 px on a phone.
import { describe, expect, it } from "vitest";
import { readFileSync } from "node:fs";
import { join } from "node:path";

const read = (f: string) => readFileSync(join(__dirname, "..", f), "utf8");
const sheet = read("styles/sectorind660z.css");
const rules = sheet.replace(/\/\*[\s\S]*?\*\//g, "").split("\n").filter((l) => l.includes("{") && !l.includes("@media") && !l.includes("::after"));

describe("16-ph4 the industry page's links on a phone", () => {
  it("are loaded on that page only, after the sheets they adjust", () => {
    const page = read("pages/SectorIndustry.tsx");
    expect(page.indexOf('import "../styles/sectorind660z.css"')).toBeGreaterThan(page.indexOf('import "../styles/sectors-premium-4.4.2.css"'));
    expect(page.indexOf('import "../styles/sectorind660z.css"')).toBeGreaterThan(page.indexOf('import "../styles/sectors-premium.css"'));
  });
  it("every rule is scoped to the page's own root and outranks sectors-premium.css's rules for the same links", () => {
    expect(rules.length).toBe(3);
    for (const r of rules) expect(r.startsWith("html .wrap.sx.sp.sx-new.spx-secp ")).toBe(true);
    for (const sel of [".spx-crumb a", ".spx-indl li a", ".spx-ss-link"]) expect(rules.some((r) => r.includes(sel + " {"))).toBe(true);
  });
  it("grow each link to 24 px or more (17 + 4 + 4) and take the room back, so the layout stays", () => {
    for (const r of rules) {
      const pad = +r.match(/padding-block: (\d+)px/)![1], back = +r.match(/margin-block: -(\d+)px/)![1];
      expect(17 + 2 * pad).toBeGreaterThanOrEqual(24);
      expect(back).toBe(pad);
    }
  });
  it("the i buttons' tap area is 44 px on a phone: the site's ::after (inset -13px) sits inside the 1 px border, 16 + 26 = 42, so this page sets -14px", () => {
    expect(read("styles/phone310.css")).toContain(":root .sp-i::after { content: \"\"; position: absolute; inset: -13px; }");
    const m = sheet.match(/@media \(max-width: 860px\) \{\s*html \.wrap\.sx\.sp\.sx-new\.spx-secp \.sp-i::after \{ inset: -(\d+)px; \}/);
    expect(m).not.toBeNull();
    expect(16 + 2 * +m![1]).toBeGreaterThanOrEqual(44);
  });
});
