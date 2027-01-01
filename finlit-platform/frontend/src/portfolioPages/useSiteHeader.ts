// Tasks #929 and #957: how much of the site's header stays on top, for what sticks under it on the portfolio pages and the report: a ref in px, and --pf-hb on <html> for their styles.
import { useLayoutEffect, useRef } from "react";
import { BARS_MOVED, BAR_AWAY } from "../lib/stuckBars";
import { headerBottom } from "../portfolio/pack/PageTop";

export function useSiteHeader() {
  const h = useRef(0);
  useLayoutEffect(() => {
    const hd = document.querySelector<HTMLElement>("header.top");
    // on a phone the header scrolls away or stays, and the site's row of section chips (.ma-hub) sticks under it: what counts is how much stays on top
    const hub = document.querySelector<HTMLElement>(".ma-hub");
    const set = () => { const fixed = hd && /sticky|fixed/.test(getComputedStyle(hd).position); h.current = hd && fixed ? Math.max(0, Math.round(headerBottom(hd, hub?.hasAttribute(BAR_AWAY) ? null : hub))) : 0; document.documentElement.style.setProperty("--pf-hb", `${h.current}px`); };
    set(); addEventListener("resize", set); addEventListener(BARS_MOVED, set);   // the row slides away on the way down (lib/stuckBars.ts)
    const ro = typeof ResizeObserver !== "undefined" && hd ? new ResizeObserver(set) : null; if (hd) ro?.observe(hd); if (hub) ro?.observe(hub);
    return () => { removeEventListener("resize", set); removeEventListener(BARS_MOVED, set); ro?.disconnect(); document.documentElement.style.removeProperty("--pf-hb"); };
  }, []);
  return h;
}
