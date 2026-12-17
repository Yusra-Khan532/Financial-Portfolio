// @vitest-environment jsdom
// Task #694 (Chinmay, 13 Dec 2026, /funds): "here we can see background when scrolled fill that thing". Under the pinned header of the /funds list the
// "Returns" gold line and the header's bottom line were missing and the rows showed through those strips: the header cells move (HScroll pinCells)
// but premium.css collapses every table's borders, and collapsed lines are painted by the table where the cells were, not moved with them.
// Every table whose header cells are pinned now draws its lines per cell (separate borders, no spacing), so they move with the header.
import { cleanup, render } from "@testing-library/react";
import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { afterEach, describe, expect, it, vi } from "vitest";
import { HScroll } from "./HScroll";

afterEach(() => { cleanup(); vi.unstubAllGlobals(); });
const table = <table><thead><tr><th>Returns</th></tr><tr><th>1 year</th></tr></thead><tbody><tr><td>+9.37%</td></tr></tbody></table>;
const css = (f: string) => readFileSync(resolve(__dirname, "../styles", f), "utf8").replace(/\/\*[\s\S]*?\*\//g, "");

describe("task #694: a pinned header's lines move with its cells", () => {
  it("a table whose header cells are pinned is marked tw-pincells; one pinned as a whole or not pinned is not", () => {
    vi.stubGlobal("ResizeObserver", class { observe() {} unobserve() {} disconnect() {} });
    const pinned = render(<HScroll pinBelow="header.top" pinCells controls={false}>{table}</HScroll>);
    expect(pinned.container.querySelector(".tw")!.className).toMatch(/\btw-pin\b.*\btw-pincells\b/);
    cleanup();
    const whole = render(<HScroll pinBelow="header.top" controls={false}>{table}</HScroll>);
    expect(whole.container.querySelector(".tw")!.className).not.toMatch(/tw-pincells/);
    cleanup();
    const plain = render(<HScroll controls={false}>{table}</HScroll>);
    expect(plain.container.querySelector(".tw")!.className).not.toMatch(/tw-pin/);
  });
  it("such a table draws its lines per cell (separate borders, no spacing), over premium.css's collapsed borders", () => {
    expect(css("frozen.css")).toMatch(/\.tw-pincells > table \{ border-collapse: separate; border-spacing: 0; \}/);
    expect(css("premium.css")).toMatch(/(^|\n)table \{ border-collapse: collapse; \}/);   // the rule it overrides (more specific: a class and an element)
  });
  it("the /funds list's table is one of them (pinBelow and pinCells on its HScroll)", () => {
    const src = readFileSync(resolve(__dirname, "../mf/FundTable.tsx"), "utf8");
    expect(src).toMatch(/<HScroll label="schemes table" className="mf-tw" pinBelow="[^"]+" pinWatch="[^"]+" pinCells>/);
  });
});
