// @vitest-environment jsdom
// Task #625 (improving table header): bars stuck under the site header and pinned table headers are solid and flush.
// 1. lib/stuckBand.ts marks a bar once it is stuck (and only then), with the gap to the header and the header's own colour, on Sector Pulse's and
//    Sector Rotation's "On this page" bars (both kinds of FullBar), the industry pages' nav and the Results view bar; the CSS paints the band from it.
// 2. The pinned "Every number" header fills its empty group-row cells ("Vs other sectors"); the Sector and Alert headings stay pinned with their columns;
//    the industry page's "#" heading and the Fund Score screener's "Fund" heading too; SIP Pulse's bar is solid.
import { act, cleanup, render } from "@testing-library/react";
import { useRef } from "react";
import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { isStuck, useStuckBand } from "./stuckBand";
import { BARS_MOVED } from "./pinnedHead";
import { FullBar } from "../components/sectors/pack/FullParts";
import { ViewBar } from "../pages/Results";

const css = (f: string) => readFileSync(resolve(__dirname, f), "utf8");
const rect = (top: number, h = 46, left = 140, width = 1280) => ({ top, bottom: top + h, left, right: left + width, width, height: h, x: left, y: top, toJSON: () => ({}) }) as DOMRect;

/** Make `el` a sticky bar at `top` px whose box sits at `at`, under a 65 px sticky header, the window scrolled by `y`. */
function place(el: HTMLElement, at: number, y: number, top = 70) {
  el.style.position = "sticky"; el.style.top = `${top}px`;
  el.getBoundingClientRect = () => rect(at);
  el.getClientRects = (() => [rect(at)]) as unknown as typeof el.getClientRects;
  Object.defineProperty(window, "scrollY", { configurable: true, value: y });
}
function header() {
  const h = document.createElement("header"); h.className = "top"; h.style.position = "sticky"; h.style.backgroundColor = "rgb(247, 243, 234)";
  h.getBoundingClientRect = () => rect(0, 65, 0, 1440);
  document.body.prepend(h);
  return h;
}
const scroll = () => act(() => { window.dispatchEvent(new Event("scroll")); });

beforeEach(() => { vi.stubGlobal("requestAnimationFrame", (cb: FrameRequestCallback) => { cb(0); return 0; }); vi.stubGlobal("cancelAnimationFrame", () => {}); });
afterEach(() => { cleanup(); document.querySelectorAll("header.top").forEach((h) => h.remove()); vi.unstubAllGlobals(); Object.defineProperty(window, "scrollY", { configurable: true, value: 0 }); });

function Bar({ cls }: { cls?: string }) {
  const ref = useRef<HTMLDivElement>(null);
  useStuckBand(ref, cls);
  return <div ref={ref} className="sx-stepbar" data-testid="bar">bar</div>;
}

describe("a bar stuck under the site header gets a solid band (task #625)", () => {
  it("is stuck only at its sticky top and once the page has scrolled", () => {
    expect(isStuck(rect(70), 70, 400)).toBe(true);
    expect(isStuck(rect(70.4), 70, 400)).toBe(true);
    expect(isStuck(rect(310), 70, 400)).toBe(false);   // still in the page's flow, lower down: the page's glow shows round it
    expect(isStuck(rect(70), 70, 0)).toBe(false);      // the very top of the page
  });
  it("adds the class while stuck, with the 5 px gap and the header's colour, and takes it away at rest", () => {
    header();
    const moved = vi.fn(); window.addEventListener(BARS_MOVED, moved);
    const { getByTestId } = render(<Bar />);
    const bar = getByTestId("bar");
    expect(bar.classList.contains("spx-stuck")).toBe(false);
    place(bar, 70, 900); scroll();
    expect(bar.classList.contains("spx-stuck")).toBe(true);
    expect(bar.style.getPropertyValue("--stuck-t")).toBe("5px");
    expect(bar.style.getPropertyValue("--stuck-bg")).toBe("rgb(247, 243, 234)");
    expect(moved).toHaveBeenCalledTimes(1);                                       // pinned table headers place themselves again
    place(bar, 340, 120); scroll();
    expect(bar.classList.contains("spx-stuck")).toBe(false);
    window.removeEventListener(BARS_MOVED, moved);
  });
  it("adds nothing where the bar does not stick (a phone)", () => {
    header();
    const { getByTestId } = render(<Bar />);
    const bar = getByTestId("bar");
    place(bar, 70, 900); bar.style.position = "static"; scroll();
    expect(bar.classList.contains("spx-stuck")).toBe(false);
  });
  it("the full table pages' bar (Sector Pulse and Sector Rotation) gets it", () => {
    header();
    for (const rot of [false, true]) {
      const { container, unmount } = render(<FullBar rot={rot} cur="every" onPick={() => {}} views={[{ key: "every", label: "Every number" }, { key: "six", label: "Six months, week by week" }]} />);
      const bar = container.querySelector<HTMLElement>(rot ? ".r49-barslot" : ".sx-stepbar")!;
      place(bar, 70, 900); scroll();
      expect(bar.classList.contains("spx-stuck")).toBe(true);
      unmount();
    }
  });
  it("Results: the view bar sticks by its wrapper, which gets mg-stuck; the card inside keeps its look", () => {
    header();
    const { container } = render(<ViewBar view="calendar" counts={{ calendar: null, industries: "48", companies: "5,546" }} onView={() => {}} />);
    const w = container.querySelector<HTMLElement>(".mg-tabsw")!;
    expect(w.firstElementChild?.className).toBe("mg-tabs");
    expect(w.querySelector("[role=tablist]")).toBe(w.firstElementChild);
    place(w, 70, 900); scroll();
    expect(w.classList.contains("mg-stuck")).toBe(true);
  });
  it("every bar that sticks 5 px under the header uses the hook", () => {
    expect(css("../components/sectors/pack/Steps.tsx")).toMatch(/useStuckBand\(bar\)/);
    expect(css("../pages/SectorRotation.tsx")).toMatch(/useStuckBand\(bar, "spx-stuck", \[!!m, view\]\)/);
    expect(css("../components/sectors/pack/SectorPage.tsx")).toMatch(/useStuckBand\(band\)/);
    expect(css("../components/sectors/pack/FullParts.tsx")).toMatch(/useStuckBand\(band\)/);
  });
});

describe("the CSS paints the band and the pinned headers solid (task #625)", () => {
  const prem = css("../styles/sectors-premium.css"), p448 = css("../styles/pulse448.css"), merged = css("../styles/merged-page.css");
  it("the band runs from the header's bottom edge to the bar's bottom edge (never over a header pinned under the bar)", () => {
    const rule = prem.match(/:is\(\.sx-stepbar, \.r49-barslot, \.spx-snavw\)\.spx-stuck::before \{([^}]*)\}/)![1];
    expect(rule).toContain("top: calc(-1 * var(--stuck-t, 5px) - 1px)");
    expect(rule).toContain("bottom: 0;");
    expect(rule).toContain("background: var(--stuck-bg, var(--bg))");
    const res = merged.match(/\.mg-tabsw\.mg-stuck::before \{([^}]*)\}/)![1];
    expect(res).toContain("top: calc(-1 * var(--stuck-t, 5px) - 1px)");
    expect(merged).toMatch(/\.mg-tabsw \{ position: sticky; top: 70px; z-index: 30;/);
    expect(merged.match(/^\.mg-tabs \{[^}]*\}/m)![0]).not.toContain("sticky");
    expect(merged).toMatch(/\.mg-tabsw \{ position: static; \}/);   // phones: not sticky, as before
  });
  it("the pinned header's empty group-row cells (over Vs other sectors) have the header's background, in light and dark", () => {
    expect(prem).toMatch(/html \.wrap\.sx\.sp\.sx-new table\.sx-ft > thead\.sx-pinned > tr > :is\(th, td\), [^{]*\{ background: var\(--bg, var\(--spx-c8\)\) !important; \}/);
    expect(prem).toMatch(/html\[data-theme=dark\] \.wrap\.sx\.sp\.sx-new table\.sx-ft > thead\.sx-pinned > tr > :is\(th, td\), [^{]*\{ background: var\(--s1\) !important; \}/);
    expect(prem).toMatch(/:is\(table\.sx-ft, \.sp-xrow \.spx-xtb\) > thead\.sx-pinned \{ background: var\(--bg/);
  });
  it("the Sector and Alert headings stay pinned with their columns while the header is pinned (Alert not below 900 px)", () => {
    expect(p448).toMatch(/\.sx-new table\.sx-ft > thead\.sx-pinned > tr > th:is\(:first-child, \.sx-alh\) \{ position: sticky; z-index: 8; \}/);
    expect(p448).toMatch(/@media \(max-width: 900px\) \{ \.sx-new table\.sx-ft > thead\.sx-pinned > tr > th\.sx-alh \{ position: relative; \} \}/);
  });
  it("the industry page's # heading, the Fund Score screener's Fund heading and SIP Pulse's bar", () => {
    expect(prem).toMatch(/table\.spx-st > thead > tr > th:first-child \{ position: sticky !important; top: auto; left: 0; z-index: 4; \}/);
    expect(prem).toMatch(/table\.spx-st > thead\.sx-pinned \{ position: relative; z-index: 5; \}/);
    expect(css("../styles/mfup.css")).toMatch(/\.mfu-table > thead > tr > th\.fp-l \{ position: sticky; left: 0; z-index: 4; background: var\(--s1\);/);
    const sip = css("../sippulse/sippulse.css");
    expect(sip).not.toMatch(/--spl-glass: rgba/);
    expect(sip.match(/^\.spl-bar0 \{[^}]*\}/m)![0]).not.toContain("backdrop-filter");
  });
});
