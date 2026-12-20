// @vitest-environment jsdom
// Task #869 (the owner's run of 20 Dec 2026 read "RBI raised the repo rate by 0.5 points to . reprice first"): a What changed line keeps the
// words inside its marks. The figure (<b>6.00%</b>) and the analyst's term (<span class="kd-term">Repo-linked loans</span>) must reach the reader,
// on the doc page's What changed block and through the cleaner both pages use. The server's side is guarded in backend/tests/test_learn_869_faults.py.
import { cleanup, render } from "@testing-library/react";
import { MemoryRouter } from "react-router";
import { afterEach, describe, expect, it } from "vitest";
import { Changes } from "./LiveBlock";
import { cleanHtml } from "./learnApi";
import { plainText } from "./LearnDoc";

afterEach(cleanup);
const ROW = {
  doc_id: "A-I-financial-services--banks", doc: "Banks", to: "/learn/sectors/financial-services/banks", family: "A", date: "2026-12-04",
  html: 'RBI raised the repo rate by 0.5 points to <b>6.00%</b>. <span class="kd-term">Repo-linked loans</span> reprice first; deposits follow.',
  importance: 1, new: false,
};
const WHOLE = "RBI raised the repo rate by 0.5 points to 6.00%. Repo-linked loans reprice first; deposits follow.";

describe("a What changed line keeps its figure and its terms (task #869)", () => {
  it("on the doc page", () => {
    const { container } = render(<MemoryRouter><Changes data={{ rows: [ROW as never], new: 0, last_visit: null }} /></MemoryRouter>);
    const text = (container.textContent ?? "").replace(/\s+/g, " ");
    expect(text).toContain(WHOLE);
    expect(text).not.toMatch(/\bto \./);
  });
  it("through the cleaner and the plain-text reader", () => {
    expect(cleanHtml(ROW.html)).toContain("<b>6.00%</b>");
    expect(cleanHtml(ROW.html)).toContain('<span class="kd-term">Repo-linked loans</span>');
    expect(plainText(ROW.html)).toBe(WHOLE);
  });
});
