// Task #666 (the owner, 27 Dec 2026: "make it more fast"): the first page opened is drawn as soon as its file is here. React keeps a loading screen up for at
// least 0.3 s once shown (its own fixed pause before it retries what was waiting), so a page whose file came sooner stood ready and unseen. A plain redraw of
// the place that waits is not held back, so the file's arrival asks for one. Only for the first page that
// is waited for: later ones, whose files are often in the browser's
// store already, keep React's pause, so that no loading screen flickers.
let arrivals = 0, done = false;
const waiting = new Set<() => void>();

/** How long the first page waits for the site's fonts, at most. On a slow phone they come up to 0.45 s after the page's file, which itself comes sooner than before. */
export const FONTS_WAIT_MS = 500;

/** A page's file is here (lib/resilience lazyPage hands it on once this resolves). While the site's fonts are still coming, the first page waits for them, so
 *  that a heading is not drawn in a stand-in font and wrapped anew a moment later. Then the redraw, in a turn of its own: React marks the file as loaded first. */
export async function pageArrived(): Promise<void> {
  if (done) return;
  const fonts = document.fonts;
  if (fonts?.status === "loading") await Promise.race([fonts.ready, new Promise((r) => setTimeout(r, FONTS_WAIT_MS))]);
  setTimeout(() => { arrivals += 1; waiting.forEach((f) => f()); }, 0);
}
export const arrivalsSoFar = () => arrivals;

/** Called by the loading screen while it is up: `redraw` runs when a file arrives, or at once when one came since `since`. Returns the clean-up; the first
 *  loading screen to go ends it for good. */
export function whileWaiting(redraw: () => void, since: number): () => void {
  if (done) return () => undefined;
  waiting.add(redraw);
  if (arrivals !== since) redraw();
  return () => { waiting.delete(redraw); if (arrivals) done = true; };
}
/** For tests: a new page load. */
export function resetFirstPage(): void { arrivals = 0; done = false; waiting.clear(); }
