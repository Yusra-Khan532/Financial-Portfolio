// @vitest-environment jsdom
// Task #454 (team, 28 Nov 2026): "colour coding is missing. make proper colour coding" (red box: Volatility 3 yrs, Biggest fall, Rank 3 yrs).
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { afterEach, describe, expect, it, vi } from "vitest";
import { cleanup, render } from "@testing-library/react";
import { MemoryRouter } from "react-router";
import { COLOUR_KEY, ResultTable, fallTone, rankTone, volTone } from "./Results";
import { DEFAULTS, type ScreenRow } from "../../lib/mfScreen";
// task #660 part S: a heading now holds its i (an "i" button) and, for a phone, an aria-hidden short word; the heading's name is the rest
const headText = (th: Element) => { const c = th.cloneNode(true) as Element; c.querySelectorAll(".info, [aria-hidden=true]").forEach((x) => x.remove()); return c.textContent!; };

vi.stubGlobal("ResizeObserver", class { observe() {} unobserve() {} disconnect() {} });
afterEach(cleanup);

const row = (over: Partial<ScreenRow>, x: Record<string, unknown> = {}): ScreenRow => ({
  code: 1, name: "Alpha Flexi Cap Fund", amc: "Alpha Mutual Fund", category: "Equity Scheme - Flexi Cap Fund", plan: "Direct", option: "Growth",
  nav: 96.5, navDate: "2026-11-26", active: true, r1y: 0.016, r3y: -0.02, r5y: 0.126, ter: 0.6, aum: 100000, fall3y: -10.1,
  x: { risk: { vol3: 10.1, volRel: 0.8 }, rank: { "1y": null, "3y": { rank: 3, of: 33 }, "5y": null }, ...x }, ...over,
} as unknown as ScreenRow);

function cells(r: ScreenRow) {
  render(<MemoryRouter><ResultTable rows={[r]} q={DEFAULTS} onSort={() => {}} loading={false}
    score={{ gold: true, items: new Map(), loading: false }} pick={{ picked: [], onPick: () => {} }} /></MemoryRouter>);
  const heads = [...document.querySelectorAll(".mfs-table thead th")].map((th) => headText(th).replace(/[▲▼]/g, "").trim());
  const tds = [...document.querySelectorAll(".mfs-table tbody tr")[0].children];
  return (label: string) => tds[heads.indexOf(label)] as HTMLElement;
}

describe("task #454: the screener's colour rule", () => {
  it("volatility and rank are coloured against their category, with the reason as an extra title", () => {
    const at = cells(row({}));
    expect(at("Volatility 3 yrs").querySelector(".mfs-t-pos")!.getAttribute("title")).toMatch(/lower volatility than most funds of its category and plan \(0\.80x/);
    expect(at("Rank 3 yrs").querySelector(".mfs-t-pos")!.textContent).toBe("3 of 33");
  });
  it("biggest fall is coloured against its category's median fall (x_fall_rel), not painted red on every row", () => {
    const deep = cells(row({}, { risk: { vol3: 10.1, volRel: 0.8, fallRel: 1.4 } }));
    expect(deep("Biggest fall").textContent).toBe("−10.1%");
    expect(deep("Biggest fall").querySelector(".mfs-t-neg")!.getAttribute("title")).toMatch(/deeper biggest fall than most funds of its category and plan \(1\.40x/);
    cleanup();
    const shallow = cells(row({}, { risk: { vol3: 10.1, volRel: 0.8, fallRel: 0.5 } }));
    expect(shallow("Biggest fall").querySelector(".mfs-t-pos")).not.toBeNull();
    cleanup();
    const before = cells(row({}));   // the nightly job has not worked the figure out yet: plain, never red by default
    expect(before("Biggest fall").querySelector(".mfs-t-pos, .mfs-t-neg")).toBeNull();
    expect(before("Biggest fall").querySelector(".mfs-t-plain")!.getAttribute("title")).toMatch(/no category median to compare with/);
  });
  it("returns, expense and size stay plain: only the boxed columns carry a colour (review fix: returns were out of scope)", () => {
    const at = cells(row({}));
    for (const l of ["1 year", "3 yrs a year", "5 yrs a year"]) expect(at(l).querySelector("[class^='mfs-t-']")).toBeNull();
    expect(at("Expense").querySelector("[class^='mfs-t-']")).toBeNull();
    expect(at("Size").querySelector("[class^='mfs-t-']")).toBeNull();
  });
  it("a dash is never coloured", () => {
    const at = cells(row({ fall3y: null } as Partial<ScreenRow>, { risk: { vol3: null, volRel: null }, rank: { "1y": null, "3y": null, "5y": null } }));
    for (const l of ["Volatility 3 yrs", "Biggest fall", "Rank 3 yrs"]) {
      expect(at(l).querySelector(".mf-na")!.textContent).toBe("—");
      expect(at(l).querySelector("[class^='mfs-t-']")).toBeNull();
    }
  });
  it("the thresholds: volatility 0.9x / 1.1x of the category median, rank by thirds", () => {
    expect([volTone(0.89).t, volTone(0.9).t, volTone(1.1).t, volTone(1.11).t, volTone(null).t]).toEqual(["pos", "", "", "neg", ""]);
    expect([rankTone({ rank: 11, of: 33 }).t, rankTone({ rank: 12, of: 33 }).t, rankTone({ rank: 22, of: 33 }).t, rankTone({ rank: 23, of: 33 }).t]).toEqual(["pos", "", "", "neg"]);
    expect(rankTone({ rank: 1, of: 2 }).t).toBe("");
    expect([fallTone(0.89).t, fallTone(0.9).t, fallTone(1.1).t, fallTone(1.11).t, fallTone(null).t, fallTone(undefined).t]).toEqual(["pos", "", "", "neg", "", ""]);
  });
  it("the rule is printed under the table, outside the sideways-scrolling box, in describing words only", () => {
    cells(row({}));
    const key = document.querySelector("[data-testid=colour-key]")!;
    expect(key.textContent).toBe(COLOUR_KEY);
    expect(key.closest(".mfs-table")).toBeNull();
    expect(key.closest(".mfs-tw")).toBeNull();   // HScroll's foot: outside the sideways-scrolling box (.tw.mfs-tw), so it never scrolls away
    expect(COLOUR_KEY).toMatch(/not a rating or a recommendation/);
    expect(COLOUR_KEY).toMatch(/Volatility 3 yrs and Biggest fall green below 0\.9x and red above 1\.1x the category median/);
    expect(COLOUR_KEY).not.toMatch(/Biggest fall is plain/);
    expect(COLOUR_KEY).not.toMatch(/\b(buy|sell|hold|avoid|best|target)\b/i);
  });
  it("uses the site's gain and loss colours, scoped to the screener table", () => {
    const css = readFileSync(join(process.cwd(), "src/styles/task454.css"), "utf8");
    expect(css).toMatch(/\.mfs-table td\.num \.mfs-t-pos \{ color: var\(--gain\); \}/);
    expect(css).toMatch(/\.mfs-table td\.num \.mfs-t-neg \{ color: var\(--loss\); \}/);
  });
});
