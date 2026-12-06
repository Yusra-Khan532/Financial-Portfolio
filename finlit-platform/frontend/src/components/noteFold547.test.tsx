// @vitest-environment jsdom
// Task #547 (team, 6 Dec 2026, /funds/screener with a red box on the two notes under the funds table): "hide the red box give it a drop down. Check
// throughout the website where ever you find such content give a drop down as per better user interface".
// The notes sit behind one shared "How to read this table" drop-down (components/NoteFold.tsx), closed on arrival like task #533's "Result at a glance":
// a title, one line saying what Show opens, Show / Hide with a chevron and aria-expanded. The same drop-down holds the category table's note on
// /funds/insights. The disclaimer is never put behind it.
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { afterEach, describe, expect, it, vi } from "vitest";
import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router";
import { NoteFold } from "./NoteFold";
import { COLOUR_KEY, IDCW_NOTE, ResultTable } from "../mf/screen/Results";
import { DEFAULTS, type ScreenRow } from "../lib/mfScreen";
import { PLAN_SCORE_NOTE } from "../lib/mf";

vi.stubGlobal("ResizeObserver", class { observe() {} unobserve() {} disconnect() {} });
afterEach(cleanup);
const SRC = join(process.cwd(), "src");
const read = (f: string) => readFileSync(join(SRC, f), "utf8");

const ROW = { code: 1, name: "Alpha Flexi Cap Fund", amc: "Alpha Mutual Fund", category: "Equity Scheme - Flexi Cap Fund", plan: "Direct", option: "Growth",
  nav: 96.5, navDate: "2026-11-26", active: true, r1y: 0.016, r3y: -0.02, r5y: 0.126, ter: 0.6, aum: 100000, fall3y: -10.1,
  x: { risk: { vol3: 10.1, volRel: 0.8 }, rank: { "1y": null, "3y": { rank: 3, of: 33 }, "5y": null } } } as unknown as ScreenRow;
const table = () => render(<MemoryRouter><ResultTable rows={[ROW]} q={DEFAULTS} onSort={() => {}} loading={false}
  score={{ gold: true, items: new Map(), loading: false }} pick={{ picked: [], onPick: () => {} }} /></MemoryRouter>);
const toggle = () => screen.getByRole("button", { name: /^(Show|Hide) how to read this table$/ });

describe("task #547: the shared How to read this table drop-down", () => {
  it("is closed on arrival: the title, one line saying what is inside, and Show with aria-expanded false and a chevron", () => {
    render(<NoteFold hint="What the colours mean."><p>The long note.</p></NoteFold>);
    expect(screen.getByText("How to read this table")).toBeTruthy();
    const hint = screen.getByText("What the colours mean.");
    const b = toggle();
    expect(b.textContent).toBe("Show");
    expect(b.getAttribute("aria-expanded")).toBe("false");
    expect(b.getAttribute("aria-describedby")).toBe(hint.id);
    expect(b.querySelector("svg.nf547-chev")).toBeTruthy();
    const body = document.getElementById(b.getAttribute("aria-controls")!)!;
    expect(body.hidden).toBe(true);
    expect(body.textContent).toBe("The long note.");                     // still in the page, only hidden
  });
  it("Show opens the notes and Hide closes them again; the hint line is shown only while closed", () => {
    render(<NoteFold hint="What the colours mean."><p>The long note.</p></NoteFold>);
    fireEvent.click(toggle());
    expect(toggle().textContent).toBe("Hide");
    expect(toggle().getAttribute("aria-expanded")).toBe("true");
    expect(document.getElementById(toggle().getAttribute("aria-controls")!)!.hidden).toBe(false);
    expect(screen.queryByText("What the colours mean.")).toBeNull();
    fireEvent.click(toggle());
    expect(toggle().getAttribute("aria-expanded")).toBe("false");
    expect(document.getElementById(toggle().getAttribute("aria-controls")!)!.hidden).toBe(true);
  });
  it("two on one page never share an id", () => {
    render(<><NoteFold hint="a"><p>1</p></NoteFold><NoteFold hint="b"><p>2</p></NoteFold></>);
    const ids = screen.getAllByRole("button").map((b) => b.getAttribute("aria-controls"));
    expect(new Set(ids).size).toBe(2);
  });
});

describe("task #547 on /funds/screener: the red box (plan note and colour key) is behind the drop-down", () => {
  it("both notes are inside the closed drop-down under the table, word for word, and Show opens them", () => {
    table();
    const fold = document.querySelector(".nf547.mfs-how547") as HTMLElement;
    expect(fold).toBeTruthy();
    expect(fold.closest(".mfs-tw")).toBeNull();                           // under the sideways-scrolling box, as task #451 placed the notes
    const plan = screen.getByTestId("plan-note"), key = screen.getByTestId("colour-key");
    expect(fold.contains(plan) && fold.contains(key)).toBe(true);
    expect(plan.textContent).toBe(`${PLAN_SCORE_NOTE} ${IDCW_NOTE}`);
    expect(key.textContent).toBe(COLOUR_KEY);
    expect(fold.querySelector(".nf547-hint")!.textContent).toBe("Direct and Regular scores, IDCW rows, and what the green and red cells mean.");
    const body = fold.querySelector<HTMLElement>(".nf547-body")!;
    expect(body.hidden).toBe(true);
    fireEvent.click(toggle());
    expect(body.hidden).toBe(false);
  });
  it("the page's disclaimer is not behind it (it keeps its own row with the statutory line in view)", () => {
    const page = read("pages/MfScreener.tsx");
    expect(page).toMatch(/<b className="mfs-disc-l">Mutual fund investments are subject to market risks; read all scheme-related documents carefully\.<\/b>/);
    expect(page).not.toMatch(/NoteFold/);
  });
});

describe("task #547 sweep: /funds/insights, the category table's reading note", () => {
  it("is the same drop-down, closed on arrival, with a line saying what it holds", () => {
    const src = read("pages/FundInsights.tsx");
    expect(src).toMatch(/import \{ NoteFold \} from "\.\.\/components\/NoteFold";/);
    expect(src).toMatch(/<NoteFold className="mfi-how547" hint=\{d\.fofDomestic \? "What a group holds, the month the figures are for, and what the totals leave out\." : "What a group holds and the month the figures are for\."\}>\s*<p className="faint mf-fine" data-testid="mfi-cat-note">Open a group to see AMFI's categories in it/);
  });
});

describe("task #547: the drop-down's styles are its own", () => {
  const css = read("styles/notefold547.css").replace(/\/\*[\s\S]*?\*\//g, "");
  it("every rule is under .nf547, and none declares a shared ui- class", () => {
    for (const m of css.matchAll(/([^{}@]+)\{[^{}]*\}/g)) {
      const sel = m[1].trim();
      if (!sel || /^\(/.test(sel)) continue;
      for (const s of sel.split(",")) expect(s.trim()).toMatch(/^\.nf547\b/);
    }
    expect(css).not.toMatch(/\.ui-/);
  });
  it("the closed body is not drawn, and the chevron turns when open", () => {
    expect(css).toMatch(/\.nf547 \.nf547-body\[hidden\] \{ display: none; \}/);
    expect(css).toMatch(/\.nf547\[data-open\] \.nf547-chev \{ transform: rotate\(180deg\); \}/);
  });
});
