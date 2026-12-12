// Page tour placement (task #656, "Tour position"): the step card is tied to what it describes.
// Before a step shows, the page scrolls so its target and the card fit on screen below the sticky header and section strip; the card then sits
// below the target, flips above it when there is no room, and only when the target is taller than the screen does it sit over the target's
// visible lower edge. The rest of the page is dimmed and the target is ringed (TourSpot). Scrolling the target out of view closes the tour.
// Pure functions first (tested without a browser), then the one DOM helper.

export type TourBox = { top: number; bottom: number; left: number; width: number; height: number };
export type TourPlace = { x: number; y: number; side: "below" | "above" | "over"; ax: number };

const EDGE = 12;
const GAP = 12;
const clamp = (v: number, lo: number, hi: number) => Math.min(Math.max(v, lo), Math.max(lo, hi));

/** The page scroll (window.scrollY) at which the target and a card of height `cardH` both fit between `inset` (the bottom of whatever is
 *  sticky at the top) and the bottom of a `vh`-tall screen: the pair is centred in that room; a target too tall for it starts at the top of the
 *  room instead. Never below 0 and never past `maxY` (the page's last scroll position). */
export function tourScrollY(scrollY: number, r: TourBox, cardH: number, vh: number, inset: number, maxY = Infinity): number {
  const room = vh - inset - EDGE, pair = r.height + GAP + cardH;
  const want = pair <= room ? inset + (room - pair) / 2 : inset + 8;
  return clamp(Math.round(scrollY + r.top - want), 0, maxY);
}

/** Where the card goes for a target at `r` (screen coordinates): below it when it fits, above it when that fits, otherwise over the
 *  target's visible lower edge (a target taller than the screen). `ax` is the arrow's offset inside the card, pointing at the target. */
export function placeTourCard(r: TourBox, w: number, h: number, vw: number, vh: number, inset: number): TourPlace {
  const x = Math.round(clamp(r.left + r.width / 2 - w / 2, EDGE, vw - w - EDGE));
  const ax = Math.round(clamp(r.left + r.width / 2 - x, 16, w - 16));
  if (r.bottom + GAP + h <= vh - EDGE) return { x, y: Math.round(Math.max(r.bottom + GAP, inset + 8)), side: "below", ax };
  if (r.top - GAP - h >= inset + 8) return { x, y: Math.round(r.top - GAP - h), side: "above", ax };
  const visBottom = Math.min(r.bottom, vh - EDGE);
  return { x, y: Math.round(clamp(visBottom - h - 16, inset + 8, vh - h - EDGE)), side: "over", ax };
}

/** True when the target and the card already fit on screen where they are (then the tour does not scroll the page). */
export function tourFits(r: TourBox, cardH: number, vh: number, inset: number): boolean {
  return r.top >= inset && r.bottom <= vh - EDGE && (r.bottom + GAP + cardH <= vh - EDGE || r.top - GAP - cardH >= inset + 8);
}

/** True when the target has left the screen area below the sticky top: the tour then closes ("close the tour if the user scrolls away"). */
export function tourGone(r: TourBox, vh: number, inset: number): boolean {
  return r.bottom < inset || r.top > vh;
}

/** The dim and the ring: one fixed element over the target, whose huge shadow darkens the rest of the page. It lets clicks through.
 *  It is added to `parent` (the page's own root, so the page's colour tokens reach it). */
export class TourSpot {
  private el: HTMLElement;
  constructor(parent: HTMLElement, className: string) {
    this.el = parent.ownerDocument.createElement("div");
    this.el.className = className;
    this.el.setAttribute("aria-hidden", "true");
    this.el.hidden = true;
    parent.appendChild(this.el);
  }
  /** Rings the target at `r` (screen coordinates), padded by `pad`, kept inside the screen. */
  show(r: TourBox, vw: number, vh: number, pad = 6) {
    const s = this.el.style;
    const top = Math.max(r.top - pad, -pad), bottom = Math.min(r.bottom + pad, vh + pad);
    const left = Math.max(r.left - pad, 2), right = Math.min(r.left + r.width + pad, vw - 2);
    s.top = top + "px"; s.left = left + "px"; s.width = Math.max(0, right - left) + "px"; s.height = Math.max(0, bottom - top) + "px";
    this.el.hidden = false;
  }
  hide() { this.el.hidden = true; }
  get shown() { return !this.el.hidden; }
  remove() { this.el.remove(); }
}

/** Calls `done` once the page has stopped scrolling (the same position for 3 frames, or `maxMs` at most). Returns a cancel function. */
export function afterScroll(win: Window, done: () => void, maxMs = 1200): () => void {
  if (!win.requestAnimationFrame) { const id = win.setTimeout(done, 0); return () => win.clearTimeout(id); }
  let last = -1, same = 0, raf = 0, stop = false;
  const t0 = win.performance ? win.performance.now() : Date.now();
  const tick = () => {
    if (stop) return;
    const y = win.scrollY, now = win.performance ? win.performance.now() : Date.now();
    same = y === last ? same + 1 : 0; last = y;
    if (same >= 3 || now - t0 > maxMs) { stop = true; done(); return; }
    raf = win.requestAnimationFrame(tick);
  };
  raf = win.requestAnimationFrame(tick);
  return () => { stop = true; win.cancelAnimationFrame(raf); };
}
