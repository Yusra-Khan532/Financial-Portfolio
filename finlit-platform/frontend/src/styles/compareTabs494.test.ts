// Task #494 (the team's marked screenshot of /compare): "spread this across from left to right". The tab bar was `width: fit-content`, so it stopped
// after the last tab; it now spans the content and the tabs share the width evenly (they still wrap on a narrow screen).
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { describe, expect, it } from "vitest";

const css = readFileSync(join(process.cwd(), "src/styles/tools.css"), "utf8");
const rule = (sel: string) => (css.match(new RegExp(sel.replace(/[.*+?^${}()|[\]\\]/g, "\\$&") + " \\{([^}]*)\\}")) ?? [])[1] ?? "";

describe("Compare companies: the tab bar spans the page (task #494)", () => {
  it("the bar is as wide as the content, not as wide as its tabs", () => {
    expect(rule(".cmp-tabs")).toContain("width: 100%;");
    expect(rule(".cmp-tabs")).not.toContain("fit-content");
  });
  it("the tabs grow to share the width, centred, and still wrap on a phone", () => {
    expect(rule(".cmp-tabs button")).toContain("flex: 1 1 auto;");
    expect(rule(".cmp-tabs button")).toContain("justify-content: center;");
    expect(rule(".cmp-tabs")).toContain("flex-wrap: wrap;");
  });
});
