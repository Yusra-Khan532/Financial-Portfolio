// @vitest-environment jsdom
// Task #656 (FinLit MF, ETF and SIP Pulse change list, 12 Dec 2026), Mutual Fund Score screener, "2. Filters on top, presets reworked": "Apply the top
// bar. The preset screens become the quick screen chips in the first row, and the score filters (score range, score label: Strong / Healthy / Average /
// Weak) move into the filter row. Re-check each preset's rules so it still returns a sensible list once combined with bar filters, and show the match
// count." And the "Filters per page" table: filter row "Search, Score range, Score label, Category, Plan, Fund house"; More filters "Returns, Fund size,
// Expense ratio, Status".
import { cleanup, fireEvent, render, screen, within } from "@testing-library/react";
import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { MemoryRouter } from "react-router";
import { afterEach, describe, expect, it, vi } from "vitest";
import { VIEWS, activeView, emptyQuery, paramsToQuery, queryToParams, serverParams, withView, type Facets, type SQuery } from "../lib/mfScoreUp";
import { ScoreBar } from "./ScoreBar";
import { FbQuick } from "../components/filterbar/FbQuick";

afterEach(cleanup);
const src = (f: string) => readFileSync(resolve(__dirname, "..", f), "utf8");

describe("task #656: the presets combine with the bar's filters", () => {
  const base: SQuery = { ...emptyQuery(), plan: "Direct", subs: ["flexi-cap"], amc: "Alpha Mutual Fund", q: "growth", labels: ["Strong"], aum: ["1000", ""] };
  it("a preset sets only its own rules and keeps every other filter (it used to start a fresh screen that kept only the plan)", () => {
    for (const v of VIEWS) {
      const n = withView(base, v.id);
      expect(activeView(n)).toBe(v.id);
      expect({ plan: n.plan, subs: n.subs, amc: n.amc, q: n.q, labels: n.labels, aum: n.aum }).toEqual({ plan: "Direct", subs: ["flexi-cap"], amc: "Alpha Mutual Fund", q: "growth", labels: ["Strong"], aum: ["1000", ""] });
      for (const [k, val] of Object.entries(v.set)) expect(n[k as keyof SQuery]).toEqual(val);
    }
  });
  it("one preset at a time: a second one clears the first one's rules; pressing the one on turns it off and leaves the rest", () => {
    const a = withView(base, "lowcost"), b = withView(a, "risk");
    expect(activeView(b)).toBe("risk");
    expect(b.min).toBe(""); expect(b.cost).toEqual(["", ""]); expect(b.risk).toEqual(["70", ""]);
    const off = withView(b, "risk");
    expect(activeView(off)).toBe("");
    expect(off.risk).toEqual(["", ""]); expect(off.subs).toEqual(["flexi-cap"]); expect(off.plan).toBe("Direct");
  });
  it("a preset is on exactly while its rules are what the filters hold: the same rules set by hand light it, a changed rule turns it off", () => {
    expect(activeView({ ...emptyQuery(), min: "65", cost: ["70", ""] })).toBe("lowcost");
    expect(activeView({ ...emptyQuery(), min: "60", cost: ["70", ""] })).toBe("");
    expect(activeView({ ...emptyQuery(), risk: ["70", ""], perf: ["70", ""] })).toBe("consistent");
    expect(activeView({ ...emptyQuery(), risk: ["70", ""], perf: ["50", "69.9"] })).toBe("");
    // an old link (?view=lowcost with its rules) still lights its chip
    expect(activeView(paramsToQuery(new URLSearchParams("view=lowcost&min=65&cost_min=70")))).toBe("lowcost");
  });
});

describe("task #656: the new filters go in the address and to the server", () => {
  it("Fund house, the expense ratio's 'from' and the 1, 3 and 5-year returns round-trip through the address", () => {
    const q: SQuery = { ...emptyQuery(), amc: "Alpha Mutual Fund", terMin: "0.5", terMax: "1", r1y: ["10", ""], r3y: ["", "20"], r5y: ["5", "15"] };
    const p = queryToParams(q);
    expect(p.get("amc")).toBe("Alpha Mutual Fund"); expect(p.get("ter_min")).toBe("0.5"); expect(p.get("r1y_min")).toBe("10"); expect(p.get("r3y_max")).toBe("20"); expect(p.get("r5y_min")).toBe("5");
    expect(paramsToQuery(p)).toEqual(q);
    const sv = serverParams(q, { limit: 50, offset: 0 });
    for (const k of ["amc", "ter_min", "ter_max", "r1y_min", "r3y_max", "r5y_min", "r5y_max"]) expect(sv.has(k), k).toBe(true);
    expect(queryToParams(emptyQuery()).toString()).toBe("");
  });
});

describe("task #656: the shared quick screens row", () => {
  it("one chip on at a time (filled), and 'What are these?' opens each chip's rule in place", () => {
    const onPick = vi.fn();
    render(<FbQuick items={[{ id: "a", label: "First", say: "Rule one." }, { id: "b", label: "Second", say: "Rule two." }]} on="b" onPick={onPick} about="Ready-made rules." />);
    const row = screen.getByRole("group", { name: "Quick screens" });
    expect(within(row).getByRole("button", { name: "Second" }).getAttribute("aria-pressed")).toBe("true");
    expect(within(row).getByRole("button", { name: "First" }).getAttribute("aria-pressed")).toBe("false");
    fireEvent.click(within(row).getByRole("button", { name: "First" }));
    expect(onPick).toHaveBeenCalledWith("a");
    const about = screen.getByRole("button", { name: /What are these\?/ });
    expect(about.getAttribute("aria-expanded")).toBe("false");
    fireEvent.click(about);
    expect(screen.getByText("Rule one.")).toBeTruthy(); expect(screen.getByText("Rule two.")).toBeTruthy();
  });
  it("the chips' look: filled green when on, 44 px and one scrolling row on a phone", () => {
    const css = src("styles/filterbar656.css");
    expect(css).toMatch(/\.fb-qc\[aria-pressed="true"\] \{ background: var\(--btn-bg\); color: var\(--btn-fg\); border-color: var\(--btn-bg\); \}/);
    expect(css).toMatch(/\.fb-phone \.fb-qrow \{ flex-wrap: nowrap; \}/);
    expect(css).toMatch(/\.fb-phone \.fb-qc, \.fb-phone \.fb-qabout \{ flex: none; min-height: 44px; \}/);
  });
});

describe("task #656: the MF Score screener's bar", () => {
  const facets: Facets = { locked: false, runDate: "2026-12-11", categories: [{ sub: "flexi-cap", label: "Flexi Cap", group: "EQ-FLEXI", n: { Direct: 30, Regular: 28 } }, { sub: "liquid", label: "Liquid", group: "DEBT", n: { Regular: 12 } }],
    amcs: [{ name: "Alpha Mutual Fund", n: { Direct: 10, Regular: 9 } }, { name: "Beta Mutual Fund", n: { Regular: 4 } }], labels: { Strong: { Direct: 7, Regular: 5 }, Weak: { Direct: 3 } } };
  const bar = (q: Partial<SQuery> = {}, set = vi.fn(), setQ = vi.fn()) => {
    render(<MemoryRouter><ScoreBar q={{ ...emptyQuery(), ...q }} set={set} setQ={setQ} facets={facets} total={42} onReset={vi.fn()} /></MemoryRouter>);
    return { set, setQ, root: screen.getByRole("region", { name: "Filters" }) };
  };
  it("quick screens are the presets; the filter row is Search, Score range, Score label, Category, Plan, Fund house; the count reads 'N funds match'", () => {
    const { root } = bar();
    expect(within(screen.getByRole("group", { name: "Quick screens" })).getAllByRole("button").map((b) => b.textContent)).toEqual([...VIEWS.map((v) => v.label), "What are these?"]);
    expect(within(root).getByRole("search", { name: "Search funds" })).toBeTruthy();
    for (const n of [/^Score range/, /^Score label/, /^Category/]) expect(within(root).getByRole("button", { name: n })).toBeTruthy();
    expect(within(within(root).getByRole("group", { name: "Plan" })).getAllByRole("button").map((b) => b.textContent)).toEqual(["Direct", "Regular", "All"]);
    expect(within(root).getByText("Fund house")).toBeTruthy();
    expect(root.querySelector(".fb-count")!.textContent).toBe("42 funds match");
  });
  it("a quick screen goes through withView (keeps the other filters)", () => {
    const { setQ } = bar({ plan: "Direct", subs: ["flexi-cap"] });
    fireEvent.click(screen.getByRole("button", { name: VIEWS[0].label }));
    const n = setQ.mock.calls[0][0] as SQuery;
    expect(activeView(n)).toBe(VIEWS[0].id); expect(n.plan).toBe("Direct"); expect(n.subs).toEqual(["flexi-cap"]);
  });
  it("counts beside the choices follow the plan: labels and categories", () => {
    bar({ plan: "Direct" });
    fireEvent.click(screen.getByRole("button", { name: /^Score label/ }));
    const labels = screen.getAllByRole("group", { name: "Score label" })[0];
    expect(within(labels).getByText("Strong").parentElement!.textContent).toBe("Strong7");
    expect(within(labels).getByText("Poor").parentElement!.textContent).toBe("Poor0");
    fireEvent.click(screen.getByRole("button", { name: /^Category/ }));
    const cats = screen.getAllByRole("group", { name: "Category" })[0];
    expect(within(cats).getByText("Flexi Cap").parentElement!.textContent).toBe("Flexi Cap30");
    expect(within(cats).queryByText("Liquid")).toBeNull();                       // no Direct scheme scored in Liquid here
  });
  it("More filters holds Returns, Fund size, Expense ratio and Status, plus the score's parts, Fund age and full data", () => {
    const { root } = bar();
    fireEvent.click(within(root).getByRole("button", { name: /More filters/ }));
    const more = screen.getByRole("group", { name: "More filters" });
    const names = [...more.querySelectorAll(":scope > fieldset > legend, :scope > .fb-range > legend, :scope > label")].map((e) => e.textContent!.replace(/\s*\(.*\)$/, ""));
    expect(names).toEqual(["Returns", "Fund size", "Expense ratio", "Status", "Score parts", "Fund age", "Only funds with full data"]);
  });
  it("pills: a preset is one pill (its rules are not repeated), and each other filter is its own", () => {
    bar({ ...withView(emptyQuery(), "lowcost"), plan: "Regular", amc: "Beta Mutual Fund", terMin: "0.5", r1y: ["10", ""] });
    const pills = screen.getAllByRole("button", { name: /^Remove / }).map((b) => b.textContent!.replace("✕", ""));
    expect(pills).toEqual([VIEWS[0].label, "Plan: Regular", "Fund house: Beta", "1Y return: 10% or more", "Expense ratio: 0.5% or more"]);
    expect(screen.getByRole("button", { name: /More filters/ }).textContent).toMatch(/2$/);   // the return and the expense ratio; the preset's Cost rule is the preset's
  });
  it("the page: the bar above a full-width table, the fund tools' tabs and the data chip in the header, no side panel or summary strip", () => {
    const p = src("pages/FundScoreScreener.tsx");
    expect(p).toContain("<ScoreBar ");
    expect(p).toMatch(/<FundTools chip=\{scoreChip\(runDate, dataChip\(filt\.data\)\)\} \/>/);
    for (const gone of ["sx-side", "KpiStrip", "<Toolbar", "ScorePanel", "Apply filters"]) expect(p, gone).not.toContain(gone);
    expect(p).toContain('className="mfu-main card scr-main scr-full"');
    expect(p).toMatch(/<div className="sx-bulk">\s*\{\/\*[^]*?\*\/\}\s*\{!phone && <SortMenu /);               // "Sort dropdown on the left"
  });
});
