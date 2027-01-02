import { useEffect } from "react";

/** Per-page title and description (the old site had one static title for every page). */
let siteDescription: string | null = null;   // the description the page loaded with: pages that set none go back to it, so a stale one never lingers

// The canonical address the server sent, and the page it was sent for (main.tsx imports this file, so both are read before any navigation).
const canonicalLink = () => document.querySelector<HTMLLinkElement>('link[rel="canonical"]');
const served = typeof document === "undefined" ? null : { page: oneAddress(location.pathname), href: canonicalLink()?.href, ...servedWords() };

/** The title and description the server wrote for this address (backend seo.py: the words people search for, with the page's own figures). Null on a page
 *  the server sent without its own text (the account pages), and offline, when the service worker answers with another address's page (task #922). */
function servedWords(): { title: string | null; description: string | null } {
  const c = canonicalLink();
  const own = !!document.querySelector("#root > main[data-seo]") && !!c && oneAddress(plain(new URL(c.href, location.href).pathname)) === oneAddress(plain(location.pathname));
  return { title: (own && document.title) || null, description: (own && document.querySelector<HTMLMetaElement>('meta[name="description"]')?.content) || null };
}
function plain(p: string): string { try { return decodeURIComponent(p); } catch { return p; } }

/** The page's own name for itself while the tab shows the server's title (null: the tab shows the page's own). */
let ownTitle: string | null = null, shownTitle: string | null = null;

/** The title the server sent, when this address is the one it was sent for. */
export function servedTitle(): string | null {
  return served?.title && oneAddress(location.pathname) === served.page ? served.title : null;
}

/** The page's name for the visit figures (lib/analytics.ts): always the page's own short title, as before, whichever title the tab shows. */
export function pageTitle(): string {
  const t = document.title || "";
  return ownTitle !== null && t === shownTitle ? ownTitle : t;
}

/** A page's one address: no double or trailing slash, a company's or an ETF's symbol in capitals, a company list's letter small (as seo.py writes them). */
export function oneAddress(pathname: string): string {
  const [head, value, ...rest] = pathname.replace(/%26/g, "&").split("/").filter(Boolean);   // an in-app link writes M&M as M%26M; the server writes "&"
  if (!head) return "/";
  const one = value === undefined ? [] : [head === "stocks" || head === "etfs" ? value.toUpperCase() : head === "companies" ? value.toLowerCase() : value];
  return "/" + [head, ...one, ...rest].join("/");
}

/** `whole`: the page's full tab title when the server writes it with the page's data (a fund's page, task #922), so the tab reads the same whether the
 *  visit starts there or comes from another page. `title` stays the page's name in the visit figures. */
export function useDocTitle(title: string, description?: string, whole?: string) {
  useEffect(() => {
    // The page a visit starts on keeps the title and description the server sent. Google draws the page before it reads them, so replacing them here
    // put "Tata Consultancy Services Ltd research" and the home page's slogan in search in place of the words written for it (25 Dec 2026).
    const kept = servedTitle();
    const shown = kept ?? whole;
    ownTitle = shown ? `${title} · FinLit` : null;
    shownTitle = shown ?? null;
    document.title = shown ?? `${title} · FinLit`;
    let m = document.querySelector<HTMLMetaElement>('meta[name="description"]');
    if (siteDescription === null) siteDescription = m?.content ?? "";
    const text = (kept && served?.description) || description || siteDescription;
    if (!m && text) { m = document.createElement("meta"); m.name = "description"; document.head.appendChild(m); }
    if (m && text) m.content = text;
    // The canonical address: the server's own for the page it was sent for (/stocks/tcs is served with /stocks/TCS, and this used to change it back to
    // the address in the bar, so a search engine that draws the page read two); after an in-app navigation, the new page's one address on the same host.
    const c = canonicalLink(), page = oneAddress(location.pathname);
    if (c) c.href = served?.href && page === served.page ? served.href : new URL(page, c.href).href;
  }, [title, description, whole]);
}
