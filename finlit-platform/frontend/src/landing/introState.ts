// Task #553 (the team's developer pack of 6 Dec 2026, 04-opening-animation and 05-launch-popup): the small shared state of the landing page's opening
// animation, kept apart from the component so the first-load splash (lib/splash.tsx, in the main bundle) can read it without loading the animation.
//  - The animation plays on the landing page with ?splash=1 only (task #926; it played once per browser session before, sessionStorage INTRO_KEY).
//  - While it plays <html> carries data-fl-intro="playing"; while the tool clip player is open it carries data-fl-player="open". The Launching soon
//    pop-up waits for both to clear.

export const INTRO_KEY = "finlit-intro";
export const INTRO_ATTR = "data-fl-intro";
export const PLAYER_ATTR = "data-fl-player";
/** Sent on window when the opening animation has finished (or was never going to play). */
export const INTRO_END_EVENT = "finlit:intro-end";

/** Whether the opening animation has already played in this browser session. Private mode without sessionStorage: it has not. */
export function introSeen(): boolean {
  try { return sessionStorage.getItem(INTRO_KEY) === "1"; } catch { return false; }
}

export function markIntroSeen(): void {
  try { sessionStorage.setItem(INTRO_KEY, "1"); } catch { /* private mode: it plays again on the next load */ }
}

/** Whether this address is the landing page (the router's base, with or without its trailing slash). */
export function onLanding(pathname: string = typeof location !== "undefined" ? location.pathname : "", base: string = import.meta.env.BASE_URL || "/"): boolean {
  const b = base.endsWith("/") ? base : base + "/";
  return pathname === b || pathname === b.slice(0, -1);
}

/** Whether the landing page's opening animation is about to play on this load: the landing page with ?splash=1 only. Task #926 (the redesign): "Skip the
 *  4.7-second logo intro"; before it the animation also played on the first landing visit of a session. */
export function introPending(search: string = typeof location !== "undefined" ? location.search : ""): boolean {
  return onLanding() && /[?&]splash=1(&|$)/.test(search);
}

/** Whether something on the page holds the screen: the opening animation playing or the clip player open. */
export function screenBusy(root: Element = document.documentElement): boolean {
  return root.hasAttribute(INTRO_ATTR) || root.hasAttribute(PLAYER_ATTR);
}
