import { keepPreviousData, useQuery } from "@tanstack/react-query";
import { apiGet, type ApiError } from "./api";

/** Market indices from /api/indices: every NSE and BSE index with today's level and valuation (public),
 *  and each index's daily P/E, P/B and dividend yield for up to five years (Gold). */
export type IndexRow = {
  code: string; name: string; group: "Broad market" | "Sector" | "Strategy & theme" | "Volatility"; exchange: "NSE" | "BSE";
  close: number | null; changePct: number | null; points: number | null; open: number | null; high: number | null; low: number | null;
  pe: number | null; pb: number | null; divYield: number | null; date: string | null;
  /** "dhan": live level, move and range (time = Dhan's last update); "finedge": last close. P/E, P/B and yield are always FinEdge's, of valDate. */
  source?: "dhan" | "finedge" | /** Dhan's closing level of `date`, kept until FinEdge files that day (task #660, O1) */ "close"; time?: string | null; valDate?: string | null;
};
export type IndexFeed = { items: IndexRow[]; key: string[]; asOf: string | null; marketOpen: boolean; live?: boolean };
export type Stat = { now: number; median: number; mean: number; sd: number; min: number; max: number; pctile: number; n: number };
export type IndexHistory = {
  code: string; name: string; years: number; from: string | null; to: string | null;
  rows: { d: string; pe: number | null; pb: number | null; dy: number | null }[];
  stats: { pe: Stat | null; pb: Stat | null; dy: Stat | null };
};

/** Task #748 rework (17 Dec 2026): an index level is live only while the market is open AND the row is today's Dhan reading. Until Dhan answers,
 *  the feed holds FinEdge's last close (16 Dec's on the morning of 17 Dec), which reads "close of 16 Dec", never "live". */
export const isLive = (feed: IndexFeed | null | undefined, row: IndexRow | null | undefined): boolean => !!feed?.marketOpen && row?.source === "dhan";
/** Task #660 (O1): the row's own date when it is older than the page's (the feed's newest), else null: a level never stands under a later day's date. */
export const olderDate = (feed: IndexFeed | null | undefined, row: Pick<IndexRow, "date"> | null | undefined): string | null =>
  (row?.date && feed?.asOf && row.date.slice(0, 10) < feed.asOf.slice(0, 10) ? row.date.slice(0, 10) : null);
/** The Nifty 50 row of the feed. */
export const niftyOf = (feed: IndexFeed | null | undefined): IndexRow | undefined => feed?.items?.find((r) => r.code === "NIF50");

/** Refreshed every minute while the page is open; the server keeps a saved copy, so this answers at once. */
export const useIndices = (enabled = true) =>
  useQuery<IndexFeed, ApiError>({ queryKey: ["indices"], queryFn: () => apiGet("/api/indices"), enabled, staleTime: 30_000, refetchInterval: 60_000, retry: 1 });

export const useIndexHistory = (code: string, years: number, enabled = true) =>
  useQuery<IndexHistory, ApiError>({
    queryKey: ["index-history", code, years], queryFn: () => apiGet(`/api/indices/${encodeURIComponent(code)}/valuation?years=${years}`),
    enabled: enabled && !!code, staleTime: 3_600_000, placeholderData: keepPreviousData, retry: (n, e) => e.status >= 500 && n < 1,
  });
