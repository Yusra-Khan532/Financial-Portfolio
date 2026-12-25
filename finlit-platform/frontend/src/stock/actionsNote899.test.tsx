// @vitest-environment jsdom
// 22 Dec 2026 (for #899, docs/finlit-ai/FINEDGE-AFTER-26-DEC.md): from the day after FinEdge's end the dividends section says that splits and bonuses after
// it are not in the data, and names a price fall no recorded action explains. Before that, nothing is shown.
import { cleanup, render } from "@testing-library/react";
import { MemoryRouter } from "react-router";
import { afterEach, describe, expect, it } from "vitest";
import type { Events } from "../lib/api";
import { DividendsSection } from "./Sections2";

afterEach(cleanup);
const EV: Events = {
  meta: {} as Events["meta"], dividendYieldTtm: 0.5, actions: [], announcements: [],
  dividendsByFY: { periods: ["FY25", "FY26"], dps: [5.5, 6], dpsUnadjusted: [5.5, 6], basis: "Declared for each financial year" },
};
const NOTE = "Splits and bonuses after 22 Jan 2027 are not in this data (FinLit's corporate-actions source ended then): per-share history, dividends per share and yields are not adjusted for one after that date unless it is marked here.";

describe("the note on corporate actions after FinEdge's end", () => {
  it("is shown with any unexplained fall, as a note above the dividend views", () => {
    const { container } = render(<MemoryRouter><DividendsSection e={{ ...EV, actionsNote: NOTE, unadjustedFalls: [{ from: "2027-01-25", fromClose: 1010, day: "2027-01-27", close: 202, fall: 80 }] }} price={200} /></MemoryRouter>);
    const n = container.querySelector(".div-actions-note")!;
    expect(n.getAttribute("role")).toBe("note");
    expect(n.textContent).toBe(`${NOTE} The price fell 80.0% on 2027-01-27 and no split or bonus is on record for it.`);
    expect(n.compareDocumentPosition(container.querySelector(".ctabs")!) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();
  });
  it("is not shown before the end (no note sent)", () => {
    const { container } = render(<MemoryRouter><DividendsSection e={EV} price={1200} /></MemoryRouter>);
    expect(container.querySelector(".div-actions-note")).toBeNull();
  });
});
