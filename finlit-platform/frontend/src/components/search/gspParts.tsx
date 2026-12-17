// Task #750: the search panel's small pieces, drawn as the pack's reference (reference/source/app.js): logo tiles, the Prism Fundamental ring, the
// trend score ring (number inside, arc clockwise for up, mirrored for down), the table header with its (i) tips, the watchlist star, the spark
// line and the 52-week bar. Colours come from the panel's tokens (styles/gsp750.css); every word describes, none advises.
import { useState } from "react";
import { MINUS } from "../../lib/format";
import { InfoButton } from "../InfoButton";
import { logoSrc } from "./parts";
import { altOf, isCdnLogo } from "../../lib/logoCdn";
import { RATING_WORD, ratingKey, type RatingKey } from "../../lib/searchPanel";
import { bandTip, scoreBand, type TrendTone } from "../../lib/prismTechnical";

/* ---------------------------------------------------------------- numbers */

const fmt = (v: number, d: number) => new Intl.NumberFormat("en-IN", { minimumFractionDigits: d, maximumFractionDigits: d }).format(Math.abs(v));
export const sgn = (v: number | null | undefined, d = 2) => (v == null ? "—" : (v > 0 ? "+" : v < 0 ? MINUS : "") + fmt(v, d));
export const pct = (v: number | null | undefined, d = 2) => (v == null ? "—" : sgn(v, d) + "%");
export const dir = (v: number | null | undefined) => (v == null || v === 0 ? "flat" : v > 0 ? "up" : "dn");
export const inr = (v: number | null | undefined, d = 2) => (v == null ? "—" : (v < 0 ? MINUS : "") + "₹" + fmt(v, d));
export const num = (v: number | null | undefined, d = 1) => (v == null ? "—" : (v < 0 ? MINUS : "") + fmt(v, d));
/** Rupees crore in the site's one spelling (task #660 L): "₹1,34,627 Cr", and "₹13.49 L Cr" from 1,00,000 crore. */
export const cr = (v: number | null | undefined) => (v == null ? "—" : v >= 100000 ? "₹" + fmt(v / 100000, 2) + " L Cr" : "₹" + Math.round(v).toLocaleString("en-IN") + " Cr");
/** The full figure, for a tooltip: "₹13,52,950 Cr". */
export const crFull = (v: number | null | undefined) => (v == null ? "—" : "₹" + Math.round(v).toLocaleString("en-IN") + " Cr");

/* ---------------------------------------------------------------- logos */

const STOPW = /^(of|the|and|&|india|ltd|limited|company|co)$/i;
/** Two letters from the name (never the ticker): "HDFC Bank" -> HB, "Nippon India" -> NI. */
export function initials2(n: string): string {
  const w = n.replace(/\(.*?\)/g, "").replace(/[^A-Za-z0-9& ]/g, " ").split(/\s+/).filter((x) => x && !STOPW.test(x));
  return (((w[0] || "?")[0] || "?") + ((w[1] ? w[1][0] : (w[0] || "")[1]) || "")).toUpperCase();
}
const hue = (n: string) => { let h = 0; for (const c of n) h = (h * 31 + c.charCodeAt(0)) % 360; return h; };
/** The real logo on a light tile (dark theme too), else two initials on a tile tinted from the name. */
export function Logo({ name, src, round, size }: { name: string; src?: string | null; round?: boolean; size?: "sm" | "md" | "lg" }) {
  const [broken, setBroken] = useState(false);
  const [onAlt, setOnAlt] = useState(false);
  const alt = src ? altOf(src) : null;
  const cls = `gsp-lg${round ? " round" : ""}${size ? " lg-" + size : ""}`;
  if (src && !broken) {
    const cur = onAlt && alt ? alt : src;
    return <span className={cls + " img"} aria-hidden="true"><img key={cur} src={logoSrc(cur)} alt="" loading="lazy" decoding="async" referrerPolicy={isCdnLogo(cur) ? "strict-origin" : "no-referrer"} onError={() => (alt && !onAlt ? setOnAlt(true) : setBroken(true))} /></span>;
  }
  return <span className={cls} style={{ "--h": hue(name) } as React.CSSProperties} aria-hidden="true">{initials2(name)}</span>;
}
const I = {
  index: <><path d="M3 17l5-5 4 3 8-8" /><path d="M15 7h5v5" /></>,
  news: <><rect x="3" y="4" width="18" height="16" rx="2" /><path d="M7 8h10M7 12h10M7 16h6" /></>,
  page: <><rect x="4" y="3" width="16" height="18" rx="2" /><path d="M8 8h8M8 12h8M8 16h5" /></>,
  doc: <><path d="M4 5a2 2 0 0 1 2-2h12v16H6a2 2 0 0 0-2 2z" /><path d="M4 19V5" /></>,
};
export function IconTile({ kind, size }: { kind: keyof typeof I; size?: "lg" }) {
  return <span className={`gsp-lg ico${size ? " lg-" + size : ""}`} aria-hidden="true"><svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8">{I[kind]}</svg></span>;
}

/* ---------------------------------------------------------------- rings */

export const RATING_CLASS: Record<RatingKey, string> = { S: "r-s", H: "r-h", A: "r-a", W: "r-w", P: "r-p" };
/** A 0-100 score as a ring in its rating colour (Strong, Healthy, Average, Weak, Poor), the number inside. */
export function Ring({ v, rk, size = 34, w = 3.5 }: { v: number | null; rk: RatingKey | null; size?: number; w?: number }) {
  const r = (size - w) / 2, c = 2 * Math.PI * r, f = v == null ? 0 : Math.max(0, Math.min(100, v)) / 100;
  return (
    <span className={`gsp-ring ${rk ? RATING_CLASS[rk] : "r-n"}`} style={{ width: size, height: size }}>
      <svg width={size} height={size} viewBox={`0 0 ${size} ${size}`} aria-hidden="true">
        <circle cx={size / 2} cy={size / 2} r={r} fill="none" className="rtrk" strokeWidth={w} />
        <circle cx={size / 2} cy={size / 2} r={r} fill="none" className="arc" strokeWidth={w} strokeLinecap="round" strokeDasharray={`${(c * f).toFixed(1)} ${c.toFixed(1)}`} transform={`rotate(-90 ${size / 2} ${size / 2})`} />
      </svg>
      <b>{v == null ? "–" : Math.round(v)}</b>
    </span>
  );
}
export type TrendCls = "up" | "dn" | "flat";
export const trendCls = (t: TrendTone): TrendCls => (t === "strongpos" || t === "pos" ? "up" : t === "strongneg" || t === "neg" ? "dn" : "flat");
const BAND_WORD: Record<TrendTone, string> = { strongpos: "Strong uptrend", pos: "Uptrend", neutral: "Sideways", neg: "Downtrend", strongneg: "Strong downtrend", na: "Not available" };
export const trendWord = (v: number | null) => BAND_WORD[scoreBand(v)];
const TICON: Record<TrendCls, React.ReactNode> = {
  up: <><path d="M2 11.5 6 7.5l2.6 2.4L13.5 4.5" /><path d="M9.8 4.5h3.7v3.7" /></>,
  dn: <><path d="M2 4.5 6 8.5l2.6-2.4 4.9 5.4" /><path d="M9.8 11.5h3.7V7.8" /></>,
  flat: <><path d="M2 8h11.5" /><path d="M10.5 5 13.5 8l-3 3" /></>,
};
export const TrendIcon = ({ v, size = 12 }: { v: number | null; size?: number }) =>
  v == null ? null : <svg className="ti" width={size} height={size} viewBox="0 0 16 16" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">{TICON[trendCls(scoreBand(v))]}</svg>;
/** The trend score ring: the signed score inside, the arc as long as the score's strength, clockwise for up and mirrored for down. */
export function TrendRing({ v, size = 36, w = 3.5 }: { v: number | null; size?: number; w?: number }) {
  if (v == null) return <span className="gsp-tsr none" style={{ width: size, height: size }}><b>—</b></span>;
  const tone = scoreBand(v), cl = trendCls(tone), strong = tone === "strongpos" || tone === "strongneg";
  const r = (size - w) / 2, c = 2 * Math.PI * r, f = Math.max(0.05, Math.min(1, Math.abs(v) / 100));
  const n = Math.round(v), txt = (n > 0 ? "+" : n < 0 ? MINUS : "") + Math.abs(n);
  return (
    <span className={`gsp-tsr ${cl}${strong ? " strong" : ""}`} style={{ width: size, height: size }}>
      <svg width={size} height={size} viewBox={`0 0 ${size} ${size}`} aria-hidden="true">
        <circle cx={size / 2} cy={size / 2} r={r} className="bg" strokeWidth={w} />
        <g transform={v < 0 ? `translate(${size} 0) scale(-1 1)` : undefined}>
          <circle cx={size / 2} cy={size / 2} r={r} fill="none" className="arc" strokeWidth={w} strokeLinecap="round" strokeDasharray={`${(c * f).toFixed(1)} ${c.toFixed(1)}`} transform={`rotate(-90 ${size / 2} ${size / 2})`} />
        </g>
      </svg>
      <b className={txt.length > 3 ? "l4" : undefined}>{txt}</b>
    </span>
  );
}
export const trendTitle = (label: "Short-term" | "Long-term", v: number | null) =>
  v == null ? `${label} trend: not available` : `${label} trend: ${trendWord(v)} (${sgn(v, 0)} on a −100 to +100 scale) — ${bandTip(scoreBand(v))}`;

/* ---------------------------------------------------------------- cells */

/** What a row shows where a score is not open to this visitor: a lock and why (pack 05 D-04: the team decides; until then Gold only). */
export type Locked = null | "visitor" | "member";
export const lockWord = (l: Locked) => (l === "visitor" ? "Sign in to see" : "Gold plan");
export function LockCell({ locked, what }: { locked: Exclude<Locked, null>; what: string }) {
  return (
    <span className="c-f lock" title={`${what} comes with the Gold plan${locked === "visitor" ? ". Sign in to see your plan." : "."}`}>
      <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" aria-hidden="true"><rect x="5" y="11" width="14" height="10" rx="2" /><path d="M8 11V8a4 4 0 0 1 8 0v3" /></svg>
      <span>{lockWord(locked)}</span>
    </span>
  );
}
export function ScoreCell({ v, label, none = "Not rated yet", locked = null, what = "Prism Fundamental" }: { v: number | null; label: string | null; none?: string; locked?: Locked; what?: string }) {
  if (locked) return <LockCell locked={locked} what={what} />;
  const rk = ratingKey(v, label);
  if (v == null || !rk) return <span className="c-f none">{none}</span>;
  return <span className={`c-f stk ${RATING_CLASS[rk]}`}><Ring v={v} rk={rk} /><span className="rw">{RATING_WORD[rk]}</span></span>;
}
export function TrendCell({ v, which, locked = null }: { v: number | null; which: "st" | "lt"; locked?: Locked }) {
  const label = which === "st" ? "Short-term" : "Long-term";
  if (locked) return <span className={`c-t c-${which} flat stk dc lock`} title={`${label} trend comes with the Gold plan`}><span className="gsp-tw">—</span><span className="gsp-tl">{which === "st" ? "Short" : "Long"}</span></span>;
  const cl = v == null ? "flat" : trendCls(scoreBand(v));
  return (
    <span className={`c-t c-${which} ${cl} stk dc`} title={trendTitle(label, v)}>
      <TrendRing v={v} />
      <span className="gsp-tw">{v == null ? "—" : <><TrendIcon v={v} />{trendWord(v)}</>}</span>
      <span className="gsp-tl">{which === "st" ? "Short" : "Long"}</span>
    </span>
  );
}

/* ---------------------------------------------------------------- tips and the table header */

export const TIPS: Record<string, string> = {
  "Prism Fundamental": "A 0–100 score built only from the company’s filings: growth & profit, valuation, quality and risk. Price moves do not change it.",
  "Short-term trend": "Technical short term, 5–20 sessions. Describes recent price and trend behaviour from past prices; it does not predict prices and is not a recommendation. Kept apart from Prism Fundamental. Updated after every close.",
  "Long-term trend": "Technical long term, 6–18 months. Describes price and trend behaviour from past prices; it does not predict prices and is not a recommendation. Kept apart from Prism Fundamental. Updated after every close.",
  "Fund score": "FinLit’s 0–100 fund rating from performance, risk, cost and quality, compared with funds in the same category.",
};
export function Tip({ t, text, label }: { t?: string; text?: string; label?: string }) {
  const body = text ?? (t ? TIPS[t] : "");
  if (!body) return null;
  return <InfoButton className="gsp-ib" label={label ?? `What is ${t}?`} data-tip={body} onClick={(e) => e.stopPropagation()} />;
}
export const TH: Record<"stock" | "fund" | "etf", string[]> = {
  stock: ["Price · today", "Prism Fundamental", "Short-term trend", "Long-term trend"],
  fund: ["NAV · today", "Fund score", "1Y return", "3Y a year"],
  etf: ["Price · today", "1Y return", "3Y a year", "Traded a day"],
};
export function TableHead({ kind }: { kind: "stock" | "fund" | "etf" }) {
  return <div className={`gsp-th t-${kind}`} aria-hidden="true"><span /><span />{TH[kind].map((t) => <span key={t}>{t}<Tip t={t} /></span>)}<span /></div>;
}

/* ---------------------------------------------------------------- star, spark, range */

export const StarSvg = ({ on, size = 15 }: { on: boolean; size?: number }) => (
  <svg width={size} height={size} viewBox="0 0 24 24" fill={on ? "currentColor" : "none"} stroke="currentColor" strokeWidth="2" aria-hidden="true"><path d="M12 3l2.8 5.7 6.2.9-4.5 4.4 1 6.2L12 17.3 6.5 20.2l1-6.2L3 9.6l6.2-.9z" /></svg>
);
export function RowStar({ on, name, onToggle }: { on: boolean; name: string; onToggle: () => void }) {
  return (
    <button className={`gsp-rstar${on ? " on" : ""}`} type="button" aria-pressed={on} aria-label={`${on ? "Remove" : "Add"} ${name} ${on ? "from" : "to"} watchlist`} title={on ? "In your watchlist" : "Add to watchlist"}
      onClick={(e) => { e.stopPropagation(); onToggle(); }}><StarSvg on={on} /></button>
  );
}
let sparkN = 0;
export function Spark({ values, up, w = 360, h = 64, mini }: { values: number[]; up: boolean; w?: number; h?: number; mini?: boolean }) {
  const [id] = useState(() => "gspg" + ++sparkN);
  const v = values.filter((x) => Number.isFinite(x));
  if (v.length < 2) return null;
  const mn = Math.min(...v), mx = Math.max(...v), r = mx - mn || 1;
  const pts = v.map((x, i) => [(i / (v.length - 1)) * w, mini ? h - 2 - ((x - mn) / r) * (h - 6) : h - 4 - ((x - mn) / r) * (h - 10)]);
  const d = pts.map((p, i) => (i ? "L" : "M") + p[0].toFixed(1) + " " + p[1].toFixed(1)).join(" ");
  const last = pts[pts.length - 1];
  return (
    <svg className={`gsp-spk ${up ? "up" : "dn"}`} viewBox={`0 0 ${w} ${h}`} preserveAspectRatio="none" aria-hidden="true">
      {!mini && <defs><linearGradient id={id} x1="0" x2="0" y1="0" y2="1"><stop offset="0" stopColor="currentColor" stopOpacity=".18" /><stop offset="1" stopColor="currentColor" stopOpacity="0" /></linearGradient></defs>}
      <path d={`${d} L${w} ${h} L0 ${h} Z`} fill={mini ? "currentColor" : `url(#${id})`} opacity={mini ? 0.09 : undefined} />
      <path d={d} fill="none" stroke="currentColor" strokeWidth={mini ? 1.6 : 1.8} vectorEffect="non-scaling-stroke" strokeLinejoin="round" />
      {!mini && <circle cx={last[0] - 2} cy={last[1]} r="3" fill="currentColor" />}
    </svg>
  );
}
/** The 52-week range: the bar, where today sits, and how far below the high. The stored range is worked out after a close, so a price
 *  beyond it (a new high or low today) widens it: the card never shows a high below the price (task #750, seen live on INDO-MIM, 17 Dec). */
export function Range52({ lo: lo0, hi: hi0, v }: { lo: number | null; hi: number | null; v: number | null }) {
  if (lo0 == null || hi0 == null || v == null) return null;
  const lo = Math.min(lo0, v), hi = Math.max(hi0, v);
  if (hi <= lo) return null;
  const p = Math.max(0, Math.min(100, ((v - lo) / (hi - lo)) * 100)), off = (v / hi - 1) * 100;
  return (
    <div className="gsp-rng">
      <div className="bar" role="img" aria-label={`52-week range: low ${inr(lo)}, high ${inr(hi)}, now ${inr(v)}`}><i style={{ left: `${p}%` }} /></div>
      <div className="ends"><span>52W low <b className="num">{inr(lo)}</b></span><span>{off < -0.5 ? `${num(Math.abs(off))}% below high` : "At 52W high"}</span><span>High <b className="num">{inr(hi)}</b></span></div>
    </div>
  );
}
export const SearchSvg = () => <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" aria-hidden="true"><circle cx="11" cy="11" r="7" /><path d="m20 20-3.5-3.5" /></svg>;
export const XSvg = ({ size = 16 }: { size?: number }) => <svg width={size} height={size} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.2" aria-hidden="true"><path d="M6 6l12 12M18 6 6 18" /></svg>;
export const BackSvg = () => <svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.2" aria-hidden="true"><path d="M15 5l-7 7 7 7" /></svg>;
export const ClockSvg = () => <svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.2" aria-hidden="true"><circle cx="12" cy="12" r="9" /><path d="M12 7v5l3 2" /></svg>;
export const FilterSvg = () => <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" aria-hidden="true"><path d="M4 6h16M7 12h10M10 18h4" /></svg>;
export const Chev = ({ d }: { d: -1 | 1 }) => <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.2" aria-hidden="true"><path d={d < 0 ? "M15 5l-7 7 7 7" : "M9 5l7 7-7 7"} /></svg>;
