// @vitest-environment jsdom
// Task #538 (the team's question bank, 4 Dec 2026: a comparison "on the same measures, same period and same currency, ideally in a table"): an answer's
// small table ("| measure | A | B |" lines and the "|---|" line) is drawn as a compact table that scrolls on its own; nothing else changes.
import { cleanup, render, within } from "@testing-library/react";
import { afterEach, describe, expect, it } from "vitest";
import { AnswerText, tableOf } from "./AnswerText";

afterEach(cleanup);
const CMP = [
  "Both are large-cap IT companies; TCS earned the higher margin in FY26 (April 2025 to March 2026).",
  "| Measure (FY26) | TCS | Infosys |",
  "|---|---|---|",
  "| Revenue | ₹2,55,324 crore | ₹1,62,990 crore |",
  "| Operating margin | 24.3% | 21.1% |",
  "| **Net profit** | ₹48,553 crore | ₹26,713 crore |",
  "- Both figures are from the annual reports [annual reports, May 2026]",
].join("\n");

describe("task #538: a comparison drawn as a table", () => {
  it("finds the table: header, rows, and the lines before and after it", () => {
    const t = tableOf(CMP.split("\n"))!;
    expect(t.start).toBe(1);
    expect(t.end).toBe(6);
    expect(t.head).toEqual(["Measure (FY26)", "TCS", "Infosys"]);
    expect(t.rows).toHaveLength(3);
    expect(t.rows[1]).toEqual(["Operating margin", "24.3%", "21.1%"]);
  });

  it("pads a short row and cuts a long one to the header's width", () => {
    const t = tableOf(["| a | b | c |", "|---|---|---|", "| x | 1 |", "| y | 1 | 2 | 3 |"])!;
    expect(t.rows).toEqual([["x", "1", ""], ["y", "1", "2"]]);
  });

  it("is not a table without a header and at least one row, or with no pipes", () => {
    expect(tableOf(["| only a header |", "|---|"])).toBeNull();
    expect(tableOf(["TCS grew 6% in FY26.", "- Margin 24.3%"])).toBeNull();
    expect(tableOf(["|---|---|"])).toBeNull();
  });

  it("draws the table with column and row headings, in a region a keyboard can scroll, and keeps the lines around it", () => {
    const { container } = render(<AnswerText text={CMP} />);
    const region = container.querySelector(".aif-a-tw")!;
    expect(region.getAttribute("role")).toBe("region");
    expect(region.getAttribute("aria-label")).toBe("Comparison table");
    expect(region.getAttribute("tabindex")).toBe("0");
    const tbl = within(region as HTMLElement).getByRole("table");
    expect([...tbl.querySelectorAll("thead th")].map((th) => th.textContent)).toEqual(["Measure (FY26)", "TCS", "Infosys"]);
    expect([...tbl.querySelectorAll("tbody th[scope=row]")].map((th) => th.textContent)).toEqual(["Revenue", "Operating margin", "Net profit"]);
    expect(tbl.querySelectorAll("tbody td")).toHaveLength(6);
    expect(container.textContent).not.toContain("|---|");
    expect(container.textContent).not.toContain("**");
    expect(container.textContent).toContain("Both are large-cap IT companies");
    expect(container.textContent).toContain("Both figures are from the annual reports");
  });

  it("leaves an answer without a table as before", () => {
    const { container } = render(<AnswerText text={"TCS grew 6% in FY26.\n- Margin 24.3% [annual report, May 2026]"} />);
    expect(container.querySelector(".aif-a-tw")).toBeNull();
    expect(container.querySelector("table")).toBeNull();
  });
});
