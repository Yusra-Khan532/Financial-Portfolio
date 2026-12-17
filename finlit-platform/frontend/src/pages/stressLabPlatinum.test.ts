// The owner (15 Dec 2026): "make Stress Lab Platinum too". The server already answers every /api/stress/* route to Platinum only (stress/router.py
// is_platinum, task #410), but the page still asked "silver" for its quick picks and "gold" for Compare two and the other scenarios, and Compare's
// Stress test tab opened for Gold, so a Gold member was sent to a page whose every request was refused. Would have caught: any Stress Lab check that is
// not the one Platinum constant, and Gold wording in the lab's own lines.
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { describe, expect, it } from "vitest";
import { PLAN_FOR_STRESS_LAB } from "../lib/planGates";

const read = (p: string) => readFileSync(join(__dirname, p), "utf8");

describe("Stress Lab is Platinum everywhere", () => {
  it("the one constant says platinum", () => {
    expect(PLAN_FOR_STRESS_LAB).toBe("platinum");
  });
  it("the Stress Lab page asks only that constant (no 'silver' or 'gold' checks left)", () => {
    const page = read("StressLab.tsx");
    expect(page).not.toMatch(/has\("(silver|gold)"\)/);
    expect(page).not.toMatch(/upgradeRef\.current\("(silver|gold)"/);
    expect(page).toMatch(/part of Platinum\./);
  });
  it("Compare's Stress test tab, its lock and its prompt use the Platinum constant; the 4-company limit stays Gold", () => {
    const cmp = read("Compare.tsx");
    expect(cmp).toMatch(/const stressOk = has\(PLAN_FOR_STRESS_LAB\)/);
    expect(cmp).toMatch(/t\.id === "stress" && !stressOk\)/);
    expect(cmp).toMatch(/<Gate tier=\{PLAN_FOR_STRESS_LAB\} title="Unlock Stress test"/);
    expect(cmp).toMatch(/upgrade\(PLAN_FOR_STRESS_LAB, "Comparing two companies under a stress is part of the Platinum plan\."\)/);
    expect(cmp).toMatch(/const max = has\("gold"\) \? 4 : 2;/);
  });
  it("the lab's own lines say Platinum, never Gold", () => {
    const lab = read("../stress/stressLab.js");
    for (const t of ["(Platinum shows the custom shocks)", "Trying other values comes with Platinum.", "Included with Platinum", "With Platinum you can try your own value"]) expect(lab).toContain(t);
    for (const t of ["(Gold shows the custom shocks)", "Trying other values comes with Gold.", "Included with Gold", "With Gold you can try your own value"]) expect(lab).not.toContain(t);
  });
});
