// The screen view: one prebuilt screen on the Advanced stock screener. Values come from the response only: a missing one is a dash with its reason,
// never zero, and nothing is ranked or recommended here.
// Task #243 (screeners update pack v4, 18 Nov 2026), section P: one order of parts (P1): the header (P2, a shining crown on a featured group's screens), the date
// bar (P3), the toolbar and the filters that are on (P4), the notes line, the table with three heading rows (P5), the selection bar (P6, only with a selection),
// the pager (P7), Left the list (P8, a drop-down) and the disclaimer; Expand table opens the whole list over the window (P10).
import { capBucket } from "../../../lib/capBuckets";
import { titleOf, subOf, codeNote, exchangeTag } from "../../../lib/companyLabel";
import { Fragment, useCallback, useEffect, useMemo, useRef, useState, type CSSProperties, type ReactNode } from "react";
import { useQuery } from "@tanstack/react-query";
import { ChartPanel, type PanelDisc, type PanelRow } from "../ChartPanel";
import { ChartCards, MiniChart } from "../ChartCards";
import { ListChart } from "./ListChart";
import { NO_BAR, barCount, detailPath, readScreenView, saveScreenView, useAsOn, usePresetHistory, usePresetLeft, useScreenPrices, type BarFilter, type DiscLatest, type PresetChip, type LeftMode, type ScreenAbout, type ScreenSeries, type ScreenViewMode } from "../../../lib/presets";
import { Link, useNavigate } from "react-router";
import { ApiError, apiGet } from "../../../lib/api";
import { pulseSay, pulseWord } from "../../../lib/pulseWords";
import { COLOUR, OF_CODE } from "../../../lib/pulsePack";
import { CORNER_WORD } from "../../../lib/rotation";
import { Icon } from "../../../lib/icons";
import { cr, dateIN, nf, MINUS } from "../../../lib/format";
import { useUI } from "../../../lib/ui";
import { useWatchlist, watch } from "../../../lib/watchlist";
import { trendWord } from "../../../lib/scoreScreen";
import { HScroll } from "../../HScroll";
import {
  DISCLAIMER, PAGE_SIZE, PLAN_OF, asPct, nextSortState, pageRange, rowsForTheme, sortPresetRows, usePresetDetail,
  type ColFormat, type PresetColumn, type PresetDetail, type PresetRow, type SortState, type Theme,
} from "../../../lib/presets";
import type { PresetRoute } from "./usePresetRoute";
import { PLAN_FOR_WATCHLIST } from "../../../lib/planGates";
import "../../../styles/presets.css";
import "../../../styles/advfx.css";   // task #258: the Advanced screen header fix (.psx3-hfix) and the header-row filters
import "../../../styles/psx45.css";   // task #504 (developer file 45, S13-S15): rank in the list and chart wall, the screen's header, its table
import { formatSigned, trendTone } from "../../../lib/trendTone";
import { useScreenTable } from "./screenTable";
import { CoLogo } from "../../CoLogo";
import { PrismBadge } from "../../ScoreBadge";
import { INFO, INFO_ASON_GAINERS, INFO_BAND_DISCOVER, INFO_BAND_LIST, INFO_BAND_SCREEN, INFO_BAND_SECTOR, PsxInfo } from "./PsxInfo";
import { isFeatured, Shine } from "./ScreensStrip";
import { DateBar, Dropdown, SummaryLine, ExpandLayer, FilterChips, FilterMenus, IndustryBoard, LeftDrop, Opt, SelectionBar, day } from "./ScreenParts";
// Task #542 (item 67): the Sector reading chips take Sector Pulse's colour map (lib/pulsePack COLOUR), the one map every page uses; the screener had its own,
// with Below trend red and Losing steam amber, the reverse of Sector Pulse's legend. The rotation box is named from its code (lib/rotation CORNER_WORD), so a
// list stored before the box was renamed still reads "Behind and slowing".
export const pulseInk = (code: unknown): CSSProperties | undefined => { const k = OF_CODE[String(code) as keyof typeof OF_CODE]; return k ? ({ "--pls": COLOUR[k] } as CSSProperties) : undefined; };

/** What Top gainers says while fewer than two closes are stored (task #64, D-2: the handover's words). */
export const GAINERS_EMPTY = "No company has joined a list since FinLit began storing lists on 11 Nov 2026. Top gainers fills in from the next close.";

const STATE_WORD: Record<Theme["state"], string> = { in_play: "In play", emerging: "Emerging", fading: "Losing steam", closest: "Closest to qualifying" };   // task #258: no old Pulse word on the page
const signed = (v: number, d = 1) => (v > 0 ? "+" : v < 0 ? MINUS : "") + nf(Math.abs(v), d);
const BADGE_TONE: Record<string, string> = { "prism-confirmed": "good", provisional: "warn", "loss-making": "warn", "closest to qualifying": "info", "trend not confirmed": "warn", "not rated by prism": "plain" };
export const Badge = ({ text }: { text: string }) => <span className={"psx-b psx-b-" + (BADGE_TONE[text.trim().toLowerCase()] ?? "plain")}>{text}</span>;

/** One table cell in its column's format. A missing value is a dash. */
export function CellValue({ v, f, k }: { v: unknown; f: ColFormat; k?: string }) {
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
  if (f === "score") return <ScorePill v={v} signed={!!k && /_(st|lt)_score$/.test(k)} />;
  if (f === "cr") return <>{cr(v)}</>;
  return <>{String(v)}</>;
}

/** A score as a High, Middle or Low pill: 78 and above High (green), 45 up to 78 Middle (amber), under 45 Low (red), with a 3 px bar for its level (pack P5.5).
 *  A technical view runs from -100 to +100: +20 or more High, -20 or less Low. */
export function ScorePill({ v, signed: sg = false }: { v: number; signed?: boolean }) {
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

function ThemeCards({ themes, on, onPick }: { themes: Theme[]; on: string | null; onPick: (industry: string) => void }) {
  return (
    <div className="psx-themes" role="group" aria-label="Themes. Choose one to show only its leaders.">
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
    </div>);
}

// ---------- the table (pack P5) ----------
const HIDDEN = new Set(["symbol", "name", "stock", "badges", "rank", "position", "sector", "ret_1d"]);   // shown inside the Company and Price cells, not as columns of their own
const sizeOf = (r: PresetRow) => { const m = r.market_cap; return typeof m !== "number" || !(m > 0) ? null : capBucket(m)?.short ?? null; };   // the site's one rule (lib/capBuckets.ts)
type Group = "price" | "score" | "returns" | "list" | "after" | "sector" | "discover" | "screen";
const groupOf = (c: PresetColumn): Group => {
  const b = (c.band ?? "").toLowerCase();
  return b.startsWith("price") ? "price" : b === "finlit prism" || b === "technical views" || b === "technical" ? "score" : b === "returns" ? "returns"
    : b === "on this list" ? "list" : b === "after this list" ? "after" : b === "sector reading" ? "sector" : b === "from discover" ? "discover" : "screen";
};
type Kind = "score" | "fund" | "tech";
const kindOf = (c: PresetColumn): Kind | null => groupOf(c) !== "score" ? null : c.key === "prism_final" ? "score" : /_(st|lt)_score$/.test(c.key) ? "tech" : "fund";
const TECH_KEYS = /_(st|lt)_score$/;
const runs = <T,>(xs: T[], key: (x: T) => string) => xs.reduce<{ k: string; n: number }[]>((acc, x) => { const k = key(x); if (acc.length && acc[acc.length - 1].k === k) acc[acc.length - 1].n++; else acc.push({ k, n: 1 }); return acc; }, []);

/** `sector`: the Sector reading band (task #243 round 3b, Advanced only): off by default, on when a Sectors screen opens. */
export type ColsOn = { cap: boolean; spark?: boolean; fund: boolean; tech: boolean; returns: boolean; latest: boolean; sector?: boolean };
/** Task #504 (S19): Market cap and the 3-month chart start off (the company line says the size; List + chart shows the chart at full size); both stay in Columns. */
export const COLS_DEFAULT: ColsOn = { cap: false, spark: false, fund: true, tech: true, returns: false, latest: false, sector: false };

/** Task #504 (S19): the columns that only repeat something already in the row leave the screen's table (they stay in the CSV and the "every column" view):
 *  Added (its date goes inside Since added), Prism rating and Rating status (under the Prism score) when the score is a column. */
export function tableColumns(cols: PresetColumn[]): PresetColumn[] {
  const score = cols.some((c) => c.key === "prism_final"), since = cols.some((c) => c.key === "since_added_pct");
  return cols.filter((c) => !(since && c.key === "added_on") && !(score && (c.key === "prism_label" || c.key === "prism_status")));
}
/** The word under a Prism score: the rating, and the status when it is not "Rated" ("Average · provisional"); "Rated" says nothing. */
export function scoreWord(r: PresetRow): string | null {
  const w = typeof r.prism_label === "string" && r.prism_label.trim() ? r.prism_label.trim() : null;
  const st = typeof r.prism_status === "string" && r.prism_status.trim() && !/^rated$/i.test(r.prism_status.trim()) ? r.prism_status.trim().toLowerCase().replace(/_/g, " ") : null;
  return w && st ? `${w} · ${st}` : w ?? (st ? st[0].toUpperCase() + st.slice(1) : null);
}
/** Task #542 (item 54): a row's FinLit Prism as the one score badge ("81 Strong"), with the status beside it when it is not "Rated"; null without a score. */
export function prismBadgeOf(r: PresetRow): ReactNode {
  if (typeof r.prism_final !== "number") return null;
  const st = typeof r.prism_status === "string" && r.prism_status.trim() && !/^rated$/i.test(r.prism_status.trim()) ? r.prism_status.trim().toLowerCase().replace(/_/g, " ") : null;
  return <PrismBadge score={r.prism_final} label={typeof r.prism_label === "string" ? r.prism_label : null} provisional={st === "provisional"} size="sm" />;
}
const PRISM_KEYS = new Set(["prism_final", "prism_label"]);
/** The screen's own first figure, as the list and the chart cards show it: a Prism column is the score badge under "Prism score" (task #542, items 54
 *  and 55: it read "Prism rating Strong"); any other column its own label and format. */
export function ownFigure(c: PresetColumn, r: PresetRow): [string, ReactNode] | null {
  if (PRISM_KEYS.has(c.key)) { const b = prismBadgeOf(r); return b ? ["Prism score", b] : null; }
  return r[c.key] != null ? [c.label, <CellValue key="f" v={r[c.key]} f={c.format} k={c.key} />] : null;
}
const SHORT_HEAD: Record<string, string> = { prism_fundamental: "Growth" };   // S19, as in the main table (S7): the full name in title and aria-label

/** The columns shown (pack P4.5): the screen's columns less those switched off; the Returns group and Latest price only when switched on. */
export function shownColumns(cols: PresetColumn[], on: ColsOn, past: boolean): PresetColumn[] {
  const out = cols.filter((c) => !HIDDEN.has(c.key)).filter((c) => {
    if (c.key === "market_cap") return on.cap;
    const k = kindOf(c);
    if (k === "fund") return on.fund;
    if (k === "tech") return on.tech;
    if (groupOf(c) === "returns") return on.returns;
    if (groupOf(c) === "sector") return !!on.sector;
    return true;
  });
  if (past && on.latest && !out.some((c) => c.key === "price_latest")) {
    const at = out.findIndex((c) => c.key === "since_then_pct");
    out.splice(at < 0 ? out.length : at + 1, 0, { key: "price_latest", label: "Latest price", format: "num2", align: "right", band: "After this list" });
  }
  return out;
}

/** Group heading words, each naming its date (pack P5, L1). */
function groupLabel(g: Group, onDay: string, latest: string, sectorDay = ""): string {
  switch (g) {
    case "price": return `Price · ${onDay}`;
    case "score": return `FinLit Prism · ${onDay}`;
    case "returns": return `Returns · ${onDay}`;
    case "list": return "On this list";   // task #504 (S19): the date is in "List as on …" above the table
    case "after": return `After this list · to ${latest}`;
    case "sector": return sectorDay ? `Sector reading · ${sectorDay}` : "Sector reading";
    case "discover": return "From Discover";
    default: return "This screen";
  }
}
const kindLabel = (k: Kind, n: number) => (k === "score" ? "Score" : k === "fund" ? `${n} fundamental ${n === 1 ? "pillar" : "pillars"}` : n === 1 ? "Technical pillar" : `${n} technical pillars`);

/** Every column with no figure on this date (pack P5.2, L4, L10): the heading says NOT SAVED, the cells are hatched, the notes line says so once. */
export const emptyColumns = (cols: PresetColumn[], rows: PresetRow[]) => (rows.length ? cols.filter((c) => !["added_on", "since_added_pct", "since_then_pct", "price_latest"].includes(c.key) && rows.every((r) => r[c.key] == null || r[c.key] === "")).map((c) => c.key) : []);

type TableProps = { d: PresetDetail; cols: PresetColumn[]; rows: PresetRow[]; sort: SortState; setSort: (k: string, first: 1 | -1) => void; onDay: string; latest: string;
  picked: string[]; setPicked: (f: (p: string[]) => string[]) => void; openChart: (r: PresetRow) => void; chartOn?: string | null; first: number; newDay: string | null; empty: Set<string>;
  /** task #325 (file 25, 1 row 3): the 3-month line beside the company, from one prices call per page */ spark?: Record<string, ScreenSeries | null>;
  /** task #504 (S19): the screen's own table (not the "every column" view): the columns that repeat the row leave */ slim?: boolean };

function Table({ d, cols: given, rows, sort, setSort, onDay, latest, picked, setPicked, openChart, chartOn, first, newDay, empty, spark, slim }: TableProps) {
  const cols = slim ? tableColumns(given) : given, sinceIn = slim && given.some((c) => c.key === "since_added_pct");
  const sparkOn = !!spark;          // task #504 (S19): the 3-month column only when switched on in Columns (it was an empty column wherever no prices were asked for)
  const syms = rows.map((r) => r.symbol), allOn = syms.length > 0 && syms.every((x) => picked.includes(x)), someOn = !allOn && syms.some((x) => picked.includes(x));
  const groups = runs(cols, (c) => groupOf(c)), kinds = runs(cols, (c) => (groupOf(c) === "score" ? kindOf(c)! : "x" + groupOf(c)));
  const sparkInPrice = sparkOn && groups[0]?.k === "price";
  const head = (key: string, label: string, align: string, firstDir: 1 | -1 = -1, cls = "", extra?: ReactNode) => {
    const on = sort?.key === key, short = SHORT_HEAD[key];
    return (
      <th scope="col" className={"psx-a-" + align + (cls ? " " + cls : "")} aria-sort={on ? (sort!.dir === 1 ? "ascending" : "descending") : "none"}>
        <button type="button" onClick={() => setSort(key, firstDir)} aria-label={`Sort by ${label}`} title={short ? label : undefined}>{short ?? label} <span aria-hidden="true" className="psx3-ar">{on ? (sort!.dir > 0 ? "▲" : "▼") : "↕"}</span></button>
        {INFO[key] && <PsxInfo text={INFO[key]} label={label} />}{extra}</th>);
  };
  const cell = (r: PresetRow, c: PresetColumn) => {
    const v = r[c.key], hatch = empty.has(c.key) ? " psx3-hatch" : "";
    if (c.key === "price") return <td key={c.key} className={"psx-a-right" + hatch}><b>{typeof r.price === "number" ? nf(r.price, 2) : MINUS}</b>{typeof r.ret_1d === "number" && <small className={"psx-chg " + (r.ret_1d >= 0 ? "up" : "dn")}>{signed(r.ret_1d)}%</small>}{typeof r.ret_1d !== "number" && typeof r.ret_1d_note === "string" && <small className="psx-chg" title={r.ret_1d_note} aria-label={`Day change not shown: ${r.ret_1d_note}`}>{MINUS}</small>}</td>;
    if (TECH_KEYS.test(c.key) || c.key === "pillar_technical") return <td key={c.key} className={"psx-a-left" + hatch}>{typeof v === "number" ? (TECH_KEYS.test(c.key) ? <TechPill v={v} /> : <ScorePill v={v} />) : <CellValue v={v} f={c.format} />}</td>;
    if (c.format === "pct" || c.format === "since") {
      const bench = c.key === "since_added_pct" ? r.bench_since_added_pct : c.key === "since_then_pct" ? r.bench_since_then_pct : null;
      const from = c.key === "since_added_pct" ? [r.price_added, r.added_on, r.price_on, d.list?.date ?? null] : c.key === "since_then_pct" ? [r.price_on, d.list?.date ?? null, r.price_latest, d.list?.latest ?? null] : null;
      const sum = from && typeof from[0] === "number" && typeof from[2] === "number" ? `₹${nf(from[0] as number, 2)} on ${day(from[1] as string)} → ₹${nf(from[2] as number, 2)} on ${day(from[3] as string)}` : undefined;
      // task #504 (S19): Since added holds what Added held: "since 11 Nov", and "first saved list" in the title
      const inside = sinceIn && c.key === "since_added_pct" && typeof r.added_on === "string" ? r.added_on : null;
      const lead = inside ? `On the list since ${r.added_baseline === true ? "the first saved list, " : ""}${day(inside)}.` : "";
      return <td key={c.key} className={"psx-a-right" + hatch} title={[lead, sum].filter(Boolean).join(" ") || undefined}>{typeof v === "number" ? <span className={"psx3-ret " + (v > 0.05 ? "up" : v < -0.05 ? "dn" : "flat")}>{signed(v)}%</span> : <CellValue v={v} f={c.format} />}
        {inside && <small className="psx3-since">since {day(inside)}</small>}
        {typeof bench === "number" && <small className="psx-bench">NIFTY 500 {signed(bench)}%</small>}</td>;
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
    if (c.key === "sr_pulse" && typeof v === "string") return <td key={c.key} className="psx-a-left psx3-sr"><span className={"psx3-pls is-" + String(r.sr_pulse_code ?? "")} style={pulseInk(r.sr_pulse_code)} title={pulseSay(r.sr_pulse_code as string) ?? undefined}>{pulseWord(r.sr_pulse_code as string, v)}</span>
      <small>{[typeof r.sr_above50 === "number" ? `${nf(r.sr_above50, 0)}% above 50-day` : null, typeof r.sr_rebound === "string" ? `last broad bounce ${r.sr_rebound}` : null].filter(Boolean).join(" · ")}</small></td>;
    if (c.key === "sr_peer" && typeof v === "string") return <td key={c.key} className="psx-a-left"><span className={"psx3-peer is-" + v.toLowerCase().replace(/\s+/g, "-")}>{v}</span></td>;
    if (c.key === "sr_tailwinds" && typeof v === "number") return <td key={c.key} className="psx-a-right"><span className={"psx3-twn is-" + Math.round(v)} title={`${nf(v, 0)} of the 4 facts line up`}>{nf(v, 0)}<small> of 4</small></span></td>;
    if (slim && c.key === "prism_final") { const b = prismBadgeOf(r), w = b ? null : scoreWord(r);   // task #504 (S19) and #542 (item 54): the score badge, number then word
      return <td key={c.key} className={"psx-a-" + alignOf(c) + hatch}>{b ?? <CellValue v={v} f={c.format} k={c.key} />}{w && <small className="psx3-w">{w}</small>}</td>; }
    if (c.key === "joined" && typeof v === "string" && /^\d{4}-\d{2}-\d{2}/.test(v)) return <td key={c.key} className={"psx-a-left" + hatch}>{day(v)}</td>;   // task #504 (S14): "1 Dec", as the Added column
    if (c.key === "added_on") return <td key={c.key} className="psx-a-left">{typeof v === "string" ? day(v) : <CellValue v={v} f="text" />}{r.added_baseline === true && <small className="psx3-sub">first saved list</small>}</td>;
    return <td key={c.key} className={"psx-a-" + alignOf(c) + hatch}><CellValue v={v} f={c.format} k={c.key} /></td>;
  };
  return (
    <table className="scr-t psx-t psx3-t psx3-hfix psx3-one">
      <caption className="sr">{d.name}: {rows.length} {rows.length === 1 ? "company" : "companies"} shown{first ? `, from number ${first + 1}` : ""}. Select a column heading to sort the shown rows.</caption>
      <thead>
        {/* task #504 (S15 a): the Company group spans the three frozen columns only, and "3 months" joins the price group (a separate cell when the
            first group is not the price); each group's name rides along beside the frozen columns (span.psx3-gl) */}
        <tr className="psx3-g">
          <th scope="colgroup" colSpan={2} className="psx3-stk psx3-gc">Company</th>
          {sparkOn && !sparkInPrice && <th scope="colgroup" aria-label="3 months" />}
          {groups.map((g, i) => <th key={g.k + i} scope="colgroup" colSpan={g.n + (sparkInPrice && i === 0 ? 1 : 0)} className={"psx3-g-" + g.k}><span className="psx3-gl">{groupLabel(g.k as Group, onDay, latest, day(d.dataDates?.sectors ?? null))}
            {g.k === "list" && <PsxInfo text={INFO_BAND_LIST} label="On this list" />}{g.k === "sector" && <PsxInfo text={INFO_BAND_SECTOR} label="Sector reading" />}{g.k === "screen" && <PsxInfo text={INFO_BAND_SCREEN} label="This screen" />}{g.k === "discover" && <PsxInfo text={INFO_BAND_DISCOVER} label="From Discover" />}</span></th>)}
</tr>
        <tr className="psx3-k">
          <th colSpan={2} className="psx3-stk" aria-hidden="true" />
          {sparkOn && !sparkInPrice && <th aria-hidden="true" />}
          {kinds.map((k, i) => { const n = k.n + (sparkInPrice && i === 0 ? 1 : 0);
            return k.k.startsWith("x") ? <th key={i} colSpan={n} aria-hidden="true" /> : <th key={i} colSpan={n} scope="colgroup" className={"psx3-k-" + k.k}><span className="psx3-gl">{kindLabel(k.k as Kind, k.n)}</span></th>; })}
</tr>
        <tr className="psx3-c">
          {/* task #504 (S19): rank and tick box share the first column, as in the main table (S7); the box stays in the tab order */}
          {head("position", "#", "right", 1, "psx3-stk psx-n", <input type="checkbox" className="psx-pick" checked={allOn} ref={(el) => { if (el) el.indeterminate = someOn; }}
            onChange={() => setPicked((p) => (allOn ? p.filter((x) => !syms.includes(x)) : [...new Set([...p, ...syms])]))} aria-label="Select all companies on this page" />)}
          {head("symbol", "Company", "left", 1, "psx3-stk psx3-co psx-stock")}
          {sparkOn && <th scope="col" className="psx-a-left psx3-spk">3 months</th>}
          {cols.map((c) => <Fragment key={c.key}>{head(c.key, c.label, TECH_KEYS.test(c.key) ? "left" : alignOf(c), c.format === "text" || c.format === "label" || c.format === "date" ? 1 : -1,
            "psx3-c-" + groupOf(c) + (kindOf(c) === "tech" ? " psx3-c-tech" : ""), empty.has(c.key) ? <span className="psx3-ns">Not saved</span> : null)}</Fragment>)}
</tr>
      </thead>
      <tbody>{rows.map((r, i) => {
        const top = r.top === true, isNew = !!newDay && r.added_on === newDay && !r.added_baseline;
        return (
          <tr key={r.symbol} className={(chartOn === r.symbol ? "cp-row" : "") + (picked.includes(r.symbol) ? " is-picked" : "") + (top ? " is-top" : "")}
            onClick={(e) => { if (!(e.target as HTMLElement).closest("a,button,input,select")) openChart(r); }}>
            <td className="psx3-stk psx-n">{top ? <b className="psx-gold"><Shine size={12} /> {typeof r.rank === "number" ? r.rank : first + i + 1}</b> : <span>{typeof r.rank === "number" ? r.rank : first + i + 1}</span>}
              <input type="checkbox" className="psx-pick" checked={picked.includes(r.symbol)} onChange={() => setPicked((p) => (p.includes(r.symbol) ? p.filter((y) => y !== r.symbol) : [...p, r.symbol]))} aria-label={`Select ${r.symbol}`} /></td>
            <td className="psx3-stk psx3-co psx-stock"><Link to={`/stocks/${encodeURIComponent(r.symbol)}`} className="psx-co" title={[r.symbol, [subOf(r), sizeOf(r) && `${sizeOf(r)} cap`].filter(Boolean).join(" · ")].filter(Boolean).join(" ")}><CoLogo symbol={r.symbol} name={r.name} size={24} />
              <span className="psx-cn"><span className="psx3-cl"><b title={codeNote(r)}>{titleOf(r)}</b>{isNew && <span className="psx3-tag new">New</span>}{(r.badges ?? []).some((b) => b.toLowerCase() === "provisional") && <span className="psx3-tag prov">Provisional</span>}
                {(r.badges ?? []).filter((b) => b.toLowerCase() !== "provisional").map((b) => <Badge key={b} text={b} />)}</span>
                <small>{[sizeOf(r) && `${sizeOf(r)} cap`, subOf(r), exchangeTag(r)].filter(Boolean).join(" · ")}</small></span></Link></td>{/* S19: the size first, so the "…" cuts the name's end, not the size */}
            {sparkOn && <td className="psx-a-left psx3-spk"><button type="button" className="psx3-spkb" aria-label={`Open the ${r.symbol} chart`} title="Open the chart" onClick={() => openChart(r)}>
              {spark?.[r.symbol] ? <MiniChart series={spark[r.symbol]} line height={32} /> : <span className="psx3-spk0" aria-hidden="true">{spark ? "–" : ""}</span>}<Icon name="line" /></button></td>}
            {cols.map((c) => cell(r, c))}
          </tr>);
      })}</tbody>
    </table>);
}

/** Task #504 (S15): the table's scroll box, with the depth cues, the long headings marked and the frozen width for the group names (screenTable.ts). */
function TableBox({ children }: { children: ReactNode }) {
  const wrap = useRef<HTMLDivElement>(null);
  useScreenTable(wrap, ".psx3-tw");
  return <div ref={wrap} className="psx45-tw"><HScroll className="scr-tw psx3-tw" label="results table" tall controls={false}>{children}</HScroll></div>;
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

function Misses({ d }: { d: PresetDetail }) {
  const list = (d.closestMisses ?? []).slice(0, 5);
  return (
    <div className="psx-empty">
      <p className="psx-eh" role="status">{d.emptyText || "No company meets every rule today."}</p>
      {list.length > 0 && <>
        <h3>The {list.length === 1 ? "company" : `${list.length} companies`} closest to qualifying</h3>
        <ol className="psx-miss">{list.map((m) => (
          <li key={m.symbol}><span className="psx-mh"><Link to={`/stocks/${encodeURIComponent(m.symbol)}`}><b title={codeNote(m)}>{titleOf(m)}</b></Link>{subOf(m) && <small>{subOf(m)}</small>}{exchangeTag(m) && <small className="psx-ex">{exchangeTag(m)}</small>}</span>
            <span className="psx-mr">{m.failed.length > 1 ? "Rules missed" : "Rule missed"}: {m.failed.join("; ")}</span></li>))}
        </ol></>}
    </div>);
}

/** P2: the header. The eyebrow names the page and the group; a screen in a featured group has the shining crown before its name. */
function Frame({ route, name, cardText, children, how, tools, meta, ason }: { route: PresetRoute; name: string; cardText?: string; children: ReactNode; how?: string[]; /** task #325: the view switch, in the screen header */ tools?: ReactNode;
  /** task #504 (S14): the "List as on" line under the title, given the eyebrow to start it */ meta?: (eyebrow: ReactNode) => ReactNode; /** task #504 (S14): Top gainers' "As on" note, in the title's i */ ason?: string }) {
  const group = route.groups.find((g) => g.presets.some((p) => p.id === route.id));
  const card = group?.presets.find((p) => p.id === route.id);
  const eyebrow = <span className="psx-eyebrow">{`Advanced · ${group?.name ?? "Prebuilt screen"}`}{card?.isNew && <span className="psx3-new">NEW</span>}</span>;
  const note = !!(cardText || card?.about || how?.length || ason);
  return (
    <section className="psx-screen card" aria-label={`Prebuilt screen: ${name}`}>
      <header className="psx-top psx3-top">
        <div className="psx-tt">{!meta && eyebrow}
          {/* task #325 (file 25, section 1 row 8): the description and "How this screen works" sit behind the i beside the name: one line less in every header */}
          <h2>{group && isFeatured(group) && <Shine size={26} />}{name}{note && <PsxInfo label={name} text={<ScreenNote text={cardText} about={card?.about ?? null} how={how ?? []} ason={ason} />} />}</h2>
          {meta?.(eyebrow)}</div>
        <div className="psx-act">{tools}<button type="button" className="btn" onClick={route.clear}>Clear screen ✕</button></div>
      </header>
      {children}
    </section>);
}
/** Task #325 (file 25, section 1 row 5): a screen's options in one line, each description behind an i button (they were two lines under every option, 240 px
 *  on Emerging tech). Emerging tech's sub-themes are one group, with their counts on this list and one i for the group. */
export function ScreenOptions({ chips, on, toggle, counts }: { chips: PresetChip[]; on: string[]; toggle: (id: string) => void; counts?: Record<string, number> }) {
  const subs = chips.filter((c) => c.sub), rest = chips.filter((c) => !c.sub);
  const chip = (c: PresetChip, n?: number) => {
    const pressed = on.includes(c.id);
    return <button key={c.id} type="button" className={"fgx-chip psx-chip" + (pressed ? " is-on" : "")} aria-pressed={pressed} onClick={() => toggle(c.id)}>
      {pressed && <i aria-hidden="true">&#10003;</i>}{c.label}{n != null && n > 0 && <small className="psx-chipn">{nf(n, 0)}</small>}</button>;
  };
  const bySize = [...subs].sort((a, b) => (counts?.[b.label] ?? 0) - (counts?.[a.label] ?? 0));
  return (
    <div className="psx-opts" role="group" aria-label="Screen options">
      {subs.length > 0 && <><span className="psx-optk">Sub-theme</span><span className="psx-optrow" role="presentation">{bySize.map((c) => chip(c, counts?.[c.label]))}</span>
        <PsxInfo label="Sub-themes" text="Pick one or several sub-themes to see only those companies. With none picked, every sub-theme is listed." />
        {rest.length > 0 && <span className="psx-optsep" aria-hidden="true" />}</>}
      {subs.length === 0 && <span className="psx-optk">Options</span>}
      {rest.map((c) => <span key={c.id} className="psx-opt1">{chip(c)}{c.description && <PsxInfo label={c.label} text={c.description} />}</span>)}
    </div>);
}

/** Task #325 (file 25, section 1 row 8): the i beside a screen's name: what the screen lists, what a new screen shows and how to use it, and how it works. */
export function ScreenNote({ text, about, how, ason }: { text?: string; about: ScreenAbout | null; how: string[]; ason?: string }) {
  return (
    <span className="psx3-about">
      {text && <><b>What it lists</b><span>{text}</span></>}
      {about && <><b>What it shows</b><span>{about.shows}</span><b>How to use it</b><span role="list">{about.use.map((u) => <span role="listitem" key={u}>{u}</span>)}</span></>}
      {how.length > 0 && <><b>How this screen works</b><span role="list">{how.map((h) => <span role="listitem" key={h}>{h}</span>)}</span></>}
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
const Disclaimer = ({ text }: { text?: string }) => <p className="psx-disc" role="note">{text || DISCLAIMER}</p>;

/** The screen named in the address. `route` is the shared route state (list, chips, choose, clear). */
export function ScreenView({ route }: { route: PresetRoute }) {
  const { id, preset, chips, list } = route;
  const { upgrade, has, toast } = useUI();
  const nav = useNavigate();
  useWatchlist();
  const plan = PLAN_OF[route.tab], planName = plan === "gold" ? "Gold" : "Silver";
  const listReady = list.isSuccess || list.isError;
  const unknown = list.isSuccess && !preset;
  const blocked = preset?.status === "blocked", lockedList = !!preset?.locked;
  const pageKey = `${id}|${[...chips].sort().join(",")}`;
  const [pg, setPg] = useState({ key: "", offset: 0 });
  const offset = pg.key === pageKey ? pg.offset : 0;                      // a new screen or a new option starts at the first 25
  const [asOn, setAsOnDay] = useAsOn();
  const [bar, setBarState] = useState<BarFilter>(NO_BAR);
  const [picked, setPicked] = useState<string[]>([]);
  const [sort, setSortState] = useState<SortState>(null);
  const groupId = route.groups.find((g) => g.presets.some((p) => p.id === id))?.id ?? null;
  const [cols, setCols] = useState<ColsOn>({ ...COLS_DEFAULT, sector: groupId === "sectors" }), [view, setViewState] = useState<ScreenViewMode>(readScreenView), [cardPage, setCardPage] = useState(0);
  const [perRow, setPerRow] = useState<2 | 3 | 4>(3), [period, setPeriod] = useState<"3M" | "6M">("6M"), [pick, setPick] = useState<string | null>(null);
  const setView = (v: ScreenViewMode) => { setViewState(v); saveScreenView(v); };
  const [expand, setExpand] = useState(false), [leftMode, setLeftMode] = useState<LeftMode>("on");
  const [theme, setTheme] = useState<string | null>(null);
  const [chart, setChart] = useState<PanelRow | null>(null);
  const top = useRef<HTMLDivElement>(null);
  useEffect(() => { setCols((c) => ({ ...c, sector: groupId === "sectors" })); setBarState((b) => (b.ind ? { ...b, ind: null } : b)); }, [id, groupId]);   // a Sectors screen opens with the Sector reading on
  const enabled = listReady && !unknown && !blocked && !lockedList;
  const q = usePresetDetail(id, chips, enabled, offset, asOn, bar);
  const hist = usePresetHistory(id, chips, enabled && preset?.kind !== "themes");
  const gainers = preset?.kind === "gainers";
  const leftQ = usePresetLeft(id, chips, enabled && preset?.kind !== "themes" && !gainers, asOn, leftMode);
  const d = q.data, err = q.error;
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
  const shown = useMemo(() => (banded ? shownColumns(allCols, cols, past) : allCols.filter((c) => !HIDDEN.has(c.key) && c.key !== "market_cap")), [allCols, cols, past, banded]);
  const rows = useMemo(() => sortPresetRows(rowsForTheme(d?.rows ?? [], activeTheme), sort), [d, activeTheme, sort]);
  const empty = useMemo(() => new Set(emptyColumns(shown, rows)), [shown, rows]);
  const CARDS = 12;
  const wallRows = view === "charts" ? rows.slice(cardPage * CARDS, cardPage * CARDS + CARDS) : [];
  const priceSyms = view === "charts" ? wallRows.map((r) => r.symbol) : view === "table" && cols.spark ? rows.map((r) => r.symbol) : [];   // S19: no prices call for a column that is off
  const prices = useScreenPrices(d?.id ?? null, priceSyms, view === "charts" ? period : "3M", !!d && banded);
  const ownCol = allCols.find((c) => c.band === "This screen" && c.format !== "text") ?? null;      // a figure, not a word (Emerging tech's sub-theme would squeeze the list)      // the screen's own first figure, on the list and the cards
  useEffect(() => { setCardPage(0); }, [pageKey, bar, sort]);
  const name = d?.name ?? preset?.name ?? "";                   // L13: never the raw screen id while loading
  const openRow = useCallback((r: PresetRow): PanelRow => ({ symbol: r.symbol, name: r.name, sector: r.sector as string | undefined, price: r.price as number | undefined, facts: r.facts as PanelRow["facts"], draw: r.draw as PanelRow["draw"], screen: d?.id,
    // task #394 (file 37): the list's day, the row's official close of it (price_on) and the day of its figures (factsAsOf, when the server sends it)
    listDay: d?.asOf ? String(d.asOf).slice(0, 10) : null, priceOn: typeof r.price_on === "number" ? r.price_on : null,
    factsAsOf: typeof r.factsAsOf === "string" ? r.factsAsOf : d?.factsAsOf ?? null,
    disc: d?.discover ? { placed: r.disc_placed !== false, stage: r.disc_stage as string | null, themes: r.disc_themes as string[] | undefined, ev: r.disc_ev as PanelDisc["ev"], latest: r.disc_latest as DiscLatest | null } : null }), [d]);
  const step = (dir: 1 | -1) => { const i = rows.findIndex((r) => r.symbol === chart?.symbol), n = rows[i + dir]; if (i >= 0 && n) setChart(openRow(n)); };
  const maxCompare = has("gold") ? 4 : 2;
  const addPicked = () => {
    if (!has(PLAN_FOR_WATCHLIST)) { upgrade(PLAN_FOR_WATCHLIST, "Watchlists come with the Equity Portfolio, combined, Gold and Platinum plans."); return; }
    const fresh = picked.filter((x) => !watch.has(x)); fresh.forEach((x) => watch.add(x));
    toast(fresh.length ? `${fresh.length} ${fresh.length === 1 ? "company" : "companies"} added to your watchlist.` : "These companies are already on your watchlist.");
  };
  // P10: every row that passes the filters, every column, on one page
  const fullQ = useQuery<PresetDetail, ApiError>({ queryKey: ["preset-full", id, [...chips].sort().join(","), asOn, JSON.stringify(bar)], enabled: expand && !!id,
    queryFn: () => apiGet<PresetDetail>(detailPath(id!, chips, 0, 2000, asOn, bar)) });

  if (unknown) return (
    <section className="psx-screen card" aria-label="Prebuilt screen not found"><div className="psx-state"><h2>We could not find that screen</h2><p>There is no prebuilt screen called “{id}”. It may have been renamed or removed. Pick one from the list, or go back to the filters.</p>
      <button type="button" className="btn primary" onClick={route.clear}>Clear screen ✕</button></div></section>);
  if (preset && blocked) return (
    <Frame route={route} name={preset.name} cardText={preset.cardText}><div className="psx-state"><h2>Coming soon</h2><p>{preset.blockedReason || "Coming soon: this screen needs data we do not hold yet."}</p></div><Disclaimer /></Frame>);
  if (lockedList || (err instanceof ApiError && err.status === 403)) return (
    <Frame route={route} name={name} cardText={preset?.cardText}><div className="psx-state psx-lock"><h2><Icon name="lock" /> This screen is part of {planName}</h2><p>{preset?.cardText ?? "Prebuilt screens narrow the whole market with ready-made rules."} Upgrade to see which companies pass.</p>
      <button type="button" className="btn primary" onClick={() => upgrade(plan, `Prebuilt screens on this page are part of ${planName}.`)}>Unlock with {planName} <Icon name="arrow" /></button></div><Disclaimer /></Frame>);
  if (err instanceof ApiError && err.status === 404 && err.body.status === "no_history") return (
    <Frame route={route} name={name} cardText={preset?.cardText}>
      <div className="psx-state" role="status"><h2>{asOn ? "Nothing is stored for that day" : gainers ? "No company has joined a list yet" : "No list is stored yet"}</h2>
        <p>{gainers ? (asOn ? `No Top gainers are stored for the close of ${day(asOn)}. Pick another date, or go back to the latest close.` : GAINERS_EMPTY)
          : `This screen has no stored list for ${asOn ? day(asOn) : "that day"}. Lists have been stored since 11 Nov 2026.`}</p>
        {asOn && <button type="button" className="btn" onClick={() => setAsOn(null)}>Back to the latest list</button>}
        <button type="button" className="fgx-link" onClick={route.clear}>Back to the screens</button></div><Disclaimer /></Frame>);
  if (err instanceof ApiError && err.status === 404) return (
    <section className="psx-screen card" aria-label="Prebuilt screen not found"><div className="psx-state"><h2>We could not find that screen</h2><p>There is no prebuilt screen called “{id}”. Pick one from the list, or go back to the filters.</p>
      <button type="button" className="btn primary" onClick={route.clear}>Clear screen ✕</button></div></section>);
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
  const fullCols = shownColumns(allCols, { cap: true, fund: true, tech: true, returns: true, latest: past, sector: true }, past);
  const dates = d?.dataDates, sectorsScreen = groupId === "sectors";
  const nOn = barCount(bar);
  const tableProps = { d: d!, sort, setSort, onDay, latest: latestDay, picked, setPicked, openChart: (r: PresetRow) => setChart(openRow(r)), chartOn: chart?.symbol, newDay, empty } as const;
  return (
    <Frame route={route} name={name} cardText={d?.cardText ?? preset?.cardText} how={how} ason={gainers && sessions.length > 0 ? INFO_ASON_GAINERS : undefined}
      meta={dated ? (eyebrow) => <DateBar sessions={sessions} asOn={asOn} setAsOn={setAsOn} list={d?.list ?? null} eyebrow={eyebrow} /> : undefined}
      tools={banded ? <span className="psx3-seg2 psx-views" role="group" aria-label="View">{([["table", "Table"], ["list", "List + chart"], ["charts", "Charts"]] as const).map(([v, l]) =>
        <button key={v} type="button" aria-pressed={view === v} onClick={() => setView(v)}>{l}</button>)}</span> : undefined}>
      {!dated && (d || preset) && (      /* no saved list to pick from yet: the screen's own count and date */
        <p className="psx-meta">{d ? <><b>{gainers ? `${nf(d.count, 0)} ${d.count === 1 ? "company" : "companies"}` : d.topCount ? `${nf(d.count, 0)} pass · the top ${d.topCount} first` : d.listText || `${nf(d.count, 0)} match`}</b>
          {!gainers && !d.listText && !d.topCount && !paged && d.shown !== d.count && <span>showing {nf(d.shown, 0)}</span>}
          {d.asOf && <span>{gainers ? `as of the ${day(d.asOf)} close` : `as of ${dateIN(d.asOf)}`}</span>}{d.priceDay && d.asOf && d.priceDay > d.asOf.slice(0, 10) && <span>price and day change: latest, {dateIN(d.priceDay)}</span>}</>
          : preset?.count != null ? <><b>{preset.listText || `${nf(preset.count, 0)} match`}</b>{preset.asOf && <span>as of {dateIN(preset.asOf)}</span>}</> : null}</p>)}
      {/* task #504 (S14): one strip under the header: the "in brief" facts, and the screen's options at its right end */}
      {(!!d?.summary?.count || !!preset?.chips.length) && <div className="psx3-strip">
        <SummaryLine s={d?.summary} />
        {!!preset?.chips.length && <ScreenOptions chips={preset.chips} on={chips} toggle={route.toggleChip} counts={d?.subCounts} />}</div>}
      {d && (banded || d.facets) && (
        <div className="psx3-tools" role="toolbar" aria-label="Filter and view this screen">
          <input className="psx3-q" type="search" value={bar.q} onChange={(e) => setBar({ ...bar, q: e.target.value })} placeholder="Search company or sector" aria-label="Search this screen" />
          <FilterMenus d={d} f={{ bar, set: setBar }} onAddRule={route.clear} />
          {banded && <span className="psx3-tr">
            <button type="button" className="psx3-ddb" onClick={() => setExpand(true)}><Icon name="expand" /> Expand table</button>
            <Dropdown label="Columns" on={false}>
              <Opt checked={cols.cap} onChange={() => setCols({ ...cols, cap: !cols.cap })} label="Market cap" />
              <Opt checked={!!cols.spark} onChange={() => setCols({ ...cols, spark: !cols.spark })} label="3-month chart" />
              <Opt checked={cols.fund} onChange={() => setCols({ ...cols, fund: !cols.fund })} label="4 fundamental pillars" />
              <Opt checked={cols.tech} onChange={() => setCols({ ...cols, tech: !cols.tech })} label="2 technical pillars" />
              <Opt checked={cols.returns} onChange={() => setCols({ ...cols, returns: !cols.returns })} label="Returns and 52-week high" desc="+4 columns" />
              <Opt checked={!!cols.sector} onChange={() => setCols({ ...cols, sector: !cols.sector })} label="Sector reading" desc="+5 columns" />
              {past && <Opt checked={cols.latest} onChange={() => setCols({ ...cols, latest: !cols.latest })} label={`Latest price (${latestDay})`} />}
            </Dropdown>
          </span>}
        </div>)}
      {(banded || d?.facets) && <FilterChips f={{ bar, set: setBar }} />}
      {!!d?.industryBoard?.length && <IndustryBoard board={d.industryBoard} on={bar.ind?.slug ?? null}
        onPick={(c) => setBar({ ...bar, ind: !c.slug || bar.ind?.slug === c.slug ? null : { slug: c.slug, name: c.name } })} />}
      {sectorsScreen && dates && <p className="psx3-dates" role="note">Data as of: prices and scores {day(dates.prices)}{dates.setups ? ` · Setups and Chart patterns lists ${day(dates.setups)}` : ""}
        {dates.sectors ? ` · Sector Pulse ${day(dates.sectors)}` : " · Sector Pulse not loaded"}{dates.rotation ? ` · Sector Rotation ${day(dates.rotation)}` : ""}</p>}
      {(d?.heading || !!d?.notes?.length || emptyNames.length > 0 || (past && typeof d?.benchSincePct === "number")) && (
        <div className="psx-notes" role="note">
          {d?.heading && <p>{d.heading}</p>}
          {d?.notes?.map((n) => <p key={n}>{n}</p>)}
          {emptyNames.length > 0 && <p>Not saved for {onDay}: {emptyNames.join(", ")}. The columns stay; their cells are hatched.</p>}
          {past && typeof d?.benchSincePct === "number" && <p>Since the {onDay} list, NIFTY 500 has moved {signed(d.benchSincePct)}% to {latestDay}.</p>}
        </div>)}
      {themes.length > 0 && <ThemeCards themes={themes} on={theme} onPick={(i) => setTheme((t) => (t === i ? null : i))} />}
      <div ref={top} className={"psx-res" + (q.isFetching && d ? " is-busy" : "")} aria-busy={q.isFetching}>
        {!d ? <div className="skeleton" style={{ height: 300 }} role="status" aria-label={`Loading ${name || "the screen"}`} />
          : d.count === 0 || (!d.rows.length && !nOn) ? <Misses d={d} />
          : !rows.length ? <p className="psx-filt" role="status">No company on this list passes the filters that are on. <button type="button" className="fgx-link" onClick={() => setBar(NO_BAR)}>Clear all</button></p>
          : <>
            {activeTheme && <p className="psx-filt" role="status">Showing the leaders of {activeTheme.industry}. <button type="button" className="fgx-link" onClick={() => setTheme(null)}>Show all</button></p>}
            <p className="sr" role="status" aria-live="polite">{rows.length} {rows.length === 1 ? "company" : "companies"} shown.</p>
            {view === "charts" && banded ? <>
              <div className="psx-wallbar" role="group" aria-label="Chart wall">
                <span className="psx3-seg2" role="group" aria-label="Charts a row">{([2, 3, 4] as const).map((n) => <button key={n} type="button" aria-pressed={perRow === n} onClick={() => setPerRow(n)}>{n} a row</button>)}</span>
                <span className="psx3-seg2" role="group" aria-label="Period">{(["3M", "6M"] as const).map((x) => <button key={x} type="button" aria-pressed={period === x} onClick={() => setPeriod(x)}>{x === "3M" ? "3 months" : "6 months"}</button>)}</span>
                <span className="psx-wallc">{nf(cardPage * CARDS + 1, 0)}–{nf(Math.min(rows.length, cardPage * CARDS + CARDS), 0)} of {nf(rows.length, 0)}</span></div>
              <ChartCards perRow={perRow} series={prices.data} loading={prices.isLoading} onOpen={(r) => setChart(r)}
                rows={wallRows.map((r, i) => ({ ...openRow(r), rank: typeof r.rank === "number" ? r.rank : (d.offset ?? 0) + cardPage * CARDS + i + 1, top: r.top === true, change: typeof r.ret_1d === "number" ? r.ret_1d : null, prism: typeof r.prism_final === "number" ? r.prism_final : null,
                  ret3m: typeof r.ret_3m === "number" ? r.ret_3m : null, lt: trendWord(typeof r.prism_lt_score === "number" ? r.prism_lt_score : null),
                  figure: ownCol ? ownFigure(ownCol, r) : null }))} />
              {rows.length > CARDS && <div className="pm-pager psx-wallpg"><button type="button" className="btn" disabled={cardPage === 0} onClick={() => setCardPage((p) => p - 1)}>Previous</button>
                <span>Page {cardPage + 1} of {Math.ceil(rows.length / CARDS)}</span><button type="button" className="btn" disabled={(cardPage + 1) * CARDS >= rows.length} onClick={() => setCardPage((p) => p + 1)}>Next</button></div>}</>
              : view === "list" && banded ? <ListChart rows={rows} pick={pick} onPick={setPick} toPanel={openRow} listDay={d.asOf ? String(d.asOf).slice(0, 10) : null} first={d.offset ?? 0} count={d.count} topCount={d.topCount}
                  figure={ownCol ? { label: PRISM_KEYS.has(ownCol.key) ? "Prism score" : ownCol.label, show: (r) => (PRISM_KEYS.has(ownCol.key) ? prismBadgeOf(r) : null) ?? <CellValue v={r[ownCol.key]} f={ownCol.format} k={ownCol.key} /> } : null} />
              : <TableBox><Table {...tableProps} cols={shown} rows={rows} first={d.offset ?? 0} spark={banded && cols.spark ? prices.data ?? {} : undefined} slim /></TableBox>}
            <SelectionBar n={picked.length} maxCompare={maxCompare} onCompare={() => nav(`/compare?c=${picked.join(",")}`)} onWatch={addPicked} onClear={() => setPicked([])} />
            {paged && range && <Pager d={d} range={range} busy={q.isFetching} goTo={goTo} />}
          </>}
      </div>
      {!gainers && preset?.kind !== "themes" && leftQ.data && <LeftDrop rows={leftQ.data.left ?? []} counts={leftQ.data.counts} asOn={asOn} latest={d?.list?.latest ?? null} first={leftQ.data.first} mode={leftMode} setMode={setLeftMode} />}
      {d?.rankScoreNote && !!d.rows.length && <p className="psx-notes" role="note">{d.rankScoreNote}</p>}
      <Disclaimer text={d?.disclaimer} />
      {expand && d && (
        <ExpandLayer title={name} crown={!!route.groups.find((g) => g.presets.some((p) => p.id === route.id) && isFeatured(g))} onClose={() => setExpand(false)}
          line={`${past ? onDay : `Latest · ${onDay}`} · ${nf(fullQ.data?.available ?? d.available ?? d.count, 0)} companies · every column${nOn ? ` · ${nOn} ${nOn === 1 ? "filter" : "filters"} on` : ""}`}>
          {!fullQ.data ? <div className="skeleton" style={{ height: 300 }} role="status" aria-label="Loading the full table" />
            : <Table {...tableProps} cols={fullCols} rows={sortPresetRows(fullQ.data.rows, sort)} first={0} />}
        </ExpandLayer>)}
      {chart && <ChartPanel key={chart.symbol} row={chart} onClose={() => setChart(null)} onStep={step} />}
    </Frame>);
}
