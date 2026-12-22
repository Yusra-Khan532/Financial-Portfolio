import { readFileSync } from "node:fs";
import { join } from "node:path";
import { describe, expect, it } from "vitest";

const read = (...p: string[]) => readFileSync(join(__dirname, "..", ...p), "utf8");

describe("the company logo tile's rules load wherever a logo is drawn", () => {
  it("the Logo component brings its own sheet, and no other sheet holds the tile's base rules", () => {
    expect(read("components", "search", "parts.tsx")).toContain('import "../../styles/company-logo.css";');
    const own = read("styles", "company-logo.css");
    expect(own).toMatch(/^\.gs-logo \{ flex: none; display: grid; place-items: center; overflow: hidden; \}/m);   // an inline span ignores width and height without it
    expect(own).toMatch(/^\.gs-logo-img \{ background: #fff;/m);
    expect(read("styles", "search.css")).not.toMatch(/^\.gs-logo(-img|-txt|-news)? \{/m);
  });
});
