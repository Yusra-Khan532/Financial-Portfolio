import { describe, expect, it } from "vitest";
import { closeDayOf, screenerDateLine } from "./proscreen";

// Task #542, item 18 (M18): the screener family's ONE date line, from the data, in India time (UTC + 5:30):
// "Prism scores 5 Dec 2026 · prices of the 4 Dec close". It replaced the Stock screener's own "Prices: … · scores: …" line (task #64 S-9), which named
// when rows were written ("Prices: 6 Dec, 02:32 IST" for the 4 Dec close, live on 6 Dec), not the close the prices are of.
describe("screenerDateLine", () => {
  const now = new Date("2026-12-05T06:00:00Z");      // 5 Dec, 11:30 am IST
  it("the pack's own example: Prism scores of 5 Dec, prices traded at the 4 Dec close", () => {
    expect(screenerDateLine("2026-12-05", "2026-12-04T10:31:38+00:00", now)).toBe("Prism scores 5 Dec 2026 · prices of the 4 Dec close");
  });
  it("a price traded during today's session shows its time, as 3:59 pm IST", () => {
    expect(screenerDateLine("2026-12-05", "2026-12-05T05:45:00Z", now)).toBe("Prism scores 5 Dec 2026 · prices of 5 Dec, 11:15 am IST");
    expect(screenerDateLine(null, "2026-12-05T06:00:00Z", new Date("2026-12-05T09:00:00Z"))).toBe("Prices of 5 Dec, 11:30 am IST");
    expect(screenerDateLine(null, "2026-12-05T09:59:00Z", new Date("2026-12-05T10:05:00Z"))).toBe("Prices of 5 Dec, 3:29 pm IST");   // before the 3:30 pm close
    expect(screenerDateLine(null, "2026-12-05T10:00:00Z", new Date("2026-12-05T10:05:00Z"))).toBe("Prices of the 5 Dec close");     // at or after it
  });
  it("nothing known: no line (never a made-up date); one known: only that one", () => {
    expect(screenerDateLine(null, undefined, now)).toBeNull();
    expect(screenerDateLine("bad", "bad", now)).toBeNull();
    expect(screenerDateLine("2026-12-05", null, now)).toBe("Prism scores 5 Dec 2026");
  });
  it("the close day of a traded time, in India time", () => {
    expect(closeDayOf("2026-12-04T20:00:00Z")).toBe("5 Dec");       // 1:30 am IST on 5 Dec
    expect(closeDayOf(null)).toBeNull();
  });
});
