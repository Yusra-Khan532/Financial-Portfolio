// @vitest-environment jsdom
// Task #631 G2 (UI/UX audit, 9 Dec 2026): "Correlation chart tabs run off-screen to 1,419px with no scroll hint". On live (10 Dec) the ten
// section tabs are 1,291px wide in an 869px strip at 1023px (1,218px at 1440px); opening section 9 or 10 left its own tab hidden off the
// right edge, and the 40px fade was the only sign of more tabs. The strip now scrolls the open tab into view and shows arrow buttons.
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router";
import { SectionTabs, lockedLine } from "./AdvancedCharts";

// jsdom has no layout: give the strip the live sizes at 1023px (869px shown of 1,291px) and each tab a box in that row
const STRIP = { left: 132, right: 1001 }, TAB_W = 129;
const isStrip = (el: Element) => el.getAttribute("role") === "tablist";
let left = new WeakMap<Element, number>();
beforeEach(() => {
  left = new WeakMap();
  vi.spyOn(HTMLElement.prototype, "scrollWidth", "get").mockImplementation(function (this: HTMLElement) { return isStrip(this) ? 1291 : 0; });
  vi.spyOn(HTMLElement.prototype, "clientWidth", "get").mockImplementation(function (this: HTMLElement) { return isStrip(this) ? 869 : 0; });
  Object.defineProperty(Element.prototype, "scrollLeft", { configurable: true,
    get(this: Element) { return left.get(this) ?? 0; },
    set(this: Element, v: number) { left.set(this, Math.max(0, Math.min(v, 1291 - 869))); } });
  vi.spyOn(Element.prototype, "getBoundingClientRect").mockImplementation(function (this: Element) {
    if (isStrip(this)) return { ...STRIP, top: 0, bottom: 40, width: 869, height: 40, x: STRIP.left, y: 0, toJSON: () => ({}) } as DOMRect;
    const strip = this.closest("[role=tablist]"), tabs = strip ? [...strip.querySelectorAll("[role=tab]")] : [], i = tabs.indexOf(this);
    const l = i < 0 ? 0 : STRIP.left + 4 + i * TAB_W - (strip ? (strip as Element).scrollLeft : 0);
    return { left: l, right: l + (i < 0 ? 0 : TAB_W - 4), top: 0, bottom: 30, width: TAB_W - 4, height: 30, x: l, y: 0, toJSON: () => ({}) } as DOMRect;
  });
});
afterEach(() => { cleanup(); vi.restoreAllMocks(); delete (Element.prototype as unknown as Record<string, unknown>).scrollLeft; });

const show = (slug: string) => render(<MemoryRouter initialEntries={[`/graphs/advanced/${slug}`]}><SectionTabs current={slug} /></MemoryRouter>);
const strip = () => screen.getByRole("tablist", { name: "Chart sections" });

describe("task #631 G2: correlation chart section tabs", () => {
  it("opening section 10 scrolls the strip so its own tab is in view (it sat hidden off the right edge)", () => {
    show("sector");
    const tab = screen.getByRole("tab", { name: /Sector-specific/ }), r = tab.getBoundingClientRect();
    expect(strip().scrollLeft).toBeGreaterThan(0);
    expect(r.right).toBeLessThanOrEqual(STRIP.right);
    expect(r.left).toBeGreaterThanOrEqual(STRIP.left);
  });
  it("opening section 1 leaves the strip at its start", () => {
    show("valuation");
    expect(strip().scrollLeft).toBe(0);
  });
  it("shows a named arrow button while more sections sit to the right, and it scrolls the strip", () => {
    show("valuation");
    const more = screen.getByRole("button", { name: "Show more sections" });
    expect(screen.queryByRole("button", { name: "Show earlier sections" })).toBeNull();
    const by = vi.fn(function (this: Element, o: ScrollToOptions) { this.scrollLeft += o.left ?? 0; });
    (strip() as unknown as { scrollBy: typeof by }).scrollBy = by;
    fireEvent.click(more);
    expect(by).toHaveBeenCalledWith(expect.objectContaining({ left: Math.round(869 * 0.7) }));
  });
  it("once scrolled, a second arrow brings the earlier sections back", () => {
    show("valuation");
    strip().scrollLeft = 200; fireEvent.scroll(strip());
    expect(screen.getByRole("button", { name: "Show earlier sections" })).toBeTruthy();
  });
  it("the arrows stay out of the tab order (arrow keys already move between tabs) and the strip keeps one line", () => {
    show("valuation");
    expect(screen.getByRole("button", { name: "Show more sections" }).getAttribute("tabindex")).toBe("-1");
    const css = readFileSync(join(process.cwd(), "src/styles/advcharts.css"), "utf8");
    expect(css).toMatch(/\.adv-tabs \{ display: flex; flex-wrap: nowrap; overflow-x: auto;/);   // task #542 R5: one line, not two rows
    expect(css).toMatch(/\.adv-tabwrap \.adv-more \{ display: none; \}/);   // phones use the section select
  });
});

describe("task #631 (same page): the lock line names the plan once", () => {
  it("reads 'part of the paid plans', not 'part of the Paid plans plan'", () => {
    expect(lockedLine("silver", "Across companies")).toBe("Across companies is part of the paid plans.");
    expect(lockedLine("gold", "Company history")).toBe("Company history is part of the Gold plan.");
    expect(lockedLine("silver", "x")).not.toMatch(/plans plan/);
  });
});
