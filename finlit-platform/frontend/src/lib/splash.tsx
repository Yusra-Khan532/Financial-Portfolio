// What shows before the app has loaded (index.html #ll-boot). Task #961, fix 15: the header, a grey outline of the page and the phone's bottom bar, with real
// links, in place of the logo on a full screen (task #36) that held the page for up to 2 seconds. It goes the moment the app is drawn: nothing waits for it.
// On the landing page with ?splash=1 the opening animation takes the screen over (landing/OpeningAnimation.tsx, handOverSplash).
import { useEffect, useLayoutEffect } from "react";
import { openSearch } from "../components/nav/parts";
import { OPEN_PHONE_MENU } from "../components/header/PhoneMenu";

/** The app (or the opening animation) has the screen: the outline goes at once. Safe to call more than once. */
export function handOverSplash(): void { if (typeof document !== "undefined") document.getElementById("ll-boot")?.remove(); }

/** Search or Menu pressed on the outline before the app was here (public/theme-init.js wrote which): opened now. */
export function openEarly(root: HTMLElement = document.documentElement): void {
  const what = root.getAttribute("data-early");
  root.removeAttribute("data-early");
  if (what === "search") openSearch("all");
  else if (what === "menu") dispatchEvent(new Event(OPEN_PHONE_MENU));
}

/** Rendered once at the top of the app. */
export function SplashDone() {
  useLayoutEffect(handOverSplash, []);
  useEffect(() => {
    const t = setTimeout(() => openEarly(), 0);   // once every effect of this first drawing has run: the header's menu and the search listen by then
    return () => clearTimeout(t);
  }, []);
  return null;
}
