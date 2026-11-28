// Task #403 rework (29 Nov 2026): the founder's signed-in check found My MF portfolio's table still read "Strong = lower risk" / "Strong = cheaper"
// while the fund page said "Higher is better: …". No Mutual Fund Score code may carry the old wording again: every place uses lib/mfScore partLine.
// Uses readdirSync with withFileTypes (no stat-then-read race, CodeQL js/file-system-race).
import { readdirSync, readFileSync } from "node:fs";
import { join } from "node:path";
import { describe, expect, it } from "vitest";

const SRC = join(__dirname, "..");
const DIRS = ["mf", "pages", "portfolio", "components", "lib"];
function files(dir: string): string[] {
  const out: string[] = [];
  for (const e of readdirSync(dir, { withFileTypes: true })) {
    const p = join(dir, e.name);
    if (e.isDirectory()) out.push(...files(p));
    else if (e.isFile() && /\.(tsx?|css)$/.test(e.name) && !/\.test\.tsx?$/.test(e.name)) out.push(p);
  }
  return out;
}
// Files that show the Mutual Fund Score (or its four parts): they import the score's helpers or the MF score card.
const isMfScore = (src: string) => /lib\/mfScore|mf\/ScoreCard|PartLine|score\.parts|h\.score\.words/.test(src);

describe("task #403: one wording for the Mutual Fund Score parts", () => {
  it("no Mutual Fund Score code still says 'Strong = lower risk', 'Strong = cheaper' or 'a strong Cost part means cheaper'", () => {
    const bad = DIRS.flatMap((d) => files(join(SRC, d)))
      .filter((f) => { const s = readFileSync(f, "utf8"); return isMfScore(s) && /Strong = (lower risk|cheaper)|Risk part means lower risk|Cost part means cheaper/i.test(s.replace(/^\s*\/\/.*$/gm, "")); })
      .map((f) => f.slice(SRC.length + 1));
    expect(bad).toEqual([]);
  });
});
