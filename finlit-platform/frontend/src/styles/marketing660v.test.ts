// Task #660 (part V): About, Why we exist, Services and Connect AI assistants have a 32 px title on a phone (40 px took three lines; 37-ph1); the
// browser extension's questions are 44 px tap targets (the summary was 22 px; 37-ph2).
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { describe, expect, it } from "vitest";

const read = (f: string) => readFileSync(join(__dirname, "..", f), "utf8");

describe("37-ph1: the four marketing titles on a phone", () => {
  it("each page head carries the page class and loads the sheet; the sheet sets 32 px under 640 px only", () => {
    for (const f of ["About", "Why", "Services", "ConnectAI"]) {
      const s = read(`pages/${f}.tsx`);
      expect(s, f).toContain('<section className="pagehead mh660">');
      expect(s, f).toContain('import "../styles/markethead660.css";');
    }
    expect(read("styles/markethead660.css")).toMatch(/@media \(max-width: 640px\) \{\n {2}\.pagehead\.mh660 h1\.ui-title--marketing \{ font-size: var\(--fs-32\); line-height: var\(--lh-32\); \}\n\}/);
  });
});

describe("37-ph2: the extension's questions", () => {
  it("the summary is at least 44 px tall and the row keeps its height", () => {
    const css = read("styles/extension.css");
    expect(css).toMatch(/\.ext-faq summary \{ cursor: pointer; font-weight: 600; box-sizing: border-box; min-height: 44px; padding: 11px 0; \}/);
    expect(css).toMatch(/\.ext-faq details \{ border-top: 1px solid var\(--border\); padding: 1px 0; \}/);
  });
});
