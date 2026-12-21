// Made by scripts/make-logo-900.py from the PNGs attached to task #900 (docs/design/logo-900/source-*.png); do not edit by hand.
// Task #900 (21 Dec 2026): the FinLit mark, three faces of a prism and the gold growth arrow, as public/brand/finlit-mark-{light,dark}.svg
// draw it (the dark file has the same shapes in its own colours); markPaths553.test.ts and logo900.test.ts check they still match both files.
// Used by the loading animation (LogoLoader), the first-load splash (index.html, lib/splash.tsx), the landing page's opening animation and
// the launch page. It replaces the 6 Dec 2026 pack's mark (task #553) and, before it, the 28 Nov 2026 logo with the walking figure.
export const MARK_VIEWBOX = "0 0 433 367";
/** The left face, the right face and the bottom face, as polygon points (apex, then round). */
export const MARK_LEFT = "245.6,9.5 279.3,248.8 54.5,335.4";
export const MARK_RIGHT = "245.6,9.5 431.7,335.3 279.3,248.8";
export const MARK_BOTTOM = "54.5,335.4 279.3,248.8 431.7,335.3";
/** The prism's four corners: the apex, bottom left, bottom right and the inner corner where the three faces meet. */
export const MARK_CORNERS = { apex: "245.6,9.5", bl: "54.5,335.4", br: "431.7,335.3", inner: "279.3,248.8" } as const;
/** The gold arrow that sweeps up across the prism. */
export const MARK_ARROW = "M121.8 357.7C105.1 357 87.8 354.4 72.8 350.1C62.5 347.2 53.6 343.8 44 339.1C29.8 332.2 18.6 324.3 8.6 314.4C4.1 310 0.5 305.9 0.5 305.3C0.5 305.1 1.3 304.4 2.3 303.6L4.2 302.2L7.8 305.5C44.4 338.3 104.4 351.4 165.3 339.9C192.3 334.8 220.9 324.2 242.5 311.3C292.4 281.5 335.8 231 362.7 171.4C367.9 160.1 372.9 147.3 372.3 147.1C372.1 147 367.2 145.5 361.6 143.7C355.9 142 351.2 140.3 351 140.1C350.9 139.8 350.7 139.4 350.7 139.1C350.7 138.5 406.9 82.3 407.4 82.3C407.6 82.3 408 82.5 408.4 82.7L409 83.1L413.6 121.3C416.7 147.5 418 159.7 417.8 160.1C417.6 160.4 417.2 160.6 416.8 160.7C416.5 160.8 411.1 159.2 404.9 157.3C398.6 155.3 393.4 153.8 393.3 153.9C393.2 154.1 392.3 156.2 391.3 158.7C371.5 209.4 343.8 253.1 310.9 285.3C288 307.8 264.2 324 237 335.6C205.7 349.1 173.8 356.4 140.4 357.7C131.6 358.1 131.2 358.1 121.8 357.7Z";
/** Each theme's colours, from the PNGs: left, right and bottom face, then the arrow. */
export const MARK_COLOURS = { light: ["#8EDDB4", "#2E8B5E", "#52AF80", "#C9A24E"], dark: ["#8EDDB4", "#2E8B5E", "#52AF80", "#D4B26A"] } as const;
