// Task #715 part B (Discover pack of 13 Dec 2026, 01 §9 and 04 §3, §5, §6): All companies as pure rules, tested in companies.test.ts.
//   joinRows     the board's rows with FinLit's readings beside them (universe, Sector Rotation, Sector Pulse, peer labels); a missing reading stays null
//   filterRows   every filter with AND, then the ready-made views; the counts in the drop-downs come from the same rule, so they add up
//   sortRows     Company A–Z by the name shown (live bug D13 sorted by symbol); trends by rank; a missing value always last, in either direction
//   colWidths    each visible column's share of the visible weights (Free hides the 3 Gold columns)
//   clearGold    Gold → Free takes off every Gold-only filter, view and sort, so a Free member never has a hidden filter on
//   readAddress  ?q= ?open= ?theme= ?sector= (and ?macro= ?industry= ?size= ?mine=) from the address
import { sizeOfRow, type CompanySize } from "../../../lib/companySize";
import { shown, slug } from "./format";

export type Corner = "ahead_gaining" | "ahead_slowing" | "behind_gaining" | "behind_slipping";
export type Lead = "leader" | "in_line" | "laggard";
export const STAGES = ["Operating", "Under execution", "Planned", "MoU / pilot", "Not stated"] as const;
export const TRENDS = ["Strong uptrend", "Uptrend", "Sideways", "Downtrend", "Strong downtrend"] as const;
export const BANDS = ["Strong", "Healthy", "Average", "Weak", "Poor"] as const;
export const TREND_RANK: Record<string, number> = { "Strong uptrend": 5, Uptrend: 4, Sideways: 3, Downtrend: 2, "Strong downtrend": 1, "Not rated": 0 };
/** The 8 filing types of the board, their names and their chip words ("2 orders"). */
export const EVENTS: { k: string; l: string; one: string; many: string }[] = [
  { k: "order", l: "Order wins", one: "order", many: "orders" },
  { k: "capacity", l: "Capacity and commissioning", one: "capacity", many: "capacity" },
  { k: "partnership", l: "Partnerships and MoUs", one: "partnership", many: "partnerships" },
  { k: "mna", l: "Acquisitions and mergers", one: "M&A", many: "M&A" },
  { k: "fundraise", l: "Fund raising", one: "fund raise", many: "fund raises" },
  { k: "rating", l: "Credit ratings", one: "rating", many: "ratings" },
  { k: "management", l: "Management changes", one: "management", many: "management" },
  { k: "legal", l: "Legal and regulatory", one: "legal", many: "legal" },
];
export const CORNERS: { k: Corner; a: string; l: string }[] = [
  { k: "ahead_gaining", a: "↗", l: "Ahead and gaining" }, { k: "ahead_slowing", a: "→", l: "Ahead but slowing" },
  { k: "behind_gaining", a: "↑", l: "Behind but gaining" }, { k: "behind_slipping", a: "↘", l: "Behind and slowing" },
];
export const SIZES: { k: CompanySize; l: string; r: string }[] = [
  { k: "large", l: "Large", r: "above ₹75,000 Cr" }, { k: "mid", l: "Mid", r: "₹25,000–75,000 Cr" },
  { k: "small", l: "Small", r: "₹10,000–25,000 Cr" }, { k: "micro", l: "Micro", r: "below ₹10,000 Cr" },
];
export const SIZE_WORD: Record<CompanySize, string> = { large: "Large", mid: "Mid", small: "Small", micro: "Micro" };

// ------------------------------------------------------------------------------------------------ the data
export type BoardRow = {
  s: string; n: string; th: string; sec?: string[]; st: string; tone: number | null; fc: number; ev: Record<string, number>;
  mac: string | null; sc?: string | null; ind: string | null; dd: string | null; pg: number | null; grp?: string | null; lf?: { d: string; el: string; t?: string; l?: string | null } | null;
};
export type BoardTheme = { name: string; label: string; slug?: string; short?: string; broad: boolean; n: number; also?: number; verify: string[] };
export type Board = { updated: string | null; companies: number; rows: BoardRow[]; themes: BoardTheme[]; days?: number };
export type UniRow = { symbol: string; market_cap?: number | null; size?: string | null; return_1m?: number | null; return_1y?: number | null; pe?: number | null; roce?: number | null;
  prism_final?: number | null; prism_label?: string | null; prism_st?: string | null; prism_lt?: string | null; cls_industry?: string | null } & Record<string, unknown>;
export type RotRow = { slug: string; corner?: string | null };
export type PulseRow = { slug: string; state?: string | null; state_code?: string | null };
export type LeadRow = { available?: boolean; label?: string | null; rank?: number | null; ranked?: number | null; text?: string | null };

/** One company as All companies draws it. null = not available to this plan, not rated, or no figure. */
export type CRow = {
  s: string; n: string; full: string; th: string; thl: string; thSlug: string; also: string[]; st: string; tone: number | null;
  ev: Record<string, number>; nev: number; fc: number; mac: string | null; sc: string | null; ind: string | null; dd: string | null; pg: number | null;
  lf: { d: string; el: string; l: string | null } | null; verify: string[];
  pr: number | null; pl: string | null; strd: string | null; ltrd: string | null; r1m: number | null; r3m: number | null; r1y: number | null; hi: number | null;
  mc: number | null; sz: CompanySize | null; pe: number | null; roce: number | null;
  cc: Corner | null; pulse: string | null; lead: Lead | null; rank: number | null; ranked: number | null; leadText: string | null;
};

const num = (u: UniRow | undefined, k: string): number | null => { const v = u ? u[k] : null; return typeof v === "number" && Number.isFinite(v) ? v : null; };
/** A trend label in the five words, whatever its case; anything else is not rated (null). */
export function trendOf(v: string | null | undefined): string | null {
  if (!v) return null;
  const t = TRENDS.find((x) => x.toLowerCase() === String(v).trim().toLowerCase().replace(/_/g, " "));
  return t ?? null;
}
export function bandOf(v: string | null | undefined): string | null {
  if (!v) return null;
  return BANDS.find((x) => x.toLowerCase() === String(v).trim().toLowerCase()) ?? null;
}
const themeSlug = (t: string) => slug(t);

export function joinRows(board: Board, uni?: UniRow[] | null, rot?: RotRow[] | null, pulse?: PulseRow[] | null, lead?: Record<string, LeadRow> | null,
  pulseWord: (state: string | null | undefined, code?: string | null) => string | null = (s) => s ?? null): CRow[] {
  const U = new Map((uni ?? []).map((u) => [u.symbol, u]));
  const R = new Map((rot ?? []).map((r) => [r.slug, r]));
  const P = new Map((pulse ?? []).map((p) => [p.slug, p]));
  const T = new Map(board.themes.map((t) => [t.name, t]));
  const label = (t: string) => T.get(t)?.label ?? t;
  return board.rows.map((r) => {
    const u = U.get(r.s), ro = r.grp ? R.get(r.grp) : undefined, pu = r.grp ? P.get(r.grp) : undefined, l = lead?.[r.s];
    const nev = EVENTS.reduce((a, e) => a + (r.ev?.[e.k] || 0), 0);
    const cc = ro?.corner && CORNERS.some((c) => c.k === ro.corner) ? (ro.corner as Corner) : null;
    const lab = l?.available && l.label && ["leader", "in_line", "laggard"].includes(l.label) ? (l.label as Lead) : null;
    return {
      s: r.s, n: shown(r.n), full: r.n, th: r.th, thl: label(r.th), thSlug: T.get(r.th)?.slug ?? themeSlug(r.th), also: (r.sec ?? []).filter((x) => x !== r.th).map(label),
      st: r.st || "Not stated", tone: r.tone ?? null, ev: r.ev ?? {}, nev, fc: r.fc ?? 0, mac: r.mac ?? null, sc: r.sc ?? null, ind: r.ind ?? null, dd: r.dd ?? null, pg: r.pg ?? null,
      lf: r.lf ? { d: r.lf.d, el: r.lf.el, l: r.lf.l ?? null } : null, verify: T.get(r.th)?.verify ?? [],
      pr: u?.prism_final != null && Number.isFinite(u.prism_final) ? Math.round(u.prism_final) : null, pl: bandOf(u?.prism_label), strd: trendOf(u?.prism_st), ltrd: trendOf(u?.prism_lt),
      r1m: num(u, "return_1m"), r3m: num(u, "ret_3m"), r1y: num(u, "return_1y"), hi: num(u, "pct_from_high"), mc: num(u, "market_cap"), sz: sizeOfRow(u ?? null),
      pe: num(u, "pe"), roce: num(u, "roce"), cc, pulse: pu ? pulseWord(pu.state, pu.state_code) : null,
      lead: lab, rank: lab ? l?.rank ?? null : null, ranked: lab ? l?.ranked ?? null : null, leadText: !lab ? l?.text ?? null : null,
    };
  });
}

// ------------------------------------------------------------------------------------------------ filters and views (04 §6)
export type ViewKey = "order" | "up" | "lead" | "high" | "ahead" | "prism";
export const VIEWS: { k: ViewKey; l: string; gold: boolean }[] = [
  { k: "order", l: "New order or capacity filing", gold: false }, { k: "up", l: "Long-term uptrend", gold: true },
  { k: "lead", l: "Leader in its peer group", gold: false }, { k: "high", l: "Within 10% of its 52-week high", gold: false },
  { k: "ahead", l: "Industry ahead and gaining", gold: false }, { k: "prism", l: "Prism strong or healthy", gold: true },
];
export const GOLD_VIEWS: ViewKey[] = ["up", "prism"];
export const isUp = (r: Pick<CRow, "ltrd">) => r.ltrd === "Uptrend" || r.ltrd === "Strong uptrend";
export const VIEW_TEST: Record<ViewKey, (r: CRow) => boolean> = {
  order: (r) => (r.ev.order || 0) + (r.ev.capacity || 0) > 0,
  up: isUp,
  lead: (r) => r.lead === "leader",
  high: (r) => r.hi != null && Math.abs(r.hi) <= 10,
  ahead: (r) => r.cc === "ahead_gaining",
  prism: (r) => r.pl === "Strong" || r.pl === "Healthy",
};
export type SortKey = "co" | "cls" | "th" | "ev" | "pr" | "st" | "lt" | "r3m" | "r1y" | "hi" | "mc";
export type FState = {
  q: string; th: string; stage: string; mac: string; sct: string; ind: string; size: string; ev: string; lt: string; pr: string; cc: string; mine: boolean;
  views: ViewKey[]; sort: SortKey; dir: 1 | -1; page: number; per: 25 | 50 | 100;
};
export const fresh = (): FState => ({ q: "", th: "", stage: "", mac: "", sct: "", ind: "", size: "", ev: "", lt: "", pr: "", cc: "", mine: false, views: [], sort: "co", dir: 1, page: 0, per: 25 });
export type Ctx = { gold: boolean; mine: Set<string> | null };

/** Every filter but the views, all with AND. `skip` leaves one out (the drop-down whose counts are being worked out). */
export function passBase(r: CRow, f: FState, c: Ctx, skip?: keyof FState): boolean {
  const on = (k: keyof FState) => k !== skip && !!f[k];
  if (on("q")) { const q = f.q.trim().toLowerCase(); if (q && !(r.n.toLowerCase().includes(q) || r.full.toLowerCase().includes(q) || r.s.toLowerCase().includes(q))) return false; }
  if (on("th") && r.th !== f.th) return false;
  if (on("stage") && r.st !== f.stage) return false;
  if (on("mac") && r.mac !== f.mac) return false;
  if (on("sct") && r.sc !== f.sct) return false;
  if (on("ind") && r.ind !== f.ind) return false;
  if (on("size") && r.sz !== f.size) return false;
  if (on("ev") && !((r.ev[f.ev] || 0) > 0)) return false;
  if (c.gold && on("lt") && r.ltrd !== f.lt) return false;
  if (c.gold && on("pr") && r.pl !== f.pr) return false;
  if (on("cc") && r.cc !== f.cc) return false;
  if (on("mine") && !(c.mine?.has(r.s))) return false;
  return true;
}
export const passViews = (r: CRow, views: ViewKey[], c: Ctx) => views.every((v) => (VIEWS.find((x) => x.k === v)!.gold && !c.gold) || VIEW_TEST[v](r));
export const filterRows = (rows: CRow[], f: FState, c: Ctx) => rows.filter((r) => passBase(r, f, c) && passViews(r, f.views, c));

/** Each view's number: how many companies the list would have with that view on, given every other filter and view (Gold views: null for Free). */
export function viewCounts(rows: CRow[], f: FState, c: Ctx): Record<ViewKey, number | null> {
  const out = {} as Record<ViewKey, number | null>;
  for (const v of VIEWS) {
    if (v.gold && !c.gold) { out[v.k] = null; continue; }
    const others = f.views.filter((x) => x !== v.k).concat(v.k);
    out[v.k] = rows.filter((r) => passBase(r, f, c) && passViews(r, others, c)).length;
  }
  return out;
}
/** Counts for one drop-down (size, industry, Rotation box, …): the list with every other filter and view, by that field's value. */
export function facet(rows: CRow[], f: FState, c: Ctx, key: keyof FState, val: (r: CRow) => string | null): Map<string, number> {
  const m = new Map<string, number>();
  for (const r of rows) {
    if (!passBase(r, f, c, key) || !passViews(r, f.views, c)) continue;
    const v = val(r);
    if (v != null) m.set(v, (m.get(v) ?? 0) + 1);
  }
  return m;
}
/** The "More filters" badge: Filings, Long-term trend, Prism, Rotation box and Only my names. */
export const moreCount = (f: FState, gold: boolean) => [f.ev, gold ? f.lt : "", gold ? f.pr : "", f.cc].filter(Boolean).length + (f.mine ? 1 : 0);
/** Anything set at all (Reset is grey when nothing is). */
export const anySet = (f: FState) => !!(f.q || f.th || f.stage || f.mac || f.sct || f.ind || f.size || f.ev || f.lt || f.pr || f.cc || f.mine || f.views.length);
/** Reset: search, every filter, every view, More filters and the sector chip; the sort and rows per page stay. */
export const reset = (f: FState): FState => ({ ...fresh(), sort: f.sort, dir: f.dir, per: f.per });

// ------------------------------------------------------------------------------------------------ sorting (04 §5)
export const SORTS: { k: SortKey; l: string; dir: 1 | -1; gold: boolean }[] = [
  { k: "pr", l: "Prism Fundamental", dir: -1, gold: true }, { k: "ev", l: "Most filings, 90 days", dir: -1, gold: false },
  { k: "st", l: "Short-term trend", dir: -1, gold: true }, { k: "lt", l: "Long-term trend", dir: -1, gold: true },
  { k: "r3m", l: "3-month move", dir: -1, gold: false }, { k: "r1y", l: "1-year move", dir: -1, gold: false },
  { k: "hi", l: "Nearest its 52-week high", dir: 1, gold: false }, { k: "mc", l: "Largest company", dir: -1, gold: false },
  { k: "co", l: "Company A–Z", dir: 1, gold: false },
];
export const GOLD_SORTS: SortKey[] = ["pr", "st", "lt"];
/** A heading's first click: numbers high → low; Below 52-wk high low → high; Company, Sector · industry and Theme A–Z. */
export const firstDir = (k: SortKey): 1 | -1 => (k === "co" || k === "cls" || k === "th" || k === "hi" ? 1 : -1);
/** The Sort drop-down's options for this plan, plus the reverse of the current sort when a heading chose it, so the two always agree. */
export function sortOptions(gold: boolean, sort: SortKey, dir: 1 | -1): { v: string; l: string }[] {
  const o = SORTS.filter((s) => gold || !s.gold).map((s) => ({ v: `${s.k}:${s.dir}`, l: s.l }));
  const cur = `${sort}:${dir}`;
  if (!o.some((x) => x.v === cur)) o.push({ v: cur, l: sortLabel(sort, dir) });
  return o;
}
const NAME: Record<SortKey, string> = { co: "Company", cls: "Sector · industry", th: "Theme", ev: "Filings, 90 days", pr: "Prism Fundamental", st: "Short-term trend",
  lt: "Long-term trend", r3m: "3-month move", r1y: "1-year move", hi: "Below 52-week high", mc: "Market cap" };
export function sortLabel(k: SortKey, dir: 1 | -1): string {
  const s = SORTS.find((x) => x.k === k && x.dir === dir);
  if (s) return s.l;
  if (k === "co" || k === "cls" || k === "th") return `${NAME[k]} ${dir === 1 ? "A–Z" : "Z–A"}`;
  return `${NAME[k]}, ${dir === 1 ? "lowest first" : "highest first"}`;
}
export function sortValue(k: SortKey, r: CRow): number | string | null {
  switch (k) {
    case "co": return r.n.toLowerCase();
    case "cls": return r.sc || r.ind ? `${r.sc ?? ""} ${r.ind ?? ""}`.trim().toLowerCase() : null;
    case "th": return r.thl.toLowerCase();
    case "ev": return r.nev;
    case "pr": return r.pr;
    case "st": return r.strd ? TREND_RANK[r.strd] : null;     // Not rated is a missing value: last either way
    case "lt": return r.ltrd ? TREND_RANK[r.ltrd] : null;
    case "r3m": return r.r3m;
    case "r1y": return r.r1y;
    case "hi": return r.hi == null ? null : Math.abs(r.hi);
    case "mc": return r.mc;
  }
}
const coll = new Intl.Collator("en-IN", { sensitivity: "base", numeric: true });
export function sortRows(rows: CRow[], k: SortKey, dir: 1 | -1): CRow[] {
  return rows.slice().sort((a, b) => {
    const x = sortValue(k, a), y = sortValue(k, b);
    if (x == null && y == null) return coll.compare(a.n, b.n);
    if (x == null) return 1;
    if (y == null) return -1;
    const c = typeof x === "string" && typeof y === "string" ? coll.compare(x, y) : x < y ? -1 : x > y ? 1 : 0;
    return c * dir || coll.compare(a.n, b.n);
  });
}

// ------------------------------------------------------------------------------------------------ columns (04 §3)
export type ColKey = "cls" | "th" | "ev" | "pr" | "st" | "lt" | "r3m" | "r1y" | "hi" | "mc" | "cn";
export type Group = "pl" | "fi" | "rd" | "px" | "in";
export const GROUPS: Record<Group, string> = { pl: "Where it is placed", fi: "Filings", rd: "FinLit’s reading", px: "Price and size", in: "Its industry" };
export const COLS: { k: ColKey; l: string; w: number; g: Group; tip: "sector" | "place" | "filings" | "prism" | "st" | "lt" | "r3m" | "r1y" | "high" | "mc" | "rotc"; sort: SortKey | null }[] = [
  { k: "cls", l: "Sector · industry", w: 11, g: "pl", tip: "sector", sort: "cls" },
  { k: "th", l: "Theme · stage", w: 13, g: "pl", tip: "place", sort: "th" },
  { k: "ev", l: "Last 90 days", w: 10, g: "fi", tip: "filings", sort: "ev" },
  { k: "pr", l: "Prism", w: 6, g: "rd", tip: "prism", sort: "pr" },
  { k: "st", l: "Short term", w: 8.5, g: "rd", tip: "st", sort: "st" },
  { k: "lt", l: "Long term", w: 8.5, g: "rd", tip: "lt", sort: "lt" },
  { k: "r3m", l: "3 months", w: 6, g: "px", tip: "r3m", sort: "r3m" },
  { k: "r1y", l: "1 year", w: 6, g: "px", tip: "r1y", sort: "r1y" },
  { k: "hi", l: "Below 52-wk high", w: 8, g: "px", tip: "high", sort: "hi" },
  { k: "mc", l: "Market cap", w: 8, g: "px", tip: "mc", sort: "mc" },
  { k: "cn", l: "Rotation · Pulse", w: 9, g: "in", tip: "rotc", sort: null },
];
export const COMPANY_W = 15;
export const GOLD_COLS: ColKey[] = ["pr", "st", "lt"];
export const ALL_COLS = COLS.map((c) => c.k);
/** The columns shown first: every one, but Rotation · Pulse only when there is a reading (01 §9.3). */
export const defaultCols = (reading: boolean): Set<ColKey> => new Set(ALL_COLS.filter((k) => k !== "cn" || reading));
export const visibleCols = (chosen: Set<string>, gold: boolean): ColKey[] => ALL_COLS.filter((k) => chosen.has(k) && (gold || !GOLD_COLS.includes(k)));
/** Each visible column's width in % (Company included): its weight over the sum of the visible weights. */
/** Narrowest a column may get, in px, so its figure stays on one line ("+180.6%", "Average", "₹1,55,954 Cr" over two). */
export const MIN_PX: Partial<Record<"co" | ColKey, number>> = { co: 120, cls: 100, th: 100, pr: 58, st: 78, lt: 78, r3m: 60, r1y: 60, hi: 66, mc: 72 };
/** Each visible column's share of the visible weights, in %. Given the table's width (px), a column that would fall below its MIN_PX is
 *  raised to it and the others give the room back in proportion, so a narrow screen (1024 px, all eleven columns) still fits. */
export function colWidths(vis: ColKey[], tableW = 0): Record<"co" | ColKey, number> {
  const tot = COMPANY_W + vis.reduce((a, k) => a + COLS.find((c) => c.k === k)!.w, 0);
  const out = { co: (COMPANY_W * 100) / tot } as Record<"co" | ColKey, number>;
  for (const k of vis) out[k] = (COLS.find((c) => c.k === k)!.w * 100) / tot;
  if (tableW <= 0) return out;
  const keys = ["co", ...vis] as ("co" | ColKey)[];
  const floor = (k: "co" | ColKey) => ((MIN_PX[k] ?? 0) * 100) / tableW;
  const need = keys.filter((k) => out[k] < floor(k));
  if (!need.length) return out;
  const raised = need.reduce((a, k) => a + floor(k) - out[k], 0);
  const rest = keys.filter((k) => !need.includes(k)), restTot = rest.reduce((a, k) => a + out[k], 0);
  if (restTot - raised <= 0) return out;
  for (const k of need) out[k] = floor(k);
  for (const k of rest) out[k] -= (raised * out[k]) / restTot;
  return out;
}
/** The group headings over the visible columns: each spans its columns (a group whose columns are all hidden is left out). */
export function groupSpans(vis: ColKey[]): { g: Group; span: number; w: number }[] {
  const w = colWidths(vis), out: { g: Group; span: number; w: number }[] = [];
  for (const k of vis) {
    const g = COLS.find((c) => c.k === k)!.g, last = out[out.length - 1];
    if (last && last.g === g) { last.span++; last.w += w[k]; } else out.push({ g, span: 1, w: w[k] });
  }
  return out;
}

// ------------------------------------------------------------------------------------------------ Gold → Free (04 §6)
export function clearGold(f: FState): FState {
  const goldSort = GOLD_SORTS.includes(f.sort);
  return { ...f, lt: "", pr: "", views: f.views.filter((v) => !GOLD_VIEWS.includes(v)), sort: goldSort ? "co" : f.sort, dir: goldSort ? 1 : f.dir, page: 0 };
}

// ------------------------------------------------------------------------------------------------ the address
export type Names = { themes: BoardTheme[]; macros: string[]; sectors: string[]; industries: string[] };
const pick = (list: string[], v: string | null) => {
  if (!v) return "";
  const s = v.trim(), l = s.toLowerCase();
  return list.find((x) => x === s) ?? list.find((x) => x.toLowerCase() === l) ?? list.find((x) => slug(x) === slug(s)) ?? "";
};
/** The filters an address carries: ?q= (search), ?open= (that row opens), ?theme= (name, label or slug), ?sector= (the "Sector: X ×" chip),
 *  and ?macro=, ?industry=, ?size=, ?stage=, ?event=, ?mine= for links from the rest of the page. */
export function readAddress(search: string, n: Names): { f: FState; open: string } {
  const sp = new URLSearchParams(search), f = fresh();
  f.q = sp.get("q") ?? "";
  const th = sp.get("theme");
  if (th) { const t = n.themes.find((x) => x.name === th || x.label === th || x.slug === th || slug(x.name) === slug(th) || slug(x.label) === slug(th)); f.th = t?.name ?? ""; }
  f.sct = pick(n.sectors, sp.get("sector"));
  f.mac = pick(n.macros, sp.get("macro"));
  f.ind = pick(n.industries, sp.get("industry"));
  const size = (sp.get("size") ?? "").toLowerCase();
  if (SIZES.some((s) => s.k === size)) f.size = size;
  const st = sp.get("stage");
  if (st) f.stage = STAGES.find((x) => x.toLowerCase() === st.toLowerCase()) ?? "";
  const ev = sp.get("event");
  if (ev && EVENTS.some((e) => e.k === ev)) f.ev = ev;
  f.mine = sp.get("mine") === "1";
  return { f, open: (sp.get("open") ?? "").trim().toUpperCase() };
}
