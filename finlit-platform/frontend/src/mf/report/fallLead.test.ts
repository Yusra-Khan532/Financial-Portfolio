// KC-2's check (27 Dec 2026): the Risk lead's figure uses the months in which similar funds fell, not the market's; 100 (or a figure that rounds
// to it, as the bar prints it) is "about as much", where it used to say "more". Volatility is the day-to-day move, as a yearly figure.
import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { describe, expect, it } from "vitest";
import { fallLead } from "./sectionsA";

const src = (...p: string[]) => readFileSync(resolve(process.cwd(), "src", ...p), "utf8");

describe("the fund page's fall and volatility sentences", () => {
  it("names similar funds' falling months, and reads 100 as about as much", () => {
    expect(fallLead(72)).toBe("It fell less than similar funds in the months they fell.");
    expect(fallLead(118)).toBe("It fell more than similar funds in the months they fell.");
    for (const dc of [100, 99.6, 100.4]) expect(fallLead(dc)).toBe("It fell about as much as similar funds in the months they fell.");
    expect(fallLead(99.4)).toMatch(/fell less/);
    expect(fallLead(100.5)).toMatch(/fell more/);
  });
  it("never says 'when markets fell', and volatility is the day-to-day move as a yearly figure, on the report and the compare page", () => {
    const files = [src("mf", "report", "sectionsA.tsx"), src("mf", "compare548", "ui.tsx"), src("mf", "compare548", "Page.tsx")];
    for (const t of files) {
      expect(t).not.toMatch(/when markets fell|NAV swings in a year|swings around its average/);
    }
    expect(files[0]).toContain('sub="how much the NAV moves from day to day, as a yearly figure"');
    expect(files[1]).toContain("How much the NAV moves from day to day, as a yearly figure");
    expect(files[2]).toContain("How much the NAV moves from day to day, shown as a yearly figure");
  });
});
