// Task #666, a trial (NOT IN USE: the owner chose on 27 Dec 2026 to keep the opening logo on the home page, for visitors too).
// The home page is on screen before the app has started. The build writes the landing page's markup and the address of
// its style sheet into dist/home-page.json (vite.config.ts); the server puts them in the page it sends to a visitor (backend finlit/seo.py home_page);
// this side takes the very same elements over, so the page is never drawn twice.
import { landingFiles, type BuiltFile } from "./files";

/** What the build writes for the server. `html` is the landing page as it opens in the dark theme, the home page's own (lib/theme.ts defaultThemeFor);
 *  public/theme-init.js changes the tour's still for a visitor who chose the light one. */
export function homePiece(bundle: Record<string, BuiltFile>, base: string, html: string): { css: string[]; html: string } {
  const css = landingFiles(bundle).filter((f) => f.endsWith(".css")).map((f) => base + f);
  if (!css.length || !/<h1[ >]/.test(html) || html.includes("{{")) throw new Error("the home page's piece is not whole");
  return { css, html };
}

let sent: HTMLElement | null = null;

/** Called once in main.tsx, before the app replaces #root: the landing page the server sent, when it is the one on screen (public/theme-init.js says so). */
export function takeHome(doc: Document = document): boolean {
  sent = doc.documentElement.getAttribute("data-text-first") === "home" ? doc.querySelector<HTMLElement>("#root > main[data-home] > .hh") : null;
  return sent !== null;
}

export const sentHome = (): HTMLElement | null => sent;

/** Where the reader is on the sent page: how far down, and the field they are typing in. Read before React empties #root: after that the page is short for a
 *  moment and the browser has pulled the reader up, and the field has lost its cursor. */
export type Place = { y: number; field: HTMLElement | null };
export function placeOnHome(from: HTMLElement | null): Place | null {
  const at = document.activeElement;
  return from && { y: window.scrollY, field: at instanceof HTMLElement && from.contains(at) ? at : null };
}

/** The app's own box takes the sent page's elements, before the next paint, with the reader where they were; what they typed stays, as the field is the same. */
export function moveHome(from: HTMLElement, to: HTMLElement, { y, field }: Place): void {
  to.append(...from.childNodes);
  field?.focus({ preventScroll: true });
  if (y) window.scrollTo(0, y);
  sent = null;
}
