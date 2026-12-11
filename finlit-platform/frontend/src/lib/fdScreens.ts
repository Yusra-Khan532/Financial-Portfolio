// Task #616 (pack 12): 12 Your screens and baskets. What changed after the last close in the ready-made lists the member follows (turned on "Tell me
// when this list changes" for: GET /api/screener/presets/followed, the same figures as the screener's history route) and in their saved baskets (GET
// /api/screener/baskets: the newest logged run and the changes not seen yet). Each row opens its Changes view. Describes; never advice.
import { useQuery } from "@tanstack/react-query";
import { apiGet } from "./api";
import { useBaskets, type Basket } from "./query";
import { dm } from "./fdWeek";

export type FollowedList = { id: string; name: string; group: string; chips: string[]; options: string[]; locked: boolean;
  date?: string | null; count?: number | null; joined?: number | null; left?: number | null; prev?: string | null };
export type FollowedAnswer = { lists: FollowedList[]; max: number };
export type LastRun = { d: string; kind: "start" | "run" | "rules" | "locked" | "invalid"; count: number | null; joined: number; left: number; chip: string | null };
export type ScreenBasket = Basket & { lastRun?: LastRun | null; unseen_changes?: number; unseen_joined?: number; unseen_left?: number };

export const useFollowedLists = (on: boolean) => useQuery<FollowedAnswer>({ queryKey: ["fd-followed-lists"], queryFn: () => apiGet("/api/screener/presets/followed"),
  enabled: on, staleTime: 5 * 60_000, retry: 1 });

export type ScreensData = { lists: FollowedList[]; baskets: ScreenBasket[]; listsState: "loading" | "failed" | "ok"; basketsState: "loading" | "failed" | "ok" };
export function useScreens(on: boolean): ScreensData {
  const f = useFollowedLists(on), b = useBaskets(on);
  const st = (q: { isLoading: boolean; isError: boolean }) => (q.isLoading ? "loading" : q.isError ? "failed" : "ok") as ScreensData["listsState"];
  return { lists: f.data?.lists ?? [], baskets: (b.data?.baskets ?? []) as ScreenBasket[], listsState: on ? st(f) : "loading", basketsState: on ? st(b) : "loading" };
}

const n0 = (n: number) => n.toLocaleString("en-IN");
export const companies = (n: number | null | undefined) => (n == null ? null : `${n0(n)} ${n === 1 ? "company" : "companies"}`);

/** "+0 joined · 1 left since 4 Dec" (the pack's words), from the latest saved list against the one before it. */
export function listPill(l: FollowedList): string {
  if (l.locked) return "Gold plan";
  if (!l.date) return "No saved list yet";
  if (l.joined == null || l.left == null || !l.prev) return `First saved list on ${dm(l.date)}`;
  return `+${l.joined} joined · ${l.left} left since ${dm(l.prev)}`;
}
export const listHot = (l: FollowedList) => !l.locked && (l.joined ?? 0) + (l.left ?? 0) > 0;
export function listMeta(l: FollowedList): string {
  return ["Ready-made list", l.group, ...l.options, l.locked ? null : companies(l.count)].filter(Boolean).join(" · ");
}
/** The screen, as it was followed (its options), opened on Changes when the Changes view is switched on (p1_track). */
export function listHref(l: FollowedList, changes: boolean): string {
  const q = new URLSearchParams({ preset: l.id });
  if (l.chips.length) l.chips.forEach((c) => q.append("chip", c)); else q.append("chip", "none");
  if (changes) q.set("view", "changes");
  return `/advanced-score-screener?${q.toString()}`;
}

/** A basket's chip: the changes since the member last looked when there are any ("1 joined · 2 left since you last looked"), else its newest run. */
export function basketPill(b: ScreenBasket): string {
  const j = b.unseen_joined ?? 0, l = b.unseen_left ?? 0;
  if (j + l > 0) return [j ? `${n0(j)} joined` : null, l ? `${n0(l)} left` : null].filter(Boolean).join(" · ") + " since you last looked";
  if (b.status === "locked") return "Needs a higher plan";
  if (b.status === "invalid") return "Its query needs fixing";
  const r = b.lastRun;
  if (!r) return "No change log yet";
  if (r.kind === "start") return `Change log started after the ${dm(r.d)} close`;
  if (r.kind === "rules") return `Rules changed after the ${dm(r.d)} close`;
  return r.chip ?? `No change after the ${dm(r.d)} close`;
}
export const basketHot = (b: ScreenBasket) => (b.unseen_joined ?? 0) + (b.unseen_left ?? 0) > 0;
export const basketMeta = (b: ScreenBasket) => ["Your basket", companies(b.lastRun?.count ?? b.count)].filter(Boolean).join(" · ");
/** Its Changes tab on the Query builder when the change log is switched on (p1_baskets_log); else the basket in the list of saved baskets. */
export const basketHref = (b: ScreenBasket, changes: boolean) => (changes ? `/query-builder?view=baskets&changes=${encodeURIComponent(b.id)}` : "/query-builder?view=baskets");

/** The header chip: the latest close any row's figures are from ("After the 4 Dec close"). */
export function closeChip(d: ScreensData): string | null {
  const days = [...d.lists.filter((l) => !l.locked && l.date).map((l) => l.date as string), ...d.baskets.map((b) => b.lastRun?.d).filter((x): x is string => !!x)].sort();
  return days.length ? `After the ${dm(days[days.length - 1])} close` : null;
}

/** Generic sample baskets (pack 12's own), shown and marked as samples until the member saves a basket. */
export const SAMPLE_BASKETS = [
  { name: "Low P/E, low debt", count: 31, pill: "1 joined · 2 left since you last looked", hot: true },
  { name: "Steady dividend payers", count: 18, pill: "1 joined since you last looked", hot: false },
] as const;
