// Task #753: the member's own shares for the sector pages. The preview drew a sample portfolio and watchlist ("preview only"); the site reads the member's:
// shares held (lib/myInvest sharesBody: what is left of the buys, as /my-investments reads it), the watchlists, today's quotes, and for each share its
// company name, sector and peer label from GET /api/sectors/pages/holdings. They go into the model where the preview kept its sample (D2.pf, D1.wl,
// D4.pfPeer, D4.wlPeer), in its row shape: [name, sector index or null, value, peer, change today %].
import { useMemo } from "react";
import { useQuery } from "@tanstack/react-query";
import { apiGet, useSearchQuotes, type ApiError } from "../lib/api";
import { quoteMap } from "../lib/globalSearch";
import { sharesBody } from "../lib/myInvest";
import { usePortfolio } from "../lib/portfolio";
import { useWatchlist } from "../lib/watchlist";
import type { SectorPagesData } from "./engine";

type Who = { date: string | null; who: Record<string, [string, number | null, string]> };
export type Holdings = { pf: unknown[][]; wl: unknown[][]; pfPeer: string[]; wlPeer: string[]; ready: boolean; key: string };

/** Rows in the preview's shape, from the member's symbols. Exported for the tests. */
export function holdingRows(syms: string[], who: Who["who"], price: (s: string) => { price: number | null; chg: number | null } | undefined, qty?: Map<string, number>) {
  const rows: unknown[][] = [], peers: string[] = [];
  for (const s of syms) {
    const w = who[s]; const q = price(s);
    const name = w?.[0] || s;
    const p = q?.price ?? null;
    const val = qty ? (p != null && (qty.get(s) ?? 0) > 0 ? (qty.get(s) as number) * p : null) : p;
    rows.push([name, w ? w[1] : null, val, w?.[2] ?? "-", q?.chg ?? null]);
    peers.push(w?.[2] ?? "-");
  }
  return { rows, peers };
}

export function useSectorHoldings(enabled: boolean): Holdings {
  const held = usePortfolio().holdings;
  const book = useMemo(() => sharesBody(held).shares, [held]);
  const pfSyms = useMemo(() => {
    const left = new Set(book.map((x) => x.symbol));
    return [...new Set(held.filter((x) => x.owned !== false).map((x) => x.symbol.toUpperCase()))].filter((s) => left.has(s));
  }, [held, book]);
  const wl = useWatchlist();
  const wlSyms = useMemo(() => [...new Set(wl.lists.flatMap((l) => l.symbols.map((x) => x.toUpperCase())))], [wl]);
  const all = useMemo(() => [...new Set([...pfSyms, ...wlSyms])].sort(), [pfSyms, wlSyms]);
  const key = all.join(",");
  const who = useQuery<Who, ApiError>({
    queryKey: ["sector-pages", "holdings", key], enabled: enabled && all.length > 0, staleTime: 3_600_000, retry: 1,
    queryFn: () => apiGet<Who>(`/api/sectors/pages/holdings?symbols=${encodeURIComponent(key)}`),
  });
  const quotes = useSearchQuotes(enabled && all.length > 0);
  return useMemo(() => {
    const qm = quoteMap(quotes.data);
    const price = (s: string) => { const q = qm.get(s); return q ? { price: q.price ?? null, chg: q.chg ?? null } : undefined; };
    const qty = new Map(book.map((x) => [x.symbol, x.qty ?? 0]));
    const w = who.data?.who ?? {};
    const pf = holdingRows(pfSyms, w, price, qty), wlr = holdingRows(wlSyms, w, price);
    // ready once the names, sectors and prices are in (or failed: a share then shows by ticker, with no sector or value, and the page still opens)
    const ready = all.length === 0 || ((who.isSuccess || who.isError) && (quotes.isSuccess || quotes.isError));
    return { pf: pf.rows, wl: wlr.rows, pfPeer: pf.peers, wlPeer: wlr.peers, ready, key };
  }, [all.length, book, key, pfSyms, wlSyms, who.data, who.isSuccess, who.isError, quotes.data, quotes.isSuccess, quotes.isError]);
}

/** The server's model with the member's holdings put in. */
export function withHoldings(d: SectorPagesData, h: Holdings): SectorPagesData {
  return { ...d, D1: { ...d.D1, wl: h.wl }, D2: { ...d.D2, pf: h.pf }, D4: { ...d.D4, pfPeer: h.pfPeer, wlPeer: h.wlPeer } };
}
