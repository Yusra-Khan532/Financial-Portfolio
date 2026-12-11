// Task #537 (Today, Sector Rotation): the ranking ladder holds 19 sectors or 37 industries. The grid names 19 columns, so the squares past the 19th went into
// implicit columns sized to their number: uneven on a desktop, and 33 px past the window on a phone (live, Rotation's Industries view at 390).
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { describe, expect, it } from "vitest";

const css = readFileSync(join(__dirname, "sectors-premium.css"), "utf8").replace(/\/\*[\s\S]*?\*\//g, "");

describe("Sector Rotation's ranking ladder", () => {
  it("puts every square past the named columns in an equal column too", () => {
    expect(css).toMatch(/html \.wrap\.sx\.sp\.sx-new \.spx-lad \{ grid-auto-columns: minmax\(0, 1fr\); \}/);
  });
  it("on a phone, wraps a ladder longer than 19 into rows of 19, 1 to 19 first, and keeps two-digit ranks inside their squares", () => {
    const phone = css.slice(css.indexOf("@media (max-width: 640px) {\n  html .wrap.sx.sp.sx-new .spx-lad:has(> i:nth-child(20))"));
    const block = phone.slice(0, phone.indexOf("\n}\n"));
    expect(block).toContain(".spx-lad:has(> i:nth-child(20)) { grid-template-columns: repeat(19, minmax(0, 1fr)); grid-auto-flow: row; row-gap: 4px; }");
    expect(block).toContain(".spx-lad i { letter-spacing: -0.07em; }");
  });
});
