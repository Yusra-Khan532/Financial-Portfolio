// @vitest-environment jsdom
// Task #624 (the Mutual funds QA audit, part 3: the P3 items). MF-03 the side menu, MF-05 the search placeholder, MF-07 the overview grid, MF-12 the
// meta line, MF-14 the Columns menu, MF-18 the header buttons and page names, MF-19 the header chart, MF-20 the stats strip, MF-22 AUM Watch's
// fold-outs, MF-25 the stat cards, MF-27 one search, MF-30 the Fund column, MF-31 the Sort button, MF-32 the filter panel, MF-36 one unit and one dash.
// MF-09 is in sortPills341.test.tsx and MF-11 in emptyTable481.test.tsx.
import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { cleanup, fireEvent, render, screen, within } from "@testing-library/react";
import { afterEach, describe, expect, it } from "vitest";
import { ColumnPicker, Controls } from "./Controls";
import { MetaLine } from "./Bits";
import { AreaChart } from "./report/charts";
import { KpiStrip, SortMenu } from "../components/screener/PageParts";
import { DEFAULT_COLS, PAGE_DEFAULTS, type ColId, type ListQuery } from "../lib/mf";
import { pageNameFor, resolveLink } from "../lib/pageHeader";

afterEach(cleanup);
const src = (p: string) => readFileSync(resolve(__dirname, "..", p), "utf8");

describe("MF-14: the Columns menu", () => {
  const open = (cols: ColId[] = DEFAULT_COLS, onChange: (c: ColId[]) => void = () => {}) => {
    render(<ColumnPicker cols={cols} onChange={onChange} />);
    fireEvent.click(screen.getByRole("button", { name: "Columns" }));
    return screen.getByRole("group", { name: "Choose columns" });
  };
  it("has a header with Reset to default (off at the default set) and a Done footer", () => {
    const g = open();
    expect(within(g).getByRole("button", { name: "Reset to default" })).toHaveProperty("disabled", true);
    expect(within(g).getByRole("button", { name: "Done" })).toBeTruthy();
  });
  it("Reset puts the default columns back once the set has changed", () => {
    let got: ColId[] = [];
    const g = open(["category", "nav"], (c) => { got = c; });
    const reset = within(g).getByRole("button", { name: "Reset to default" });
    expect(reset).toHaveProperty("disabled", false);
    fireEvent.click(reset);
    expect(got).toEqual(DEFAULT_COLS);
  });
  it("each row is one line; its description opens behind an (i) and closes again", () => {
    const g = open();
    expect(g.querySelectorAll(".mf-cols-w")).toHaveLength(0);
    const i = within(g).getByRole("button", { name: "What Fund house shows" });
    expect(i.getAttribute("aria-expanded")).toBe("false");
    fireEvent.click(i);
    expect(i.getAttribute("aria-expanded")).toBe("true");
    expect(g.querySelector(".mf-cols-w")!.textContent).toMatch(/company that runs the scheme/);
    fireEvent.click(i);
    expect(g.querySelectorAll(".mf-cols-w")).toHaveLength(0);
  });
  it("Done and Escape close the menu and put focus back on the Columns button", () => {
    const g = open();
    fireEvent.click(within(g).getByRole("button", { name: "Done" }));
    expect(screen.queryByRole("group", { name: "Choose columns" })).toBeNull();
    expect(document.activeElement).toBe(screen.getByRole("button", { name: "Columns" }));
    fireEvent.click(screen.getByRole("button", { name: "Columns" }));
    fireEvent.keyDown(document, { key: "Escape" });
    expect(screen.queryByRole("group", { name: "Choose columns" })).toBeNull();
  });
  it("the list has a thin scrollbar between a fixed header and footer", () => {
    const css = src("styles/mfaudit624c.css");
    expect(css).toMatch(/\.mf-cols-list \{[^}]*overflow-y: auto;[^}]*scrollbar-width: thin;/);
    expect(css).toMatch(/\.mf-cols-hd, \.mf-cols-ft \{[^}]*flex: none;/);
  });
});

describe("MF-12 and MF-30: the meta line", () => {
  it("each piece is its own item and the dots are drawn by the stylesheet, so no line ends in a dangling ·", () => {
    const { container } = render(<MetaLine house="PPFAS" plan="Direct" option="Growth" category="Flexi Cap Fund" />);
    const parts = [...container.querySelectorAll(".mf-mp")].map((x) => x.textContent);
    expect(parts[0]).toBe("PPFAS");
    expect(parts.length).toBeGreaterThan(1);
    expect(container.textContent).not.toContain("·");
    const css = src("styles/mfaudit624c.css");
    expect(css).toMatch(/\.mf-mp \{ white-space: nowrap; \}|\.mf-mp\s*\{\s*white-space:\s*nowrap;?\s*\}/);
    expect(css).toMatch(/\.mf-mp::before\s*\{[^}]*content:\s*"·"/);
    expect(css).toMatch(/\.mfs-table tbody th\.mfs-n[^{]*\{\s*text-align:\s*left;?\s*\}/);   // MF-30
  });
});

describe("MF-05 and MF-32: the search placeholders fit their boxes", () => {
  it("the list's search reads 'Scheme or fund house'", () => {
    const q: ListQuery = { ...PAGE_DEFAULTS };
    render(<Controls q={q} set={() => {}} text="" onText={() => {}} loading={false} />);
    expect(screen.getByPlaceholderText("Scheme or fund house")).toBeTruthy();
  });
  it("the screener's filter search is short, and the panel's own scrollbar is thin and quiet", () => {
    expect(src("mf/screen/Panel.tsx")).toContain('placeholder="Find a filter, e.g. ELSS"');
    const css = src("styles/mfaudit624c.css");
    expect(css).toMatch(/\.mfs-side:not\(\.is-shut\) \{ scrollbar-width: thin; scrollbar-color: transparent transparent;/);
    expect(css).toMatch(/\.mfs-side:not\(\.is-shut\):hover, \.mfs-side:not\(\.is-shut\):focus-within \{ scrollbar-color: var\(--border-strong\)/);
  });
});

describe("MF-18: the header buttons and the page names", () => {
  it("one name per page, in sentence case", () => {
    expect(resolveLink("/funds/screener")!.label).toBe("Mutual fund screener");
    expect(resolveLink("/funds/insights")!.label).toBe("Mutual fund industry trends");
    expect(pageNameFor("/funds/insights")).toBe("Mutual fund industry trends");
  });
  it("Learn more is the same button as the quick links beside it, not a muted pill", () => {
    const css = src("styles/page-header.css");
    expect(css).toMatch(/\.ph-learn \{ min-height: var\(--ui-ctl-h-sm\); border-radius: var\(--r-ctl\); font-size: var\(--fs-13\); background: var\(--s1\); color: var\(--text\); \}/);
    expect(css).not.toContain(".ph-learn { background: transparent; color: var(--muted); }");
  });
});

describe("MF-19: the fund page's header chart", () => {
  const t = Array.from({ length: 30 }, (_, i) => `2026-0${1 + Math.floor(i / 10)}-${String(1 + (i % 10) * 2).padStart(2, "0")}`);
  const v = t.map((_, i) => 10 + i);
  it("past 70% of the width the tip flips to the left of the point, and the end label is hidden while it shows", () => {
    const { container } = render(<AreaChart t={t} v={v} hero height={200} aria="NAV" />);
    const box = container.querySelector(".msr-chart")!;
    expect([...container.querySelectorAll("text.msr-el")].map((x) => x.textContent)).toEqual(["₹10.00", "₹39.00"]);
    // the chart is 640px wide in the test (useWidth's fallback); the arrow keys move the tip as the pointer does
    fireEvent.keyDown(box, { key: "ArrowLeft" });   // the point before the last, at the right edge
    expect(container.querySelector(".msr-ctip")!.className).toContain("flip");
    expect([...container.querySelectorAll("text.msr-el")].map((x) => x.textContent)).toEqual(["₹10.00"]);
    for (let i = 0; i < 25; i++) fireEvent.keyDown(box, { key: "ArrowLeft" });   // well left of 70%
    expect(container.querySelector(".msr-ctip")!.className).toContain("center");
    fireEvent.blur(box);
    expect(container.querySelector(".msr-ctip")).toBeNull();
    expect([...container.querySelectorAll("text.msr-el")].map((x) => x.textContent)).toEqual(["₹10.00", "₹39.00"]);
    expect(src("styles/mfaudit624c.css")).toContain(".msr .msr-ctip.flip { transform: translate(calc(-100% - 12px), -50%); }");
    expect(src("mf/report/charts.tsx")).toContain('onPointerLeave={(e) => { if (e.pointerType !== "touch") setHi(null); }}');   // a tap keeps its tip
  });
  it("the header chart has period chips (1Y, 3Y, 5Y, All) for the ranges on file, All first", () => {
    const f = src("mf/report/FundReport.tsx");
    expect(f).toContain('(["1Y", "3Y", "5Y", "MAX"] as const).filter((k) => src?.series[k] && src.series[k]!.v.length > 1)');
    expect(f).toContain('useState<(typeof hks)[number]>("MAX")');
    expect(f).toContain('<Seg value={k} label="Chart period" onChange={setHk}');
  });
});

describe("MF-20 and MF-22: the fund page", () => {
  it("the stats strip says Expense ratio on one line, every cell from the top", () => {
    expect(src("mf/report/FundReport.tsx")).toContain('cell("Expense ratio"');
    expect(src("mf/report/FundReport.tsx")).not.toContain('cell("Expense a year"');
    const css = src("styles/mfaudit624c.css");
    expect(css).toContain(":root .msr .msr-bgrid > div { justify-content: flex-start; }");
    expect(css).toMatch(/:root \.msr \.msr-bgrid > div > \.msr-fl \{ white-space: nowrap;/);
  });
  it("AUM Watch's fold-outs have a chevron that turns when open, and underline on hover", () => {
    const css = src("styles/mfaudit624c.css");
    expect(css).toMatch(/:is\(\.mf-awr-more, \.mf-awr-tbl, \.mf-awr-how\) > summary::before \{ content: "";/);
    expect(css).toContain(":is(.mf-awr-more, .mf-awr-tbl, .mf-awr-how)[open] > summary::before { transform: rotate(45deg); }");
    expect(css).toContain(":is(.mf-awr-more, .mf-awr-tbl, .mf-awr-how) > summary:hover { text-decoration: underline; }");
    expect(src("mf/AumWatch.tsx")).toContain('import "../styles/mfaudit624c.css";');
  });
});

describe("MF-25, MF-27 and MF-31: the Mutual Fund Score screener", () => {
  it("the stat cards fill their row and the last card's chevron says what it does", () => {
    render(<KpiStrip items={[{ icon: "layers", label: "Mutual funds found", value: "10" }]} active={2} filtersOpen={false} onFilters={() => {}} />);
    expect(screen.getByRole("button", { name: /Active filters: 2/ }).textContent).toContain("Show filters");
    cleanup();
    render(<KpiStrip items={[]} active={0} filtersOpen onFilters={() => {}} />);
    expect(screen.getByRole("button", { name: /Active filters: 0/ }).textContent).toContain("Hide filters");
    expect(src("styles/fgx.css")).toContain("@media (min-width: 641px) { .fgx-kpis { grid-template-columns: repeat(auto-fit, minmax(200px, 1fr)); } }");
  });
  it("'Scores worked out' has its own icon, and the side panel has no second search box", () => {
    const p = src("pages/FundScoreScreener.tsx");
    // task #656: the summary strip went with the side panel (its count is the filter bar's match count); "Scores worked out" stays in the header with its own icon
    expect(p).toContain('{ icon: "calendar", value: runDate ? fmtDate(runDate) : null, label: "Scores worked out" }');
    expect(p).not.toContain('title="Search fund"');
  });
  it("the Sort button reads 'Sort: …' with no space before the colon", () => {
    render(<SortMenu value="a" options={[{ v: "a", label: "Score, high to low" }]} onPick={() => {}} />);
    expect(screen.getByRole("button", { name: "Sort: Score, high to low" }).textContent!.replace(/▾/, "").trim()).toBe("Sort: Score, high to low");
  });
});

describe("MF-36: SIP Pulse uses the site's unit and dash", () => {
  it("'₹… Cr' and '—', never 'cr' or 'n/a'", () => {
    const e = src("sippulse/engine.js");
    expect(e).toContain('const NA = "—";');
    expect(e).not.toMatch(/" cr"|" lakh cr"|k cr<|" crore"/);
    expect(e).not.toContain('"n/a"');
  });
});

describe("MF-03 and MF-07: the side menu and the overview", () => {
  it("the folded side menu's 12 items fit at shorter window heights, their icons at full size", () => {
    const css = src("styles/nav43.css");
    for (const [h, row] of [[899, 54], [839, 50], [767, 46]]) expect(css, `${h}`).toMatch(new RegExp(`\\(min-width: ?861px\\) and \\(max-height: ?${h}px\\) \\{ \\.nv-ri \\{ height: ${row}px`));
    expect(12 * 46 + 44 + 49 + 65).toBeLessThanOrEqual(720);   // twelve rows, the open button, the foot and the header, in a 720 px window
  });
  it("the overview grid uses equal columns at every width (3, then 2), never 3 + 2", () => {
    const css = src("styles/mfaudit624c.css");
    expect(css).toMatch(/@container \(max-width: ?719px\)[^@]*:root \.mf-ov468-row \{ grid-template-columns: repeat\(3, ?minmax\(0, ?1fr\)\)/);
    expect(css).toMatch(/@container \(max-width: ?520px\)[^@]*repeat\(2, ?minmax\(0, ?1fr\)\)/);
  });
});
