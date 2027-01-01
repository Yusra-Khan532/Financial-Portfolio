// Task #935: a company whose accounts are still per old share after a bonus or split says so beside its earnings per share.
import { readFileSync } from "node:fs";
import { describe, expect, it } from "vitest";

const src = (f: string) => readFileSync(`src/stock/${f}`, "utf8");
describe("the words beside figures per old share (task #935)", () => {
  it("stand with the profit and loss, the latest quarter and the 52-week high, from the server's own text", () => {
    expect(src("Sections.tsx")).toContain("const plNotes = [f.perShareNote, ");   // #930: the three statements stand one below the other, so the line is the profit and loss table's own (yearly and quarterly)
    expect(src("Sections4.tsx")).toContain("{f.perShareNote && ");
    expect(src("Sections.tsx")).toContain("s.range52.high == null && s.profile.perShareNote");
  });
});
