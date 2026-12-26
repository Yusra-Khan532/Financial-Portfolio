// The first-load splash (task #36): the FinLit mark in index.html builds itself while the site loads; the site shows only after it has been drawn, so a
// visitor never sees it cut off by the page loading. It plays once per browser session (theme-init.js reads the flag); people who ask for less motion get
// the still mark and no wait. If the site is slower than the animation, the mark simply waits for it.
// Task #553: the mark is the new one of the team's pack of 6 Dec 2026 (a 2.4 s loop, drawn by 1.6 s). On the landing page, when its opening animation
// is about to play (landing/introState.ts), the splash does not fade on its own: the opening animation takes over the screen and removes it at once
// (landing/OpeningAnimation.tsx), so the visitor sees one animation, not two in a row. INTRO_GRACE_MS is only the safety net if it never starts.
import { useEffect } from "react";
import { introPending } from "../landing/introState";

/** How long the mark needs, from the start of the page load, to be fully drawn and held for a moment (the loop fades it out only after 2.2 s). */
export const SPLASH_MIN_MS = 2000;
/** The hand-over, in styles/logo-loader.css: the mark fades out (200 ms), then the cover over the page (250 ms more); the splash is removed once both are done. */
export const LOGO_FADE_MS = 200;
export const FADE_MS = LOGO_FADE_MS + 250;
/** On the landing page with the opening animation to come: how long the splash waits for it before going the usual way. */
export const INTRO_GRACE_MS = 2500;

export function splashWait(sinceLoadMs: number, opts: { reduced?: boolean; seen?: boolean; intro?: boolean } = {}): number {
  if (opts.intro) return Math.max(INTRO_GRACE_MS, SPLASH_MIN_MS - sinceLoadMs);
  return opts.reduced || opts.seen ? 0 : Math.max(0, SPLASH_MIN_MS - sinceLoadMs);
}

/** The opening animation has the screen: the splash goes at once, without its fade (the animation's cover is already over the page). */
export function handOverSplash(): void {
  const boot = typeof document !== "undefined" ? document.getElementById("ll-boot") : null;
  if (!boot) return;
  try { sessionStorage.setItem("finlit-splash", "1"); } catch { /* private mode: it plays again next time */ }
  boot.remove();
}

/** Fade the splash away once the animation has had its time, then remove it. Safe to call more than once. */
export function finishSplash(now: number = typeof performance !== "undefined" ? performance.now() : SPLASH_MIN_MS): void {
  const boot = typeof document !== "undefined" ? document.getElementById("ll-boot") : null;
  if (!boot || boot.dataset.leaving) return;
  boot.dataset.leaving = "1";
  if (document.documentElement.hasAttribute("data-fv")) { try { sessionStorage.setItem("finlit-splash", "1"); } catch { /* private mode */ } boot.remove();
    // a button tapped before the app was here is pressed now (theme-init remembered it)
    const t = (window as unknown as { __fvTap?: string }).__fvTap;
    if (t) requestAnimationFrame(() => { [...document.querySelectorAll<HTMLElement>("#root button")].find((b) => (b.getAttribute("aria-label") || b.textContent || "").trim() === t && b.getClientRects().length)?.click(); });
    return; }
  let reduced = false;
  try { reduced = matchMedia("(prefers-reduced-motion: reduce)").matches; } catch { /* no matchMedia: play it */ }
  const seen = document.documentElement.getAttribute("data-splash") === "seen";
  const intro = introPending();
  setTimeout(() => {
    if (!boot.isConnected) return;                                   // the opening animation took over
    boot.classList.add("ll-out");
    try { sessionStorage.setItem("finlit-splash", "1"); } catch { /* private mode: it plays again next time */ }
    setTimeout(() => boot.remove(), reduced ? 0 : FADE_MS);
  }, splashWait(now, { reduced, seen, intro }));
}

/** Rendered once at the top of the app: when the site is ready, hand over from the opening animation. */
export function SplashDone() {
  useEffect(() => { finishSplash(); }, []);
  return null;
}
