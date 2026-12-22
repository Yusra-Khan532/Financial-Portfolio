// Task #715 (Discover page pack of 13 Dec 2026, 04 §1.2, §2, §4, §5): every figure the page top, Themes, What changed and Sectors draw, worked out
// on the client from the data the page already reads (GET /api/discovery/board joined with /api/screener/universe, Sector Rotation, Sector Pulse and
// the peer labels in discovery/model.ts useDiscover). Pure functions only, so each rule is tested on its own (figures715.test.ts).
// Why the client: the board already carries every placed company (about 1,480 rows) with its NSE classification, and the prices and readings are
// already joined per plan; every figure here is a count or a median over those rows (a few milliseconds), so no new endpoint and no second copy of
// plan-gated readings on the server. Describes; never advice.
import { EVENTS, STAGES, isUp, med, type Board, type BoardTheme, type DRow, type Filing } from "../../../discovery/model";
import { shortName } from "../../../lib/companyLabel";

/** U+2212, the minus sign everywhere (04 §2). */
export const MINUS = "−";
/** A missing value: the em dash, muted, titled "No figure" (04 §2, live bug C7). */
export const DASH = "—";
export const NO_FIGURE = "No figure";
/** NSE's own classification, broad to narrow (the "of NSE's 59" in the texts). */
export const NSE = { macros: 12, sectors: 22, industries: 59 } as const;

// ------------------------------------------------------------------------------------------------ formats (04 §2)
/** Indian digit grouping of a whole number (1,35,101), U+2212 for a negative one. */
export function inGroup(n: number): string {
  const neg = n < 0;
  let s = String(Math.round(Math.abs(n)));
  if (s.length > 3) {
    const last = s.slice(-3); let rest = s.slice(0, -3); const p: string[] = [];
    while (rest.length > 2) { p.unshift(rest.slice(-2)); rest = rest.slice(0, -2); }
    if (rest) p.unshift(rest);
    s = p.join(",") + "," + last;
  }
  return (neg && s !== "0" ? MINUS : "") + s;
}
/** A move or median: one decimal, its sign, Indian grouping; above +999% reads ">+999%"; missing is the dash. */
export function pct(v: number | null | undefined): string {
  if (v == null || !Number.isFinite(v)) return DASH;
  if (v > 999) return ">+999%";
  const t = Math.abs(v).toFixed(1).split(".");
  const zero = Number(t[0]) === 0 && Number(t[1]) === 0;
  return (zero ? "" : v > 0 ? "+" : v < 0 ? MINUS : "") + inGroup(Number(t[0])) + "." + t[1] + "%";
}
/** "up" / "dn" / "mut": the colour of a signed figure (a missing one is muted). */
export const sign = (v: number | null | undefined) => (v == null || !Number.isFinite(v) ? "mut" : v > 0 ? "up" : v < 0 ? "dn" : "mut");
/** Market value in ₹ crore, no decimals, Indian grouping: ₹1,55,954 Cr (the pack writes "cr"; the site's one spelling is "Cr", task #660 L). */
export const crore = (v: number | null | undefined) => (v == null || !Number.isFinite(v) ? DASH : "₹" + inGroup(v) + " Cr");
export const plural = (n: number, one: string, many: string) => `${inGroup(n)} ${n === 1 ? one : many}`;
const MON = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
/** "13 Nov" and "14 Nov 2026" from a YYYY-MM-DD day (or a full time stamp). */
export function dShort(d: string | null | undefined): string {
  const m = d ? /^(\d{4})-(\d{2})-(\d{2})/.exec(d) : null;
  return m ? `${Number(m[3])} ${MON[Number(m[2]) - 1]}` : "";
}
export function dLong(d: string | null | undefined): string {
  const m = d ? /^(\d{4})-(\d{2})-(\d{2})/.exec(d) : null;
  return m ? `${Number(m[3])} ${MON[Number(m[2]) - 1]} ${m[1]}` : "";
}
/** A company name as shown: without a trailing "Ltd" / "Limited" (the page rulebook; the Dashboard's helper, lib/companyLabel shortName, #748). The full
 *  registered name stays on hover, and search matches the full name. */
export const coName = (n: string) => shortName(n) || n;
/** The earnings-call topic page's slug (04 §1.2): lower case, "&" to "and", other signs to "-". */
export const topicSlug = (label: string) => label.toLowerCase().replace(/&/g, "and").replace(/[^a-z0-9]+/g, "-").replace(/^-|-$/g, "");

// ------------------------------------------------------------------------------------------------ themes (01 §2, §6; 04 §4)
export type Stages = [number, number, number, number, number];
export type ThemeFig = {
  name: string; label: string; broad: boolean; n: number; also: number; m3: number | null; m1y: number | null; fil: number; pos: number; neg: number;
  /** companies in a long-term uptrend and their share of all companies here (a Gold reading; 0 / null when the plan does not carry it) */
  upN: number; up: number | null; stages: Stages; verify: string[]; rows: DRow[];
};
export const stageCounts = (rows: Pick<DRow, "st">[]): Stages => {
  const c: Stages = [0, 0, 0, 0, 0];
  for (const r of rows) { const i = (STAGES as readonly string[]).indexOf(r.st); c[i < 0 ? 4 : i]++; }
  return c;
};
/** Task #660 (11-3): a theme's name as the site writes names, in sentence case: the first word keeps its capital, the others are lower case, except
 *  acronyms and words with a capital inside them (AI, GenAI, EV, IoT, XR, SaaS, IT, MoU) and "Industry 4.0". "Financial Services & Trading" reads
 *  "Financial services & trading". The data keeps its names (they are keys); only what is shown changes. */
export function themeCase(s: string): string {
  return s.split(/(\s+)/).map((w, i) => {
    if (i === 0 || /^\s+$/.test(w) || /^[^a-z]*$/.test(w) || /[A-Z]/.test(w.slice(1)) || /^Industry$/.test(w) && /Industry\s+4\.0/.test(s)) return w;
    return w.charAt(0).toLowerCase() + w.slice(1);
  }).join("");
}

/** Every theme with at least one company, in the board's names (the label is the one full name, 04 §2). */
export function themeFigures(board: Pick<Board, "themes">, rows: DRow[]): ThemeFig[] {
  const by = new Map<string, DRow[]>();
  for (const r of rows) { const a = by.get(r.th); if (a) a.push(r); else by.set(r.th, [r]); }
  return board.themes.filter((t) => (by.get(t.name)?.length ?? 0) > 0).map((t: BoardTheme) => {
    const rs = by.get(t.name) ?? [], upN = rs.filter(isUp).length, anyLt = rs.some((r) => r.lt != null);
    return { name: t.name, label: themeCase(t.label || t.name), broad: !!t.broad, n: rs.length, also: t.also ?? 0, m3: med(rs.map((r) => r.r3m)), m1y: med(rs.map((r) => r.r1y)),
      fil: t.news?.filings ?? 0, pos: t.news?.positive ?? 0, neg: t.news?.negative ?? 0, upN, up: anyLt && rs.length ? Math.round((upN * 100) / rs.length) : null,
      stages: stageCounts(rs), verify: t.verify ?? [], rows: rs };
  });
}
export const BEST_MIN = 10;
/** The five figures of the strip (01 §2). Biggest theme, best 1-year median and most filings are among the 30 themes (the 2 broad groups are groups,
 *  not themes); the best 1-year median only among themes with 10 or more companies (live bug E18: one company alone topped it). */
export function stripFigures(board: Pick<Board, "companies" | "read">, figs: ThemeFig[]) {
  const spec = figs.filter((t) => !t.broad);
  const top = <T,>(a: T[], k: (x: T) => number | null) => a.reduce<T | null>((b, x) => { const v = k(x); return v != null && (b == null || v > (k(b) ?? -Infinity)) ? x : b; }, null);
  return {
    placed: board.companies, read: board.read, themes: figs.length, specific: spec.length, broad: figs.length - spec.length,
    biggest: top(spec, (t) => t.n), best: top(spec.filter((t) => t.n >= BEST_MIN), (t) => t.m1y), most: top(spec, (t) => t.fil),
  };
}
export type TSort = "n" | "m3" | "m1y" | "fil" | "up";
export type Per = "m3" | "m1y";
/** Theme cards in the chosen order, high to low, ties to more companies; a missing figure last (04 §5). */
export function sortThemes(list: ThemeFig[], key: TSort): ThemeFig[] {
  const v = (t: ThemeFig): number | null => (key === "n" ? t.n : key === "fil" ? t.fil : key === "up" ? t.up : t[key]);
  return list.slice().sort((a, b) => {
    const x = v(a), y = v(b);
    if (x == null && y == null) return b.n - a.n;
    if (x == null) return 1;
    if (y == null) return -1;
    return y - x || b.n - a.n;
  });
}
/** Rising / Falling on the chosen period's median, the name filter, and "Only these" (themes holding one of the list's names). */
export function filterThemes(list: ThemeFig[], f: { q?: string; move?: "" | "up" | "dn"; per: Per; only?: Set<string> | null }): ThemeFig[] {
  const q = (f.q ?? "").trim().toLowerCase();
  return list.filter((t) => (!q || t.label.toLowerCase().includes(q) || t.name.toLowerCase().includes(q))
    && (f.move !== "up" || (t[f.per] != null && t[f.per]! > 0)) && (f.move !== "dn" || (t[f.per] != null && t[f.per]! < 0))
    && (!f.only || t.rows.some((r) => f.only!.has(r.s))));
}

// ------------------------------------------------------------------------------------------------ the theme spread (01 §6.4 col 2; 04 §1.2)
export type Lvl = "ind" | "sct" | "mac";
const lvlOf = (r: DRow, l: Lvl) => (l === "ind" ? r.ind : l === "sct" ? r.sct : r.mac);
/** Companies by NSE industry, sector or macro sector, most first (ties A–Z); `n` = how many of that level hold one. */
export function countBy(rows: DRow[], l: Lvl): { n: number; l: [string, number][] } {
  const m = new Map<string, number>();
  for (const r of rows) { const k = lvlOf(r, l); if (k) m.set(k, (m.get(k) ?? 0) + 1); }
  const list = [...m].sort((a, b) => b[1] - a[1] || a[0].localeCompare(b[0]));
  return { n: list.length, l: list };
}
export const LVL_OF: Record<Lvl, { of: number; many: string; one: string }> = {
  ind: { of: NSE.industries, many: "industries", one: "industry" }, sct: { of: NSE.sectors, many: "sectors", one: "sector" }, mac: { of: NSE.macros, many: "macro sectors", one: "macro sector" },
};
/** "37 of NSE's 59 industries" */
export const spreadHead = (n: number, l: Lvl) => `${n} of NSE’s ${LVL_OF[l].of} ${LVL_OF[l].many}`;

// ------------------------------------------------------------------------------------------------ sectors in three levels (01 §8; 04 §1.2)
export type Reading = { cc: DRow["cc"]; cn: string | null; pulse: string | null; pcode: string | null } | null;
export type LevelFig = {
  name: string; n: number; m3: number | null; m1y: number | null; upN: number; up: number | null;
  /** themes by companies (broad groups included), most first */ themes: [string, number][];
  /** the most common main theme leaving out the 2 broad groups, with its count */ spec: [string, number] | null;
  rows: DRow[];
};
export type MacroFig = LevelFig & { sectors: [string, number][]; industries: [string, number][] };
export type SectorFig = LevelFig & { mac: string; industries: [string, number][] };
export type IndustryFig = LevelFig & { mac: string; sct: string; reading: Reading };
function levelFig(name: string, rows: DRow[], broad: Set<string>): LevelFig {
  const th = countBy0(rows, (r) => r.th);
  const upN = rows.filter(isUp).length, anyLt = rows.some((r) => r.lt != null);
  const spec = th.find(([t]) => !broad.has(t)) ?? null;
  return { name, n: rows.length, m3: med(rows.map((r) => r.r3m)), m1y: med(rows.map((r) => r.r1y)), upN, up: anyLt && rows.length ? Math.round((upN * 100) / rows.length) : null,
    themes: th, spec, rows };
}
function countBy0(rows: DRow[], k: (r: DRow) => string | null | undefined): [string, number][] {
  const m = new Map<string, number>();
  for (const r of rows) { const v = k(r); if (v) m.set(v, (m.get(v) ?? 0) + 1); }
  return [...m].sort((a, b) => b[1] - a[1] || a[0].localeCompare(b[0]));
}
const groupRows = (rows: DRow[], k: (r: DRow) => string | null | undefined) => {
  const m = new Map<string, DRow[]>();
  for (const r of rows) { const v = k(r); if (!v) continue; const a = m.get(v); if (a) a.push(r); else m.set(v, [r]); }
  return m;
};
export const broadSet = (figs: Pick<ThemeFig, "name" | "broad">[]) => new Set(figs.filter((t) => t.broad).map((t) => t.name));
/** The 12 macro sectors, most companies first. */
export function macroFigures(rows: DRow[], broad: Set<string>): MacroFig[] {
  return [...groupRows(rows, (r) => r.mac)].map(([name, rs]) => ({ ...levelFig(name, rs, broad), sectors: countBy0(rs, (r) => r.sct), industries: countBy0(rs, (r) => r.ind) }))
    .sort((a, b) => b.n - a.n || a.name.localeCompare(b.name));
}
/** The 22 sectors, each with its macro sector (each sector sits in one) and its industries. */
export function sectorFigures(rows: DRow[], broad: Set<string>): SectorFig[] {
  return [...groupRows(rows, (r) => r.sct)].map(([name, rs]) => ({ ...levelFig(name, rs, broad), mac: countBy0(rs, (r) => r.mac)[0]?.[0] ?? "", industries: countBy0(rs, (r) => r.ind) }))
    .sort((a, b) => b.n - a.n || a.name.localeCompare(b.name));
}
/** The industries with a company in Discover, each with its sector, macro sector and the industry's latest Sector Rotation / Pulse reading. */
export function industryFigures(rows: DRow[], broad: Set<string>): IndustryFig[] {
  return [...groupRows(rows, (r) => r.ind)].map(([name, rs]) => {
    const w = rs.find((r) => r.cc) ?? rs.find((r) => r.pulse);
    return { ...levelFig(name, rs, broad), mac: countBy0(rs, (r) => r.mac)[0]?.[0] ?? "", sct: countBy0(rs, (r) => r.sct)[0]?.[0] ?? "",
      reading: w ? { cc: w.cc, cn: w.cn, pulse: w.pulse, pcode: w.pcode } : null };
  }).sort((a, b) => b.n - a.n || a.name.localeCompare(b.name));
}
/** "Sector · Macro sector" under an industry; one name when they are the same (04 §2). */
export function indSub(x: Pick<IndustryFig, "name" | "sct" | "mac">): string {
  return [x.sct !== x.name ? x.sct : "", x.mac !== x.sct ? x.mac : ""].filter(Boolean).join(" · ") || x.mac;
}
export type LSort = "grp" | "n" | "m3" | "m1y" | "up";
/** Sectors and industries in the chosen order. "grp" (sectors only): macro sectors by companies, sectors inside by companies. Others: high to low,
 *  ties to more companies; a missing figure last. */
export function sortLevel<T extends LevelFig & { mac?: string }>(list: T[], key: LSort, macroOrder?: string[]): T[] {
  if (key === "grp" && macroOrder) {
    const at = new Map(macroOrder.map((m, i) => [m, i]));
    return list.slice().sort((a, b) => (at.get(a.mac ?? "") ?? 99) - (at.get(b.mac ?? "") ?? 99) || b.n - a.n || a.name.localeCompare(b.name));
  }
  const v = (x: T): number | null => (key === "m3" ? x.m3 : key === "m1y" ? x.m1y : key === "up" ? x.up : x.n);
  return list.slice().sort((a, b) => {
    const x = v(a), y = v(b);
    if (x == null && y == null) return b.n - a.n;
    if (x == null) return 1;
    if (y == null) return -1;
    return y - x || b.n - a.n || a.name.localeCompare(b.name);
  });
}

/** The macro sector × theme map (01 §8.2): rows = the macro sectors (most companies first); columns = the 10 largest themes, "Other themes", the 2
 *  broad groups, All. */
export const MAP_TOP = 10;
export function sectorThemeMap(rows: DRow[], figs: ThemeFig[], macros: Pick<MacroFig, "name" | "n">[]) {
  const spec = figs.filter((t) => !t.broad).sort((a, b) => b.n - a.n || a.label.localeCompare(b.label)), top = spec.slice(0, MAP_TOP);
  const broad = figs.filter((t) => t.broad).sort((a, b) => b.n - a.n);
  const topSet = new Set(top.map((t) => t.name)), broadNames = new Set(broad.map((t) => t.name));
  const cols: { key: string; label: string; theme: string | null; kind: "top" | "other" | "broad" }[] = [
    ...top.map((t) => ({ key: t.name, label: t.label, theme: t.name, kind: "top" as const })),
    { key: "__other", label: "Other themes", theme: null, kind: "other" },
    ...broad.map((t) => ({ key: t.name, label: t.label, theme: t.name, kind: "broad" as const })),
  ];
  const out = macros.map((m) => {
    const rs = rows.filter((r) => r.mac === m.name);
    const cells = cols.map((c) => c.kind === "other" ? rs.filter((r) => !topSet.has(r.th) && !broadNames.has(r.th)).length : rs.filter((r) => r.th === c.key).length);
    return { mac: m.name, all: rs.length, cells };
  });
  return { cols, rows: out };
}

// ------------------------------------------------------------------------------------------------ What changed (01 §7)
export type EventFig = { k: string; label: string; n: number; m3: number | null; latest: Filing[]; names: string[]; full: string[] };
export function eventFigures(board: Pick<Board, "efil">, rows: DRow[]): EventFig[] {
  return EVENTS.map((e) => {
    const rs = rows.filter((r) => (r.ev[e.k] || 0) > 0), latest = (board.efil?.[e.k] ?? []).slice(0, 3);
    const full = [...new Set((board.efil?.[e.k] ?? []).map((f) => f.n))].slice(0, 3);
    return { k: e.k, label: e.t, n: rs.length, m3: med(rs.map((r) => r.r3m)), latest, names: full.map(coName), full };
  });
}

// ------------------------------------------------------------------------------------------------ Your names (01 §3; 04 §1.2)
export type MineBox = { theme: string; label: string; names: { s: string; n: string; f: string }[] };
/** For one list (portfolio or watchlist): how many are placed, in how many themes, the boxes (most names first, then A–Z) and the names not placed. */
export function yourNames(list: string[], by: Map<string, Pick<DRow, "s" | "n" | "th">>, labelOf: (t: string) => string, nameOf: (s: string) => string) {
  const uniq = [...new Set(list)];
  const placed = uniq.filter((s) => by.has(s)), notPlaced = uniq.filter((s) => !by.has(s));
  const m = new Map<string, { s: string; n: string; f: string }[]>();
  for (const s of placed) { const r = by.get(s)!; const a = m.get(r.th) ?? []; a.push({ s, n: coName(r.n), f: r.n }); m.set(r.th, a); }
  const boxes: MineBox[] = [...m].map(([theme, names]) => ({ theme, label: labelOf(theme), names })).sort((a, b) => b.names.length - a.names.length || a.label.localeCompare(b.label));
  return { total: uniq.length, placed: placed.length, themes: boxes.length, boxes, notPlaced: notPlaced.map((s) => coName(nameOf(s))) };
}

// ------------------------------------------------------------------------------------------------ jump search (01 §1, d21)
export type JumpHit = { kind: "theme"; name: string; label: string; n: number } | { kind: "co"; s: string; n: string; full: string; theme: string };
/** Up to 3 themes and 5 companies whose name (or symbol) holds the words; a name or symbol that starts with them first. */
export function jump(q: string, figs: Pick<ThemeFig, "name" | "label" | "n">[], rows: Pick<DRow, "s" | "n" | "th">[], labelOf: (t: string) => string): { themes: JumpHit[]; cos: JumpHit[] } {
  const s = q.trim().toLowerCase();
  if (!s) return { themes: [], cos: [] };
  const starts = (x: string) => x.toLowerCase().startsWith(s) || x.toLowerCase().split(/[\s&,]+/).some((w) => w.startsWith(s));
  const themes = figs.filter((t) => t.label.toLowerCase().includes(s)).sort((a, b) => Number(starts(b.label)) - Number(starts(a.label)) || b.n - a.n).slice(0, 3)
    .map((t): JumpHit => ({ kind: "theme", name: t.name, label: t.label, n: t.n }));
  const cos = rows.filter((r) => r.n.toLowerCase().includes(s) || r.s.toLowerCase().includes(s))
    .sort((a, b) => Number(starts(b.n) || b.s.toLowerCase().startsWith(s)) - Number(starts(a.n) || a.s.toLowerCase().startsWith(s)) || a.n.localeCompare(b.n)).slice(0, 5)
    .map((r): JumpHit => ({ kind: "co", s: r.s, n: coName(r.n), full: r.n, theme: labelOf(r.th) }));
  return { themes, cos };
}

// ------------------------------------------------------------------------------------------------ links into All companies (task #715 shell)
export const COMPANIES = "/discover/companies";
/** All companies with filters in its address: ?q=<SYMBOL>&open=<SYMBOL> for one company, ?theme=, ?sector=, ?macro=, ?industry=, ?event= (the names AllCompanies715 reads) for a list. */
export function companiesLink(p: { open?: string; theme?: string | null; sector?: string; mac?: string; ind?: string; ev?: string }): string {
  const sp = new URLSearchParams();
  if (p.open) { sp.set("q", p.open); sp.set("open", p.open); }
  if (p.theme) sp.set("theme", p.theme);
  if (p.mac) sp.set("macro", p.mac);
  if (p.sector) sp.set("sector", p.sector);
  if (p.ind) sp.set("industry", p.ind);
  if (p.ev) sp.set("event", p.ev);
  const s = sp.toString();
  return COMPANIES + (s ? "?" + s : "");
}

// ------------------------------------------------------------------------------------------------ map colours with the contrast rule (03 §5)
export type RGB = [number, number, number];
const lum = (c: RGB) => {
  const f = (v: number) => { v /= 255; return v <= 0.03928 ? v / 12.92 : Math.pow((v + 0.055) / 1.055, 2.4); };
  return 0.2126 * f(c[0]) + 0.7152 * f(c[1]) + 0.0722 * f(c[2]);
};
/** Contrast of white and of the dark text (#1C1A15, luminance 0.011) on a colour. */
export const contrastWhite = (c: RGB) => 1.05 / (lum(c) + 0.05);
export const contrastDark = (c: RGB) => (lum(c) + 0.05) / 0.061;
/** Darkened in 7% steps until white or the dark text reaches 4.5:1. */
export function fitColour(c: RGB): RGB {
  let k = 0, x = c;
  while (k < 8 && contrastWhite(x) < 4.5 && contrastDark(x) < 4.5) { x = x.map((v) => Math.round(v * 0.93)) as RGB; k++; }
  return x;
}
/** true when white text reads better than the dark text on this colour. */
export const whiteInk = (c: RGB) => contrastWhite(c) >= contrastDark(c);
export const hex = (c: RGB) => "#" + c.map((v) => Math.max(0, Math.min(255, v)).toString(16).padStart(2, "0")).join("");
/** A theme tile by the period's median (scale ±30%); null = no figure (null colour: the CSS draws the "no figure" tile). */
export function heat(v: number | null | undefined): { bg: string; white: boolean } | null {
  if (v == null || !Number.isFinite(v)) return null;
  const a = Math.min(1, Math.abs(v) / 30);
  const c: RGB = v >= 0 ? [232 - 200 * a, 242 - 135 * a, 234 - 170 * a].map(Math.round) as RGB : [248 - 80 * a, 228 - 180 * a, 222 - 180 * a].map(Math.round) as RGB;
  const d = fitColour(c);
  return { bg: hex(d), white: whiteInk(d) };
}
/** A sector × theme map cell: from the card colour towards FinLit green by k = 0.06 + 0.74a (a = count / 150, or row % / 60). In the dark theme it
 *  starts from the dark card instead, so a pale cell never glares. */
export function mapCell(a: number, dark = false): { bg: string; white: boolean } {
  const base: RGB = dark ? [28, 31, 27] : [253, 251, 246], to: RGB = [31, 107, 73], k = 0.06 + Math.min(1, Math.max(0, a)) * 0.74;
  const c = fitColour(base.map((b, i) => Math.round(b + (to[i] - b) * k)) as RGB);
  return { bg: hex(c), white: whiteInk(c) };
}

/** Squarified treemap (01 §6.3): the boxes of `items` (value v) inside w × h. */
export function squarify<T>(items: { it: T; v: number }[], x: number, y: number, w: number, h: number): { it: T; x: number; y: number; w: number; h: number }[] {
  const out: { it: T; x: number; y: number; w: number; h: number }[] = [];
  const total = items.reduce((a, b) => a + b.v, 0);
  if (!total) return out;
  const scale = (w * h) / total;
  let rest = items.map((it) => ({ it: it.it, a: it.v * scale }));
  let rx = x, ry = y, rw = w, rh = h;
  const worst = (row: { a: number }[], side: number) => {
    const s = row.reduce((a, b) => a + b.a, 0); let mx = 0;
    for (const r of row) { const q = Math.max((side * side * r.a) / (s * s), (s * s) / (side * side * r.a)); if (q > mx) mx = q; }
    return mx;
  };
  while (rest.length) {
    const side = Math.min(rw, rh); const row = [rest[0]]; let i = 1;
    while (i < rest.length && worst([...row, rest[i]], side) <= worst(row, side)) { row.push(rest[i]); i++; }
    const s = row.reduce((a, b) => a + b.a, 0);
    if (rw >= rh) { const cw = s / rh; let cy = ry; for (const r of row) { const ch = r.a / cw; out.push({ it: r.it, x: rx, y: cy, w: cw, h: ch }); cy += ch; } rx += cw; rw -= cw; }
    else { const ch = s / rw; let cx = rx; for (const r of row) { const cw = r.a / ch; out.push({ it: r.it, x: cx, y: ry, w: cw, h: ch }); cx += cw; } ry += ch; rh -= ch; }
    rest = rest.slice(i);
  }
  return out;
}

/** Cards in rows of `per` (the theme panel and the other panels open under the clicked card's row). */
export function chunk<T>(a: T[], per: number): T[][] {
  const out: T[][] = [];
  for (let i = 0; i < a.length; i += Math.max(1, per)) out.push(a.slice(i, i + Math.max(1, per)));
  return out;
}
