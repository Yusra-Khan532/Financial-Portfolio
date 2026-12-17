// @vitest-environment jsdom
// Task #660 part S, SIP Pulse rows 33-3, 33-ph2 and 33-4 (17 Dec live, 375 and 1440):
// 33-3   the five numbered section headings were weight 600; the site's headings are 500.
// 33-ph2 on a phone the sticky bar was 118 px (two lines: the section strip, then a full-width "Take the tour"); in "Return vs fall, 3 years"
//        Banking / Opportunities / Business cycle / Infrastructure were printed over each other, and the y axis's "0%" sat on the x axis's "-10%".
// 33-4   the group cards in a row ended at 472 and 382 px, and "Return vs fall" had a 94 px empty band under its chart.
import { afterEach, describe, expect, it, vi } from "vitest";
import fs from "node:fs";
import path from "node:path";
import { mountSipPulse, type SipPulseData } from "./engine.js";
import fixture from "./fixture550.json";

const css = fs.readFileSync(path.join(__dirname, "sippulse.css"), "utf8");
const data = fixture as unknown as SipPulseData;
let host: HTMLDivElement | null = null;
let page: { destroy: () => void } | null = null;
afterEach(() => { page?.destroy(); host?.remove(); page = null; host = null; vi.restoreAllMocks(); });
const mount = (width: number, rects: Record<string, number> = {}) => {
  vi.spyOn(HTMLElement.prototype, "clientWidth", "get").mockImplementation(function (this: HTMLElement) { return this.classList.contains("spl-chart") ? width : 0; });
  vi.spyOn(HTMLElement.prototype, "getBoundingClientRect").mockImplementation(function (this: HTMLElement) {
    const b = rects[this.id] ?? 0;
    return { top: 0, bottom: b, left: 0, right: 0, width: 0, height: b, x: 0, y: 0, toJSON: () => ({}) } as DOMRect;
  });
  host = document.createElement("div"); document.body.appendChild(host);
  page = mountSipPulse(host, data, { tour: false });
  return host;
};
// a text's box from its anchor and its length (12 px text: about 7 px a letter)
const box = (t: Element) => {
  const x = +t.getAttribute("x")!, y = +t.getAttribute("y")!, w = (t.textContent || "").length * 7, a = t.getAttribute("text-anchor") || "start";
  const x0 = a === "end" ? x - w : a === "middle" ? x - w / 2 : x;
  return { x0, x1: x0 + w, y0: y - 11, y1: y + 3, s: t.textContent };
};
const hit = (a: ReturnType<typeof box>, b: ReturnType<typeof box>) => a.x0 < b.x1 && a.x1 > b.x0 && a.y0 < b.y1 && a.y1 > b.y0;

describe("task #660 part S: SIP Pulse", () => {
  it("33-3: section headings use the site's heading weight, 500", () => {
    expect(css).toMatch(/\.spl h2 \{ font-weight: 500; \}/);
  });

  it("33-ph2: the phone bar is one line, the launcher keeps its name and shows the short word", () => {
    const phone = css.slice(css.indexOf("@media (max-width: 720px)"));
    expect(phone).toMatch(/\.spl-bar0 \{ flex-wrap: nowrap;/);
    expect(phone).not.toMatch(/\.spl-bctl, \.spl-tourbtn \{ width: 100%; \}/);
    expect(phone).toMatch(/\.spl-tourbtn \.spl-tl \{ display: none; \}/);
    const b = mount(345).querySelector("#spl-bar0 [data-act=tour]")!;
    expect(b.getAttribute("aria-label")).toBe("Take the tour");
    expect(b.querySelector(".spl-ts")!.textContent).toBe("Tour");
  });

  for (const w of [313, 380, 600]) {
    it(`33-ph2: in Return vs fall no two labels overlap (chart ${w} px wide)`, () => {
      const svg = mount(w).querySelector("#spl-ch-rr svg")!;
      const names = [...svg.querySelectorAll("text.spl-bl2")].map(box);
      expect(names.length).toBeGreaterThan(2);
      const all = [...svg.querySelectorAll("text")].map(box);
      for (const a of names) for (const b of all) if (a !== b && a.s !== b.s) expect(hit(a, b), `${a.s} x ${b.s}`).toBe(false);
      for (const a of names) { expect(a.x0).toBeGreaterThanOrEqual(0); expect(a.x1).toBeLessThanOrEqual(w); }
      // the y axis's lowest label and the x axis's first label are apart
      const yl = all.filter((t) => /%$/.test(t.s || "") && t.x1 <= 52), xl = all.filter((t) => /%$/.test(t.s || "") && t.x1 > 52);
      for (const a of yl) for (const b of xl) expect(hit(a, b), `${a.s} x ${b.s}`).toBe(false);
    });
  }

  it("33-4: the group cards stretch to one height, and Return vs fall grows into its card's empty band", () => {
    expect(css).toMatch(/\.spl-groups \{[^}]*align-items: stretch;/);
    const base = +mount(380).querySelector("#spl-ch-rr svg")!.getAttribute("height")!;
    page?.destroy(); host?.remove(); vi.restoreAllMocks();
    // the card is 94 px taller than its chart (the rank card beside it is taller): the chart takes the 94 px
    const grown = +mount(380, { "spl-rrcard": 600, "spl-ch-rr": 506 }).querySelector("#spl-ch-rr svg")!.getAttribute("height")!;
    expect(base).toBe(380);
    expect(grown).toBe(474);
  });
});
