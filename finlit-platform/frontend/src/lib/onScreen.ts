// Task #660 (UI/UX pack of 13 Dec 2026, SW-30, with N-02 and N-17): "One positioning helper for popovers, menus and filter panels. Rules: offset 8 px,
// flip, shift with 8 px padding, max-width: calc(100vw − 16px)." Seen: the Dashboard's section ⋯ menus opened off the left edge on a phone (−91 px,
// text cut), and popovers ran below the bottom of the screen with no flip (company report label and Discover themes tips, Equity portfolio
// "Diversification", Results "Net margin up").
//
// keepOnScreen(el) is the one rule, applied by <OnScreen /> (mounted once in Layout) to every menu, tip, list box, non-modal dialog and note that
// floats (position absolute or fixed) as it opens, and again on scroll and resize while it is open:
//   - wider than the screen: max-width is the screen less 8 px each side;
//   - past the left or right edge: shifted in, 8 px from the edge;
//   - past the bottom: flipped above its button when it fits there, else moved up; taller than the room: a max height, and it scrolls inside;
//   - under the bars stuck at the top (site header, a page's sticky bar): flipped below its button when it fits there, else moved down.
// The shift is written to the CSS `translate` property, which adds to whatever `transform` or `left`/`top` the component set, and it is worked out
// afresh each time from the element's own place (ours is taken off first), so a component that places itself well is left exactly where it is.

export const EDGE = 8;
/** What floats and opens: menus, tips, list boxes, non-modal dialogs and notes (only when absolute or fixed), and anything marked data-on-screen. */
export const FLOATS = '[role="menu"], [role="tooltip"], [role="listbox"], [role="dialog"]:not([aria-modal="true"]), [role="note"], .fd-menu, [data-on-screen]';
const MARK = "onScreenFit";   // data-on-screen-fit: what we set, so it can be taken off again

type Box = { left: number; top: number; right: number; bottom: number; width: number; height: number };

/** The bottom of the bars stuck at the top of the window over x (fixed or sticky, not holding `el`): what a popover must not slide under. */
export function topRoom(x: number, el: Element): number {
  if (typeof document.elementsFromPoint !== "function") return 0;
  let y = 0;
  for (let i = 0; i < 5; i++) {
    let bar: HTMLElement | null = null;
    for (const gap of [1, 5, 9]) {
      const hit = document.elementsFromPoint(x, y + gap).find((h) => !el.contains(h) && !h.closest(FLOATS));
      let e = (hit as HTMLElement | undefined) ?? null;
      while (e && e !== document.body && e !== document.documentElement) { const p = getComputedStyle(e).position; if (p === "fixed" || p === "sticky") break; e = e.parentElement; }
      if (e && e !== document.body && e !== document.documentElement && !e.contains(el)) { bar = e; break; }
    }
    if (!bar) break;
    const b = bar.getBoundingClientRect().bottom;
    if (b <= y + 1 || b > window.innerHeight / 3) break;
    y = b;
  }
  return y;
}

/** The shift that puts `r` on screen. `anchor` is the box it opened from (its positioned parent), when known; `top` the bottom of the stuck bars. */
export function fitShift(r: Box, vw: number, vh: number, top: number, anchor: Box | null): { dx: number; dy: number; maxH: number | null } {
  let dx = 0, dy = 0, maxH: number | null = null;
  if (r.left < EDGE) dx = EDGE - r.left;
  else if (r.right > vw - EDGE) dx = Math.max(EDGE - r.left, vw - EDGE - r.right);
  const room = vh - EDGE - (top + EDGE);
  const below = anchor && r.top >= anchor.bottom - 1, above = anchor && r.bottom <= anchor.top + 1;
  if (r.bottom > vh - EDGE) {
    if (below && anchor && anchor.top - EDGE - r.height >= top + EDGE) dy = anchor.top - EDGE - r.height - r.top;   // flip above its button
    else if (r.height > room) { maxH = room; dy = top + EDGE - r.top; }
    else dy = vh - EDGE - r.bottom;
  } else if (r.top < top + EDGE) {
    if (above && anchor && anchor.bottom + EDGE + r.height <= vh - EDGE) dy = anchor.bottom + EDGE - r.top;          // flip below its button
    else if (r.height > room) { maxH = room; dy = top + EDGE - r.top; }
    else dy = top + EDGE - r.top;
  }
  return { dx: Math.round(dx), dy: Math.round(dy), maxH: maxH === null ? null : Math.max(120, Math.floor(maxH)) };
}

/** Whether an element floats and shows (position absolute or fixed, displayed, visible): only those are fitted. */
export function floating(el: HTMLElement): boolean {
  const cs = getComputedStyle(el);
  return (cs.position === "absolute" || cs.position === "fixed") && cs.display !== "none" && cs.visibility !== "hidden";
}

/** Put one floating element on screen (see the head of this file). Returns whether it had to move. */
export function keepOnScreen(el: HTMLElement): boolean {
  if (!el.isConnected) return false;
  const cs = getComputedStyle(el);
  if ((cs.position !== "absolute" && cs.position !== "fixed") || cs.display === "none" || cs.visibility === "hidden") return false;
  // take off what we set before, so the element is measured where the component put it
  if (el.dataset[MARK]) { el.style.translate = ""; el.style.maxWidth = ""; el.style.maxHeight = ""; el.style.overflowY = ""; delete el.dataset[MARK]; }
  const vw = document.documentElement.clientWidth || window.innerWidth, vh = window.innerHeight;
  let r = el.getBoundingClientRect();
  if (r.width === 0 || r.height === 0) return false;
  // not a popover: wholly off screen (a closed drawer waiting off the edge), or a fixed sheet, drawer or bar held to an edge of the window
  if (r.right <= 0 || r.left >= vw || r.bottom <= 0 || r.top >= vh) return false;
  if (cs.position === "fixed" && (r.top <= 1 || r.bottom >= vh - 1 || r.width >= vw - 1)) return false;
  if (el.closest('[aria-hidden="true"], [inert]')) return false;
  let wide = false;
  if (r.width > vw - EDGE * 2) { el.style.maxWidth = `${vw - EDGE * 2}px`; wide = true; r = el.getBoundingClientRect(); }
  const parent = cs.position === "absolute" ? el.offsetParent : null;
  const anchor = parent && parent !== document.body ? parent.getBoundingClientRect() : null;
  const { dx, dy, maxH } = fitShift(r, vw, vh, topRoom(Math.min(Math.max(r.left + r.width / 2, 1), vw - 1), el), anchor);
  if (!dx && !dy && maxH === null && !wide) return false;
  if (maxH !== null) { el.style.maxHeight = `${maxH}px`; el.style.overflowY = "auto"; }
  if (dx || dy) el.style.translate = `${dx}px ${dy}px`;
  el.dataset[MARK] = "1";
  return true;
}
