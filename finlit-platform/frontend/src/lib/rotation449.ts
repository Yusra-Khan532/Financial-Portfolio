// Sector Rotation, developer file 43 (task #449, 28 Nov 2026): the rules and sentences of the simpler page, worked out from the answers the page already loads
// (GET /api/rotation, /api/sectors, /api/sectors/membership, /api/search/quotes, /api/prism/scores). Nothing new from the server. Pure functions only, so each
// rule has a test (lib/rotation449.test.ts). Describes how groups have done against the average group; never advice.
import type { GroupRow } from "./sectors";
import type { RotationMap, RotationRow } from "./rotation";
import { BOX, keyOf, isEarly } from "./pulsePack";
import { BOXES, LEVEL, lastWeekBox, movedRows, type Box } from "./rotationPack";
import type { WhatNext } from "./rotation332";

/** The view's noun: sector(s) in the Sectors view, group(s) in the Industries view (Rotation reads its 38 rows as groups). */
export const noun = (n: number, sectors: boolean) => `${n} ${sectors ? (n === 1 ? "sector" : "sectors") : n === 1 ? "group" : "groups"}`;
export const nounWord = (sectors: boolean, plural = true) => (sectors ? (plural ? "sectors" : "sector") : plural ? "groups" : "group");

/** 05 §1: "22 NSE sectors, 3 too small to rank", from the feed (read + too small), never written into the code. */
export function sectorsFact(read: number, tooSmall: number): string {
  return `${read + tooSmall} NSE sectors, ${tooSmall} too small to rank`;
}

/** 05 §5: the tiles' change against last week. */
export const tileDelta = (d: number) => (d > 0 ? `${d} more than last week` : d < 0 ? `${-d} fewer than last week` : "same as last week");

/** 05 §4: a typical stay in whole weeks, at least 1, no "~" and no "wks". */
export const wholeWeeks = (w: number | null | undefined): number | null => (w == null || !Number.isFinite(w) ? null : Math.max(1, Math.round(w)));
export const aboutWeeks = (w: number | null | undefined) => { const n = wholeWeeks(w); return n == null ? null : `about ${n} ${n === 1 ? "week" : "weeks"}`; };

/** The usual stay in each box, from the server's "What happened next" counts (06: "usually" is what_next.cards[].typical_weeks on Rotation). */
export function typicalStay(m: RotationMap): Partial<Record<Box, number>> {
  const wn = (m as RotationMap & { what_next?: WhatNext | null }).what_next, out: Partial<Record<Box, number>> = {};
  for (const c of wn?.cards ?? []) { const n = wholeWeeks(c.typical_weeks); if (n != null) out[c.box] = n; }
  return out;
}

/** 02 §2 and 06: "3 weeks in this box; usually about 4 weeks". The run covers the whole history it is counted from: "N+ weeks", N the run minus one. A stay
 *  at least twice the usual one, and at least 4 weeks, is longer than usual (the gold dot). */
export function timeInBox(r: RotationRow, usual: number | undefined): { text: string; long: boolean } {
  const hist = r.rank_history.map((p) => p.corner).filter((c) => c != null);
  const whole = hist.length > 1 && r.weeks_in_corner >= hist.length && hist.every((c) => c === r.corner);
  const n = r.weeks_in_corner;
  const run = whole ? `${Math.max(1, hist.length - 1)}+ weeks` : `${n} ${n === 1 ? "week" : "weeks"}`;
  const text = `${run} in this box` + (usual != null ? `; usually about ${usual} ${usual === 1 ? "week" : "weeks"}` : "");
  return { text, long: usual != null && n >= 2 * usual && n >= 4 };
}

/** Task #537 (H2): the run in the current box as weeks, for lib/yourSectors stayWords ("3 weeks in this box" / "usually about 3 · about the usual"). A run that
 *  covers the whole history it is counted from is "N+ weeks", N the run minus one, as timeInBox says it. */
export function boxStay(r: RotationRow): { weeks: number; whole: boolean } {
  const hist = r.rank_history.map((p) => p.corner).filter((c) => c != null);
  const whole = hist.length > 1 && r.weeks_in_corner >= hist.length && hist.every((c) => c === r.corner);
  return whole ? { weeks: Math.max(1, hist.length - 1), whole: true } : { weeks: r.weeks_in_corner, whole: false };
}

/** 05 §6: "Does Sector Pulse agree?" becomes "On Sector Pulse": what Sector Pulse shows, in plain words. `to` is the box it moved (or may move) to. */
export type OnPulse = { chip: string; tone: "good" | "watch" | "bad"; line: string };
export function onPulse(from: Box, to: Box, g: GroupRow | undefined): OnPulse | null {
  if (!g || !g.state_code) return null;
  const up = LEVEL[to] > LEVEL[from] || (to === "behind_gaining" && from === "behind_slipping");
  const k = keyOf(g), bounced = k === "crash" || k === "bouncing";
  if (up) {
    if (bounced) return { chip: "Pulse also strong", tone: "good", line: "its stocks just bounced" };
    if (k === "rising") return { chip: "Pulse also strong", tone: "good", line: "most of its stocks are rising" };
    if (k === "sold_off" && isEarly(g)) return { chip: "Pulse turning up", tone: "watch", line: "most of its stocks are rising, no broad bounce yet" };
    if (k === "sold_off") return { chip: "Pulse still weak", tone: "bad", line: "its stocks are still below trend" };
    if (k === "losing") return { chip: "Pulse still weak", tone: "bad", line: "its stocks are losing steam" };
    return { chip: "Pulse unclear", tone: "watch", line: "no clear signal from its stocks" };
  }
  if (bounced) return { chip: "Pulse stronger", tone: "watch", line: "its stocks just bounced" };
  if (k === "rising") return { chip: "Pulse stronger", tone: "watch", line: "most of its stocks are rising" };
  return { chip: "Pulse also weak", tone: "bad", line: "most of its stocks are not rising" };
}

/** Sector Pulse's state word for a group ("On Sector Pulse: Below trend"). */
export const PULSE_WORD = { crash: "Bouncing back after a deep fall", bouncing: "Bouncing back", rising: "Rising together", losing: "Losing steam", sold_off: "Below trend", no_signal: "No clear signal" } as const;
export const pulseWord = (g: GroupRow | undefined) => (g?.state_code ? PULSE_WORD[keyOf(g)] : null);

/** Joins places: "A", "A and B", "A, B and C". */
export const andList = (xs: string[]) => (xs.length <= 1 ? xs.join("") : `${xs.slice(0, -1).join(", ")} and ${xs[xs.length - 1]}`);
const times = (n: number) => (n === 1 ? "once" : `${n} times`);

/** 05 §7: the Changed box lead. "4 sectors changed box this week, 3 of them yours. 2 moved to Behind and slowing and 2 to Ahead but slowing." */
export function changedLead(m: RotationMap, mine: Set<string>, sectors: boolean): { lead: string; rest: string } | null {
  const mv = movedRows(m);
  if (!mv.length) return null;
  const yours = mv.filter((x) => mine.has(x.r.slug)).length;
  const own = !mine.size || !yours ? "" : mv.length === 1 ? ", and it is yours" : yours === mv.length ? ", all of them yours" : `, ${yours} of them yours`;
  const lead = `${noun(mv.length, sectors)} changed box this week${own}.`;
  const by = BOXES.map((b) => ({ b, n: mv.filter((x) => x.to === b).length })).filter((x) => x.n).sort((a, b) => b.n - a.n);
  const rest = mv.length === 1 ? `It moved to ${BOX[by[0].b].word}.` : by.length === 1 ? `All moved to ${BOX[by[0].b].word}.`
    : `${andList(by.map((x, i) => `${x.n}${i === 0 ? " moved" : ""} to ${BOX[x.b].word}`))}.`;
  return { lead, rest };
}

/** A box's name from its code (the page's words, dev-47 G7), the server's name only for a code the page does not know. */
const boxName = (x: { box: string; box_name: string }) => (BOX as Record<string, { word: string } | undefined>)[x.box]?.word ?? x.box_name;
/** 02 §5 and 05 §7: "What happened next", one box at a time. */
export function nextSentence(c: WhatNext["cards"][number], sectors: boolean): { box: string; text: string } {
  const who = sectors ? "a sector moved" : "a group moved";
  const stay = aboutWeeks(c.typical_weeks);
  const went = c.next.length ? ` Of the ${c.ended} that left, it went to ${andList(c.next.map((x, i) => `${i === 0 ? "**" + boxName(x) + "** " : boxName(x) + " "}${times(x.n)}`))}.` : c.ended ? "" : " No stay that began in this window has ended yet.";
  return { box: boxName(c), text: `: ${who} into it **${c.entered}** ${c.entered === 1 ? "time" : "times"} over this period.${stay ? ` It usually stayed **${stay}**.` : ""}${went}` };
}

/** 06: percentages that add up to 100 (largest remainder); one decimal below 10%, whole numbers above. */
export function sharesOf(values: number[]): number[] {
  const tot = values.reduce((a, b) => a + b, 0);
  if (!(tot > 0)) return values.map(() => 0);
  const raw = values.map((v) => (v / tot) * 1000), base = raw.map(Math.floor);
  let left = 1000 - base.reduce((a, b) => a + b, 0);
  raw.map((v, i) => ({ i, f: v - Math.floor(v) })).sort((a, b) => b.f - a.f).forEach(({ i }) => { if (left > 0) { base[i]++; left--; } });
  return base.map((x) => x / 10);
}
export const pctText = (p: number) => (p < 10 ? `${p.toFixed(1)}%` : `${Math.round(p)}%`);

/** 02 §1: For you this week. `value` is each held group's value (quantity × last close); `null` when no price is known yet. */
export type ForYou = { n: number; changed: { r: RotationRow; from: Box | null }[]; stayed: number; aheadNow: number | null; aheadWeekAgo: number | null; share: Map<string, number> };
export function forYou(m: RotationMap, held: Set<string>, value: Map<string, number>): ForYou {
  const rows = m.rows.filter((r) => held.has(r.slug));
  const changed = rows.filter((r) => m.moved_this_week.some((x) => x.slug === r.slug)).map((r) => ({ r, from: lastWeekBox(m, r) }));
  const vals = rows.map((r) => value.get(r.slug) ?? 0), tot = vals.reduce((a, b) => a + b, 0), pct = sharesOf(vals);
  const share = new Map(rows.map((r, i) => [r.slug, pct[i]]));
  const ahead = (b: string | null | undefined) => b === "ahead_gaining" || b === "ahead_slowing";
  const sum = (f: (r: RotationRow) => boolean) => (tot > 0 ? Math.round(rows.reduce((a, r) => a + (f(r) ? value.get(r.slug) ?? 0 : 0), 0) / tot * 100) : null);
  return { n: rows.length, changed, stayed: rows.length - changed.length, aheadNow: sum((r) => ahead(r.corner)), aheadWeekAgo: sum((r) => ahead(lastWeekBox(m, r))), share };
}
export function forYouSentence(f: ForYou, sectors: boolean): { lead: string; rest: string } {
  const all = noun(f.n, sectors);
  if (!f.changed.length) return { lead: `None of your ${all} changed box this week.`, rest: "Each is where it was a week ago." };
  return { lead: `${f.changed.length} of your ${all} changed box this week.`, rest: f.stayed ? `${f.stayed} stayed where ${f.stayed === 1 ? "it was" : "they were"}.` : "" };
}

/** 04 §3: the technical chip of a score from −100 to +100. Decimals only when rounding would move the score across a band edge. */
export type Tech = { mark: string; word: string; tone: "up2" | "up" | "flat" | "dn" | "dn2"; score: string };
export function techBand(score: number | null | undefined): Tech | null {
  if (score == null || !Number.isFinite(score)) return null;
  const band = (s: number) => (s >= 50 ? 2 : s >= 20 ? 1 : s > -20 ? 0 : s > -50 ? -1 : -2);
  const r = Math.round(score), txt = band(r) === band(score) ? String(Math.abs(r)) : Math.abs(score).toFixed(1);
  const sign = txt === "0" ? "" : score > 0 ? "+" : "−";
  const b = band(score);
  const [mark, word, tone] = b === 2 ? ["▲▲", "Strong uptrend", "up2"] : b === 1 ? ["▲", "Uptrend", "up"] : b === 0 ? ["◆", "Sideways", "flat"] : b === -1 ? ["▼", "Downtrend", "dn"] : ["▼▼", "Strong downtrend", "dn2"];
  return { mark, word, tone: tone as Tech["tone"], score: `${sign}${txt}` };
}
/** 06: "Technical: rising on both": short-term and long-term scores both +20 or more. */
export const risingOnBoth = (s: number | null | undefined, l: number | null | undefined) => s != null && l != null && s >= 20 && l >= 20;

/** 01 §1: the steps of the Simple view. The "Your …" step is left out for a member with no shares and no watchlist. */
export type StepId = "today" | "yours" | "all" | "chg" | "chk" | "inside";
export type Step = { id: StepId; label: string; quick: boolean };
export function stepsFor(sectors: boolean, hasShares: boolean): Step[] {
  const s: Step[] = [
    { id: "today", label: "Today", quick: true },
    { id: "yours", label: sectors ? "Your sectors" : "Your groups", quick: true },
    { id: "all", label: sectors ? "All sectors" : "All groups", quick: false },
    { id: "chg", label: "What changed", quick: false },
    { id: "chk", label: "Ranking checks", quick: false },
    { id: "inside", label: sectors ? "Inside a sector" : "Inside an industry", quick: false },
  ];
  return hasShares ? s : s.filter((x) => x.id !== "yours");
}
/** 01 §1, New since your last visit: Today always; "Your …" when one of the member's groups changed box at the latest close; "All …" and "What changed" when any did. */
export function newSteps(m: RotationMap, mine: Set<string>): Set<StepId> {
  const out = new Set<StepId>(["today"]);
  if (m.moved_this_week.length) { out.add("all"); out.add("chg"); }
  if (m.moved_this_week.some((x) => mine.has(x.slug))) out.add("yours");
  return out;
}
/** The seen list's key: page, view and the reading's date, so a new close brings the dots back. */
export const seenKey = (sectors: boolean, date: string) => `rp449:seen:${sectors ? "sectors" : "industries"}:${date}`;

/** 02 §2 (as on Sector Pulse): Count by, Value or Number of shares, on My portfolio. Each part is one box, or the shares with no NSE sector. */
export type CountBy = "value" | "number";
export type YourPart = { key: Box | "none"; n: number; share: number };
const boxWord = (b: Box) => BOX[b].word.toLowerCase();
const groupPhrase = (b: Box, sectors: boolean) => `${nounWord(sectors)} that are ${boxWord(b)}`;
/** The parts of the stacked bar: by value, each box's value (quantity × last close) and the no-sector shares' value; by number, each box's shares and the
 *  shares with no sector, every share counted once. Shares are % adding up to 100 (largest remainder). */
export function yourParts(by: CountBy, rows: RotationRow[], value: Map<string, number>, shares: Map<string, number>, none: { value: number; count: number }): YourPart[] {
  const parts = BOXES.map((b) => { const rs = rows.filter((r) => r.corner === b); return { key: b as Box | "none", n: rs.reduce((a, r) => a + (by === "value" ? value.get(r.slug) ?? 0 : shares.get(r.slug) ?? 0), 0) }; });
  parts.push({ key: "none", n: by === "value" ? none.value : none.count });
  const pct = sharesOf(parts.map((p) => p.n));
  return parts.map((p, i) => ({ ...p, share: pct[i] })).filter((p) => p.n > 0);
}
/** A part's share in the lead: "under 0.1%" for a real value too small to show in tenths, never "0.0%". */
const partPct = (p: number) => (p > 0 ? pctText(p) : "under 0.1%");
/** The lead: by value, "53% of your portfolio value is in sectors that are ahead and gaining. The rest: …" (`whole` false, when some shares have no
 *  quantity: "53% of the value counted is in …"); by number, "5 of your 14 sectors are ahead and gaining. 3 are ahead but slowing and 2 are behind and slowing." */
export function yourLead(by: CountBy, rows: RotationRow[], parts: YourPart[], sectors: boolean, whole = true): { lead: string; rest: string } | null {
  if (by === "value") {
    const box = parts.filter((p) => p.key !== "none").sort((a, b) => b.n - a.n);
    if (!box.length) return null;
    const top = box[0], others = parts.filter((p) => p !== top);
    const word = (p: YourPart) => `${partPct(p.share)} ${p.key === "none" ? `with no NSE ${sectors ? "sector" : "industry"}` : boxWord(p.key)}`;
    return { lead: `${partPct(top.share)} of ${whole ? "your portfolio value" : "the value counted"} is in ${groupPhrase(top.key as Box, sectors)}.`, rest: others.length ? `The rest: ${andList(others.map(word))}.` : "" };
  }
  const by2 = BOXES.map((b) => ({ b, n: rows.filter((r) => r.corner === b).length })).filter((x) => x.n).sort((a, b) => b.n - a.n);
  if (!by2.length) return null;
  const [top, ...rest] = by2, is = (n: number) => (n === 1 ? "is" : "are");
  return { lead: `${top.n} of your ${noun(rows.length, sectors)} ${is(top.n)} ${boxWord(top.b)}.`, rest: rest.length ? `${andList(rest.map((x) => `${x.n} ${is(x.n)} ${boxWord(x.b)}`))}.` : "" };
}
/** Task #449, the Gold check of 29 Nov 2026: what "Count by: Value" can honestly count. A share counts by value only with a real quantity (what is left of
 *  its buys, first in, first out, exactly as /my-investments reads it: lib/myInvest sharesBody) and a last close. A name added without a quantity is kept in
 *  the list as 1 share, not owned; it is never valued as 1 share. `groupOf`: each share's group (null until membership has loaded); `price`: last closes
 *  (null until they have loaded). FinLit never invents a figure: what is left out is listed, so the page can say why. */
export type ValueBasis = { value: Map<string, number>; none: { value: number; count: number }; of: number; counted: number;
  /** no quantity yet */ noQty: string[]; /** a quantity, but no last close */ noPrice: string[]; /** shares with no NSE sector that are left out */ looseLeft: string[]; pricesIn: boolean };
export function valueBasis(shares: { symbol: string; qty: number | null }[], groupOf: ReadonlyMap<string, string> | null, price: ReadonlyMap<string, number> | null): ValueBasis {
  const value = new Map<string, number>(), none = { value: 0, count: 0 }, noQty: string[] = [], noPrice: string[] = [], looseLeft: string[] = [];
  let counted = 0;
  for (const { symbol, qty } of shares) {
    const slug = groupOf ? groupOf.get(symbol) ?? null : undefined, p = price?.get(symbol);
    if (slug === null) none.count++;
    const v = qty != null && qty > 0 && p != null && p > 0 ? qty * p : null;
    if (v == null) {
      if (qty == null || !(qty > 0)) noQty.push(symbol); else noPrice.push(symbol);
      if (slug === null) looseLeft.push(symbol);
      continue;
    }
    counted++;
    if (slug === null) none.value += v; else if (slug) value.set(slug, (value.get(slug) ?? 0) + v);
  }
  return { value, none, of: shares.length, counted, noQty, noPrice, looseLeft, pricesIn: price != null };
}
const listSyms = (xs: string[]) => (xs.length <= 3 ? andList(xs) : `${xs.slice(0, 3).join(", ")} and ${xs.length - 3} more`);
/** Why Value is off (nothing can be counted by value), or how many shares it counts (some can); null when it counts every share. */
export function valueNote(b: ValueBasis, sectors: boolean): { off: boolean; text: string } | null {
  if (b.counted === b.of) return null;
  const one = sectors ? "sector" : "industry";
  if (!b.counted) {
    if (b.noQty.length === b.of) return { off: true, text: `${b.of === 1 ? "Your share has no quantity yet" : `None of your ${b.of} shares has a quantity yet`}: add quantities in My portfolio to count by value. Until then each share counts once.` };
    if (!b.pricesIn) return { off: true, text: "Value needs each share's last close; it is not loaded yet." };
    return { off: true, text: `Value needs a quantity and a last close. ${b.noQty.length ? `${b.noQty.length} of your ${b.of} shares ${b.noQty.length === 1 ? "has" : "have"} no quantity and ` : ""}${b.noPrice.length} ${b.noPrice.length === 1 ? "has" : "have"} no last close yet. Until then each share counts once.` };
  }
  const left = [b.noQty.length ? `${b.noQty.length} ${b.noQty.length === 1 ? "has" : "have"} no quantity yet` : "", b.noPrice.length ? `${b.noPrice.length} ${b.noPrice.length === 1 ? "has" : "have"} no last close yet` : ""].filter(Boolean);
  const n = b.of - b.counted;
  const loose = b.looseLeft.length ? ` That includes ${b.looseLeft.length === 1 ? `the share with no NSE ${one}` : `${b.looseLeft.length} shares with no NSE ${one}`} (${listSyms(b.looseLeft)}), so ${b.looseLeft.length === 1 ? "its" : "their"} value is not known.` : "";
  const why = left.length === 1 ? `The other ${n} ${left[0].replace(/^\d+ /, "")}` : `Of the other ${n}, ${andList(left)}`;
  return { off: false, text: `Value counts ${b.counted} of your ${b.of} shares, the ones with a quantity and a last close. ${why} (${listSyms([...b.noQty, ...b.noPrice])}), so ${n === 1 ? "it is" : "they are"} left out.${loose}` };
}
/** The peer line: the member's shares by their label in their own group, and a second sentence for the largest box when it holds 3 or more shares. */
export function peerLine(rows: RotationRow[], held: Map<string, string[]>, peers: Map<string, string | null>, sectors: boolean) {
  const all = new Set(rows.flatMap((r) => held.get(r.slug) ?? []));
  const lab = (s: string) => peers.get(s) ?? null;
  const count = { Leader: 0, "In line": 0, Laggard: 0, none: 0 };
  all.forEach((s) => { const l = lab(s); if (l === "Leader" || l === "In line" || l === "Laggard") count[l]++; else count.none++; });
  const by = BOXES.map((b) => { const syms = [...new Set(rows.filter((r) => r.corner === b).flatMap((r) => held.get(r.slug) ?? []))]; return { b, syms }; }).sort((a, b) => b.syms.length - a.syms.length)[0];
  const lead = by && by.syms.length >= 3 ? by.syms.filter((s) => lab(s) === "Leader").length : null;
  return { count, more: by && lead != null ? `In ${groupPhrase(by.b, sectors)}, ${lead} of your ${by.syms.length} shares ${lead === 1 ? "is a Leader" : "are Leaders"}.` : "" };
}

/** 07 B4: text on a heat-map cell keeps 4.5:1. White where white passes; else the dark ink (#132226) where that passes; else the cell darkens until white passes.
 *  `rgb` is the cell's colour; the answer is the cell colour to draw and which ink. */
const lum = (c: number[]) => { const f = (v: number) => { const s = v / 255; return s <= 0.03928 ? s / 12.92 : ((s + 0.055) / 1.055) ** 2.4; }; return 0.2126 * f(c[0]) + 0.7152 * f(c[1]) + 0.0722 * f(c[2]); };
export const contrast = (a: number[], b: number[]) => { const x = lum(a), y = lum(b); return (Math.max(x, y) + 0.05) / (Math.min(x, y) + 0.05); };
export const INK_DARK = [19, 34, 38], INK_LIGHT = [255, 255, 255];
export function inkFor(rgb: number[]): { bg: number[]; ink: "light" | "dark" } {
  if (contrast(rgb, INK_LIGHT) >= 4.5) return { bg: rgb, ink: "light" };
  if (contrast(rgb, INK_DARK) >= 4.5) return { bg: rgb, ink: "dark" };
  let c = rgb;
  for (let i = 0; i < 40 && contrast(c, INK_LIGHT) < 4.5; i++) c = c.map((v) => Math.round(v * 0.94));
  return { bg: c, ink: "light" };
}

/** 01 §1, "Saving it": a member's seen steps live in prefs.viewsSeen (saved to the account), keyed by page and view ("r49s" Sectors, "r49i" Industries) and
 *  the reading's date, e.g. "r49s:2026-11-20-chg". A new close brings the dots back; older dates of the same view are dropped when a step is marked seen, so
 *  the list (60 entries at most) never fills up. */
export const viewsSeenPrefix = (sectors: boolean) => (sectors ? "r49s" : "r49i");
export function seenFromPrefs(list: readonly string[], sectors: boolean, date: string): Set<StepId> {
  const p = `${viewsSeenPrefix(sectors)}:${date}-`;
  return new Set(list.filter((x) => x.startsWith(p)).map((x) => x.slice(p.length) as StepId));
}
export function withSeen(list: readonly string[], sectors: boolean, date: string, ids: StepId[]): string[] {
  const pre = viewsSeenPrefix(sectors) + ":", p = `${pre}${date}-`;
  const keep = list.filter((x) => !x.startsWith(pre) || x.startsWith(p));
  return [...new Set([...keep.filter((x) => x.startsWith(p)), ...ids.map((i) => p + i), ...keep.filter((x) => !x.startsWith(p))])];   // ours first: prefs keeps the first 60
}

/** 04 §4: "a" or "an" before the noun. */
export const article = (w: string) => (/^[aeiou]/i.test(w) ? `an ${w}` : `a ${w}`);
