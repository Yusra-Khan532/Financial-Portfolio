// Task #496: the company history timeline's data (backend: finlit/milestones.py). The card list is light and loads with the section; a milestone's
// full report is asked for only when a reader selects it (the task: "Full historical content should only load when a milestone is selected").
import { useQuery } from "@tanstack/react-query";
import { apiGet, type ApiError } from "./api";

/** One card: what is visible without clicking. */
export interface MilestoneCard { id: number; year: number; date: string | null; category: string; title: string; summary: string; order: number }

/** A part of the full report. Only parts with content are sent, in the task's order (overview, background, developments, achievements,
 *  significance, media, sources). */
export type MilestoneSection =
  | { key: "overview" | "background" | "significance"; title: string; text: string }
  | { key: "developments"; title: string; items: { date?: string; text: string }[] }
  | { key: "achievements"; title: string; items: string[] }
  | { key: "media"; title: string; images: { url: string; caption?: string; credit?: string }[]; documents: { url: string; title?: string }[] }
  | { key: "sources"; title: string; items: { title?: string; url?: string; publisher?: string; date?: string }[] };

export interface MilestoneReport extends MilestoneCard { sections: MilestoneSection[]; disclaimer?: string; updatedAt?: string | null }
export interface MilestoneList { symbol: string; items: MilestoneCard[]; count: number; disclaimer: string; note?: string }

const base = (symbol: string) => `/api/stocks/${encodeURIComponent(symbol)}/milestones`;

export const useMilestones = (symbol: string) =>
  useQuery<MilestoneList, ApiError>({ queryKey: ["milestones", symbol], queryFn: () => apiGet(base(symbol)), enabled: !!symbol, staleTime: 300_000, retry: 1 });

/** The full report of one milestone; nothing is fetched until one is selected (id null). */
export const useMilestone = (symbol: string, id: number | null) =>
  useQuery<MilestoneReport, ApiError>({ queryKey: ["milestone", symbol, id], queryFn: () => apiGet(`${base(symbol)}/${id}`), enabled: !!symbol && id != null, staleTime: 300_000,
    retry: (n, e) => e.status !== 404 && n < 1 });   // a milestone taken down says so at once

/** The card's date line: the exact date when the source gives one ("8 May 1966"), else nothing (the year is shown below the marker). */
export function dateLine(date: string | null | undefined): string | null {
  if (!date) return null;
  const m = /^(\d{4})-(\d{2})(?:-(\d{2}))?$/.exec(date.trim());
  if (!m) return date.trim();
  const month = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"][Number(m[2]) - 1];
  if (!month) return date.trim();
  return m[3] ? `${Number(m[3])} ${month} ${m[1]}` : `${month} ${m[1]}`;
}

/** Only https links are drawn (the server refuses others; this guards the page as well). */
export const safeUrl = (u?: string | null): string | null => (u && /^https:\/\/[^\s"'<>]+$/i.test(u) ? u : null);
