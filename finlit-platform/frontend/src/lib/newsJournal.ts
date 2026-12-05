// Task #535: the FinLit News Journal's data (backend: finlit/newsjournal.py). World and market news posts written by the FinLit team, shown on
// /news/journal beside the live exchange feed. Only published posts come back from the public routes; the Console reads drafts too.
// (The Trading Lab's trading journal is a different feature: lib/lab, /api/lab/journal.)
import { useQuery } from "@tanstack/react-query";
import { apiGet, type ApiError } from "./api";
import { dateFormat } from "./format";

export const REGIONS = ["India", "Global", "Americas", "Europe", "Asia-Pacific", "Middle East & Africa"] as const;
export type Region = (typeof REGIONS)[number];

export interface JournalSource { title: string; url?: string; publisher?: string; date?: string }
/** One card in the list: no body. */
export interface JournalCard {
  id: number; slug: string; title: string; summary: string; region: string; tags: string[]; author: string;
  publishedAt: string | null; updatedAt: string | null; sourceCount: number; readMinutes: number;
}
export interface JournalPost extends JournalCard { bodyHtml: string; sources: JournalSource[]; disclaimer?: string }
export interface JournalList { items: JournalCard[]; count: number; total: number; offset: number; regions: [string, number][]; disclaimer: string; note?: string }

export const journalPath = (slug: string) => `/news/journal/${encodeURIComponent(slug)}`;

export const useJournal = (region = "", limit = 20) =>
  useQuery<JournalList, ApiError>({
    queryKey: ["news-journal", region, limit], staleTime: 120_000, retry: 1,
    queryFn: () => apiGet(`/api/news-journal?limit=${limit}${region ? `&region=${encodeURIComponent(region)}` : ""}`),
  });

export const useJournalPost = (slug: string) =>
  useQuery<JournalPost, ApiError>({
    queryKey: ["news-journal-post", slug], enabled: !!slug, staleTime: 120_000,
    queryFn: () => apiGet(`/api/news-journal/${encodeURIComponent(slug)}`),
    retry: (n, e) => e.status !== 404 && n < 1,   // a post that is not published says so at once
  });

/** "5 Dec 2026" in India time; "" when there is no date. */
export function journalDay(iso: string | null | undefined): string {
  if (!iso) return "";
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return "";
  return dateFormat({ day: "numeric", month: "short", year: "numeric", timeZone: "Asia/Kolkata" }).format(d);
}

/** "Updated 6 Dec 2026" only when the post changed on a later day than it was published. */
export function updatedLine(p: Pick<JournalCard, "publishedAt" | "updatedAt">): string {
  const a = journalDay(p.publishedAt), b = journalDay(p.updatedAt);
  return b && a && a !== b ? `Updated ${b}` : "";
}

/** Only https links are drawn (the server refuses others; this guards the page as well). */
export const httpsUrl = (u?: string | null): string | null => (u && /^https:\/\/[^\s"'<>]+$/i.test(u) ? u : null);

/** The host of a source link, to show where it leads ("example.com"). */
export function hostOf(u?: string | null): string {
  try { return u ? new URL(u).hostname.replace(/^www\./, "") : ""; } catch { return ""; }
}
