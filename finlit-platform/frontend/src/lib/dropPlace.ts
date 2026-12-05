// Task #521: a drop-down opens DOWNWARDS by default and flips upwards only when there is not enough room below it in the viewport.
// "Room" is the part of the viewport nothing fixed covers: the site's sticky header (and the phone's sticky tab row) at the top, any fixed bar at the bottom.
// Used by the Query Builder's Columns menu; the menu stays in the page (position: absolute) so it scrolls with its button.
import { useCallback, useLayoutEffect, useState, type RefObject } from "react";

export type Room = { top: number; bottom: number };
export type Place = { up: boolean; max: number | null };
const GAP = 8;          // between the button and the menu (the CSS uses the same 8px)
const EDGE = 8;         // breathing space kept from the edge of the room
const MIN = 160;        // never squeeze the menu below this: it scrolls inside instead

/** Down when the whole menu fits below; up only when it does not fit below but fits above; when it fits neither way, the side with more room,
 *  with a max height so it stays on screen and scrolls inside. */
export function placeDrop(btn: { top: number; bottom: number }, menuH: number, room: Room): Place {
  const below = room.bottom - EDGE - (btn.bottom + GAP), above = btn.top - GAP - (room.top + EDGE);
  if (menuH <= below) return { up: false, max: null };
  if (menuH <= above) return { up: true, max: null };
  const up = above > below;
  return { up, max: Math.max(MIN, Math.floor(up ? above : below)) };
}

const pinned = (el: Element | null, stop?: Element | null): Element | null => {
  for (let e = el; e && e !== document.body && e !== document.documentElement; e = e.parentElement) {
    if (stop && stop.contains(e)) return null;
    const p = getComputedStyle(e).position;
    if (p === "fixed" || p === "sticky") return e;
  }
  return null;
};

/** The band of the viewport, at column x, that no fixed or sticky bar covers. Stacked bars (a header, then a tab row) are walked one by one. */
export function viewportRoom(x: number, menu?: Element | null): Room {
  const vh = window.visualViewport?.height ?? window.innerHeight;
  const room: Room = { top: 0, bottom: vh };
  if (typeof document.elementFromPoint !== "function") return room;   // a test DOM without layout
  for (let i = 0; i < 4 && room.top < vh / 2; i++) {
    const bar = pinned(document.elementFromPoint(x, room.top + 1), menu);
    const b = bar?.getBoundingClientRect();
    if (!b || b.bottom <= room.top) break;
    room.top = b.bottom;
  }
  for (let i = 0; i < 4 && room.bottom > vh / 2; i++) {
    const bar = pinned(document.elementFromPoint(x, room.bottom - 1), menu);
    const b = bar?.getBoundingClientRect();
    if (!b || b.top >= room.bottom) break;
    room.bottom = b.top;
  }
  return room;
}

/** Places an open menu against its button before the first paint, and again when the page scrolls, the window resizes or the menu's content
 *  changes size (the search list grows or shrinks), so it is always fully on screen. */
export function useDropPlace(open: boolean, btn: RefObject<HTMLElement | null>, menu: RefObject<HTMLElement | null>): Place {
  const [place, setPlace] = useState<Place>({ up: false, max: null });
  const measure = useCallback(() => {
    const b = btn.current, m = menu.current;
    if (!b || !m) return;
    const r = b.getBoundingClientRect();
    const next = placeDrop(r, m.scrollHeight, viewportRoom(r.left + r.width / 2, m));
    setPlace((p) => (p.up === next.up && p.max === next.max ? p : next));
  }, [btn, menu]);
  useLayoutEffect(() => {
    if (!open) { setPlace({ up: false, max: null }); return; }
    measure();
    let raf = 0;
    const soon = () => { cancelAnimationFrame(raf); raf = requestAnimationFrame(measure); };
    addEventListener("scroll", soon, true); addEventListener("resize", soon);
    window.visualViewport?.addEventListener("resize", soon);
    const ro = typeof ResizeObserver === "function" && menu.current ? new ResizeObserver(soon) : null;
    if (ro && menu.current) for (const c of Array.from(menu.current.children)) ro.observe(c);
    return () => { cancelAnimationFrame(raf); removeEventListener("scroll", soon, true); removeEventListener("resize", soon); window.visualViewport?.removeEventListener("resize", soon); ro?.disconnect(); };
  }, [open, measure, menu]);
  return place;
}
