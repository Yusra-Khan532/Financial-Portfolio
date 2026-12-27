/** Task #758 (soft 404s): the page the server sent before the app took over.
 *
 *  For every public page the server puts a plain-text copy inside #root (`<main data-seo="1">`, backend seo.inject) along with the page's own title.
 *  The app replaces it on start. Where the app then cannot load its own data (a company whose report is not stored yet, a slow or failed
 *  /api/stocks/<code> call), it showed only "This report is unavailable right now", and Google's renderer, which gives each call a short time,
 *  saw exactly that and counted the page as a soft 404 (86 /stocks/ pages in Search Console, 18 Dec 2026). Kept here, the server's copy is shown
 *  instead of an empty state, so people and search engines read the same facts the server gave. Only the first page of a visit has one. */
export type ServerPage = { path: string; title: string; node: HTMLElement };

let kept: ServerPage | null = null;

const norm = (p: string) => p.replace(/\/+$/, "") || "/";

/** The text is this address's own only when the canonical link the server sent with it says so. Offline, the service worker answers any address with
 *  the last page it saw (public/sw.js), and that page's text must never be shown under another address (task #922). */
function ownText(doc: Document): boolean {
  const c = doc.querySelector<HTMLLinkElement>('link[rel="canonical"]');
  if (!c) return false;
  const path = (p: string) => { try { return norm(decodeURIComponent(p)).toLowerCase(); } catch { return norm(p).toLowerCase(); } };   // /stocks/tcs is served as /stocks/TCS
  return path(new URL(c.href, doc.location.href).pathname) === path(doc.location.pathname);
}

/** Called once in main.tsx, before the app replaces #root. */
export function keepServerPage(doc: Document = document): void {
  const main = doc.querySelector<HTMLElement>("#root > main[data-seo]");
  kept = main && !main.hasAttribute("data-home") && ownText(doc) ? { path: norm(doc.location.pathname), title: doc.title.replace(/\s*\|\s*FinLit\s*$/, "").trim(), node: main.cloneNode(true) as HTMLElement } : null;
}

/** The server's copy of this address, if the visit started here; null on any other page. */
export function serverPage(path: string): ServerPage | null {
  return kept && kept.path === norm(path) ? kept : null;
}

/** Tests only. */
export function forgetServerPage(): void { kept = null; }
