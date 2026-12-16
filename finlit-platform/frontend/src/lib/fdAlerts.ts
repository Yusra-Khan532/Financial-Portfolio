// Task #616 (pack 03): 03 Alerts. The triggered list and its counts from the member's notices (GET /api/notifications), "new since you last looked"
// against the last visit (POST /api/visits/dash-alerts), and the member's industries that changed state (lib/yourSectors, the same figures as Sector Pulse).
// Pure helpers; describes what happened, never advice.
import type { Notice } from "./alerts";

export type Tag = "Sector Rotation" | "Results" | "Your alert" | "Deals" | "Automatic";
export type Fired = { id: number; tag: Tag; auto: boolean; symbol: string | null; title: string; body: string; link: string | null; at: string; read: boolean };

/** What kind of alert a notice is. FinLit's own alerts carry no alert id (rotation and sector states, results flags, deals); the member's own carry theirs. */
export function tagOf(n: Pick<Notice, "alertId" | "title" | "link">): Tag {
  const link = n.link || "", t = n.title.toLowerCase();
  if (n.alertId) return "Your alert";
  if (/^\/sectors/.test(link) || /rotation|sector pulse|industry|sector/.test(t)) return "Sector Rotation";
  if (/#(quarter|financials|results)/.test(link) || /result|profit|revenue|quarter/.test(t)) return "Results";
  if (/deal/.test(t)) return "Deals";
  return "Automatic";
}

/** The member's triggered alerts, newest first (system, screen and other notices are left out). */
export function fired(list: readonly Notice[]): Fired[] {
  return list.filter((n) => n.kind === "alert").sort((a, b) => b.createdAt.localeCompare(a.createdAt))
    .map((n) => { const tag = tagOf(n); return { id: n.id, tag, auto: tag !== "Your alert", symbol: n.symbol && !n.symbol.startsWith("@") ? n.symbol : null, title: n.title, body: n.body, link: n.link, at: n.createdAt, read: n.read }; });
}

/** New since the last look: after the previous visit to the section; with no visit on record, the unread ones. */
export const isNew = (f: Fired, previous: string | null) => (previous ? f.at > previous : !f.read);

/** "Today", "Yesterday", "3 days ago", else "20 Nov" (India time). */
export function whenWord(at: string, now: Date = new Date()): string {
  const day = (d: Date) => new Date(d.getTime() + 5.5 * 3600_000).toISOString().slice(0, 10);
  const a = day(new Date(at)), b = day(now);
  const n = Math.round((Date.parse(b) - Date.parse(a)) / 86_400_000);
  if (n <= 0) return "Today";
  if (n === 1) return "Yesterday";
  if (n < 7) return `${n} days ago`;
  const MON = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
  return `${+a.slice(8, 10)} ${MON[+a.slice(5, 7) - 1]}`;
}

/** The two counts in the header. */
export const counts = (f: readonly Fired[]) => ({ auto: f.filter((x) => x.auto).length, mine: f.filter((x) => !x.auto).length });

/** "2 new" next to the title; "0 new" when nothing arrived since the last look (the pack's "N new"). */
export const badge = (nNew: number) => `${nNew} new`;

export const SHOWN = 4;
export type AlertPanel = "fired" | "inds";

/** Task #748 (U-18): alerts counted as groups, one per stock and kind ("2 alerts" on one row), as section 02 lists them; `month` keeps this
 *  month's (India time) only. The five-figures tile and the section use this same count, so they never disagree. */
export function alertGroups(list: readonly Fired[], month?: string): { key: string; items: Fired[] }[] {
  const out = new Map<string, Fired[]>();
  for (const f of list) {
    if (month && istMonth(f.at) !== month) continue;
    const k = `${f.symbol ?? f.title}|${f.tag}`;
    out.set(k, [...(out.get(k) ?? []), f]);
  }
  return [...out].map(([key, items]) => ({ key, items }));
}
/** "2026-12" for a time stamp, in India time. */
export const istMonth = (at: string | Date) => new Date(at).toLocaleDateString("en-CA", { timeZone: "Asia/Kolkata" }).slice(0, 7);
