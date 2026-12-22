// S6 (task #666): the one answer asked for as the site starts (lib/earlyData), kept for the page that waits for it. The page's first own request for
// that address takes it over (lib/api apiGet) instead of asking again, answer or failure alike, so a refusal (429) reaches the page as its own and
// its wait (Retry-After; lib/retryRules, task #922) is kept: the server is never asked twice.
const KEEP_MS = 30_000;
let held: { path: string; answer: Promise<unknown>; at: number } | null = null;

export function startEarly(path: string, answer: Promise<unknown>): void {
  answer.catch(() => {});   // no "unhandled" error if the page never asks
  held = { path, answer, at: Date.now() };
}
/** The early answer for this address, once; null when there is none, or it is old. */
export function takeEarly(path: string): Promise<unknown> | null {
  if (!held || held.path !== path) return null;
  const h = held;
  held = null;
  return Date.now() - h.at < KEEP_MS ? h.answer : null;
}
