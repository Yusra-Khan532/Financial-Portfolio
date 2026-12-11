// Task #631 T1: All tools cut each tool's one-line description at about 40 characters ("Filter every listed company by size, valu…"), on 22 tiles
// at 1440px and 30 at 390px. The description now wraps and shows in full.
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { describe, expect, it } from "vitest";

describe("All tools shows each description in full (task #631 T1)", () => {
  it("the description is not held to one line or cut with an ellipsis", () => {
    const css = readFileSync(join(__dirname, "../styles/all-tools.css"), "utf8");
    const rule = css.match(/\.atl-s \{[^}]*\}/)![0];
    expect(rule).not.toMatch(/white-space: nowrap|text-overflow: ellipsis|overflow: hidden|line-clamp/);
    expect(rule).toContain("overflow-wrap: anywhere");
  });
});
