// @vitest-environment jsdom
// Task #36: the first-load splash plays to its end before the site shows, once per browser session.
// Task #553: the splash is the new mark (a 2.4 s loop, drawn by 1.6 s); on the landing page the opening animation takes over from it.
import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { INTRO_GRACE_MS, SPLASH_MIN_MS, finishSplash, handOverSplash, splashWait } from "./splash";
import { INTRO_KEY } from "../landing/introState";

const html = readFileSync(resolve(process.cwd(), "index.html"), "utf8");
const css = readFileSync(resolve(process.cwd(), "src/styles/logo-loader.css"), "utf8");

describe("how long the splash holds the page", () => {
  it("waits for what is left of the animation, never less than none", () => {
    expect(splashWait(0)).toBe(SPLASH_MIN_MS);
    expect(splashWait(1200)).toBe(SPLASH_MIN_MS - 1200);
    expect(splashWait(SPLASH_MIN_MS)).toBe(0);
    expect(splashWait(9000)).toBe(0);                                  // a slow site: the mark does not wait any longer
  });
  it("does not wait for people who asked for less motion, or who saw it already this session", () => {
    expect(splashWait(100, { reduced: true })).toBe(0);
    expect(splashWait(100, { seen: true })).toBe(0);
  });
  it("holds the mark until it is drawn (the arrow ends at 66% of the loop) and lets it go before the loop fades it (92%)", () => {
    const loop = Number(/\.ll \{[^}]*--ll-d: ([\d.]+)s/.exec(css)?.[1]) * 1000;
    expect(SPLASH_MIN_MS).toBeGreaterThanOrEqual(0.66 * loop);
    expect(SPLASH_MIN_MS).toBeLessThan(0.92 * loop);
  });
  it("task #553: on the landing page with the opening animation to come, it waits for the animation to take over (the grace is only a safety net)", () => {
    expect(splashWait(100, { intro: true })).toBe(INTRO_GRACE_MS);
    expect(splashWait(100, { intro: true, reduced: true })).toBe(INTRO_GRACE_MS);
    expect(INTRO_GRACE_MS).toBeGreaterThan(SPLASH_MIN_MS);
  });
});

describe("finishSplash", () => {
  beforeEach(() => {
    vi.useFakeTimers(); history.replaceState(null, "", "/markets");
    document.body.innerHTML = '<div id="root"></div><div id="ll-boot"><div class="ll-splash"></div></div>'; sessionStorage.clear();
    document.documentElement.removeAttribute("data-splash"); vi.stubGlobal("matchMedia", () => ({ matches: false }));
  });
  afterEach(() => { vi.useRealTimers(); vi.unstubAllGlobals(); history.replaceState(null, "", "/"); });
  it("keeps the splash until the animation has played, then fades it and removes it, and remembers it for the session", () => {
    finishSplash(500);
    expect(document.getElementById("ll-boot")?.classList.contains("ll-out")).toBe(false);
    vi.advanceTimersByTime(SPLASH_MIN_MS - 500 - 1);
    expect(document.getElementById("ll-boot")?.classList.contains("ll-out")).toBe(false);          // not a moment early
    vi.advanceTimersByTime(2);
    expect(document.getElementById("ll-boot")?.classList.contains("ll-out")).toBe(true);
    expect(sessionStorage.getItem("finlit-splash")).toBe("1");
    vi.advanceTimersByTime(500);
    expect(document.getElementById("ll-boot")).toBeNull();
  });
  it("is safe to call twice and when there is no splash", () => {
    finishSplash(500); finishSplash(500); vi.advanceTimersByTime(10000);
    expect(document.getElementById("ll-boot")).toBeNull();
    expect(() => finishSplash(0)).not.toThrow();
  });
  it("goes straight away for reduced motion", () => {
    vi.stubGlobal("matchMedia", () => ({ matches: true }));
    finishSplash(10); vi.advanceTimersByTime(1);
    expect(document.getElementById("ll-boot")).toBeNull();
  });
  it("task #553: on the landing page the opening animation takes over: the splash does not fade at its usual time, and goes at once when handed over", () => {
    history.replaceState(null, "", "/?splash=1");   // task #926: the animation plays with this only
    finishSplash(500);
    vi.advanceTimersByTime(SPLASH_MIN_MS);
    expect(document.getElementById("ll-boot")?.classList.contains("ll-out")).toBe(false);          // not a fade and then a second animation
    handOverSplash();
    expect(document.getElementById("ll-boot")).toBeNull();
    expect(sessionStorage.getItem("finlit-splash")).toBe("1");
    expect(() => vi.advanceTimersByTime(INTRO_GRACE_MS)).not.toThrow();                            // the safety net finds nothing left to do
  });
  it("task #553: on the landing page without the opening animation (every plain visit since task #926), the splash goes the usual way", () => {
    history.replaceState(null, "", "/");
    sessionStorage.setItem(INTRO_KEY, "1");
    finishSplash(500);
    vi.advanceTimersByTime(SPLASH_MIN_MS - 500 + 1);
    expect(document.getElementById("ll-boot")?.classList.contains("ll-out")).toBe(true);
  });
  it("task #553: if the opening animation never starts, the splash still goes after the grace", () => {
    history.replaceState(null, "", "/");
    finishSplash(500);
    vi.advanceTimersByTime(INTRO_GRACE_MS + 500);
    expect(document.getElementById("ll-boot")).toBeNull();
  });
});

describe("the splash in index.html", () => {
  it("sits beside the app root (React never replaces it) and is hidden at once for a session that saw it", () => {
    expect(html).toContain('<div id="root"></div>');
    expect(html).toMatch(/<div id="ll-boot"><div class="ll-splash">/);
    expect(readFileSync(resolve(process.cwd(), "public/theme-init.js"), "utf8")).toContain('data-splash');
    expect(css).toContain('html[data-splash="seen"] #ll-boot { display: none; }');
  });
  it("is centred on the screen", () => {
    expect(css).toMatch(/\.ll-splash \{[^}]*position: fixed; inset: 0;[^}]*place-items: center/);
  });
});
