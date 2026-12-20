/** Load a part of the site that is not needed for the first paint (the search window, Ask FinLit AI) once the browser has nothing else to do, so it
 *  is ready before the visitor clicks, without being in the first download. Errors are ignored here: opening the part loads it again (with its retry).
 *
 *  S6 (task #666): the wait starts at the visitor's first sign of life on the page (a pointer moving or pressed, a touch, a key, a wheel), not at
 *  the page's load. Before, every page fetched these parts (three scripts and three style sheets) about 2.5 s after it opened, whether or not anyone
 *  was there: a search engine's renderer fetched them for every page it drew (Google's crawl of 13 Dec 2026 was 38% scripts), and they shared the
 *  phone's line with the page's own late calls. A visitor moves, scrolls or touches long before reaching for search or the AI button, so for them it
 *  is ready as before; a click on search or the AI button loads it at once in any case. */
// Not "scroll": the page scrolls itself too (a report keeping its place while sections open), which says nobody is there. A person scrolls by touch,
// wheel, pointer or key, each of which is here.
const SIGNS = ["pointermove", "pointerdown", "touchstart", "keydown", "wheel"] as const;

export function preloadWhenIdle(load: () => Promise<unknown>, delayMs = 2500): () => void {
  if (typeof window === "undefined") return () => {};
  let idle: number | undefined, timer: number | undefined, done = false;
  const run = () => { void load().catch(() => {}); };
  const start = () => {
    if (done) return;
    done = true;
    for (const e of SIGNS) window.removeEventListener(e, start, true);
    timer = window.setTimeout(() => {
      const ric = (window as Window & { requestIdleCallback?: (cb: () => void, o?: { timeout: number }) => number }).requestIdleCallback;
      if (ric) idle = ric(run, { timeout: 5000 });
      else run();
    }, delayMs);
  };
  for (const e of SIGNS) window.addEventListener(e, start, { capture: true, passive: true });
  return () => {
    done = true;
    for (const e of SIGNS) window.removeEventListener(e, start, true);
    window.clearTimeout(timer);
    const cic = (window as Window & { cancelIdleCallback?: (id: number) => void }).cancelIdleCallback;
    if (idle !== undefined && cic) cic(idle);
  };
}
