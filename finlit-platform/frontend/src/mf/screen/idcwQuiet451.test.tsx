// @vitest-environment jsdom
// Task #451 (team, 28 Nov 2026: "when clicking on the check box we can see this UI issue correct it. the 3rd image shows what we have to remove from the
// content"): on the Mutual Fund Screener an IDCW row's stand-in figures (the same plan's Growth option's returns and score) no longer carry the words
// "Growth option's returns (before payouts)" / "Growth option's score" under them. Task #476: no dotted underline. Founder, 3 Dec 2026 ("why there is two ways
// of fonts of the numbers ... Put in a uniform way"): no italics either; the figure is upright like every other, with a small "G" after it (as on the Mutual
// funds list); the words stay in the hover text and for screen readers, and the note under the table says what the G means.
import { cleanup, render } from "@testing-library/react";
import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { MemoryRouter } from "react-router";
import { afterEach, describe, expect, it } from "vitest";
import { GROWTH_RETURNS_LABEL, GROWTH_SCORE_LABEL } from "../../lib/mf";
import { parseQuery, type ScreenRow } from "../../lib/mfScreen";
import type { ScoreItem } from "../../lib/mfScore";
import { ScoreCell } from "../ScoreCell";
import { IDCW_NOTE, ResultTable } from "./Results";

afterEach(cleanup);
globalThis.ResizeObserver ??= class { observe() {} unobserve() {} disconnect() {} } as unknown as typeof ResizeObserver;
const G = { code: 122639, name: "Parag Parikh Flexi Cap Fund", r1y: 1.0, r3y: 12.5, r5y: 11.7, retDate: "2026-11-26", label: GROWTH_RETURNS_LABEL };
const row = { code: 153964, name: "Parag Parikh Flexi Cap Fund", amc: "PPFAS Mutual Fund", plan: "Regular", option: "Monthly IDCW Payout", optionClass: "IDCW",
  category: "Equity Scheme - Flexi Cap Fund", active: true, nav: 87.8034, navDate: "2026-11-26", r1y: null, r3y: null, r5y: null, ter: 1.29, aum: 147064,
  growthReturns: G, noReturns: null } as unknown as ScreenRow;
const inherited: ScoreItem = { code: 153964, symbol: null, plan: "Regular", group: "EQ-BROAD", final: 63.7, label: "Average", status: "RATED", reason: null, pillars: null,
  rank: null, rankOf: null, flags: [], confidence: 0.9, inherited: { code: 122639, name: "Parag Parikh Flexi Cap Fund", label: GROWTH_SCORE_LABEL, why: "This option pays out." } } as ScoreItem;

function table() {
  return render(<MemoryRouter><ResultTable rows={[row]} q={parseQuery(new URLSearchParams())} onSort={() => {}} loading={false}
    score={{ gold: true, items: new Map([[153964, inherited]]), loading: false }} pick={{ picked: [], onPick: () => {} }} /></MemoryRouter>);
}

describe("task #451: no Growth-option words under an IDCW row's figures on the screener", () => {
  it("the returns show the figure and a small G only, with the words in the hover text and for screen readers", () => {
    const { container } = table();
    const figs = container.querySelectorAll(".mfs-grf451");
    expect(figs.length).toBe(3);
    for (const f of figs) {
      expect(f.querySelector("small"), f.innerHTML).toBeNull();
      expect(f.getAttribute("title")).toContain(GROWTH_RETURNS_LABEL);
      expect(f.querySelector(".sr-only")!.textContent).toContain(GROWTH_RETURNS_LABEL);
      const mark = f.querySelector(".mf-gfig .mf-gmark")!;
      expect(mark.textContent).toBe("G");
      expect(mark.getAttribute("aria-hidden")).toBe("true");   // screen readers hear the words instead
    }
    expect(container.querySelector(".mf-gr")).toBeNull();
  });
  it("the score keeps its word but loses the Growth-option line; it is marked and named in the hover text", () => {
    const { container } = table();
    const cell = container.querySelector(".mfs-cell")!;
    expect(cell.querySelector(".mfs-inh")).toBeNull();
    expect(cell.querySelector(".mfs-pv-inh")).toBeTruthy();
    expect(cell.querySelector(".mfs-pv-inh .mf-gmark")!.textContent).toBe("G");
    expect(cell.getAttribute("title")).toContain(GROWTH_SCORE_LABEL);
    expect(cell.querySelector(".sr-only")!.textContent).toContain(GROWTH_SCORE_LABEL);
    expect(cell.textContent).toContain("Average");
  });
  it("the note under the table says what the G means", () => {
    const { getByTestId } = table();
    expect(getByTestId("plan-note").textContent).toContain(IDCW_NOTE);
    // the note must be true on a phone and with a keyboard: the figures have no tap or focus tip, so it does not ask for one
    expect(IDCW_NOTE).not.toMatch(/hover|tap|click/i);
  });
  it("other pages keep the visible label (the change is the screener's only)", () => {
    const { container } = render(<ScoreCell item={inherited} locked={false} why="" />);
    expect(container.querySelector(".mfs-inh")!.textContent).toBe(GROWTH_SCORE_LABEL);
    expect(container.querySelector(".mfs-pv-inh")).toBeNull();
    expect(container.querySelector(".mf-gmark")).toBeNull();
  });
  it("the style is scoped to the screener table", () => {
    const css = readFileSync(resolve(process.cwd(), "src/styles/task451.css"), "utf8");
    for (const rule of css.split("}").filter((r) => r.includes("{"))) expect(rule.trim().replace(/\/\*[\s\S]*?\*\//g, "").trim()).toMatch(/^\.mfs-table /);
  });
});

describe("#476 no lines under the figures of the Mutual Fund Screener", () => {
  const css = readFileSync(resolve(process.cwd(), "src/styles/task451.css"), "utf8").replace(/\/\*[\s\S]*?\*\//g, "");
  it("an IDCW row's Growth-option return and score have no underline (the screenshot's dotted lines under 6.3%)", () => {
    expect(css).not.toMatch(/text-decoration|underline/);
  });
  it("founder, 3 Dec 2026: one upright font for every figure, no italics; the small G is the only mark", () => {
    expect(css).not.toMatch(/italic/);
    expect(css).toMatch(/\.mfs-table td \.mfs-grf451 \{[^}]*font-style: normal;/);
    expect(css).toMatch(/\.mfs-table td \.mfs-pv\.mfs-pv-inh \{ font-style: normal; \}/);
    // the same G as the Mutual funds list: size, weight and colour
    const list = readFileSync(resolve(process.cwd(), "src/styles/mf341.css"), "utf8");
    // the declarations of one rule, found by its selector text (no pattern built from the selector)
    const decl = (src: string, sel: string) => { const at = src.indexOf(sel + " {"); expect(at, sel).toBeGreaterThanOrEqual(0); return src.slice(at, src.indexOf("}", at)); };
    for (const p of ["font-size: var(--fs-12)", "font-weight: 600", "color: var(--muted)"]) {
      expect(decl(list, ".mf-list .mf-table td .mf-gmark")).toContain(p);
      expect(decl(css, ".mfs-table td .mf-gmark")).toContain(p);
    }
  });
  it("the note under the table no longer speaks of an underline", () => {
    expect(IDCW_NOTE).toBe("On an IDCW (payout) row, a return or score marked G is the same plan's Growth option's, before payouts.");
    expect(IDCW_NOTE).not.toMatch(/italic/i);
    expect(IDCW_NOTE).not.toMatch(/underline|dotted|line/i);
  });
});
