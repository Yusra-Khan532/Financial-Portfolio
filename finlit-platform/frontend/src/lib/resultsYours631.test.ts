// Task #631 RS2: Results said "Your companies: 0 of 0 reported" above "5 you hold · 2 you follow". That reading came while the member's dates were
// still being read (or could not be read), and when none of their companies had a date this quarter. Each case now says which it is.
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { describe, expect, it } from "vitest";
import { yoursTile } from "./resultsCalendar";

describe("the Your companies tile never reads 0 of 0 (task #631 RS2)", () => {
  it("says the dates are being read while they load", () => {
    expect(yoursTile(5, 2, 0, 0, 0, "loading")).toEqual({ value: "…", unit: "reading dates", sub: "5 you hold · 2 you follow · Reading their result dates…", tone: "plain" });
  });
  it("says the dates could not be read when the call fails", () => {
    expect(yoursTile(5, 2, 0, 0, 0, "error")).toEqual({ value: "–", unit: "dates not read", sub: "5 you hold · 2 you follow · Their result dates could not be read just now", tone: "plain" });
  });
  it("says none has a date this quarter when that is so", () => {
    expect(yoursTile(5, 2, 0, 0, 0)).toEqual({ value: "No dates", unit: "this quarter yet", sub: "5 you hold · 2 you follow · None has a results date announced for this quarter yet", tone: "plain" });
  });
  it("keeps the counts once dates are known, and the empty state when nothing is added", () => {
    expect(yoursTile(5, 2, 1, 4, 1).value).toBe("1 of 4");
    expect(yoursTile(5, 2, 4, 4, 0).value).toBe("All 4");
    expect(yoursTile(0, 0, 0, 0, 0, "loading").value).toBe("None");
    for (const st of ["ready", "loading", "error"] as const) expect(yoursTile(5, 2, 0, 0, 0, st).value).not.toBe("0 of 0");
  });
  it("the Results page hands the tile the state of the member's dates", () => {
    const src = readFileSync(join(__dirname, "../pages/Results.tsx"), "utf8");
    expect(src).toMatch(/const mineState = mineCal\.isError \? "error" as const : mineList\.length > 0 && !mineCal\.data \? "loading" as const : "ready" as const;/);
    expect(src).toContain("state: mineState");
    // task #710: the summary strip's "Your companies" cell reads the same rule
    const top = readFileSync(join(__dirname, "../components/results/v710/Top.tsx"), "utf8");
    expect(top).toContain("yoursTile(mine.held, mine.followed, mine.reported, mine.inQuarter, mine.dueWeek, mine.state)");
  });
});
