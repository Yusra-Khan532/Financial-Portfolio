// @vitest-environment jsdom
// Task #542 (M62, copy line 141): fund pages said "Data date: 6 Dec 2026" on 5 Dec beside a NAV of 3 Dec. The data date is the date of the NAV in use.
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { cleanup, render } from "@testing-library/react";
import { afterEach, describe, expect, it } from "vitest";
import { Foot } from "./Bits";

afterEach(cleanup);
const facts = { dataDate: "2026-12-06", updatedAt: "2026-12-04T22:08:00+00:00", source: "AMFI", disclaimer: "x" };

describe("the fund pages' data date", () => {
  it("is the fund's own NAV date on its page, named as the NAV in use", () => {
    const t = render(<Foot facts={facts} nav="2026-12-03" />).container.textContent!;
    expect(t).toContain("Data date: 3 Dec 2026 (the NAV in use).");
    expect(t).not.toContain("6 Dec 2026");
  });
  it("is the server's date of the NAV in use on the lists", () => {
    expect(render(<Foot facts={{ ...facts, dataDate: "2026-12-04" }} />).container.textContent).toContain("Data date: 4 Dec 2026 (the NAV in use).");
  });
  it("both fund pages pass the NAV they show", () => {
    // task #546: the scheme page is the report; its facts and sources name the NAV in use (mf/report/fundReport546.test.tsx renders it)
    const report = readFileSync(join(process.cwd(), "src/mf/report/sectionsB.tsx"), "utf8");
    expect(report).toContain('<Row k="Data date" v={(d.navDate || d.dataDate) ? `${dateIN((d.navDate || d.dataDate)!)} (the NAV in use)` : null} />');
    expect(report).not.toContain("dateIN(d.dataDate)");
    expect(readFileSync(join(process.cwd(), "src/pages/FundSimilar.tsx"), "utf8")).toContain("<Foot facts={d} nav={d?.navDate} fold />")   // tasks #593 / #627: the drop-down form;
  });
});
