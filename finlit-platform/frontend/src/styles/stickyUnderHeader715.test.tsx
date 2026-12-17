// @vitest-environment jsdom
// Task #715 reopen (Pranjal Jain, 14 Dec 2026): "the sticky tab bar (From presentations · Themes · What changed · Sectors · All companies · From calls ·
// Earnings calls) shows ON TOP of the open top-menu dropdown (Research, Markets etc.) and cuts through it." Site rule from the note: the header and its
// menus above every page bar; page sticky bars (tab, step, section bars) at 30 or under; pop-ups and modals above.
// Found on the live site (16 Dec 2026, every route scanned with each top menu open after scrolling): /discover (the tab bar at 40, the header's own
// layer, later on the page) and the "My portfolio" menu on /etfs and /ipo/all (the shared pinned table header, lib/pinnedTable.ts, was put on <body> at
// 30, above the site root #root, which is its own layer at 1 and holds the header).
import { cleanup } from "@testing-library/react";
import { readFileSync, readdirSync, statSync } from "node:fs";
import { join, relative } from "node:path";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { PIN_ATTR, PIN_COPY, pinTable } from "../lib/pinnedTable";

const SRC = join(__dirname, "..");
const HEADER_LAYER = 40;   // --z-header (overlay.css); the header's menus are inside it
const cssFiles = (dir: string): string[] => readdirSync(dir).flatMap((n) => { const p = join(dir, n); return statSync(p).isDirectory() ? cssFiles(p) : p.endsWith(".css") ? [p] : []; });
const read = (rel: string) => readFileSync(join(SRC, rel), "utf8").replace(/\/\*[\s\S]*?\*\//g, "");
const zIn = (body: string) => { const m = /z-index:\s*([^;]+)/.exec(body); if (!m) return null; const n = /(-?\d+)\s*\)?\s*$/.exec(m[1].trim()); return m[1].includes("calc(") ? null : n ? +n[1] : null; };

describe("task #715 reopen: page sticky bars stay under the header and its menus", () => {
  it("the Discover tab bar and the sector pages' section bar are at 30", () => {
    expect(read("styles/discover715.css")).toMatch(/\.d715 \.d7-tabs \{[^}]*position: sticky;[^}]*z-index: 30;/);
    expect(read("styles/sector-pages.css")).toMatch(/\.sx-nav \{[^}]*position: sticky;[^}]*z-index: 30;/);
  });

  it("no sticky rule anywhere sits on or above the header's layer (the header itself excepted)", () => {
    expect(read("styles/overlay.css")).toMatch(new RegExp(`--z-header: ${HEADER_LAYER};`));
    const over: string[] = [];
    for (const f of cssFiles(SRC)) {
      const rel = relative(SRC, f).replace(/\\/g, "/");
      if (rel.startsWith("stress/")) continue;   // Stress Lab's own styles; its .refbar is not drawn by any component
      const css = readFileSync(f, "utf8").replace(/\/\*[\s\S]*?\*\//g, "");
      for (const m of css.matchAll(/([^{}]+)\{([^{}]*)\}/g)) {
        const [sel, body] = [m[1].trim(), m[2]];
        if (!/position:\s*sticky/.test(body) || /(^|,)\s*\.flh\s*$/.test(sel)) continue;
        const z = zIn(body);
        if (z !== null && z >= HEADER_LAYER) over.push(`${rel}: ${sel} (z-index ${z})`);
      }
    }
    expect(over).toEqual([]);
  });
});

describe("task #715 reopen: the pinned table header copy stays in its table's layer", () => {
  const rect = (top: number, h: number, left = 100, width = 800) => ({ top, bottom: top + h, left, right: left + width, width, height: h, x: left, y: top, toJSON: () => ({}) }) as DOMRect;
  beforeEach(() => {
    vi.stubGlobal("requestAnimationFrame", (cb: FrameRequestCallback) => { cb(0); return 0; });
    vi.stubGlobal("cancelAnimationFrame", () => {});
    Object.defineProperty(window, "innerHeight", { configurable: true, value: 900 });
  });
  afterEach(() => { cleanup(); document.body.innerHTML = ""; vi.unstubAllGlobals(); delete (document as { elementsFromPoint?: unknown }).elementsFromPoint; });

  function scrolledTable(host: HTMLElement): HTMLTableElement {
    const box = document.createElement("div");
    box.innerHTML = `<table class="xt" ${PIN_ATTR}><thead><tr><th>Name</th><th>Value</th></tr></thead>
      <tbody>${Array.from({ length: 20 }, (_, i) => `<tr><td>n${i}</td><td>${i}</td></tr>`).join("")}</tbody></table>`;
    host.append(box);
    const t = box.querySelector("table")!;
    Object.defineProperty(t, "offsetParent", { configurable: true, get: () => document.body });
    t.getBoundingClientRect = () => rect(-300, 1000);
    t.tHead!.getBoundingClientRect = () => rect(-300, 40);
    box.getBoundingClientRect = () => rect(-300, 1000);
    Object.defineProperty(box, "clientWidth", { configurable: true, value: 800 });
    Object.defineProperty(box, "clientHeight", { configurable: true, value: 1000 });
    (document as { elementsFromPoint: (x: number, y: number) => Element[] }).elementsFromPoint = () => [t.tBodies[0].rows[9].cells[0], document.body];
    return t;
  }

  it("a table inside the site root (#root, where the header is) gets its copy inside #root, so the header's menus stay above it", () => {
    const root = document.createElement("div"); root.id = "root"; document.body.append(root);
    root.getBoundingClientRect = () => rect(-300, 5000, 0, 1440);   // the page's own box (jsdom draws nothing, so its size is given)
    Object.defineProperty(root, "clientWidth", { configurable: true, value: 1440 });
    Object.defineProperty(root, "clientHeight", { configurable: true, value: 5000 });
    const stop = pinTable(scrolledTable(root));
    const copy = document.querySelector<HTMLElement>(`[${PIN_COPY}]`);
    expect(copy).not.toBeNull();
    expect(copy!.parentElement).toBe(root);
    expect(+copy!.style.zIndex).toBeLessThan(HEADER_LAYER);
    stop();
  });

  it("a table drawn outside #root (a dialog on <body>) keeps its copy on <body>, as before", () => {
    const stop = pinTable(scrolledTable(document.body));
    const copy = document.querySelector<HTMLElement>(`[${PIN_COPY}]`);
    expect(copy).not.toBeNull();
    expect(copy!.parentElement).toBe(document.body);
    stop();
  });
});
