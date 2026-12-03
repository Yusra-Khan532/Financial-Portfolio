// Task #505 (Discover, the team's pack of 3 Dec, D2): a page can ask the app's route-change scroll (components/Layout.tsx, which puts every new
// address at the top of the page) to leave the place alone for ONE navigation it is about to make, and to run its own placing instead.
// Discover's view tabs use it: picked while the tabs are stuck at the top, the new view opens with the tabs at the top; picked from higher up, the
// page stays where it is. The request names the path it is for, so a click that does not change the address cannot leave it waiting for a later one.
import { useEffect } from "react";
import { useLocation } from "react-router";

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
  const { pathname, hash } = useLocation();
  useEffect(() => { const keep = takeKeepPlace(pathname); if (keep) { keep(); return; } if (!hash) window.scrollTo({ top: 0 }); }, [pathname, hash]);
}
