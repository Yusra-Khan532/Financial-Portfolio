// Task #748 P4 (the Dashboard developer pack of 16 Dec 2026, 01 spec §05): the Market brief, worked out from FinLit's stored figures only.
// Four moments of the day (Before open · At the open · Now · After close), a lead sentence and one plain line for each, what the day means for the
// member's own money, and the tiles. Every sentence describes what the figures show; nothing here forecasts or advises.
import type { IndexRow } from "./indices";
import type { WorldRow } from "./worldRows";
import { lvl, pct } from "./fdMarket";

export type Stage = "pre" | "open" | "now" | "close";
export const STAGES: readonly { k: Stage; l: string }[] = [{ k: "pre", l: "Before open" }, { k: "open", l: "At the open" }, { k: "now", l: "Now" }, { k: "close", l: "After close" }];
export const OPEN_MIN = 9 * 60 + 15, SETTLED_MIN = 9 * 60 + 30, CLOSE_MIN = 15 * 60 + 30;

/** Minutes past midnight in India for a moment (default now). */
export function istMinutes(at: Date = new Date()): number {
  const m = (at.getUTCHours() * 60 + at.getUTCMinutes() + 330) % 1440;
  return m;
}
/** Today's date in India, YYYY-MM-DD. */
export const istDay = (at: Date = new Date()) => new Date(at.getTime() + 330 * 60_000).toISOString().slice(0, 10);
/** Which moment the brief opens on. Before 09:15 the pre-open; in the first quarter hour the open; then Now until 15:30; then the close.
 *  When the index's latest session is not today (a weekend or a holiday) it opens on the last session's close, or on the pre-open before 09:15. */
export function stageAt(istMin: number, today: string, session: string | null): Stage {
  if (istMin < OPEN_MIN) return "pre";
  if (session && session < today) return "close";
  if (istMin < SETTLED_MIN) return "open";
  return istMin < CLOSE_MIN ? "now" : "close";
}
/** "10:25" from the feed's time stamp ("2026-12-16T10:25:46+05:30"). */
export const hhmm = (t: string | null | undefined) => (t && /T\d\d:\d\d/.test(t) ? t.slice(11, 16) : null);

const word = (v: number) => { const a = Math.abs(v); return a < 0.1 ? null : a < 0.5 ? "A mild" : a < 1 ? "A clear" : "A sharp"; };
export type Breadth = { up: number; down: number; flat: number; average: number | null; n: number };
const MON = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"], WD = ["Sunday", "Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday"];
export const dm = (d: string) => `${+d.slice(8, 10)} ${MON[+d.slice(5, 7) - 1]}`;
export const weekday = (d: string) => WD[new Date(d + "T00:00:00Z").getUTCDay()];
const pts = (v: number) => `${v > 0 ? "+" : v < 0 ? "−" : ""}${Math.abs(v).toLocaleString("en-IN", { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`;
const n0 = (v: number) => v.toLocaleString("en-IN");

/** The lead sentence and the plain line for Now (live) or After close (the session's close). */
export function dayLead(nif: IndexRow | undefined, b: Breadth, closed: boolean): { lead: string; line: string | null } {
  if (!nif || nif.close == null || nif.changePct == null) return { lead: "The Nifty 50's move today is not loaded yet.", line: null };
  const c = nif.changePct, w = word(c), dir = c > 0 ? "up" : "down";
  const crowd = b.up + b.down > 0 ? (b.down > b.up ? (closed ? ", and more stocks fell than rose" : ", and more stocks are falling than rising") : b.up > b.down ? (closed ? ", and more stocks rose than fell" : ", and more stocks are rising than falling") : "") : "";
  const lead = closed
    ? `The Nifty 50 closed at ${lvl(nif.close)}, ${w ? `${dir} ${Math.abs(c).toFixed(2)}%` : `little changed (${pct(c)})`}${nif.points != null ? ` (${pts(nif.points)} points)` : ""}${crowd}.`
    : w ? `${w} ${c > 0 ? "rise" : "fall"} so far: the Nifty 50 is at ${lvl(nif.close)}, ${dir} ${Math.abs(c).toFixed(2)}%${crowd}.`
      : `Little change so far: the Nifty 50 is at ${lvl(nif.close)} (${pct(c)})${crowd}.`;
  if (!b.n) return { lead, line: null };
  const typ = b.average == null ? "" : ` The typical stock ${closed ? "moved" : "is"} ${pct(b.average)}${Math.abs(b.average) < 0.5 ? ", so most moves are small" : ""}.`;
  return { lead, line: closed ? `${n0(b.down)} stocks closed lower and ${n0(b.up)} higher.${typ}` : `${n0(b.down)} stocks are down and ${n0(b.up)} up.${typ}` };
}
/** The mid and small company indices beside the Nifty, as a clause ("Mid and small company indices are lower too."). */
export function sizeLine(nif: IndexRow | undefined, mid: IndexRow | undefined, small: IndexRow | undefined): string | null {
  const m = mid?.changePct, s = small?.changePct, c = nif?.changePct;
  if (m == null || s == null || c == null) return null;
  const same = (v: number) => (v > 0) === (c > 0);
  if (m < 0 && s < 0) return `Mid and small company indices are lower${same(-1) ? " too" : ""} (Midcap 100 ${pct(m)}, Smallcap 100 ${pct(s)}).`;
  if (m > 0 && s > 0) return `Mid and small company indices are higher${same(1) ? " too" : ""} (Midcap 100 ${pct(m)}, Smallcap 100 ${pct(s)}).`;
  return `Mid and small company indices are split (Midcap 100 ${pct(m)}, Smallcap 100 ${pct(s)}).`;
}
/** At the open: where the Nifty opened against the previous close and what it did after. */
export function openLead(nif: IndexRow | undefined, closed: boolean): { lead: string; line: string | null; prev: number | null } {
  if (!nif || nif.open == null || nif.close == null) return { lead: "The opening level is not loaded yet.", line: null, prev: null };
  const prev = nif.points != null ? nif.close - nif.points : null;
  if (prev == null) return { lead: `The Nifty 50 opened at ${lvl(nif.open)}.`, line: null, prev };
  const gap = nif.open - prev, up = gap >= 0, after = nif.close - nif.open;
  const then = up ? (after < 0 ? (nif.close < prev ? ", then gave up the gain and more" : ", then gave up part of the gain") : `, and ${closed ? "held" : "has held"} above it`)
    : (after > 0 ? (nif.close > prev ? ", then recovered and more" : ", then recovered part of the fall") : `, and ${closed ? "stayed" : "has stayed"} below it`);
  const lead = `The Nifty 50 opened ${Math.abs(gap) < 0.005 ? "flat" : up ? "higher" : "lower"} at ${lvl(nif.open)}${Math.abs(gap) < 0.005 ? "" : then}.`;
  const line = `It opened ${Math.abs(gap).toFixed(2)} points (${Math.abs((gap / prev) * 100).toFixed(2)}%) ${up ? "above" : "below"} the previous close of ${lvl(prev)}.`
    + (nif.high != null && nif.low != null ? (closed ? ` The day's high was ${lvl(nif.high)} and the low ${lvl(nif.low)}.` : ` The high so far is ${lvl(nif.high)} and the low ${lvl(nif.low)}.`) : "");
  return { lead, line, prev };
}
const by = (rows: readonly WorldRow[] | undefined, k: string) => rows?.find((r) => r.key === k);
/** Before the open: what overseas markets did overnight. GIFT Nifty, the usual pre-open hint, is not on FinLit yet (pack 00 FINDINGS 6). */
export function preLead(rows: readonly WorldRow[] | undefined): { lead: string; line: string } {
  const sp = by(rows, "sp500")?.d1, asia = ["nikkei", "hangseng", "shanghai"].map((k) => by(rows, k)?.d1).filter((v): v is number => v != null);
  const us = sp == null ? null : Math.abs(sp) < 0.1 ? "US markets were little changed overnight" : `US markets ${sp > 0 ? "rose" : "fell"} about ${Math.abs(sp).toFixed(1)}% at their last close`;
  const up = asia.filter((v) => v > 0).length, dn = asia.filter((v) => v < 0).length;
  const as = !asia.length ? null : up && dn ? "Asia was mixed" : up ? "Asia was higher" : dn ? "Asia was lower" : "Asia was little changed";
  const lead = us && as ? `Before the open: ${us}, and ${as}.` : us ? `Before the open: ${us}.` : as ? `Before the open: ${as}.` : "Overseas markets are not loaded yet.";
  return { lead, line: "GIFT Nifty, the usual pre-open hint, is not on FinLit yet, so this starts from the last overseas closes." };
}
export type Contrib = { sym: string; rs: number };
/** What pulled the member's money down and up today, in rupees: the three biggest falls and the two biggest gains (only real falls and gains). */
export function contribs(list: readonly { sym: string; rs: number | null | undefined }[]): { drag: Contrib[]; lift: Contrib[] } {
  const xs = list.filter((x): x is Contrib => x.rs != null && isFinite(x.rs) && x.rs !== 0).map((x) => ({ sym: x.sym, rs: x.rs }));
  return { drag: xs.filter((x) => x.rs < 0).sort((a, b) => a.rs - b.rs).slice(0, 3), lift: xs.filter((x) => x.rs > 0).sort((a, b) => b.rs - a.rs).slice(0, 2) };
}
/** The member's day beside the Nifty 50's, in words. */
export function vsNifty(mine: number | null, nifty: number | null): string | null {
  if (mine == null || nifty == null) return null;
  const d = mine - nifty, a = Math.abs(d);
  return a < 0.1 ? "in line" : a < 0.5 ? (d < 0 ? "slightly weaker" : "slightly stronger") : d < 0 ? "weaker" : "stronger";
}
/** FII · DII on the latest day, in words ("Both bought", "FII sold, DII bought"). */
export function flowWords(fii: number | null | undefined, dii: number | null | undefined): string | null {
  const s = (v: number) => (v > 0 ? "bought" : v < 0 ? "sold" : "were flat");
  if (fii == null) return null;
  if (dii == null) return `FII ${s(fii)}`;
  return (fii > 0) === (dii > 0) && fii !== 0 && dii !== 0 ? `Both ${s(fii)}` : `FII ${s(fii)}, DII ${s(dii)}`;
}
/** A figure older than its normal update time reads as stale (D-03: Brent and WTI stopped on 8 Dec). Days are calendar days. */
export function stale(asOf: string | null | undefined, today: string, maxDays = 4): boolean {
  if (!asOf) return true;
  return (Date.parse(today) - Date.parse(asOf.slice(0, 10))) / 864e5 > maxDays;
}
