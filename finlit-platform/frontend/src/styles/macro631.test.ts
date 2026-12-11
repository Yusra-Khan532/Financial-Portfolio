// Task #631 MC1 (UI/UX audit, 9 Dec 2026): "'GDP grew 7.92%' sits alone on a second row".
// On live (10 Dec) at 1,023px the four readings took 3 columns, leaving the fourth alone; "More readings" (three cards) did the same from
// about 520 to 774px of room. The grid now never leaves one reading alone on a row.
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { describe, expect, it } from "vitest";

const css = readFileSync(join(process.cwd(), "src", "styles/macro.css"), "utf8");
const rule = (sel: string) => css.split("\n").find((l) => l.startsWith(sel + " {")) ?? "";
// The track minimum the rule gives at a given width of room, evaluated the way the browser does (px only).
const minTrack = (r: string, room: number) => {
  const e = r.match(/minmax\((min\(.*\)), 1fr\)\)/)![1]
    .replace(/(\d+(?:\.\d+)?)px/g, "$1").replace(/100%/g, String(room)).replace(/50%/g, String(room / 2))
    .replace(/calc\(/g, "(").replace(/\bmin\(/g, "Math.min(").replace(/\bmax\(/g, "Math.max(");
  return Function(`return ${e}`)() as number;
};
const cols = (r: string, room: number) => { const t = Math.min(room, minTrack(r, room)); return Math.max(1, Math.floor((room + 12) / (t + 12))); };
const alone = (n: number, c: number) => Math.min(n, c) > 1 && n % Math.min(n, c) === 1;

describe("task #631 MC1: no macro reading alone on a row", () => {
  const four = rule(".mc-ins:has(> :nth-child(4):last-child)"), three = rule(".mc-ins:has(> :nth-child(3):last-child)");
  it("has rules for four and three readings", () => {
    expect(four).not.toBe("");
    expect(three).not.toBe("");
  });
  it("four readings take 4, 2 or 1 columns, never 3, at every width from 300 to 1,600px", () => {
    for (let w = 300; w <= 1600; w += 1) expect([1, 2, 4], `room ${w}px`).toContain(Math.min(4, cols(four, w)));
  });
  it("three readings take 3 or 1 columns, never 2, at every width from 300 to 1,600px", () => {
    for (let w = 300; w <= 1600; w += 1) expect(alone(3, cols(three, w)), `room ${w}px`).toBe(false);
  });
  it("the old single rule (minmax(250px, 1fr)) left one alone, e.g. at 1,000px for four and 600px for three", () => {
    const old = ".mc-ins { display: grid; grid-template-columns: repeat(auto-fit, minmax(min(100%, 250px), 1fr)); }";
    expect(alone(4, cols(old, 1000))).toBe(true);
    expect(alone(3, cols(old, 600))).toBe(true);
  });
});
