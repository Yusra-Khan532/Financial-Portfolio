// Task #659 (PAGE-CHANGES E24): the company chart's menus (Indicators, Compare) open inside the chart area, not hanging below their buttons past it.
import { useLayoutEffect, type RefObject } from "react";

type Box = { left: number; top: number; right: number; bottom: number };
/** Where an open menu sits, relative to its menu box (.cp-menu), so that it stays inside the chart area: no further right or lower than the area,
 *  its top no higher than the area's top, and its height capped to the room left. Sizes in px. */
export function menuInside(menuBox: Box, area: Box, pop: { w: number; h: number }, gap = 8): { left: number; top: number; maxHeight: number } {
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
    const a = area.getBoundingClientRect();
    if (a.width < 1 || a.height < 1) return;            // nothing drawn yet (or no layout): the menu keeps its place under its button
    const at = menuInside(wrap.getBoundingClientRect(), a, { w: pop.offsetWidth, h: pop.offsetHeight });
    pop.classList.add("cp-pop-in");
    pop.style.left = `${at.left}px`; pop.style.top = `${at.top}px`; pop.style.maxHeight = `${at.maxHeight}px`;
  }, [menu, box, host]);
}
