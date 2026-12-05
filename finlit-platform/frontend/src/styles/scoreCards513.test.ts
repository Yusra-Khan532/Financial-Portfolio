// Task #513 ("too much white space adjust the content inside so it fills fully"): on Fund Compare, beside the Score shape card, each score card is
// stretched to the radar's height; its four parts now run the full card width and share out that height, so the card has no empty lower half.
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { describe, expect, it } from "vitest";

const css = readFileSync(join(process.cwd(), "src", "styles", "fundcompare492.css"), "utf8");
const block = (() => { const i = css.indexOf("@media (min-width: 1101px) {\n  .fcx .fcx-scoregrid:has(.fcx-radar) .fcx-scard"); expect(i).toBeGreaterThan(-1); return css.slice(i, css.indexOf("\n}\n", i)); })();
const rule = (sel: string) => { const i = block.indexOf(sel + " {"); expect(i, sel).toBeGreaterThan(-1); return block.slice(i, block.indexOf("}", i)); };
const P = ".fcx .fcx-scoregrid:has(.fcx-radar) .fcx-scard";

describe("task #513: score cards beside the radar fill their height", () => {
  it("the grid still stretches the cards to the radar's height", () => {
    expect(css).toMatch(/\.fcx \.fcx-scoregrid \{[^}]*align-items: stretch;/);
  });
  it("only the desktop layout with the radar beside the cards changes (phones and the four-across row keep theirs)", () => {
    expect(css.match(/:has\(\.fcx-radar\) \.fcx-scard/g)!.length).toBeGreaterThan(0);
    for (const m of css.matchAll(/^.*:has\(\.fcx-radar\) \.fcx-scard.*$/gm)) expect(block).toContain(m[0].trim());
  });
  it("the ring and name sit on top and the parts take the rest of the card's height", () => {
    expect(rule(P)).toMatch(/display: grid;/);
    expect(rule(P)).toMatch(/grid-template-rows: auto auto 1fr;/);
    expect(rule(`${P} .fcx-sb`)).toMatch(/display: contents;/);
    const parts = rule(`${P} .fcx-parts`);
    expect(parts).toMatch(/grid-column: 1 \/ -1;/);
    expect(parts).toMatch(/align-self: stretch;/);
    expect(parts).toMatch(/align-content: space-evenly;/);
  });
  it("each part shows its name and value over a full-width, thicker bar", () => {
    expect(rule(`${P} .fcx-parts li`)).toMatch(/grid-template-areas: "n v" "b b";/);
    expect(rule(`${P} .fcx-parts .fcx-bar`)).toMatch(/grid-area: b; height: 8px;/);
  });
});
