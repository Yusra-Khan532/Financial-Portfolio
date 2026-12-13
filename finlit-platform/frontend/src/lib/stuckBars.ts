// Task #660 (UI/UX pack of 13 Dec 2026, SW-33 with N-09 and GS-2; rows 01-g1, 09-g1, 03-g2, 05-ph3, 13-g2, 09-ph4): "Sticky bars on phone cover
// no more than 20% of the screen in portrait (header + one bar). Tool bars hide on scroll down and return on scroll up." For a phone held sideways
// (GS-2): "When height < 500 px hide the section hub and bottom bar while scrolling down ... never stack more than one sticky bar."
// Measured live on 12 Dec 2026 at 740 x 360: the bars covered 46% of the screen on most pages and 88% on the Advanced screener; in portrait the
// top bars covered up to 35% (ETFs).
//
// One shared piece, no page rewritten: the bars stuck to the top (and, on a short screen, to the bottom) are found by probing the screen, so a
// new bar is covered without a list. They are moved with the CSS `translate` property (a bar's own `transform`, `top` and height are untouched,
// so the pages that measure their bars keep working), and hidden from taps and screen readers while away.
//   portrait phone (width <= 760), or a tablet held upright (width <= 1024, taller than wide; task #660 team add-on, 5: the bars covered 35% of
//   768 x 1024 on the Advanced screener): scrolling down, every stuck bar under the site header slides away; the header and the bottom bar stay.
//   short screen (height < 500):   scrolling down, the header, every tool bar and the bottom bar slide away; scrolling up, the header, ONE bar
//                                  under it (the kept column names, when a list has them) and the bottom bar come back.
//   A bar marked data-bar-keep (column names) never goes; it moves up to sit right under what is still shown.
//   Nothing moves within 80 px of the top of the page, while a bar holds the focus or an open menu, or on a computer screen.

export const BAR_KEEP = "data-bar-keep";
export const BAR_AWAY = "data-bar-away";
/** Sent on window each time the bars have been moved or put back, so a piece placed under them (lib/pinnedTable.ts, the pinned column names) can
 *  measure again in the next frame: its own scroll handler may have run before the bars moved in the same frame (task #660, C with E). */
export const BARS_MOVED = "finlit:bars-moved";
/** A table's pinned column names (lib/pinnedTable.ts) while they show: on a short screen they count as the one bar under the header, as a list's
 *  kept column names do (GS-2 "never stack more than one sticky bar"). */
const PIN_SHOWN = "[data-pin-copy]";
const pinShown = () => [...document.querySelectorAll<HTMLElement>(PIN_SHOWN)].some((e) => e.style.display !== "none" && e.getBoundingClientRect().height > 0);
const SKIP = '[role="menu"], [role="tooltip"], [role="listbox"], [role="dialog"], [role="note"], [data-pin-copy], table';
const MOVE = 10;        // px of scrolling in one direction before the bars react
const TOP_ZONE = 80;    // near the top of the page everything shows

export type Mode = "portrait" | "short" | null;

/** Which rule applies to a window of this size. */
export function modeFor(w: number, h: number): Mode {
  if (h < 500 && w <= 1024) return "short";
  if (w <= 760 || (w <= 1024 && h >= w)) return "portrait";
  return null;
}

type Edge = "top" | "bottom";
export type Bar = { el: HTMLElement; edge: Edge; top: number; bottom: number };

/** The nearest fixed or sticky ancestor (or the element itself) that is a bar: at least half the screen wide, under half its height. */
function barOf(e: Element | null, vw: number, vh: number): HTMLElement | null {
  while (e && e !== document.body && e !== document.documentElement) {
    if (e instanceof HTMLElement) {
      const p = getComputedStyle(e).position;
      if (p === "fixed" || p === "sticky") {
        if (e.closest(SKIP)) return null;
        const r = e.getBoundingClientRect();
        if (r.width >= vw * 0.5 && r.height < vh * 0.5) return e;   // a narrow stuck piece inside a bar (a fade, a pill) is not the bar: go on up
      }
    }
    e = e.parentElement;
  }
  return null;
}

/** A sticky bar counts only while it is stuck (sitting at its own `top` or `bottom`); a fixed bar always does. */
function stuck(el: HTMLElement, edge: Edge, vh: number): boolean {
  const cs = getComputedStyle(el);
  if (cs.position === "fixed") return true;
  const r = el.getBoundingClientRect();
  if (edge === "top") { const t = parseFloat(cs.top); return Number.isFinite(t) && Math.abs(r.top - t) <= 2; }
  const b = parseFloat(cs.bottom);
  return Number.isFinite(b) && Math.abs(vh - r.bottom - b) <= 2;
}

/** The bars stuck to the top (down to 60% of the screen) and to the bottom (up to 40% from it), in screen order. */
export function findBars(): Bar[] {
  const vw = window.innerWidth, vh = window.innerHeight;
  const seen = new Set<HTMLElement>(), out: Bar[] = [];
  const look = (y: number, edge: Edge) => {
    for (const x of [vw / 2, vw * 0.25, vw * 0.75]) {
      const el = barOf(document.elementFromPoint(x, y), vw, vh);
      if (!el) continue;
      if (seen.has(el)) return;
      seen.add(el);
      if (!stuck(el, edge, vh)) return;
      const r = el.getBoundingClientRect();
      out.push({ el, edge, top: r.top, bottom: r.bottom });
      return;
    }
  };
  for (let y = 1; y < vh * 0.6; y += 6) look(y, "top");
  for (let y = vh - 1; y > vh * 0.6; y -= 6) look(y, "bottom");
  return out.sort((a, b) => a.top - b.top);
}

const busy = (el: HTMLElement) => (el.contains(document.activeElement) && document.activeElement !== document.body) || !!el.querySelector('[aria-expanded="true"]');

/** Put every bar back where its own styles place it. */
export function restoreBars() {
  document.querySelectorAll<HTMLElement>(`[${BAR_AWAY}]`).forEach((el) => {
    el.removeAttribute(BAR_AWAY);
    el.style.translate = "";
    el.style.visibility = "";
  });
}

/** Which of these bars stay on screen for this mode and scroll direction. */
export function keepers(mode: Exclude<Mode, null>, dir: "down" | "up", bars: Bar[], pinned = false): Set<HTMLElement> {
  const keep = new Set<HTMLElement>();
  const top = bars.filter((b) => b.edge === "top");
  const header = top.find((b) => b.top <= 1 && !b.el.hasAttribute(BAR_KEEP));
  let tools = top.filter((b) => b.el.hasAttribute(BAR_KEEP)).length + (pinned ? 1 : 0);   // the column names a list keeps (or a table's pinned ones) count as the one bar
  for (const b of bars) {
    const el = b.el;
    if (el.hasAttribute(BAR_KEEP) || busy(el)) { keep.add(el); continue; }
    if (b.edge === "bottom") { if (!(mode === "short" && dir === "down")) keep.add(el); continue; }
    if (b === header) { if (mode === "portrait" || dir === "up") keep.add(el); continue; }
    if (dir === "up" && (mode === "portrait" || tools++ === 0)) keep.add(el);   // short screen: never more than one bar under the header
  }
  return keep;
}

/** Something fixed covers the whole screen (the start-up splash, a modal): the bars under it are left as they are. */
export function covered(): boolean {
  const vw = window.innerWidth, vh = window.innerHeight;
  for (let e = document.elementFromPoint(vw / 2, vh / 2); e && e !== document.body && e !== document.documentElement; e = e.parentElement) {
    if (getComputedStyle(e).position !== "fixed") continue;
    const r = e.getBoundingClientRect();
    if (r.width >= vw * 0.9 && r.height >= vh * 0.9) return true;
  }
  return false;
}

/** Start from the bars' own places, then slide away what does not stay and close the gaps it leaves (the bars stay in screen order). */
export function placeBars(mode: Exclude<Mode, null>, dir: "down" | "up") {
  if (covered()) return;
  restoreBars();
  const vh = window.innerHeight, bars = findBars(), keep = keepers(mode, dir, bars, pinShown());
  let line = 0, gone = false;
  for (const b of bars.filter((x) => x.edge === "top")) {
    const h = b.bottom - b.top;
    if (!keep.has(b.el)) {
      b.el.setAttribute(BAR_AWAY, "");
      b.el.style.translate = `0 ${-Math.ceil(b.bottom + 4)}px`;
      b.el.style.visibility = "hidden";
      gone = true;
      continue;
    }
    if (gone && b.top > line + 0.5) { b.el.setAttribute(BAR_AWAY, "shift"); b.el.style.translate = `0 ${Math.round(line - b.top)}px`; line += h; }
    else line = Math.max(line, b.bottom);
  }
  for (const b of bars.filter((x) => x.edge === "bottom")) {
    if (keep.has(b.el)) continue;
    b.el.setAttribute(BAR_AWAY, "");
    b.el.style.translate = `0 ${Math.ceil(vh - b.top + 4)}px`;
    b.el.style.visibility = "hidden";
  }
}

/** Watch the page's scrolling; returns the clean-up. */
export function watchBars(): () => void {
  // the mode is read on every tick: a phone can report the 980 px layout width while the page starts, with no resize after
  let lastY = window.scrollY, run = 0, dir: "down" | "up" = "up", raf = 0, mode = modeFor(window.innerWidth, window.innerHeight);
  const frame = (cb: () => void) => (typeof requestAnimationFrame === "function" ? requestAnimationFrame(cb) : (setTimeout(cb, 16) as unknown as number));
  const moved = () => window.dispatchEvent(new Event(BARS_MOVED));
  const tick = () => {
    raf = 0;
    const was = document.querySelector(`[${BAR_AWAY}]`) !== null;
    const y = window.scrollY, dy = y - lastY;
    lastY = y;
    const m = modeFor(window.innerWidth, window.innerHeight);
    if (m !== mode) { mode = m; dir = "up"; run = 0; restoreBars(); }
    if (!mode) { if (was) moved(); return; }
    if (y < TOP_ZONE) { if (dir !== "up" || was) { dir = "up"; run = 0; restoreBars(); if (was) moved(); } return; }
    run = Math.sign(dy) === Math.sign(run) ? run + dy : dy;
    if (Math.abs(run) >= MOVE) dir = run > 0 ? "down" : "up";
    if (dir === "down" || Math.abs(run) >= MOVE) placeBars(mode, dir);   // on the way down, bars that become stuck go too
    if (was || document.querySelector(`[${BAR_AWAY}]`)) moved();
  };
  const onScroll = () => { if (!raf) raf = frame(tick); };
  const onResize = () => { const m = modeFor(window.innerWidth, window.innerHeight); if (m !== mode) { mode = m; dir = "up"; restoreBars(); moved(); } };
  const onFocus = (e: FocusEvent) => { if (e.target instanceof Element && e.target.closest(`[${BAR_AWAY}]`)) { dir = "up"; restoreBars(); moved(); } };
  window.addEventListener("scroll", onScroll, { passive: true });
  window.addEventListener("resize", onResize);
  document.addEventListener("focusin", onFocus);
  return () => {
    window.removeEventListener("scroll", onScroll);
    window.removeEventListener("resize", onResize);
    document.removeEventListener("focusin", onFocus);
    if (raf && typeof cancelAnimationFrame === "function") cancelAnimationFrame(raf);
    restoreBars();
  };
}
