// Task #659 (advanced-screener update, B8): a menu, panel or note closes on a pointer-down anywhere outside it and its button; a press inside keeps it
// open. One listener set for every menu of the Advanced stock screener (filter menus, Columns, the date list, chart menus and the i notes), so they all
// behave the same. pointerdown covers mouse, pen and touch; mousedown and touchstart are kept for browsers and tests that send only those (closing twice
// is harmless). The listeners run in the capture phase, so a click that another part stops from bubbling still closes the menu.
import { useEffect, useRef, type RefObject } from "react";

export const OUTSIDE_EVENTS = ["pointerdown", "mousedown", "touchstart"] as const;

/** True when the event's target sits inside one of the boxes. */
export const isInside = (target: EventTarget | null, boxes: (HTMLElement | null | undefined)[]): boolean =>
  target instanceof Node && boxes.some((b) => !!b && b.contains(target));

/** While `open`, calls `onOutside` on a press outside every box in `refs`. The latest `onOutside` is used, so callers can pass an inline function. */
export function useOutside(open: boolean, refs: RefObject<HTMLElement | null>[], onOutside: (e: Event) => void): void {
  const cb = useRef(onOutside);
  cb.current = onOutside;
  const boxes = useRef(refs);
  boxes.current = refs;
  useEffect(() => {
    if (!open) return;
    const away = (e: Event) => { if (!isInside(e.target, boxes.current.map((r) => r.current))) cb.current(e); };
    OUTSIDE_EVENTS.forEach((t) => document.addEventListener(t, away, true));
    return () => OUTSIDE_EVENTS.forEach((t) => document.removeEventListener(t, away, true));
  }, [open]);
}
