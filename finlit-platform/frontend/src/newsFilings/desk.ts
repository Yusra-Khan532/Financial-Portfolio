// Task #752 (the News & filings developer pack of 17 Dec 2026): the page's logic over ONE list of facets (GET /api/filings/desk).
// The pack's extracted/logic.js, ported function by function (okF, impactOf, the chip counts nOf, the days, the Filing pulse), with its sample data
// replaced by the real filings of the period: every count on the page comes from this one list, so the counts agree with each other and with the
// feed (the task: "all chip counts should come from one query"). The rows' words are read by id (GET /api/filings/items) and built by model.ts.
// Describes; never advises: impact and "worth a look" are a sorting aid from the type of filing, the tone describes the wording, not the share.
import { shortName } from "../lib/feed";
import { GROUPS, type GroupId, type TopicKey } from "./content";

export type Range = 7 | 30 | 90;
export const RANGES: Range[] = [7, 30, 90];
export type Lv = "key" | "std" | "rtn";
export type ToneK = "pos" | "neu" | "neg" | "";
export type Imp = "hi" | "md" | "lo";

/** The server's answer: columns, newest first (finlit/filings_desk.py facets). */
export type DeskData = {
  v: number; from: string; to: string; range: number; n: number; topics: string[]; syms: string[]; cos: string[]; cats: string[];
  id: number[]; d: number[]; tp: number[]; lv: number[]; tn: number[]; s: number[]; res: number[]; c: number[];
};

const LV: Lv[] = ["key", "std", "rtn"];
const TN: ToneK[] = ["", "neg", "neu", "pos"];

/** One filing's facets, as the pack's FIL rows have them (without the words). */
export type Fx = { i: number; id: number; d: number; tp: TopicKey; g: number; lv: Lv; tone: ToneK; imp: Imp; sym: string | null; co: string; res: boolean; cat: string };

const GOF: Record<string, number> = {};
GROUPS.forEach((g, i) => g[2].forEach((t) => { GOF[t] = i; }));
const MEDIUM: string[] = ["results", "orders", "deals", "capital", "legal", "rating"];

/** The pack's impactOf (03 §2): worth a look → High; routine → Low; otherwise Medium for the topics that usually matter, else Low. */
export function impactOf(f: { lv: Lv; tp: string }): Imp {
  if (f.lv === "key") return "hi";
  if (f.lv === "rtn") return "lo";
  return MEDIUM.includes(f.tp) ? "md" : "lo";
}

/** The facets as the pack's rows; the company names as the site shows them (lib/feed shortName: no "Ltd" or "Limited", title case). */
export function rowsOf(x: DeskData): Fx[] {
  const out: Fx[] = new Array(x.n), cos = x.cos.map((c) => shortName(c));
  for (let i = 0; i < x.n; i++) {
    const tp = (x.topics[x.tp[i]] || "other") as TopicKey, lv = LV[x.lv[i]] ?? "std", sym = x.s[i] >= 0 ? x.syms[x.s[i]] : null;
    out[i] = { i, id: x.id[i], d: x.d[i], tp, g: GOF[tp] ?? GOF.other, lv, tone: TN[x.tn[i]] ?? "", imp: impactOf({ lv, tp }), sym,
      co: x.s[i] >= 0 ? cos[x.s[i]] : "", res: x.res[i] === 1, cat: x.cats?.[x.c?.[i]] ?? "" };
  }
  return out;
}

// ------------------------------------------------------------------------------------------------ the filters (pack okF, TDEF)
export type F = {
  grp: GroupId | "all"; day: number; imp: Imp | "all"; tone: "all" | "pos" | "neu" | "neg" | "none"; hideRtn: boolean; keyOnly: boolean; mine: boolean;
  coF: string | null; savedOnly: boolean;
};
export const TDEF: Omit<F, "hideRtn"> = { imp: "all", tone: "all", grp: "all", keyOnly: false, mine: false, coF: null, day: -1, savedOnly: false };
export const F0: F = { ...TDEF, hideRtn: true };
export type Ctx = { watch: ReadonlySet<string>; saved: ReadonlySet<number> };

/** okF: the filters a filing must pass (the search is the server's, in the list itself). */
export function okF(s: F, f: Fx, c: Ctx, skipGrp = false): boolean {
  if (!skipGrp && s.grp !== "all" && GROUPS[f.g][0] !== s.grp) return false;
  if (s.day >= 0 && f.d !== s.day) return false;
  if (s.imp !== "all" && f.imp !== s.imp) return false;
  if (s.tone !== "all" && (f.tone || "none") !== s.tone) return false;
  if (s.hideRtn && f.lv === "rtn") return false;
  if (s.keyOnly && f.lv !== "key") return false;
  if (s.mine && !(f.sym && c.watch.has(f.sym))) return false;
  if (s.coF && f.sym !== s.coF) return false;
  if (s.savedOnly && !c.saved.has(f.id)) return false;
  return true;
}
/** nOf: how many filings would match with these filters changed and the others kept. */
export const nOf = (all: Fx[], s: F, o: Partial<F>, c: Ctx) => { const w = { ...s, ...o }; let n = 0; for (const f of all) if (okF(w, f, c)) n++; return n; };

// ------------------------------------------------------------------------------------------------ the chips (pack TI)
export const IMPN: Record<Imp, [string, string, string]> = {
  hi: ["High impact", "Results, orders, big deals, regulator actions and disruptions. These usually matter to the share.", "imp-hi on3"],
  md: ["Medium impact", "Business updates, fund raising and tie-ups. Worth knowing, rarely decisive alone.", "imp-md on2"],
  lo: ["Low impact", "Routine or administrative. Usually no effect on the share.", "imp-lo on1"],
};
export const TL = { neg: "Neutral–negative", neu: "Neutral", pos: "Neutral–positive", none: "Not scored" } as const;
export const TC = { neg: "var(--neg)", neu: "var(--tx3)", pos: "var(--pos)", none: "var(--line2)" } as const;
export const IMP_BOXES: [F["imp"], string, string, string][] = [["all", "All impacts", "var(--acc)", "on0"], ["hi", "High", "var(--impH)", "on3"], ["md", "Medium", "var(--impM)", "on2"], ["lo", "Low", "var(--impL)", "on1"]];
export const TONE_BOXES: [F["tone"], string, string][] = [["all", "All tones", "var(--acc)"], ["neg", "Neutral–negative", "var(--neg)"], ["neu", "Neutral", "var(--tx2)"], ["pos", "Neutral–positive", "var(--pos)"], ["none", "Not scored", "var(--tx3)"]];
export const PRE: [string, string, Partial<F>, string][] = [["all", "Everything", {}, "var(--acc)"], ["hi", "High impact", { imp: "hi" }, "var(--impH)"], ["res", "Results & meetings", { grp: "res" }, "var(--g1)"],
  ["biz", "Orders & deals", { grp: "biz" }, "var(--g2)"], ["pos", "Leaning positive", { tone: "pos" }, "var(--pos)"], ["neg", "Leaning negative", { tone: "neg" }, "var(--neg)"], ["mine", "My names", { mine: true }, "var(--warn)"]];
const PRE_KEYS: (keyof F)[] = ["imp", "tone", "grp", "keyOnly", "mine", "coF", "day", "savedOnly"];
/** A quick view is on when every filter it sets (and every one it leaves at the start) is as it says. */
export const preOn = (s: F, o: Partial<F>) => { const t = { ...TDEF, ...o } as F; return PRE_KEYS.every((k) => s[k] === t[k]); };

// ------------------------------------------------------------------------------------------------ the days
export type DayInfo = { d: number; iso: string; wd: string; dm: string; tag: string };
const fmtWd = new Intl.DateTimeFormat("en-IN", { weekday: "short", timeZone: "UTC" }), fmtDm = new Intl.DateTimeFormat("en-IN", { day: "numeric", month: "short", timeZone: "UTC" });
export function dayInfo(to: string, d: number): DayInfo {
  const t = Date.UTC(+to.slice(0, 4), +to.slice(5, 7) - 1, +to.slice(8, 10)) - d * 864e5, dt = new Date(t);
  return { d, iso: dt.toISOString().slice(0, 10), wd: fmtWd.format(dt), dm: fmtDm.format(dt), tag: d === 0 ? "Today" : d === 1 ? "Yesterday" : "" };
}
export const dayName = (x: DayInfo) => (x.tag ? x.tag + " · " : "") + x.wd + ", " + x.dm;

/** The Filing pulse (pack heat map): the six groups by the latest seven days, Monday to Sunday as the pack draws them; counts of every filing. */
export function pulse(all: Fx[], to: string) {
  const days = Array.from({ length: 7 }, (_, k) => dayInfo(to, 6 - k));        // oldest → newest, the newest on the right
  const cell = GROUPS.map(() => days.map(() => 0)), dayN = days.map(() => 0);
  for (const f of all) { if (f.d > 6) continue; const k = 6 - f.d; cell[f.g][k]++; dayN[k]++; }
  let mx = 0; cell.forEach((r) => r.forEach((n) => { mx = Math.max(mx, n); }));
  return { days, cell, dayN, mx, week: cell.map((r) => r.reduce((a, b) => a + b, 0)) };
}

/** Each day's whole count, its worth-a-look count among the matching, and its groups' shares (the day bar's mix). */
export function dayTotals(all: Fx[], range: number) {
  const tot = new Array(range).fill(0), mix = Array.from({ length: range }, () => GROUPS.map(() => 0));
  for (const f of all) { if (f.d >= range) continue; tot[f.d]++; mix[f.d][f.g]++; }
  return { tot, mix };
}

/** Companies with the most filings worth a look in the period, not already in My names ("Busy this week · add one"). */
export function busy(all: Fx[], watch: ReadonlySet<string>, n = 3): { sym: string; co: string }[] {
  const k = new Map<string, { co: string; n: number }>();
  for (const f of all) if (f.sym && f.lv === "key" && !watch.has(f.sym)) { const e = k.get(f.sym); if (e) e.n++; else k.set(f.sym, { co: f.co, n: 1 }); }
  return [...k.entries()].sort((a, b) => b[1].n - a[1].n || a[0].localeCompare(b[0])).slice(0, n).map(([sym, e]) => ({ sym, co: e.co }));
}

/** Catch me up (Play digest): the five newest filings worth a look, one per company (model.ts storyOf on the facets). */
export function storyIds(all: Fx[], n = 5): number[] {
  const seen = new Set<string>(), out: number[] = [];
  for (const f of all) { if (f.lv !== "key") continue; const k = f.sym || String(f.id); if (seen.has(k)) continue; seen.add(k); out.push(f.id); if (out.length >= n) break; }
  return out;
}

export const ini = (s: string) => s.replace(/[^A-Za-z ]/g, "").split(" ").filter(Boolean).map((w) => w[0]).join("").slice(0, 2).toUpperCase() || s.slice(0, 2).toUpperCase();
export const plural = (n: number, one: string, many = one + "s") => `${n.toLocaleString("en-IN")} ${n === 1 ? one : many}`;
