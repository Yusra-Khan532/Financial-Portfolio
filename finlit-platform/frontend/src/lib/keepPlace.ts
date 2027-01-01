// Task #505 (Discover, the team's pack of 3 Dec, D2): a page can ask the app's route-change scroll (components/Layout.tsx, which puts every new
// address at the top of the page) to leave the place alone for ONE navigation it is about to make, and to run its own placing instead.
// Discover's view tabs use it: picked while the tabs are stuck at the top, the new view opens with the tabs at the top; picked from higher up, the
// page stays where it is. The request names the path it is for, so a click that does not change the address cannot leave it waiting for a later one.
import { useEffect, useRef } from "react";
import { useLocation, useNavigationType } from "react-router";
import { dropLeft, leftAt } from "./backState";
import { READER_PATH } from "./ipoDocs";

type Keep = { path: string; place: () => void };
let pending: Keep | null = null;

/** Asks the next route change to `path` not to scroll to the top; `place` runs instead, once the new page has rendered. */
export function keepPlaceFor(path: string, place: () => void = () => {}): void {
  pending = { path, place };
}

/** Called by the route-change scroll: the placing asked for this path (and the request is used up), or null when there is none. Any other
 *  request is dropped, so it cannot hold over to a later navigation. */
export function takeKeepPlace(path: string): (() => void) | null {
  const k = pending;
  pending = null;
  return k && k.path === path ? k.place : null;
}

/** Whether a request is waiting for `path` (it stays waiting): a page's own scroll on the same change stands aside for it. */
export function keepPlacePending(path: string): boolean {
  return !!pending && pending.path === path;
}

/** The app's route-change scroll (components/Layout.tsx): a new address opens at the top of the page (or at its #hash), unless the page asked to keep
 *  its place for this address. */
export function useRouteTop(): void {
  const { pathname, hash, key } = useLocation(), how = useNavigationType();
  useBackPlace(pathname, key);
  useEffect(() => {
    const keep = takeKeepPlace(pathname); if (keep) { keep(); return; }
    if (how === "POP" && restorePlace(pathname, key)) return;
    const left = how === "POP" ? leftAt(pathname, key) : null;      // task #927: Back from an IPO's offer document, to where the reader was
    if (left) { const auto = () => { dropLeft(); try { window.history.scrollRestoration = "auto"; } catch { /* not supported */ } }; if (left.y > 0) scrollBackTo(left.y, auto); else auto(); return; }
    if (!READER_PATH.test(pathname)) dropLeft();
    if (!hash) window.scrollTo({ top: 0 });
  }, [pathname, hash]);   // eslint-disable-line react-hooks/exhaustive-deps -- the place is set once per new address, as before
}

/** Task #624 (the Mutual funds QA audit, MF-16): coming Back to a Mutual funds page (the list, a fund, the score screener, ETFs, SIP Pulse) opens it where
 *  the reader left it, as a browser does on its own, instead of at the top. Every other page still opens at the top. */
export const BACK_PLACE = /^\/(funds|fund-score-screener|etfs|sip-pulse)(\/|$)/;
const placeKey = (key: string) => "finlit-place:" + key;
function useBackPlace(pathname: string, key: string): void {
  const y = useRef(0);
  useEffect(() => {
    if (!BACK_PLACE.test(pathname)) return;
    // the browser keeps a scroll mode per history entry: "manual" on this page's entry, so its own restoring does not move the page after ours
    // (it put the list 580px off); the next page's entry is set back to "auto" as it was
    try { window.history.scrollRestoration = "manual"; } catch { /* not supported */ }
    y.current = window.scrollY;
    // only while this page's own history entry is current: the next page's first paint shortens the document and fires a clamped scroll first
    // (the first entry has no key: react-router calls it "default")
    const on = () => { if (((window.history.state as { key?: string } | null)?.key ?? "default") === key) y.current = window.scrollY; };
    window.addEventListener("scroll", on, { passive: true });
    return () => {
      window.removeEventListener("scroll", on);
      try { sessionStorage.setItem(placeKey(key), String(Math.round(y.current))); window.history.scrollRestoration = "auto"; } catch { /* storage off */ }
    };
  }, [pathname, key]);
}
/** Puts a page reached by Back where it was left; tries for up to 3 s while its rows load (a page shorter than the place cannot reach it yet). */
export function restorePlace(pathname: string, key: string): boolean {
  if (!BACK_PLACE.test(pathname)) return false;
  let to = NaN;
  try { to = Number(sessionStorage.getItem(placeKey(key))); } catch { /* storage off */ }
  if (!Number.isFinite(to) || to <= 0) return false;
  scrollBackTo(to);
  return true;
}
function scrollBackTo(to: number, done: () => void = () => {}): void {
  const until = Date.now() + 3000;
  const step = () => { window.scrollTo({ top: to }); if (Math.abs(window.scrollY - to) > 2 && Date.now() < until) requestAnimationFrame(step); else done(); };
  step();
}

/** Task #624 (MF-16): the top of a table, just under the site's sticky bars (the top bar and, on a phone, the section chips), for a pager to scroll to. */
export function scrollToUnderBars(el: Element | null): void {
  if (!el) return;
  const bars = [...document.querySelectorAll("header.top, .ma-hub")].map((b) => b.getBoundingClientRect()).filter((r) => r.height > 0 && r.bottom > 0);
  const line = bars.reduce((m, r) => Math.max(m, r.bottom), 0);
  const top = el.getBoundingClientRect().top + window.scrollY - line - 8;
  if (window.scrollY > top) window.scrollTo({ top: Math.max(0, top) });
}
