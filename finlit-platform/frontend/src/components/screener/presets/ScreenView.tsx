// The screen view: one prebuilt screen on the Advanced stock screener. Values come from the response only: a missing one is a dash with its reason,
// never zero, and nothing is ranked or recommended here.
// Task #243 (screeners update pack v4, 18 Nov 2026), section P: one order of parts (P1): the header (P2, a shining crown on a featured group's screens), the date
// bar (P3), the toolbar and the filters that are on (P4), the notes line, the table with three heading rows (P5), the selection bar (P6, only with a selection),
// the pager (P7), Left the list (P8, a drop-down) and the disclaimer; Expand table opens the whole list over the window (P10).
// Task #555 (advanced-screener v6): the table has two heading rows (groups without dates, each with an (i); the column names), "Prism Fundamental" built
// from its 4 pillars, a line where each group starts, trends as labels only (TrendChip), no "in brief" strip (Include provisional joins the toolbar) and a
// Columns panel of single columns (ColumnsPanel, lib/screenCols) with three new ones: Prism change, Sector and Also on.
import { PlanLock } from "../../PlanLock";
import { capBucket } from "../../../lib/capBuckets";
import { titleOf, subOf, codeNote, exchangeTag, isBseCode } from "../../../lib/companyLabel";
import { Fragment, cloneElement, useCallback, useEffect, useMemo, useRef, useState, type CSSProperties, type ReactElement, type ReactNode } from "react";
import { useQuery } from "@tanstack/react-query";
import { ChartPanel, type PanelDisc, type PanelRow } from "../ChartPanel";
import { ChartCards, MiniChart } from "../ChartCards";
import { ListChart } from "./ListChart";
import { NO_BAR, barCount, detailPath, liftMeta, readScreenView, saveScreenView, useAsOn, usePresetHistory, usePresetLeft, useScreenPrices, type BarFilter, type DiscLatest, type PresetChip, type LeftMode, type ScreenAbout, type ScreenSeries, type ScreenViewMode } from "../../../lib/presets";
import { Link, useLocation, useNavigate } from "react-router";
import { ApiError, apiGet } from "../../../lib/api";
import { pulseSay, pulseWord } from "../../../lib/pulseWords";
import { COLOUR, OF_CODE } from "../../../lib/pulsePack";
import { CORNER_WORD } from "../../../lib/rotation";
import { Icon } from "../../../lib/icons";
import { cr, nf, MINUS } from "../../../lib/format";
import { useUI } from "../../../lib/ui";
import { gateTag, partOf } from "../../../lib/planNames";
import { useWatchlist, watch } from "../../../lib/watchlist";
import { trendWord } from "../../../lib/scoreScreen";
import { HScroll } from "../../HScroll";
import {
  DISCLAIMER, PAGE_SIZE, PLAN_OF, asPct, nextSortState, pageRange, rowsForTheme, sortPresetRows, usePresetDetail,
  type ColFormat, type PresetColumn, type PresetDetail, type PresetRow, type SortState, type Theme,
} from "../../../lib/presets";
import type { PresetRoute } from "./usePresetRoute";
import { P1Track, type TrackView } from "../../../p1/track/TrackViews";
import { watchMany } from "../../../lib/watchGate";
import "../../../styles/presets.css";
import "../../../styles/advfx.css";   // task #258: the Advanced screen header fix (.psx3-hfix) and the header-row filters
import "../../../styles/psx45.css";   // task #504 (developer file 45, S13-S15): rank in the list and chart wall, the screen's header, its table
import { formatSigned, trendTone } from "../../../lib/trendTone";
import { useScreenTable } from "./screenTable";
import { CoLogo } from "../../CoLogo";
import { PrismBadge } from "../../ScoreBadge";
import { INFO, INFO_ASON_GAINERS, INFO_BAND_DISCOVER, PsxInfo } from "./PsxInfo";
import { LoadingRows } from "./LoadingRows";
import { DateBar, ExpandLayer, FilterChips, FilterMenus, IndustryBoard, LeftDrop, SelectionBar, day } from "./ScreenParts";
import { GroupTip, PRISM_TIP } from "../GroupTip";
import { TrendChip, trendTitle } from "../TrendChip";
import { ColumnsButton, type ColItem, type ColSection } from "./ColumnsPanel";
import { FigurePicker } from "./FigurePicker";
import { OPT_COLS, SECTOR_KEYS, optOfKey, toggleFig, toggleOpt, toggleShow, useScreenCols, type OptCol, type OptDef, type ScreenCols, type ShowCol } from "../../../lib/screenCols";
import { afterDot, capFirst } from "../../../lib/dots";
import { AR_FOOTER, AR_GROUP, AR_LIST_INFO, AR_ON_FULL, PTS_KEYS, WIDTH_CLASS, arFund, arSummary, fromHighText, isAllRounder, keySpec, onText, ptsText, setupsText, shortLabel, verdictCell, wraps, type KeySpec } from "./listKey";
import { pillarsOpen, usePillars } from "../../../lib/screenCols";
import { barFromParams, pageFromParams, sortFromParams, stateParams, type HistorySession, type ScreenPart } from "../../../lib/presets";
import { useSearchParams } from "react-router";
import "../../../styles/adv659.css";
import "../../../styles/screener659p7.css";
import { HELD_WHY, HELD_WORD, heldNote, industryOf, LOW_BASE_WORDS, lowBase, lowBaseLast, oneTerm, p1, prismWord1, sectorName, shownName, signed1, unitOf, withUnit, type Unit } from "../../../lib/screener659p7";   // task #659, phase 7 (the 18 Dec pack, reference/fixes_18dec.css)
import { NewTag } from "../../NewTag";
// Task #542 (item 67): the Sector reading chips take Sector Pulse's colour map (lib/pulsePack COLOUR), the one map every page uses; the screener had its own,
// with Below trend red and Losing steam amber, the reverse of Sector Pulse's legend. The rotation box is named from its code (lib/rotation CORNER_WORD), so a
// list stored before the box was renamed still reads "Behind and slowing".
export const pulseInk = (code: unknown): CSSProperties | undefined => { const k = OF_CODE[String(code) as keyof typeof OF_CODE]; return k ? ({ "--pls": COLOUR[k] } as CSSProperties) : undefined; };

/** What Top gainers says while fewer than two closes are stored (task #64, D-2: the handover's words). */
export const GAINERS_EMPTY = "No company has joined a list since FinLit began storing lists on 11 Nov 2026. Top gainers fills in from the next close.";

const STATE_WORD: Record<Theme["state"], string> = { in_play: "In play", emerging: "Emerging", fading: "Losing steam", closest: "Closest to qualifying" };   // task #258: no old Pulse word on the page
const signed = (v: number, d = 1) => signed1(v, d);      // task #659 (fault 25): never "−0.0"
const BADGE_TONE: Record<string, string> = { "prism-confirmed": "good", provisional: "warn", "loss-making": "warn", "closest to qualifying": "info", "trend not confirmed": "warn", "not rated by prism": "plain" };
export const Badge = ({ text }: { text: string }) => <span className={"psx-b psx-b-" + (BADGE_TONE[text.trim().toLowerCase()] ?? "plain")}>{text}</span>;

/** One table cell in its column's format. A missing value is a dash. */
export function CellValue({ v, f, k, u = null }: { v: unknown; f: ColFormat; k?: string; /** task #659 (fault 20): the unit read from the column's full label */ u?: Unit }) {
  if (k === "verdict" || k === "res_verdict") return <>{verdictCell(v)}</>;              // task #659: the Results page's verdict badge
  // task #659 (faults 40, N7): FinLit Prism is the one badge everywhere, one decimal with the word of the shown number (the full table read "66" amber, no word)
  if (k === "prism_final" && typeof v === "number") return <PrismBadge score={v} dp1 size="sm" />;
  // fault 39: market cap in ₹ Cr throughout, never "1.38 L"
  if ((k === "market_cap" || f === "cr") && typeof v === "number") return <>{nf(v, 0)}</>;
  if (u && typeof v === "number" && (f === "num1" || f === "num0" || f === "num2" || f === "pctu")) return <>{withUnit(v, u, f === "num2" ? 2 : 1)}</>;
  if (k && PTS_KEYS.has(k) && typeof v === "number") return <>{ptsText(v)}</>;           // task #659: "+1.24 pts"
  if (v == null || v === "") return <span className="psx-dash" aria-label="not available" title="not available">{MINUS}</span>;
  if (f === "badge") return <>{(Array.isArray(v) ? v : [v]).map((b) => <Badge key={String(b)} text={String(b)} />)}</>;
  if (f === "date" && typeof v === "string") return <>{day(v)}</>;
  if (typeof v !== "number") return <>{String(v)}</>;
  if (f === "since") return <>{signed(v)}%</>;
  if (f === "pct") return <>{signed(v)}%</>;
  /* A distance below a high is stored as a positive number; it is shown as a minus (the price is that far down). Zero stays 0.0%. */
  if (f === "pct_down") return <>{v === 0 ? "" : MINUS}{nf(Math.abs(v), 1)}%</>;
  if (f === "num1") return <>{v < 0 ? MINUS : ""}{nf(Math.abs(v), 1)}</>;
  /* Task #325 (developer file 26): the chart-pattern figures arrive as numbers so they sort as numbers. */
  if (f === "num0") return <>{v < 0 ? MINUS : ""}{nf(Math.abs(v), 0)}</>;
  if (f === "num2") return <>{v < 0 ? MINUS : ""}{nf(Math.abs(v), 2)}</>;
  if (f === "pctu") return <>{nf(v, 1)}%</>;
  if (f === "times") return <>{nf(v, 2)}×</>;
  if (f === "score") return <ScorePill v={v} signed={!!k && /_(st|lt)_score$/.test(k)} k={k} />;
  if (f === "cr") return <>{cr(v)}</>;
  return <>{String(v)}</>;
}

/** A score as a High, Middle or Low pill: 78 and above High (green), 45 up to 78 Middle (amber), under 45 Low (red), with a 3 px bar for its level (pack P5.5).
 *  A technical view runs from -100 to +100: +20 or more High, -20 or less Low. */
/** Task #659 (faults 11, N1, P3): `k` "prism_final" is FinLit Prism itself: one decimal ("64.7"), with the band word of that number in the title. */
export function ScorePill({ v, signed: sg = false, k }: { v: number; signed?: boolean; k?: string }) {
  if (!sg && k === "prism_final") return <PrismBadge score={v} dp1 size="sm" />;
  // task #504 (S15 i, S2/S4): a technical view takes its view's colour (Sideways neutral) and the one signed formatter (no "−0")
  const cls = sg ? trendTone(v) ?? "flat" : v >= 78 ? "hi" : v >= 45 ? "mid" : "lo";
  const level = sg ? (v + 100) / 2 : v;
  return <span className={"sc " + cls} title={sg ? trendWord(v) ?? undefined : cls === "hi" ? "High" : cls === "mid" ? "Middle" : "Low"}>{sg ? formatSigned(v) : <>{v < 0 ? MINUS : ""}{nf(Math.abs(Math.round(v)), 0)}</>}
    {!sg && <i className="psx3-lvl" aria-hidden="true"><i style={{ width: `${Math.max(0, Math.min(100, level))}%` }} /></i>}</span>;
}

/** A technical pillar (pack P5.5, v3): ▲ ► ▼ with the number, then the site's word for it (Strong uptrend, Uptrend, Sideways, Downtrend, Strong downtrend). */
/** Task #504 (S15 i): the colour follows the view's word (Sideways neutral, as in the main table) and the number the S2/S4 formatter (-0.3 reads 0). */
export function TechPill({ v }: { v: number }) {
  const cls = trendTone(v) ?? "flat", arrow = cls === "hi" ? "▲" : cls === "lo" ? "▼" : "►";
  return <span className={"psx3-tp " + cls}><span className="psx3-tpn"><span aria-hidden="true">{arrow}</span> {formatSigned(v)}</span><small>{trendWord(v)}</small></span>;
}

const alignOf = (c: PresetColumn) => c.align ?? (c.format === "text" || c.format === "label" || c.format === "badge" ? "left" : "right");

/** The very-low-base growths go last only in a list that shows them and has no top ten of its own (the server's rule, presets/api.low_base_last): anywhere else
 *  a company would sit at the end with no reason in sight. */
const basesLast = (d: PresetDetail | undefined): boolean => !!d && !!d.columns?.some((c) => c.key === "q_profit_yoy") && !d.rows?.some((r) => r.top === true);

/** Task #659 (fault 49): how many boxes a row, so the last row is full or nearly so: 5 as one row, 6 as 3 + 3, 7 as 4 + 3. */
export function themeCols(n: number): number {
  if (n <= 5) return Math.max(1, n);
  return [5, 4, 3].reduce((k, c) => ((c - (n % c)) % c < (k - (n % k)) % k ? c : k), 5);
}
/** "5 in play · 1 emerging": the list counts the industries in play, and the others say what they are. */
export const themeCounts = (themes: Pick<Theme, "state">[]): string =>
  Object.keys(STATE_WORD).map((s) => [themes.filter((t) => t.state === s).length, (STATE_WORD[s as Theme["state"]] ?? s).toLowerCase()] as const).filter(([n]) => n > 0).map(([n, w]) => `${nf(n, 0)} ${w}`).join(" · ");
function ThemeCards({ themes, on, onPick }: { themes: Theme[]; on: string | null; onPick: (industry: string) => void }) {
  return (
    <><p className="psx-meta fl-thn">{themeCounts(themes)}</p>
    <div className="psx-themes" role="group" aria-label="Themes. Choose one to show only its leaders." style={{ "--fl-cols": themeCols(themes.length) } as CSSProperties}>
      {themes.map((t) => {
        const breadth = asPct(t.breadth), market = asPct(t.marketBreadth ?? null), pressed = on === t.industry;
        return (
          <button key={t.industry} type="button" className={"psx-th" + (pressed ? " is-on" : "")} aria-pressed={pressed} onClick={() => onPick(t.industry)}>
            <span className="psx-thh"><b>{t.industry}</b><span className={"psx-st psx-st-" + t.state}>{STATE_WORD[t.state] ?? t.state}</span></span>
            <span className="psx-thm">
              <span title="Share of the sector's companies within 15% of their 52-week high"><small>Near the high</small><b>{breadth == null ? MINUS : nf(breadth, 0) + "%"}</b>{market != null && <small>market {nf(market, 0)}%</small>}</span>
              <span title="3-month return of the sector against the market, in percentage points"><small>3M vs market</small><b>{t.rs3 == null ? MINUS : signed(t.rs3) + " pts"}</b></span>
              <span><small>Members</small><b>{t.members == null ? MINUS : nf(t.members, 0)}</b></span>
            </span>
            {t.reason && <span className="psx-thr">{t.reason}</span>}
          </button>);
      })}
    </div></>);
}

// ---------- the table (pack P5) ----------
const HIDDEN = new Set(["symbol", "name", "stock", "badges", "rank", "position", "sector", "ret_1d"]);   // shown inside the Company and Price cells, not as columns of their own
const sizeOf = (r: PresetRow) => { const m = r.market_cap; return typeof m !== "number" || !(m > 0) ? null : capBucket(m)?.short ?? null; };   // the site's one rule (lib/capBuckets.ts)
type Group = "price" | "score" | "returns" | "list" | "after" | "sector" | "discover" | "screen" | "mine";
const groupOf = (c: PresetColumn): Group => {
  const b = (c.band ?? "").toLowerCase();
  return b.startsWith("price") ? "price" : b === "finlit prism" || b === "technical views" || b === "technical" ? "score" : b === "returns" ? "returns"
    : b === "on this list" ? "list" : b === "after this list" ? "after" : b === "sector reading" ? "sector" : b === "from discover" ? "discover" : b === "your figures" ? "mine" : "screen";
};
type Kind = "score" | "fund" | "tech";
const kindOf = (c: PresetColumn): Kind | null => groupOf(c) !== "score" || c.key.startsWith("fl_") ? null : c.key === "prism_final" ? "score" : /_(st|lt)_score$/.test(c.key) ? "tech" : "fund";
const TECH_KEYS = /_(st|lt)_score$/;
const runs = <T,>(xs: T[], key: (x: T) => string) => xs.reduce<{ k: string; n: number }[]>((acc, x) => { const k = key(x); if (acc.length && acc[acc.length - 1].k === k) acc[acc.length - 1].n++; else acc.push({ k, n: 1 }); return acc; }, []);

/** Task #504 (S19): the columns that only repeat something already in the row leave the screen's table (they stay in the CSV and the "every column" view):
 *  Added (its date goes inside Since added), Prism rating and Rating status (under the Prism score) when the score is a column. */
export function tableColumns(cols: PresetColumn[]): PresetColumn[] {
  const score = cols.some((c) => c.key === "prism_final"), since = cols.some((c) => c.key === "since_added_pct");
  return cols.filter((c) => !(since && c.key === "added_on") && !(score && (c.key === "prism_label" || c.key === "prism_status")));
}
/** Task #659 (C13): a list's default columns. The All-rounders screens show Close, Prism Fundamental and their own six columns (SPEC 4); the two
 *  "Uptrend on both views" lists show Short term and Long term as their own columns (the standard two trend columns step aside); every other list
 *  keeps Close, Prism Fundamental, the two trends, Since added and its own columns (the 4 pillars fold, C14). "Every column" shows them all. */
export function screenDefaults(cols: PresetColumn[], id: string | null, group: string | null): PresetColumn[] {
  if (group === AR_GROUP || isAllRounder(id)) return cols.filter((c) => { const g = groupOf(c); return g === "list" || g === "after" ? false : g === "score" ? c.key === "prism_final" : true; });
  const ownTrend = cols.some((c) => groupOf(c) === "screen" && (c.key === "prism_st" || c.key === "prism_lt"));
  if (!ownTrend) return cols;
  return cols.filter((c) => kindOf(c) !== "tech").map((c) => (c.key === "prism_st" ? { ...c, label: "Short term" } : c.key === "prism_lt" ? { ...c, label: "Long term" } : c));
}
/** Task #659 (C13, F25): Top gainers show the gain right after the name, then where it came from, when it joined and whether it is still on it. */
const GAINER_ORDER = ["since", "screen", "joined", "stillOn"];
export function gainersColumns(cols: PresetColumn[]): PresetColumn[] {
  const first = GAINER_ORDER.map((k) => cols.find((c) => c.key === k)).filter((c): c is PresetColumn => !!c);
  return [...first, ...cols.filter((c) => !GAINER_ORDER.includes(c.key))];
}
/** Task #659 (B7, B10): Save screen shows once something changed, and says on the page why it is off. The account's saved screens
 *  (PUT /api/me/screens) hold the Stock screener's filters only (no ready-made list, none of this page's filters), so there is nothing to save to yet. */
export const SAVE_OFF = "Save screen is not open on this page yet. The page address keeps your filters, sort and page, so a bookmark brings them back.";
export function SaveScreenOff() {
  return <span className="fl-save"><button type="button" className="psx3-ddb" disabled aria-describedby="fl-save-why">Save screen</button><span id="fl-save-why" className="fl-save-why">{SAVE_OFF}</span></span>;
}
/** "11 Dec" for a stored day; "Left 5 Dec" for a Still on it that names an ISO day. */
const dayWords = (v: unknown): string | null => (typeof v === "string" ? v.replace(/(\d{4}-\d{2}-\d{2})/g, (m) => day(m)) : null);

/** The word under a Prism score: the rating, and the status when it is not "Rated" ("Average · provisional"); "Rated" says nothing. */
export function scoreWord(r: PresetRow): string | null {
  const w = typeof r.prism_label === "string" && r.prism_label.trim() ? r.prism_label.trim() : null;
  const st = typeof r.prism_status === "string" && r.prism_status.trim() && !/^rated$/i.test(r.prism_status.trim()) ? r.prism_status.trim().toLowerCase().replace(/_/g, " ") : null;
  return w && st ? `${w} · ${capFirst(st)}` : w ?? (st ? st[0].toUpperCase() + st.slice(1) : null);
}
/** Task #542 (item 54): a row's FinLit Prism as the one score badge ("81 Strong"), with the status beside it when it is not "Rated"; null without a score. */
export function prismBadgeOf(r: PresetRow): ReactNode {
  if (typeof r.prism_final !== "number") return null;
  const st = typeof r.prism_status === "string" && r.prism_status.trim() && !/^rated$/i.test(r.prism_status.trim()) ? r.prism_status.trim().toLowerCase().replace(/_/g, " ") : null;
  return <PrismBadge score={r.prism_final} dp1 provisional={st === "provisional"} size="sm" />;      // task #659 (N1): one decimal, the word from it
}
const PRISM_KEYS = new Set(["prism_final", "prism_label"]);
/** The screen's own first figure, as the list and the chart cards show it: a Prism column is the score badge under "Prism score" (task #542, items 54
 *  and 55: it read "Prism rating Strong"); any other column its own label and format. */
export function ownFigure(c: PresetColumn, r: PresetRow): [string, ReactNode] | null {
  if (PRISM_KEYS.has(c.key)) { const b = prismBadgeOf(r); return b ? ["Prism Fundamental", b] : null; }
  return r[c.key] != null ? [c.label, <CellValue key="f" v={r[c.key]} f={c.format} k={c.key} />] : null;
}
const SHORT_HEAD: Record<string, string> = { prism_fundamental: "Growth", market_cap: "Mkt cap (₹ Cr)" };   // S19, as in the main table (S7): the full name in title and aria-label

/** Task #555 (A8): the three columns the page works out from each row's fields: Prism change, Sector and Also on. */
export const OWN_COLS: Record<"fl_pchg" | "fl_sec" | "fl_also", PresetColumn> = {
  fl_pchg: { key: "fl_pchg", label: "Prism change", format: "num1", align: "right", band: "FinLit Prism" },
  fl_sec: { key: "fl_sec", label: "Sector", format: "text", align: "left", band: "Sector reading" },
  fl_also: { key: "fl_also", label: "Also on", format: "num0", align: "left", band: "On this list" },
};
/** A8: the warning lists come first in Also on, in red with ⚠. */
export const WARN_LISTS = new Set(["higher-risk-list", "rating-downgrades", "weak-results"]);
/** The other ready-made lists a company is on today: the list shown and the Top gainers lists are not counted. */
export const alsoOn = (r: PresetRow, self: string | null): string[] =>
  (Array.isArray(r.also_on) ? (r.also_on as unknown[]) : []).filter((x): x is string => typeof x === "string" && x !== self && !x.startsWith("gainers-"));
/** Each row with the fields the three columns show and sort by: fl_pchg the 30-day change, fl_sec the sector, fl_also how many other lists. */
export function withOwnFields(rows: PresetRow[], self: string | null): PresetRow[] {
  return rows.map((r) => ({ ...r, fl_pchg: typeof r.prism_change === "number" ? r.prism_change : null, fl_sec: typeof r.cls_sector === "string" && r.cls_sector.trim() ? r.cls_sector.trim() : null,
    fl_also: Array.isArray(r.also_on) ? alsoOn(r, self).length : null }));
}

export type ColsOpts = { past: boolean; /** Latest price, on a past list */ latest?: boolean; /** the sector columns that are the list's own (a Sectors list's) */ own?: string[]; /** the expanded view: every column */ every?: boolean };
const GROUP_RANK: Partial<Record<Group, number>> = { price: 0, score: 1, returns: 2, sector: 3 };
/** Task #555 (A8): the columns of a list's table. The list's own columns stay. Rank score, the 4 pillars and the 2 trends follow "In this table". A column
 *  the reader can add shows only when ticked, in its group: Market cap in Price after Close, Prism change at the end of FinLit Prism, the returns in
 *  Returns after FinLit Prism, Sector first in Sector reading after Returns, Also on after Since added. Latest price (a past list) after "Since then". */
export function listColumns(cols: PresetColumn[], sc: ScreenCols, o: ColsOpts): PresetColumn[] {
  const own = new Set(o.own ?? []), on = (k: OptCol) => !!o.every || sc.on.includes(k);
  const base = cols.filter((c) => !HIDDEN.has(c.key) && !c.key.startsWith("fl_")).filter((c) => {
    if (c.key === "rank_score") return !!o.every || sc.show.rank;
    const k = kindOf(c);
    if (k === "fund") return !!o.every || sc.show.fund;
    if (k === "tech") return !!o.every || sc.show.tech;
    const g = groupOf(c), opt = optOfKey(c.key);
    if (opt && (g === "price" || g === "returns" || g === "sector") && !own.has(c.key)) return on(opt);
    return true;
  });
  const order: Group[] = [], by = new Map<Group, PresetColumn[]>();
  const put = (g: Group, c: PresetColumn, at?: number) => { if (!by.has(g)) { by.set(g, []); order.push(g); } const xs = by.get(g)!; xs.splice(at ?? xs.length, 0, c); };
  base.forEach((c) => put(groupOf(c), c));
  if (cols.some((c) => groupOf(c) === "score") && on("pchg")) put("score", OWN_COLS.fl_pchg);
  if (on("sec")) put("sector", OWN_COLS.fl_sec, 0);
  if (cols.some((c) => groupOf(c) === "list") && on("also")) { const i = (by.get("list") ?? []).findIndex((c) => c.key === "since_added_pct"); put("list", OWN_COLS.fl_also, i < 0 ? undefined : i + 1); }
  const first = new Map(order.map((g, i) => [g, i] as const)), rank = (g: Group) => GROUP_RANK[g] ?? 10 + first.get(g)!;
  const out = [...order].sort((a, b) => rank(a) - rank(b)).flatMap((g) => by.get(g)!);
  if (o.past && o.latest && !out.some((c) => c.key === "price_latest")) {
    const at = out.findIndex((c) => c.key === "since_then_pct");
    out.splice(at < 0 ? out.length : at + 1, 0, { key: "price_latest", label: "Latest price", format: "num2", align: "right", band: "After this list" });
  }
  return out;
}

/** Task #555 (A3): the group names, without dates (the date is at the top of the page and in "List as on"). */
const GROUP_NAME: Record<Group, string> = { price: "Price", score: "FinLit Prism", returns: "Returns", list: "On this list", after: "After this list", sector: "Sector reading", discover: "From Discover", screen: "This screen", mine: "Your figures" };
/** A3: the (i) on each group but Company and Returns (From Discover keeps its own). */
export const GROUP_TIP: Partial<Record<Group, string>> = {
  price: "The last close, and that day's change.",
  score: PRISM_TIP,
  sector: "Each company's industry as Sector Pulse and Sector Rotation read it, and how the company compares with its peers. These come from the daily sector run (daily since 5 Dec).",
  list: "When the company joined this list, and how its price has moved since, beside the NIFTY 500 over the same days.",
  screen: "What puts the company on this screen. Rank score is the order of the list: the highest comes first.",
  mine: "The figures you added in Columns › Any figure, from the Query builder’s list. Each shows its latest value, whatever day the list shows.",      // task #660 (09-s11)
};
/** task #660 (09-i1): what the Prism score and each of its four parts reads (lib/scoreBands.ts and the company report's own words). */
export const PILLAR_TIP: Record<string, string> = {
  prism_final: "Prism Fundamental: one score from 0 to 100 made from the four parts (Growth & Profitability, Valuation, Quality and Safety index). Higher is better: a higher score is a stronger result.",
  prism_fundamental: "Growth & Profitability, a part of Prism from 0 to 100: how steadily the company's sales and profit have grown. Higher is better: a higher score is a stronger result.",
  prism_valuation: "Valuation, a part of Prism from 0 to 100: the price against earnings, book value and the company's own history. Higher is better: a higher score means a more modest price.",
  prism_quality: "Quality, a part of Prism from 0 to 100: borrowing, interest cover, returns on capital and how well profit is backed by cash. Higher is better: a higher score is a stronger result.",
  prism_risk: "Safety index, a part of Prism from 0 to 100: the largest fall, trading activity and pledged shares, among other measures. Higher is better: a higher Safety index means lower risk.",
};
/** 09-i2: the trend views. */
export const ST_TIP = "Short term: Prism's reading of the price trend over the last 5 to 20 sessions, from −100 to +100 (Uptrend, Sideways or Downtrend). It describes past price moves.";
export const LT_TIP = "Long term: Prism's reading of the price trend over the last 6 to 18 months, from −100 to +100 (Uptrend, Sideways or Downtrend). It describes past price moves.";
/** A8: the (i) of the three new columns. */
export const COL_TIP: Record<string, string> = {
  fl_pchg: "How the company's Prism Fundamental score moved over the last month, in points. “No big change”: it neither moved a band nor rose or fell sharply.",
  fl_sec: "The broad sector the company belongs to, with its macro sector under it. Industry, beside it, is the narrower group that Sector Pulse reads.",
  fl_also: "The other ready-made lists the company is on today (Top gainers not counted). A warning list, such as Higher-risk list or Rating downgrades, shows in red first.",
  // task #660 (09-i1): the Prism score and its four parts, as the company report describes them
  ...PILLAR_TIP,
  // 09-i2: the two trend views, what each reads and over what period
  prism_st_score: ST_TIP, prism_st: ST_TIP, prism_lt_score: LT_TIP, prism_lt: LT_TIP,
  // 09-s10: the figures some screens now show for what they pick on
  risk_why: "Which of this list's three rules the company meets: a Safety index below 40, a Prism Fundamental score below 35, or 40% or more below its 52-week high with a long-term downtrend.",
  volatility: "How much the share price has swung over the last year, as a yearly figure in %. A lower figure means calmer past price moves.",
  max_drawdown: "The largest fall from a high to a later low in the price history FinLit holds for the company.",
};
/** A3/A4: the headings that change name in a list's table (the full name is in the sort label). */
const HEAD_NAME: Record<string, string> = { price: "Close (₹)", prism_final: "Prism Fundamental" };
const groupLabel = (g: Group, latest: string) => (g === "after" && latest ? `${GROUP_NAME.after} · To ${latest}` : GROUP_NAME[g]);
const groupInfo = (g: Group) => (GROUP_TIP[g] ? <GroupTip name={GROUP_NAME[g]} text={GROUP_TIP[g]!} /> : g === "discover" ? <PsxInfo text={INFO_BAND_DISCOVER} label="From Discover" /> : null);

/** Every column with no figure on this date (pack P5.2, L4, L10): the heading says NOT SAVED, the cells are hatched, the notes line says so once. */
export const emptyColumns = (cols: PresetColumn[], rows: PresetRow[]) => (rows.length ? cols.filter((c) => !["added_on", "since_added_pct", "since_then_pct", "price_latest"].includes(c.key) && rows.every((r) => r[c.key] == null || r[c.key] === "")).map((c) => c.key) : []);

type TableProps = { d: PresetDetail; cols: PresetColumn[]; rows: PresetRow[]; sort: SortState; setSort: (k: string, first: 1 | -1) => void; onDay: string; latest: string;
  picked: string[]; setPicked: (f: (p: string[]) => string[]) => void; openChart: (r: PresetRow) => void; chartOn?: string | null; first: number; newDay: string | null; empty: Set<string>;
  /** task #325 (file 25, 1 row 3): the 3-month line beside the company, from one prices call per page */ spark?: Record<string, ScreenSeries | null>;
  /** task #504 (S19): the screen's own table (not the "every column" view): the columns that repeat the row leave */ slim?: boolean;
  /** task #555 (A6): the reading after each trend's label (Columns › Trend readings) */ trnum?: boolean; /** task #555 (A8, Also on): list names by id */ names?: Record<string, string>;
};

/** Task #555 (A8): Prism change, the move of Prism Fundamental over 30 days: a signed chip and "from 80 Healthy" under it; "No big change" when it neither
 *  moved a band nor rose or fell sharply (prism_big 0, the server's one rule). */
function pchgCell(r: PresetRow): ReactNode {
  const ch = r.prism_change;
  if (typeof ch !== "number") return <CellValue v={null} f="num1" />;
  // task #659 (fault 41): no change is a dash, not "No big change" down the column (the title says it)
  if (r.prism_big === 0) return <span className="psx-dash fl-steady" aria-label="No big change">{MINUS}</span>;
  // fault 11: the score a month ago to one decimal, with the word of that number ("from 79.9 Healthy", never "80 Healthy")
  const before = typeof r.prism_before === "number" ? `from ${p1(r.prism_before)} ${prismWord1(r.prism_before)}` : null;
  return <><span className={"psx3-ret " + (ch > 0 ? "up" : ch < 0 ? "dn" : "flat")}>{signed(ch)}</span>{before && <small className="fl-sub">{before}</small>}</>;
}
function pchgTitle(r: PresetRow): string | undefined {
  const ch = r.prism_change;
  if (typeof ch !== "number") return undefined;
  if (r.prism_big === 0) return `Prism Fundamental ${signed(ch)} points in the last month: no band change and no sharp move`;
  const on = typeof r.prism_before_day === "string" ? ` on ${day(r.prism_before_day)}` : "";
  return `Prism Fundamental ${signed(ch)} points in the last month` + (typeof r.prism_before === "number" ? `: from ${p1(r.prism_before)} ${prismWord1(r.prism_before)}${on}` : "");
}
/** Task #555 (A8): Also on, "3 lists", the warning lists first in red with ⚠, then up to two other names and "+k"; "Only this list" with none. */
function alsoCell(r: PresetRow, self: string, names: Record<string, string>): ReactNode {
  if (!Array.isArray(r.also_on)) return <td key="fl_also" className="psx-a-left"><CellValue v={null} f="text" /></td>;
  const ids = alsoOn(r, self), name = (x: string) => names[x] ?? x;
  if (!ids.length) return <td key="fl_also" className="psx-a-left"><span className="fl-steady">Only this list</span></td>;
  const warn = ids.filter((x) => WARN_LISTS.has(x)).map(name), calm = ids.filter((x) => !WARN_LISTS.has(x)).map(name);
  return <td key="fl_also" className="psx-a-left fl-also" title={`Also on: ${[...warn, ...calm].map(afterDot).join(" · ")}`}><b>{ids.length} {ids.length === 1 ? "list" : "lists"}</b>
    {warn.length > 0 && <small className="fl-warn"><span aria-hidden="true">⚠ </span>{warn.map(afterDot).join(" · ")}</small>}
    {calm.length > 0 && <small>{calm.map(afterDot).join(" · ")}</small>}</td>;      // task #659 (fault 51): every list, never "+2"
}

/** Task #659 (N5): "Breakout (also Pullback, Shakeout)" as the one list it came from and the others. */
export function cameFrom(v: string): [string, string[]] {
  const m = /^(.*?)\s*\(also\s+(.*)\)\s*$/.exec(v.trim());
  return m ? [m[1], m[2].split(/,\s*/).filter(Boolean)] : [v.trim(), []];
}
/** Task #659 (fault 25): a day change that is missing says why. */
export const NO_DAY = "No day change: the company did not trade at the latest close, or its earlier close is not in";
/** The code under a name: the NSE symbol, or "BSE 526433" for a company listed only on the BSE. */
export const codeText = (r: PresetRow): string => (isBseCode(r.symbol) ? `BSE ${r.symbol}` : r.symbol);
/** Task #659 (fault 13): "Left on 16 Dec" for a Top gainer that has left the list it joined (the gain then runs to the close of that day). */
export function leftOn(r: PresetRow): string | null {
  const iso = (x: unknown) => (typeof x === "string" && /^\d{4}-\d{2}-\d{2}/.test(x) ? x.slice(0, 10) : null);
  const at = iso(r.leftOn) ?? (r.stopped === true ? iso(r.gainTo) : null) ?? (typeof r.stillOn === "string" ? iso(/(\d{4}-\d{2}-\d{2})/.exec(r.stillOn)?.[1]) : null);
  if (at) return `Left on ${day(at)}`;
  return r.stopped === true || (typeof r.stillOn === "string" && /^Left\b/.test(r.stillOn)) || r.stillOn === false ? "Left the list" : null;
}

/** task #660 (09-4): on a touch screen the whole # cell (40 px or more each way) picks the row, not only its 16 px box; with a mouse a click there opens the chart as before. */
const touchPick = () => { try { return typeof window !== "undefined" && typeof window.matchMedia === "function" && window.matchMedia("(hover: none) and (pointer: coarse)").matches; } catch { return false; } };
function Table({ d, cols: given, rows, sort, setSort, latest, picked, setPicked, openChart, chartOn, first, newDay, empty, spark, slim, trnum = false, names = {} }: TableProps) {
  const cols = slim ? tableColumns(given) : given, sinceIn = slim && given.some((c) => c.key === "since_added_pct");
  const sparkOn = !!spark;          // task #504 (S19): the 3-month column only when switched on in Columns (it was an empty column wherever no prices were asked for)
  const syms = rows.map((r) => r.symbol), allOn = syms.length > 0 && syms.every((x) => picked.includes(x)), someOn = !allOn && syms.some((x) => picked.includes(x));
  const groups = runs(cols, (c) => groupOf(c));
  const sparkInPrice = sparkOn && groups[0]?.k === "price";
  // task #555 (A4, A5): the 4 pillars as one set under "from the 4 pillars"; a 2 px line where each group starts (fl-gs), 1 px where the trends start (fl-ss)
  const banded = given.some((c) => c.band), pil = cols.filter((c) => kindOf(c) === "fund").map((c) => c.key);
  const gs = new Set<string>(), ss = new Set<string>();
  groups.reduce((i, g, gi) => { if (banded && !(gi === 0 && sparkInPrice)) gs.add(cols[i].key); return i + g.n; }, 0);
  const t0 = cols.find((c) => kindOf(c) === "tech");
  if (banded && t0 && !gs.has(t0.key)) ss.add(t0.key);
  const lines = (key: string) => (gs.has(key) ? " fl-gs" : "") + (ss.has(key) ? " fl-ss" : "");
  const headCls = (c: PresetColumn) => (WIDTH_CLASS[c.key] ? " " + WIDTH_CLASS[c.key] : "") + (c.key === "prism_final" && banded ? " fl-pf" : "") + (pil.includes(c.key) ? " fl-pil" + (pil[0] === c.key ? " fl-pil-a" : "") + (pil[pil.length - 1] === c.key ? " fl-pil-z" : "") : "") + lines(c.key);
  const head = (key: string, label: string, align: string, firstDir: 1 | -1 = -1, cls = "", extra?: ReactNode) => {
    const on = sort?.key === key, short = SHORT_HEAD[key] ?? (shortLabel(label) !== label ? shortLabel(label) : undefined), tip = key === "since_added_pct" && banded ? null : COL_TIP[key] ?? (key === "ar_on" ? AR_ON_FULL : INFO[key]);   // A3: the group's (i) explains Since added
    const shownLabel = short ?? label;      // task #659 (C31): 14 characters or fewer; the full name in the title. C11: only a label over 12 characters wraps
    return (
      <th scope="col" className={"psx-a-" + align + (cls ? " " + cls : "")} aria-sort={on ? (sort!.dir === 1 ? "ascending" : "descending") : "none"}>
        <button type="button" className={wraps(shownLabel) ? "psx3-hw" : undefined} onClick={() => setSort(key, firstDir)} aria-label={`Sort by ${label}`} title={short ? label : undefined}>{shownLabel} <span aria-hidden="true" className="psx3-ar">{on ? (sort!.dir > 0 ? "▲" : "▼") : "↕"}</span></button>
        {tip && <PsxInfo text={tip} label={label} />}{extra}</th>);
  };
  const cell = (r: PresetRow, c: PresetColumn) => { const td = cell0(r, c), l = lines(c.key) + (WIDTH_CLASS[c.key] ? " " + WIDTH_CLASS[c.key] : "");
    return l ? cloneElement(td as ReactElement<{ className?: string }>, { className: ((td as ReactElement<{ className?: string }>).props.className ?? "") + l }) : td; };
  const cell0 = (r: PresetRow, c: PresetColumn): ReactNode => {
    const v = r[c.key], hatch = empty.has(c.key) ? " psx3-hatch" : "";
    if (c.key === "price") return <td key={c.key} className={"psx-a-right" + hatch}><b>{typeof r.price === "number" ? nf(r.price, 2) : MINUS}</b>{typeof r.ret_1d === "number" && <small className={"psx-chg " + (r.ret_1d >= 0.05 ? "up" : r.ret_1d <= -0.05 ? "dn" : "flat")}>{signed(r.ret_1d)}%</small>}{typeof r.ret_1d !== "number" && <small className="psx-chg" title={typeof r.ret_1d_note === "string" ? r.ret_1d_note : NO_DAY} aria-label={`Day change not shown: ${typeof r.ret_1d_note === "string" ? r.ret_1d_note : NO_DAY}`}>{MINUS}</small>}</td>;
    // task #555 (A6): a trend shows its label only; the reading is in the tooltip, and after the label with Columns › Trend readings
    if (TECH_KEYS.test(c.key)) return <td key={c.key} className={"psx-a-left fl-trc" + hatch} title={trendTitle(c.label, typeof v === "number" ? v : null)}><TrendChip v={typeof v === "number" ? v : null} num={trnum} /></td>;
    // task #659: the two trend labels as a list's own columns ("Uptrend on both views"), the All-rounders cells and the gainers' dates
    if ((c.key === "prism_st" || c.key === "prism_lt") && slim) { const sc = r[c.key + "_score"]; return <td key={c.key} className={"psx-a-left fl-trc" + hatch} title={trendTitle(c.label, typeof sc === "number" ? sc : null)}>{typeof sc === "number" ? <TrendChip v={sc} num={trnum} /> : <CellValue v={v} f="text" />}</td>; }
    if (c.key === "ar_fund") { const f = arFund(r, d.id); return <td key={c.key} className="psx-a-left fl-arf">{f ? <><span>{f[0]}</span>{f[1] && <small>{f[1]}</small>}</> : <CellValue v={null} f="text" />}</td>; }
    if (c.key === "ar_setups") { const t = setupsText(v); return <td key={c.key} className="psx-a-left fl-ars" title={Array.isArray(v) ? v.join(" · ") : undefined}>{t ?? <span className="psx-dash" title="Not on a Setups or Chart patterns list in the last 5 sessions">{MINUS}</span>}</td>; }
    if (c.key === "ar_on") { const t = onText(v, r.ar_on_lines); return <td key={c.key} className="psx-a-left fl-aro">{t ? <><b>{t[0]}</b><small>{t[1]}</small></> : <CellValue v={null} f="text" />}</td>; }
    if (c.key === "pct_from_high" && isAllRounder(d.id)) { const t = fromHighText(v); return <td key={c.key} className="psx-a-right">{t ?? <CellValue v={null} f="text" />}</td>; }
    if ((c.key === "joined" || c.key === "stillOn") && typeof v === "string") return <td key={c.key} className={"psx-a-left" + hatch}>{dayWords(v)}</td>;
    if (c.key === "pillar_technical") return <td key={c.key} className={"psx-a-left" + hatch}>{typeof v === "number" ? <ScorePill v={v} /> : <CellValue v={v} f={c.format} />}</td>;
    if (c.key === "fl_pchg") return <td key={c.key} className="psx-a-right" title={pchgTitle(r)}>{pchgCell(r)}</td>;
    if (c.key === "fl_sec") return <td key={c.key} className="psx-a-left psx3-sr fl-secc">{typeof v === "string" ? <><b>{sectorName(v)}</b>{typeof r.cls_macro === "string" && r.cls_macro.trim() && r.cls_macro.trim() !== v && <small>{r.cls_macro.trim()}</small>}</> : <CellValue v={null} f="text" />}</td>;
    if (c.key === "fl_also") return alsoCell(r, d.id, names);
    if (c.format === "pct" || c.format === "since") {
      const bench = c.key === "since_added_pct" ? r.bench_since_added_pct : c.key === "since_then_pct" ? r.bench_since_then_pct : null;
      const from = c.key === "since_added_pct" ? [r.price_added, r.added_on, r.price_on, d.list?.date ?? null] : c.key === "since_then_pct" ? [r.price_on, d.list?.date ?? null, r.price_latest, d.list?.latest ?? null] : null;
      const sum = from && typeof from[0] === "number" && typeof from[2] === "number" ? `₹${nf(from[0] as number, 2)} on ${day(from[1] as string)} → ₹${nf(from[2] as number, 2)} on ${day(from[3] as string)}` : undefined;
      // task #504 (S19): Since added holds what Added held: "since 11 Nov", and "first saved list" in the title
      const inside = sinceIn && c.key === "since_added_pct" && typeof r.added_on === "string" ? r.added_on : null;
      const lead = inside ? `On the list since ${r.added_baseline === true ? "the first saved list, " : ""}${day(inside)}.` : "";
      // task #659 (faults 22, 70): the gain and the day it was added; NIFTY 500 over the same days is in the title; a company added at this close reads "Added today"
      const today = c.key === "since_added_pct" && typeof r.added_on === "string" && r.added_on === (d.list?.date ?? null) && r.added_baseline !== true;
      const idx = typeof bench === "number" ? `NIFTY 500 ${signed(bench)}% over the same days.` : "";
      const held = heldNote(c.key === "since_added_pct" ? r.since_added_note : c.key === "since_then_pct" ? r.since_then_note : null);      // task #659, point 3
      const left = c.key === "since" ? leftOn(r) : null;      // fault 13: a Top gainer that has left its list is marked beside its gain
      return <td key={c.key} className={"psx-a-right" + hatch + (left ? " fl-leftrow" : "")} title={[lead, held, held ? "" : sum, held ? "" : idx, left ? `${left}: the gain runs to the close of that day.` : ""].filter(Boolean).join(" ") || undefined}>
        {today ? <span className="fl-today">Added today</span> : typeof v === "number" ? <span className={"psx3-ret " + (v > 0.05 ? "up" : v < -0.05 ? "dn" : "flat")}>{signed(v)}%</span> : held ? <span className="fl-unchk">{HELD_WORD}</span> : <CellValue v={v} f={c.format} />}
        {inside && !today && <small className="psx3-since">{day(inside)}</small>}
        {left && <small className="fl-lefton">{left}</small>}
        {c.key === "q_profit_yoy" && lowBase(v) && <small className="fl-lowbase">{LOW_BASE_WORDS}</small>}</td>;
    }
    if (c.key === "screen" && typeof r.screen === "string") {      // task #659 (N5): Top gainers' "Came from" names one list; the others are in the title
      const [one, also] = cameFrom(r.screen);
      return <td key={c.key} className={hatch.trim() || undefined} title={also.length ? `Also on ${also.join(", ")}` : undefined}>{one}</td>;
    }
    if (c.key === "disc_latest_d") {      // task #325 (file 25, section 4): the latest of the four filing kinds, from Discover
      const f = r.disc_latest as DiscLatest | null | undefined;
      return <td key={c.key} className="psx-a-left psx3-disc">{f ? <><b>{f.el}</b><small>{day(f.d)}{" · "}{f.l ? <a href={f.l} target="_blank" rel="noreferrer noopener">{f.t}</a> : f.t}</small></>
        : <span className="psx3-mute">{r.disc_placed === false ? MINUS : "None in 90 days"}</span>}</td>;
    }
    if (c.key === "disc_stage") return <td key={c.key} className="psx-a-left">{r.disc_placed === false ? <span className="psx3-mute">Not placed</span> : <CellValue v={v} f={c.format} />}</td>;
    if (c.key === "sr_industry" && typeof v === "string") return <td key={c.key} className="psx-a-left psx3-sr"><b>{v}</b>
      {typeof r.sr_rank === "number" && <small>rank {nf(r.sr_rank, 0)}{typeof r.sr_ranked === "number" ? ` of ${nf(r.sr_ranked, 0)}` : ""}{typeof r.sr_rank_4w === "number" && r.sr_rank_4w !== 0 ? ` · ${r.sr_rank_4w > 0 ? "▲" : "▼"}${nf(Math.abs(r.sr_rank_4w), 0)} in 4 wk` : ""}</small>}</td>;
    if (c.key === "sr_rotation" && typeof v === "string") return <td key={c.key} className="psx-a-left psx3-sr"><span className={"psx3-rot is-" + String(r.sr_corner ?? "")}>{CORNER_WORD[String(r.sr_corner)] ?? v.split(" · ")[0]}</span>{v.includes(" · ") && <small>{v.split(" · ")[1]} in it</small>}</td>;
    // task #659 (fault 41): one line: the state alone; its share above the 50-day and its last broad bounce are in the title
    if (c.key === "sr_pulse" && typeof v === "string") return <td key={c.key} className="psx-a-left psx3-sr fl-pulse1"><span className={"psx3-pls is-" + String(r.sr_pulse_code ?? "")} style={pulseInk(r.sr_pulse_code)}
      title={[pulseSay(r.sr_pulse_code as string), typeof r.sr_above50 === "number" ? `${nf(r.sr_above50, 0)}% above 50-day` : null, typeof r.sr_rebound === "string" ? `last broad bounce ${r.sr_rebound}` : null].filter(Boolean).join(" · ") || undefined}>{pulseWord(r.sr_pulse_code as string, v)}</span></td>;
    if (c.key === "sr_peer" && typeof v === "string") return <td key={c.key} className="psx-a-left"><span className={"psx3-peer is-" + v.toLowerCase().replace(/\s+/g, "-")}>{v}</span></td>;
    if (c.key === "sr_tailwinds" && typeof v === "number") return <td key={c.key} className="psx-a-right"><span className={"psx3-twn is-" + Math.round(v)} title={`${nf(v, 0)} of the 4 facts line up`}>{nf(v, 0)}<small> of 4</small></span></td>;
    if (slim && c.key === "prism_final") { const b = prismBadgeOf(r), w = b ? null : scoreWord(r);   // task #504 (S19) and #542 (item 54): the score badge, number then word
      return <td key={c.key} className={"psx-a-" + alignOf(c) + hatch}>{b ?? <CellValue v={v} f={c.format} k={c.key} />}{w && <small className="psx3-w">{w}</small>}</td>; }
    if (c.key === "joined" && typeof v === "string" && /^\d{4}-\d{2}-\d{2}/.test(v)) return <td key={c.key} className={"psx-a-left" + hatch}>{day(v)}</td>;   // task #504 (S14): "1 Dec", as the Added column
    if (c.key === "added_on") return <td key={c.key} className="psx-a-left">{typeof v === "string" ? day(v) : <CellValue v={v} f="text" />}{r.added_baseline === true && <small className="psx3-sub">first saved list</small>}</td>;
    return <td key={c.key} className={"psx-a-" + alignOf(c) + hatch}><CellValue v={v} f={c.format} k={c.key} u={unitOf(c.label, c.key)} /></td>;
  };
  return (
    <table className={"scr-t psx-t psx3-t psx3-hfix psx3-one fl-two" + (banded && !pil.length ? " fl-nopil" : "")}>
      <caption className="sr">{d.name}: {rows.length} {rows.length === 1 ? "company" : "companies"} shown{first ? `, from number ${first + 1}` : ""}. Select a column heading to sort the whole list.</caption>
      <thead>
        {/* task #504 (S15 a): the Company group spans the three frozen columns only, and "3 months" joins the price group (a separate cell when the
            first group is not the price); each group's name rides along beside the frozen columns (span.psx3-gl). Task #555 (A3): two rows, the groups
            without dates, each with its (i) */}
        <tr className="psx3-g">
          <th scope="colgroup" colSpan={2} className="psx3-stk psx3-gc">Company</th>
          {sparkOn && !sparkInPrice && <th scope="colgroup" aria-label="3 months" className={banded ? "fl-gs" : undefined} />}
          {groups.map((g, i) => <th key={g.k + i} scope="colgroup" colSpan={g.n + (sparkInPrice && i === 0 ? 1 : 0)} className={"psx3-g-" + g.k + (banded ? " fl-gs" : "")}><span className="psx3-gl">{groupLabel(g.k as Group, latest)}
            {groupInfo(g.k as Group)}</span></th>)}
</tr>
        <tr className="psx3-c">
          {/* task #504 (S19): rank and tick box share the first column, as in the main table (S7); the box stays in the tab order */}
          {head("position", "#", "right", 1, "psx3-stk psx-n", <input type="checkbox" className="psx-pick" checked={allOn} ref={(el) => { if (el) el.indeterminate = someOn; }}
            onChange={() => setPicked((p) => (allOn ? p.filter((x) => !syms.includes(x)) : [...new Set([...p, ...syms])]))} aria-label="Select all companies on this page" />)}
          {head("symbol", "Company", "left", 1, "psx3-stk psx3-co psx-stock")}
          {sparkOn && <th scope="col" className={"psx-a-left psx3-spk" + (banded ? " fl-gs" : "")}>3 months</th>}
          {cols.map((c) => <Fragment key={c.key}>{head(c.key, (c.band && HEAD_NAME[c.key]) || c.label, TECH_KEYS.test(c.key) ? "left" : alignOf(c), c.format === "text" || c.format === "label" || c.format === "date" ? 1 : -1,
            "psx3-c-" + groupOf(c) + (kindOf(c) === "tech" ? " psx3-c-tech" : "") + headCls(c), <>
              {/* task #659 (fault 21): short headings only; showing or hiding the 4 pillars is in the Columns menu, not a link that makes the header taller */}
              {empty.has(c.key) && <span className="psx3-ns">Not saved</span>}</>)}</Fragment>)}
</tr>
      </thead>
      <tbody>{rows.map((r, i) => {
        const top = r.top === true, isNew = !!newDay && r.added_on === newDay && !r.added_baseline;
        return (
          <tr key={r.symbol} className={(chartOn === r.symbol ? "cp-row" : "") + (picked.includes(r.symbol) ? " is-picked" : "") + (top ? " is-top" : "")}
            onClick={(e) => { if (!(e.target as HTMLElement).closest("a,button,input,select")) openChart(r); }}>
            <td className="psx3-stk psx-n" onClick={(e) => { if (touchPick() && !(e.target as HTMLElement).closest("input")) { e.stopPropagation(); setPicked((p) => (p.includes(r.symbol) ? p.filter((y) => y !== r.symbol) : [...p, r.symbol])); } }}>{top ? <b className="psx-gold">{typeof r.rank === "number" ? r.rank : first + i + 1}</b> : <span>{typeof r.rank === "number" ? r.rank : first + i + 1}</span>}
              <input type="checkbox" className="psx-pick" checked={picked.includes(r.symbol)} onChange={() => setPicked((p) => (p.includes(r.symbol) ? p.filter((y) => y !== r.symbol) : [...p, r.symbol]))} aria-label={`Select ${r.symbol}`} /></td>
            {/* task #659 (faults 17, 71, P2): the company's name first, without "Ltd", on up to two lines and never cut; the size and the NSE code under it,
                the code also on hover. Fault 24: Provisional once, beside the score (the score badge says it), not as a tag here as well */}
            <td className="psx3-stk psx3-co psx-stock"><Link to={`/stocks/${encodeURIComponent(r.symbol)}`} className="psx-co" title={[shownName(r), codeText(r), sizeOf(r) ? `${sizeOf(r)} cap` : null].filter((x): x is string => !!x).join(" · ")}><CoLogo symbol={r.symbol} name={r.name} size={24} />
              <span className="psx-cn"><span className="psx3-cl"><b title={codeNote(r)}>{shownName(r)}</b>{isNew && <span className="psx3-tag new">New</span>}{typeof r.prism_final !== "number" && (r.badges ?? []).some((b) => b.toLowerCase() === "provisional") && <span className="psx3-tag prov">Provisional</span>}
                {(r.badges ?? []).filter((b) => b.toLowerCase() !== "provisional").map((b) => <Badge key={b} text={b} />)}</span>
                <small>{[sizeOf(r) ? `${sizeOf(r)} cap` : null, codeText(r)].filter((x): x is string => !!x).join(" · ")}</small></span></Link></td>
            {sparkOn && <td className={"psx-a-left psx3-spk" + (banded ? " fl-gs" : "")}><button type="button" className="psx3-spkb" aria-label={`Open the ${r.symbol} chart`} title="Open the chart" onClick={() => openChart(r)}>
              {spark?.[r.symbol] ? <MiniChart series={spark[r.symbol]} line height={32} /> : <span className="psx3-spk0" aria-hidden="true">{spark ? "–" : ""}</span>}<Icon name="line" /></button></td>}
            {cols.map((c) => cell(r, c))}
          </tr>);
      })}</tbody>
    </table>);
}

/** Task #504 (S15): the table's scroll box, with the depth cues, the long headings marked and the frozen width for the group names (screenTable.ts). */
/** Task #659: the page scrolls, not the table's own box (fault 18: all 25 rows show); one Expand button, the toolbar's (fault 29: no floating enlarge icon);
 *  a table wider than its box says "Scroll sideways for more columns →" and fades at its right edge (fault 19). */
/** Task #659, point 3: why a move reads "Being checked", under the table and the phone's cards (a title alone is not seen on a touch screen). */
export function HeldLine({ rows }: { rows: PresetRow[] }) {
  return rows.some((r) => heldNote(r.since_added_note) || heldNote(r.since_then_note)) ? <p className="fl-unchk-p">{HELD_WORD}: {HELD_WHY}</p> : null;
}
export const SIDE_HINT = "Scroll sideways for more columns";
function TableBox({ children }: { children: ReactNode }) {
  const wrap = useRef<HTMLDivElement>(null);
  const [wide, setWide] = useState(false);
  useScreenTable(wrap, ".psx3-tw");
  useEffect(() => {
    const box = wrap.current?.querySelector<HTMLElement>(".psx3-tw"); if (!box) return;
    const run = () => setWide(box.scrollWidth > box.clientWidth + 2);
    run();
    if (typeof ResizeObserver === "undefined") return;
    const ro = new ResizeObserver(run); ro.observe(box); if (box.firstElementChild) ro.observe(box.firstElementChild);
    return () => ro.disconnect();
  }, []);
  return <div ref={wrap} className={"psx45-tw fl-tbox" + (wide ? " is-wide" : "")}>{wide && <p className="pz-sidehint" aria-hidden="true">{SIDE_HINT} <span>→</span></p>}
    <HScroll className="scr-tw psx3-tw pz-tw" label="results table" controls={false} zoom={false}>{children}</HScroll></div>;
}

/** Previous / next 25 (pack P7): "Showing 26–50 of 145", with "(of 150 on the list)" when filters narrow it. */
function Pager({ d, range, busy, goTo }: { d: PresetDetail; range: { from: number; to: number; of: number }; busy: boolean; goTo: (offset: number) => void }) {
  const size = d.pageSize ?? PAGE_SIZE, off = d.offset ?? 0, avail = d.available ?? d.count;
  return (
    <nav className="psx-pager" aria-label="Pages of this screen">
      <p className="psx-pg-t" role="status" aria-live="polite">Showing <b>{nf(range.from, 0)}{"–"}{nf(range.to, 0)}</b> of <b>{nf(avail, 0)}</b>{avail !== d.count && <small> (of {nf(d.count, 0)} on the list)</small>}</p>
      <div className="psx-pg-b">
        <button type="button" className="btn" disabled={off <= 0 || busy} onClick={() => goTo(off - size)}>Previous {size}</button>
        <button type="button" className="btn" disabled={!d.hasMore || busy} onClick={() => goTo(off + size)}>Next {size}</button>
      </div>
    </nav>);
}


/** Task #659 (fault 32): every list says its date one way: "as of the 17 Dec close". */
export const asOfText = (iso: string) => `as of the ${day(String(iso).slice(0, 10))} close`;
/** Task #659 (N3): with filters on, the header counts what passes them: "29 of 177 match". */
export const matchText = (d: Pick<PresetDetail, "count" | "available" | "filtered">) => `${nf(d.available ?? d.filtered ?? d.count, 0)} of ${nf(d.count, 0)} match`;
/** Task #659 (fault 50): when the empty list last had companies. */
export const lastFilled = (x: HistorySession) => `It last had companies after the ${day(x.date)} close (${nf(x.count ?? 0, 0)}).`;
/** Task #659 (F28): an empty screen says when it is checked again and offers the past lists that had companies. */
export const CHECKED_AGAIN = "This screen is checked again after the next close.";
function Misses({ d, past = [], pick }: { d: PresetDetail; past?: HistorySession[]; pick?: (day: string) => void }) {
  const list = (d.closestMisses ?? []).filter((m) => m.failed.length <= 1).slice(0, 5);
  const earlier = past.filter((x) => (x.count ?? 0) > 0 && x.date !== (d.list?.date ?? null)).slice(0, 3);
  return (
    <div className="psx-empty">
      <p className="psx-eh" role="status">{d.emptyText || d.waiting || "No company meets every rule today."}</p>
      <p className="fl-again">{CHECKED_AGAIN}{earlier[0] ? ` ${lastFilled(earlier[0])}` : ""}</p>
      {pick && earlier.length > 1 && <p className="fl-pastl"><span>Past lists:</span>{earlier.map((x) => <button key={x.date} type="button" className="btn" onClick={() => pick(x.date)}>{day(x.date)} · {nf(x.count ?? 0, 0)} {x.count === 1 ? "company" : "companies"}</button>)}</p>}
      {list.length > 0 && <>
        <h3>The {list.length === 1 ? "company" : `${list.length} companies`} closest to qualifying</h3>
        <ol className="psx-miss">{list.map((m) => (
          <li key={m.symbol}><span className="psx-mh"><Link to={`/stocks/${encodeURIComponent(m.symbol)}`}><b title={codeNote(m)}>{titleOf(m)}</b></Link>{subOf(m) && <small>{subOf(m)}</small>}{exchangeTag(m) && <small className="psx-ex">{exchangeTag(m)}</small>}</span>
            <span className="psx-mr">{m.failed.length > 1 ? "Rules missed" : "Rule missed"}: {m.failed.join("; ")}</span></li>))}
        </ol></>}
    </div>);
}

/** Task #659 (F27): the words when the search finds nobody on the list. */
export const noMatch = (q: string) => `No company on this list matches “${q}”.`;

/** Task #659 (SPEC 4, phone below 640 px): an All-rounders list as cards in place of the table; the first ten, then "Show all NN". */
export const AR_CARDS_FIRST = 10;
function ArCards({ rows, id, first }: { rows: PresetRow[]; id: string; first: number }) {
  const [all, setAll] = useState(false);
  const shownRows = all ? rows : rows.slice(0, AR_CARDS_FIRST);
  return (
    <div className="fl-arcards" aria-label="Companies on this screen">
      <ol>{shownRows.map((r, i) => {
        const cap = capBucket(typeof r.market_cap === "number" ? r.market_cap : null)?.label ?? null, ind = typeof r.cls_industry === "string" ? r.cls_industry : null;
        const f = arFund(r, id), st = setupsText(r.ar_setups), on = onText(r.ar_on, r.ar_on_lines), hi = fromHighText(r.pct_from_high), six = typeof r.ret_6m === "number" ? r.ret_6m : null;
        return (
          <li key={r.symbol} className="fl-arcard">
            <span className="fl-arc-h"><span className="fl-arc-n">{first + i + 1}</span><Link to={`/stocks/${encodeURIComponent(r.symbol)}`}><b title={codeNote(r)}>{titleOf(r)}</b></Link>{prismBadgeOf(r)}</span>
            <small className="fl-arc-s">{[cap, ind].filter(Boolean).join(" · ") || MINUS}</small>
            <span className="fl-arc-k"><span><small>6 months</small>{six == null ? MINUS : <span className={"psx3-ret " + (six > 0.05 ? "up" : six < -0.05 ? "dn" : "flat")}>{signed(six)}%</span>}</span>
              <span><small>From high</small>{hi ?? MINUS}</span><span><small>On how many</small>{on ? on[0] : MINUS}</span></span>
            <small className="fl-arc-l">{[f ? f.filter(Boolean).join(" · ") : null, st].filter(Boolean).join(" · ") || MINUS}</small>
          </li>);
      })}</ol>
      {!all && rows.length > AR_CARDS_FIRST && <button type="button" className="btn fl-arc-all" onClick={() => setAll(true)}>Show all {nf(rows.length, 0)}</button>}
    </div>);
}

/** Task #659 (faults 62, N4): true below 641 px, kept up to date (the cards replace the table there; the CSS hides the table). */
export const NARROW = "(max-width: 640px)";
export function useNarrow(): boolean {
  const q = () => { try { return typeof window !== "undefined" && typeof window.matchMedia === "function" && window.matchMedia(NARROW).matches; } catch { return false; } };
  const [on, setOn] = useState(q);
  useEffect(() => {
    if (typeof window === "undefined" || typeof window.matchMedia !== "function") return;
    const m = window.matchMedia(NARROW), f = () => setOn(m.matches);
    m.addEventListener?.("change", f); return () => m.removeEventListener?.("change", f);
  }, []);
  return on;
}
/** Task #659 (faults 62, N4): every list as cards on a phone, in place of the wide table (the reference p01): "1 · Name" with the Prism badge, the code, size
 *  and industry, then Close, Day and Since added, then the two trend words. The table stays for wider screens. */
export function ListCards({ rows, first, listDay }: { rows: PresetRow[]; first: number; listDay: string | null }) {
  const pct = (v: unknown) => (typeof v === "number" && Number.isFinite(v) ? <span className={"psx3-ret " + (v > 0.05 ? "up" : v < -0.05 ? "dn" : "flat")}>{signed(v)}%</span> : MINUS);
  return (
    <div className="fl-arcards fl-lcards" aria-label="Companies on this screen">
      <ol>{rows.map((r, i) => {
        const cap = capBucket(typeof r.market_cap === "number" ? r.market_cap : null)?.label ?? null, ind = typeof r.cls_industry === "string" ? r.cls_industry : typeof r.industry === "string" ? r.industry : null;
        const since = typeof r.since_added_pct === "number" ? r.since_added_pct : typeof r.since === "number" ? r.since : null;
        const today = typeof r.added_on === "string" && r.added_on === listDay && r.added_baseline !== true;
        const st = trendWord(typeof r.prism_st_score === "number" ? r.prism_st_score : null), lt = trendWord(typeof r.prism_lt_score === "number" ? r.prism_lt_score : null);
        const left = leftOn(r);
        return (
          <li key={r.symbol} className="fl-arcard">
            <span className="fl-arc-h"><span className="fl-arc-n">{typeof r.rank === "number" ? r.rank : first + i + 1}</span><Link to={`/stocks/${encodeURIComponent(r.symbol)}`}><b title={codeNote(r)}>{shownName(r)}</b></Link>{prismBadgeOf(r)}</span>
            <small className="fl-arc-s">{[codeText(r), cap, ind].filter(Boolean).join(" · ")}</small>
            <span className="fl-arc-k"><span><small>Close</small>{typeof r.price === "number" ? `₹${nf(r.price, 2)}` : MINUS}</span><span><small>Day</small>{pct(r.ret_1d)}</span>
              <span><small>Since added</small>{today ? "Added today" : since == null && heldNote(r.since_added_note) ? <span className="fl-unchk">{HELD_WORD}</span> : pct(since)}{left && <small className="fl-lefton">{left}</small>}</span>
              {/* #660 P6: a list in the order of its Rank score shows that score on every card, or it looks unsorted beside the Prism scores */}
              {typeof r.rank_score === "number" && <span className="fl-rk"><small>Rank score</small>{p1(r.rank_score)}</span>}</span>
            {(st || lt) && <small className="fl-arc-l">Short term: {st ?? MINUS} · Long term: {lt ?? MINUS}</small>}
          </li>);
      })}</ol>
    </div>);
}

/** P2: the header. The eyebrow names the page and the group; a screen in a featured group has the shining crown before its name. */
function Frame({ route, name, cardText, children, how, tools, meta, ason, parts }: { route: PresetRoute; name: string; cardText?: string; children: ReactNode; how?: string[]; /** task #325: the view switch, in the screen header */ tools?: ReactNode;
  /** task #659 (SPEC 4): an All-rounders screen's three parts, in its i note */ parts?: ScreenPart[];
  /** task #504 (S14): the "List as on" line under the title, given the eyebrow to start it */ meta?: (eyebrow: ReactNode) => ReactNode; /** task #504 (S14): Top gainers' "As on" note, in the title's i */ ason?: string }) {
  const group = route.groups.find((g) => g.presets.some((p) => p.id === route.id));
  const card = group?.presets.find((p) => p.id === route.id);
  const eyebrow = <span className="psx-eyebrow">{`Advanced · ${capFirst(group?.name ?? "Prebuilt screen")}`}</span>;
  const pts = parts ?? card?.parts ?? [];
  const note = !!(cardText || card?.about || how?.length || ason || pts.length);
  return (
    <section className="psx-screen card" aria-label={`Prebuilt screen: ${name}`}>
      <header className="psx-top psx3-top">
        <div className="psx-tt">{!meta && eyebrow}
          {/* task #325 (file 25, section 1 row 8): the description and "How this screen works" sit behind the i beside the name: one line less in every header */}
          <h2>{name}{card?.isNew && <span className="psx3-new fl-hnew">New</span>}{note && <PsxInfo label={name} text={<ScreenNote text={cardText} about={card?.about ?? null} how={how ?? []} ason={ason} parts={pts} />} />}</h2>
          {meta?.(eyebrow)}</div>
        <div className="psx-act">{tools}<button type="button" className="btn fl-clear" onClick={route.clear}>Clear screen</button></div>
      </header>
      {children}
    </section>);
}
/** Task #325 (file 25, section 1 row 5): a screen's options in one line, each description behind an i button (they were two lines under every option, 240 px
 *  on Emerging tech). Emerging tech's sub-themes are one group, with their counts on this list and one i for the group. Task #555 (A7): no "Options" label;
 *  in a list with a toolbar the options that are not sub-themes sit in the toolbar (OptChips) and this line keeps the sub-themes. */
export function ScreenOptions({ chips, on, toggle, counts }: { chips: PresetChip[]; on: string[]; toggle: (id: string) => void; counts?: Record<string, number> }) {
  const subs = chips.filter((c) => c.sub), rest = chips.filter((c) => !c.sub);
  const bySize = [...subs].sort((a, b) => (counts?.[b.label] ?? 0) - (counts?.[a.label] ?? 0));
  return (
    <div className="psx-opts" role="group" aria-label="Screen options">
      {subs.length > 0 && <><span className="psx-optk">Sub-theme</span><span className="psx-optrow" role="presentation">{bySize.map((c) => <OptChip key={c.id} c={c} on={on} toggle={toggle} n={counts?.[c.label]} />)}</span>
        <PsxInfo label="Sub-themes" text="Pick one or several sub-themes to see only those companies. With none picked, every sub-theme is listed." />
        {rest.length > 0 && <span className="psx-optsep" aria-hidden="true" />}</>}
      <OptChips chips={rest} on={on} toggle={toggle} />
    </div>);
}
function OptChip({ c, on, toggle, n }: { c: PresetChip; on: string[]; toggle: (id: string) => void; n?: number }) {
  const pressed = on.includes(c.id);
  return <button type="button" className={"fgx-chip psx-chip" + (pressed ? " is-on" : "")} aria-pressed={pressed} onClick={() => toggle(c.id)}>
    {pressed && <i aria-hidden="true">&#10003;</i>}{c.label}{n != null && n > 0 && <small className="psx-chipn">{nf(n, 0)}</small>}</button>;
}
/** Task #555 (A7): the options that are not sub-themes (Include provisional, Top 10 only…), each with its i. */
export function OptChips({ chips, on, toggle }: { chips: PresetChip[]; on: string[]; toggle: (id: string) => void }) {
  return <>{chips.map((c) => <span key={c.id} className="psx-opt1"><OptChip c={c} on={on} toggle={toggle} />{c.description && <PsxInfo label={c.label} text={c.description} />}</span>)}</>;
}

/** Task #325 (file 25, section 1 row 8): the i beside a screen's name: what the screen lists, what a new screen shows and how to use it, and how it works. */
export function ScreenNote({ text, about, how, ason, parts = [] }: { text?: string; about: ScreenAbout | null; how: string[]; ason?: string; parts?: ScreenPart[] }) {
  return (
    <span className="psx3-about">
      {text && <><b>What it lists</b><span>{oneTerm(text)}</span></>}
      {parts.map((x) => <Fragment key={x.n}><b>{x.title}</b><span>{x.text}</span></Fragment>)}
      {about && <><b>What it shows</b><span>{about.shows}</span><b>How to use it</b><span role="list">{about.use.map((u) => <span role="listitem" key={u}>{u}</span>)}</span></>}
      {how.length > 0 && <><b>How this screen works</b><span role="list">{how.map((h) => <span role="listitem" key={h}>{oneTerm(h)}</span>)}</span></>}
      {ason && <><b>As on</b><span>{ason}</span></>}
    </span>);
}
/** Task #243 (pack v4, i notes): what a new screen shows, then three points on how to use it. Spans only: it sits inside the heading's popover. */
export function AboutNote({ a }: { a: ScreenAbout }) {
  return (
    <span className="psx3-about">
      <b>What it shows</b><span>{a.shows}</span>
      <b>How to use it</b>
      <span role="list">{a.use.map((u) => <span role="listitem" key={u}>{u}</span>)}</span>
    </span>);
}
/** Task #659 (fault 50): "12 pass · new list" while it is new; after that "0 pass · saved since 11 Dec", the day its record began. */
export function arListText(d: Pick<PresetDetail, "listText" | "count" | "list">, sessions: Pick<HistorySession, "date" | "saved">[]): string {
  const n = `${nf(d.count, 0)} pass`, saved = sessions.filter((s) => s.saved !== false).map((s) => s.date).sort(), first = d.list?.first ?? saved[0];
  if (/new list/.test(d.listText ?? "")) return saved.length > NEW_LISTS && first ? `${n} · saved since ${day(first)}` : (d.listText as string);
  return first ? `${n} · saved since ${day(first)}` : n;
}
const NEW_LISTS = 10;      // two weeks of closes
const Disclaimer = ({ text }: { text?: string }) => <p className="psx-disc" role="note">{text || DISCLAIMER}</p>;

/** Task #555 (A8): the Columns panel of a list: what the table shows, then one check box per column the list can show, by the group it joins. */
export function columnSections(cols: PresetColumn[], sc: ScreenCols, set: (f: (c: ScreenCols) => ScreenCols) => void, own: string[],
  latest: { on: boolean; set: (on: boolean) => void; day: string } | null, setPillars?: (open: boolean) => void): ColSection[] {
  const has = (o: OptDef) => o.k === "spark" || o.k === "sec" || (o.k === "pchg" ? cols.some((c) => groupOf(c) === "score") : o.k === "also" ? cols.some((c) => groupOf(c) === "list") : cols.some((c) => c.key === o.key));
  const item = (o: OptDef): ColItem => ({ id: o.k, label: o.label, say: o.say, checked: sc.on.includes(o.k), own: own.includes(o.key), set: (v) => set((c) => toggleOpt(c, o.k, v)) });
  const show = (k: ShowCol, label: string, say: string): ColItem => ({ id: k, label, say, checked: sc.show[k], set: (v) => set((c) => toggleShow(c, k, v)) });
  const of = (sec: OptDef["section"]) => OPT_COLS.filter((o) => o.section === sec && has(o)).map(item);
  const tech = cols.some((c) => kindOf(c) === "tech"), fund = cols.some((c) => kindOf(c) === "fund");
  return [
    { title: "In this table", items: [
      ...(cols.some((c) => c.key === "rank_score") ? [show("rank", "Rank score", "The list is already in this order")] : []),
      ...(tech ? [show("trnum", "Trend readings", `The number, ${MINUS}100 to +100, after each trend`)] : []),
      ...(fund ? [setPillars ? { id: "fund", label: "4 fundamental pillars", say: "Growth, Valuation, Quality, Safety index", checked: sc.show.fund, set: setPillars } : show("fund", "4 fundamental pillars", "Growth, Valuation, Quality, Safety index")] : []),
      ...(tech ? [show("tech", "Short and long-term trend", "Which way the price has been moving")] : [])] },
    { title: "FinLit Prism", items: of("prism") },
    { title: "Sector reading", items: of("sector") },
    { title: "On this list", items: of("list") },
    { title: "Price and returns", items: [...of("price"), ...(latest ? [{ id: "latest", label: `Latest price (${latest.day})`, say: "The price on the latest list, beside the price on this one", checked: latest.on, set: latest.set }] : [])] },
  ];
}

/** The screen named in the address. `route` is the shared route state (list, chips, choose, clear). */
/** Task #621 (pack 01): `track` adds the Track record and Changes views after Table · List + chart · Charts (switch p1_track, passed by the
 *  Advanced stock screener's page); without it the screen is exactly as before. */
export function ScreenView({ route, track = false }: { route: PresetRoute; track?: boolean }) {
  const { id, preset, chips, list } = route;
  const { upgrade, has, toast } = useUI();
  const nav = useNavigate(), { search } = useLocation();
  useWatchlist();
  const plan = PLAN_OF[route.tab], planLabel = gateTag(plan);
  const unknown = list.isSuccess && !preset;
  const blocked = preset?.status === "blocked", lockedList = !!preset?.locked;
  const pageKey = `${id}|${[...chips].sort().join(",")}`;
  // task #659 (F29): the link keeps the screen, the view, the date, the filters, the sort and the page; Back and refresh read them again
  const [params, setParams] = useSearchParams();
  const [start] = useState(() => ({ bar: barFromParams(params), sort: sortFromParams(params), page: pageFromParams(params), view: params.get("view"), asOn: params.get("as_on") }));
  const [pg, setPg] = useState(() => ({ key: pageKey, offset: (start.page - 1) * PAGE_SIZE }));
  const offset = pg.key === pageKey ? pg.offset : 0;                      // a new screen or a new option starts at the first 25
  const [asOn, setAsOnDay] = useAsOn();
  const [bar, setBarState] = useState<BarFilter>(start.bar);
  const [picked, setPicked] = useState<string[]>([]);
  const [sort, setSortState] = useState<SortState>(start.sort);
  const groupId = route.groups.find((g) => g.presets.some((p) => p.id === id))?.id ?? null;
  const [sc, setSc, resetSc, scChanged] = useScreenCols(id), [latestOn, setLatestOn] = useState(false);   // task #659 (C18): each screen keeps its own columns, kept for the next visit
  const [pillarChoice, setPillarChoice] = usePillars();                 // task #659 (C14): the 4 pillars' fold, one choice kept across screens
  const [view, setViewState] = useState<ScreenViewMode>(() => (start.view === "table" || start.view === "list" || start.view === "charts" ? start.view : readScreenView())), [cardPage, setCardPage] = useState(0);
  const [perRow, setPerRow] = useState<2 | 3 | 4>(3), [period, setPeriod] = useState<"3M" | "6M">("6M"), [pick, setPick] = useState<string | null>(null);
  const setView = (v: ScreenViewMode) => { setViewState(v); saveScreenView(v); setP1(null); };
  // task #621: Track record or Changes, kept apart from the site's remembered view. Task #616 (pack 12): ?view=changes (the dashboard's followed lists) opens Changes
  const [p1, setP1] = useState<TrackView | null>(() => { const v = new URLSearchParams(search).get("view"); return v === "changes" || v === "track" ? v : null; });
  const [expand, setExpand] = useState(false), [every, setEvery] = useState(true), [leftMode, setLeftMode] = useState<LeftMode>("on");
  const [theme, setTheme] = useState<string | null>(null);
  const [chart, setChart] = useState<PanelRow | null>(null);
  const top = useRef<HTMLDivElement>(null);
  // F29: another screen starts with its own filters and order (the first render keeps what the link carried)
  const seen = useRef(id);
  useEffect(() => { if (seen.current === id) return; seen.current = id; setBarState(NO_BAR); setSortState(null); setPicked([]); }, [id]);
  useEffect(() => { if (start.asOn && /^\d{4}-\d{2}-\d{2}$/.test(start.asOn)) setAsOnDay(start.asOn); }, []);   // eslint-disable-line react-hooks/exhaustive-deps
  const pageNo = Math.floor(offset / PAGE_SIZE) + 1, viewWord = p1 ?? (view === "table" ? null : view);
  useEffect(() => {
    if (!id) return;
    setParams((prev) => { const n = stateParams(prev, { bar, view: viewWord, asOn, sort, page: pageNo }); return n.toString() === prev.toString() ? prev : n; }, { replace: true });
  }, [id, bar, viewWord, asOn, sort, pageNo, setParams]);
  // task #659 (fault 15): the list is asked for together with the menu of screens, not after it (a locked list answers 403 and shows the lock)
  const enabled = !!id && !unknown && !blocked && !lockedList;
  const [fOpen, setFOpen] = useState(false);       // fault 64: the phone keeps one Filters button
  const narrow = useNarrow();                         // faults 62, N4: the cards are built on a phone only
  const figs = useMemo(() => sc.figs ?? [], [sc.figs]);      // task #660 (09-s11): the figures added in Columns › Any figure
  const q = usePresetDetail(id, chips, enabled, offset, asOn, bar, figs);
  const hist = usePresetHistory(id, chips, enabled && preset?.kind !== "themes");
  const gainers = preset?.kind === "gainers";
  const leftQ = usePresetLeft(id, chips, enabled && preset?.kind !== "themes" && !gainers, asOn, leftMode);
  const d = q.data, err = q.error;
  // task #659 (C17): a sort covers the whole list, not only the 25 shown: the list is read whole (one call, as Expand does) and paged here
  const longList = !!d && (d.available ?? d.count) > (d.pageSize ?? PAGE_SIZE);
  // N6: Charts pages the whole list. 29 Dec 2026: the very-low-base order is the server's (every page, one numbering); page 1 alone was read whole and put
  // its seven last, so the table began at number 8 and no page showed the seven
  const sortAll = (!!sort || (view === "charts" && !p1)) && longList;
  const groupName = route.groups.find((g) => g.id === groupId)?.name ?? null, allRounder = isAllRounder(id) || groupName === AR_GROUP;
  // P10: every row that passes the filters, every column, on one page
  const fullQ = useQuery<PresetDetail, ApiError>({ queryKey: ["preset-full", id, [...chips].sort().join(","), asOn, JSON.stringify(bar), figs.join(",")], enabled: (expand || sortAll || (allRounder && longList)) && !!id, staleTime: 300_000,
    queryFn: async () => liftMeta(await apiGet<PresetDetail>(detailPath(id!, chips, 0, 2000, asOn, bar, figs))) });
  const resetPage = () => setPg({ key: pageKey, offset: 0 });
  const setBar = (b: BarFilter) => { setBarState(b); resetPage(); };
  const setAsOn = (x: string | null) => { setAsOnDay(x); setPicked([]); resetPage(); };          // P3.6: the whole screen changes with the date; the selection is cleared
  const setSort = (k: string, first: 1 | -1) => setSortState((s) => nextSortState(s, k, first));
  const goTo = (o: number) => { setPg({ key: pageKey, offset: Math.max(0, o) }); window.setTimeout(() => top.current?.scrollIntoView?.({ block: "start" }), 0); };
  const themes = d?.themes ?? [];
  const activeTheme = themes.find((t) => t.industry === theme) ?? null;
  const past = !!d?.list && d.list.date !== d.list.latest;
  const allCols = useMemo(() => (d?.columns ?? []).filter((c) => !["symbol", "name", "stock", "badges", "rank", "position"].includes(c.key)), [d]);
  const banded = allCols.some((c) => c.band);       // every list of both pages has the bands; Top gainers and the theme view keep their own layout
  // S19: Top gainers and the theme view have no Columns menu; their Market cap goes too, as the company line says the size (the expanded view keeps it)
  // task #555 (A8): a Sectors list's sector columns are its own (ticked and greyed in the panel); the new Sectors screen names its own two
  const ownSector = useMemo(() => (Array.isArray(d?.ownSector) ? d.ownSector : groupId === "sectors" ? SECTOR_KEYS : []), [d, groupId]);
  const pil = pillarsOpen(pillarChoice, id), scx = useMemo<ScreenCols>(() => ({ ...sc, show: { ...sc.show, fund: pil } }), [sc, pil]);
  const defCols = useMemo(() => screenDefaults(allCols, id, groupName), [allCols, id, groupName]);
  const shown = useMemo(() => (banded ? listColumns(defCols, scx, { past, latest: latestOn, own: ownSector }) : gainersColumns(allCols.filter((c) => !HIDDEN.has(c.key) && c.key !== "market_cap"))), [defCols, allCols, scx, past, latestOn, ownSector, banded]);
  const whole = sortAll && fullQ.data ? fullQ.data.rows : null;
  const sorted = useMemo(() => { const xs = sortPresetRows(rowsForTheme(withOwnFields(whole ?? d?.rows ?? [], d?.id ?? null), activeTheme), sort);
    return sort || !basesLast(d) ? xs : lowBaseLast(xs); }, [d, whole, activeTheme, sort]);
  // SPEC-all-rounders 4: under 640 px the cards show the first ten, then "Show all NN" opens the whole list (read once, like the summary strip)
  const cardRows = useMemo(() => (!allRounder || !fullQ.data ? null : whole ? sorted : sortPresetRows(withOwnFields(fullQ.data.rows, d?.id ?? null), sort)), [allRounder, whole, sorted, fullQ.data, d, sort]);
  const rows = useMemo(() => (whole ? sorted.slice(offset, offset + (d?.pageSize ?? PAGE_SIZE)) : sorted), [whole, sorted, offset, d]);
  const empty = useMemo(() => new Set(emptyColumns(shown, rows)), [shown, rows]);
  const CARDS = 12;
  const wallAll = view === "charts" ? (whole ? sorted : rows) : [];      // task #659 (N6): one pager over the whole list, 12 charts a page
  const wallRows = wallAll.slice(cardPage * CARDS, cardPage * CARDS + CARDS);
  const priceSyms = view === "charts" ? wallRows.map((r) => r.symbol) : view === "table" && sc.on.includes("spark") ? rows.map((r) => r.symbol) : [];   // S19: no prices call for a column that is off
  const prices = useScreenPrices(d?.id ?? null, priceSyms, view === "charts" ? period : "3M", !!d && banded);
  const ownCol = allCols.find((c) => c.band === "This screen" && c.format !== "text") ?? null;      // a figure, not a word (Emerging tech's sub-theme would squeeze the list)      // the screen's own first figure, on the list and the cards
  useEffect(() => { setCardPage(0); }, [pageKey, bar, sort]);
  const name = d?.name ?? preset?.name ?? "";                   // L13: never the raw screen id while loading
  const openRow = useCallback((r: PresetRow): PanelRow => ({ symbol: r.symbol, name: r.name, sector: industryOf(r) || undefined, price: r.price as number | undefined, facts: r.facts as PanelRow["facts"], draw: r.draw as PanelRow["draw"], screen: d?.id,
    // task #394 (file 37): the list's day, the row's official close of it (price_on) and the day of its figures (factsAsOf, when the server sends it)
    listDay: d?.asOf ? String(d.asOf).slice(0, 10) : null, priceOn: typeof r.price_on === "number" ? r.price_on : null,
    factsAsOf: typeof r.factsAsOf === "string" ? r.factsAsOf : d?.factsAsOf ?? null,
    disc: d?.discover ? { placed: r.disc_placed !== false, stage: r.disc_stage as string | null, themes: r.disc_themes as string[] | undefined, ev: r.disc_ev as PanelDisc["ev"], latest: r.disc_latest as DiscLatest | null } : null }), [d]);
  const step = (dir: 1 | -1) => { const i = rows.findIndex((r) => r.symbol === chart?.symbol), n = rows[i + dir]; if (i >= 0 && n) setChart(openRow(n)); };
  const maxCompare = has("gold") ? 4 : 2;
  const addPicked = () => { watchMany({ has, upgrade, toast }, watch, picked); };

  if (unknown) return (
    <section className="psx-screen card" aria-label="Prebuilt screen not found"><div className="psx-state"><h2>We could not find that screen</h2><p>There is no prebuilt screen called “{id}”. It may have been renamed or removed. Pick one from the list, or go back to the filters.</p>
      <button type="button" className="btn primary" onClick={route.clear}>Clear screen</button></div></section>);
  if (preset && blocked) return (
    <Frame route={route} name={preset.name} cardText={preset.cardText}><div className="psx-state"><h2>Coming soon</h2><p>{preset.blockedReason || "Coming soon: this screen needs data we do not hold yet."}</p></div><Disclaimer /></Frame>);
  if (lockedList || (err instanceof ApiError && err.status === 403)) return (
    <Frame route={route} name={name} cardText={preset?.cardText}><div className="pl-one"><PlanLock tier={plan} title={`This screen is part of ${planLabel}`} why={`Prebuilt screens on this page are part of ${partOf(plan)}.`}>{preset?.cardText ?? "Prebuilt screens narrow the whole market with ready-made rules."} The list of companies that pass is part of the plan.</PlanLock></div><Disclaimer /></Frame>);
  if (err instanceof ApiError && err.status === 404 && err.body.status === "no_history") return (
    <Frame route={route} name={name} cardText={preset?.cardText}>
      <div className="psx-state" role="status"><h2>{asOn ? "Nothing is stored for that day" : gainers ? "No company has joined a list yet" : "No list is stored yet"}</h2>
        <p>{gainers ? (asOn ? `No Top gainers are stored for the close of ${day(asOn)}. Pick another date, or go back to the latest close.` : GAINERS_EMPTY)
          : `This screen has no stored list for ${asOn ? day(asOn) : "that day"}. Lists have been stored since 11 Nov 2026.`}</p>
        {asOn && <button type="button" className="btn" onClick={() => setAsOn(null)}>Back to the latest list</button>}
        <button type="button" className="fgx-link" onClick={route.clear}>Back to the screens</button></div><Disclaimer /></Frame>);
  if (err instanceof ApiError && err.status === 404) return (
    <section className="psx-screen card" aria-label="Prebuilt screen not found"><div className="psx-state"><h2>We could not find that screen</h2><p>There is no prebuilt screen called “{id}”. Pick one from the list, or go back to the filters.</p>
      <button type="button" className="btn primary" onClick={route.clear}>Clear screen</button></div></section>);
  if (err && !d) return (
    <Frame route={route} name={name} cardText={preset?.cardText}><div className="psx-state" role="alert"><h2>This screen is unavailable right now</h2><p>Please try again in a moment.</p>
      <button type="button" className="btn" onClick={() => q.refetch()}>Try again</button></div><Disclaimer /></Frame>);

  const paged = !!d && d.pageSize != null && (d.available ?? d.count) > d.pageSize;
  const range = d ? pageRange(d) : null;
  const how = d?.howItWorks?.length ? d.howItWorks : preset?.howItWorks ?? [];
  const onDay = day(d?.list?.date ?? d?.asOn ?? d?.asOf ?? null), latestDay = day(d?.list?.latest ?? null);
  const newDay = d?.list?.prev ? d.list.date : null;
  const sessions = hist.data?.sessions ?? [];
  const dated = !gainers && sessions.length > 0;           // a screen with saved lists: "List as on" under the title (task #504, S14)
  const emptyNames = shown.filter((c) => empty.has(c.key)).map((c) => c.label);
  const fullCols = every ? listColumns(allCols, sc, { every: true, past, latest: past, own: ownSector }) : shown;
  const names = Object.fromEntries(route.groups.flatMap((g) => g.presets.map((p) => [p.id, p.name] as const)));
  const subChips = preset?.chips.filter((c) => c.sub) ?? [], restChips = preset?.chips.filter((c) => !c.sub) ?? [];
  const restInBar = d ? banded : preset?.kind !== "themes" && !gainers;   // A7: Include provisional and the other options join the toolbar
  const stripChips = restInBar ? subChips : preset?.chips ?? [];
  const sections = banded ? columnSections(allCols, scx, setSc, ownSector, past ? { on: latestOn, set: setLatestOn, day: latestDay } : null, setPillarChoice) : [];
  const added = banded ? sections.slice(1).flatMap((x) => x.items).filter((x) => !x.own && x.checked).length : 0;
  const dates = d?.dataDates, sectorsScreen = groupId === "sectors";
  const nOn = barCount(bar);
  const p1On = track && banded && !gainers && preset?.kind !== "themes" && !!d && !!id ? p1 : null;
  const tableProps = { d: d!, sort, setSort, onDay, latest: latestDay, picked, setPicked, openChart: (r: PresetRow) => setChart(openRow(r)), chartOn: chart?.symbol, newDay, empty, trnum: sc.show.trnum, names } as const;
  // D20: the list's key column (and the Charts card's 4th figure): the screen's own number, with its short second line
  const key: KeySpec | null = d && banded ? keySpec(d, preset ?? null, (r, c) => (PRISM_KEYS.has(c.key) ? prismBadgeOf(r) : null) ?? <CellValue v={r[c.key]} f={c.format} k={c.key} />) : null;
  const q0 = bar.q.trim(), onlySearch = !!q0 && barCount({ ...bar, q: "" }) === 0;
  const arStrip = allRounder && d ? arSummary(withOwnFields(fullQ.data?.rows ?? d.rows, d.id)) : null;     // SPEC 4: the summary strip counts the whole list
  return (
    <Frame route={route} name={name} cardText={d?.cardText ?? preset?.cardText} how={how} ason={gainers && sessions.length > 0 ? INFO_ASON_GAINERS : undefined} parts={d?.parts ?? preset?.parts ?? undefined}
      meta={dated ? (eyebrow) => <DateBar sessions={sessions} asOn={asOn} setAsOn={setAsOn} list={allRounder ? null : d?.list ?? null} eyebrow={eyebrow} match={nOn > 0 && d ? matchText(d) : null} /> : undefined}
      tools={banded ? <span className={"psx3-seg2 psx-views" + (track && !gainers && preset?.kind !== "themes" ? " p1-views" : "")} role="group" aria-label="View">{([["table", "Table"], ["list", "List + chart"], ["charts", "Charts"]] as const).map(([v, l]) =>
        <button key={v} type="button" aria-pressed={!p1On && view === v} onClick={() => setView(v)}>{l}</button>)}
        {track && !gainers && preset?.kind !== "themes" && ([["track", "Track record"], ["changes", "Changes"]] as const).map(([v, l]) =>
          <button key={v} type="button" aria-pressed={p1On === v} onClick={() => setP1(v)}><span className="p1-root" data-p1="track">{l} <NewTag of="trackRecord" className="p1-new" /></span></button>)}</span> : undefined}>
      {allRounder && d && <p className="psx-meta fl-armeta"><b>{arListText(d, sessions)}</b><PsxInfo label="this list" text={AR_LIST_INFO} /></p>}
      {arStrip && d && d.count > 0 && <p className="fl-arsum" role="note"><b>{nf(arStrip.sound, 0)}</b> rated Healthy or Strong · <b>{nf(arStrip.leaders, 0)}</b> lead their peers · <b>{nf(arStrip.industries, 0)}</b> {arStrip.industries === 1 ? "industry" : "industries"}</p>}
      {d?.waiting && d.count > 0 && <p className="fl-wait" role="status">{d.waiting}</p>}{/* SPEC-all-rounders 7: the last list stays, with why it is not today's */}
      {!dated && !allRounder && (d || preset) && (      /* no saved list to pick from yet: the screen's own count and date */
        <p className="psx-meta">{d ? <><b>{nOn > 0 ? matchText(d) : themes.length > 0 ? `${nf(themes.length, 0)} ${themes.length === 1 ? "theme" : "themes"}` : gainers ? `${nf(d.count, 0)} ${d.count === 1 ? "company" : "companies"}` : d.topCount ? `${nf(d.count, 0)} pass · The top ${d.topCount} first` : d.listText || `${nf(d.count, 0)} match`}</b>
          {!gainers && !d.listText && !d.topCount && !paged && d.shown !== d.count && <span>showing {nf(d.shown, 0)}</span>}
          {d.asOf && <span>{asOfText(d.asOf)}</span>}{d.priceDay && d.asOf && d.priceDay > d.asOf.slice(0, 10) && <span>price and day change: latest, {day(d.priceDay)}</span>}</>
          : preset?.count != null ? <><b>{preset.listText || `${nf(preset.count, 0)} match`}</b>{preset.asOf && <span>{asOfText(preset.asOf)}</span>}</> : null}</p>)}
      {/* task #555 (A7): the "in brief" strip goes; the line keeps the sub-themes (and the options of a list with no toolbar) */}
      {stripChips.length > 0 && <div className="psx3-strip">
        <ScreenOptions chips={stripChips} on={chips} toggle={route.toggleChip} counts={d?.subCounts} /></div>}
      {p1On && d && <P1Track view={p1On} id={d.id} chips={chips} name={name} hasTop={!!d.topCount} />}
      {!p1On && d && d.count > 0 && (banded || d.facets) && (
        <div className={"psx3-tools" + (fOpen ? " fl-fopen" : "")} role="toolbar" aria-label="Filter and view this screen">
          <input className="psx3-q" type="search" value={bar.q} onChange={(e) => setBar({ ...bar, q: e.target.value })} placeholder="Search company or sector" aria-label="Search this screen" />
          <button type="button" className="psx3-ddb fl-ftog" aria-expanded={fOpen} onClick={() => setFOpen((v) => !v)}>Filters{nOn ? ` · ${nOn}` : ""}</button>
          <span className="fl-fm"><FilterMenus d={d} f={{ bar, set: setBar }} onAddRule={route.clear} /></span>
          {banded && <span className="psx3-tr">
            {restInBar && <OptChips chips={restChips} on={chips} toggle={route.toggleChip} />}
            <button type="button" className="psx3-ddb" onClick={() => setExpand(true)} title="The whole list over the window"><Icon name="expand" /> Expand</button>
            {!allRounder && <ColumnsButton sections={sections} added={added + figs.length} onReset={resetSc} changed={scChanged}
              extra={<FigurePicker chosen={figs} set={(k, on) => setSc((c) => toggleFig(c, k, on))} />} />}
          </span>}
        </div>)}
      {!p1On && !!d?.count && (banded || d?.facets) && <FilterChips f={{ bar, set: setBar }} once />}
      {!p1On && !!d?.industryBoard?.length && <IndustryBoard board={d.industryBoard} on={bar.ind?.slug ?? null}
        onPick={(c) => setBar({ ...bar, ind: !c.slug || bar.ind?.slug === c.slug ? null : { slug: c.slug, name: c.name } })} />}
      {!p1On && sectorsScreen && dates && <p className="psx3-dates" role="note">Data as of: prices and scores {day(dates.prices)}{dates.setups ? ` · Setups and Chart patterns lists ${day(dates.setups)}` : ""}
        {dates.sectors ? ` · Sector Pulse ${day(dates.sectors)}` : " · Sector Pulse not loaded"}{dates.rotation ? ` · Sector Rotation ${day(dates.rotation)}` : ""}</p>}
      {!p1On && (d?.heading || !!d?.notes?.length || emptyNames.length > 0 || (past && typeof d?.benchSincePct === "number")) && (
        <div className="psx-notes" role="note">
          {d?.heading && <p>{oneTerm(d.heading)}</p>}
          {d?.notes?.map((n) => <p key={n}>{oneTerm(n)}</p>)}
          {emptyNames.length > 0 && <p>Not saved for {onDay}: {emptyNames.join(", ")}. The columns stay; their cells are hatched.</p>}
          {past && typeof d?.benchSincePct === "number" && <p>Since the {onDay} list, NIFTY 500 has moved {signed(d.benchSincePct)}% to {latestDay}.</p>}
        </div>)}
      {!p1On && themes.length > 0 && <ThemeCards themes={themes} on={theme} onPick={(i) => setTheme((t) => (t === i ? null : i))} />}
      {!p1On && <div ref={top} className={"psx-res" + (q.isFetching && d ? " is-busy" : "")} aria-busy={q.isFetching}>
        {!d ? <LoadingRows />
          : d.count === 0 || (!d.rows.length && !nOn) ? <Misses d={d} past={sessions} pick={dated ? setAsOn : undefined} />
          : !rows.length ? (onlySearch ? <p className="psx-filt" role="status">{noMatch(q0)} <button type="button" className="fgx-link" onClick={() => setBar(NO_BAR)}>Clear search</button></p>
            : <p className="psx-filt" role="status">No company on this list passes the filters that are on. <button type="button" className="fgx-link" onClick={() => setBar(NO_BAR)}>Clear all</button></p>)
          : <>
            {activeTheme && <p className="psx-filt" role="status">Showing the leaders of {activeTheme.industry}. <button type="button" className="fgx-link" onClick={() => setTheme(null)}>Show all</button></p>}
            <p className="sr" role="status" aria-live="polite">{rows.length} {rows.length === 1 ? "company" : "companies"} shown.</p>
            {view === "charts" && banded ? <>
              <div className="psx-wallbar" role="group" aria-label="Chart wall">
                <span className="psx3-seg2 fl-perrow" role="group" aria-label="Charts a row">{([2, 3, 4] as const).map((n) => <button key={n} type="button" aria-pressed={perRow === n} onClick={() => setPerRow(n)}>{n} a row</button>)}</span>
                <span className="psx3-seg2" role="group" aria-label="Period">{(["3M", "6M"] as const).map((x) => <button key={x} type="button" aria-pressed={period === x} onClick={() => setPeriod(x)}>{x === "3M" ? "3 months" : "6 months"}</button>)}</span>
                <span className="psx-wallc">{nf(cardPage * CARDS + 1, 0)}–{nf(Math.min(wallAll.length, cardPage * CARDS + CARDS), 0)} of {nf(wallAll.length, 0)}
                  {prices.data && <> · {nf(wallRows.filter((r) => prices.data?.[r.symbol]).length, 0)} of {nf(wallRows.length, 0)} have a chart</>}</span></div>
              <ChartCards perRow={perRow} series={prices.data} loading={prices.isLoading} onOpen={(r) => setChart(r)}
                rows={wallRows.map((r, i) => ({ ...openRow(r), rank: typeof r.rank === "number" ? r.rank : (d.offset ?? 0) + cardPage * CARDS + i + 1, top: r.top === true, change: typeof r.ret_1d === "number" ? r.ret_1d : null, prism: typeof r.prism_final === "number" ? r.prism_final : null,
                  ret3m: typeof r.ret_3m === "number" ? r.ret_3m : null, lt: trendWord(typeof r.prism_lt_score === "number" ? r.prism_lt_score : null),
                  figure: key ? [key.header, key.value(r)] : ownCol ? ownFigure(ownCol, r) : null }))} />
              {wallAll.length > CARDS && <div className="pm-pager psx-wallpg"><button type="button" className="btn" disabled={cardPage === 0} onClick={() => setCardPage((p) => p - 1)}>Previous</button>
                <span>Page {cardPage + 1} of {Math.ceil(wallAll.length / CARDS)}</span><button type="button" className="btn" disabled={(cardPage + 1) * CARDS >= wallAll.length} onClick={() => setCardPage((p) => p + 1)}>Next</button></div>}</>
              : view === "list" && banded ? <ListChart rows={rows} pick={pick} onPick={setPick} toPanel={openRow} listDay={d.asOf ? String(d.asOf).slice(0, 10) : null} first={d.offset ?? 0} count={d.count} topCount={d.topCount}
                  figure={key ? { label: key.header, about: key.about, show: key.value, line2: key.line2 } : null} />
              : <><TableBox><Table {...tableProps} cols={shown} rows={rows} first={d.offset ?? 0} spark={banded && sc.on.includes("spark") ? prices.data ?? {} : undefined} slim /></TableBox>
                {allRounder ? <ArCards rows={cardRows ?? rows} id={d.id} first={cardRows ? 0 : d.offset ?? 0} /> : narrow ? <ListCards rows={rows} first={d.offset ?? 0} listDay={d.list?.date ?? null} /> : null}
                <HeldLine rows={rows} /></>}
            <SelectionBar n={picked.length} maxCompare={maxCompare} onCompare={() => nav(`/compare?c=${picked.join(",")}`)} onWatch={addPicked} onClear={() => setPicked([])} />
            {paged && range && view !== "charts" && <Pager d={d} range={range} busy={q.isFetching} goTo={goTo} />}
          </>}
      </div>}
      {!p1On && !gainers && preset?.kind !== "themes" && leftQ.data && <LeftDrop rows={leftQ.data.left ?? []} counts={leftQ.data.counts} asOn={asOn} latest={d?.list?.latest ?? null} first={leftQ.data.first} mode={leftMode} setMode={setLeftMode} />}
      {!p1On && d?.rankScoreNote && !!d.rows.length && <p className="psx-notes" role="note">{d.rankScoreNote}</p>}
      {allRounder && !!d?.count && <p className="psx-notes fl-arfoot" role="note">{AR_FOOTER}</p>}
      <Disclaimer text={d?.disclaimer} />
      {expand && d && (
        <ExpandLayer title={name} onClose={() => setExpand(false)} every={banded ? { on: every, set: setEvery } : undefined}
          tools={<><input className="psx3-q" type="search" value={bar.q} onChange={(e) => setBar({ ...bar, q: e.target.value })} placeholder="Search company or sector" aria-label="Search the full table" /><FilterMenus d={d} f={{ bar, set: setBar }} onAddRule={route.clear} /></>}
          line={`${past ? onDay : `Latest · ${capFirst(onDay)}`} · ${capFirst(nf(fullQ.data?.available ?? d.available ?? d.count, 0))} companies${every || !banded ? " · Every column" : ""}${nOn ? ` · ${capFirst(nOn)} ${nOn === 1 ? "filter" : "filters"} on` : ""}`}>
          {!fullQ.data ? <div className="skeleton" style={{ height: 300 }} role="status" aria-label="Loading the full table" />
            : <Table {...tableProps} cols={fullCols} rows={sort ? sortPresetRows(withOwnFields(fullQ.data.rows, d.id), sort) : basesLast(d) ? lowBaseLast(withOwnFields(fullQ.data.rows, d.id)) : withOwnFields(fullQ.data.rows, d.id)} first={0} />}
        </ExpandLayer>)}
      {chart && <ChartPanel key={chart.symbol} row={chart} onClose={() => setChart(null)} onStep={step} />}
    </Frame>);
}
