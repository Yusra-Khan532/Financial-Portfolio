// @vitest-environment jsdom
// Task #519 (team, 5 Dec 2026, screenshot of /funds/screener?plans=Direct with red boxes on "1.9%G", "12.8%G", "12.5%G"): "we need to remove these 'G'
// whereveer in this mutual fund screener". Every place the screener drew a G: the small G after an IDCW row's returns (1 year, 3 and 5 years a year), the G
// after an IDCW row's Mutual Fund Score (Gold), and the note under the table that explained the G. The figures stay (they are the same plan's Growth
// option's); the hover text, the screen-reader words and the note under the table say so in words.
import { cleanup, render } from "@testing-library/react";
import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { MemoryRouter } from "react-router";
import { afterEach, describe, expect, it } from "vitest";
import { GROWTH_RETURNS_LABEL, GROWTH_SCORE_LABEL } from "../../lib/mf";
import { parseQuery, type ScreenRow } from "../../lib/mfScreen";
import type { ScoreItem } from "../../lib/mfScore";
import { IDCW_NOTE, ResultTable } from "./Results";

afterEach(cleanup);
globalThis.ResizeObserver ??= class { observe() {} unobserve() {} disconnect() {} } as unknown as typeof ResizeObserver;
// the screenshot's second row: Parag Parikh Flexi Cap Fund, Direct, Monthly IDCW Payout, showing its Direct Growth option's 1.9% / 12.8% / 12.5%
const G = { code: 122639, name: "Parag Parikh Flexi Cap Fund", r1y: 1.9, r3y: 12.8, r5y: 12.5, retDate: "2026-12-02", label: GROWTH_RETURNS_LABEL };
const idcw = { code: 153963, name: "Parag Parikh Flexi Cap Fund", amc: "PPFAS Mutual Fund", plan: "Direct", option: "Monthly IDCW Payout", optionClass: "IDCW",
  category: "Equity Scheme - Flexi Cap Fund", active: true, nav: 96.5098, navDate: "2026-12-02", r1y: null, r3y: null, r5y: null, ter: 0.63, aum: 147064,
  growthReturns: G, noReturns: null } as unknown as ScreenRow;
const growth = { ...idcw, code: 122639, option: "Growth", optionClass: "Growth", r1y: 1.9, r3y: 12.8, r5y: 12.5, growthReturns: null } as unknown as ScreenRow;
const inherited: ScoreItem = { code: 153963, symbol: null, plan: "Direct", group: "EQ-BROAD", final: 59.1, label: "Average", status: "RATED", reason: null, pillars: null,
  rank: null, rankOf: null, flags: [], confidence: 0.9, inherited: { code: 122639, name: "Parag Parikh Flexi Cap Fund", label: GROWTH_SCORE_LABEL, why: "This option pays out." } } as ScoreItem;
const own: ScoreItem = { ...inherited, code: 122639, inherited: null } as ScoreItem;

function table(gold = true) {
  return render(<MemoryRouter><ResultTable rows={[growth, idcw]} q={parseQuery(new URLSearchParams("plans=Direct"))} onSort={() => {}} loading={false}
    score={{ gold, items: new Map([[153963, inherited], [122639, own]]), loading: false }} pick={{ picked: [], onPick: () => {} }} /></MemoryRouter>);
}
/** Every element whose own visible text is a lone "G" (screen-reader-only text left out). */
const loneGs = (root: Element) => [...root.querySelectorAll("*")].filter((e) => !e.closest(".sr-only") && [...e.childNodes].some((n) => n.nodeType === 3 && n.textContent!.trim() === "G"));
/** The visible text of a cell: screen-reader-only words left out, spaces dropped. */
const seen = (td: Element) => [...td.querySelectorAll("*"), td].length && (() => { const c = td.cloneNode(true) as Element; c.querySelectorAll(".sr-only").forEach((x) => x.remove()); return c.textContent!.replace(/\s/g, ""); })();

describe("task #519: no 'G' anywhere on the Mutual Fund Screener", () => {
  it("an IDCW row's returns show the plain figure, exactly like the Growth row's (the screenshot's 1.9%G, 12.8%G, 12.5%G)", () => {
    const { container } = table();
    const [gRow, iRow] = [...container.querySelectorAll("tbody tr")];
    const figs = (tr: Element) => [...tr.querySelectorAll("td.num")].slice(1, 4).map(seen);   // after the NAV column: 1 year, 3 yrs a year, 5 yrs a year
    expect(figs(iRow)).toEqual(["1.9%", "12.8%", "12.5%"]);
    expect(figs(gRow)).toEqual(["1.9%", "12.8%", "12.5%"]);
    expect(container.querySelector(".mf-gmark, sup")).toBeNull();
    expect(loneGs(container)).toEqual([]);
  });
  it("the words that the G stood for are still there: in the hover text and read out to screen readers", () => {
    const { container } = table();
    const f = container.querySelectorAll(".mfs-grf451");
    expect(f.length).toBe(3);
    for (const x of f) { expect(x.getAttribute("title")).toContain(GROWTH_RETURNS_LABEL); expect(x.querySelector(".sr-only")!.textContent).toContain(GROWTH_RETURNS_LABEL); }
  });
  it("Gold: the IDCW row's Mutual Fund Score shows 59 (59.1 as a whole number, task #542 item 54), not 59G, and still says in its hover text whose score it is", () => {
    const { container } = table(true);
    const cells = container.querySelectorAll(".mfs-cell");
    expect(cells.length).toBe(2);
    expect(cells[1].querySelector(".mfs-pv, .sbx-n")!.textContent).toBe("59");
    expect(cells[1].getAttribute("title")).toContain(GROWTH_SCORE_LABEL);
    expect(cells[1].querySelector(".sr-only")!.textContent).toContain(GROWTH_SCORE_LABEL);
  });
  it("below Gold the score is a lock, with no G either", () => {
    const { container } = table(false);
    expect(container.querySelector(".mfs-cell")).toBeNull();
    expect(loneGs(container)).toEqual([]);
  });
  it("the note under the table says it in words, with no G to explain", () => {
    const { getByTestId } = table();
    const note = getByTestId("plan-note").textContent!;
    expect(note).toContain(IDCW_NOTE);
    expect(note).not.toMatch(/\bG\b/);
    expect(IDCW_NOTE).toMatch(/IDCW \(payout\) row.*Growth option's, before payouts/);
  });
  it("no screener style or code is left for the G", () => {
    // task #519 reopened (team, 6 Dec 2026: "G is still present like it was present before"): the Mutual funds list (/funds, the page in the team's
    // screenshot) and Fund compare drew the same G (mf-gmark); none of the fund pages has one now
    for (const f of ["src/styles/task451.css", "src/mf/screen/Results.tsx", "src/mf/ScoreCell.tsx", "src/mf/FundTable.tsx", "src/mf/compare548/Matrix.tsx", "src/mf/compare548/Panel.tsx", "src/mf/compare548/Page.tsx", "src/lib/fundCompare548.ts", "src/pages/Funds.tsx",
      "src/styles/mf341.css", "src/styles/fundcompare548.css"]) {   // Fund compare is compare548 since task #548
      const src = readFileSync(resolve(process.cwd(), f), "utf8").replace(/\/\*[\s\S]*?\*\//g, "").replace(/\/\/.*$/gm, "");
      expect(src, f).not.toMatch(/mf-gmark|>G</);
    }
  });
});
