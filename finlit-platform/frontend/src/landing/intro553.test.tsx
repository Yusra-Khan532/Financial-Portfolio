// @vitest-environment jsdom
// Task #553 (the team's developer pack of 6 Dec 2026): the landing page's opening animation (point 64, README check 73) and the Launching soon pop-up
// (point 65, README check 79). Several of these would have caught the states the team asked to change: the animation playing twice in a session,
// the pop-up showing during the animation or the clip player or twice in a visit, the pop-up sitting on the phone bottom bar, and reduced motion
// getting the whole flight instead of a short fade.
import { readFileSync, readdirSync, statSync } from "node:fs";
import { join, resolve } from "node:path";
import { act, cleanup, fireEvent, render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { INTRO_MS, INTRO_REDUCED_MS, LOCKUP_H, LOCKUP_W, LOGO_BACK_MS, OpeningAnimation, landing } from "./OpeningAnimation";
import { LAUNCH_BODY, LAUNCH_KEY, LAUNCH_MS, LAUNCH_OUT_MS, LaunchSoon } from "./LaunchSoon";
import { INTRO_KEY, introPending, onLanding } from "./introState";
import { LOCKUP_FINLIT, LOCKUP_VENTURES, LOCKUP_VIEWBOX } from "./lockupPaths";
import { MARK_ARROW, MARK_BOTTOM, MARK_LEFT, MARK_RIGHT } from "../components/markPaths";
import { lockupWidth } from "../components/brandLogo";

const FE = process.cwd();
const read = (p: string) => readFileSync(resolve(FE, p), "utf8");
const html = document.documentElement;
const introCss = read("src/landing/opening-animation.css"), popCss = read("src/landing/launch-soon.css");

let media: Record<string, boolean> = {};
function stubMedia() {
  vi.stubGlobal("matchMedia", (q: string) => ({ matches: !!media[q], media: q, addEventListener() {}, removeEventListener() {} }));
}
function rect(el: Element, r: { left: number; top: number; width: number; height: number }) {
  el.getBoundingClientRect = () => ({ ...r, right: r.left + r.width, bottom: r.top + r.height, x: r.left, y: r.top, toJSON() {} }) as DOMRect;
}
/** The header as the new shared header draws it: a .flh-logo link with the lockup (task #900: 129.5 x 38 at 24 px from the left, in a 65 px bar). */
function newHeader() {
  document.body.insertAdjacentHTML("afterbegin", `<header id="h"><a class="flh-logo" href="/"><svg viewBox="${LOCKUP_VIEWBOX}"></svg></a></header>`);
  const svg = document.querySelector(".flh-logo svg")!;
  rect(svg, { left: 24, top: 13.5, width: lockupWidth(38), height: 38 });
  return svg as SVGElement;
}
/** Today's header (before the new one ships): header a.logo with the .lg-mark picture. */
function oldHeader() {
  document.body.insertAdjacentHTML("afterbegin", '<header id="o"><a class="logo" href="/"><span class="lg-mark"></span></a></header>');
  const m = document.querySelector("header a.logo .lg-mark")!;
  rect(m, { left: 16, top: 5, width: 86, height: 52 });
  return m as HTMLElement;
}
const fly = () => document.querySelector<HTMLElement>(".fli-fly");
// jsdom has no PointerEvent: without it a test event loses its pointerType (mouse or touch), which the pop-up's pause depends on
if (!("PointerEvent" in window)) {
  class PointerEventStub extends MouseEvent { pointerType: string; constructor(type: string, init: PointerEventInit = {}) { super(type, init); this.pointerType = init.pointerType ?? ""; } }
  (window as unknown as { PointerEvent: unknown }).PointerEvent = PointerEventStub;
}

beforeEach(() => {
  vi.useFakeTimers(); media = {}; stubMedia(); sessionStorage.clear(); history.replaceState(null, "", "/");
  html.removeAttribute("data-fl-intro"); html.removeAttribute("data-fl-player"); html.removeAttribute("data-theme");
  Object.defineProperty(window, "scrollY", { value: 0, configurable: true, writable: true });
});
afterEach(() => { cleanup(); document.body.innerHTML = ""; vi.useRealTimers(); vi.unstubAllGlobals(); history.replaceState(null, "", "/"); });

describe("point 64: the opening animation (task #926: on the landing page with ?splash=1 only; a plain visit opens at once)", () => {
  beforeEach(() => { history.replaceState(null, "", "/?splash=1"); });

  it("task #926: a first visit without ?splash=1 opens the page at once: no animation, no waiting", () => {
    history.replaceState(null, "", "/");
    newHeader();
    render(<OpeningAnimation />);
    expect(introPending()).toBe(false);
    expect(screen.queryByTestId("opening-animation")).toBeNull();
    expect(html.hasAttribute("data-fl-intro")).toBe(false);
  });

  it("plays on the landing page when asked for: covers the page, marks <html> while it plays, takes over from the first-load splash, then removes itself", () => {
    document.body.insertAdjacentHTML("beforeend", '<div id="ll-boot"></div>');
    newHeader();
    render(<OpeningAnimation />);
    expect(screen.getByTestId("opening-animation")).toBeTruthy();
    expect(html.getAttribute("data-fl-intro")).toBe("playing");
    expect(document.getElementById("ll-boot")).toBeNull();                       // one animation, not the splash and then this
    expect(sessionStorage.getItem(INTRO_KEY)).toBe("1");
    expect(screen.getByRole("status").textContent).toBe("Loading FinLit");
    act(() => { vi.advanceTimersByTime(INTRO_MS - 1); });
    expect(screen.queryByTestId("opening-animation")).toBeTruthy();              // never cut short
    act(() => { vi.advanceTimersByTime(1); });
    expect(screen.queryByTestId("opening-animation")).toBeNull();                // and never longer than the animation
    expect(html.hasAttribute("data-fl-intro")).toBe(false);
  });

  it("does not play again on a reload in the same session (it would have played every time)", () => {
    newHeader();
    const first = render(<OpeningAnimation />);
    act(() => { vi.advanceTimersByTime(INTRO_MS); });
    first.unmount();
    history.replaceState(null, "", "/");
    render(<OpeningAnimation />);                                                  // the reload: the page mounts again, same session
    expect(screen.queryByTestId("opening-animation")).toBeNull();
    expect(html.hasAttribute("data-fl-intro")).toBe(false);
    history.replaceState(null, "", "/?splash=1");                                  // the pack's switch to see it again
    expect(introPending()).toBe(true);
  });

  it("plays on the landing page only", () => {
    expect(onLanding("/")).toBe(true);
    expect(onLanding("/markets")).toBe(false);
    history.replaceState(null, "", "/research");
    render(<OpeningAnimation />);
    expect(screen.queryByTestId("opening-animation")).toBeNull();
    const users = (dir: string, out: string[] = []): string[] => {
      for (const n of readdirSync(dir)) { const p = join(dir, n); if (statSync(p).isDirectory()) users(p, out); else if (/\.tsx?$/.test(n) && !/\.test\./.test(n)) out.push(p); }
      return out;
    };
    const mounts = users(resolve(FE, "src")).filter((p) => /<OpeningAnimation \/>|<LaunchSoon /.test(readFileSync(p, "utf8")));
    expect(mounts.map((p) => p.slice(FE.length + 1))).toEqual(["src/pages/Home.tsx"]);
    expect(read("src/pages/Home.tsx")).toMatch(/<OpeningAnimation \/><\/>/);     // and the Launching soon pop-up is mounted nowhere: nothing opens by itself (task #961, fix 15)
  });

  it("lands exactly on the header logo .flh-logo: its centre, scaled to its width (the lockup is 379.8 x 111.4 when it starts)", () => {
    const logo = newHeader();
    render(<OpeningAnimation />);
    const f = fly()!;
    expect(f.style.getPropertyValue("--fli-x")).toBe("88.75px");                  // 24 + 129.5 / 2
    expect(f.style.getPropertyValue("--fli-y")).toBe("32.5px");                   // 13.5 + 38 / 2
    const s = Number(f.style.getPropertyValue("--fli-s"));
    expect(LOCKUP_W * s).toBeCloseTo(lockupWidth(38), 1);
    expect(Math.abs(LOCKUP_H * s - 38)).toBeLessThan(0.5);
    expect(logo.style.visibility).toBe("hidden");                                  // the real logo waits under the flying one
    act(() => { vi.advanceTimersByTime(LOGO_BACK_MS); });
    expect(logo.style.visibility).toBe("");                                        // and is back the moment it has landed
  });

  it("re-measures on resize (the phone header) and starts small enough for a 390 px phone", () => {
    const logo = newHeader();
    Object.defineProperty(window, "innerWidth", { value: 390, configurable: true });
    render(<OpeningAnimation />);
    expect(Number(fly()!.style.getPropertyValue("--fli-s0"))).toBeCloseTo((390 - 56) / LOCKUP_W, 4);
    rect(logo, { left: 12, top: 12, width: lockupWidth(32), height: 32 });        // the phone lockup, 32 px high
    act(() => { window.dispatchEvent(new Event("resize")); });
    expect(fly()!.style.getPropertyValue("--fli-x")).toBe(`${12 + lockupWidth(32) / 2}px`);
    expect(fly()!.style.getPropertyValue("--fli-y")).toBe("28px");
    Object.defineProperty(window, "innerWidth", { value: 1024, configurable: true });
  });

  it("measures again while it plays (last just before the flight), so a header logo that changes after the page mounts is still where it lands", () => {
    const old = oldHeader();
    render(<OpeningAnimation />);
    expect(fly()!.style.getPropertyValue("--fli-x")).toBe("59px");
    expect(old.style.visibility).toBe("hidden");
    const logo = newHeader();                                                      // the header's logo is swapped for the lockup after mount
    act(() => { vi.advanceTimersByTime(3500); });
    expect(fly()!.style.getPropertyValue("--fli-x")).toBe("88.75px");
    expect(logo.style.visibility).toBe("hidden");
    expect(old.style.visibility).toBe("");                                         // never left hidden
    act(() => { vi.advanceTimersByTime(LOGO_BACK_MS - 3500); });
    expect(logo.style.visibility).toBe("");
  });

  it("before the new header ships it lands on today's header logo; once .flh-logo exists it lands there", () => {
    oldHeader();
    const a = render(<OpeningAnimation />);
    expect(fly()!.style.getPropertyValue("--fli-x")).toBe("59px");                // 16 + 86 / 2
    const g = landing({ left: 16, top: 5, width: 86, height: 52 });
    expect(Math.min(LOCKUP_W * g.s, 86)).toBeCloseTo(86, 5);                       // fits inside the old logo's box
    a.unmount(); sessionStorage.clear();
    newHeader();
    render(<OpeningAnimation />);
    expect(fly()!.style.getPropertyValue("--fli-x")).toBe("88.75px");
  });

  it("with reduced motion it is a short fade: no flying logo, over in 0.6 s, and the header logo is never hidden (it played the whole 4.7 s flight before)", () => {
    media["(prefers-reduced-motion: reduce)"] = true;
    const logo = newHeader();
    render(<OpeningAnimation />);
    expect(logo.style.visibility).toBe("");
    act(() => { vi.advanceTimersByTime(INTRO_REDUCED_MS); });
    expect(screen.queryByTestId("opening-animation")).toBeNull();
    expect(html.hasAttribute("data-fl-intro")).toBe(false);
    const reduced = introCss.slice(introCss.indexOf("@media (prefers-reduced-motion: reduce)"));
    expect(reduced).toContain(".fli > .fli-bg { animation: fli-out .2s ease .3s forwards !important; }");   // !important: finlit.css stops every animation with reduced motion
    expect(reduced).toMatch(/\.fli-fly \{ display: none; \}/);
    expect(introCss).not.toMatch(/\.fli \.fli|#fl-splash #fl-splash/);              // the standalone file's doubled selector that never matched
  });

  it("uses the pack's timings and theme colours, and cannot shift the layout or scroll sideways", () => {
    expect(introCss).toMatch(/\.fli \{ position: fixed; inset: 0;[^}]*overflow: hidden; pointer-events: auto;/);
    expect(introCss).toContain("animation: fli-fly 1s cubic-bezier(.7, 0, .2, 1) 3.6s forwards, fli-out .08s linear 4.62s forwards");
    expect(introCss).toContain("fli-out .85s cubic-bezier(.4, 0, .2, 1) 3.7s forwards");
    expect(introCss).toContain("fli-shift .9s cubic-bezier(.16, 1, .3, 1) 2s forwards");
    expect(introCss).toContain("fli-text .9s cubic-bezier(.16, 1, .3, 1) 2.05s forwards");
    expect(INTRO_MS).toBe(4700);
    html.setAttribute("data-theme", "dark");
    render(<OpeningAnimation />);
    expect(document.querySelector(".fli")!.classList.contains("fli-dark")).toBe(true);
  });

  it("draws the lockup from the pack's own outlines (light and dark files), so the last frame is the header logo shape for shape", () => {
    for (const t of ["light", "dark"]) {
      const svg = read(`public/brand/finlit-lockup-${t}.svg`);
      expect(svg).toContain(`viewBox="${LOCKUP_VIEWBOX}"`);
      for (const d of [LOCKUP_FINLIT, LOCKUP_VENTURES, MARK_ARROW]) expect(svg).toContain(`d="${d}"`);
      for (const p of [MARK_LEFT, MARK_RIGHT, MARK_BOTTOM]) expect(svg).toContain(`points="${p}"`);
    }
    render(<OpeningAnimation />);
    expect(document.querySelectorAll(".fli text").length).toBe(0);               // no live text that depends on a font
  });
});

function scrollTo(y: number) {
  (window as unknown as { scrollY: number }).scrollY = y;
  act(() => { fireEvent.scroll(document); });
}
const pop = (signedIn = false) => render(<MemoryRouter><LaunchSoon signedIn={signedIn} /></MemoryRouter>);
const card = () => document.querySelector<HTMLElement>(".fls-card");

describe("point 65: the Launching soon pop-up", () => {
  it("shows on the first scroll past 60 px, once per visit", () => {
    pop();
    scrollTo(40);
    expect(card()).toBeNull();
    scrollTo(200);
    expect(card()).toBeTruthy();
    expect(sessionStorage.getItem(LAUNCH_KEY)).toBe("1");
    expect(card()!.getAttribute("role")).toBe("status");
    act(() => { fireEvent.keyDown(document, { key: "Escape" }); vi.advanceTimersByTime(LAUNCH_OUT_MS); });
    expect(card()).toBeNull();
    scrollTo(900);
    expect(card()).toBeNull();                                                     // not again on the page
    cleanup();
    pop();                                                                         // nor on a reload in the same visit
    scrollTo(1200);
    expect(card()).toBeNull();
  });

  it("never shows while the opening animation plays: it waits, and comes once the animation has finished", async () => {
    history.replaceState(null, "", "/?splash=1");
    newHeader();
    render(<><OpeningAnimation /><MemoryRouter><LaunchSoon /></MemoryRouter></>);
    expect(html.getAttribute("data-fl-intro")).toBe("playing");
    scrollTo(300);
    expect(card()).toBeNull();
    act(() => { vi.advanceTimersByTime(INTRO_MS - 10); });
    expect(card()).toBeNull();
    await act(async () => { vi.advanceTimersByTime(10); });                        // the attribute clears: the waiting scroll counts now
    expect(html.hasAttribute("data-fl-intro")).toBe(false);
    expect(card()).toBeTruthy();
  });

  it("never shows while the clip player is open, and comes when it closes", async () => {
    pop();
    html.setAttribute("data-fl-player", "open");
    scrollTo(300);
    expect(card()).toBeNull();
    await act(async () => { html.removeAttribute("data-fl-player"); });
    expect(card()).toBeTruthy();
  });

  it("stays 8 s, pauses while the mouse is on it (not a touch), then leaves", () => {
    pop();
    scrollTo(300);
    act(() => { vi.advanceTimersByTime(2000); });
    fireEvent.pointerOver(card()!, { pointerType: "touch" });
    expect(card()!.classList.contains("fls-paused")).toBe(false);
    fireEvent.pointerOut(card()!, { pointerType: "touch" });
    fireEvent.pointerOver(card()!, { pointerType: "mouse" });
    expect(card()!.classList.contains("fls-paused")).toBe(true);
    act(() => { vi.advanceTimersByTime(20000); });
    expect(card()!.classList.contains("fls-out")).toBe(false);                     // paused
    fireEvent.pointerOut(card()!, { pointerType: "mouse" });
    act(() => { vi.advanceTimersByTime(LAUNCH_MS + 400 - 2000 - 1); });
    expect(card()!.classList.contains("fls-out")).toBe(false);
    act(() => { vi.advanceTimersByTime(1); });
    expect(card()!.classList.contains("fls-out")).toBe(true);
    act(() => { vi.advanceTimersByTime(LAUNCH_OUT_MS); });
    expect(card()).toBeNull();
    expect(popCss).toMatch(/animation: fls-time var\(--fls-dur, 8s\) linear \.4s both/);
    expect(popCss).toContain(".fls-card.fls-paused .fls-bar i, .fls-card:focus-within .fls-bar i { animation-play-state: paused; }");
  });

  it("closes with × and with Esc, and focus that was in it goes back to where it came from", () => {
    document.body.insertAdjacentHTML("beforeend", '<button id="before">before</button>');
    pop();
    scrollTo(300);
    const before = document.getElementById("before")!;
    before.focus();
    const x = screen.getByRole("button", { name: "Close" });
    act(() => { x.focus(); });
    fireEvent.focus(x, { relatedTarget: before });
    act(() => { fireEvent.click(x); });
    expect(card()!.classList.contains("fls-out")).toBe(true);
    expect(document.activeElement).toBe(before);
  });

  it("visitors get Start free (sign-up); members get Got it, which only closes", () => {
    const v = pop();
    scrollTo(300);
    expect(screen.getByRole("link", { name: /Start free/ }).getAttribute("href")).toBe("/login?mode=signup");
    v.unmount(); sessionStorage.clear(); cleanup();
    pop(true);
    scrollTo(300);
    act(() => { fireEvent.click(screen.getByRole("button", { name: /Got it/ })); });
    expect(card()!.classList.contains("fls-out")).toBe(true);
  });

  it("on a phone (760 px and below) it sits 84 px from the bottom, above the bottom bar, in the phone layout", () => {
    media["(max-width: 760px)"] = true;
    pop();
    scrollTo(300);
    expect(card()!.classList.contains("fls-ph")).toBe(true);
    expect(popCss).toMatch(/@media \(max-width: 760px\) \{ \.fls \{ bottom: 84px; width: calc\(100vw - 24px\); \} \}/);
    expect(popCss).toMatch(/^\.fls \{ position: fixed; left: 50%; bottom: 28px;[^}]*width: min\(640px, calc\(100vw - 32px\)\)/m);
  });

  it("describes, never advises, and names no price; it only runs while paid prices are hidden (SHOW_PRICES false)", () => {
    pop();
    scrollTo(300);
    const text = card()!.textContent ?? "";
    expect(text).toContain("Launching soon");
    expect(text).toContain("The full FinLit is almost here");
    expect(text).toContain(LAUNCH_BODY);
    expect(text).not.toMatch(/₹|\d+\s*\/\s*mo|buy|sell|hold|target|best/i);
    expect(read("src/landing/LaunchSoon.tsx")).toMatch(/import \{ SHOW_PRICES \} from "\.\.\/lib\/config";[\s\S]*if \(SHOW_PRICES \|\| launchSeen\(\)\) return;/);
    expect(read("src/lib/config.ts")).toContain("export const SHOW_PRICES: boolean = false;");
  });

  it("reduced motion: a plain fade, no rise, sheen, float or ping", () => {
    const reduced = popCss.slice(popCss.indexOf("@media (prefers-reduced-motion: reduce)"));
    expect(reduced).toContain(".fls .fls-card { animation: fls-fade .25s ease both !important; }");   // !important: finlit.css stops every animation with reduced motion
    expect(reduced).toContain(".fls-card::before, .fls-mark svg, .fls-dot::after { animation: none; }");
  });
});
