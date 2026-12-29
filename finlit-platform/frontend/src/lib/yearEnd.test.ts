// #899 (22 Dec 2026, the coordinator's decision): a year is named by the calendar year it ends in (Sep 2026 = FY26), and the period end is shown
// beside every year that does not end in March ("FY26, year to Sep 2026"), so a reader comparing with March-year peers sees it.
import { describe, expect, it } from "vitest";
import { yearEndOf, yearEndNote, yearEnds } from "./yearEnd";

describe("year ends", () => {
  it("names the month and year a non-March year ends in, and nothing for March", () => {
    expect(yearEndOf("2026-09-30")).toBe("Sep 2026");
    expect(yearEndOf("2025-12-31")).toBe("Dec 2025");
    expect(yearEndOf("2026-06-30")).toBe("Jun 2026");
    expect(yearEndOf("2026-03-31")).toBeNull();
    expect(yearEndOf(null)).toBeNull();
    expect(yearEndOf(undefined)).toBeNull();
    expect(yearEndOf("not a date")).toBeNull();
  });
  it("gives one entry per column only when some year does not end in March", () => {
    expect(yearEnds(["2024-09-30", "2025-09-30", "2026-09-30"])).toEqual(["year to Sep 2024", "year to Sep 2025", "year to Sep 2026"]);
    expect(yearEnds(["2025-09-30", "2026-03-31"])).toEqual(["year to Sep 2025", "year to Mar 2026"]);   // a moved year end: both named
    expect(yearEnds(["2025-03-31", "2026-03-31"])).toBeNull();
    expect(yearEnds([null, "2026-03-31"])).toBeNull();
    expect(yearEnds(undefined)).toBeNull();
  });
  it("says in one line how a non-March company's years are named", () => {
    expect(yearEndNote(["FY24", "FY25"], ["2024-12-31", "2025-12-31"])).toBe("This company's financial year ends in December, not March: each year is named by the year it ends in (FY25 is the year to Dec 2025).");
    expect(yearEndNote(["FY25", "FY26"], ["2025-03-31", "2026-03-31"])).toBeNull();
    expect(yearEndNote([], [])).toBeNull();
  });
});
