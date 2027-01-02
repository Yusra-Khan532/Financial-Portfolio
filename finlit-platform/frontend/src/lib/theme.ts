export type Theme = "dark" | "light";

export const THEME_STORAGE_KEY = "finlit-theme";

export function readStoredTheme(): Theme | null {
  try {
    const value = localStorage.getItem(THEME_STORAGE_KEY);
    return value === "dark" || value === "light" ? value : null;
  } catch { return null; }
}

/** A first visit opens in the light theme on a computer whatever it prefers; the visitor's own choice (the sun / moon button) is kept after that. */
export const DEFAULT_THEME: Theme = "light";
/** Task #926: the redesigned landing page (with its Compare page and plans view) opens dark for a visitor who has not chosen; every other page stays
 *  light for them, as before. public/theme-init.js has the same rule for the first paint. */
export const defaultThemeFor = (pathname: string): Theme => (pathname === "/" || darkPhone() ? "dark" : DEFAULT_THEME);
/** Task #660 (P1): a phone that is itself in dark mode. Safari darkened our light theme there by its own rules (the logo's word and numbers in charts
 *  vanished), so a first visit gets FinLit's own dark theme instead. Read once: a phone that changes over at sunset never flips an open page. */
export const DARK_PHONE = "(prefers-color-scheme: dark) and (max-width: 760px)";
let phone: boolean | null = null;
const darkPhone = () => (phone ??= typeof matchMedia === "function" && !!matchMedia(DARK_PHONE)?.matches);

/** Task #660 (P1): what the phone is told about the theme: whether it may darken the page by itself, and its address bar's colour, which is the page's
 *  own (--bg, with the member's palette). Called when the theme or the palette is set; public/theme-init.js does the same for the first paint. */
export function tellPhone(theme: Theme, page: string) {
  document.querySelector('meta[name="color-scheme"]')?.setAttribute("content", theme === "dark" ? "dark" : "light only");
  if (page) document.querySelector('meta[name="theme-color"]')?.setAttribute("content", page);
}
