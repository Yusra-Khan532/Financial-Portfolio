// Task #553 (point 64): the landing page's opening animation, from the team's developer pack of 6 Dec 2026 (04-opening-animation/opening-animation.html;
// timings as 07-design-source/Splash.dc.html). Mounted by pages/Home.tsx only, so it never plays on another page or on in-app navigation away and back.
//  - Once per browser session (landing/introState.ts), on computers and phones. ?splash=1 plays it again (the pack's switch, for checking).
//  - It lands on the header logo: `.flh-logo` (the shared header of task #553), or, before that header ships, today's `header a.logo`. The logo's
//    box is measured when it starts, on resize and on scroll, so the last frame is the logo at any width (the phone header too).
//  - While it plays <html> carries data-fl-intro="playing" (the Launching soon pop-up waits for it to clear). It covers the page and takes clicks only
//    while it plays (4.7 s), then removes itself. prefers-reduced-motion: a short fade (0.5 s), no flying logo.
//  - It is position: fixed with overflow hidden: no layout shift and no sideways scroll at any width.
import { useLayoutEffect, useRef, useState } from "react";
import { MARK_ARROW, MARK_BOTTOM, MARK_CORNERS, MARK_LEFT, MARK_RIGHT } from "../components/markPaths";
import { handOverSplash } from "../lib/splash";
import { INTRO_ATTR, INTRO_END_EVENT, introPending, markIntroSeen } from "./introState";
import { LOCKUP_FINLIT, LOCKUP_VENTURES, LOCKUP_VIEWBOX } from "./lockupPaths";
import "./opening-animation.css";

/** The whole sequence (the flying logo has faded by 4.7 s); with reduced motion, the fade (0.3 s wait + 0.2 s) and a little room. */
export const INTRO_MS = 4700;
export const INTRO_REDUCED_MS = 600;
/** The header logo is shown again when the flying one has landed on it (the pack's patch went at 4.58 s). */
export const LOGO_BACK_MS = 4580;
/** The animation draws one lockup unit as 0.2995 px (the pack's 1212-unit lockup was 363 px wide), whatever the frame. */
export const LOCKUP_PX = 363 / 1212;
const [, , VB_W, VB_H] = LOCKUP_VIEWBOX.split(" ").map(Number);
/** The lockup as the animation draws it before it flies: its frame at LOCKUP_PX (task #900: 1268 x 372 units, 379.8 x 111.4 px; opening-animation.css
 *  sizes .fli-shift and .fli-l to it). */
export const LOCKUP_W = VB_W * LOCKUP_PX;
export const LOCKUP_H = VB_H * LOCKUP_PX;

/** The header logo to land on: the visible `.flh-logo` (its picture inside, if it has one), else today's header logo. */
export function logoTarget(doc: Document = document): Element | null {
  const visible = (el: Element | null) => !!el && el.getBoundingClientRect().width >= 20;
  for (const el of Array.from(doc.querySelectorAll(".flh-logo"))) {
    const pic = el.querySelector("svg, img");
    if (visible(pic)) return pic;
    if (visible(el)) return el;
  }
  for (const el of Array.from(doc.querySelectorAll("header a.logo"))) {
    const pic = el.querySelector(".lg-mark, svg, img");
    if (visible(pic)) return pic;
    if (visible(el)) return el;
  }
  return null;
}

/** Where the flying lockup ends: the centre of the logo's box, scaled so the lockup fits it (for the lockup, exactly its width and height). */
export function landing(r: { left: number; top: number; width: number; height: number }) {
  return { x: r.left + r.width / 2, y: r.top + r.height / 2, s: Math.min(r.width / LOCKUP_W, r.height / LOCKUP_H) };
}

function reducedMotion(): boolean {
  try { return matchMedia("(prefers-reduced-motion: reduce)").matches; } catch { return false; }
}

export function OpeningAnimation() {
  // decided once, on the first render: a session that has seen it (or another page) never draws it
  const [on, setOn] = useState(() => typeof window !== "undefined" && introPending());
  const [dark] = useState(() => typeof document !== "undefined" && document.documentElement.getAttribute("data-theme") === "dark");
  const fly = useRef<HTMLDivElement>(null);

  useLayoutEffect(() => {
    if (!on) { window.dispatchEvent(new Event(INTRO_END_EVENT)); return; }
    const root = document.documentElement;
    const reduced = reducedMotion();
    markIntroSeen();
    root.setAttribute(INTRO_ATTR, "playing");
    handOverSplash();                                                   // one animation on the landing page, not the splash and then this
    let hidden: HTMLElement | SVGElement | null = null, landed = false;
    const show = () => { if (hidden) { hidden.style.visibility = ""; hidden = null; } };
    const measure = () => {
      const el = fly.current;
      if (!el) return;
      el.style.setProperty("--fli-s0", String(Math.min(1, ((window.innerWidth || 1440) - 56) / LOCKUP_W)));   // narrow phones: start smaller
      const t = logoTarget();
      if (!t) return;
      const g = landing(t.getBoundingClientRect());
      el.style.setProperty("--fli-x", g.x + "px");
      el.style.setProperty("--fli-y", g.y + "px");
      el.style.setProperty("--fli-s", String(g.s));
      // the real logo waits under the flying one, and is shown again once it has landed (the header may swap its logo for another while it loads)
      if (!reduced && !landed && t !== hidden && (t instanceof HTMLElement || t instanceof SVGElement)) { show(); hidden = t; t.style.visibility = "hidden"; }
    };
    measure();
    window.addEventListener("resize", measure);
    window.addEventListener("scroll", measure, { passive: true });
    // and again while it plays, last just before the flight (3.6 s): the header's logo may still change size as its picture and styles load
    const tMeasure = [100, 400, 1200, 2400, 3500].map((ms) => setTimeout(measure, ms));
    const tBack = setTimeout(() => { landed = true; show(); }, LOGO_BACK_MS);
    const tEnd = setTimeout(() => setOn(false), reduced ? INTRO_REDUCED_MS : INTRO_MS);
    return () => {
      tMeasure.forEach(clearTimeout); clearTimeout(tBack); clearTimeout(tEnd);
      window.removeEventListener("resize", measure);
      window.removeEventListener("scroll", measure);
      show();
      root.removeAttribute(INTRO_ATTR);
      window.dispatchEvent(new Event(INTRO_END_EVENT));
    };
  }, [on]);

  if (!on) return null;
  const words = <><path d={LOCKUP_FINLIT} style={{ fill: "var(--fli-t)" }} /><path d={LOCKUP_VENTURES} style={{ fill: "var(--fli-v)" }} /></>;
  return (
    <div className={"fli" + (dark ? " fli-dark" : "")} data-testid="opening-animation">
      <div className="fli-bg" />
      <div className="fli-fly" ref={fly} role="status" aria-live="polite">
        <div className="fli-shift">
          <span className="fli-glow" aria-hidden="true" />
          <svg className="fli-l" viewBox={LOCKUP_VIEWBOX} aria-hidden="true"><polygon className="fli-line" pathLength={1} points={`${MARK_CORNERS.apex} ${MARK_CORNERS.bl} ${MARK_CORNERS.br}`} /><path className="fli-line fli-line2" pathLength={1} d={`M${MARK_CORNERS.bl} L${MARK_CORNERS.inner} L${MARK_CORNERS.br} M${MARK_CORNERS.apex} L${MARK_CORNERS.inner}`} /></svg>
          <svg className="fli-l fli-f fli-f1" viewBox={LOCKUP_VIEWBOX} aria-hidden="true"><polygon style={{ fill: "var(--fli-1)" }} points={MARK_LEFT} /></svg>
          <svg className="fli-l fli-f fli-f3" viewBox={LOCKUP_VIEWBOX} aria-hidden="true"><polygon style={{ fill: "var(--fli-3)" }} points={MARK_RIGHT} /></svg>
          <svg className="fli-l fli-f fli-f2" viewBox={LOCKUP_VIEWBOX} aria-hidden="true"><polygon style={{ fill: "var(--fli-2)" }} points={MARK_BOTTOM} /></svg>
          <svg className="fli-l" viewBox={LOCKUP_VIEWBOX} aria-hidden="true">
            <defs>
              <mask id="fli-m" maskUnits="userSpaceOnUse" x="-60" y="-60" width="560" height="500"><path className="fli-draw" d={TRAIL} pathLength={1} fill="none" stroke="white" strokeWidth="96" /></mask>
              <clipPath id="fli-c"><path d={MARK_ARROW} /></clipPath>
            </defs>
            <path mask="url(#fli-m)" style={{ fill: "var(--fli-a)" }} d={MARK_ARROW} />
            <path className="fli-comet" clipPath="url(#fli-c)" d={TRAIL} pathLength={1} fill="none" style={{ stroke: "var(--ui-fli-comet)" }} strokeWidth="34" strokeLinecap="round" />
          </svg>
          <svg className="fli-l fli-tclip fli-lockup" viewBox={LOCKUP_VIEWBOX} aria-hidden="true">
            <defs>
              <clipPath id="fli-tc">{words}</clipPath>
              <linearGradient id="fli-sg" x1="0" x2="1" y1="0" y2="0"><stop offset="0" stopColor="white" stopOpacity="0" /><stop offset=".5" style={{ stopColor: "var(--fli-sheen)", stopOpacity: 0.95 }} /><stop offset="1" stopColor="white" stopOpacity="0" /></linearGradient>
            </defs>
            <g className="fli-t">{words}</g>
            <g clipPath="url(#fli-tc)"><rect className="fli-sheen" x="0" y={-VB_H} width="260" height={VB_H * 3} style={{ fill: "url(#fli-sg)" }} /></g>
          </svg>
        </div>
        <span className="fli-sr">Loading FinLit</span>
      </div>
    </div>
  );
}

/** The line the arrow is drawn along, from its tail to its head (the pack's). */
const TRAIL = "M4,303 L15,318 L37,336 L57,346 L96,356 L138,357 L166,353 L198,344 L240,325 L269,306 L301,279 L340,232 L371,178 L386,140 L406,84";
