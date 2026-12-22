// S6 (task #666): the one answer asked for as the site starts (lib/earlyData), kept for the page that waits for it. The page's first own request for
// that address takes it over (lib/api apiGet) instead of asking again, answer or failure alike, so a refusal (429) reaches the page as its own and
// its wait (Retry-After; lib/retryRules, task #922) is kept: the server is never asked twice.
const KEEP_MS = 30_000;
let held: { path: string; answer: Promise<unknown>; until: number } | null = null;

/** Holds the answer for 30 s; a refusal until the server's own wait has passed (Retry-After, in seconds), when that is longer: a page whose script
 *  arrives late must not ask again before then. */
export function startEarly(path: string, answer: Promise<unknown>): void {
  const h = { path, answer, until: Date.now() + KEEP_MS };
  held = h;
  answer.catch((e: { body?: { retryAfter?: number } } | null) => {   // also: no "unhandled" error if the page never asks
    h.until = Math.max(h.until, Date.now() + (e?.body?.retryAfter || 0) * 1000);
  });
}
/** The early answer for this address, once; null when there is none, or it is too old. */
export function takeEarly(path: string): Promise<unknown> | null {
  if (!held || held.path !== path) return null;
  const h = held;
  held = null;
  return Date.now() < h.until ? h.answer : null;
}
