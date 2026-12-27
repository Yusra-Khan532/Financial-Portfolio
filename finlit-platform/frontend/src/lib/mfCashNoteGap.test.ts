// 27 Dec 2026 (the coordinator, on PR #2781's pictures): the cash note under section 06's Lead stood tight on the figures box below it, on the phone
// and the laptop. It keeps the Lead's own gap below it, so the note sits with the same space above and below.
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { describe, expect, it } from "vitest";

const css = readFileSync(join(process.cwd(), "src/styles/mfreport546.css"), "utf8");
const gap = (sel: string) => {
  const m = css.match(new RegExp(`\\.msr ${sel.replace(".", "\\.")} \\{[^}]*margin-bottom: (\\d+)px`));
  return m ? Number(m[1]) : null;
};

describe("section 06: the cash note's gap", () => {
  it("the note has the Lead's gap below it", () => {
    expect(gap(".msr-lead")).toBe(24);
    expect(gap(".msr-cashnote")).toBe(gap(".msr-lead"));
  });
  it("the note carries that class", () => {
    expect(readFileSync(join(process.cwd(), "src/mf/report/sectionsB.tsx"), "utf8")).toContain('className="msr-small msr-muted msr-cashnote"');
  });
});
