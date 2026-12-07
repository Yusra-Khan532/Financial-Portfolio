// Task #567 follow-up (seen live on 7 Dec 2026 after Part 22 shipped): world.css coloured the Sources page's state pills with --pos and --neg,
// which no stylesheet defines, so every pill showed in plain text colour. Guard: every custom property world.css reads without a fallback is
// defined in a site stylesheet, and the state tones use the site's gain and loss colours. Task #572 rebuilt the page (tones wd-t-ok, wd-t-bad;
// the Console keeps .wd-inuse).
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
  it("working and failing states use the site's gain and loss colours", () => {
    expect(world).toMatch(/\.wd-t-ok \{ color: var\(--gain\)/);
    expect(world).toMatch(/\.wd-t-ok2 \{ color: var\(--gain\)/);
    expect(world).toMatch(/\.wd-t-bad \{ color: var\(--loss\)/);
    expect(world).toMatch(/\.wd-inuse \{[^}]*color: var\(--gain\)/);
    expect(world).not.toMatch(/var\(--(pos|neg)\)/);
  });
});
