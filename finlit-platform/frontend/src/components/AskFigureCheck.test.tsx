// @vitest-environment jsdom
// Task #762 (FinLit AI plan, step B4): the line under an answer saying how many of its figures were found in the data FinLit read, opening to each
// figure with where it was found or that it was not found there. The done event's value is checked before it is shown.
import { cleanup, fireEvent, render } from "@testing-library/react";
import { MemoryRouter } from "react-router";
import { afterEach, describe, expect, it, vi } from "vitest";
import { AskFigureCheck, safeFigureCheck } from "./AskFigureCheck";

afterEach(cleanup);

const GOOD = {
  figures: 3, found: 2, line: "2 of 3 figures found in the data FinLit read for this answer",
  items: [
    { text: "41.2%", found: true, source: { label: "TCS ratios", to: "/stocks/TCS?tab=ratios" } },
    { text: "₹2,40,893 Cr", found: true, source: { label: "TCS financials" } },
    { text: "37.5%", found: false },
  ],
};

describe("safeFigureCheck", () => {
  it("keeps a well formed check", () => {
    expect(safeFigureCheck(GOOD)).toEqual(GOOD);
  });
  it("drops what is not a check", () => {
    for (const bad of [undefined, null, 3, "x", {}, { ...GOOD, figures: 0 }, { ...GOOD, found: 4 }, { ...GOOD, found: -1 }, { ...GOOD, figures: 2.5 },
      { ...GOOD, line: "" }, { ...GOOD, line: 7 }]) {
      expect(safeFigureCheck(bad)).toBeUndefined();
    }
  });
  it("keeps only plain site paths, at most 40 figures, and no source on a figure not found", () => {
    const got = safeFigureCheck({
      ...GOOD,
      items: [
        { text: "1.0%", found: true, source: { label: "A", to: "https://evil.example/x" } },
        { text: "2.0%", found: true, source: { label: "B", to: "javascript:alert(1)" } },
        { text: "3.0%", found: false, source: { label: "C", to: "/stocks/C" } },
        { text: "", found: true }, { text: "x".repeat(41), found: true }, null, "bad",
        ...Array.from({ length: 50 }, (_, i) => ({ text: `${i}.5%`, found: false })),
      ],
    })!;
    expect(got.items[0]).toEqual({ text: "1.0%", found: true, source: { label: "A" } });
    expect(got.items[1]).toEqual({ text: "2.0%", found: true, source: { label: "B" } });
    expect(got.items[2]).toEqual({ text: "3.0%", found: false });
    expect(got.items.length).toBeLessThanOrEqual(40);
  });
});

describe("AskFigureCheck", () => {
  it("shows the line, and each figure with its page or why it was not found", () => {
    const onLeave = vi.fn();
    const { container, getByText } = render(<MemoryRouter><AskFigureCheck check={GOOD} onLeave={onLeave} /></MemoryRouter>);
    const det = container.querySelector("details.afc")!;
    expect(det.className).not.toContain("afc-all");
    expect(det.querySelector("summary")!.textContent).toContain("2 of 3 figures found in the data FinLit read for this answer");
    const items = container.querySelectorAll(".afc-list li");
    expect(items.length).toBe(3);
    const link = getByText("TCS ratios").closest("a")!;
    expect(link.getAttribute("href")).toBe("/stocks/TCS?tab=ratios");
    fireEvent.click(link);
    expect(onLeave).toHaveBeenCalled();
    expect(items[1].textContent).toContain("found in TCS financials");
    expect(items[1].querySelector("a")).toBeNull();
    expect(items[2].className).toBe("afc-no");
    expect(items[2].textContent).toContain("not found in what FinLit read");
    expect(container.textContent).not.toMatch(/wrong|incorrect|false/i);
  });
  it("marks an answer whose figures were all found", () => {
    const { container } = render(<MemoryRouter><AskFigureCheck check={{ figures: 1, found: 1, line: "All 1 figure found in the data FinLit read for this answer",
      items: [{ text: "85.4", found: true, source: { label: "Reliance Prism" } }] }} /></MemoryRouter>);
    expect(container.querySelector("details.afc-all")).not.toBeNull();
  });
});
