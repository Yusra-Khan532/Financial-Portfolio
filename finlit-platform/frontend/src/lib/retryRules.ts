/** Task #922: how a page's own data call is asked again. The server says how long to wait (Retry-After, in seconds; lib/api puts it on the error as
 *  `body.retryAfter`), and nothing here asks sooner than that. */
type Failure = { status?: number; body?: { retryAfter?: number } } | null | undefined;
const told = (e: unknown) => (e as Failure)?.body?.retryAfter || 0;
const code = (e: unknown) => (e as Failure)?.status;

/** React Query's `retry`, for the quick repeats of a call that failed: never for a "not found" or a refusal (429), nor when the server asks for more than 10 s. */
export const quickRetry = (max: number) => (n: number, e: unknown): boolean => code(e) !== 404 && code(e) !== 429 && told(e) <= 10 && n < max;
/** Its `retryDelay`: the server's time when it gave one, else React Query's own (1 s, 2 s, 4 s ...). */
export const quickDelay = (n: number, e: unknown): number => (told(e) ? told(e) * 1000 : Math.min(1000 * 2 ** n, 30_000));

/** The slower repeats while the server's own text stands in for the page (components/KeptText). */
export const KEPT_TRIES = 8;
/** The wait before the next one in ms, or null when asking again would not help (a 4xx other than a time-out or a refusal, or KEPT_TRIES used up). */
export function keptDelay(tries: number, e: unknown): number | null {
  const s = code(e);
  if (tries >= KEPT_TRIES || (s !== undefined && s >= 400 && s < 500 && s !== 408 && s !== 429)) return null;
  return told(e) ? told(e) * 1000 : Math.min(15_000 * 2 ** tries, 60_000);
}
