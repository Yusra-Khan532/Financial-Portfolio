// Task #710 (Results page pack of 13 Dec 2026, 04_data_rules_and_formats.md §1-§3): the number formats, company lines, result marks and the table's cell
// rules, ported from the approved preview (reference/results_logic.js: money, rupee, pct, plain, pts, cell, rowObj). Pure functions, so the rules are tested
// on their own. Every figure is the server's (GET /api/results/quarter); this file only writes it out. Describes; never advice.
import { ENDED_WHY, todayIST, type QRow } from "../../../lib/qresults";
import { displayName } from "../../../lib/displayName";
import { shortName } from "../../../lib/companyLabel";
/** Task #710 (team note of 17 Dec 2026, the page rulebook; as on the Dashboard, #748): a company name on Results drops a trailing "Ltd" / "Limited"; the
 *  rest of the name is kept as the site writes it, and the full registered name stays on hover. Search and sorting use the full name (on the server). */
export const coName = (n: string | null | undefined): string => shortName(displayName(n));
/** A calendar day's label from the server (an NSE symbol, or the name of a BSE-only company, as filed): only a trailing "Ltd" / "Limited" goes; a symbol is never re-cased. */
export const dayName = (x: string): string => shortName(x) || x;

export const MINUS = "−";
export const DASH = "–";   // "–": no figure
const MON = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
const WD = ["Sun", "Mon", "Tue", "Wed", "Thu", "Fri", "Sat"];
type N = number | null | undefined;

/** Indian digit grouping of a whole number: 1,21,401. The sign is U+2212. */
export function inGroup(n: number): string {
  const neg = n < 0;
  let s = String(Math.round(Math.abs(n)));
  if (s.length > 3) {
    const last = s.slice(-3);
    let rest = s.slice(0, -3);
    const parts: string[] = [];
    while (rest.length > 2) { parts.unshift(rest.slice(-2)); rest = rest.slice(0, -2); }
    if (rest) parts.unshift(rest);
    s = parts.join(",") + "," + last;
  }
  return (neg && s !== "0" ? MINUS : "") + s;
}
/** ₹ crore: 100 and more whole with Indian grouping, 10 to 99.9 one decimal, under 10 two decimals. */
export const money = (n: N): string => {
  if (n == null || !Number.isFinite(n)) return DASH;
  const a = Math.abs(n);
  if (a >= 100) return inGroup(n);
  return (n < 0 ? MINUS : "") + (a >= 10 ? a.toFixed(1) : a.toFixed(2));
};
/** Prices: two decimals with Indian grouping (3,409.00 · 1,20,145.50). */
export const rupee = (n: N): string => {
  if (n == null || !Number.isFinite(n)) return DASH;
  const [whole, dec] = Math.abs(n).toFixed(2).split(".");
  return (n < 0 ? MINUS : "") + inGroup(Number(whole)) + "." + dec;
};
/** Growth: one decimal with its sign; beyond ±999% a capped text. */
export const pct = (n: N): string => {
  if (n == null || !Number.isFinite(n)) return DASH;
  if (n > 999) return ">+999%";
  if (n < -999) return "<" + MINUS + "999%";
  const [whole, dec] = Math.abs(n).toFixed(1).split(".");
  const zero = Number(whole) === 0 && Number(dec) === 0;
  return (zero ? "" : n > 0 ? "+" : n < 0 ? MINUS : "") + inGroup(Number(whole)) + "." + dec + "%";
};
/** Margins: one decimal; beyond ±100% "n.m." (not meaningful: revenue too small). */
export const plain = (n: N): string => {
  if (n == null || !Number.isFinite(n)) return DASH;
  if (Math.abs(n) > 100) return "n.m.";
  return (n < 0 && Math.abs(n) >= 0.05 ? MINUS : "") + Math.abs(n).toFixed(1) + "%";
};
/** Margin change in points, "▲ 5.3 pts" / "▼ 25.4 pts"; empty beyond ±100 points or without a figure. */
export const pts = (n: N): string => {
  if (n == null || !Number.isFinite(n) || Math.abs(n) > 100) return "";
  return (n > 0 ? "▲ " : n < 0 ? "▼ " : "") + Math.abs(n).toFixed(1) + " pts";
};
/** Signed points for an industry or market figure: "+1.2 pts" / "−0.8 pts". */
export const sPts = (n: N): string => (n == null ? DASH : (n > 0 ? "+" : n < 0 ? MINUS : "") + Math.abs(n).toFixed(1) + " pts");
/** EPS: two decimals with the minus sign. */
export const epsText = (n: N): string => (n == null || !Number.isFinite(n) ? DASH : (n < 0 ? MINUS : "") + Math.abs(n).toFixed(2));
export const tone = (n: N): "up" | "dn" | "mut" => (n == null ? "mut" : n > 0 ? "up" : n < 0 ? "dn" : "mut");
/** A whole share in per cent with Indian grouping: "37%". */
export const share = (n: N): string => (n == null ? DASH : `${Math.round(n)}%`);
export const count = (n: N): string => (n == null ? DASH : inGroup(n));

// ------------------------------------------------------------------ dates (plain YYYY-MM-DD text, so no time zone can move a day)
const parts = (iso: string) => ({ y: Number(iso.slice(0, 4)), m: Number(iso.slice(5, 7)), d: Number(iso.slice(8, 10)) });
const wdOf = (iso: string) => WD[new Date(iso.slice(0, 10) + "T00:00:00Z").getUTCDay()];
/** "10 Dec" (the Declared column). */
export const dShort = (iso: string): string => { const p = parts(iso); return Number.isFinite(p.d) && p.m >= 1 ? `${p.d} ${MON[p.m - 1]}` : iso; };
/** "Thu, 10 Dec" (long form, the row details and day headings). */
export const dLong = (iso: string): string => `${wdOf(iso)}, ${dShort(iso)}`;
/** "Thu 10 Dec" (calendar and tip titles). */
export const dTitle = (iso: string): string => `${wdOf(iso)} ${dShort(iso)}`;
/** A week's label: "7–13 Dec", or "30 Nov–6 Dec" across two months. */
export function weekLabel(from: string, to: string): string {
  const a = parts(from), b = parts(to);
  if (from === to) return dShort(from);
  return a.m === b.m ? `${a.d}–${b.d} ${MON[b.m - 1]}` : `${dShort(from)}–${dShort(to)}`;
}
export const monthName = (iso: string): string => ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"][parts(iso).m - 1] ?? "";
/** "13 Dec, 10:40 am" in India time, from an ISO time. */
export function updatedText(iso: string | null | undefined): string {
  if (!iso) return "";
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return "";
  const p = new Intl.DateTimeFormat("en-GB", { timeZone: "Asia/Kolkata", day: "numeric", month: "short", hour: "numeric", minute: "2-digit", hour12: true }).formatToParts(d);
  const g = (t: string) => p.find((x) => x.type === t)?.value ?? "";
  return `${g("day")} ${g("month")}, ${g("hour")}:${g("minute")} ${g("dayPeriod").toLowerCase()}`;
}

// ------------------------------------------------------------------ the company cell
export const isBse = (symbol: string) => /^\d+$/.test(symbol);
/** A stored industry that is really a fallback ("Macro sector: Industrials", "Sector: Energy"): live bug C3. */
export const isFallbackIndustry = (s: string | null | undefined) => !s || /^(macro sector|sector|industry)\s*:/i.test(s.trim()) || /^industry not set$/i.test(s.trim());
/** The industry the second line names: the NSE industry, or the sector alone when the industry is missing. Never fallback text. */
export function industryOf(r: Pick<QRow, "industry" | "sector">): string {
  if (!isFallbackIndustry(r.industry)) return (r.industry as string).trim();
  const m = (r.industry || "").match(/^(?:macro sector|sector)\s*:\s*(.+)$/i);
  return (r.sector || m?.[1] || "").trim();
}
/** Title and second line. Task #710 send-back of 17 Dec 2026 (point 8, "show the company name first, as in #246"): every company leads with its name
 *  (the site's display form, lib/displayName); the small line is "SYMBOL · Industry", or "BSE 531997 · Industry" for a BSE-only company (numeric code).
 *  A company with no stored name keeps its code as the title. */
export function coLines(r: Pick<QRow, "symbol" | "name" | "industry" | "sector">): { title: string; full: string; sub: string; bse: boolean } {
  const bse = isBse(r.symbol), ind = industryOf(r);
  const code = bse ? `BSE ${r.symbol}` : r.symbol;
  const name = coName(r.name);
  const title = name || code;
  const first = name ? code : "";
  return { title, full: displayName(r.name) || title, sub: [first, ind].filter(Boolean).join(" · "), bse };
}
export const initials = (r: Pick<QRow, "symbol" | "name">) => ((displayName(r.name) || r.symbol).replace(/[^A-Za-z]/g, "") || r.symbol).slice(0, 2).toUpperCase();
export const TINTS = ["#E7EFE9", "#EFE8D7", "#E6EDF2", "#F2E7E1", "#ECE8F1", "#E9EEE3"];

// ------------------------------------------------------------------ the result (against its industry)
export type Verdict = "Strong" | "Good" | "In line" | "Weak" | "Poor" | "Loss";
export const VERDICTS: Verdict[] = ["Strong", "Good", "In line", "Weak", "Poor", "Loss"];
export const VCLS: Record<Verdict, string> = { Strong: "v-strong", Good: "v-good", "In line": "v-inline", Weak: "v-weak", Poor: "v-poor", Loss: "v-loss" };
export const VRANK: Record<Verdict, number> = { Strong: 6, Good: 5, "In line": 4, Weak: 3, Poor: 2, Loss: 1 };
type Check = "up" | "flat" | "down" | "loss" | null | undefined;
export type Checks = { rev?: Check; profit?: Check; margin?: Check } | null | undefined;
export type Row = QRow & { verdict?: Verdict | null; checks?: Checks; notJudgedWhy?: string | null };
export type Mark = { t: string; m: string; c: string; tt: string };
const MARK: Record<string, [string, string, string]> = { up: ["▲", "up", "better than typical"], down: ["▼", "dn", "worse than typical"], flat: ["●", "mut", "close to typical"], loss: ["✕", "dn", "a loss"], none: [DASH, "mut", "no figure"] };
/** The three marks, Rev · Profit · Margin, in fixed slots. */
export function marks(c: Checks): Mark[] {
  return (["rev", "profit", "margin"] as const).map((k, i) => {
    const m = MARK[(c && c[k]) || "none"] ?? MARK.none;
    return { t: ["Rev", "Profit", "Margin"][i], m: m[0], c: m[1], tt: `${["Revenue growth", "Profit growth", "Margin change"][i]}: ${m[2]}` };
  });
}
/** What the Result cell holds. "none": figures not out yet (meeting held or ahead); "nj": figures but no label, with the reason. */
export type ResultKind = { kind: "judged"; label: Verdict; flag: boolean } | { kind: "nj"; why: string } | { kind: "none"; text: string; short: string; title: string } | { kind: "locked" };
export function resultOf(r: Row): ResultKind {
  if (r.locked) return { kind: "locked" };
  if (!r.hasNumbers) {
    if (r.status === "due") return { kind: "none", text: `Due ${dShort(r.date)}`, short: `Due ${dShort(r.date)}`, title: `Board meeting on ${dLong(r.date)}; the results are still to come` };
    const met = metLine(r);
    return met ? { kind: "none", text: met, short: met, title: `Board meeting held on ${dLong(r.date)}; ${r.awaitingWhy === "ended" ? ENDED_WHY : r.awaitingWhy === "provider" ? "the data provider has not published the figures yet" : "the figures are not in FinLit's data yet"}` }
      : { kind: "none", text: "Figures not out yet", short: "Not out yet", title: `Board meeting on ${dLong(r.date)}; the figures are not published yet` };
  }
  if (r.verdict) return { kind: "judged", label: r.verdict, flag: !!r.flagged };
  return { kind: "nj", why: r.notJudgedWhy || (r.revenueYoY == null ? "No year-ago figures" : "No year-ago profit") };
}
/** Task #710 send-back point 7: once the board-meeting date has passed and no figures are filed, the row says so ("Board met 14 Dec · figures not filed
 *  yet") instead of "Figures not out yet". On the meeting day itself the figures may still come that day, so it stays "not out yet". */
export function metLine(r: Pick<QRow, "date" | "status" | "hasNumbers">, today = todayIST()): string | null {
  if (r.hasNumbers || r.status !== "awaiting" || !r.date || r.date >= today) return null;
  return `Board met ${dShort(r.date)} · figures not filed yet`;
}
/** "Figures not out yet · board meeting 10 Dec" (phone cards); "Board met 14 Dec · figures not filed yet" once the date has passed. */
export const noneLine = (r: Row, today = todayIST()) => (r.status === "due" ? `Due · board meeting ${dShort(r.date)}` : metLine(r, today) ?? `Figures not out yet · board meeting ${dShort(r.date)}`);
/** The flag sentence of the row details. */
export const whyFlag = (r: Row) => `Sales and profit moved apart: revenue ${pct(r.revenueYoY)}, profit ${pct(r.profitYoY)} on a year ago.`;

// ------------------------------------------------------------------ table cells (reference `cell`)
export type ColKey = "date" | "mcap" | "rev" | "revY" | "op" | "opY" | "opm" | "np" | "prY" | "npm" | "eps" | "price" | "below52" | "ath";
export type Cell = { v: string; c: string; t?: string; sub?: { pre?: string; v: string; c: string } | null; s?: string; bar?: number | null; band?: string };
const E: Cell = { v: DASH, c: "n mut" };
const P52: [number, number, string][] = [[0, 5, "0–5%"], [5, 10, "5–10%"], [10, 15, "10–15%"], [15, 20, "15–20%"], [20, 30, "20–30%"], [30, 40, "30–40%"], [40, 50, "40–50%"], [50, 1000, "More than 50%"]];
const qoq = (n: N) => (n == null ? null : { pre: "QoQ ", v: pct(n), c: tone(n) });
export function cellOf(r: Row, k: ColKey): Cell {
  switch (k) {
    case "date": return { v: dShort(r.date), c: "n mut" };
    case "mcap": return { v: money(r.marketCap), c: r.marketCap == null ? "n mut" : "n" };
    case "price": return { v: rupee(r.price), c: r.price == null ? "n mut" : "n" };
    case "ath": {
      if (r.belowAth == null) return { v: DASH, c: "n mut", t: "Price history is not loaded yet, so this cannot be worked out", s: "No data" };
      return { v: r.belowAth === 0 ? "At high" : r.belowAth.toFixed(1) + "%", c: "n pp", bar: Math.min(100, r.belowAth), s: r.ath == null ? "" : "High ₹" + rupee(r.ath) };
    }
    case "below52": {
      if (r.below52 == null) return { ...E, t: r.price == null ? "No current price is held for this company" : "No 52-week high is held for this company" };
      const b = P52.find(([lo, hi]) => r.below52! >= lo && r.below52! < hi);
      return { v: r.below52 === 0 ? "At high" : r.below52.toFixed(1) + "%", c: "n pp", band: r.below52 === 0 ? "At the high" : b?.[2] ?? "", bar: Math.min(100, r.below52), s: r.high52 == null ? "" : "High ₹" + rupee(r.high52) };
    }
  }
  if (!r.hasNumbers) return E;
  switch (k) {
    case "rev": return { v: money(r.revenue), c: r.revenue == null ? "n mut" : "n" };
    case "op": return { v: money(r.operatingProfit), c: r.operatingProfit == null ? "n mut" : "n" };
    case "np": return { v: money(r.netProfit), c: r.netProfit == null ? "n mut" : "n" };
    case "eps": return { v: epsText(r.eps), c: r.eps == null ? "n mut" : "n" };
    case "revY": return { v: pct(r.revenueYoY), c: "n g " + tone(r.revenueYoY), t: r.revenueYoY == null ? "No figure for the same quarter last year" : "", sub: qoq(r.revenueQoQ) };
    case "opY": return { v: pct(r.opYoY), c: "n g " + tone(r.opYoY), t: r.opYoY == null ? (r.opYoYWhy || "No figure for the same quarter last year") : "", sub: qoq(r.opQoQ) };
    case "prY": {
      const lossNow = r.netProfit != null && r.netProfit < 0;
      return { v: lossNow && r.profitYoY == null ? "Loss" : pct(r.profitYoY), c: "n g " + (lossNow ? "dn" : tone(r.profitYoY)), t: r.profitYoY == null && !lossNow ? "No figure for the same quarter last year" : "", sub: qoq(r.profitQoQ) };
    }
    case "opm": return { v: plain(r.opm), c: "n b" + (r.opm == null ? " mut" : ""), t: r.opm != null && Math.abs(r.opm) > 100 ? "Not meaningful: revenue is too small" : "" };
    case "npm": {
      const nm = r.npm != null && Math.abs(r.npm) > 100;
      return { v: plain(r.npm), c: "n b" + (r.npm == null ? " mut" : ""), t: nm ? "Not meaningful: revenue is too small next to profit" : "", sub: nm || r.npmChange == null || !pts(r.npmChange) ? null : { v: pts(r.npmChange), c: tone(r.npmChange) } };
    }
  }
  return E;
}
/** Net profit growth as the phone card and detail boxes write it ("Loss" when the company lost money and there is no year-ago growth). */
export const profitGrowth = (r: Row) => (r.netProfit != null && r.netProfit < 0 && r.profitYoY == null ? "Loss" : pct(r.profitYoY));
export const profitTone = (r: Row) => (r.netProfit != null && r.netProfit < 0 ? "dn" : tone(r.profitYoY));
