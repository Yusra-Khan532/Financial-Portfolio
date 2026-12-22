// Made by scripts/make-logo-900.py from the PNGs attached to task #900 (docs/design/logo-900/source-*.png); do not edit by hand.
// Task #900: where the logo files are and their shape, in one place for the header, the phone menu and the footer. The files keep their names;
// the ?v= mark makes browsers and Cloudflare (both keep /brand/ files for 4 hours) fetch the new files at once.
// ?v=901, not 900: Cloudflare had kept the old light file under ?v=900, asked for before the deploy (see LOCKUP_VERSION in the generator).
export const LOCKUP_LIGHT = "/brand/finlit-lockup-light.svg?v=901";
export const LOCKUP_DARK = "/brand/finlit-lockup-dark.svg?v=901";
/** The lockup's width : height (its frame, 1268 x 372 units). */
export const LOCKUP_RATIO = 1268 / 372;
/** The lockup's width in px for a height in px, to 0.1 px. */
export const lockupWidth = (h: number) => Math.round(LOCKUP_RATIO * h * 10) / 10;
