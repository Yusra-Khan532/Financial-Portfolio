export type Theme = "dark" | "light";

export const THEME_STORAGE_KEY = "finlit-theme";

export function readStoredTheme(): Theme | null {
  try {
    const value = localStorage.getItem(THEME_STORAGE_KEY);
    return value === "dark" || value === "light" ? value : null;
  } catch { return null; }
}

/** A first visit opens in the light theme whatever the device prefers; the visitor's own choice (the sun / moon button) is kept after that. */
export const DEFAULT_THEME: Theme = "light";
/** Task #926: the redesigned landing page (with its Compare page and plans view) opens dark for a visitor who has not chosen; every other page stays
 *  light for them, as before. public/theme-init.js has the same rule for the first paint. */
export const defaultThemeFor = (pathname: string): Theme => (pathname === "/" ? "dark" : DEFAULT_THEME);
