// @vitest-environment jsdom
// Task #621, pack 08 (Screener List + chart, switch p1_listchart): the list (hover preview, click keeps, touch, the label once in the header) and the
// switch-off view. The chart panel is replaced by a stand-in that says which company it draws and with which look.
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { act, cleanup, fireEvent, render, screen } from "@testing-library/react";
import { readFileSync } from "node:fs";
import { resolve } from "node:path";

let flagOn = true;
const drawn: string[] = [];
vi.mock("../../lib/features", () => ({ useFeature: (n: string) => n === "p1_listchart" && flagOn }));
vi.mock("../../components/screener/ChartPanel", () => ({
  ChartPanel: ({ row, look, onStep }: { row: { symbol: string }; look?: string; onStep?: (d: 1 | -1) => void }) => {
    drawn.push(row.symbol);
    return <aside data-testid="panel" data-look={look ?? "live"}>{row.symbol}<button type="button" onClick={() => onStep?.(1)}>next</button></aside>;
  },
}));
vi.mock("../../components/CoLogo", () => ({ CoLogo: () => <i /> }));

import { ListChart } from "../../components/screener/presets/ListChart";
import { PEEK_MS } from "./ListChartP1";
import type { PresetRow } from "../../lib/presets";

const ROWS = ["RATNAVEER", "PANACHE", "NRL", "SBC", "MACPOWER", "NINSYS", "SYNCOMF", "SANSERA", "LASTONE"].map((s, i) => ({
  symbol: s, name: `${s} Ltd`, sector: i === 0 ? "Iron & Steel Products" : "Computers - Software & Consulting", price: 100 + i, ret_1d: i % 2 ? -1.2 : 2.5, momentum: 99 - i,
})) as unknown as PresetRow[];
const LABEL = "Against the 9-day average (%)";
const figure = { label: LABEL, show: (r: PresetRow) => <b>{String((r as unknown as { momentum: number }).momentum)}</b> };

function mq(fine: boolean, phone = false) {
  window.matchMedia = ((q: string) => ({ matches: q.includes("hover: hover") ? fine : q.includes("max-width") ? phone : false, media: q, addEventListener() {}, removeEventListener() {}, addListener() {}, removeListener() {}, onchange: null, dispatchEvent: () => false })) as unknown as typeof window.matchMedia;
}
function Harness({ pick0 = "RATNAVEER" }: { pick0?: string }) {
  const [pick, setPick] = (globalThis as unknown as { React: typeof import("react") }).React.useState<string | null>(pick0);
  return <ListChart rows={ROWS} pick={pick} onPick={setPick} toPanel={(r) => ({ symbol: r.symbol, name: r.name as string })} figure={figure} />;
}
import * as React from "react";
(globalThis as unknown as { React: typeof React }).React = React;

const panel = () => screen.getByTestId("panel").firstChild?.textContent;
const row = (sym: string) => document.querySelector(`[data-sym="${sym}"]`) as HTMLElement;
// jsdom has no PointerEvent: a small one that carries pointerType, as a browser's does
if (typeof window.PointerEvent === "undefined" || !("pointerType" in new window.PointerEvent("pointerover"))) {
  class PE extends MouseEvent { pointerType: string; constructor(t: string, i: PointerEventInit = {}) { super(t, i); this.pointerType = i.pointerType ?? ""; } }
  (window as unknown as { PointerEvent: unknown }).PointerEvent = PE;
}
// React draws onPointerEnter / onPointerLeave from pointerover / pointerout
const pointer = (el: Element, type: "pointerEnter" | "pointerLeave", pointerType = "mouse") =>
  type === "pointerEnter" ? fireEvent.pointerOver(el, { pointerType, relatedTarget: document.body }) : fireEvent.pointerOut(el, { pointerType, relatedTarget: document.body });

beforeEach(() => { flagOn = true; drawn.length = 0; mq(true); vi.useFakeTimers(); });
afterEach(() => { cleanup(); vi.useRealTimers(); });

describe("pack 08 · rows preview the chart on hover", () => {
  it("pointing at a row shows its chart after 90 ms; leaving the list returns to the kept company", () => {
    render(<Harness />);
    expect(panel()).toBe("RATNAVEER");
    pointer(row("NRL"), "pointerEnter");
    act(() => { vi.advanceTimersByTime(PEEK_MS - 10); });
    expect(panel()).toBe("RATNAVEER");                                     // not before 90 ms
    act(() => { vi.advanceTimersByTime(10); });
    expect(panel()).toBe("NRL");
    expect(row("NRL").className).toMatch(/p1m-peek/);
    expect(row("RATNAVEER").getAttribute("aria-selected")).toBe("true");   // pointing does not keep
    pointer(document.querySelector(".p1lc-list")!, "pointerLeave");
    expect(panel()).toBe("RATNAVEER");
  });
  it("sweeping fast over 8 rows draws once, at the end (the bug this catches: a redraw per row)", () => {
    render(<Harness />);
    drawn.length = 0;
    for (const s of ["PANACHE", "NRL", "SBC", "MACPOWER", "NINSYS", "SYNCOMF", "SANSERA", "LASTONE"]) { pointer(row(s), "pointerEnter"); act(() => { vi.advanceTimersByTime(30); }); }
    expect(new Set(drawn.filter((s) => s !== "RATNAVEER"))).toEqual(new Set());
    act(() => { vi.advanceTimersByTime(PEEK_MS); });
    expect(drawn.filter((s) => s !== "RATNAVEER")).toEqual(["LASTONE"]);
  });
  it("a click keeps the company (gold bar, aria-selected); the chart's arrows and the keys move and keep", () => {
    render(<Harness />);
    fireEvent.click(row("SBC"));
    expect(row("SBC").getAttribute("aria-selected")).toBe("true");
    expect(row("SBC").className).toMatch(/p1m-on/);
    expect(panel()).toBe("SBC");
    fireEvent.click(screen.getByRole("button", { name: "next" }));
    expect(row("MACPOWER").getAttribute("aria-selected")).toBe("true");
    fireEvent.keyDown(row("NINSYS"), { key: "Enter" });
    expect(row("NINSYS").getAttribute("aria-selected")).toBe("true");
    expect(screen.getByTestId("panel").getAttribute("data-look")).toBe("terminal");
  });
  it("touch screens and pens never preview: a tap keeps and, on a phone, brings the chart into view", () => {
    mq(false, true);
    const scrolled = vi.fn();
    Element.prototype.scrollIntoView = scrolled;
    const raf = vi.spyOn(window, "requestAnimationFrame").mockImplementation((f: FrameRequestCallback) => { f(0); return 0; });
    render(<Harness />);
    scrolled.mockClear();
    pointer(row("NRL"), "pointerEnter", "touch");
    act(() => { vi.advanceTimersByTime(500); });
    expect(panel()).toBe("RATNAVEER");
    fireEvent.click(row("NRL"));
    expect(panel()).toBe("NRL");
    expect(scrolled).toHaveBeenCalledWith(expect.objectContaining({ block: "start" }));
    raf.mockRestore();
  });
  it("a pen on a screen with a mouse does not preview either", () => {
    render(<Harness />);
    pointer(row("NRL"), "pointerEnter", "pen");
    act(() => { vi.advanceTimersByTime(500); });
    expect(panel()).toBe("RATNAVEER");
  });
});

describe("pack 08 · names are never cut off", () => {
  it("the figure's label sits once, in the list header; rows show only the value (the bug: the label in every row squeezed the symbol)", () => {
    render(<Harness />);
    expect(screen.getByTestId("p1lc-label").textContent).toBe(LABEL);
    const seen = [...document.querySelectorAll(".p1lc-row")].map((li) => { const c = li.cloneNode(true) as HTMLElement; c.querySelectorAll(".p1-sr").forEach((x) => x.remove()); return c.textContent || ""; });
    expect(seen.every((t) => !t.includes(LABEL))).toBe(true);
    expect(document.querySelectorAll(".p1lc-row .p1m-sc b")).toHaveLength(ROWS.length);
    expect(row("RATNAVEER").querySelector(".p1m-nm small")!.getAttribute("title")).toBe("Iron & Steel Products");   // the industry's full name on hover
  });
  it("the styles give the company at least 150 px and never end the symbol with …", () => {
    const css = readFileSync(resolve(__dirname, "listchart.css"), "utf8");
    expect(css).toMatch(/\.p1lc-row \{[^}]*grid-template-columns: 22px 30px minmax\(150px, 1fr\) auto minmax\(64px, auto\)/);
    const b = /\.p1lc-row \.p1m-nm b \{([^}]*)\}/.exec(css)![1];
    expect(b).not.toMatch(/ellipsis|overflow: hidden/);
    expect(/\.p1lc-row \.p1m-nm small \{([^}]*)\}/.exec(css)![1]).toMatch(/text-overflow: ellipsis/);
    expect(css).not.toMatch(/font-size: (?:[0-9]|1[01])(?:\.\d+)?px/);       // nothing under 12 px
    expect(css).toMatch(/@media \(max-width: 760px\) \{\s*\.p1-root\[data-p1="chart"\]\.p1lc \{ display: flex; flex-direction: column; align-items: stretch;/);   // phone: chart and list never wider than the card (no sideways scroll at 390)
    expect(css).toMatch(/\.p1lc-cp \.cp-pop label \{ min-height: 40px; \}/);   // bottom-sheet rows at least 32 px to tap
    expect(css).toMatch(/\.p1lc \{ --p1lc-wm: 64px;/); expect(css).toMatch(/align-items: stretch; --p1lc-wm: 30px; \}/);   // the watermark: 64 px, 30 px on a phone (the canvas reads it)
    for (const rule of css.split("}").map((r) => r.split("{")[0].trim()).filter((r) => r && !r.startsWith("@") && !r.startsWith("/*"))) expect(rule).toMatch(/p1/);
  });
});

describe("pack 08 · switched off", () => {
  it("the live view, unchanged: the label in each row, the live chart, no p1 classes", () => {
    flagOn = false;
    render(<Harness />);
    expect(document.querySelector(".p1lc")).toBeNull();
    expect(document.querySelector(".psx-lc")).not.toBeNull();
    expect(document.querySelectorAll(".psx-lc-f small")).toHaveLength(ROWS.length);
    expect(screen.getByTestId("panel").getAttribute("data-look")).toBe("live");
    pointer(document.querySelectorAll(".psx-lc-list li")[2], "pointerEnter");
    act(() => { vi.advanceTimersByTime(500); });
    expect(panel()).toBe("RATNAVEER");                                       // no hover preview
  });
});
