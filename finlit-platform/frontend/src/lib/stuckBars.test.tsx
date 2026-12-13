// @vitest-environment jsdom
// Task #660 (UI/UX pack of 13 Dec 2026, SW-33 with N-09 and GS-2): "Sticky bars on phone cover no more than 20% of the screen in portrait (header +
// one bar). Tool bars hide on scroll down and return on scroll up." Sideways (height < 500): "hide the section hub and bottom bar while scrolling
// down ... never stack more than one sticky bar." Before this, at 740 x 360 the bars covered 46% of the screen (88% on the Advanced screener).
// jsdom has no layout: each bar gets a box, and elementFromPoint answers from those boxes.
import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { BARS_MOVED, BAR_AWAY, BAR_KEEP, covered, findBars, keepers, modeFor, placeBars, restoreBars, watchBars } from "./stuckBars";

type Box = { el: HTMLElement; top: number; h: number; w?: number };
let boxes: Box[] = [];
let vw = 375, vh = 812;

function bar(cls: string, top: number, h: number, opts: { pos?: string; css?: string; bottom?: boolean; keep?: boolean; w?: number } = {}) {
  const el = document.createElement("div");
  el.className = cls;
  el.style.position = opts.pos ?? "sticky";
  if (opts.bottom) el.style.bottom = opts.css ?? "0px"; else el.style.top = opts.css ?? `${top}px`;
  if (opts.keep) el.setAttribute(BAR_KEEP, "");
  const child = document.createElement("span");
  el.appendChild(child);
  document.body.appendChild(el);
  boxes.push({ el, top, h, w: opts.w });
  return el;
}
// the box a bar's own styles give it, moved by its translate; a hidden bar is not hit
function rectOf(b: Box): DOMRect {
  const m = /^0 (-?[\d.]+)px$/.exec(b.el.style.translate || "");
  const top = b.top + (m ? Number(m[1]) : 0), w = b.w ?? vw;
  return { top, bottom: top + b.h, left: 0, right: w, width: w, height: b.h, x: 0, y: top, toJSON() {} } as DOMRect;
}

beforeEach(() => {
  boxes = []; vw = 375; vh = 812;
  Object.defineProperty(window, "innerWidth", { configurable: true, get: () => vw });
  Object.defineProperty(window, "innerHeight", { configurable: true, get: () => vh });
  vi.spyOn(HTMLElement.prototype, "getBoundingClientRect").mockImplementation(function (this: HTMLElement) {
    const b = boxes.find((x) => x.el === this);
    return b ? rectOf(b) : ({ top: 0, bottom: 0, left: 0, right: 0, width: 0, height: 0, x: 0, y: 0, toJSON() {} } as DOMRect);
  });
  document.elementFromPoint = (x: number, y: number) => {
    const hit = [...boxes].reverse().find((b) => { const r = rectOf(b); return b.el.style.visibility !== "hidden" && y >= r.top && y < r.bottom && x < r.right; });
    return hit ? (hit.el.firstElementChild as Element) : document.body;
  };
});
afterEach(() => { restoreBars(); document.body.innerHTML = ""; vi.restoreAllMocks(); });

describe("task #660 (SW-33): which rule applies", () => {
  it("a phone in portrait, a phone held sideways (under 500 px tall), and a computer (nothing moves)", () => {
    expect(modeFor(375, 812)).toBe("portrait");
    expect(modeFor(740, 360)).toBe("short");
    expect(modeFor(1440, 900)).toBeNull();
    expect(modeFor(1440, 480)).toBeNull();    // a short desktop window is not a phone
    expect(modeFor(768, 1024)).toBe("portrait");   // task #660 (team add-on, 5): a tablet held upright
    expect(modeFor(1024, 768)).toBeNull();          // the same tablet held sideways keeps its bars (768 tall is not short)
  });
});

describe("task #660 (SW-33): finding the bars", () => {
  it("finds the header, the section bar and the bottom bar; a sticky bar still in the page's flow is content, not a bar", () => {
    bar("top", 0, 57);
    bar("ma-hub", 57, 51);
    bar("secnav", 300, 63, { css: "62px" });                   // sticky at 62 px but not there yet: in the flow
    bar("flh-bb", 755, 57, { pos: "fixed", bottom: true });
    expect(findBars().map((b) => `${b.el.className}:${b.edge}`)).toEqual(["top:top", "ma-hub:top", "flh-bb:bottom"]);
  });
  it("a narrow stuck piece inside a bar does not hide the bar; a tip or a table is never a bar", () => {
    bar("top", 0, 57);
    bar("ma-hub", 57, 51);
    bar("fade", 57, 51, { w: 40 });                             // a 40 px fade over the hub's left end
    const tip = bar("tip", 120, 60); tip.setAttribute("role", "tooltip");
    expect(findBars().map((b) => b.el.className)).toEqual(["top", "ma-hub"]);
  });
});

describe("task #660 (SW-33): scrolling down", () => {
  it("portrait: the tool bars slide away, the header and the bottom bar stay: 57 px of 812 at the top (7%)", () => {
    const header = bar("top", 0, 57), hub = bar("ma-hub", 57, 51), tools = bar("sx-stick", 108, 110), bb = bar("flh-bb", 755, 57, { pos: "fixed", bottom: true });
    placeBars("portrait", "down");
    expect(header.hasAttribute(BAR_AWAY)).toBe(false);
    expect(bb.hasAttribute(BAR_AWAY)).toBe(false);
    for (const el of [hub, tools]) { expect(el.getAttribute(BAR_AWAY)).toBe(""); expect(el.style.visibility).toBe("hidden"); expect(rectOf(boxes.find((b) => b.el === el)!).bottom).toBeLessThanOrEqual(0); }
  });
  it("the column names a list keeps (data-bar-keep) stay, and move up to sit right under the header", () => {
    bar("top", 0, 57); bar("ma-hub", 57, 51); bar("sx-stick", 108, 59);
    const head = bar("sxp-head", 167, 91, { keep: true });
    placeBars("portrait", "down");
    expect(head.getAttribute(BAR_AWAY)).toBe("shift");
    expect(rectOf(boxes.find((b) => b.el === head)!).top).toBe(57);
  });
  it("sideways: the header, the tool bars and the bottom bar all slide away (was 46%, 88% on the Advanced screener)", () => {
    vw = 740; vh = 360;
    const all = [bar("top", 0, 57), bar("ma-hub", 57, 51), bar("sx-stick", 108, 59), bar("flh-bb", 303, 57, { pos: "fixed", bottom: true })];
    placeBars("short", "down");
    for (const el of all) expect(el.style.visibility).toBe("hidden");
    expect(rectOf(boxes[3]).top).toBeGreaterThanOrEqual(360);
  });
  it("a bar that holds the focus or an open menu stays", () => {
    bar("top", 0, 57);
    const hub = bar("ma-hub", 57, 51);
    const more = document.createElement("button"); more.setAttribute("aria-expanded", "true"); hub.appendChild(more);
    placeBars("portrait", "down");
    expect(hub.hasAttribute(BAR_AWAY)).toBe(false);
  });
  it("nothing moves while something covers the whole screen (the start-up splash, a modal)", () => {
    bar("top", 0, 57);
    const hub = bar("ma-hub", 57, 51);
    bar("ll-splash", 0, 812, { pos: "fixed" });
    expect(covered()).toBe(true);
    placeBars("portrait", "down");
    expect(hub.hasAttribute(BAR_AWAY)).toBe(false);
  });
});

describe("task #660 (SW-33): scrolling up", () => {
  it("portrait: every bar comes back", () => {
    const all = [bar("top", 0, 57), bar("ma-hub", 57, 51), bar("sx-stick", 108, 59)];
    placeBars("portrait", "down");
    restoreBars(); placeBars("portrait", "up");
    for (const el of all) expect(el.hasAttribute(BAR_AWAY)).toBe(false);
  });
  it("sideways: the header, ONE bar under it and the bottom bar come back (never two bars stacked)", () => {
    vw = 740; vh = 360;
    const [header, hub, tools, bb] = [bar("top", 0, 57), bar("ma-hub", 57, 51), bar("sx-stick", 108, 59), bar("flh-bb", 303, 57, { pos: "fixed", bottom: true })];
    placeBars("short", "up");
    expect([header, hub, bb].map((el) => el.hasAttribute(BAR_AWAY))).toEqual([false, false, false]);
    expect(tools.style.visibility).toBe("hidden");
  });
  it("sideways with a list's column names: they are the one bar under the header", () => {
    vw = 740; vh = 360;
    const hub = bar("ma-hub", 57, 51); bar("top", 0, 57);
    const head = bar("sxp-head", 108, 91, { keep: true });
    boxes.sort((a, b) => a.top - b.top);
    const ks = keepers("short", "up", findBars());
    expect(ks.has(head)).toBe(true);
    expect(ks.has(hub)).toBe(false);
  });
});

describe("task #660 (C with E): the pinned column names of a table and the sliding bars work together", () => {
  it("sideways: a table's pinned column names (lib/pinnedTable.ts) are the one bar under the header, so a tool bar does not stack on them", () => {
    vw = 740; vh = 360;
    const [header, fbar] = [bar("top", 0, 57), bar("fbar fb-phone", 57, 118)];
    const copy = document.createElement("div"); copy.setAttribute("data-pin-copy", ""); copy.style.display = "block"; document.body.appendChild(copy);
    boxes.push({ el: copy, top: 175, h: 38 });
    expect(keepers("short", "up", findBars(), false).has(fbar)).toBe(true);     // no pinned names: the one tool bar comes back
    placeBars("short", "up");
    expect(header.hasAttribute(BAR_AWAY)).toBe(false);
    expect(fbar.style.visibility).toBe("hidden");                              // the pinned names are the one bar
    copy.style.display = "none"; placeBars("short", "up");
    expect(fbar.hasAttribute(BAR_AWAY)).toBe(false);                           // once the table has gone, the tool bar comes back
    copy.remove();
  });
  it("each time the bars move or come back, it says so, so the pinned column names measure again under them", () => {
    bar("top", 0, 57); bar("ma-hub", 57, 51);
    let y = 0, n = 0;
    Object.defineProperty(window, "scrollY", { configurable: true, get: () => y });
    const raf = vi.spyOn(window, "requestAnimationFrame").mockImplementation((cb) => { cb(0); return 0; });
    const count = () => { n++; };
    window.addEventListener(BARS_MOVED, count);
    const stop = watchBars();
    const to = (v: number) => { y = v; window.dispatchEvent(new Event("scroll")); };
    to(300); expect(n).toBe(1);         // the hub slid away
    to(270); expect(n).toBe(2);         // it came back
    to(40); expect(n).toBe(2);          // nothing was away near the top: no news
    stop(); raf.mockRestore(); window.removeEventListener(BARS_MOVED, count);
  });
});

describe("task #660 (SW-33): the page's scrolling drives it", () => {
  it("down past 80 px hides; a little up brings the bars back; near the top everything shows", () => {
    const hub = (bar("top", 0, 57), bar("ma-hub", 57, 51));
    let y = 0;
    Object.defineProperty(window, "scrollY", { configurable: true, get: () => y });
    const raf = vi.spyOn(window, "requestAnimationFrame").mockImplementation((cb) => { cb(0); return 0; });   // runs at once (0: no frame left pending)
    const stop = watchBars();
    const to = (n: number) => { y = n; window.dispatchEvent(new Event("scroll")); };
    to(300); expect(hub.style.visibility).toBe("hidden");
    to(295); expect(hub.style.visibility).toBe("hidden");      // under 10 px of scrolling up: no change
    to(270); expect(hub.hasAttribute(BAR_AWAY)).toBe(false);
    to(600); expect(hub.style.visibility).toBe("hidden");
    to(40);  expect(hub.hasAttribute(BAR_AWAY)).toBe(false);
    stop(); raf.mockRestore();
  });
  it("is mounted once in Layout, and the Advanced screener's column names are kept", () => {
    const read = (f: string) => readFileSync(resolve(__dirname, "..", f), "utf8");
    expect(read("components/Layout.tsx")).toMatch(/<StuckBars \/>/);
    expect(read("components/screener/HeadStrip.tsx")).toMatch(/className="sxp-head" aria-hidden="true" data-bar-keep=""/);
  });
});
