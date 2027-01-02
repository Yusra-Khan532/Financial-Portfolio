// Task #659 (advanced-screener update): the words and small cells the update adds to a ready-made list.
//   - short column headers (C31: 14 characters or fewer on one line, the full name in the header's title);
//   - the result verdict badge (the Results page's colours) and the institutions' stake change ("+1.24 pts");
//   - the All-rounders cells (Fundamentals, From high, Setup or pattern, On how many) and the screen's numbers 1 to 4;
//   - the List + chart key column of each screen (D20): its header, the figure and a short second line.
// Every figure comes from the list's own rows; a missing one is a dash with its reason, never a made-up number.
import type { ReactNode } from "react";
import { MINUS, nf } from "../../../lib/format";
import { p1, prismWord1, soundPrism } from "../../../lib/screener659p7";
import type { PresetColumn, PresetDetail, PresetRow, Preset } from "../../../lib/presets";
import { TrendChip, trendTitle } from "../TrendChip";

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
  risk_why: "fl-w-mid",      // task #660 (09-s10): Higher-risk list, why it is on it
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
      return [`Safety index ${score(r, "prism_risk")} · Quality ${score(r, "prism_quality")}`, fin ? "Debt to equity not used (financial)" : de != null ? `Debt to equity ${nf(de, 2)}` : `Debt to equity ${MINUS}`]; }
    case 4: return [`Growth ${score(r, "prism_fundamental")}`, "Strong results list"];
    default: return null;
  }
}
/** From high: "N.N% below", "At the high" at 0. */
export const fromHighText = (v: unknown): string | null => { const x = num(v); return x == null ? null : Math.abs(x) < 0.05 ? "At the high" : `${nf(Math.abs(x), 1)}% below`; };
/** Setup or pattern: every list the company is on, joined with " · " (task #659, fault 51: no "+N more"); null with none. */
export function setupsText(v: unknown): string | null {
  const xs = Array.isArray(v) ? v.filter((x): x is string => typeof x === "string" && !!x.trim()) : [];
  return xs.length ? xs.join(" · ") : null;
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
  // task #659 (P3): the word the badge shows, from the score to one decimal (64.69 reads 64.7 Average, so the strip and the badges agree)
  const sound = rows.filter((r) => soundPrism(typeof r.prism_final === "number" ? r.prism_final : null)).length;
  // the peer label as the server sends it on every row (sectorread: sr_peer "Leader", sr_lead 1); `lead` kept for older answers
  const leaders = rows.filter((r) => r.sr_peer === "Leader" || r.sr_lead === 1 || r.lead === "leader").length;
  const industries = new Set(rows.map((r) => (typeof r.cls_industry === "string" ? r.cls_industry.trim() : "")).filter(Boolean)).size;
  return { sound, leaders, industries };
}

// ---------- task #660 (09-k rows, 09-s2): each screen's own figure in the key column ----------
const NA = "Not available for this company on the latest close";
const dash = (why: string) => <span className="psx-dash" title={why} aria-label={why}>{MINUS}</span>;
/** A score change as the page writes it: "+12", "−11", "+1.5" (one decimal only when it is not whole). */
export const chgText = (v: number) => { const whole = Math.abs(v - Math.round(v)) < 0.05; const t = signed(whole ? Math.round(v) : v, whole ? 0 : 1); return t === "+0" || t === `${MINUS}0` ? "0" : t; };
/** "+12 → 71": the change, then the score now; the change alone when the score is missing; a dash that says why with no change. */
function chgNode(ch: unknown, now: unknown): ReactNode {
  const c = num(ch), n = num(now);
  if (c == null) return dash("No Prism Fundamental score from a month ago to compare with");
  return <span className="fl-kchg"><span className={"psx3-ret " + (c > 0 ? "up" : c < 0 ? "dn" : "flat")}>{chgText(c)}</span>{n != null && <> <span aria-hidden="true">→</span><span className="p1-sr"> to </span> <b className="fl-kn">{p1(n)}</b></>}</span>;
}
/** "From 59.4 Average on 17 Nov": the score a month ago to one decimal, the band of that shown figure (task #659, fault 11: 79.96 reads 80.0 Strong, never "80 Healthy") and its day, or null. */
function beforeLine(r: PresetRow): string | null {
  const b = num(r.prism_before);
  if (b == null) return null;
  const w = ` ${prismWord1(b)}`;
  const d = typeof r.prism_before_day === "string" ? /^(\d{4})-(\d{2})-(\d{2})/.exec(r.prism_before_day) : null;
  const M = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
  return `From ${p1(b)}${w}${d ? ` on ${Number(d[3])} ${M[Number(d[2]) - 1]}` : ""}`;
}
const pctDownNode = (v: unknown) => { const x = num(v); return x == null ? dash(NA) : <b className="fl-kn">{x === 0 ? "" : MINUS}{nf(Math.abs(x), 1)}%</b>; };
const textNode = (v: unknown, why: string) => (typeof v === "string" && v.trim() ? <span className="fl-ktx">{v.trim()}</span> : Array.isArray(v) && v.length ? <span className="fl-ktx">{v.join(", ")}</span> : dash(why));
const peerNode = (v: unknown) => (typeof v === "string" && v.trim() ? <span className={"psx3-peer is-" + v.trim().toLowerCase().replace(/\s+/g, "-")}>{v.trim()}</span> : dash("No peer label: too few peers in its industry, or not counted"));
/** Short term and Long term as two small labels (the first is the short-term view), each with its reading in the title. */
function trendPair(r: PresetRow): ReactNode {
  const st = num(r.prism_st_score), lt = num(r.prism_lt_score);
  return <span className="fl-ktr"><span title={trendTitle("Short term", st)}><TrendChip v={st} /></span><span title={trendTitle("Long term", lt)}><TrendChip v={lt} /></span></span>;
}
/** "72 · 58": two Prism parts side by side. */
const twoScores = (a: unknown, b: unknown) => { const x = num(a), y = num(b); return x == null && y == null ? dash(NA) : <b className="fl-kn">{x == null ? MINUS : nf(Math.round(x), 0)} · {y == null ? MINUS : nf(Math.round(y), 0)}</b>; };
const scoreLine = (r: PresetRow, parts: [string, string][]) => { const xs = parts.map(([k, w]) => (num(r[k]) == null ? null : `${w} ${k === "prism_final" ? p1(num(r[k])) : nf(Math.round(num(r[k])!), 0)}`)).filter(Boolean); return xs.length ? xs.join(" · ") : null; };
/** Higher-risk list: why the company is on it, in the words of the screen's three rules (a low Risk part, a low Prism score, a deep fall with a long-term downtrend). */
export function riskWhy(r: PresetRow): string | null {
  const risk = num(r.prism_risk), p = num(r.prism_final), hi = num(r.pct_from_high), lt = num(r.prism_lt_score);
  const xs = [risk != null && risk < 40 ? "Low Safety index" : null, p != null && p < 35 ? "Low Prism Fundamental score" : null,
    hi != null && hi >= 40 && lt != null && lt <= -50 ? `${nf(hi, 0)}% below its high, long-term downtrend` : null].filter(Boolean);
  return xs.length ? xs.join(" · ") : null;
}
const RISK_SAY = "The Safety index part of Prism, 0 to 100. Higher is better: a higher Safety index means lower risk.";
/** Each screen's key column: header (14 characters or fewer), its i text, the row field it sorts on, the figure and the second line. */
const KEY_OWN_WORDS: Record<string, [string, string]> = {
  "rating-upgrades": ["Prism change", "How far the Prism Fundamental score rose over the last 30 days, then the score now (for example +12 → 71). The second line is the score a month ago."],
  "rating-downgrades": ["Prism change", "How far the Prism Fundamental score fell over the last 30 days, then the score now (for example −11 → 69). The second line is the score a month ago."],
  "at-52-week-high": ["Below high", "How far the latest close is below the 52-week high."],
  "quality-off-highs": ["From high", "How far the latest close is down from the 52-week high."],
  "both-views-positive": ["Short · Long", "Short term and Long term: Prism's price-trend readings over the last 5 to 20 sessions and over 6 to 18 months, each from −100 to +100. They describe past price moves."],
  bothtech: ["Short · Long", "Short term and Long term: Prism's price-trend readings over the last 5 to 20 sessions and over 6 to 18 months, each from −100 to +100. They describe past price moves."],
  "emerging-tech": ["Sub-theme", "The emerging-tech sub-theme the company belongs to."],
  "sector-leaders-leading": ["Industry rank", "The rank of the company's industry on Sector Rotation (1 is the strongest of the industries ranked). The second line names the industry."],
  "sector-early-leaders": ["Vs peers", "How the share price did over the last 12 months against the other companies of its industry: Leader, In line or Laggard. It describes past moves."],
  "sector-setups-behind": ["List it is on", "The Setups and Chart patterns lists the company is on tonight."],
  strongsafe: ["Safety index", RISK_SAY + " The second line is the Prism Fundamental score."],
  fairvalue: ["Growth · Val.", "Growth & Profitability, then Valuation: two parts of Prism, 0 to 100. Higher is better; a higher Valuation score means a more modest price."],
  weakvalue: ["Valuation", "The Valuation part of Prism, 0 to 100. Higher is better: a higher score means a more modest price. The second line is Growth & Profitability."],
  "value-with-quality": ["Valuation", "The Valuation part of Prism, 0 to 100. Higher is better: a higher score means a more modest price. The second line is Quality and Safety index."],
  "higher-risk-list": ["Safety index", RISK_SAY + " The second line says why the company is on this list."],
  "pattern-rs_before_price": ["Strength line", "How high the strength line (the price divided by the Nifty MidSmallcap 400 or the Nifty 500) went this week: a new 3-month or 52-week high, while the price was under its own high. The second line is its strength rank, 1 to 99."],
};
type KeyOwn = { key: string; value: (r: PresetRow) => ReactNode; line2: (r: PresetRow) => string | null };
const KEY_OWN: Record<string, KeyOwn> = {
  "rating-upgrades": { key: "prism_rise_30d", value: (r) => chgNode(r.prism_rise_30d ?? r.prism_change, r.prism_final), line2: beforeLine },
  "rating-downgrades": { key: "prism_change", value: (r) => chgNode(r.prism_change, r.prism_final), line2: beforeLine },
  "at-52-week-high": { key: "pct_from_high", value: (r) => pctDownNode(r.pct_from_high), line2: (r) => scoreLine(r, [["prism_final", "Prism"]]) },
  "quality-off-highs": { key: "pct_from_high", value: (r) => pctDownNode(r.pct_from_high), line2: (r) => scoreLine(r, [["prism_quality", "Quality"], ["prism_final", "Prism"]]) },
  "both-views-positive": { key: "prism_st_score", value: trendPair, line2: (r) => scoreLine(r, [["prism_final", "Prism"]]) },
  bothtech: { key: "prism_st_score", value: trendPair, line2: (r) => scoreLine(r, [["prism_final", "Prism"]]) },
  "emerging-tech": { key: "sub_theme", value: (r) => textNode(r.sub_theme, "No sub-theme on file for this company"), line2: (r) => scoreLine(r, [["prism_fundamental", "Growth"], ["prism_risk", "Safety index"]]) },
  "sector-leaders-leading": { key: "sr_rank", value: (r) => { const x = num(r.sr_rank), n = num(r.sr_ranked); return x == null ? dash("Its industry has no rank on Sector Rotation this week") : <b className="fl-kn">{nf(x, 0)}{n != null && <small className="fl-kof"> of {nf(n, 0)}</small>}</b>; },
    line2: (r) => (typeof r.sr_industry === "string" && r.sr_industry.trim() ? r.sr_industry.trim() : null) },
  "sector-early-leaders": { key: "sr_peer", value: (r) => peerNode(r.sr_peer), line2: (r) => (typeof r.sr_flag === "string" && r.sr_flag.trim() ? r.sr_flag.trim() : null) },
  "sector-setups-behind": { key: "sr_setups", value: (r) => textNode(r.sr_setups, "Not on a Setups or Chart patterns list tonight"), line2: (r) => (typeof r.sr_industry === "string" && r.sr_industry.trim() ? r.sr_industry.trim() : null) },
  strongsafe: { key: "prism_risk", value: (r) => scoreNode(r.prism_risk), line2: (r) => scoreLine(r, [["prism_final", "Prism"]]) },
  fairvalue: { key: "prism_fundamental", value: (r) => twoScores(r.prism_fundamental, r.prism_valuation), line2: (r) => scoreLine(r, [["prism_final", "Prism"]]) },
  weakvalue: { key: "prism_valuation", value: (r) => scoreNode(r.prism_valuation), line2: (r) => scoreLine(r, [["prism_fundamental", "Growth"]]) },
  "value-with-quality": { key: "prism_valuation", value: (r) => scoreNode(r.prism_valuation), line2: (r) => scoreLine(r, [["prism_quality", "Quality"], ["prism_risk", "Safety index"]]) },
  "higher-risk-list": { key: "prism_risk", value: (r) => scoreNode(r.prism_risk), line2: (r) => (typeof r.risk_why === "string" && r.risk_why ? r.risk_why : riskWhy(r)) },
  "pattern-rs_before_price": { key: "pf1", value: (r) => textNode(r.pf1, "No strength-line high saved for this company"), line2: (r) => { const x = num(r.pf4); return x == null ? null : `Strength rank ${nf(x, 0)}`; } },
};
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
  "quality-fair-price": { header: "P/E vs 5-yr", about: "P/E against its own 5-year median" }, "low-risk-compounders": { header: "Safety index", about: RISK_SAY },
  // task #660 (09-k1 to 09-k25, 09-s2): the screens whose key column showed the first figure of the table (Prism score, Rating status, Prism before)
  ...Object.fromEntries(Object.entries(KEY_OWN_WORDS).map(([id, w]) => [id, { header: w[0], about: w[1] }])),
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
    case 3: return { header: "Safety index", key: "prism_risk", value: (r) => scoreNode(r.prism_risk), line2: (r) => `6M ${sixM(r)} · Quality ${score(r, "prism_quality")}` };
    case 4: return { header: "Result", about: VERDICT_SAY, key: "verdict", value: (r) => verdictCell(r.verdict), line2: (r) => { const s = Array.isArray(r.ar_setups) && typeof r.ar_setups[0] === "string" ? `${r.ar_setups[0]} · ` : ""; return `${s}6M ${sixM(r)}`; } };
  }
  // task #660 (09-k rows, 09-s2): a screen with its own key figure (KEY_OWN) shows it, whatever the first column of its table is
  const mine = KEY_OWN[id];
  if (mine && !d.keyCol && !preset?.keyCol) return { header: KEY_HEADER[id].header, about: KEY_HEADER[id].about, key: mine.key, value: mine.value, line2: mine.line2 };
  const want = d.keyCol ?? preset?.keyCol ?? KEY_DEFAULT[id] ?? null;
  const own = cols.filter(isFigure);
  const found = want ? cols.find((c) => c.key === want) ?? cols.find((c) => c.label === want) ?? null : null;
  const col = found ?? own.find((c) => c.format !== "text") ?? null;
  if (!col) return null;
  // the pack's header only over the column it names; a list whose key column has not come yet keeps that column's own short name
  const named = found || !KEY_DEFAULT[id] ? KEY_HEADER[id] : undefined;
  const rest = own.filter((c) => c.key !== col.key).slice(0, 2);
  const line2 = id === "turnarounds"
    ? (r: PresetRow) => { const a = num(r.prism_month_ago), b = num(r.prism_final); return a != null && b != null ? `Prism ${p1(a)} → ${p1(b)} in a month` : null; }
    : (r: PresetRow) => { const xs = rest.map((c) => { const t = plain(r[c.key], c); return t == null ? null : `${shortLabel(c.label)} ${t}`; }).filter(Boolean); return xs.length ? xs.join(" · ") : null; };
  // 09-s3: every key head says what it is: the pack's note, else the column's full name
  return { header: named?.header ?? shortLabel(col.label), about: named?.about ?? col.label, key: col.key, value: (r) => show(r, col), line2 };
}
