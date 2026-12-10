// @vitest-environment jsdom
// Task #631 R2: Compare says how many companies there are to choose from with the screener's own count (one per company), the number the
// Company report and the Stock screener show, not the universe's row count, which has a few extra rows for one company (5,864 against 5,859).
import { cleanup, render } from "@testing-library/react";
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { afterEach, describe, expect, it } from "vitest";
import type { Row } from "../lib/screener";
import { CompareBar } from "./CompareBar";

afterEach(cleanup);
const rows = ["AAA", "BBB", "BBB-BE", "CCC"].map((s) => ({ symbol: s, name: s, sector: "Banks", metrics: {} })) as unknown as Row[];
const bar = (listed?: number) => render(<CompareBar rows={rows} listed={listed} ids={[]} max={2} onChange={() => {}} onLimit={() => {}} />);

describe("Compare's company count (task #631 R2)", () => {
  it("shows the screener's count of companies when it is known", () => {
    const { container } = bar(3);
    expect(container.querySelector(".cb-count")?.textContent).toContain("3 companies to choose from");
  });
  it("falls back to the rows it has when the count is not sent", () => {
    const { container } = bar();
    expect(container.querySelector(".cb-count")?.textContent).toContain("4 companies to choose from");
  });
  it("the Compare page hands the bar the universe's listed count", () => {
    const src = readFileSync(join(__dirname, "../pages/Compare.tsx"), "utf8");
    expect(src).toMatch(/<CompareBar rows=\{rows\} listed=\{data\?\.listed\}/);
  });
});
