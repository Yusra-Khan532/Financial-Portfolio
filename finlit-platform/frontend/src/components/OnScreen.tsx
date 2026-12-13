// Task #660 (SW-30): mounted once in Layout. Every menu, tip, list box, non-modal dialog or note that floats is put on screen as it opens (lib/onScreen.ts),
// again over its first frames (a component may place itself just after it mounts), and on scroll and resize while it is open.
import { useEffect } from "react";
import { FLOATS, floating, keepOnScreen } from "../lib/onScreen";

const frame = (cb: () => void): number => (typeof requestAnimationFrame === "function" ? requestAnimationFrame(cb) : (setTimeout(cb, 16) as unknown as number));
const drop = (h: number) => { if (typeof cancelAnimationFrame === "function") cancelAnimationFrame(h); else clearTimeout(h); };

export function OnScreen() {
  useEffect(() => {
    if (typeof MutationObserver === "undefined") return;
    let raf = 0, settle = 0, left = 0, scan = true, open: HTMLElement[] = [];
    // after a change, look for what is open; on scroll and resize, fit only those
    const fitAll = () => {
      raf = 0;
      if (scan) { open = [...document.querySelectorAll<HTMLElement>(FLOATS)].filter(floating); scan = false; }
      open = open.filter((el) => el.isConnected);
      open.forEach((el) => keepOnScreen(el));
      if (left > 0) { left -= 1; raf = frame(fitAll); }
    };
    const ask = (frames = 0, look = false) => { left = Math.max(left, frames); scan = scan || look; if (!raf) raf = frame(fitAll); };
    // something opened or closed: fit now and over the next frames (and once more after a short wait, for menus that animate in)
    const mo = new MutationObserver(() => { ask(6, true); clearTimeout(settle); settle = window.setTimeout(() => ask(0, true), 200); });
    mo.observe(document.body, { childList: true, subtree: true, attributes: true, attributeFilter: ["open", "hidden", "aria-expanded"] });
    const onMove = () => ask();
    window.addEventListener("scroll", onMove, { passive: true, capture: true });
    window.addEventListener("resize", onMove);
    return () => { mo.disconnect(); if (raf) drop(raf); clearTimeout(settle); window.removeEventListener("scroll", onMove, { capture: true }); window.removeEventListener("resize", onMove); };
  }, []);
  return null;
}
