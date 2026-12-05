// @vitest-environment jsdom
// The "Worth a closer look" earnings card on the company report. Developer file 38 (founder, 24 Nov 2026) made it a pop-up that came up by itself when
// the reader reached the quarter section. The team's dev pack 5.4.2 (task #542, M7, 5 Dec 2026): it covered the numbers; it opens only on click,
// anchored beside the table. The layer is rendered as on the company report (the results bar, then the quarter section) and the reader's scrolling
// is played by moving the two boxes.
import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { act, cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import type { Financials, Table } from "../lib/api";
import { PlFlagsLayer } from "./PlFlagsLayer";

const tbl = (t: unknown) => ({ unit: "Cr", period: "yearly", ...(t as object) }) as Table;
// KOTAKBANK's reported figures, as in PlFlagsLayer.test.tsx: one alert ("worth a closer look")
const FIN = {
  yearly: { pl: tbl({ periods: ["FY24", "FY25", "FY26"], periodEnds: ["2024-03-31", "2025-03-31", "2026-03-31"], rows: { revenue: [56236.63, 65668.83, 69781.21], net_profit: [18213.21, 22125.99, 19287.89] } }) },
  quarterly: { pl: tbl({ period: "quarterly", periods: ["Jun 2025", "Sep 2025", "Dec 2025", "Mar 2026", "Jun 2026", "Sep 2026"],
    periodEnds: ["2025-06-30", "2025-09-30", "2025-12-31", "2026-03-31", "2026-06-30", "2026-09-30"],
    rows: { revenue: [17248.31, 17198.74, 17506.8, 17827.36, 18354.57, 19855.87], net_profit: [4472.18, 4468.27, 4924.29, 5423.15, 5480.46, 5645.38] } }) },
} as unknown as Financials;

const VH = 800, SEC = 1600;
let barTop = 2000;
const rect = (top: number, h: number) => ({ top, bottom: top + h, left: 0, right: 1000, width: 1000, height: h, x: 0, y: top, toJSON: () => ({}) }) as DOMRect;

beforeEach(() => {
  Object.defineProperty(window, "innerHeight", { configurable: true, value: VH });
  vi.spyOn(Element.prototype, "getBoundingClientRect").mockImplementation(function (this: Element) {
    if (this.classList.contains("plf-bar")) return rect(barTop, 30);
    if (this.tagName === "SECTION" && this.querySelector("#quarter")) return rect(barTop + 40, SEC);
    return rect(0, 0);
  });
});
afterEach(() => { cleanup(); vi.restoreAllMocks(); });

const page = () => render(<main><PlFlagsLayer f={FIN} lender /><section className="block"><div className="sh" id="quarter">04 · Latest quarter</div><table><tbody><tr><td>Revenue</td></tr></tbody></table></section><p id="away">elsewhere</p></main>);
const scrollTo = (top: number) => act(() => { barTop = top; window.dispatchEvent(new Event("scroll")); });
const card = () => document.querySelector(".plf-note");
const details = () => screen.getByRole("button", { name: /Show details|Hide details/ });

describe("the earnings card opens only on click (task #542, M7)", () => {
  it("never opens by itself: not before the quarter table, not on it, not after it, not on landing in the middle of it", () => {
    page();
    for (const top of [700, 250, -700, -SEC + 100, -3000, 350]) { scrollTo(top); expect(card()).toBeNull(); }
    expect(document.querySelector(".plf-edge")).toBeNull();                        // no edge tab either
    cleanup(); barTop = -600; page();
    expect(card()).toBeNull();
  });

  it("Show details opens it inside the results bar (anchored there, beside the table), and the button says it is open", () => {
    page(); scrollTo(250);
    fireEvent.click(details());
    const c = card()!;
    expect(c).not.toBeNull();
    expect(screen.getByText("Worth a closer look")).toBeTruthy();
    expect(c.parentElement!.classList.contains("plf-bar")).toBe(true);
    expect(details().getAttribute("aria-expanded")).toBe("true");
    expect(details().getAttribute("aria-controls")).toBe(c.id);
    expect(details().textContent).toBe("Hide details");
  });

  it("closes by its x, by Esc, by a click outside it, or by the button again, and scrolling never brings it back", () => {
    page();
    fireEvent.click(details()); fireEvent.click(screen.getByRole("button", { name: "Close" }));
    expect(card()).toBeNull();
    expect(document.activeElement).toBe(details());                                  // focus goes back to the button
    fireEvent.click(details()); fireEvent.keyDown(document, { key: "Escape" });
    expect(card()).toBeNull();
    fireEvent.click(details()); fireEvent.pointerDown(document.getElementById("away")!);
    expect(card()).toBeNull();
    fireEvent.click(details()); fireEvent.pointerDown(card()!);                      // a click inside keeps it
    expect(card()).not.toBeNull();
    fireEvent.click(details());
    expect(card()).toBeNull();
    scrollTo(250); scrollTo(-900);
    expect(card()).toBeNull();
  });

  it("the highlights do not wait for the card: they follow the switch alone", () => {
    const rows = <tbody><tr><td>Revenue</td><td>1</td><td>1</td><td>1</td></tr><tr><td>Net profit</td><td>1</td><td>1</td><td>1</td></tr></tbody>;
    render(<main><PlFlagsLayer f={FIN} lender /><div><div id="financials"><table><thead><tr><th>Line</th><th>FY24</th><th>FY25</th><th>FY26</th></tr></thead>{rows}</table></div>
      <div id="quarter"><table><thead><tr><th>Line</th><th>Jun 2026</th><th>Sep 2025</th><th>Sep 2026</th></tr></thead>{rows}</table></div></div></main>);
    expect(card()).toBeNull();
    expect(document.querySelector("tr[data-flag-row]")).not.toBeNull();
    fireEvent.click(screen.getByRole("button", { name: "Turn highlights off" }));
    expect(document.querySelector("tr[data-flag-row]")).toBeNull();
    fireEvent.click(screen.getByRole("button", { name: "Turn highlights on" }));
  });
});

describe("the stylesheet: anchored to its bar, never fixed over the page", () => {
  const css = readFileSync(resolve(__dirname, "../styles/plflags.css"), "utf8").replace(/\/\*[\s\S]*?\*\//g, "");
  it("the card is placed under the results bar, which is its anchor; no rule fixes it to the screen", () => {
    const base = css.match(/^\.plf-note\s*\{([^}]*)\}/m)![1];
    expect(base).toMatch(/position:\s*absolute/);
    expect(base).toMatch(/right:\s*0/);
    expect(css).not.toMatch(/\.plf-note[^{]*\{[^}]*position:\s*fixed/);
    expect(css).not.toMatch(/plf-drop/);
  });
});
