// Task #542 (batch "copy", items 13, 58, 63a, 68, 69 and lines 145-148, 150): one house style for dates and times, read from one helper
// (lib/format.ts): "5 Dec 2026", "Oct 2026", "3:59 pm IST"; the weekday only in day headings; ISO dates in company descriptions written out;
// and a value that shows as zero carries no sign.
import { describe, expect, it } from "vitest";
import { dateFormat, datesInText, fmtDate, fmtDateTime, fmtMonth, fmtTime, houseDate, shownSign, signed } from "./format";
import { fySpan } from "./flowsMath";

describe("task #542: the house date and time style", () => {
  it("days: no leading zero, a full year, Sep not Sept", () => {
    expect(fmtDate("2026-12-04")).toBe("4 Dec 2026");
    expect(fmtDate("2026-09-14")).toBe("14 Sep 2026");
    expect(fmtDate("2026-12-04", { year: false })).toBe("4 Dec");
    expect(dateFormat({ day: "2-digit", month: "short", year: "2-digit" }).format(new Date(2026, 8, 25))).toBe("25 Sep 2026");   // asked for 2-digit, gets the house style
  });
  it("the weekday, for day headings: 'Fri, 4 Dec 2026' (no comma before the year)", () => {
    expect(fmtDate("2026-12-04", { weekday: true })).toBe("Fri, 4 Dec 2026");
  });
  it("months: 'Oct 2026' from '2026-10' or a day", () => {
    expect(fmtMonth("2026-10")).toBe("Oct 2026");
    expect(fmtMonth("2026-09-30")).toBe("Sep 2026");
  });
  it("times: 12-hour, no leading zero, lower-case am / pm, India's time with IST", () => {
    expect(fmtTime("2026-12-04T10:29:00Z")).toBe("3:59 pm IST");
    expect(fmtTime("2026-12-04T03:35:00Z")).toBe("9:05 am IST");
    expect(fmtDateTime("2026-12-04T10:29:00Z")).toBe("4 Dec 2026, 3:59 pm IST");
    expect(fmtDateTime("2026-12-04T10:29:00Z", { year: false })).toBe("4 Dec, 3:59 pm IST");
    expect(dateFormat({ hour: "2-digit", minute: "2-digit", hour12: false }).format(new Date("2026-12-04T10:29:00Z"))).toBe("3:59 pm");
  });
  it("houseDate tidies text another formatter wrote", () => {
    expect(houseDate("Fri, 4 Dec, 2026")).toBe("Fri, 4 Dec 2026");
    expect(houseDate("As of 04 Dec 2026")).toBe("As of 4 Dec 2026");   // no leading zero: the company card's stored "As of" text (seen live on /stocks/RELIANCE)
    expect(houseDate("Q3 FY26 · 10 Dec 2026 · 2004 Dec")).toBe("Q3 FY26 · 10 Dec 2026 · 2004 Dec");   // only a day's leading zero goes
    expect(houseDate("14 Sept 2026, 03:59 PM")).toBe("14 Sep 2026, 03:59 pm");
  });
  it("missing or broken values never throw", () => {
    expect(fmtDate(null)).toBe("");
    expect(fmtDate("not a date")).toBe("not a date");
    expect(fmtTime("nope")).toBe("");
    expect(fmtDateTime(undefined)).toBe("");
  });
  it("item 58: ISO dates in a description are written out; numbers, ranges and impossible days are left alone", () => {
    expect(datesInText("Listed on 2001-07-23 after its IPO.")).toBe("Listed on 23 Jul 2001 after its IPO.");
    expect(datesInText("FY 2025-26, code 2026-13-01, ref A2026-01-05, 2026-02-30")).toBe("FY 2025-26, code 2026-13-01, ref A2026-01-05, 2026-02-30");
  });
});

describe("task #542 item 63a: the FII & DII line names when our data starts", () => {
  const fy = { label: "This financial year", from: "2026-06-01", to: "2026-12-04" };
  it("data starting after 1 April: 'Since 1 Jun 2026, when our data starts'", () => {
    expect(fySpan(fy, "2026-06-01")).toBe("Since 1 Jun 2026, when our data starts");
  });
  it("data covering the whole year: 'For this financial year'", () => {
    expect(fySpan({ ...fy, from: "2026-04-01" }, "2025-01-01")).toBe("For this financial year");
  });
});

describe("task #542 line 150: a value that shows as zero has no sign", () => {
  it("shownSign follows the rounded value", () => {
    expect(shownSign(0.04, 1)).toBe(0);
    expect(shownSign(-0.04, 1)).toBe(0);
    expect(shownSign(0.05, 1)).toBe(1);
    expect(shownSign(-0.2, 1)).toBe(-1);
  });
  it("signed: '0.0%', never '+0.0%' or '−0.0%'", () => {
    expect(signed(0.001, 1)).toBe("0.0%");
    expect(signed(-0.001, 2)).toBe("0.00%");
    expect(signed(1.234, 1)).toBe("▲ +1.2%");
  });
});

describe("task #542 item 146: the company card's ratio dates go through houseDate", () => {
  it("Sections3 prints a ratio's stored period in the house style", async () => {
    const { readFileSync } = await import("node:fs"); const { join } = await import("node:path");
    expect(readFileSync(join(__dirname, "..", "stock", "Sections3.tsx"), "utf8")).toContain('<div className="mtr-as">{perWord(houseDate(e.period))}');
  });
});
