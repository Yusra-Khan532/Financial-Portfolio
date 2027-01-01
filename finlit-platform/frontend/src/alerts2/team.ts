// Task #958: what the team's two pages read and change (backend/finlit/alerts2/admin.py). Administrators only; the server checks every call.
import type { Kind } from "./data";
import { apiGet, apiSend } from "../lib/api";

export type Show = "waiting" | "late" | "approved" | "rejected";
export type NewsItem = { id: number; symbol: string; name: string; kind: string | null; guess: string | null; headline: string; size: number | null; percent: number | null; basis: string | null; filed: string;
  sources: { id: number; title: string; link: string; source: string }[]; why: string | null; review: "waiting" | "approved" | "rejected"; changed: boolean; reviewed_by: string | null; reviewed_at: string | null; sent_at: string | null; can_send: boolean };
export type NewsCounts = { days: number; filings: number; kinds: Record<string, number>; left_out: number; not_sure: number; to_read: number; waiting: number; late: number; approved: number; rejected: number; sure: number; wrong: number };
export type NewsPage = { news: NewsItem[]; next: number | null; counts: NewsCounts; kinds: { id: string; name: string; when: string }[]; review: boolean };
export type Setting = { name: string; what: string; value: unknown; start: unknown };
export type Settings = { on: boolean; whatsapp: { ready: boolean; numbers: number; month: number; cost: number | null }; settings: Setting[]; testers: { id: string; email: string }[] };
export type ShowPosts = "waiting" | "posted" | "missed";
export type CommunityPost = { id: number; kind: "ipo" | "close" | "insight"; title: string; body: string; note: string | null; ready_at: string; due_at: string; posted_at: string | null; posted_by: string | null; state: "waiting" | "late" | "posted" | "missed" };
export type PostsPage = { posts: CommunityPost[]; next: number | null; counts: { waiting: number; late: number; posted: number; missed: number }; invite: string | null };
export type { Kind };

const AT = "/api/admin/alerts2";
export const readNews = (show: Show, before: number | null) => apiGet<NewsPage>(`${AT}/news?show=${show}${before ? `&before=${before}` : ""}`, { cache: "reload" });
export const decideNews = (id: number, b: { approve: boolean; kind?: string; headline?: string }) => apiSend<NewsItem>("POST", `${AT}/news/${id}`, b);
export const readPosts = (show: ShowPosts, before: number | null) => apiGet<PostsPage>(`${AT}/community?show=${show}${before ? `&before=${before}` : ""}`, { cache: "reload" });
export const markPosted = (id: number, posted: boolean) => apiSend<CommunityPost>("POST", `${AT}/community/${id}`, { posted });
export const readSettings = () => apiGet<Settings>(`${AT}/settings`, { cache: "reload" });
export const putSetting = (name: string, value: unknown) => apiSend("PUT", `${AT}/settings/${name}`, { value });
export const addTester = (email: string) => apiSend("POST", `${AT}/testers`, { email });
export const dropTester = (id: string) => apiSend("DELETE", `${AT}/testers/${id}`);

/** What a team member typed for a setting, as the value it stands for: a number, true or false, a list, or plain words. */
export function typed(text: string, was: unknown): unknown {
  if (typeof was === "string") return text.trim();
  try { return JSON.parse(text) as unknown; } catch { return text.trim(); }
}
export const shown = (v: unknown) => (typeof v === "string" ? v : JSON.stringify(v));
/** The share of wrong ones among those the rules were sure of: the review step may go below 1 in 20. */
export const wrongShare = (c: Pick<NewsCounts, "sure" | "wrong">) => (c.sure ? (100 * c.wrong) / c.sure : null);
