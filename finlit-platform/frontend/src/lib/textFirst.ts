/** Task #666 (the owner, 27 Dec 2026): a page the server sent with its text shows that text at once instead of the opening logo, and keeps it until the
 *  page has its own data. The one switch, and the kinds of page that have it, is TEXT_FIRST in public/theme-init.js, which runs before anything is
 *  painted; the app only reads what it set on <html>. */
import { serverPage, type ServerPage } from "./serverPage";
import { sentHome } from "../landing/r926/homePage";

const mark = () => { const m = typeof document === "undefined" ? null : document.documentElement.getAttribute("data-text-first"); return m === "off" ? null : m; };

/** The server's text this page opened with, when it is on screen already and stays until the data is in; null everywhere else. */
export const textFirst = (path: string): ServerPage | null => (mark() === "page" ? serverPage(path) : null);

/** The home page the server sent is on screen, and the app has not taken it over yet (landing/r926/homePage.ts). */
export const homeOnScreen = (): boolean => mark() === "home" && sentHome() !== null;

/** The opening logo has no minimum time over a page whose text the server sent. */
export const noLogoWait = (path: string): boolean => mark() !== null && (serverPage(path) !== null || homeOnScreen());

/** The reader has gone on to another page inside the app: that one opens as pages always do. */
export function pageLeft(): void {
  if (mark() === "page" || mark() === "home") document.documentElement.setAttribute("data-text-first", "on");
}

let first = true;
/** Once, for the page the visit opened with: the reader may have scrolled its text before the app was there, so the app must not put it back at the top. */
export function keepsFirstPlace(path: string): boolean {
  const was = first; first = false;
  return was && (textFirst(path) !== null || mark() === "home");
}
/** Tests only. */
export const forgetFirstPlace = (): void => { first = true; };
