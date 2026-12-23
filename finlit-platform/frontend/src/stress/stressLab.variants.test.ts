import { describe, expect, it } from "vitest";
import { readdirSync, readFileSync } from "node:fs";
import { join } from "node:path";
import { DRAW_PARTS, partOf, VARIANTS } from "./stressLab.variants";

describe("the Stress Lab payload loop, split over files for CI speed, still draws every variant exactly once", () => {
  it("the parts together hold every variant, each once", () => {
    const all = Array.from({ length: DRAW_PARTS }, (_, k) => partOf(k)).flat();
    expect(all.sort()).toEqual(Object.keys(VARIANTS).sort());
    expect(Object.keys(VARIANTS).length).toBeGreaterThanOrEqual(18);
  });
  it("there is one test file per part, and each draws its own part", () => {
    const dir = join(__dirname);
    const files = readdirSync(dir).filter((f) => /^stressLab\.payloadsDraw\.part\d+\.test\.ts$/.test(f)).sort();
    expect(files).toEqual(Array.from({ length: DRAW_PARTS }, (_, k) => `stressLab.payloadsDraw.part${k + 1}.test.ts`));
    files.forEach((f, k) => expect(readFileSync(join(dir, f), "utf8")).toContain(`drawEveryPayload(${k});`));
  });
});
