// Task #660 (team add-on, 2): a drop-down panel that opens under its button stops at the bottom of the screen; its list scrolls inside and its
// footer (Clear · Done) stays in view. The panel's height is the room between its top and the screen's bottom edge, worked out again on scroll
// and resize. On opening, the page first moves up so the whole panel fits when it can (never taking its button under the sticky bars), and at
// least ROOM pixels when it cannot. A panel that is a bottom sheet on a phone (position: fixed, its own max-height in the stylesheet) is left alone.
import { useLayoutEffect, type RefObject } from "react";

export const ROOM = 360, GAP = 12, KEEP_TOP = 140;

/** The height a panel whose top is at `top` may take on a screen `screenH` tall. */
export const fitHeight = (top: number, screenH: number): number => Math.max(160, Math.floor(screenH - top - GAP));

/** How far to scroll the page so a panel at `top`, `natural` pixels tall, fits below its button (ROOM pixels at least), never taking its button
 *  above KEEP_TOP (the sticky bars). */
export const lift = (top: number, btnTop: number, screenH: number, natural = ROOM): number =>
  Math.max(0, Math.min(Math.max(ROOM, natural) - (screenH - top - GAP), btnTop - KEEP_TOP));

export function useFitBelow(open: boolean, panel: RefObject<HTMLElement | null>, btn?: RefObject<HTMLElement | null>): void {
  useLayoutEffect(() => {
    if (!open) return;
    const fit = () => {
      const el = panel.current; if (!el) return;
      if (getComputedStyle(el).position === "fixed") { el.style.maxHeight = ""; return; }
      el.style.maxHeight = fitHeight(el.getBoundingClientRect().top, window.innerHeight) + "px";
    };
    const el = panel.current, b = btn?.current;
    if (el && b && getComputedStyle(el).position !== "fixed") {
      const up = lift(el.getBoundingClientRect().top, b.getBoundingClientRect().top, window.innerHeight, el.scrollHeight);
      if (up > 0) window.scrollBy({ top: up });
    }
    fit();
    addEventListener("scroll", fit, { passive: true }); addEventListener("resize", fit);
    return () => { removeEventListener("scroll", fit); removeEventListener("resize", fit); };
  }, [open, panel, btn]);
}
