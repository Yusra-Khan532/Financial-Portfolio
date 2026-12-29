// Sector Pulse as the "FinLit final pages" pack draws it (13 Nov 2026, docs/design/finlit-final-pages/05 and 06): the pack's names, colours, order and every sentence the page
// works out from the server's figures. Pure functions only, so each one is tested against the pack's own numbers (pulsePack.test.ts). Describes, never advises.
import type { Board, CornerCode, GroupRow, LeaderFlag, StateCode } from "./sectors";
import type { SectorHistory, StateKey } from "./sectorHistory";
import { nseName } from "./groupNames";
import { tw, wordsShow } from "./groupWords";
import { NSE_SECTORS as NSE_SECTOR_NAMES } from "./nseTaxonomy";

/** The order the pack lists the states in (state table, groups, legends). */
export const ORDER: StateKey[] = ["crash", "bouncing", "rising", "losing", "sold_off", "no_signal"];
export const WORD: Record<StateKey, string> = {
  crash: "Bouncing back after a deep fall", bouncing: "Bouncing back", rising: "Rising together", losing: "Losing steam", sold_off: "Below trend", no_signal: "No clear signal",
};
/** The pack's colours (chart fills and the squares). Chips use the matching pale backgrounds in sectors-pack.css. */
export const COLOUR: Record<StateKey, string> = {
  crash: "#2E7D57", bouncing: "#7CC79B", rising: "#4A78C2", losing: "#D9727C", sold_off: "#E9B949", no_signal: "#C9C4B8",
};
export const OF_CODE: Record<StateCode, StateKey> = { thrust_cap: "crash", thrust_c: "bouncing", confirmed: "rising", fading: "losing", washout: "sold_off", neutral: "no_signal" };
export const keyOf = (r: Pick<GroupRow, "state_code">): StateKey => OF_CODE[r.state_code] ?? "no_signal";

/** One line under each state's group header (pack 05/06). */
export const MEANING: Record<StateKey, string> = {
  crash: "The same broad bounce, but after a deeper fall in which almost every stock hit a new low.",
  bouncing: "After a fall, most of its stocks turned up together in a short space of time.",
  rising: "Most of its stocks are above their short, medium and longer trend.",
  losing: "A bounce or rise has lost support: fewer of its stocks are still rising.",
  sold_off: "Most of its stocks have fallen below their trend, and no broad bounce has followed yet.",
  no_signal: "No fall, bounce or broad rise: its stocks are not moving together.",
};
/** The (i) text of each state: its name and the same definition as the state table and the page guide, word for word (task #192, SECTOR-PAGES.md section 8). */
export const STATE_HELP: Record<StateKey, string> = Object.fromEntries((Object.keys(WORD) as StateKey[]).map((k) => [k, `${WORD[k]}. ${MEANING[k]}`])) as Record<StateKey, string>;

/** A group's name as every sector page shows it: NSE's own, with its commas (task #192, T12: no home-made short names; lib/groupNames.ts). */
export const short = (name: string) => nseName(name);

/** A count of Sector Pulse / Rotation groups, which mix NSE industries and sector groups, never called "industries" (task #192, T9: no count mixes levels). */
export const groupsN = (n: number) => tw(`${n} ${n === 1 ? "group" : "groups"}`);   // "19 sectors" in the Sectors view (task #333)
/** Where each of NSE's 59 industries is on Sector Pulse (task #192, T5: "accounts for all 59 industries"): its own group, inside a sector group, too small on its own, or
 *  inside a too-small sector group (which the board names without its industries: "Services" holds Engineering Services and Transport Infrastructure). `nse`: NSE's
 *  industries with their sector and listed companies (GET /api/taxonomy). */
export function accountFor(b: Pick<Board, "rows" | "too_few_stocks">, nse: { industry: string; sector?: string; companies?: number }[]) {
  const k = (n: string) => nseName(n).toLowerCase();
  const own = new Set(b.rows.filter((r) => r.kind !== "sector").map((r) => k(r.name)));
  const inSector = new Set(b.rows.filter((r) => r.kind === "sector").flatMap((r) => r.industries.map(k)));
  const fewInd = new Set((b.too_few_stocks ?? []).filter((g) => g.kind !== "sector").map((g) => k(g.name)));
  const smallSectors = (b.too_few_stocks ?? []).filter((g) => g.kind === "sector");
  const inside: Record<string, { industry: string; companies: number | null }[]> = {};
  for (const g of smallSectors) inside[g.slug] = nse.filter((i) => i.sector && k(i.sector) === k(g.name) && !own.has(k(i.industry)) && !inSector.has(k(i.industry)) && !fewInd.has(k(i.industry)))
    .map((i) => ({ industry: i.industry, companies: i.companies ?? null }));
  const placed = own.size + inSector.size + fewInd.size + Object.values(inside).reduce((s, v) => s + v.length, 0);
  const sectorGroups = b.rows.filter((r) => r.kind === "sector").length;
  if (b.rows.length && b.rows.every((r) => r.kind === "sector")) {   // the Sectors view (task #333, file 30): the 22 sectors, then the 59 industries they hold
    const sectors = new Set(nse.map((i) => i.sector && k(i.sector)).filter(Boolean)).size, few = (b.too_few_stocks ?? []).length;
    return { inside, placed, line: `All ${sectors} NSE sectors: ${b.rows.length} with a reading and ${few} too small for one. Between them they hold all ${nse.length} NSE industries.` };
  }
  const line = tw(`All ${nse.length} NSE industries: ${own.size} with a reading of their own, ${inSector.size} read together inside ${sectorGroups} sector ${sectorGroups === 1 ? "group" : "groups"}, `) +
    `${fewInd.size} too small on their own and ${placed - own.size - inSector.size - fewInd.size} inside ${smallSectors.length} too-small sector ${smallSectors.length === 1 ? "group" : "groups"}.`;
  return { inside, placed, line };
}

/** NSE's 22 sectors (task #436): the total comes from the data (read + too small) when the board is at hand, else from NSE's own list of sectors. */
export const NSE_SECTOR_COUNT: number = NSE_SECTOR_NAMES.length;
export const sectorsIn = (b: Pick<Board, "rows" | "too_few_stocks"> | undefined | null): number =>
  b && b.rows.length && b.rows.every((r) => r.kind === "sector") ? b.rows.length + (b.too_few_stocks ?? []).filter((g) => g.kind === "sector").length : NSE_SECTOR_COUNT;
/** Task #448 (developer file 42, 05 §1, owner-approved 28 Nov 2026): NSE has 22 sectors, 19 with a reading and 3 too small, so the Sectors view never counts the
 *  read ones as if they were all of them: no "19 sectors", no "All 19", no "19 of the 22 sectors" (task #436's wording, replaced by this pack). A count of the
 *  whole set says "22 NSE sectors, 3 too small for a reading" (sectorsLine); everywhere else the words need no number. The Industries view keeps its counts. */
/** For a spoken name or a sentence about all of them: "every sector with a reading" in the Sectors view; "38 groups" in the Industries view. */
export const ofSectors = (n: number, _total = NSE_SECTOR_COUNT): string => (wordsShow() !== "sectors" ? groupsN(n) : "every sector with a reading");
/** At the start of a title: "All sectors" in the Sectors view; "All 38 groups" in the Industries view. */
export const allSectors = (n: number, _total = NSE_SECTOR_COUNT): string => (wordsShow() !== "sectors" ? `All ${groupsN(n)}` : "All sectors");
/** After "N of" in the Industries view ("14 of 38 groups"); kept for that view only: use nOf() for a count of some of them. */
export const ofWhole = (n: number, _total = NSE_SECTOR_COUNT): string => (wordsShow() === "sectors" ? "the sectors with a reading" : groupsN(n));
/** "16 sectors" in the Sectors view ("In 12 of 19 sectors" becomes "In 12 sectors"); "16 of 38 groups" in the Industries view. */
export const nOf = (k: number, n: number): string => (wordsShow() === "sectors" ? `${k} ${k === 1 ? "sector" : "sectors"}` : `${k} of ${groupsN(n)}`);
/** A filter chip's "All": "All" in the Sectors view (never "All 19"), "All 38" in the Industries view. */
export const allChip = (n: number, _total = NSE_SECTOR_COUNT): string => (wordsShow() === "sectors" ? "All" : `All ${n}`);
/** The header's count (01 §2, 05 §1): "22 NSE sectors, 3 too small for a reading" (Rotation: "too small to rank"), worked out from the feed. */
export const sectorsLine = (b: Pick<Board, "rows" | "too_few_stocks">, rank = false): string => {
  const few = (b.too_few_stocks ?? []).filter((g) => g.kind === "sector").length, all = b.rows.length + few;
  return `${all} NSE sectors${few ? `, ${few} too small ${rank ? "to rank" : "for a reading"}` : ""}`;
};

/** "38 groups (33 industries and 5 sectors)", for the middle of a sentence. */
export const groupsParen = (rows: { kind?: string }[]) => { const x = groupsSplit(rows); return x.includes(": ") ? x.replace(": ", " (") + ")" : x; };
/** "38 groups: 33 industries and 5 sectors" (P7): the count and its two levels. */
export function groupsSplit(rows: { kind?: string }[]): string {
  const sectors = rows.filter((r) => r.kind === "sector").length, industries = rows.length - sectors;
  if (rows.length && !industries) return `${sectors} ${sectors === 1 ? "sector" : "sectors"}`;          // the Sectors view: every group is an NSE sector (task #192)
  const parts = [industries ? `${industries} ${industries === 1 ? "industry" : "industries"}` : "", sectors ? `${sectors} ${sectors === 1 ? "sector" : "sectors"}` : ""].filter(Boolean);
  return `${groupsN(rows.length)}${parts.length > 1 || sectors ? `: ${parts.join(" and ")}` : ""}`;
}
/** The name in a card title: the same NSE name (the pack's "IT" for "IT - Software" was a home-made short name). */
export const brief = (name: string) => nseName(name);

/** The Sector Rotation box, the pack's words and arrows. */
export const BOX: Record<Exclude<CornerCode, "middle">, { word: string; arrow: string; tone: "good" | "watch" | "info" | "bad" }> = {
  ahead_gaining: { word: "Ahead and gaining", arrow: "↗", tone: "good" }, ahead_slowing: { word: "Ahead but slowing", arrow: "→", tone: "watch" },
  behind_gaining: { word: "Behind but gaining", arrow: "↑", tone: "info" }, behind_slipping: { word: "Behind and slowing", arrow: "↘", tone: "bad" },
};
export const BOX_ORDER: Exclude<CornerCode, "middle">[] = ["ahead_gaining", "ahead_slowing", "behind_gaining", "behind_slipping"];

// ------------------------------------------------------------------------------------------------ figures for one industry
/** "N of M stocks rising": stocks above their medium (20-day) trend, of the counted ones (pack: "45 of the 67 counted finance stocks are above their medium-term trend"). */
export const risingOf = (r: GroupRow, k: "above_9" | "above_20" | "above_50" = "above_20"): number | null => {
  const v = r.breadth?.[k];
  return v == null || !r.stocks_counted ? null : Math.round((v / 100) * r.stocks_counted);
};
/** Sold off, but 4 in 5 of its stocks are already above their short trend (pack: "EARLY SIGN ... most of their stocks are already above their short trend"). */
export const EARLY_SHORT = 80;
export const isEarly = (r: GroupRow) => keyOf(r) === "sold_off" && (r.breadth?.above_9 ?? 0) >= EARLY_SHORT;
/** "1 day ago", "16 days ago": the last bounce, in trading days. */
export const bouncedAgo = (r: GroupRow): string | null => {
  const t = r.last_thrust; if (!t) return null;
  return t.sessions_ago === 0 ? "today" : `${t.sessions_ago} ${t.sessions_ago === 1 ? "day" : "days"} ago`;
};
/** Full table: "1d · deep fall", "3d · fall" (dev-47 G7). */
export const bouncedShort = (r: GroupRow): string | null => (r.last_thrust ? `${r.last_thrust.sessions_ago}d · ${r.last_thrust.type === "CAP" ? "Deep fall" : "Fall"}` : null);
export const belowHigh = (v: number | null | undefined): string | null => (v == null ? null : v >= 0 ? "at its high" : `${trim(Math.abs(v))}% below`);
const trim = (v: number) => (Math.round(v * 10) / 10).toString();

/** The states of one day and of the last Friday before it, from the history. */
export function statesAt(h: SectorHistory | undefined, back: number): Record<StateKey, number> | null {
  if (!h || !h.dates.length) return null;
  const last = h.dates.length - 1, ends = h.week_ends ?? [];
  const i = back === 0 ? last : ends.length >= 2 ? ends[ends.length - 2] : Math.max(0, last - 5);
  const out = Object.fromEntries(ORDER.map((k) => [k, 0])) as Record<StateKey, number>;
  for (const k of ORDER) out[k] = h.counts[k]?.[i] ?? 0;
  return out;
}

// ------------------------------------------------------------------------------------------------ "Today in one minute"
/** A chip in an opened dashboard card (task #135): a company that opens its report, with an optional figure (its % move or profit change). */
/** `to`: where the chip opens (default: the company report of `symbol`); e.g. an industry chip opens that industry's results (task #194). */
export type CardChip = { symbol: string; label: string; note?: string; to?: string };
/** A labelled group of chips ("Lead · 16" in green, "Lag · 11" in red). */
export type CardGroup = { label: string; tone?: "up" | "down"; chips: CardChip[] };
/** `more`: a list cut in the title or text, where the token {more} stands; the page shows "+N more ▾", which opens it in place (task #192, SECTOR-PAGES.md 6). */
export type Card = { kind: "good" | "watch" | "insight" | "warning"; title: string; text: string; groups?: CardGroup[]; note?: string; more?: string[] };
const bounceKeys: StateKey[] = ["crash", "bouncing"];
const plural = (n: number, one: string, many = one + "s") => `${n} ${n === 1 ? one : many}`;
const list = (xs: string[]) => (xs.length <= 1 ? xs.join("") : xs.slice(0, -1).join(", ") + " and " + xs[xs.length - 1]);

/** The headline sentence and the line under it (pack: "Fewer are below trend this week. 15 of 38 industries are bouncing back; a week ago just 1 was. None has most of its stocks rising together yet."). */
export function headline(rows: GroupRow[], _now: Record<StateKey, number> | null, week: Record<StateKey, number> | null, total?: number): { lead: string; rest: string; sub: string | null; tone: "bad" | "watch" | "good" } {
  const n = rows.length, cnt = (k: StateKey) => rows.filter((r) => keyOf(r) === k).length;
  const b = cnt("crash") + cnt("bouncing"), sold = cnt("sold_off"), rise = cnt("rising"), lose = cnt("losing");
  const bWeek = week ? week.crash + week.bouncing : null, sWeek = week ? week.sold_off : null;
  let lead: string;
  if (sWeek != null && sWeek > sold && b > (bWeek ?? 0)) lead = "Fewer are below trend this week.";
  else if (sWeek != null && sold > sWeek) lead = "More are below trend this week.";
  else if (rise * 2 >= n) lead = tw("Most industries are rising together.");
  else if (b * 2 >= n) lead = "Bounces are broad.";
  else lead = "A mixed picture.";
  void total;   // task #448 (05 §1): "2 sectors are bouncing back" in the Sectors view, never "2 of 19 sectors"; "2 of 38 groups" in the Industries view
  const bounce = `${nOf(b, n)} ${b === 1 ? "is" : "are"} bouncing back` + (bWeek != null ? `; a week ago ${bWeek === 1 ? "just 1 was" : bWeek === 0 ? "none was" : `${bWeek} were`}` : "") + ".";
  const together = rise === 0 ? " None has most of its stocks rising together yet." : ` ${plural(rise, "group has", "groups have")} most of ${rise === 1 ? "its" : "their"} stocks rising together.`;
  const sub = sWeek != null ? `Below trend: ${plural(sWeek, "group", "groups")} a week ago, ${sold} today.` : lose ? `Losing steam: ${lose} today.` : null;
  // task #333 (fix 2): the headline chip is red when selling is spreading, green when rises or bounces are spreading, amber when the picture is shifting
  const tone = lead === "More are below trend this week." ? "bad" : lead === "A mixed picture." ? "watch" : "good";
  return { lead, rest: " " + bounce + together, sub, tone };
}

/** The four cards beside the squares (pack 05: good sign, watch out, insight, warning). */
export function todayCards(rows: GroupRow[]): Card[] {
  const by = (k: StateKey) => rows.filter((r) => keyOf(r) === k);
  const bounce = rows.filter((r) => bounceKeys.includes(keyOf(r))).sort((a, b) => (a.last_thrust?.sessions_ago ?? 99) - (b.last_thrust?.sessions_ago ?? 99));
  const out: Card[] = [];
  if (bounce.length) {
    const crash = by("crash").length, names = bounce.slice(0, 3).map((r) => short(r.name));
    out.push({ kind: "good", title: `${plural(bounce.length, "group is", "groups are")} bouncing back`,
      more: bounce.length > 3 ? bounce.slice(3).map((r) => short(r.name)) : undefined,
      text: `${bounce.length > 3 ? `${names.join(", ")} {more}` : list(names)}: most of their stocks turned up together within days.${crash ? ` ${crash} of them bounced after a deep fall.` : ""}` });
  }
  const rise = by("rising");
  out.push(rise.length
    ? { kind: "good", title: `${plural(rise.length, "group is", "groups are")} rising together`, text: `${list(rise.slice(0, 4).map((r) => short(r.name)))}: most of their stocks are above their short, medium and longer trend.` }
    : { kind: "watch", title: tw("No industry is rising together yet"), text: tw("A bounce becomes a recovery only when most stocks stay up. Watch the bouncing industries over the next few weeks.") });
  const early = rows.filter(isEarly).sort((a, b) => (b.breadth.above_9 ?? 0) - (a.breadth.above_9 ?? 0));
  if (early.length) out.push({ kind: "insight", title: `A bounce may be forming in ${plural(early.length, "group below trend", "groups below trend")}`,
    text: early.map((r) => `${short(r.name)} (${risingOf(r, "above_9")} of ${r.stocks_counted})`).join("; ") + ": most of their stocks are already above their short trend." });
  const lose = by("losing");
  if (lose.length) out.push({ kind: "warning", title: `${plural(lose.length, "group is", "groups are")} losing steam`, text: `${list(lose.map((r) => short(r.name)))}: fewer of ${lose.length === 1 ? "its" : "their"} stocks are still rising.` });
  else if (by("sold_off").length * 2 >= rows.length) out.push({ kind: "warning", title: `${nOf(by("sold_off").length, rows.length)} are below trend`, text: "Most groups have most of their stocks below their trend, with no broad bounce yet." });
  return out.slice(0, 4);
}

/** Task #333 (file 30): the three callouts kept under "Today in one minute": the Good sign, the Warning, and "N still marked Sold off" (moved up from the map), which says
 *  why a group can read Sold off while many of its stocks are rising. A box that is not there today is left out. */
export function todayThree(rows: GroupRow[]): Card[] {
  const all = todayCards(rows), out: Card[] = [];
  const good = all.find((c) => c.kind === "good"), warn = all.find((c) => c.kind === "warning");
  if (good) out.push(good);
  if (warn) out.push(warn);
  const soldRising = rows.filter((r) => keyOf(r) === "sold_off" && (r.breadth?.above_20 ?? 0) >= 50).length;
  out.push({ kind: "watch", title: `${soldRising} still below trend`, text: "Half or more of their stocks are rising, but the state has not changed yet; it changes more slowly than the count." });
  return out;
}

// ------------------------------------------------------------------------------------------------ "How your industries are doing"
/** What a state and a Rotation box mean together for someone who owns shares in the industry (pack 05, last column). Describes, never advises. */
export function meansForYou(r: GroupRow): { text: string; tone: "good" | "watch" } {
  const k = keyOf(r), box = r.rotation?.corner;
  const ahead = box === "ahead_gaining" || box === "ahead_slowing";
  if (k === "crash" || k === "bouncing") {
    if (box === "ahead_gaining") return { text: tw("Recovering, and already ahead of most industries."), tone: "good" };
    if (box === "ahead_slowing") return { text: tw("Recovering; its lead over other industries has slowed."), tone: "good" };
    if (box === "behind_gaining") return { text: tw("Recovering, and catching up with other industries."), tone: "good" };
    return { text: tw("Recovering, though still behind most industries."), tone: "good" };
  }
  if (k === "rising") return { text: ahead ? tw("Rising broadly, and ahead of most industries.") : tw("Rising broadly, though behind most industries over 6 months."), tone: "good" };
  if (k === "losing") return { text: "Its recent rise is losing support.", tone: "watch" };
  if (k === "sold_off") {
    if (isEarly(r) && !ahead) return { text: tw("Below trend and behind most industries, but most of its stocks have started rising again. An early sign."), tone: "watch" };
    if (box === "ahead_gaining") return { text: tw("Below trend now, though still ahead of most industries over 6 months."), tone: "watch" };
    if (box === "ahead_slowing") return { text: tw("Below trend, and its lead over other industries is fading."), tone: "watch" };
    if (box === "behind_gaining") return { text: tw("Below trend, though it has been catching up with other industries."), tone: "watch" };
    return { text: tw("Below trend, and falling further behind other industries."), tone: "watch" };
  }
  return { text: "No clear direction: its stocks are not moving together.", tone: "watch" };
}

export type Holding = { symbol: string; slug: string };
const BOX_RANK: Record<string, number> = { ahead_gaining: 0, ahead_slowing: 1, behind_gaining: 2, behind_slipping: 3, middle: 4 };
/** The pack's order for "your industries": recovering ones first (by box, then rank), then sold-off ones with an early sign, then the rest by box, sold off before losing steam, largest first. */
export function yourOrder(a: GroupRow, b: GroupRow): number {
  const tier = (r: GroupRow) => (bounceKeys.includes(keyOf(r)) || keyOf(r) === "rising" ? 0 : isEarly(r) ? 1 : 2);
  const st = (r: GroupRow) => ORDER.indexOf(keyOf(r) === "losing" ? "no_signal" : keyOf(r));
  return tier(a) - tier(b) || BOX_RANK[a.rotation?.corner ?? "middle"] - BOX_RANK[b.rotation?.corner ?? "middle"]
    || (tier(a) === 0 ? (a.rotation?.rank ?? 99) - (b.rotation?.rank ?? 99) : st(a) - st(b) || b.stocks_counted - a.stocks_counted);
}
/** The cards above "How your industries are doing" (pack 05). */
export function yourCards(rows: GroupRow[], held: Holding[]): Card[] {
  const mine = rows.filter((r) => held.some((h) => h.slug === r.slug));
  const out: Card[] = [];
  const good = mine.filter((r) => bounceKeys.includes(keyOf(r)) && (r.rotation?.corner === "ahead_gaining" || r.rotation?.corner === "ahead_slowing"))
    .sort((a, b) => ORDER.indexOf(keyOf(a)) - ORDER.indexOf(keyOf(b)) || BOX_RANK[a.rotation!.corner] - BOX_RANK[b.rotation!.corner] || (a.rotation?.rank ?? 99) - (b.rotation?.rank ?? 99));
  if (good.length) out.push({ kind: "good", title: tw(`${good.length} of your industries ${good.length === 1 ? "is" : "are"} recovering and ahead of most others`),
    text: `${good.map((r) => short(r.name)).join(", ")}. ${good.length > 1 ? "This is the strongest mix on the page." : tw("Recovering, with a lead over most industries.")}` });
  const soldSyms = held.filter((h) => { const r = rows.find((x) => x.slug === h.slug); return r && keyOf(r) === "sold_off"; }).map((h) => h.symbol);
  if (soldSyms.length) out.push({ kind: "watch", title: tw(`${soldSyms.length} of your ${held.length} shares sit in industries below trend`), text: tw(`${soldSyms.join(", ")}. Their industries have not turned up together yet.`) });
  return out;
}

// ------------------------------------------------------------------------------------------------ "All industries, by state"
/** Each state's industries, in the pack's order inside a group: the freshest bounce first for the bouncing states, the most stocks rising first for the others. */
export function byState(rows: GroupRow[]): { key: StateKey; rows: GroupRow[] }[] {
  return ORDER.map((key) => {
    const rs = rows.filter((r) => keyOf(r) === key);
    rs.sort((a, b) => (bounceKeys.includes(key) ? (a.last_thrust?.sessions_ago ?? 999) - (b.last_thrust?.sessions_ago ?? 999) : 0)
      || (b.breadth.above_20 ?? 0) - (a.breadth.above_20 ?? 0) || a.name.localeCompare(b.name));
    return { key, rows: rs };
  }).filter((g) => g.rows.length);
}

// ------------------------------------------------------------------------------------------------ "Momentum and strength, side by side"
export type Cell = { names: string[]; mark: "strongest" | "weakest" | null };
/** The matrix lists Sold off before Losing steam (pack 05), unlike the state table. */
export const MATRIX_ORDER: StateKey[] = ["crash", "bouncing", "rising", "sold_off", "losing", "no_signal"];
/** Rows: the state (Sector Pulse). Columns: the Rotation box. Every industry with a box lands in one cell. */
export function matrix(rows: GroupRow[]): { states: StateKey[]; cells: Record<string, Cell> } {
  const cells: Record<string, Cell> = {};
  const states = MATRIX_ORDER.filter((k) => rows.some((r) => keyOf(r) === k));
  for (const k of states) for (const b of BOX_ORDER) cells[k + ":" + b] = { names: [], mark: (k === "crash" || k === "bouncing") && b === "ahead_gaining" ? "strongest" : k === "sold_off" && b === "behind_slipping" ? "weakest" : null };
  for (const r of rows) { const b = r.rotation?.corner; if (!b || b === "middle") continue; const c = cells[keyOf(r) + ":" + b]; if (c) c.names.push(r.name); }
  return { states, cells };
}
export function matrixCards(rows: GroupRow[]): Card[] {
  const strong = rows.filter((r) => bounceKeys.includes(keyOf(r)) && r.rotation?.corner === "ahead_gaining").map((r) => short(r.name));
  const weak = rows.filter((r) => keyOf(r) === "sold_off" && r.rotation?.corner === "behind_slipping").map((r) => short(r.name));
  const out: Card[] = [];
  if (strong.length) out.push({ kind: "good", title: `Both views agree: ${strong.join(", ")}`, text: tw("Their stocks have just turned up together, and these industries were already beating most others. A recovery with support behind it.") });
  if (weak.length) out.push({ kind: "warning", title: `Both views are negative: ${weak.length > 4 ? weak.slice(0, 4).join(", ") + " {more}" : list(weak)}`, more: weak.length > 4 ? weak.slice(4) : undefined, text: tw("Below trend and falling further behind other industries. No sign of a turn yet.") });
  return out;
}

// ------------------------------------------------------------------------------------------------ "Standout stocks in weak industries"
/** Full flag = "Strong" (industry far below its high), early flag = "Early". */
export const howStrong = (f: Pick<LeaderFlag, "tier" | "tier_code">) => (f.tier_code === 2 || /full/i.test(f.tier) ? "Strong" : "Early");
export const newHigh = (f: Pick<LeaderFlag, "sessions_ago">) => (f.sessions_ago === 0 ? "1-year high today" : `1-year high ${f.sessions_ago}d ago`);

// ------------------------------------------------------------------------------------------------ Full table view
/** The three cards above the full table (pack 06). */
export function tableCards(rows: GroupRow[], week: Record<StateKey, number> | null): Card[] {
  const shortUp = rows.filter((r) => (r.breadth.above_9 ?? 0) > 50).length, longDown = rows.filter((r) => (r.breadth.above_50 ?? 100) <= 50).length;   // half or fewer (four industries sit at exactly 50%: the pack counts them)
  const out: Card[] = [{ kind: shortUp * 2 >= rows.length ? "good" : "watch", title: shortUp * 2 >= rows.length ? "Breadth is improving fast" : "Breadth is still narrow",   // task #333: no "Good sign" on a box with no good news
    text: `${groupsN(shortUp)} now have more than half their stocks above the short trend.${week && week.sold_off * 2 >= rows.length ? " A week ago most groups were below trend." : ""}` }];
  if (longDown) out.push({ kind: "watch", title: "The longer trend has not turned", text: `In ${nOf(longDown, rows.length)}, half or fewer of the stocks are above their longer trend. Bounces need time to become uptrends.` });
  const crash = rows.filter((r) => keyOf(r) === "crash" && r.held_up != null).sort((a, b) => (a.held_up ?? 100) - (b.held_up ?? 100)).slice(0, 2);
  if (crash.length === 2) out.push({ kind: "insight", title: `${brief(crash[0].name)} and ${brief(crash[1].name)} fell hardest`, text: "Both made their low with almost every stock falling, and both have now bounced." });
  return out;
}
export type TableFilter = "all" | "bounce" | "sold_off" | "losing" | "standouts" | "yours";
export function inTableFilter(r: GroupRow, f: TableFilter, mine: Set<string>): boolean {
  const k = keyOf(r);
  if (f === "bounce") return k === "crash" || k === "bouncing";
  if (f === "sold_off") return k === "sold_off";
  if (f === "losing") return k === "losing";
  if (f === "standouts") return (r.leader_flags ?? 0) > 0;
  if (f === "yours") return mine.has(r.slug);
  return true;
}
export const boardDateLine = (b: Board) => b.date_label ?? b.date;

const WEEKDAY_LONG = ["Sunday", "Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday"];
const MON_SHORT = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
const sessionDay = (iso: string) => {
  const d = new Date(iso + "T00:00:00Z");
  return Number.isNaN(d.getTime()) ? iso : `${WEEKDAY_LONG[d.getUTCDay()]} ${d.getUTCDate()} ${MON_SHORT[d.getUTCMonth()]}`;
};
/** #898 (22 Dec 2026): the header's line while the board is a session behind the market's calendar ("Not yet updated for Monday 21 Dec; showing
 *  the close of Friday 18 Dec."), else null (the usual line stays). No alarm and no advice: what it shows, and that the newer session is not in it yet. */
export const behindLine = (b: Pick<Board, "date" | "latest_session"> | null | undefined): string | null =>
  b?.date && b.latest_session && b.latest_session > b.date
    ? `Not yet updated for ${sessionDay(b.latest_session)}; showing the close of ${sessionDay(b.date)}.` : null;

// ------------------------------------------------------------------------------------------------ "Six months of every industry" (Full table, pack 06)
const MON = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
/** "4 Sep", the pack's day format (browsers write "Sept" for some locales, so it is not left to them). */
export const dayMon = (d: string) => `${+d.slice(8, 10)} ${MON[+d.slice(5, 7) - 1]}`;
/** Each industry's state at every Friday close (the last 27 week ends), rows sorted by today's state, then by how many of its stocks are rising (medium trend), most first. */
export function fridays(h: SectorHistory): { ends: number[]; rows: { name: string; slug: string; states: (StateKey | null)[]; up: number }[] } {
  const ends = h.week_ends ?? [];
  const lastOf = (v?: (number | null)[]) => [...(v ?? [])].reverse().find((x) => x != null) ?? -1;
  const rows = h.groups.map((g) => ({ name: g.name, slug: g.slug, states: ends.map((i) => g.states[i] ?? null), up: lastOf(g.rising) }))
    .filter((r) => r.states[r.states.length - 1])
    .sort((a, b) => ORDER.indexOf(a.states[a.states.length - 1]!) - ORDER.indexOf(b.states[b.states.length - 1]!) || b.up - a.up || a.name.localeCompare(b.name));   // within a state, most stocks rising (medium trend) first, as the pack orders them
  return { ends, rows };
}
const bounceSet = new Set<StateKey | null>(["crash", "bouncing"]);
/** The three cards under the Friday squares (pack 06): turned to a bounce this week, the longest sell-off before this week, the last Friday any industry rose together. */
export function fridayCards(h: SectorHistory): Card[] {
  const ends = h.week_ends ?? [], out: Card[] = [];
  if (ends.length < 2) return out;
  const a = ends[ends.length - 2], z = ends[ends.length - 1], total = h.groups.length;
  const turned = h.groups.filter((g) => bounceSet.has(g.states[z]) && !bounceSet.has(g.states[a])).length;
  const changed = h.groups.filter((g) => g.states[z] && g.states[a] && g.states[z] !== g.states[a]);
  const fromSold = changed.filter((g) => g.states[a] === "sold_off").length;
  out.push({ kind: turned ? "good" : "watch", title: `${turned} ${turned === 1 ? "group" : "groups"} turned to a bounce this week`,
    text: `${changed.length} of ${total} changed state since ${dayMon(h.dates[a])}${fromSold * 2 > changed.length ? "; most of them came out of a long spell below trend" : ""}.` });
  let best = { name: "", run: 0 };
  for (const g of h.groups) {
    let run = 0;
    for (let j = ends.length - 2; j >= 0 && g.states[ends[j]] === "sold_off"; j--) run++;
    if (run > best.run) best = { name: g.name, run };
  }
  if (best.run >= 2) out.push({ kind: "warning", title: `Longest spell below trend: ${short(best.name)}`, text: `Below trend for ${best.run} Fridays in a row before this week.` });
  const lastRise = [...ends].reverse().find((i) => h.groups.some((g) => g.states[i] === "rising"));
  if (h.groups.some((g) => g.states[z] === "rising")) out.push({ kind: "good", title: tw("Industries rising together"), text: `${h.groups.filter((g) => g.states[z] === "rising").length} of ${total} have most of their stocks rising together at this Friday's close.` });
  else out.push({ kind: "watch", title: tw("No industry rising together"), text: lastRise != null ? tw(`The last blue square on the chart is ${dayMon(h.dates[lastRise])}: at no Friday close since then has an industry had most of its stocks rising together.`) : tw("No Friday close in the last six months had an industry with most of its stocks rising together.") });
  return out;
}
/** Standout stocks, Full table (pack 06): how many are Strong and how many Early. */
export const standoutCounts = (flags: LeaderFlag[]) => ({ strong: flags.filter((f) => howStrong(f) === "Strong").length, early: flags.filter((f) => howStrong(f) === "Early").length });
/** The index of the last bounce in a 6-month series (the ▲ on the full table's line), or null. */
export function bounceIndex(dates: string[], r: GroupRow): number | null {
  const d = r.last_thrust?.date; if (!d) return null;
  const i = dates.indexOf(d); return i >= 0 ? i : null;
}
