// Task #710 part B (Results page rework, pack of 13 Dec 2026): the pure rules of the Industries and Calendar views. Formats (04 §1), the Industries
// sort ranks (04 §4), the "4 things to know" (02 §33), the panel's Typical / Market / Gap figures (04 §7, C14: margin change in points), and the calendar's
// day states and titles (04 §6). Every figure is the server's; these only word and order them. Describes; never advice.
import type { CalDayOut } from "../../../lib/resultsCalendar";
import { displayName } from "../../../lib/displayName";
import { coName, dayName } from "../v710/format";

export const MINUS = "−";
const MON = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
const MONTH = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"];
const WD = ["Sun", "Mon", "Tue", "Wed", "Thu", "Fri", "Sat"];

// ------------------------------------------------------------------------------------------------ formats (04 §1)
/** Indian digit grouping of a whole number: 1,21,401. */
export const inGroup = (n: number): string => Math.round(Math.abs(n)).toLocaleString("en-IN");
export const n0 = (n: number): string => (n < 0 ? MINUS : "") + inGroup(n);
/** ₹ crore: 100 and more without decimals, 10 to 99.9 one decimal, below 10 two decimals. */
export function money(n: number | null | undefined): string {
  if (n == null) return "–";
  const a = Math.abs(n), s = n < 0 ? MINUS : "";
  return a >= 100 ? s + inGroup(a) : s + (a >= 10 ? a.toFixed(1) : a.toFixed(2));
}
/** Growth: one decimal with its sign; beyond ±999% ">+999%" / "<−999%". */
export function pct(n: number | null | undefined): string {
  if (n == null) return "–";
  if (n > 999) return ">+999%";
  if (n < -999) return "<" + MINUS + "999%";
  const r = Math.abs(n).toFixed(1);
  return (n > 0 && r !== "0.0" ? "+" : n < 0 && r !== "0.0" ? MINUS : "") + r + "%";
}
/** A change in percentage points with its sign: "+0.4 pts", "−0.8 pts" (C14: never "%"). */
export function signedPts(n: number | null | undefined): string {
  if (n == null) return "–";
  const r = Math.abs(n).toFixed(1);
  return (n > 0 && r !== "0.0" ? "+" : n < 0 && r !== "0.0" ? MINUS : "") + r + " pts";
}
export const tone = (n: number | null | undefined): "up" | "dn" | "mut" => (n == null ? "mut" : n > 0 ? "up" : n < 0 ? "dn" : "mut");
/** "Thu 10 Dec" */
export const dayTitle = (iso: string): string => `${WD[new Date(iso + "T00:00:00Z").getUTCDay()]} ${+iso.slice(8, 10)} ${MON[+iso.slice(5, 7) - 1]}`;
/** "10 Dec" */
export const dShort = (iso: string): string => `${+iso.slice(8, 10)} ${MON[+iso.slice(5, 7) - 1]}`;
/** "December 2026" */
export const monthTitle = (iso: string): string => `${MONTH[+iso.slice(5, 7) - 1]} ${iso.slice(0, 4)}`;
export const plural = (n: number, one: string, many: string) => `${n0(n)} ${n === 1 ? one : many}`;

// ------------------------------------------------------------------------------------------------ Industries
export type VsMarket = "Ahead" | "In line" | "Behind";
export type Agree = "Agree" | "Mixed" | "Prices lag" | "Prices run ahead";
export type RotWord = "↗ Ahead and gaining" | "→ Ahead but slowing" | "↑ Behind but gaining" | "↘ Behind and slowing";
/** One row of the Industries table, as shown (null = no figure; undefined = not in the member's plan). */
export type GroupRow = {
  name: string; label: string; companies: number; declared: number; kind?: string;
  vs: VsMarket | null | undefined; revY: number | null | undefined; prY: number | null | undefined; beat: number | null | undefined;
  rot: RotWord | null; pulse: string | null; rp: Agree | null; yours: boolean;
};
/** 04 §4: the labels' ranks. Every Sector Pulse state the site has: both "Bouncing back" states rank 4; "No clear signal" has no rank (sorts last). */
export const IRANK = {
  vs: { "Ahead": 3, "In line": 2, "Behind": 1 } as Record<string, number>,
  rot: { "↗ Ahead and gaining": 4, "→ Ahead but slowing": 3, "↑ Behind but gaining": 2, "↘ Behind and slowing": 1 } as Record<string, number>,
  pulse: { "Rising together": 5, "Bouncing back after a deep fall": 4, "Bouncing back": 4, "Losing steam": 3, "Below trend": 2 } as Record<string, number>,
  rp: { "Agree": 4, "Prices lag": 3, "Mixed": 2, "Prices run ahead": 1 } as Record<string, number>,
};
export type ISortKey = "companies" | "name" | "vs" | "revY" | "prY" | "beat" | "rot" | "pulse" | "rp";
export type ISort = { k: ISortKey; dir: 1 | -1 };
export const ISORT_DEFAULT: ISort = { k: "companies", dir: -1 };
/** The first click on a heading: Group A to Z, every other column high to low (highest rank first). A second click turns it round. */
export const nextISort = (cur: ISort, k: ISortKey): ISort => (cur.k === k ? { k, dir: (cur.dir === 1 ? -1 : 1) } : { k, dir: k === "name" ? 1 : -1 });
const keyVal = (g: GroupRow, k: ISortKey): number | string | null => {
  if (k === "name") return g.label.toLowerCase();
  if (k === "companies") return g.companies;
  if (k === "vs" || k === "rot" || k === "pulse" || k === "rp") { const v = g[k]; return v ? IRANK[k][v] ?? null : null; }
  const v = g[k]; return v == null ? null : v;
};
/** 04 §4: Group A–Z; numbers high → low; labels by rank; ties → more companies first; a group with no figure or label is last in either direction. */
export function sortGroups(rows: GroupRow[], s: ISort): GroupRow[] {
  return rows.slice().sort((a, b) => {
    const x = keyVal(a, s.k), y = keyVal(b, s.k);
    if (x == null || y == null) { if (x != null) return -1; if (y != null) return 1; return b.companies - a.companies || a.label.localeCompare(b.label); }
    const c = typeof x === "string" ? x.localeCompare(y as string) : (x as number) - (y as number);
    return c !== 0 ? s.dir * c : b.companies - a.companies || a.label.localeCompare(b.label);
  });
}
/** First 20 groups, then all (01 §10); an open group further down is shown by showing all. */
export const FIRST_N = 20;
/** The groups the Industries view compares: at least 5 companies declared with figures. The tab's count uses the same rule (send-back of 17 Dec
 *  2026, point 4: the heading said "47 groups" while the tab said "Industries 48"). */
export const MIN_GROUP = 5;
export const comparableGroups = <T extends { withNumbers?: number | null; declared: number }>(inds: T[]): T[] => inds.filter((i) => (i.withNumbers ?? i.declared) >= MIN_GROUP);
export const visibleGroups = <T,>(rows: T[], all: boolean): T[] => (all ? rows : rows.slice(0, FIRST_N));
export const showAllLabel = (n: number, all: boolean): string | null => (n <= FIRST_N ? null : all ? "Show the first 20 ▴" : `Show all ${n0(n)} groups ▾`);

/** "4 things to know" (02 §33): counts and groups from the data. Vs market Ahead / Behind; Results and prices Prices lag / Prices run ahead. */
export type Insight = { id: "g" | "i" | "w" | "x"; kind: string; title: string; text: string; groups: GroupRow[] };
export function insightsOf(rows: GroupRow[]): Insight[] {
  const ahead = rows.filter((g) => g.vs === "Ahead"), lag = rows.filter((g) => g.rp === "Prices lag");
  const run = rows.filter((g) => g.rp === "Prices run ahead"), behind = rows.filter((g) => g.vs === "Behind");
  const are = (n: number) => `${n0(n)} ${n === 1 ? "group is" : "groups are"}`;
  return [
    { id: "g", kind: "Good sign", title: `${are(ahead.length)} ahead of the market`, text: "Their typical company grew revenue and profit faster than the typical listed company.", groups: ahead },
    { id: "i", kind: "Insight", title: `Results beat, prices lag: ${n0(lag.length)}`, text: "Strong results that the share prices have not yet reflected.", groups: lag },
    { id: "w", kind: "Watch out", title: `Prices ahead of results: ${n0(run.length)}`, text: "Shares are leading even though results trail the market.", groups: run },
    { id: "x", kind: "Warning", title: `${are(behind.length)} behind the market`, text: "Their typical company grew more slowly than the typical listed company.", groups: behind },
  ];
}

/** The panel's Gap (04 §7): Typical − Market in percentage points: "1.9 pts behind" / "0.4 pts ahead" / "Level" (under 0.05). */
export function gapOf(typical: number | null | undefined, market: number | null | undefined): { t: string; c: "up" | "dn" | "mut" } {
  if (typical == null || market == null) return { t: "–", c: "mut" };
  const d = typical - market;
  if (Math.abs(d) < 0.05) return { t: "Level", c: "mut" };
  return { t: `${Math.abs(d).toFixed(1)} pts ${d > 0 ? "ahead" : "behind"}`, c: d > 0 ? "up" : "dn" };
}
/** The panel's three rows: revenue and profit growth in %, the net margin change in points (C14). */
export type PerfRow = { key: "rev" | "pro" | "mar"; label: string; up: string; share: number | null | undefined; typical: string; typTone: string; market: string; mktTone: string; gap: { t: string; c: string } };
export function perfRows(i: { medianRevenueYoY?: number | null; medianProfitYoY?: number | null; medianNpmChange?: number | null; revenueUpShare?: number | null; profitUpShare?: number | null; marginUpShare?: number | null;
  market?: { medianRevenueYoY: number | null; medianProfitYoY: number | null; medianNpmChange: number | null } }): PerfRow[] {
  const m = i.market;
  return [
    { key: "rev", label: "Revenue growth", up: "Revenue grew", share: i.revenueUpShare, typical: pct(i.medianRevenueYoY), typTone: tone(i.medianRevenueYoY), market: pct(m?.medianRevenueYoY), mktTone: tone(m?.medianRevenueYoY), gap: gapOf(i.medianRevenueYoY, m?.medianRevenueYoY) },
    { key: "pro", label: "Net profit growth", up: "Profit grew", share: i.profitUpShare, typical: pct(i.medianProfitYoY), typTone: tone(i.medianProfitYoY), market: pct(m?.medianProfitYoY), mktTone: tone(m?.medianProfitYoY), gap: gapOf(i.medianProfitYoY, m?.medianProfitYoY) },
    { key: "mar", label: "Net margin change", up: "Margin improved", share: i.marginUpShare, typical: signedPts(i.medianNpmChange), typTone: tone(i.medianNpmChange), market: signedPts(m?.medianNpmChange), mktTone: tone(m?.medianNpmChange), gap: gapOf(i.medianNpmChange, m?.medianNpmChange) },
  ];
}
/** The one-line meaning under "Results vs share prices" (the approved preview's words). */
export const RP_TEXT: Record<Agree, string> = {
  Agree: "Results and share prices point the same way.", "Prices lag": "Results are ahead; share prices have not caught up yet.",
  "Prices run ahead": "Share prices are ahead of what the results show.", Mixed: "Results and prices give mixed signals.",
};
export const rpText = (a: Agree | null) => (a ? RP_TEXT[a] : "Too few companies for a price reading.");
/** The title i (02 §9): "42 industries and 5 sectors. …"; without the split while the Sector Pulse board is still loading. */
export function groupsTip(kinds: (string | undefined)[], known: boolean): string {
  const sectors = kinds.filter((k) => k === "sector").length, industries = kinds.length - sectors;
  const split = known ? [industries ? plural(industries, "industry", "industries") : "", sectors ? plural(sectors, "sector", "sectors") : ""].filter(Boolean).join(" and ") : "";
  return `${split ? split + ". " : ""}Groups with too few results so far are left out until more report. Share prices often move before results arrive, so each group’s results sit next to its price trend: where the two agree, and where one is ahead of the other.`;
}

// ------------------------------------------------------------------------------------------------ Calendar (04 §6)
export type DayCounts = { n: number; declared: number; awaiting: number; due: number };
/** A day's counts. An older server answer has only `due`: a passed day then counts as declared (the server's old rule), a day ahead as due. */
export function dayCounts(d: Pick<CalDayOut, "n" | "due" | "declared" | "awaiting" | "dueN"> | undefined): DayCounts {
  if (!d) return { n: 0, declared: 0, awaiting: 0, due: 0 };
  if (d.declared == null && d.awaiting == null && d.dueN == null) return { n: d.n, declared: d.due ? 0 : d.n, awaiting: 0, due: d.due ? d.n : 0 };
  return { n: d.n, declared: d.declared ?? 0, awaiting: d.awaiting ?? 0, due: d.dueN ?? 0 };
}
export type DayState = "done" | "await" | "due" | "";
/** Green when any company's figures are in, amber when the meeting was held but none is out, blue when meetings are ahead. */
export const dayState = (c: DayCounts): DayState => (c.declared > 0 ? "done" : c.awaiting > 0 ? "await" : c.due > 0 ? "due" : "");
/** The count line in a day box: "2 declared", "1 declared · 2 awaiting", "1 awaiting figures", "1 due". */
export function dayLine(c: DayCounts): string {
  if (c.declared && c.awaiting) return `${n0(c.declared)} declared · ${n0(c.awaiting)} awaiting`;
  if (c.declared && c.due) return `${n0(c.declared)} declared · ${n0(c.due)} due`;
  if (c.declared) return `${n0(c.declared)} declared`;
  if (c.awaiting && c.due) return `${n0(c.awaiting)} awaiting · ${n0(c.due)} due`;
  if (c.awaiting) return `${n0(c.awaiting)} awaiting figures`;
  if (c.due) return `${n0(c.due)} due`;
  return "";
}
/** The selected day's title: "Thu 10 Dec · 1 company, figures awaited" / "Sat 5 Dec · 3 companies: 1 declared, 2 awaiting figures". */
export function dayListTitle(iso: string, c: DayCounts): string {
  const head = dayTitle(iso) + " · ";
  const { n, declared: d, awaiting: a, due: u } = c;
  if (!n) return head + "no company declared";
  const co = (k: number) => plural(k, "company", "companies");
  if (d === n) return head + `${co(n)} declared`;
  if (a === n) return head + (n === 1 ? "1 company, figures awaited" : `${co(n)}, figures awaited`);
  if (u === n) return head + `${co(n)} due`;
  const parts = [d ? `${n0(d)} declared` : "", a ? `${n0(a)} awaiting figures` : "", u ? `${n0(u)} due` : ""].filter(Boolean);
  return head + `${co(n)}: ${parts.join(", ")}`;
}
/** "Due in the next 7 days: none · next: Sat 16 Jan, INDIACEM" (days from tomorrow; `ahead` from the calendar's ahead range). */
export function dueNextLine(ahead: readonly CalDayOut[] | undefined, today: string, addDays: (d: string, n: number) => string): string | null {
  if (!ahead) return null;
  const tomorrow = addDays(today, 1), end = addDays(today, 7);
  const due = ahead.filter((d) => d.date >= tomorrow && dayCounts(d).due > 0).sort((a, b) => a.date.localeCompare(b.date));
  const week = due.filter((d) => d.date <= end).reduce((t, d) => t + dayCounts(d).due, 0);
  const next = due[0];
  return `Due in the next 7 days: ${week ? n0(week) : "none"}${next ? ` · next: ${dayTitle(next.date)}, ${next.names[0] ? dayName(next.names[0]) : plural(dayCounts(next).due, "company", "companies")}` : ""}`;
}
/** The month grid, Monday first: blanks before the 1st and after the last day so the weeks are whole. */
export function monthCells(year: number, month0: number): (string | null)[] {
  const first = new Date(Date.UTC(year, month0, 1)), days = new Date(Date.UTC(year, month0 + 1, 0)).getUTCDate();
  const lead = (first.getUTCDay() + 6) % 7, out: (string | null)[] = Array(lead).fill(null);
  for (let d = 1; d <= days; d++) out.push(`${year}-${String(month0 + 1).padStart(2, "0")}-${String(d).padStart(2, "0")}`);
  while (out.length % 7) out.push(null);
  return out;
}
/** A company's lines (task #710 send-back of 17 Dec 2026, point 8: the company name first, as in #246). Title: the name in the site's display form;
 *  second line: "SYMBOL · Industry", or "BSE 531997 · Industry" for a BSE-only company; the sector alone when the industry is not set (C3). The same
 *  rule as the Companies table (v710/format.ts coLines). */
export function coSub(r: { symbol: string; name?: string | null; industry?: string | null; sector?: string | null }): string {
  const bse = /^\d+$/.test(r.symbol);
  const ind = r.industry && !/^(Sector|Macro sector): /.test(r.industry) ? r.industry : r.sector?.replace(/^(Sector|Macro sector): /, "") || "";
  const first = displayName(r.name) ? (bse ? `BSE ${r.symbol}` : r.symbol) : "";
  return [first, ind].filter(Boolean).join(" · ");
}
/** The title drops a trailing "Ltd" / "Limited" (team note of 17 Dec 2026; v710/format coName); `coFull` is the full registered name for the hover. */
export const coFull = (r: { symbol: string; name?: string | null }): string => displayName(r.name) || coTitle(r);
export const coTitle = (r: { symbol: string; name?: string | null }): string => coName(r.name) || (/^\d+$/.test(r.symbol) ? `BSE ${r.symbol}` : r.symbol);
export const initials = (s: string): string => s.replace(/[^A-Za-z]/g, "").slice(0, 2).toUpperCase() || "–";
