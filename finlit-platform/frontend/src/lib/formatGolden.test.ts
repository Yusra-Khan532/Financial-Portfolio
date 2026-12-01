// Part 13R: the company report PDFs (backend/finlit/report_format.py) print numbers and dates exactly as this file's helpers do. Both languages read the
// same cases (backend/tests/fixtures/format_golden.json), so a change on either side shows up in both test suites.
import { describe, expect, it } from "vitest";
import golden from "../../../backend/tests/fixtures/format_golden.json";
import { cr, dateIN, fmtUnit, nf, num, pct, signed } from "./format";

describe("the PDF formats are the website's", () => {
  it("matches every golden case", () => {
    for (const [n, d, want] of golden.nf as [number, number, string][]) expect(nf(n, d)).toBe(want);
    for (const [n, d, want] of golden.num as [number | null, number, string][]) expect(num(n, d)).toBe(want);
    for (const [n, d, unit, want] of golden.signed as [number | null, number, string, string][]) expect(signed(n, d, unit)).toBe(want);
    for (const [n, want] of golden.cr as [number | null, string][]) expect(cr(n)).toBe(want);
    for (const [n, d, want] of golden.pct as [number | null, number, string][]) expect(pct(n, d)).toBe(want);
    for (const [v, unit, want] of golden.fmtUnit as [number | null, string | null, string][]) expect(fmtUnit(v, unit)).toBe(want);
    for (const [iso, want] of golden.dateIN as [string, string][]) expect(dateIN(iso)).toBe(want);
  });
});
