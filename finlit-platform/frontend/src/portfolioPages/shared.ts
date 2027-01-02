// Task #929: what the four portfolio pages share when the server's answers are turned into the page's figures (equity.ts, funds.ts, etfs.ts, everything.ts).
// Pure: no React, no requests. A figure the server did not send stays null, and the page shows "–" or says why; nothing is filled in here.
import type { NewsItem, PressRow } from "./types";
import type { SearchIndex } from "../lib/api";
import { capBucket } from "../lib/capBuckets";
import { nseLevels } from "../lib/nseTaxonomy";
import { cname } from "../lib/screener659p7";
import { industryAt, isinMap, sectorAt } from "../lib/searchFilters";
import { isReading, type Sentiment } from "../lib/sentiment";
import { KINDS, dayMonth, discoverLink, type Changes } from "../lib/whatChanged";

/** One answer of GET /api/me/portfolio-pages/{page}. */
export type Answer<P> = { page: string; part: string; at: string; parts: Partial<P>; failed: Record<string, { status: string; why: string; plan?: string }> };
/** How one part of a page stands: shown, still coming, not loaded, or kept for a higher plan. */
export type Press = { open: boolean; days: number; rows: { s: string; d: string; t: string; o: string; u: string }[] };
export type State = { s: "ok" | "wait" | "fail" | "lock"; why?: string; title?: string };

/** The state of one part. `asked`: the answer that carries it (undefined while it is on its way), `err`: that whole request failed. */
export function stateOf(a: { failed: Answer<unknown>["failed"]; parts: object } | undefined, name: string, err?: string | null): State {
  if (!a) return err ? { s: "fail", why: err } : { s: "wait" };
  const f = a.failed[name];
  if (f) return f.plan ? { s: "lock", title: `This part comes with ${f.plan[0].toUpperCase()}${f.plan.slice(1)}`, why: f.why } : { s: "fail", why: f.why };
  return name in a.parts ? { s: "ok" } : { s: "fail", why: "This part did not come with the answer." };
}
/** The first of these states that is not "ok". */
export const worst = (...a: State[]): State => a.find((x) => x.s === "lock") ?? a.find((x) => x.s === "fail") ?? a.find((x) => x.s === "wait") ?? { s: "ok" };

const r = (n: number, d: number) => { const p = 10 ** d; return Math.round(n * p) / p; };
/** A number, rounded, or null: never NaN and never a made-up zero. */
export const nr = (v: unknown, d = 2): number | null => (typeof v === "number" && Number.isFinite(v) ? r(v, d) : null);
export const whole = (v: unknown) => nr(v, 0);
export const SIZE_OF: Record<string, string> = { L: "Large", M: "Mid", S: "Small", X: "Micro" };
export const NOT_PLACED = "Not placed yet";
/** A classification name as the pages show it: "Refineries & Marketing" -> "Refineries and Marketing"; a hyphen between two parts becomes a dot. */
export const tidy = (s: string | null | undefined) => String(s ?? "").replace(/ - /g, " · ").trim();

/** India's calendar day now, or of a time ("2026-12-28T19:10:00Z" -> 2026-12-29). */
export const istDay = (t: string | number | Date = Date.now()) => new Date(new Date(t).getTime() + 330 * 60_000).toISOString().slice(0, 10);

export type Known = { n: string; ind: string; sec: string; mac: string; size: string; isin: string | null };
export type Names = (symbol: string) => Known | null;
/** What the site's search index knows of a company, for the shares whose report is not stored yet. */
export function namesOf(idx: SearchIndex | undefined): Names {
  if (!idx) return () => null;
  const at = new Map(idx.rows.map((x, i) => [x[0], i])), isins = isinMap(idx);
  return (s) => {
    const i = at.get(s) ?? at.get(idx.was?.[s] ?? "");
    if (i == null) return null;
    const ind = industryAt(idx, i), lv = nseLevels(ind);
    return { n: cname(idx.rows[i][1]) || s, ind: tidy(ind), sec: tidy(lv?.sector ?? sectorAt(idx, i)), mac: lv?.macro ?? NOT_PLACED, size: capBucket(idx.mc?.[i] || null)?.short ?? "", isin: isins?.get(idx.rows[i][0]) ?? null };
  };
}

/** One row of "What changed": a company and a kind of filing. `tone` is how the filing reads (-1 to 1), null while it is not rated; `rt` a routine filing. */
export type WcRow = { d: string; iso: string; s: string; n: string; k: string; kind: string; c: number; t: string; tone: number | null; rt: boolean; dl: string; w?: string; wt?: string };
const ROW_WORD: Record<string, string> = { mna: "Acquisition or merger", legal: "Legal or regulatory" };
export const toneOf = (x: Sentiment | null | undefined): Pick<WcRow, "tone" | "rt"> => ({ tone: x && isReading(x) ? x.score : null, rt: x?.band === "routine" });
const ROLES = ["Chairman and Managing Director", "Chairman", "Chairperson", "Vice Chairman", "Managing Director and Chief Executive Officer", "Managing Director", "Joint Managing Director", "Deputy Managing Director", "Whole-time Director", "Wholetime Director", "Executive Director",
  "Non-Executive Independent Director", "Non-Executive Director", "Independent Director", "Additional Director", "Nominee Director", "Director", "Chief Executive Officer", "Chief Financial Officer", "Chief Operating Officer", "Chief Technology Officer", "Chief Risk Officer",
  "Chief Compliance Officer", "Chief Human Resources Officer", "Company Secretary and Compliance Officer", "Company Secretary", "Compliance Officer", "Statutory Auditor", "Secretarial Auditor", "Internal Auditor", "Cost Auditor", "Auditor", "Key Managerial Personnel", "Senior Management Personnel", "President"];
const PERSON = "(?:Mr|Mrs|Ms|Miss|Dr|Shri|Sri|Smt|Prof|CA|CS)\\b\\.?\\s*(?:\\(?[A-Z][\\w.'’)-]*\\s*){1,5}";
const ONE = new RegExp(`\\b${PERSON}`), SOME = new RegExp(`\\b${PERSON}(?:(?:,|and|&)\\s*${PERSON})*`, "g"), MOVE = /\b(re-?appointment|appointment|resignation|retirement|superannuation|cessation|completion of tenure|demise)\b/i;
/** The post a title names. The exchange's titles are cut at some length ("Chief Executiv…"), so a post that starts the same way counts. */
function roleIn(t: string): string | null {
  const x = t.replace(/\s+/g, " ").replace(/&/g, "and").trim().toLowerCase();
  for (const r of [...ROLES].sort((a, b) => b.length - a.length)) if (x.startsWith(r.toLowerCase())) return r;
  const cut = x.replace(/[….]+$/, "").trim();
  return cut.length > 7 && /…$/.test(t.trim()) ? (ROLES.filter((r) => r.toLowerCase().startsWith(cut)).sort((a, b) => a.length - b.length)[0] ?? null) : null;
}
/** What a filing says happened, without the names of the people in it (the packs' fault S7): "Appointment of Mr A B as Chief Executiv…" reads "Appointment: Chief Executive Officer". */
export function noNames(title: string, management = false): string {
  const t = title.trim(), m = management ? t.match(MOVE) : null;
  if (m) {
    const move = m[1][0].toUpperCase() + m[1].slice(1).toLowerCase(), rest = t.slice(m.index! + m[1].length), of = rest.replace(/^\s*of\s+(?:an?\s+|the\s+)?/i, "");
    if (roleIn(of) && !ONE.test(of)) return t;
    const as = rest.match(/\b(?:as|from the (?:post|office|position) of|to the (?:post|office|position) of)\s+(?:an?\s+|the\s+)?(.*)$/i), role = as && roleIn(as[1]);
    return role ? `${move}: ${role}` : move;
  }
  if (!ONE.test(t)) return t;
  return management ? "Management change" : t.replace(SOME, (x) => `${(x.match(/\b(?:Mr|Mrs|Ms|Miss|Dr|Shri|Sri|Smt|Prof|CA|CS)\b/g)?.length ?? 1) > 1 ? "individuals" : "an individual"}${/\s$/.test(x) ? " " : ""}`).trim();
}
/** Every company and kind that filed in the last 90 days; order wins first, then the newest. */
export function filings(c: Changes | undefined): WcRow[] {
  const out: WcRow[] = [];
  for (const x of c?.companies ?? []) for (const k of KINDS) {
    const e = x.ev[k.k];
    if (e) out.push({ d: dayMonth(e.d), iso: e.d.slice(0, 10), s: x.s, n: cname(x.n), k: ROW_WORD[k.k] ?? k.row, kind: k.tile, c: e.n, t: e.t ? noNames(e.t, k.k === "management") : `${e.n} ${e.n === 1 ? k.one : k.many} filed`, ...toneOf(e.snt), dl: discoverLink(k.k, x.n) });
  }
  return out.sort((a, b) => Number(b.k === "Order win") - Number(a.k === "Order win") || b.iso.localeCompare(a.iso) || a.n.localeCompare(b.n));
}

/** The day in India of a date or of a full time ("2026-12-17T10:00:00+00:00"): the pages draw dates from "2026-12-17" only. */
export const dayOf = (iso: string) => (iso.length > 10 ? istDay(iso) : iso);
/** "17 Dec 2026", in India. */
export const onDay = (iso: string) => { const d = dayOf(iso); return `${dayMonth(d)} ${d.slice(0, 4)}`; };
/** "Prices: close of 17 Dec 2026" and the like, joined for the header's tip and the foot of the page; a part that is not known is left out. */
export const asOfLine = (parts: (string | null | undefined | false)[]) => parts.filter(Boolean).join(" · ");
export const byText = (a: string, b: string) => a.localeCompare(b);
/** In the news: the outlet's own headline is never reworded, so one that names a person is left out, the rule of the filings above. A page that is not https is left out too. */
export const pressOf = (x: Press | undefined, held: string[]): PressRow[] =>
  (x?.rows ?? []).filter((r) => held.includes(r.s) && noNames(r.t) === r.t && /^https:\/\//.test(r.u)).map((r) => ({ s: r.s, iso: r.d, d: dayMonth(r.d), t: r.t, o: r.o, u: r.u }));
/** "New for you" as the server sent it, its filings without people's names. */
export const newsOf = (x: { items: NewsItem[] } | undefined): { items: NewsItem[] } | null =>
  x ? { items: x.items.map((i) => ({ ...i, h: noNames(i.h), m: noNames(i.m ?? ""), li: i.li?.map((f) => ({ ...f, t: noNames(f.t, MOVE.test(f.t)) })) ?? null })) } : null;
