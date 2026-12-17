// Task #660 part R (25-n1): in the phone Filters sheet the "Below the 52-week high" range ran from x 292 to 540 px on a 375 px screen (the grid's 1fr
// track grew to the two inputs' natural width), so the sheet scrolled sideways (559 px in a 375 px box). The track may shrink and the inputs share it.
import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { describe, expect, it } from "vitest";

const css = readFileSync(resolve(process.cwd(), "src/styles/results710.css"), "utf8");
describe("task #660 R: the Results Filters sheet fits a phone", () => {
  it("25-n1: the price-position row is a shrinkable track and its two inputs share it", () => {
    expect(css).toMatch(/\.r7-ps-price \.r7-mp-r \{ grid-template-columns: minmax\(0, 1fr\);/);
    expect(css).toMatch(/\.r7-ps-price \.r7-rg input \{[^}]*flex: 1 1 0; width: 0; min-width: 0;/);
  });
});
