// Where the header's bar really stands. On the Dashboard, the Markets pages and the sector pages the moving market strip (components/Tape) lies over the bar
// until the page scrolls, and a banner can stand between the bar and the page. The menus hang from the bar's real place, so they end at the foot of the
// window there too and never lie over the bar (task #937, 1 Jan 2027: the side menu ended 34 px under the window on those pages).
import { useLayoutEffect, type RefObject } from "react";

/** The bar's own height with its line: --shell-top-h in styles/sidebar.css. */
export const BAR_H = 65;

/** Keeps two lengths on each element given: --nv-down, how far the bar stands below its place at the top of the window, and --nv-dock, how far the docked
 *  side menu in it does (the menu's column is display: contents and has no place of its own, so the menu itself is measured: it is sticky, its top is
 *  always the true one). Both are 0px once the page has scrolled, and always on a page with nothing over the bar. They are set on the
 *  menus' own elements, not on the page, so a scroll never restyles the page. */
export function useBarDown(refs: RefObject<HTMLElement | null>[], deps: unknown[] = []) {
  useLayoutEffect(() => {
    const put = (el: HTMLElement, name: string, edge: number) => {
      const v = Math.max(0, Math.round(edge - BAR_H)) + "px";
      if (el.style.getPropertyValue(name) !== v) el.style.setProperty(name, v);
    };
    const f = () => {
      const bar = document.querySelector("header.flh")?.getBoundingClientRect().bottom ?? BAR_H;
      for (const r of refs) if (r.current) { put(r.current, "--nv-down", bar); const d = r.current.querySelector(".nv-panel:not(.is-float)"); if (d) put(r.current, "--nv-dock", d.getBoundingClientRect().top); }
    };
    f();
    addEventListener("scroll", f, { passive: true }); addEventListener("resize", f);
    const ro = typeof ResizeObserver !== "undefined" ? new ResizeObserver(f) : null;   // the strip comes in with its figures, a banner goes at a click
    ro?.observe(document.body);
    return () => { removeEventListener("scroll", f); removeEventListener("resize", f); ro?.disconnect(); };
  }, deps);   // eslint-disable-line react-hooks/exhaustive-deps
}
