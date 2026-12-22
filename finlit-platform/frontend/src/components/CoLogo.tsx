// A company's logo beside its name, everywhere a company is named (task 71). One shared list (the search list's logo paths, loaded once and kept) serves every place on the page;
// a company without a logo, or a logo that fails to load, shows the same coloured initials tile the site always used. Decorative (alt=""): the name next to it says who it is.
import { useContext } from "react";
import { QueryClientContext, useQuery } from "@tanstack/react-query";
import { apiGet, type ApiError } from "../lib/api";
import type { Quotes } from "../lib/globalSearch";
import { Logo } from "./search/parts";
import { logoFor } from "../lib/logoCdn";

/** symbol -> logo path for one quotes list, built once per list and shared by every logo on the page (task #522: each logo used to rebuild it from
 *  thousands of rows on every render, so a 50-row table re-rendering on a key press rebuilt it 50 times). */
const logoMaps = new WeakMap<Quotes, Map<string, string>>();
export function logoMapOf(q: Quotes): Map<string, string> {
  let m = logoMaps.get(q);
  if (m) return m;
  m = new Map<string, string>();
  for (const r of q?.rows || []) { const src = logoFor(String(r[0]), r[6], q?.logoCdn, (r as unknown[])[7] as string | null | undefined, q?.logoCdnSkip); if (src) m.set(String(r[0]).toUpperCase(), src); }
  if (q && typeof q === "object") logoMaps.set(q, m);
  return m;
}

/** symbol -> logo path, from the one search-quotes request the whole site shares. */
export function useLogoMap(enabled = true): Map<string, string> | undefined {
  // A tree without the data provider (a unit test of one table) simply has no logos: the initials tile shows. The provider never comes or goes in a live page, so the hook order is stable.
  const qc = useContext(QueryClientContext);
  if (!qc) return undefined;
  // eslint-disable-next-line react-hooks/rules-of-hooks
  return useQuery<Quotes, ApiError, Map<string, string>>({
    queryKey: ["search-quotes"], queryFn: () => apiGet("/api/search/quotes"), enabled, staleTime: 300_000, gcTime: 600_000, retry: 1,
    select: logoMapOf,
  }).data;
}

/** The logo (or initials) of one company. `size` in px: 20 to 24 in tables and lists, 32 to 40 in cards, 48 or more in a company header. */
export function CoLogo({ symbol, name, size = 24, inline = false }: { symbol: string; name?: string | null; size?: number; inline?: boolean }) {
  const m = useLogoMap();
  const logo = <Logo src={m?.get(symbol.toUpperCase()) ?? null} name={name || symbol} kind="stock" size={size} />;
  return inline ? <span className="cl-in">{logo}</span> : logo;   // `inline`: sits in a line of text, centred on it, with a gap before the name
}

/** The fund houses' logo map alone (S6, task #666): the same answer with no company asked for, 2 KB instead of the whole list's 104 KB. */
export const AMC_LOGOS = { queryKey: ["search-quotes", "for", ""], queryFn: () => apiGet<Quotes>("/api/search/quotes?symbols="), staleTime: 300_000, gcTime: 600_000, retry: 1 };

/** Logo.dev's required credit (free plan, commercial site): shown in the footer only while the server sends a Logo.dev key, i.e. only when its
 *  logos can appear. Reads the shared quotes list, or the fund pages' logo map, from the cache; it never fetches either just for the footer. */
export function LogoCredit() {
  const qc = useContext(QueryClientContext);
  if (!qc) return null;
  // eslint-disable-next-line react-hooks/rules-of-hooks
  const key = useQuery<Quotes, ApiError, string | null>({ queryKey: ["search-quotes"], queryFn: () => apiGet("/api/search/quotes"), enabled: false, select: (q) => q?.logoCdn ?? null }).data;
  // eslint-disable-next-line react-hooks/rules-of-hooks
  const fund = useQuery<Quotes, ApiError, string | null>({ ...AMC_LOGOS, enabled: false, select: (q) => q?.logoCdn ?? null }).data;
  return key || fund ? <span className="logo-credit"><a href="https://logo.dev" target="_blank" rel="noopener">Logos provided by Logo.dev</a></span> : null;
}
