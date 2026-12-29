// Task #787: FinLit's monthly data stories (backend finlit/datastory.py). Public, read-only; the same answer for everyone.
import { useQuery } from "@tanstack/react-query";
import { apiGet, type ApiError } from "../lib/api";

export type SectorRow = { sector: string; companies: number; debtFree: number; share: number | null; small: boolean };
export type SizeRow = { size: string; range: string; companies: number; debtFree: number; share: number | null };
export type StoryFigures = { counted: number; debtFree: number; share: number | null; lenders: number; noBalanceSheet: number;
  sectors: SectorRow[]; sizes: SizeRow[]; years: { year: string; companies: number }[] };
export type Story = { slug: string; path: string; month: string; monthText: string; title: string; dek: string; description: string; author: string;
  readOn: string; figures: StoryFigures; csv: string; markdown: string; lead: string[]; method: string[]; disclaimer: string;
  sources: { title: string; url: string }[] };
export type StoryCard = { slug: string; path: string; month: string; monthText: string; title: string; dek: string; readOn: string | null };

export const STORIES_LINE = "Original figures on listed Indian companies, worked out once a month from FinLit's own stored filings, each with its method, sources and a CSV table.";
// Task #913: the same words as the crawler page (backend/finlit/datastory.py OPENING and HOW; backend/tests/test_ai_answers_913.py compares them)
export const STORIES_OPENING = "FinLit's data stories are dated pages of original figures on listed Indian companies, made once a month. Each one answers a question from the company filings FinLit stores, and gives its method, its sources and its tables as a CSV file. They describe; they never advise.";
export const STORIES_HOW = [
  "The figures come from what listed companies file with the stock exchanges, as FinLit stores it. The method on each story says which figures it uses and which companies it leaves out.",
  "The figures are read once and stay fixed for the story's month, so a quoted figure still matches the page. Each story shows the day they were read.",
  "The tables can be downloaded as a CSV file. A story is free to quote with a link to it, citing FinLit Ventures and the date the figures were read.",
];
export const NOT_CLASSIFIED = "Not classified";

export const useStories = () => useQuery<{ stories: StoryCard[] }, ApiError>({
  queryKey: ["data-stories"], queryFn: () => apiGet("/api/data-stories"), staleTime: 3600_000,
});

export const useStory = (slug: string) => useQuery<Story, ApiError>({
  queryKey: ["data-story", slug], queryFn: () => apiGet(`/api/data-stories/${encodeURIComponent(slug)}`), staleTime: 3600_000, retry: false, enabled: !!slug,
});

/** "18 Dec 2026" from "2026-12-18" (read as a calendar day, never shifted by the visitor's time zone). */
export function storyDay(iso: string | null | undefined): string {
  const m = /^(\d{4})-(\d{2})-(\d{2})/.exec(iso || "");
  if (!m) return "";
  const months = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
  return `${Number(m[3])} ${months[Number(m[2]) - 1]} ${m[1]}`;
}

export const pct = (v: number | null | undefined) => (v == null ? "–" : `${v.toFixed(1)}%`);
export const num = (n: number) => n.toLocaleString("en-IN");
