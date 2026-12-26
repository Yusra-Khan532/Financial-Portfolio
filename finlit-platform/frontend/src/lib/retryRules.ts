/** Task #922: how a page's own data call is asked again. The server says how long to wait (Retry-After, in seconds; lib/api puts it on the error as
 *  `body.retryAfter`), and nothing here asks sooner than that. */
type Failure = { status?: number; body?: { retryAfter?: number } } | null | undefined;
const told = (e: unknown) => (e as Failure)?.body?.retryAfter || 0;
const code = (e: unknown) => (e as Failure)?.status;

/** Up to a second more, by chance, so the blocks of a page that were refused in the same moment do not all come back in the same moment. */
const spread = () => Math.random() * 1000;
const usual = (n: number) => Math.min(1000 * 2 ** n, 30_000);   // React Query's own

/** React Query's `retry`, for the quick repeats of a call that failed: never for a "not found" or a refusal (429), nor when the server asks for more than 10 s. */
export const quickRetry = (max: number) => (n: number, e: unknown): boolean => code(e) !== 404 && code(e) !== 429 && told(e) <= 10 && n < max;
/** Its `retryDelay`: the server's time when it gave one, else React Query's own (1 s, 2 s, 4 s ...). */
export const quickDelay = (n: number, e: unknown): number => (told(e) ? told(e) * 1000 + spread() : usual(n));

/** The longest wait of the server's that a block sits out on its "loading" picture; a longer one ("database unavailable", 60 s) keeps the usual wait. */
export const LONGEST_WAIT_S = 10;
/** The default `retryDelay` of every call (main.tsx; the report's sections, lib/api retryDelayMs): a busy or failing server (429, 5xx) that says when to
 *  come back is asked again then and not sooner. Before, a 503 with "Retry-After: 5" was asked again after 1 to 1.5 s (23 Dec 2026). It changes when a
 *  call is repeated, never how often: that is each call's own `retry`. */
export const politeDelay = (n: number, e: unknown, own: (n: number) => number = usual): number => {
  const s = code(e) ?? 0;
  return (s === 429 || s >= 500) && told(e) > 0 && told(e) <= LONGEST_WAIT_S ? told(e) * 1000 + spread() : own(n);
};

/** The slower repeats while the server's own text stands in for the page (components/KeptText). */
export const KEPT_TRIES = 8;
/** The wait before the next one in ms, or null when asking again would not help (a 4xx other than a time-out or a refusal, or KEPT_TRIES used up). */
export function keptDelay(tries: number, e: unknown): number | null {
  const s = code(e);
  if (tries >= KEPT_TRIES || (s !== undefined && s >= 400 && s < 500 && s !== 408 && s !== 429)) return null;
  return told(e) ? told(e) * 1000 : Math.min(15_000 * 2 ** tries, 60_000);
}
