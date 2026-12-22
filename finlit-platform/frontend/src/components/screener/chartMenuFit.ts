// Task #659 (PAGE-CHANGES E24): the company chart's menus (Indicators, Compare) open inside the chart area, not hanging below their buttons past it.
import { useLayoutEffect, type RefObject } from "react";

type Box = { left: number; top: number; right: number; bottom: number };
/** Where an open menu sits, relative to its menu box (.cp-menu), so that it stays inside the chart area: no further right or lower than the area,
 *  its top no higher than the area's top, and its height capped to the room left. Sizes in px. */
export function menuInside(menuBox: Box, whole: Box, pop: { w: number; h: number }, gap = 8, view?: { w: number; h: number }): { left: number; top: number; maxHeight: number } {
  // task #660 (09-s24): and inside the window: a chart taller than the screen (1366 x 768, 768 x 1024) let a menu run past the bottom of the screen
  let area = view ? { left: Math.max(whole.left, 0), top: Math.max(whole.top, 0), right: Math.min(whole.right, view.w), bottom: Math.min(whole.bottom, view.h) } : whole;
  // the chart's plot still below the window (its toolbar at the window's foot, 1440 x 900): too little of it shows for a menu, so the window holds it
  if (view && area.bottom - area.top < 120 + 2 * gap) area = { ...area, top: 0, bottom: view.h };
  const left = Math.max(area.left + gap, Math.min(menuBox.left, area.right - pop.w - gap));
  const top = Math.max(area.top + gap, Math.min(menuBox.bottom + 4, area.bottom - pop.h - gap));
  const maxHeight = Math.max(120, area.bottom - top - gap);
  return { left: Math.round(left - menuBox.left), top: Math.round(top - menuBox.top), maxHeight: Math.round(maxHeight) };
}

/** Places the open menu of the chart panel `box` inside its chart area `host` (each time a menu opens). */
export function useMenuInside(menu: string | null, box: RefObject<HTMLElement | null>, host: RefObject<HTMLElement | null>): void {
  useLayoutEffect(() => {
    if (!menu) return;
    const pop = box.current?.querySelector<HTMLElement>(".cp-menu .cp-pop"), wrap = pop?.parentElement, area = host.current;
    if (!pop || !wrap || !area) return;
    // task #660 (09-s24): placed again whenever the menu's size changes (Compare fills in after it opens), on its whole content height
    const fit = () => {
      const a = area.getBoundingClientRect();
      if (a.width < 1 || a.height < 1) return;            // nothing drawn yet (or no layout): the menu keeps its place under its button
      const at = menuInside(wrap.getBoundingClientRect(), a, { w: pop.offsetWidth, h: Math.max(pop.offsetHeight, pop.scrollHeight) }, 8, { w: window.innerWidth, h: window.innerHeight });
      pop.classList.add("cp-pop-in");
      pop.style.left = `${at.left}px`; pop.style.top = `${at.top}px`; pop.style.maxHeight = `${at.maxHeight}px`;
    };
    pop.style.maxHeight = "";       // its own height, not the cap of the last time it opened
    fit();
    const ro = typeof ResizeObserver === "function" ? new ResizeObserver(() => fit()) : null;
    ro?.observe(pop);
    return () => ro?.disconnect();
  }, [menu, box, host]);
}
