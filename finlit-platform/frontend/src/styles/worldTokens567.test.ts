// Task #567 follow-up (seen live on 7 Dec 2026 after Part 22 shipped): world.css coloured the Sources page's state pills and the "In use now" pill
// with --pos and --neg, which no stylesheet defines, so every pill showed in plain text colour; and the "In use now" pill floated in the middle of
// the row. Guard: every custom property world.css reads without a fallback is defined in a site stylesheet, and the In use now pill sits at the right.
import { readFileSync, readdirSync } from "node:fs";
import { join } from "node:path";
import { describe, expect, it } from "vitest";

const DIR = join(__dirname);
const world = readFileSync(join(DIR, "world.css"), "utf8");
const defined = new Set<string>();
for (const f of readdirSync(DIR).filter((n) => n.endsWith(".css"))) {
  for (const m of readFileSync(join(DIR, f), "utf8").matchAll(/(--[\w-]+)\s*:/g)) defined.add(m[1]);
}
for (const f of ["../index.css"]) {
  try { for (const m of readFileSync(join(DIR, f), "utf8").matchAll(/(--[\w-]+)\s*:/g)) defined.add(m[1]); } catch { /* not every build has it */ }
}

describe("world.css (Global Desk pages)", () => {
  it("reads only custom properties the site defines (a var() with no fallback must exist)", () => {
    const used = [...world.matchAll(/var\((--[\w-]+)\s*\)/g)].map((m) => m[1]);
    expect(used.length).toBeGreaterThan(10);
    expect([...new Set(used.filter((v) => !defined.has(v)))]).toEqual([]);
  });
  it("working and failing pills use the site's gain and loss colours", () => {
    expect(world).toMatch(/\.wd-state\.wd-ok \{ color: var\(--gain\)/);
    expect(world).toMatch(/\.wd-state\.wd-bad \{ color: var\(--loss\)/);
    expect(world).toMatch(/\.wd-inuse \{[^}]*color: var\(--gain\)/);
  });
  it("the In use now pill sits at the right, beside the state pill", () => {
    expect(world).toMatch(/\.wd-src-top \.wd-inuse \{ margin-left: auto; \}/);
  });
});
