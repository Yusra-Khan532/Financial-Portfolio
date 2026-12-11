// @vitest-environment jsdom
// Task #554 (6 Dec 2026): in "Build your query" the red wavy underline under a misspelled ratio name sat one line too high once the query ran to
// several lines (18-20px too high on line 5). Cause: the underline mirror (.qb-mirror) used 13px text with a 22.1px line height, while typescale.css
// sets every textarea to 16px !important (27.2px lines), so each line drifted 5.1px; the shorter mirror also could not scroll as far as the box.
// These tests pin (1) the mirror copies the textarea's computed metrics, width, scrollbar room and scroll, and (2) the stylesheet itself agrees.
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { afterEach, describe, expect, it, vi } from "vitest";
import { MIRROR_PROPS, scrollbarWidth, syncMirror } from "./mirrorMetrics";

const css = (f: string) => readFileSync(join(process.cwd(), "src/styles", f), "utf8");

function setup(style: string, size = { offsetWidth: 600, clientWidth: 600, offsetHeight: 360, offsetTop: 0, offsetLeft: 0 }) {
  document.body.innerHTML = `<div class="qb-box" style="position:relative"><div class="qb-mirror"></div><textarea id="qb-text" style="${style}"></textarea></div>`;
  const ta = document.getElementById("qb-text") as HTMLTextAreaElement, mirror = document.querySelector(".qb-mirror") as HTMLDivElement;
  for (const [k, v] of Object.entries(size)) Object.defineProperty(ta, k, { configurable: true, get: () => v });
  let top = 0, mtop = 0;
  Object.defineProperty(ta, "scrollTop", { configurable: true, get: () => top, set: (v) => { top = v; } });
  Object.defineProperty(mirror, "scrollTop", { configurable: true, get: () => mtop, set: (v) => { mtop = v; } });
  return { ta, mirror };
}
afterEach(() => { document.body.innerHTML = ""; });

describe("the underline mirror lays text out exactly like the textarea (task #554)", () => {
  it("copies the textarea's font size, line height, family, weight, spacing, padding and wrapping", () => {
    const { ta, mirror } = setup("font-family: 'IBM Plex Mono', monospace; font-size: 16px; font-weight: 500; line-height: 27.2px; letter-spacing: 0.5px; word-spacing: 1px; padding: 14px 14px 30px; white-space: pre-wrap; overflow-wrap: anywhere; word-break: normal; box-sizing: border-box; tab-size: 4");
    mirror.setAttribute("style", "font-size: 13px; line-height: 22.1px; padding: 12px");   // the old, mismatched mirror
    syncMirror(ta, mirror);
    const a = getComputedStyle(ta), b = getComputedStyle(mirror);
    for (const p of MIRROR_PROPS) expect(b.getPropertyValue(p), p).toBe(a.getPropertyValue(p));
    expect(b.fontSize).toBe("16px"); expect(b.lineHeight).toBe("27.2px");
    expect(b.paddingTop).toBe("14px"); expect(b.paddingRight).toBe("14px"); expect(b.paddingBottom).toBe("30px"); expect(b.paddingLeft).toBe("14px");
  });

  it("takes the same box as the textarea (position and size), so lines wrap at the same width", () => {
    const { ta, mirror } = setup("font-size: 16px; padding: 14px", { offsetWidth: 330, clientWidth: 330, offsetHeight: 180, offsetTop: 0, offsetLeft: 0 });
    syncMirror(ta, mirror);
    expect(mirror.style.width).toBe("330px"); expect(mirror.style.height).toBe("180px");
    expect(mirror.style.top).toBe("0px"); expect(mirror.style.left).toBe("0px");
  });

  it("keeps room for the textarea's scrollbar on the right (Windows draws a 15px bar once the box scrolls)", () => {
    const { ta, mirror } = setup("font-size: 16px; padding: 14px; border: 0", { offsetWidth: 600, clientWidth: 585, offsetHeight: 360, offsetTop: 0, offsetLeft: 0 });
    expect(scrollbarWidth(ta)).toBe(15);
    syncMirror(ta, mirror);
    expect(mirror.style.paddingRight).toBe("29px");     // 14px padding + the 15px scrollbar, so the text area inside is 585 - 28 = 557px in both
    expect(mirror.style.paddingLeft).toBe("14px");
  });

  it("no scrollbar (phones, macOS overlay bars): the padding is the textarea's own", () => {
    const { ta, mirror } = setup("font-size: 16px; padding: 12px; border: 0", { offsetWidth: 330, clientWidth: 330, offsetHeight: 180, offsetTop: 0, offsetLeft: 0 });
    expect(scrollbarWidth(ta)).toBe(0);
    syncMirror(ta, mirror);
    expect(mirror.style.paddingRight).toBe("12px");
  });

  it("follows the textarea's scroll position, so the underline stays on its word when the box scrolls", () => {
    const { ta, mirror } = setup("font-size: 16px");
    ta.scrollTop = 65;
    syncMirror(ta, mirror);
    expect(mirror.scrollTop).toBe(65);
    ta.scrollTop = 119;
    syncMirror(ta, mirror);
    expect(mirror.scrollTop).toBe(119);
  });

  it("follows a later change of the textarea's style (a breakpoint, a theme, a stylesheet) on the next sync", () => {
    const { ta, mirror } = setup("font-size: 16px; line-height: 27.2px");
    syncMirror(ta, mirror);
    ta.style.fontSize = "18px"; ta.style.lineHeight = "30.6px";
    syncMirror(ta, mirror);
    expect(mirror.style.fontSize).toBe("18px"); expect(mirror.style.lineHeight).toBe("30.6px");
  });

  it("does not restyle the mirror when nothing changed (typing stays light, task #522)", () => {
    const { ta, mirror } = setup("font-size: 16px");
    syncMirror(ta, mirror);
    const spy = vi.spyOn(mirror.style, "setProperty");
    syncMirror(ta, mirror);
    expect(spy).not.toHaveBeenCalled();
  });
});

describe("the stylesheet agrees with the site-wide textarea size (task #554)", () => {
  it("typescale.css sets every textarea to 16px, and every query-box rule gives the mirror the same font as the textarea", () => {
    expect(css("typescale.css")).toMatch(/select, textarea \{ font-size: var\(--fs-16\) !important; \}/);
    const qb = css("qbuilder.css");
    const rules = [...qb.matchAll(/([^{}]*\.qb-box textarea[^{}]*)\{([^}]*)\}/g)];
    const withFont = rules.filter(([, , body]) => /\bfont(-size)?\s*:/.test(body));
    expect(withFont.length).toBeGreaterThanOrEqual(3);   // the base rule, the phone rule and the .qbv rule
    for (const [, sel, body] of withFont) {
      expect(sel, sel).toMatch(/\.qb-mirror/);                                      // one rule styles both, so they cannot differ
      const size = body.match(/font:\s*\d+\s+(var\(--fs-\d+\))|font-size:\s*(var\(--fs-\d+\))/);
      expect(size?.[1] ?? size?.[2], sel).toBe("var(--fs-16)");                     // the old 13px and 14px mirror sizes are gone
    }
  });

  it("in dark the textarea stays see-through over the mirror (theme.css gives every textarea a solid --s2, which hid every underline), and the mirror under it paints that --s2 so the box looks the same", () => {
    expect(css("theme.css")).toMatch(/:root:not\(\[data-theme="light"\]\) textarea \{ background-color: var\(--s2\);/);
    const qb = css("qbuilder.css");
    expect(qb).toMatch(/:root:not\(\[data-theme="light"\]\) \.qb-box textarea \{ background-color: transparent; \}/);   // (0,3,1) beats theme.css's (0,2,1)
    expect(qb).toMatch(/:root:not\(\[data-theme="light"\]\) \.qb-mirror \{ background-color: var\(--s2\); border-radius: var\(--r-ctl\); \}/);
  });
});
