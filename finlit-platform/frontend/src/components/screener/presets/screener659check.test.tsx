// @vitest-environment jsdom
// Task #659, the check of 29 Dec 2026 (points 7 to 16) with #660's P6, M15 and G6, and company names without Ltd.
import { cleanup, render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router";
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { afterEach, describe, expect, it } from "vitest";
import { arListText, HeldLine, ListCards, themeCols, themeCounts } from "./ScreenView";
import { AR_FOOTER } from "./listKey";
import { signed1 } from "../../../lib/screener659p7";

const src = (f: string) => readFileSync(join(process.cwd(), "src", f), "utf8");
const css = src("styles/screener659p7.css");
afterEach(cleanup);

/** WCAG contrast of two #rrggbb colours. */
const lum = (h: string) => [1, 3, 5].map((i) => parseInt(h.slice(i, i + 2), 16) / 255).map((x) => (x <= 0.04045 ? x / 12.92 : ((x + 0.055) / 1.055) ** 2.4)).reduce((a, x, i) => a + x * [0.2126, 0.7152, 0.0722][i], 0);
const contrast = (a: string, b: string) => { const [x, y] = [lum(a), lum(b)].sort((p, q) => q - p); return (x + 0.05) / (y + 0.05); };

describe("the check of 29 Dec 2026", () => {
  it("fault 33: the chart names the same industry as the list beside it", () => {
    expect(src("components/screener/presets/ScreenView.tsx")).toContain("sector: industryOf(r) || undefined, price: r.price");
  });
  it("fault 25: a day that rounds to zero is 0.0%, in the list beside the chart as in the table", () => {
    expect([0.04, -0.04, 0, 2.31, -1.2].map((v) => signed1(v))).toEqual(["0.0", "0.0", "0.0", "+2.3", "\u22121.2"]);
    expect(src("p1/listchart/ListChartP1.tsx")).toContain("const signed = (v: number) => `${signed1(v)}%`");
  });
  it("fault 49: the themes count says what each box is, and the last row is full or nearly so", () => {
    const t = (state: "in_play" | "emerging" | "fading" | "closest", n: number) => Array.from({ length: n }, () => ({ state }));
    expect(themeCounts([...t("in_play", 5), ...t("emerging", 1)])).toBe("5 in play · 1 emerging");
    expect(themeCounts(t("closest", 3))).toBe("3 closest to qualifying");
    expect([1, 2, 5, 6, 7, 8, 9, 10].map(themeCols)).toEqual([1, 2, 5, 3, 4, 4, 3, 5]);
  });
  it("fault 50: an old or empty list does not read as a new one; the footer does not repeat the disclaimer", () => {
    const days = (n: number) => Array.from({ length: n }, (_, i) => ({ date: `2026-12-${String(i + 11).padStart(2, "0")}` }));
    const list = { first: "2026-12-11" } as never;
    expect(arListText({ listText: "12 pass · new list", count: 12, list }, days(3))).toBe("12 pass · new list");
    expect(arListText({ listText: "0 pass · new list", count: 0, list }, days(14))).toBe("0 pass · saved since 11 Dec");
    expect(arListText({ listText: "0 pass", count: 0, list }, [])).toBe("0 pass · saved since 11 Dec");
    expect(AR_FOOTER).not.toContain("recommendation");
  });
  it("#660 P6: a list in the order of its Rank score shows that score on each card; other lists do not", () => {
    const row = { symbol: "AAA", name: "Alpha Ltd", price: 10, prism_final: 71, rank: 1 };
    const cards = (rank_score?: number) => render(<MemoryRouter><ListCards rows={[{ ...row, rank_score }] as never} first={0} listDay={null} /></MemoryRouter>);
    cards(88.25);
    expect(screen.getByText("Rank score").parentElement!.textContent).toBe("Rank score88.3");
    cleanup(); cards();
    expect(screen.queryByText("Rank score")).toBeNull();
  });
  it("#660 G6: the gold rank numbers pass 4.5 to 1 in both themes", () => {
    expect(css).toContain(".sx-root .psx-gold{color:var(--ui-on-prism)}");
    const inks = [...src("styles/ui-tokens.css").matchAll(/--ui-on-prism: *(#[0-9A-Fa-f]{6})/g)].map((m) => m[1]);
    expect(inks).toHaveLength(1); // one value, so the same in both themes
    const ink = inks[0], gold = /\.psx-gold \{[^}]*background: (#[0-9a-f]{6})/.exec(src("styles/presets.css"))![1];
    expect(contrast(ink, gold)).toBeGreaterThan(4.5);
  });
  it("the CSS of faults 34, 39, 46, 48 and #660 M15", () => {
    expect(css).toMatch(/\.p1-views button\[aria-pressed="true"\] \.p1-new\{background:transparent;color:inherit/);
    expect(css).toMatch(/psx3-hw\{min-width:94px;max-width:128px\}/);
    expect(css).toMatch(/has\(\.nv-shell\.is-top\) :is\(section\.pgd593,section\.pfq\)\{max-width:1640px!important[^}]*padding-right:36px!important/);
    expect(css).toMatch(/\.p1ch-top\{align-items:start\}/);
    expect(css).toMatch(/\.psx3-dl\{max-height:min\(420px,60vh\);overflow-y:auto/);
  });
  it("point 3: a move that is held back says it is being checked and why, never a fall and never a bare dash", () => {
    const note = "Not shown: the price fell by more than 40% in one day (7 Dec).", row = { symbol: "FALLCO", name: "Fall Co", price: 42, added_on: "2026-12-01", since_added_pct: null, since_added_note: note };
    render(<MemoryRouter><ListCards rows={[row, { symbol: "BONUSCO", name: "Bonus Co", price: 110, added_on: "2026-12-01", since_added_pct: 10 }] as never} first={0} listDay="2026-12-08" /><HeldLine rows={[row] as never} /></MemoryRouter>);
    const [fall, bonus] = screen.getAllByRole("listitem");
    expect(fall!.textContent).toContain("Since addedBeing checked");
    expect(bonus!.textContent).toContain("Since added+10.0%");
    expect(screen.getByText(/^Being checked: the price fell by more than 40% in one day\./)).toBeTruthy();
    expect(css).toContain(".sx-root .fl-unchk{");
    expect(render(<HeldLine rows={[{ symbol: "BONUSCO", since_added_pct: 10 }] as never} />).container.innerHTML).toBe("");
  });
});
