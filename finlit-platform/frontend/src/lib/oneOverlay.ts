// Task #961, fix 15: one overlay at a time on the whole site. The order: something the visitor opened (a dialog, a menu, a list), then the cookie bar;
// nothing else opens by itself. <OneOverlay /> (mounted once in Layout) watches what is open, so a page needs no code of its own:
//   - while something the visitor opened shows, the cookie bar and the notices that come by themselves step aside (useOverlayOpen);
//   - when a second one opens, the one before it closes, unless the second was opened from inside the first (a list in a dialog, a dialog's own question).
import { useSyncExternalStore } from "react";

/** What counts as something the visitor opened. Tips and notes do not: they explain the thing they sit beside and go as the pointer leaves. */
export const OVERLAYS = '[role="dialog"], [role="alertdialog"], dialog[open], [role="menu"], [role="listbox"], .flh-pnl';

let open = false;
const subs = new Set<() => void>();
const subscribe = (f: () => void) => { subs.add(f); return () => { subs.delete(f); }; };
export function setOverlayOpen(v: boolean): void { if (v !== open) { open = v; subs.forEach((f) => f()); } }
/** True while something the visitor opened is on screen. */
export function useOverlayOpen(): boolean { return useSyncExternalStore(subscribe, () => open, () => false); }

/** Over the page and showing: absolute or fixed itself, or in a fixed box (a dialog centred in its cover); drawn, on screen, not marked hidden. */
export function showing(el: HTMLElement): boolean {
  if (!el.isConnected || el.closest('[aria-hidden="true"], [inert], [hidden]')) return false;
  const cs = getComputedStyle(el);
  if (cs.display === "none" || cs.visibility === "hidden" || cs.opacity === "0") return false;
  let over = cs.position === "absolute" || cs.position === "fixed";
  for (let p = el.parentElement; !over && p && p !== document.body; p = p.parentElement) over = getComputedStyle(p).position === "fixed";
  if (!over) return false;
  const r = el.getBoundingClientRect();
  return r.width > 0 && r.height > 0 && r.right > 0 && r.bottom > 0 && r.left < innerWidth && r.top < innerHeight;
}

/** The overlays showing now, outermost only: a list or a menu inside a dialog is part of that dialog. */
export function overlaysShowing(doc: Document = document): HTMLElement[] {
  const all = [...doc.querySelectorAll<HTMLElement>(OVERLAYS)].filter(showing);
  return all.filter((e) => !all.some((o) => o !== e && o.contains(e)));
}

/** Close one overlay the way the visitor would: its own Close button, else the Esc key. */
export function closeOverlay(el: HTMLElement): void {
  const x = [...el.querySelectorAll<HTMLElement>("button, a")].find((b) => /^(close|dismiss|cancel)\b/i.test(b.getAttribute("aria-label") ?? b.textContent?.trim() ?? ""));
  if (x) x.click(); else el.dispatchEvent(new KeyboardEvent("keydown", { key: "Escape", bubbles: true }));
}

/** Which of `before` (showing a moment ago) must close now that `now` shows: every one still there when something new has come, except the one the new
 *  one was opened from (`from` is where the visitor pressed). */
export function toClose(before: HTMLElement[], now: HTMLElement[], from: Element | null): HTMLElement[] {
  if (!now.some((e) => !before.includes(e))) return [];
  return before.filter((e) => now.includes(e) && !(from && e.contains(from)));
}
