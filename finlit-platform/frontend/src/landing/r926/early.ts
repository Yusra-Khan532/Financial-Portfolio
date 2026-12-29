// S6 (task #666): the landing page's own file, fetched once for everyone who needs it. main.tsx waits for it before the first draw on "/", so the page is
// drawn once: without that the app drew a loading screen first and then the whole page, two rounds of work on a slow phone.
type Landing = typeof import("./Landing926").default;
let page: Landing | null = null;

/** How long the first draw waits for the file. It is asked for in the page head (public/theme-init.js), so it is normally there already; when it is not,
 *  the app draws its header and the loading screen as before, and the page follows. */
export const LANDING_WAIT_MS = 1500;

export const loadLanding = () => import("./Landing926").then((m) => { page = m.default; return m; });

/** The page, when its file has arrived; null before that. */
export const landingPage = (): Landing | null => page;

/** Resolves when the file is here, could not be fetched, or took too long: never rejects, so the app is always drawn. */
export function landingReady(load: () => Promise<unknown> = loadLanding, wait = LANDING_WAIT_MS): Promise<void> {
  return new Promise((done) => {
    const late = setTimeout(done, wait);
    load().catch(() => undefined).finally(() => { clearTimeout(late); done(); });
  });
}
