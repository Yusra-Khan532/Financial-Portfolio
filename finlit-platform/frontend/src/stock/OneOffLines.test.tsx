// @vitest-environment jsdom
import { afterEach, describe, expect, it } from "vitest";
import { cleanup, render } from "@testing-library/react";
import type { Ratios } from "../lib/api";
import { OneOffLines } from "./Sections3";

afterEach(cleanup);

const IDEA_LINE = "One-off items are inside this figure: a gain of ₹59,718 crore in the four quarters to Sep 2026. Without it, profit before tax would have been a loss of ₹22,740 crore.";
const entry = (k: string, label: string, value: number) => ({ [k]: { value, period: "TTM", label, unit: null, better: null, group: null } });
const ratios = (oneOff: Ratios["oneOff"], latest = { ...entry("pe", "P/E", 3.15), ...entry("roce", "ROCE", 38.47) }) => ({ latest, oneOff } as unknown as Ratios);

describe("OneOffLines (#2754 PR 2)", () => {
  it("shows the backend's line under the P/E, word for word, and nothing for an unproven ROCE", () => {
    const { container } = render(<OneOffLines r={ratios({ pe: { kind: "gain", level: "most", exceptionalCr: 59718, period: "the four quarters to Sep 2026", pbtWithoutCr: -22740, line: IDEA_LINE }, roce: { kind: "gain", level: "unproven" } })} />);
    const items = [...container.querySelectorAll(".oneoff-lines li")].map((li) => li.textContent);
    expect(items).toEqual([`P/E ${IDEA_LINE}`]);
  });
  it("shows both lines when both ratios carry one", () => {
    const roce = "One-off items are inside this figure: a charge of ₹9.7 crore in FY26. Without it, profit before tax would have been ₹43.36 crore.";
    const { container } = render(<OneOffLines r={ratios({ pe: { level: "some", kind: "gain", line: IDEA_LINE }, roce: { level: "some", kind: "charge", line: roce } })} />);
    expect(container.querySelectorAll(".oneoff-lines li")).toHaveLength(2);
    expect(container.textContent).toContain(`ROCE ${roce}`);
  });
  it("shows nothing for unknown, for null, for a report built before the field, or for a ratio not shown", () => {
    expect(render(<OneOffLines r={ratios({ pe: { level: "unknown" }, roce: null })} />).container.innerHTML).toBe("");
    expect(render(<OneOffLines r={ratios(undefined)} />).container.innerHTML).toBe("");
    expect(render(<OneOffLines r={ratios({ pe: { level: "most", kind: "gain", line: IDEA_LINE } }, entry("roce", "ROCE", 12))} />).container.innerHTML).toBe("");
  });
  it("joins the left-out line to the P/E's, and shows it alone when nothing is inside", () => {
    const left = "Profit from a business it has sold or closed (₹50.54 crore in the four quarters to Sep 2026) is left out of this figure.";
    const out = render(<OneOffLines r={ratios({ pe: null, roce: null, peLeftOut: { kind: "profit", amountCr: 50.54, period: "the four quarters to Sep 2026", line: left } })} />);
    expect([...out.container.querySelectorAll(".oneoff-lines li")].map((li) => li.textContent)).toEqual([`P/E ${left}`]);
    cleanup();
    const both = render(<OneOffLines r={ratios({ pe: { level: "some", kind: "gain", line: IDEA_LINE }, peLeftOut: { kind: "profit", amountCr: 50.54, period: "x", line: left } })} />);
    expect(both.container.querySelector(".oneoff-lines li")!.textContent).toBe(`P/E ${IDEA_LINE} ${left}`);
  });
});
