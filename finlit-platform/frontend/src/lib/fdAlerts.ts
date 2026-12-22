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

// ---------- Task #748 P3 (the Dashboard developer pack of 16 Dec, 01 spec §02): the summary bar, the ranked list and its panel ----------
export type AKind = "res" | "ind" | "mine" | "other";
/** Which filter an alert falls under: Results, Industry moves (Sector Rotation), Set by you; deals and other automatic alerts show under All only. */
export const kindOf = (t: Tag): AKind => (t === "Results" ? "res" : t === "Sector Rotation" ? "ind" : t === "Your alert" ? "mine" : "other");
export const KIND_TAG: Record<AKind, string> = { res: "Results", ind: "Industry", mine: "Set by you", other: "Automatic" };

const num = (s: string) => Number(s.replace("−", "-").replace("+", ""));
/** Profit and revenue growth when the alert's text gives them ("Revenue +35% and net profit +94% against the same quarter last year"). */
export function figs(text: string): { profit: number | null; rev: number | null } {
  const p = /profit[^%\d+−-]{0,12}([+−-]?\d+(?:\.\d+)?)%/i.exec(text), r = /revenue[^%\d+−-]{0,12}([+−-]?\d+(?:\.\d+)?)%/i.exec(text);
  return { profit: p ? num(p[1]) : null, rev: r ? num(r[1]) : null };
}

export type AGroup = { key: string; sym: string | null; tag: Tag; kind: AKind; items: Fired[]; at: string; head: string; profit: number | null; rev: number | null; link: string | null };
/** One row per stock and kind, newest alert first inside each; the row's figures come from its newest alert that gives them. */
export function groupAlerts(list: readonly Fired[]): AGroup[] {
  return alertGroups(list).map(({ key, items }) => {
    const s = [...items].sort((a, b) => b.at.localeCompare(a.at)), f = s.map((x) => figs(`${x.title} ${x.body}`)).find((x) => x.profit != null || x.rev != null) ?? { profit: null, rev: null };
    const a = s[0];
    return { key, sym: a.symbol, tag: a.tag, kind: kindOf(a.tag), items: s, at: a.at, head: headOf(a), profit: f.profit, rev: f.rev, link: a.link };
  });
}

/** The alert's line without its company in front ("RELIANCE: profit grew…", "INFY – revenue and…"), first letter capital. */
export function headOf(a: Pick<Fired, "title" | "symbol">): string {
  const t = a.symbol ? a.title.replace(new RegExp(`^${a.symbol.replace(/[^A-Z0-9&]/gi, "")}\\s*[:–-]\\s*`, "i"), "") : a.title;
  return t.charAt(0).toUpperCase() + t.slice(1);
}

/** Task #748 rework (17 Dec, point 11; pack 02 and the preview): an industry move reads "Now <state>" with "Rank n of N industries" under it.
 *  Read from the Sector Rotation notice (backend rotation_alerts.message): "… moved from <a> to <b>" / "… climbed|fell n places in 4 weeks",
 *  the rank from "(rank n of N)" or "now rank n of N" in its text. Null when the notice is not one of those. */
export function indMove(a: Pick<Fired, "title" | "body">): { line: string; now: string | null; rank: number | null; of: number | null } | null {
  const t = `${a.title} ${a.body}`;
  const r = /rank (\d+) of (\d+)/i.exec(t), rank = r ? +r[1] : null, of = r ? +r[2] : null;
  const m = /moved from (.+?) to (.+?)$/i.exec(a.title.trim());
  if (m) return { line: `Now ${m[2]}`, now: m[2], rank, of };
  const c = /\b(climbed|fell) (\d+) places? in (\d+) weeks/i.exec(a.title);
  if (c) return { line: `${c[1].charAt(0).toUpperCase()}${c[1].slice(1)} ${c[2]} places in ${c[3]} weeks`, now: null, rank, of };
  return null;
}
/** "Rank 2 of 37 industries" (null without a rank). */
export const rankLine = (x: { rank: number | null; of: number | null } | null) => (x?.rank != null && x.of != null ? `Rank ${x.rank} of ${x.of} industries` : null);

/** The quarter a results alert reports, as the pack names it ("Sep quarter"): the latest quarter end (Mar, Jun, Sep, Dec) before the alert's
 *  day in India. Listed companies file within 45 days of a quarter (60 for March), so a result arriving after a quarter end is that quarter's. */
export function quarterOf(at: string): string {
  const d = new Date(new Date(at).getTime() + 5.5 * 3600_000);
  const y = d.getUTCFullYear();
  const ends = [[y, 11], [y, 8], [y, 5], [y, 2], [y - 1, 11]] as const;
  const day = d.toISOString().slice(0, 10);
  for (const [yy, mm] of ends) {
    const last = new Date(Date.UTC(yy, mm + 1, 0)).toISOString().slice(0, 10);
    if (last < day) return `${["Mar", "Jun", "Sep", "Dec"][(mm + 1) / 3 - 1]} quarter`;
  }
  return "Latest quarter";
}

export type AOrder = "held" | "new";
/** Biggest holding: the value held, largest first, then newest; Newest: by date. */
export function orderGroups(g: readonly AGroup[], order: AOrder, held: ReadonlyMap<string, number>): AGroup[] {
  const v = (x: AGroup) => (x.sym ? held.get(x.sym) ?? -1 : -1);
  return [...g].sort((a, b) => (order === "held" ? v(b) - v(a) : 0) || b.at.localeCompare(a.at));
}

/** The panel's groups when ordered by holding: over ₹3 lakh, ₹1–3 lakh, under ₹1 lakh, the stocks followed (or with no stock). */
export const BUCKETS = ["Holdings over ₹3 lakh", "Holdings ₹1–3 lakh", "Holdings under ₹1 lakh", "Stocks you follow"] as const;
export function bucketOf(value: number | undefined): (typeof BUCKETS)[number] {
  if (value == null || value <= 0) return BUCKETS[3];
  return value > 300_000 ? BUCKETS[0] : value >= 100_000 ? BUCKETS[1] : BUCKETS[2];
}

/** The four cells of the summary bar. */
export function alertSummary(g: readonly AGroup[], nNew: number, now: Date = new Date()) {
  const res = g.filter((x) => x.kind === "res");
  const newest = g.reduce<string | null>((m, x) => (!m || x.at > m ? x.at : m), null);
  const today = g.filter((x) => whenWord(x.at, now) === "Today").length;
  return { res: res.length, up: res.filter((x) => (x.profit ?? 0) > 0).length, down: res.filter((x) => (x.profit ?? 0) < 0).length,
    ind: g.filter((x) => x.kind === "ind").length, newest, newestSub: today ? `${today} today` : nNew ? `${nNew} new since your last visit` : "nothing new since your last visit" };
}

/** How an industry's state change reads: into a rising or bouncing state Improved, into Losing steam or Below trend Weakened, otherwise Mixed. */
const GOOD = new Set(["crash", "bouncing", "rising"]), BAD = new Set(["losing", "sold_off"]);
export function stateRead(was: string | null, now: string): "up" | "down" | "mixed" {
  const s = (k: string | null) => (k == null ? 0 : GOOD.has(k) ? 1 : BAD.has(k) ? -1 : 0);
  return was == null || s(now) === s(was) ? "mixed" : s(now) > s(was) ? "up" : "down";
}
