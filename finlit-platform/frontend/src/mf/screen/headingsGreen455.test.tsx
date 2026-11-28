// Task #455 (team, 28 Nov 2026): "make these headings green and this shall be across all filters".
// jsdom does not apply imported CSS, so the rules are read from the style files: the Mutual Fund Screener's section headings use the same
// green token as the group headings of the Mutual Funds and Stock screener filter panels, and the Panel loads the file after task #372's rule.
import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { describe, expect, it } from "vitest";

const css = (f: string) => readFileSync(resolve(__dirname, "../../styles", f), "utf8");

describe("task #455: filter section headings in green", () => {
  it("the MF screener section headings take var(--gain)", () => {
    expect(css("task455.css")).toMatch(/\.mfs-panel \.mfs-sec\.mfs-sec\s*\{\s*color:\s*var\(--gain\);\s*\}/);
  });

  it("is the same green as the other filter panels' group headings", () => {
    expect(css("fundType427.css")).toMatch(/\.mf-freq-k\s*\{[^}]*color:\s*var\(--gain\)/);
    expect(css("task364.css")).toMatch(/\.srt-grp[^{]*\{[^}]*color:\s*var\(--gain\)/);
  });

  it("the green outranks task #372's text colour by weight, not by load order", () => {
    const panel = readFileSync(resolve(__dirname, "Panel.tsx"), "utf8");
    expect(panel).toContain("task455.css");
    // task372: `.mfs-panel .mfs-sec` = 2 classes; task455: `.mfs-panel .mfs-sec.mfs-sec` = 3 classes
    const classes = (sel: string) => (sel.match(/\./g) ?? []).length;
    const green = /([^{}]*)\{\s*color:\s*var\(--gain\)/.exec(css("task455.css"))![1].trim();
    expect(classes(green)).toBeGreaterThan(classes(".mfs-panel .mfs-sec"));
  });

  it("only the section headings change: the filter titles under them are not recoloured", () => {
    expect(css("task455.css")).not.toMatch(/fgx/);
  });
});
