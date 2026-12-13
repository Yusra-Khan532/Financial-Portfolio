// @vitest-environment jsdom
// Task #660 (UI/UX pack of 13 Dec 2026): SW-30 "one positioning helper for popovers, menus and filter panels: offset 8 px, flip, shift with 8 px
// padding, max-width calc(100vw − 16px)", N-02 (Dashboard ⋯ menus off the left edge on a phone, −91 px) and N-17 (popovers below the bottom of the
// screen, no flip); SW-32 / SW-4 / N-10 (i buttons 18 px on a phone; footer links 15 px tall).
// 1. the rule itself (fitShift); 2. keepOnScreen on an element; 3. OnScreen is mounted once; 4. the tap areas and the footer links in the CSS.
// The pages are checked in a browser by e2e/on_screen.mjs (every i button, menu and summary near the bottom and side edges, 1,440 and 375 px).
import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { afterEach, describe, expect, it } from "vitest";
import { EDGE, fitShift, keepOnScreen } from "./onScreen";

const src = (f: string) => readFileSync(resolve(__dirname, "..", f), "utf8");
const box = (left: number, top: number, width: number, height: number) => ({ left, top, width, height, right: left + width, bottom: top + height });

describe("task #660 (SW-30): the one rule", () => {
  it("shifts a menu that opens off the left edge back in, 8 px from it (N-02: the Dashboard's −91 px)", () => {
    expect(fitShift(box(-91, 300, 240, 200), 375, 812, 108, null)).toEqual({ dx: 99, dy: 0, maxH: null });
  });
  it("shifts one past the right edge back in", () => {
    expect(fitShift(box(300, 300, 240, 200), 375, 812, 108, null).dx).toBe(375 - EDGE - 540);
  });
  it("flips a popover above its button when there is no room below and room above (N-17)", () => {
    const anchor = box(600, 800, 20, 20);                     // the button, near the bottom of a 900 px window
    const pop = box(500, 828, 320, 180);                      // opened 8 px under it, runs to 1,008 px
    const s = fitShift(pop, 1440, 900, 65, anchor);
    expect(pop.top + s.dy + pop.height).toBe(anchor.top - EDGE);   // its bottom 8 px above the button
    expect(s.maxH).toBeNull();
  });
  it("moves it up when it cannot flip, and gives a too-tall one a max height so it scrolls inside", () => {
    expect(fitShift(box(10, 700, 200, 300), 1440, 900, 65, null).dy).toBe(900 - EDGE - 1000);
    const tall = fitShift(box(10, 300, 200, 1400), 1440, 900, 65, null);
    expect(tall.maxH).toBe(900 - EDGE - (65 + EDGE));
    expect(300 + tall.dy).toBe(65 + EDGE);                    // starts just under the bars stuck at the top
  });
  it("brings one hidden under the stuck bars down: below its button when it fits there (the ETF portfolio's Your ETFs tip)", () => {
    const anchor = box(100, 150, 20, 20), pop = box(60, 40, 260, 102);   // opened above the button, under a bar that ends at 120 px
    const s = fitShift(pop, 375, 812, 120, anchor);
    expect(pop.top + s.dy).toBe(anchor.bottom + EDGE);
  });
  it("leaves a popover that is already on screen exactly where it is", () => {
    expect(fitShift(box(100, 200, 300, 200), 1440, 900, 65, box(120, 170, 20, 20))).toEqual({ dx: 0, dy: 0, maxH: null });
  });
});

describe("task #660 (SW-30): keepOnScreen", () => {
  afterEach(() => { document.body.innerHTML = ""; });
  const menu = (r: ReturnType<typeof box>, style = "position: absolute") => {
    const host = document.createElement("div");
    host.innerHTML = `<div role="menu" style="${style}">Menu</div>`;
    document.body.append(host);
    const el = host.firstElementChild as HTMLElement;
    el.getBoundingClientRect = () => ({ ...r, x: r.left, y: r.top, toJSON: () => ({}) }) as DOMRect;
    return el;
  };
  it("writes the shift to translate (adding to the component's own place) and takes it off again when it is not needed", () => {
    Object.defineProperty(document.documentElement, "clientWidth", { configurable: true, value: 375 });
    Object.defineProperty(window, "innerHeight", { configurable: true, value: 812 });
    const el = menu(box(-91, 300, 240, 200));
    expect(keepOnScreen(el)).toBe(true);
    expect(el.style.translate).toBe("99px 0px");
    el.getBoundingClientRect = () => ({ ...box(40, 300, 240, 200), x: 40, y: 300, toJSON: () => ({}) }) as DOMRect;   // the component moved it itself
    expect(keepOnScreen(el)).toBe(false);
    expect(el.style.translate).toBe("");
  });
  it("leaves alone what does not float, a drawer waiting off screen and a sheet held to an edge of the window", () => {
    Object.defineProperty(document.documentElement, "clientWidth", { configurable: true, value: 375 });
    Object.defineProperty(window, "innerHeight", { configurable: true, value: 812 });
    expect(keepOnScreen(menu(box(-91, 300, 240, 200), "position: static"))).toBe(false);
    expect(keepOnScreen(menu(box(-320, 0, 300, 812), "position: fixed"))).toBe(false);
    expect(keepOnScreen(menu(box(0, 400, 375, 412), "position: fixed"))).toBe(false);
  });
});

describe("task #660: mounted once, and the tap sizes (SW-32)", () => {
  it("Layout mounts OnScreen once", () => {
    expect(src("components/Layout.tsx").match(/<OnScreen \/>/g)).toHaveLength(1);
  });
  it("an i button keeps its 18 px circle and gets a 32 x 32 tap area, 44 x 44 on a phone", () => {
    const fin = src("styles/finlit.css"), phone = src("styles/phone310.css");
    expect(fin).toMatch(/\.info \{[^}]*width: 18px !important; height: 18px !important/);
    expect(fin).toMatch(/\.info::after \{ content: ""; position: absolute; inset: -7px; \}/);      // 18 + 7 + 7 = 32
    expect(phone).toMatch(/:root \.info::after \{ inset: -13px; \}/);                              // 18 + 13 + 13 = 44
  });
  it("the footer's Terms, Privacy and Disclosures links are 24 px tall tap targets", () => {
    expect(src("styles/premium.css")).toMatch(/\.ffine a \{ display: inline-block; min-height: 24px;/);
  });
  it("the Dashboard's ⋯ sits at the right end of its row on a phone (N-02)", () => {
    expect(src("components/dashboard/fd/fd.css")).toMatch(/@media \(max-width: 760px\) \{[^@]*\.fd \.fd-m-tools > \.fd-m-more \{ margin-left: auto; \}/);
  });
});
