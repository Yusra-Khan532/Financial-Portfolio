// Task #448 (Sector Pulse, developer file 42, 02 §1.2 and §2, 06): the figures behind "For you this week" and the short "Your sectors" view. Pure functions over
// the feeds the page already loads (the board, the weekly history, /api/sector-next, the member's holdings, sector membership, last prices). Describes past
// prices; never advice.
import type { SectorHistory, StateKey } from "./sectorHistory";
import type { GroupRow, StateCode } from "./sectors";
import { OF_CODE, WORD, keyOf } from "./pulsePack";
import { capFirst } from "./dots";

/** A held share, once per symbol: quantity across lots, its last close, and its group (null: no NSE sector / industry). */
export type HeldShare = { symbol: string; qty: number; price: number | null; slug: string | null };

/** Share of the whole, by the largest-remainder method so the parts add up to 100 (in tenths). */
export function shares(values: number[]): number[] {
  const total = values.reduce((a, b) => a + b, 0);
  if (!total) return values.map(() => 0);
  const raw = values.map((v) => (v / total) * 1000), base = raw.map(Math.floor);
  let left = 1000 - base.reduce((a, b) => a + b, 0);
  const order = raw.map((r, i) => [r - Math.floor(r), i] as const).sort((a, b) => b[0] - a[0]);
  for (const [, i] of order) { if (left <= 0) break; base[i] += 1; left -= 1; }
  return base.map((t) => t / 10);
}
/** "0.5%", "8.2%" below 10; "13%", "88%" from 10 up (06). */
export const pct = (p: number): string => (p < 10 ? `${p.toFixed(1)}%` : `${Math.round(p)}%`);

/** A share's value: quantity × last close (0 when there is no price). */
export const valueOf = (h: HeldShare): number => (h.price != null && h.qty > 0 ? h.qty * h.price : 0);
/** Every share has a value (a quantity and a last close): only then do the value figures cover "your portfolio" (the Gold check of 29 Nov 2026). */
export const allValued = (held: HeldShare[]): boolean => held.every((x) => valueOf(x) > 0);

/** The state at the latest weekly close and at the one before, from the history. */
export function weeklyStates(h: SectorHistory | undefined, slug: string): (StateKey | null)[] {
  const g = h?.groups.find((x) => x.slug === slug);
  if (!g || !h) return [];
  const ends = h.week_ends?.length ? h.week_ends : [h.dates.length - 1];
  return ends.map((i) => g.states[i] ?? null);
}

/** Time in a state (06): the run of identical weekly states back from the latest; "N+ weeks" when the run covers every week in the history. */
export function timeInState(h: SectorHistory | undefined, slug: string): { weeks: number; whole: boolean } | null {
  const s = weeklyStates(h, slug);
  if (!s.length || s[s.length - 1] == null) return null;
  let n = 1;
  for (let i = s.length - 2; i >= 0 && s[i] === s[s.length - 1]; i--) n++;
  return n === s.length ? { weeks: Math.max(1, n - 1), whole: true } : { weeks: n, whole: false };
}

export type NextRow = { state: StateCode; typical_weeks: number | null; entered?: number; ended?: number; now?: number; next?: { state: StateCode; n: number }[] };
/** How long groups usually stayed in each state over the last year (/api/sector-next), in whole weeks, at least 1. */
export function typicalWeeks(rows: NextRow[] | undefined): Partial<Record<StateKey, number>> {
  const out: Partial<Record<StateKey, number>> = {};
  for (const r of rows ?? []) if (r.typical_weeks != null) out[OF_CODE[r.state]] = Math.max(1, Math.round(r.typical_weeks));
  return out;
}
const weeksWord = (n: number) => `${n} ${n === 1 ? "week" : "weeks"}`;
/** "3 weeks in this state; usually about 2 weeks" (05 §4); `long`: at least twice the usual stay and at least 4 weeks (06). */
export function stayLine(t: { weeks: number; whole: boolean } | null, usual: number | undefined): { text: string; long: boolean } | null {
  if (!t) return null;
  const now = t.whole ? `${t.weeks}+ weeks in this state` : `${weeksWord(t.weeks)} in this state`;
  return { text: usual ? `${now}; usually about ${weeksWord(usual)}` : now, long: usual != null && t.weeks >= 2 * usual && t.weeks >= 4 };
}

/** The phrase for a state's group of sectors: "sectors below trend", "sectors bouncing back" (05 §7, dev-47 G7). */
export function groupPhrase(k: StateKey, ns: string): string {
  switch (k) {
    case "sold_off": return `${ns} below trend`;
    case "losing": return `${ns} losing steam`;
    case "rising": return `${ns} rising together`;
    case "bouncing": return `${ns} bouncing back`;
    case "crash": return `${ns} bouncing back after a deep fall`;
    default: return `${ns} with no clear signal`;
  }
}
/** The state in a lead's list: "8% losing steam", "1% bouncing back after a deep fall". */
export const stateWords = (k: StateKey): string => (k === "no_signal" ? "with no clear signal" : WORD[k].toLowerCase());

export type YourGroup = { row: GroupRow; key: StateKey; was: StateKey | null; shares: HeldShare[]; value: number };
/** The member's groups: each with its shares (portfolio), its value and its state now and a week ago. */
export function yourGroups(rows: GroupRow[], held: HeldShare[], h: SectorHistory | undefined): YourGroup[] {
  return rows.flatMap((row) => {
    const s = held.filter((x) => x.slug === row.slug);
    if (!s.length) return [];
    const w = weeklyStates(h, row.slug);
    return [{ row, key: keyOf(row), was: w.length >= 2 ? w[w.length - 2] : null, shares: s, value: s.reduce((a, x) => a + valueOf(x), 0) }];
  });
}

/** "For you this week" (02 §1.2): the sentence, the value line, and the groups that changed, largest value first. `noun`: sector / industry. */
/** `whole` false when some shares have no quantity or last close (the Gold check of 29 Nov 2026): the value line then says it covers the value counted. */
export function forYou(groups: YourGroup[], held: HeldShare[], noun: "sector" | "industry", whole = true) {
  const ns = noun === "industry" ? "industries" : "sectors", n = groups.length;
  const changed = groups.filter((g) => g.was != null && g.was !== g.key).sort((a, b) => b.value - a.value);
  const head = changed.length
    ? { b: `${changed.length} of your ${n} ${ns} changed state this week.`, rest: n - changed.length ? ` ${n - changed.length} stayed where ${n - changed.length === 1 ? "it was" : "they were"}.` : "" }
    : { b: `None of your ${n} ${ns} changed state this week.`, rest: " Each is where it was a week ago." };
  const total = held.reduce((a, x) => a + valueOf(x), 0);
  const byKey = (pick: (g: YourGroup) => StateKey | null) => {
    const m = new Map<StateKey, number>();
    for (const g of groups) { const k = pick(g); if (k) m.set(k, (m.get(k) ?? 0) + g.value); }
    return m;
  };
  const now = byKey((g) => g.key), before = byKey((g) => g.was);
  const top = [...now.entries()].sort((a, b) => b[1] - a[1])[0];
  let value: string | null = null, state: StateKey | null = null, share: { p: number; w: number; phrase: string } | null = null;
  if (top && total > 0) {
    state = top[0];
    const p = Math.round((top[1] / total) * 100), w = Math.round(((before.get(top[0]) ?? 0) / total) * 100);
    value = `${p}% of ${whole ? "your portfolio" : "the value counted"} is in ${groupPhrase(top[0], ns)}, against ${w}% a week ago.`;
    share = { p, w, phrase: groupPhrase(top[0], ns) };   // task #537 (T9): the same figures as the portfolio bar's caption
  }
  return { head, value, state, changed, total, share };
}

/** The Your-sectors lead (02 §2): by value or by number of sectors. */
export function yourLead(groups: YourGroup[], held: HeldShare[], by: "value" | "count", noun: "sector" | "industry", whole = true): { b: string; rest: string } | null {
  const ns = noun === "industry" ? "industries" : "sectors";
  if (!groups.length) return null;
  const order: StateKey[] = [];
  const add = (k: StateKey, v: number, m: Map<StateKey, number>) => { if (!m.has(k)) order.push(k); m.set(k, (m.get(k) ?? 0) + v); };
  const m = new Map<StateKey, number>();
  if (by === "count") {
    for (const g of groups) add(g.key, 1, m);
    const list = [...m.entries()].sort((a, b) => b[1] - a[1]);
    const [k0, n0] = list[0];
    const tail = list.slice(1).map(([k, n]) => `${n} ${n === 1 ? "is" : "are"} ${stateWords(k)}`);
    return { b: `${n0} of your ${groups.length} ${ns} ${n0 === 1 ? "is" : "are"} ${stateWords(k0)}.`, rest: tail.length ? ` ${join(tail)}.` : "" };
  }
  for (const g of groups) add(g.key, g.value, m);
  const none = held.filter((x) => !x.slug).reduce((a, x) => a + valueOf(x), 0);
  const keys = [...m.keys()], vals = [...keys.map((k) => m.get(k)!), none];
  if (!vals.some((v) => v > 0)) return null;
  const p = shares(vals);
  const list = keys.map((k, i) => [k, p[i]] as const).sort((a, b) => b[1] - a[1]);
  const [k0, p0] = list[0];
  const tail = [...list.slice(1).filter(([, x]) => x > 0).map(([k, x]) => `${pct(x)} ${stateWords(k)}`), ...(p[p.length - 1] > 0 ? [`${pct(p[p.length - 1])} with no NSE ${noun}`] : [])];
  return { b: `${pct(p0)} of ${whole ? "your portfolio value" : "the value counted"} is in ${groupPhrase(k0, ns)}.`, rest: tail.length ? ` The rest: ${join(tail)}.` : "" };
}
/** "A, B and C". */
export const join = (xs: string[]): string => (xs.length <= 1 ? xs.join("") : `${xs.slice(0, -1).join(", ")} and ${xs[xs.length - 1]}`);

export type PeerWord = "Leader" | "In line" | "Laggard" | null;
const PEER_ORDER: Record<string, number> = { Leader: 0, "In line": 1, Laggard: 2 };
/** Leaders first, then In line, Laggard and No label (04 §2). */
export const byPeer = <T extends { label: PeerWord }>(xs: T[]): T[] => [...xs].sort((a, b) => (PEER_ORDER[a.label ?? ""] ?? 3) - (PEER_ORDER[b.label ?? ""] ?? 3));

// ------------------------------------------------------------------------------------------------ task #537 (dev pack 47 v4.4: B11, H2, J3, J4)
/** H2: time in a state (or box) as words. "3 weeks in this state", then "usually about 2 · longer than usual" (about the usual, shorter than usual so far,
 *  twice the usual or more). `label` keeps the page's own sentence ("3 weeks in this state; usually about 2 weeks") for screen readers and the hover title.
 *  `tint` is true only for twice the usual or more (H2: "which is also tinted"). A run that covers the whole history ("N+ weeks") is at least N + 1 weeks. */
export type StayVs = "longer" | "about" | "shorter" | "twice";
export const STAY_VS: Record<StayVs, string> = { longer: "longer than usual", about: "about the usual", shorter: "shorter than usual so far", twice: "twice the usual or more" };
export type Stay = { now: string; usual: string | null; vs: StayVs | null; label: string; tint: boolean };
export function stayWords(t: { weeks: number; whole: boolean } | null, usual: number | undefined, kind: "state" | "box" = "state"): Stay | null {
  if (!t) return null;
  const now = (t.whole ? `${t.weeks}+ weeks` : weeksWord(t.weeks)) + ` in this ${kind}`;
  if (usual == null || !(usual > 0)) return { now, usual: null, vs: null, label: now, tint: false };
  const w = t.whole ? t.weeks + 1 : t.weeks;
  const vs: StayVs = w >= 2 * usual ? "twice" : w > usual ? "longer" : w === usual ? "about" : "shorter";
  return { now, usual: `usually about ${usual} · ${capFirst(STAY_VS[vs])}`, vs, label: `${now}; usually about ${weeksWord(usual)}`, tint: vs === "twice" };
}

/** H2 "Both pages, read together": the grouping of Momentum and strength. Turning up now (bouncing back, after a deep fall too, or rising together) and ahead
 *  over 6 months: strong on both pages; turning up now but behind, or ahead but losing steam / below trend now: mixed; not rising now and behind: weak on both
 *  pages. No clear signal now says only where it stands over 6 months. A sector with no box yet (or in the middle) has no line. */
export type Both = { tone: "good" | "mixed" | "bad"; b: string; text: string };
export function bothPages(k: StateKey | null | undefined, corner: string | null | undefined, noun: "sector" | "industry" | "group" = "sector"): Both | null {
  if (!k || !corner || corner === "middle") return null;
  const ns = noun === "industry" ? "industries" : noun === "group" ? "groups" : "sectors";
  const ahead = corner === "ahead_gaining" || corner === "ahead_slowing";
  const up = k === "crash" || k === "bouncing" || k === "rising", down = k === "losing" || k === "sold_off";
  const nowWord = WORD[k].toLowerCase();
  if (up && ahead) return { tone: "good", b: "Strong on both pages", text: `turning up now, and ahead of other ${ns} over 6 months` };
  if (up) return { tone: "mixed", b: "Mixed", text: `turning up now, but still behind other ${ns} over 6 months` };
  if (down && ahead) return { tone: "mixed", b: "Mixed", text: `ahead over 6 months, but ${nowWord} now` };
  if (down) return { tone: "bad", b: "Weak on both pages", text: `${nowWord} now, and behind other ${ns} over 6 months` };
  return { tone: "mixed", b: "No clear signal now", text: `${ahead ? "ahead" : "behind"} over 6 months` };
}

/** T12: the rank line of a row, best rank at the right. `was` (4 weeks ago) and `now` as % from the left; the stretch between them, up or down. */
export function rankLine(rank: number | null | undefined, ranked: number | null | undefined, change4w: number | null | undefined) {
  if (rank == null || ranked == null || ranked < 2) return null;
  const pos = (r: number) => Math.round(((ranked - Math.min(ranked, Math.max(1, r))) / (ranked - 1)) * 1000) / 10;
  const was = change4w != null ? rank + change4w : rank, now = pos(rank), then = pos(was);
  return { now, was: then, left: Math.min(now, then), width: Math.round(Math.abs(now - then) * 10) / 10, dir: change4w == null || change4w === 0 ? null : change4w > 0 ? "up" as const : "dn" as const };
}
