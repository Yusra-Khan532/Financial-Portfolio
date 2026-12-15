// @vitest-environment jsdom
// Task #459 (team, 28 Nov 2026): "correct the ui issue in the red box": in the Mutual Fund Screener's filter box, Portfolio > Asset split with "Other"
// picked put the "Other share of net assets" slider below the box's bottom edge, its heading cut in half. Picking a figure chip now scrolls the box just
// enough to show the whole slider block it swapped in; the same holds for every group whose chips pick the figure (Risk, Returns, Cost, …).
import { cleanup, fireEvent, render, screen, within } from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { MemoryRouter } from "react-router";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { DEFAULTS, type ScreenFacets } from "../../lib/mfScreen";
import { useScreenFilters } from "./Panel";

const hist = (edges: number[]) => ({ edges, bins: edges.slice(1).map((_, i) => i + 1), n: 10, m: 14 });
const numeric: Record<string, unknown> = {};
for (const k of ["eq_pct", "debt_pct", "cash_pct", "other_pct", "n_hold", "top10", "max_hold", "vol3", "worst_m", "fall"]) numeric[k] = hist([0, 1, 2, 5, 10]);
const FAC = { total: 14, numeric, type: {}, subs: [], cap: {}, style: {}, mat: {}, struct: {}, amcs: [], house: {}, plans: {}, options: {}, inst: {}, status: {}, fresh: {}, aumbasis: {}, aumrank: {},
  exit: {}, chk: {}, chk_each: {}, tick: {}, rk: {}, tags: [], sectors: [], portfolio: { none: 0 }, cflow: {}, cstreak: {}, csize: {},
  built: { rows: 20, run: "2026-10-20", portfolioDate: "2026-09-30", flowMonth: "2026-09-01", tagged: 0, indexTagged: 0 }, scatter: { points: [], eligible: 0, shown: 0 }, flows: [] } as unknown as ScreenFacets;

const seen: Element[] = [];
beforeEach(() => { seen.length = 0; try { localStorage.clear(); } catch { /* none */ } Element.prototype.scrollIntoView = vi.fn(function (this: Element) { seen.push(this); }); vi.useFakeTimers(); });
afterEach(() => { vi.useRealTimers(); cleanup(); });
// task #740: the groups live under the shared filter bar's "+ More filters" (Risk, Portfolio …); the same chips and sliders, drawn by useScreenFilters
const More = () => <div className="fb-more">{useScreenFilters({ q: DEFAULTS, set: () => {}, fac: FAC, waiting: false, canScore: true }).more}</div>;
const mount = () => { const qc = new QueryClient(); return render(<QueryClientProvider client={qc}><MemoryRouter><More /></MemoryRouter></QueryClientProvider>); };
const group = (title: string) => { fireEvent.click(screen.getByRole("button", { name: new RegExp("^" + title) })); return screen.getByRole("button", { name: new RegExp("^" + title) }).closest("[data-fgx]") as HTMLElement; };

describe("task #459: a picked figure chip brings its slider into view", () => {
  it("Asset split > Other: the Other share slider is drawn and scrolled into view (nearest)", () => {
    mount();
    const g = group("Portfolio");
    seen.length = 0;
    fireEvent.click(within(g).getByRole("button", { name: /^Other/ }));
    vi.runAllTimers();
    const rf = g.querySelector('.mfs-rf[data-field="other_pct"]')!;
    expect(rf.textContent).toMatch(/Other share of net assets/);
    expect(seen).toEqual([rf]);
    expect(Element.prototype.scrollIntoView).toHaveBeenLastCalledWith({ block: "nearest" });
  });
  it("the chip already on does not move the box", () => {
    mount();
    const g = group("Portfolio");
    seen.length = 0;
    fireEvent.click(within(g).getByRole("button", { name: /^Equity/ }));   // the first chip is on when nothing was picked
    vi.runAllTimers();
    expect(seen).toEqual([]);
  });
  it("the same holds in another chip-picked group (Risk > Worst month)", () => {
    mount();
    const g = group("Risk");
    seen.length = 0;
    fireEvent.click(within(g).getByRole("button", { name: /^Worst month/ }));
    vi.runAllTimers();
    expect(seen).toEqual([g.querySelector('.mfs-rf[data-field="worst_m"]')]);
  });
});

describe("task #459: the slider stops clear of the box's edge and the phone's bottom bar", () => {
  it("the slider block has a scroll margin, larger on a phone", async () => {
    const { readFileSync } = await import("node:fs"); const { join } = await import("node:path");
    const css = readFileSync(join(__dirname, "..", "..", "styles", "mfscreen.css"), "utf8");
    expect(css).toMatch(/\.mfs-panel \.mfs-rf \{ scroll-margin: 12px 0; \}/);
    expect(css).toMatch(/@media \(max-width: 860px\) \{ \.mfs-panel \.mfs-rf \{ scroll-margin-bottom: calc\(var\(--ui-bar-h\) \+ 12px/);
  });
});
