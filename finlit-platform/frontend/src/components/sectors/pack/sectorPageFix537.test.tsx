// @vitest-environment jsdom
// Task #537 (dev pack 47 v4.4), review of the sector page: L3 (the facts line's industry count adds up: an industry too small for a reading is named under
// the list), the one-sub-industry line says "sub-industry" in the Sectors view, and K7/K1 at 1024 (tickers uncut, column titles wrap inside the card).
import { cleanup, render } from "@testing-library/react";
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { MemoryRouter } from "react-router";
import { afterEach, describe, expect, it } from "vitest";
import { FewInds, IndList, OneSub, fewIn, type SubReading } from "./FullParts";
import { toSectors } from "../../../lib/groupWords";

afterEach(cleanup);

const board = {
  too_few_stocks: [
    { name: "Financial Technology (Fintech)", kind: "industry", stocks_counted: 6 },
    { name: "Diversified", kind: "sector", stocks_counted: 3 },
    { name: "Shipping", kind: "industry", stocks_counted: 2 },
  ],
};

describe("L3: an industry of the sector too small for a reading is named, so the count adds up", () => {
  it("fewIn keeps only this sector's industries (any case, any spacing), never a sector", () => {
    expect(fewIn(board, ["Banks", " financial technology (fintech) ", "Finance"])).toEqual([{ name: "Financial Technology (Fintech)", stocks: 6 }]);
    expect(fewIn(board, ["Diversified"])).toEqual([]);
    expect(fewIn(board, null)).toEqual([]);
    expect(fewIn(null, ["Shipping"])).toEqual([]);
  });
  it("names an industry too small for a reading under the list", () => {
    const { container } = render(<FewInds few={[{ name: "Financial Technology (Fintech)", stocks: 6 }]} />);
    const p = container.querySelector("p.spx-indl-few")!;
    expect(p.textContent).toBe("Not read on its own: Financial Technology (Fintech), 6 counted stocks. Too few for a reading.");
    expect(p.querySelector("b")!.textContent).toBe("Financial Technology (Fintech)");
  });
  it("names several, with one stock said in the singular, and nothing when there are none", () => {
    const { container, rerender } = render(<FewInds few={[{ name: "A", stocks: 1 }, { name: "B", stocks: 4 }]} />);
    expect(container.textContent).toBe("2 more, not read on their own: A, 1 counted stock; B, 4 counted stocks. Too few for a reading.");
    rerender(<FewInds few={[]} />);
    expect(container.textContent).toBe("");
  });
  it("sits inside the industries list, after its cards", () => {
    const items = ["Banks", "Finance"].map((n, i) => ({ slug: n.toLowerCase(), name: n, stocks: 10 + i, chip: null }));
    const { container } = render(<MemoryRouter><IndList sector="Financial Services" items={items} to={(s) => `/x/${s}`} few={[{ name: "Financial Technology (Fintech)", stocks: 6 }]} /></MemoryRouter>);
    const list = container.querySelector(".spx-indl")!;
    expect(list.lastElementChild!.matches("p.spx-indl-few")).toBe(true);
    expect(list.querySelectorAll("li")).toHaveLength(2);
  });
});

describe("the one-sub-industry line says sub-industry in both views", () => {
  const one = { name: "Cement & Cement Products", stocks: [{ symbol: "A" }, { symbol: "B" }, { symbol: "C" }], median: 1, top: 0 };
  const sr = { one, small: [one], none: [{ symbol: "D" }] } as unknown as SubReading;
  it("Industries view: the industry's reading is this sub-industry's reading", () => {
    const { container } = render(<OneSub sr={sr} total={4} />);
    expect(container.textContent).toContain("3 of 4 counted stocks: the industry's reading is this sub-industry's reading");
    expect(container.textContent).not.toMatch(/sub-sector/);
    expect(container.textContent).toContain("1 not classified yet");
  });
  it("Sectors view: only the group word changes, never sub-industry", () => {
    expect(toSectors("the industry's reading")).toBe("the sector's reading");
    const src = readFileSync(join(__dirname, "FullParts.tsx"), "utf8");
    expect(src).toContain(`{tw("the industry's reading")} is this sub-industry's reading`);
  });
});

describe("K7/K1 below 1180 px: tickers uncut, column titles wrap inside the card", () => {
  const css = readFileSync(join(__dirname, "../../../styles/sectors-premium.css"), "utf8");
  const block = css.slice(css.indexOf("@media (max-width: 1180px)", css.indexOf("Task #537 (K7, K1)")));
  it("Best and Weakest stack the ticker over its return, with no ellipsis", () => {
    expect(block).toMatch(/table\.spx-sb-t td\.spx-sb-bw \.spx-mvr \{ grid-template-columns: auto;/);
    expect(block).toMatch(/\.spx-mvr b \{ overflow: visible; text-overflow: clip; \}/);
  });
  it("the header cells and their sort buttons wrap", () => {
    expect(block).toMatch(/table\.spx-sb-t > thead > tr > th, html \.wrap\.sx\.sp\.sx-new table\.spx-sb-t > thead > tr > th :is\(button, span\) \{ white-space: normal !important; \}/);
  });
});
