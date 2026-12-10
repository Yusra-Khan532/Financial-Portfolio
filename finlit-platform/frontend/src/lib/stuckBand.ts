// Task #625 (from 4.3e of the sector pages): a bar that sticks a few pixels under the site header ("On this page" on Sector Pulse, Sector Rotation and the
// industry pages, the Results view bar) has no fill of its own around its pill or card, so while it is stuck the rows scrolled under it showed through the
// gap above it and round its rounded ends. Once the bar is stuck it gets a class (spx-stuck by default), and its ::before paints a solid band in the
// header's own colour from the header's bottom edge down to the bar's bottom, from the main column's edge to the window's edge. The band is only there
// while the bar is stuck: at rest the page's soft glow shows round the bar as before. The page's CSS reads --stuck-t (gap above the bar),
// --stuck-l / --stuck-r (how far the band reaches left and right of the bar), --stuck-bg and --stuck-sh (the header's background and shadow).
// On a phone, where these bars do not stick, nothing is added.
import { useEffect, type RefObject } from "react";
import { BARS_MOVED } from "./pinnedHead";

/** Is a sticky bar whose box is `r` and whose CSS `top` is `top` stuck now? (At rest it sits lower than its `top`; at the very top of the page it is not.) */
export function isStuck(r: { top: number; bottom: number }, top: number, scrollY: number): boolean {
  return r.top <= top + 0.5 && r.bottom > 0 && scrollY > 0;
}

/** `deps`: when the bar is rendered later than the component that holds the ref (after its data loads), what brings it, so the hook finds it. */
export function useStuckBand(ref: RefObject<HTMLElement | null>, cls = "spx-stuck", deps: unknown[] = []) {
  useEffect(() => {
    const band = ref.current;
    if (!band || typeof window === "undefined") return;
    let raf = 0;
    const one = () => {
      raf = 0;
      const cs = getComputedStyle(band);
      if (cs.position !== "sticky" || !band.getClientRects().length) { if (band.classList.contains(cls)) { band.classList.remove(cls); window.dispatchEvent(new Event(BARS_MOVED)); } return; }
      const r = band.getBoundingClientRect(), stuck = isStuck(r, parseFloat(cs.top) || 0, window.scrollY);
      if (band.classList.contains(cls) !== stuck) { band.classList.toggle(cls, stuck); window.dispatchEvent(new Event(BARS_MOVED)); }
      if (!stuck) return;
      const hd = document.querySelector<HTMLElement>("header.top"), hs = hd ? getComputedStyle(hd) : null, hr = hd?.getBoundingClientRect();
      const main = band.closest(".shell-main") ?? band.closest(".wrap") ?? document.body, mr = main.getBoundingClientRect(), vw = document.documentElement.clientWidth, st = band.style;
      st.setProperty("--stuck-t", `${Math.max(0, Math.round(r.top - (hr && hs && hs.position !== "static" ? hr.bottom : 0)))}px`);
      st.setProperty("--stuck-l", `${Math.max(0, Math.round(r.left - Math.max(0, mr.left)))}px`);
      st.setProperty("--stuck-r", `${Math.max(0, Math.round(vw - r.right))}px`);
      if (hs) { st.setProperty("--stuck-bg", hs.backgroundColor); st.setProperty("--stuck-sh", hs.boxShadow === "none" ? "0 0 0 transparent" : hs.boxShadow); }
    };
    const ask = () => { if (!raf) raf = requestAnimationFrame(one); };
    one();
    addEventListener("scroll", ask, { passive: true }); addEventListener("resize", ask);
    const mo = typeof MutationObserver !== "undefined" ? new MutationObserver(ask) : null;
    mo?.observe(document.documentElement, { attributes: true, attributeFilter: ["data-theme", "class"] });
    return () => { removeEventListener("scroll", ask); removeEventListener("resize", ask); mo?.disconnect(); if (raf) cancelAnimationFrame(raf); band.classList.remove(cls); };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [ref, cls, ...deps]);
}
