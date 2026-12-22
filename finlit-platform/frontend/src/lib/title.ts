import { useEffect } from "react";

/** Per-page title and description (the old site had one static title for every page). */
let siteDescription: string | null = null;   // the description the page loaded with: pages that set none go back to it, so a stale one never lingers

// The canonical address the server sent, and the page it was sent for (main.tsx imports this file, so both are read before any navigation).
const canonicalLink = () => document.querySelector<HTMLLinkElement>('link[rel="canonical"]');
const served = typeof document === "undefined" ? null : { page: oneAddress(location.pathname), href: canonicalLink()?.href };

/** A page's one address: no double or trailing slash, a company's or an ETF's symbol in capitals, a company list's letter small (as seo.py writes them). */
export function oneAddress(pathname: string): string {
  const [head, value, ...rest] = pathname.replace(/%26/g, "&").split("/").filter(Boolean);   // an in-app link writes M&M as M%26M; the server writes "&"
  if (!head) return "/";
  const one = value === undefined ? [] : [head === "stocks" || head === "etfs" ? value.toUpperCase() : head === "companies" ? value.toLowerCase() : value];
  return "/" + [head, ...one, ...rest].join("/");
}

export function useDocTitle(title: string, description?: string) {
  useEffect(() => {
    document.title = `${title} · FinLit`;
    let m = document.querySelector<HTMLMetaElement>('meta[name="description"]');
    if (siteDescription === null) siteDescription = m?.content ?? "";
    const text = description || siteDescription;
    if (!m && text) { m = document.createElement("meta"); m.name = "description"; document.head.appendChild(m); }
    if (m && text) m.content = text;
    // The canonical address: the server's own for the page it was sent for (/stocks/tcs is served with /stocks/TCS, and this used to change it back to
    // the address in the bar, so a search engine that draws the page read two); after an in-app navigation, the new page's one address on the same host.
    const c = canonicalLink(), page = oneAddress(location.pathname);
    if (c) c.href = served?.href && page === served.page ? served.href : new URL(page, c.href).href;
  }, [title, description]);
}
