// Task #555 (advanced-screener v6, A8): the reader's own columns in a ready-made list's table. Single columns instead of the old bundles ("Returns and
// 52-week high, +4 columns", "Sector reading, +5 columns"): each sector reading, Market cap and each return alone, plus three new ones (Prism change,
// Sector, Also on), and what the table itself shows (Rank score, the trend readings, the 4 pillars, the 2 trends). One choice for the page: a column
// switched on shows in every list that has a Columns menu, and it is kept for the next visit. The page keeps its other column choices in localStorage
// (the main table's Columns menu does too), so this one is kept there as well.
import { useSyncExternalStore } from "react";

/** A column the reader adds. `spark` is the 3-month chart; the others are table columns. */
export type OptCol = "spark" | "mcap" | "r3" | "r6" | "r12" | "hi" | "pchg" | "sec" | "ind" | "rot" | "pls" | "peer" | "tw" | "also";
/** What the table shows of its own columns: Rank score (where the list has one), the number after each trend, the 4 pillars, the 2 trends. */
export type ShowCol = "rank" | "trnum" | "fund" | "tech";
export type ScreenCols = { on: OptCol[]; show: Record<ShowCol, boolean>; /** task #660 (09-s11): figures added from the Query builder's list (catalog keys, at most FIG_MAX) */ figs?: string[] };
/** 09-s11: how many figures a screen can add from the Query builder's list (the server takes the same number: presets/api.py FIG_MAX). */
export const FIG_MAX = 8;
const FIG_KEY = /^[a-z][a-z0-9_]{0,47}$/;

/** A8: nothing added; Rank score and the trend readings off; the 4 pillars and the 2 trends on. */
export const COLS_START: ScreenCols = { on: [], show: { rank: false, trnum: false, fund: true, tech: true } };

export type OptDef = { k: OptCol; key: string; label: string; say: string; section: "prism" | "sector" | "list" | "price" };
/** Every column of the panel, in its section's order (A8's table, word for word). `key` is the row field the column shows; the three new ones read
 *  fields the page puts on each row (fl_pchg, fl_sec, fl_also: ScreenView `withOwnFields`). */
export const OPT_COLS: OptDef[] = [
  { k: "pchg", key: "fl_pchg", label: "Prism change", say: "How the Prism Fundamental score moved in the last month", section: "prism" },
  { k: "sec", key: "fl_sec", label: "Sector", say: "The broad sector above the industry, and its macro sector", section: "sector" },
  { k: "ind", key: "sr_industry", label: "Industry", say: "Its industry on Sector Pulse, and the industry’s rank on Sector Rotation", section: "sector" },
  { k: "rot", key: "sr_rotation", label: "Rotation", say: "Ahead or behind the average industry, gaining or slowing", section: "sector" },
  { k: "pls", key: "sr_pulse", label: "Pulse", say: "The industry’s state on Sector Pulse: rising together, bouncing back…", section: "sector" },
  { k: "peer", key: "sr_peer", label: "Vs peers", say: "Leader, In line or Laggard in its industry", section: "sector" },
  { k: "tw", key: "sr_tailwinds", label: "Tailwinds", say: "How many of four facts line up for the company and its industry", section: "sector" },
  { k: "also", key: "fl_also", label: "Also on", say: "The other ready-made lists the company is on today", section: "list" },
  { k: "mcap", key: "market_cap", label: "Market cap", say: "What the whole company is worth on the stock market", section: "price" },
  { k: "r3", key: "ret_3m", label: "3-month return", say: "Price change over the last 3 months", section: "price" },
  { k: "r6", key: "ret_6m", label: "6-month return", say: "Price change over the last 6 months", section: "price" },
  { k: "r12", key: "ret_1y", label: "1-year return", say: "Price change over the last year", section: "price" },
  { k: "hi", key: "pct_from_high", label: "Down from 52-week high", say: "How far the price is below its 52-week high", section: "price" },
  { k: "spark", key: "", label: "3-month chart", say: "A small chart of the last 3 months beside each company", section: "price" },
];
const OPT_KEYS = new Set<string>(OPT_COLS.map((o) => o.k));
/** The table column a row field belongs to (market_cap → mcap ...); null for a column the reader cannot switch. */
export const optOfKey = (key: string): OptCol | null => OPT_COLS.find((o) => o.key === key && o.key !== "")?.k ?? null;
/** The five sector-reading columns: a Sectors list shows them as its own (ticked and greyed in the panel). */
export const SECTOR_KEYS = ["sr_industry", "sr_rotation", "sr_pulse", "sr_peer", "sr_tailwinds"];

/** Task #659 (C18): the columns are kept PER SCREEN ("fl.screenCols.v2": { byScreen: { <screen id>: ScreenCols }, pillars }), with "Reset to this
 *  screen's columns". C14: whether the 4 Prism pillars are open is one choice kept across screens (null: no choice yet, so each screen opens as its own
 *  default: open on the four Top rated cap lists, folded elsewhere). */
const KEY = "fl.screenCols.v2";
type Store = { byScreen: Record<string, ScreenCols>; pillars: boolean | null };
function clean(raw: Partial<ScreenCols> | null | undefined): ScreenCols {
  if (!raw || typeof raw !== "object") return COLS_START;
  const on = Array.isArray(raw.on) ? [...new Set(raw.on.filter((k): k is OptCol => typeof k === "string" && OPT_KEYS.has(k)))] : [];
  const s = (raw.show ?? {}) as Partial<Record<ShowCol, unknown>>;
  const show = Object.fromEntries((Object.keys(COLS_START.show) as ShowCol[]).map((k) => [k, typeof s[k] === "boolean" ? s[k] : COLS_START.show[k]])) as Record<ShowCol, boolean>;
  const figs = Array.isArray(raw.figs) ? [...new Set(raw.figs.filter((k): k is string => typeof k === "string" && FIG_KEY.test(k)))].slice(0, FIG_MAX) : [];
  return figs.length ? { on, show, figs } : { on, show };
}
function read(): Store {
  try {
    const raw = JSON.parse(localStorage.getItem(KEY) || "null") as Partial<Store> | null;
    if (!raw || typeof raw !== "object") return { byScreen: {}, pillars: null };
    const by = raw.byScreen && typeof raw.byScreen === "object" ? raw.byScreen : {};
    return { byScreen: Object.fromEntries(Object.entries(by).filter(([k]) => typeof k === "string" && k.length < 80).map(([k, v]) => [k, clean(v)])), pillars: typeof raw.pillars === "boolean" ? raw.pillars : null };
  } catch { return { byScreen: {}, pillars: null }; }
}
let state: Store | null = null;
const listeners = new Set<() => void>();
const current = () => (state ??= read());
const save = (next: Store) => {
  state = next;
  try { localStorage.setItem(KEY, JSON.stringify(next)); } catch { /* a private window: the choice lasts for this visit */ }
  listeners.forEach((f) => f());
};
const sub = (f: () => void) => { listeners.add(f); return () => { listeners.delete(f); }; };
const EMPTY: Store = { byScreen: {}, pillars: null };
/** One screen's columns (the page start when it has none). */
export const screenColsOf = (id: string | null): ScreenCols => (id ? current().byScreen[id] : undefined) ?? COLS_START;
export function setScreenCols(id: string, next: ScreenCols | null): void {
  const by = { ...current().byScreen };
  if (next) by[id] = next; else delete by[id];
  save({ ...current(), byScreen: by });
}
/** Test hook: forget the cached choice so the next read starts from storage. */
export const resetScreenColsCache = () => { state = null; };
/** [this screen's columns, change them, reset them to the screen's own, whether they differ from its own]. */
export function useScreenCols(id: string | null): [ScreenCols, (f: (c: ScreenCols) => ScreenCols) => void, () => void, boolean] {
  const st = useSyncExternalStore(sub, current, () => EMPTY);
  const c = (id ? st.byScreen[id] : undefined) ?? COLS_START;
  return [c, (f) => { if (id) setScreenCols(id, f(screenColsOf(id))); }, () => { if (id) setScreenCols(id, null); }, !!id && !!st.byScreen[id]];
}
/** C14: the pillars choice, kept across screens (null until the reader folds or opens them). */
export function usePillars(): [boolean | null, (open: boolean) => void] {
  const st = useSyncExternalStore(sub, current, () => EMPTY);
  return [st.pillars, (open) => save({ ...current(), pillars: open })];
}
/** The four Top rated cap lists open the pillars by default; every other list folds them (C13, C14). */
export const PILLARS_OPEN_BY_DEFAULT = new Set(["highest-rated-large", "highest-rated-mid", "highest-rated-small", "highest-rated-micro"]);
export const pillarsOpen = (choice: boolean | null, screen: string | null): boolean => choice ?? (!!screen && PILLARS_OPEN_BY_DEFAULT.has(screen));
export const toggleOpt = (c: ScreenCols, k: OptCol, on: boolean): ScreenCols => ({ ...c, on: on ? [...new Set([...c.on, k])] : c.on.filter((x) => x !== k) });
/** 09-s11: add or remove one figure (the newest last; no more than FIG_MAX). */
export const toggleFig = (c: ScreenCols, key: string, on: boolean): ScreenCols => {
  const now = c.figs ?? [], figs = on ? (now.includes(key) || now.length >= FIG_MAX ? now : [...now, key]) : now.filter((x) => x !== key);
  const { figs: _drop, ...rest } = c; void _drop;
  return figs.length ? { ...rest, figs } : rest;
};
export const toggleShow = (c: ScreenCols, k: ShowCol, on: boolean): ScreenCols => ({ ...c, show: { ...c.show, [k]: on } });
