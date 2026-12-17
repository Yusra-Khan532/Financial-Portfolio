// Task #659 (advanced-screener update): the words and small cells the update adds to a ready-made list.
//   - short column headers (C31: 14 characters or fewer on one line, the full name in the header's title);
//   - the result verdict badge (the Results page's colours) and the institutions' stake change ("+1.24 pts");
//   - the All-rounders cells (Fundamentals, From high, Setup or pattern, On how many) and the screen's numbers 1 to 4;
//   - the List + chart key column of each screen (D20): its header, the figure and a short second line.
// Every figure comes from the list's own rows; a missing one is a dash with its reason, never a made-up number.
import type { ReactNode } from "react";
import { MINUS, nf } from "../../../lib/format";
import { prismBandWord } from "../../../lib/scoreBands";
import type { PresetColumn, PresetDetail, PresetRow, Preset } from "../../../lib/presets";

const signed = (v: number, d = 1) => (v > 0 ? "+" : v < 0 ? MINUS : "") + nf(Math.abs(v), d);
const num = (v: unknown): number | null => (typeof v === "number" && Number.isFinite(v) ? v : null);

/** C31: the shorter header for a long column label (the full label stays in the header's title and the sort button's name). */
export const SHORT_LABEL: Record<string, string> = {
  "Growth & Profitability": "Growth", "Sales vs a year ago": "Sales growth", "Profit vs a year ago": "Profit growth", "Net margin change (points)": "Margin change",
  "Sessions since the high": "Since high", "10-session range (%)": "10-day range", "Volatility against the longer run": "Vol. ratio", "Volume, last 10 against 50 sessions": "Vol 10 vs 50",
  "Sessions since a recent close above its range": "Sessions since", "Range top it closed above, recent 25 sessions (Rs)": "Range top (₹)", "Against that recent range top (%)": "Vs range top",
  "Below the highest close since (%)": "Below high", "Against the 9-day average (%)": "Vs 9-day avg", "4-session range (%)": "4-day range",
  "Value traded a day, 20-session average (Rs Cr)": "Traded (₹ Cr)", "Against the 20-day average (%)": "Vs 20-day avg", "Below the level": "Below level", "In daily ranges": "Daily ranges",
  "Below the pivot": "Below pivot", "Volume, last 10 against 50": "Vol 10 vs 50", "Sessions in the range": "Days in range", "Range in daily ranges": "Daily ranges",
  "To the upper line": "To upper line", "From the 50-day EMA": "Vs 50-day avg", "Volume, last 5 against 50": "Vol 5 vs 50", "Price below its high": "Below high",
  "Day's close against the day before": "Day’s move", "Volume against its 20-day average": "Vol vs 20-day", "Since that close": "Since then", "Volume that day against 50-day": "Vol vs 50-day",
  "Now above the level": "Above level", "Dividend yield (%)": "Div. yield", "Years paid (of last 6)": "Years paid", "52-week high above the low": "52-week range",
  "Foreign institutions (points)": "Foreign inst.", "Domestic institutions (points)": "Domestic inst.", "Promoter stake change (points)": "Promoter chg", "Promoter stake (%)": "Promoter stake",
  "Short-term view": "Short term", "Long-term view": "Long term", "Close when it joined": "Close joined", "NIFTY 500, same days": "NIFTY 500", "Highest close since": "Highest since",
  "Since it joined": "Gain", "Screen it came from": "Came from", "Down from 52-week high": "From high", "3-month return": "3 months", "6-month return": "6 months", "1-year return": "1 year",
  "Market cap (Rs Cr)": "Market cap", "Market cap (₹ Cr)": "Market cap", "Rating status": "Status", "Prism before": "Prism before", "Score change": "Score change",
  "Short-term view score": "Short term", "Long-term view score": "Long term", "3-month return against the sector median (points)": "Vs sector",
  // task #659 (item 31, 09-s3): every header 14 characters or less; the full name stays behind the header's title
  "Fall to the low": "Fall to low", "Volume on that day, recent 25 sessions": "Volume, day", "Industry ranks climbed in 4 weeks": "Ranks climbed",
  "Place in its industry by 6-month return": "Place in ind.",
};
/** The header a column shows: its short name when it has one, else its own label. */
export const shortLabel = (label: string): string => SHORT_LABEL[label] ?? label;
/** C11: only a label longer than 12 characters wraps to two lines (psx3-hw). */
export const wraps = (label: string): boolean => label.length > 12;

/** Long text cells wrap inside a set width (C13): Setup or pattern 170–200 px; Sub-theme, Came from, Industry 120–170 px; Pulse 90–120 px; Fundamentals up to 140 px. */
export const WIDTH_CLASS: Record<string, string> = {
  ar_setups: "fl-w-setup", sr_setups: "fl-w-setup", sub_theme: "fl-w-mid", screen: "fl-w-mid", cls_industry: "fl-w-mid", sr_industry: "fl-w-mid", sr_pulse: "fl-w-pulse", sr_rotation: "fl-w-wrap", sr_peer: "fl-w-wrap", ar_fund: "fl-w-fund", ar_on: "fl-w-on",
};

// ---------- the result verdict (RULE-CHANGES: the Results page's verdict and colours) ----------
export const VERDICTS = ["Strong", "Good", "In line", "Weak", "Poor", "Loss"] as const;
export const verdictOf = (v: unknown): string | null => (typeof v === "string" && (VERDICTS as readonly string[]).includes(v.trim()) ? v.trim() : null);
export const VERDICT_SAY = "The latest quarter against the typical company in its industry, as on the Results page: Strong, Good, In line, Weak or Poor";
export function VerdictBadge({ v }: { v: string }) {
  return <span className={"fl-vd fl-vd-" + v.toLowerCase().replace(/\s+/g, "-")}>{v}</span>;
}
/** A verdict cell: the badge, or a dash that says why (no result filed or not judged yet). */
export function verdictCell(v: unknown): ReactNode {
  const w = verdictOf(v);
  return w ? <VerdictBadge v={w} /> : <span className="psx-dash" title="No result verdict for the latest quarter yet" aria-label="No result verdict for the latest quarter yet">{MINUS}</span>;
}
/** Stake changes in points: "+1.24 pts". */
export const ptsText = (v: number) => `${signed(v, 2)} pts`;
export const PTS_KEYS = new Set(["inst", "inst_chg_both", "own_fii_chg_1q", "own_dii_chg_1q", "own_promoters_chg_1q"]);

// ---------- All-rounders ----------
export const AR_GROUP = "combined";
export const AR_NUMBER: Record<string, number> = { "combined-quality-momentum": 1, "combined-growth-fair-price": 2, "combined-low-risk-leaders": 3, "combined-strong-results-setup": 4 };
export const AR_FOOTER = "On how many shows how many of the four All-rounders screens a company is on, and which. A screen narrows a list. It is not a recommendation.";
export const AR_LIST_INFO = "Refreshed after every close. Its record starts on launch day.";
export const AR_ON_FULL = "How many of the four All-rounders screens it is on today, and which";
export const isAllRounder = (id: string | null | undefined): boolean => !!id && id.startsWith("combined-");
const score = (r: PresetRow, k: string) => { const v = num(r[k]); return v == null ? MINUS : nf(Math.round(v), 0); };
/** The Fundamentals cell (presets.json fundamentalsColumn): two lines per screen, as the server words them (ar_fund_lines), else worked out here. */
export function arFund(r: PresetRow, id: string): [string, string | null] | null {
  const lines = r.ar_fund_lines;         // the server's two lines in the pack's words (ar_fund itself is the number the column sorts on)
  if (Array.isArray(lines) && typeof lines[0] === "string" && lines[0].trim()) return [lines[0], typeof lines[1] === "string" && lines[1].trim() ? lines[1] : null];
  switch (AR_NUMBER[id]) {
    case 1: return [`Quality ${score(r, "prism_quality")} · Growth ${score(r, "prism_fundamental")}`, null];
    case 2: return [`Growth ${score(r, "prism_fundamental")} · Valuation ${score(r, "prism_valuation")}`, null];
    case 3: { const fin = typeof r.cls_sector === "string" && r.cls_sector === "Financial Services", de = num(r.debt_to_equity);
      return [`Risk ${score(r, "prism_risk")} · Quality ${score(r, "prism_quality")}`, fin ? "Debt to equity not used (financial)" : de != null ? `Debt to equity ${nf(de, 2)}` : `Debt to equity ${MINUS}`]; }
    case 4: return [`Growth ${score(r, "prism_fundamental")}`, "Strong results list"];
    default: return null;
  }
}
/** From high: "N.N% below", "At the high" at 0. */
export const fromHighText = (v: unknown): string | null => { const x = num(v); return x == null ? null : Math.abs(x) < 0.05 ? "At the high" : `${nf(Math.abs(x), 1)}% below`; };
/** Setup or pattern: the first list name and "· +N more"; null with none. */
export function setupsText(v: unknown): string | null {
  const xs = Array.isArray(v) ? v.filter((x): x is string => typeof x === "string" && !!x.trim()) : [];
  return xs.length ? xs[0] + (xs.length > 1 ? ` · +${xs.length - 1} more` : "") : null;
}
/** On how many: "2 of 4", then "Screens 1 · 3". */
export function onText(v: unknown, lines?: unknown): [string, string] | null {
  if (Array.isArray(lines) && typeof lines[0] === "string" && typeof lines[1] === "string" && lines[1].trim()) return [lines[0], lines[1]];   // the server's words (ar_on_lines)
  const xs = Array.isArray(v) ? [...new Set(v.filter((x): x is number => typeof x === "number" && x >= 1 && x <= 4))].sort((a, b) => a - b) : null;
  return xs && xs.length ? [`${xs.length} of 4`, `Screens ${xs.join(" · ")}`] : null;
}
/** The summary strip: "NN rated Healthy or Strong · NN lead their peers · NN industries", over the whole list. */
export function arSummary(rows: PresetRow[]): { sound: number; leaders: number; industries: number } {
  // 17 Dec 2026 (task #659, the team's check): the word the row's Prism badge shows, from its score when the row carries no label (a list row sends
  // prism_final alone, so "0 rated Healthy or Strong" sat over a table of companies rated Healthy, such as MENONBE at 68)
  const sound = rows.filter((r) => {
    const w = prismBandWord(typeof r.prism_final === "number" ? r.prism_final : null, typeof r.prism_label === "string" ? r.prism_label.trim() : null);
    return w === "Healthy" || w === "Strong";
  }).length;
  // the peer label as the server sends it on every row (sectorread: sr_peer "Leader", sr_lead 1); `lead` kept for older answers
  const leaders = rows.filter((r) => r.sr_peer === "Leader" || r.sr_lead === 1 || r.lead === "leader").length;
  const industries = new Set(rows.map((r) => (typeof r.cls_industry === "string" ? r.cls_industry.trim() : "")).filter(Boolean)).size;
  return { sound, leaders, industries };
}

// ---------- D20: the List + chart key column ----------
/** The key column's header on each changed screen (presets.json changedPresets listKey), word for word. */
export const KEY_HEADER: Record<string, { header: string; about?: string }> = {
  "strong-results": { header: "Result", about: VERDICT_SAY }, "fresh-results": { header: "Result", about: VERDICT_SAY }, "sector-results-leading": { header: "Result", about: VERDICT_SAY },
  "weak-results": { header: "Result", about: VERDICT_SAY },
  "consistent-growers": { header: "Years grown", about: "Years of sales growth out of the last 5, then sales and profit growth a year over 3 years" },
  "sector-strong-healthy": { header: "6 months", about: "Price change over the last 6 months" }, "sector-rebound-leaders": { header: "Place in ind.", about: "Place in its industry by 6-month change" },
  "sector-turning-up": { header: "Ranks climbed", about: "Places its industry climbed on Sector Rotation in 4 weeks" },
  "pattern-tight_range": { header: "Days in range", about: "Sessions the price has stayed inside a 6% range" }, "pattern-big_reversal": { header: "Day’s move", about: "The biggest one-day rise in the last 5 sessions" },
  turnarounds: { header: "Profit growth", about: "Profit against the same quarter a year ago" }, "low-volatility": { header: "Volatility", about: "How much the price swings in a year" },
  "institutions-buying": { header: "Inst. stake", about: "Institutions’ stake change: foreign and domestic together, last quarter (points)" },
  "pattern-ema50_pullback": { header: "Vs 50-day avg", about: "Price against its 50-day average" }, "pattern-shakeout": { header: "Fall to low", about: "How far it fell under its recent range before coming back" },
  "quality-fair-price": { header: "P/E vs 5-yr", about: "P/E against its own 5-year median" }, "low-risk-compounders": { header: "Risk score" },
};
/** The key column of a changed screen when the server does not name one (keyCol): the column the pack's listKey describes. */
export const KEY_DEFAULT: Record<string, string> = {
  "strong-results": "verdict", "fresh-results": "verdict", "weak-results": "verdict", "sector-results-leading": "verdict", "consistent-growers": "years_sales_up",
  "institutions-buying": "inst", "low-risk-compounders": "prism_risk",
};
const PLAIN_SKIP = new Set(["prism_status", "prism_label", "badges"]);
/** A figure as plain words for a second line ("+12.3%", "0.42", "Strong"); null when missing. */
export function plain(v: unknown, c: PresetColumn): string | null {
  if (v == null || v === "") return null;
  if (PTS_KEYS.has(c.key) && typeof v === "number") return ptsText(v);
  if (typeof v !== "number") return Array.isArray(v) ? v.join(", ") : String(v);
  switch (c.format) {
    case "pct": case "since": return `${signed(v)}%`;
    case "pct_down": return `${v === 0 ? "" : MINUS}${nf(Math.abs(v), 1)}%`;
    case "pctu": return `${nf(v, 1)}%`;
    case "times": return `${nf(v, 2)}×`;
    case "score": case "num0": return `${v < 0 ? MINUS : ""}${nf(Math.abs(Math.round(v)), 0)}`;
    case "num2": return `${v < 0 ? MINUS : ""}${nf(Math.abs(v), 2)}`;
    default: return `${v < 0 ? MINUS : ""}${nf(Math.abs(v), 1)}`;
  }
}
const isFigure = (c: PresetColumn) => (c.band ?? "This screen") === "This screen" && !PLAIN_SKIP.has(c.key) && c.format !== "badge" && c.format !== "label";

export type KeySpec = { header: string; about?: string; key: string; value: (r: PresetRow) => ReactNode; line2: (r: PresetRow) => string | null };
const sixM = (r: PresetRow) => { const v = num(r.ret_6m); return v == null ? MINUS : `${signed(v)}%`; };
const pctNode = (v: unknown) => { const x = num(v); return x == null ? <span className="psx-dash" title="Not available for this company on the latest close">{MINUS}</span> : <span className={"psx3-ret " + (x > 0.05 ? "up" : x < -0.05 ? "dn" : "flat")}>{signed(x)}%</span>; };
const scoreNode = (v: unknown) => { const x = num(v); return x == null ? <span className="psx-dash" title="Not available for this company on the latest close">{MINUS}</span> : <b className="fl-kn">{nf(Math.round(x), 0)}</b>; };

/** The list's key column (D20): the screen's own number, never "Rating status". `show` draws a cell in its column's own format (CellValue). */
export function keySpec(d: Pick<PresetDetail, "id" | "columns" | "keyCol">, preset: Pick<Preset, "keyCol"> | null, show: (r: PresetRow, c: PresetColumn) => ReactNode): KeySpec | null {
  const id = d.id, cols = d.columns ?? [];
  switch (AR_NUMBER[id]) {
    case 1: return { header: "6 months", key: "ret_6m", value: (r) => pctNode(r.ret_6m), line2: (r) => arFund(r, id)?.[0] ?? null };
    case 2: return { header: "Growth", key: "prism_fundamental", value: (r) => scoreNode(r.prism_fundamental), line2: (r) => `Valuation ${score(r, "prism_valuation")} · 6M ${sixM(r)}` };
    case 3: return { header: "Risk score", key: "prism_risk", value: (r) => scoreNode(r.prism_risk), line2: (r) => `6M ${sixM(r)} · Quality ${score(r, "prism_quality")}` };
    case 4: return { header: "Result", about: VERDICT_SAY, key: "verdict", value: (r) => verdictCell(r.verdict), line2: (r) => { const s = Array.isArray(r.ar_setups) && typeof r.ar_setups[0] === "string" ? `${r.ar_setups[0]} · ` : ""; return `${s}6M ${sixM(r)}`; } };
  }
  const want = d.keyCol ?? preset?.keyCol ?? KEY_DEFAULT[id] ?? null;
  const own = cols.filter(isFigure);
  const found = want ? cols.find((c) => c.key === want) ?? cols.find((c) => c.label === want) ?? null : null;
  const col = found ?? own.find((c) => c.format !== "text") ?? null;
  if (!col) return null;
  // the pack's header only over the column it names; a list whose key column has not come yet keeps that column's own short name
  const named = found || !KEY_DEFAULT[id] ? KEY_HEADER[id] : undefined;
  const rest = own.filter((c) => c.key !== col.key).slice(0, 2);
  const line2 = id === "turnarounds"
    ? (r: PresetRow) => { const a = num(r.prism_month_ago), b = num(r.prism_final); return a != null && b != null ? `Prism ${nf(Math.round(a), 0)} → ${nf(Math.round(b), 0)} in a month` : null; }
    : (r: PresetRow) => { const xs = rest.map((c) => { const t = plain(r[c.key], c); return t == null ? null : `${shortLabel(c.label)} ${t}`; }).filter(Boolean); return xs.length ? xs.join(" · ") : null; };
  return { header: named?.header ?? shortLabel(col.label), about: named?.about, key: col.key, value: (r) => show(r, col), line2 };
}
