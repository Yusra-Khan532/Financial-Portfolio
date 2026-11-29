// Trading Lab > Order Flow > Global > Market mood > World news tone (docs/TRADING-LAB.md "World news tone"; backend lab/gtone.py).
// The GDELT Project's machine score of news wording (−100 to +100) for the world economy, nine market topics and four Indian ones: the tone
// of the last 24 hours and 7 days against each topic's own 90 days (a percentile), the article count against a usual day, a 90-day daily tone
// line and the last day's headlines. It describes the measured tone of what was published; it never says what markets do next.
import { useMemo, useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { ApiError, apiGet } from "../../lib/api";
import { useTip } from "./FlowTips";
import { ChartZoom } from "../ChartZoom";

export type ToneWin = { tone: number | null; articles: number | null; from: string | null; to: string | null; pct: number | null; stretches?: number };
export type ToneHead = { title: string; url: string; domain: string; seen: string | null; country: string | null; tone: number | null };
export type ToneTopic = {
  key: string; name: string; about: string; group: string; query: string;
  day: ToneWin; week: ToneWin;
  range: { days: number; from: string | null; to: string | null; low: number | null; high: number | null; median: number | null };
  volume: { day: number | null; medianDay: number | null; ratio: number | null; pct: number | null };
  spark: [string, number, number | null][]; chart: [number, number][]; headlines: ToneHead[];
  at: { hours: string | null; days: string | null; headlines: string | null }; errors: Record<string, string>; missing: string[];
};
export type WorldToneData = { ready: boolean; at: string | null; groups: { key: string; name: string }[]; topics: ToneTopic[]; source: string;
  minArticles: number; windowDays: number; notes: string[]; asOf: string };

const getTone = () => apiGet<WorldToneData>("/api/lab/mood/tone");
const SHOW = 5;

/** −1.84 / +0.32 (two decimals, a real minus sign). */
export const tn = (v: number | null | undefined) => (v == null ? "—" : `${v > 0 ? "+" : v < 0 ? "−" : ""}${Math.abs(v).toFixed(2)}`);
export const ordinal = (n: number) => { const s = n % 100 >= 11 && n % 100 <= 13 ? "th" : ({ 1: "st", 2: "nd", 3: "rd" } as Record<number, string>)[n % 10] ?? "th"; return `${n}${s}`; };
const MON = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
/** "2026-11-26" → "26 Nov"; "2026-11-26T03:00Z" → "26 Nov 03:00 UTC" (GDELT's clock is UTC). */
export const when = (iso: string | null | undefined) => {
  if (!iso) return "—";
  const d = `${Number(iso.slice(8, 10))} ${MON[Number(iso.slice(5, 7)) - 1]}`;
  return iso.length > 10 ? `${d} ${iso.slice(11, 16)} UTC` : d;
};
const side = (pct: number | null) => (pct == null ? "" : pct <= 20 ? "loss" : pct >= 80 ? "gain" : "");

/** How the tone compares with the topic's own 90 days, in words: never what happens next. */
export function toneWords(pct: number | null): string {
  if (pct == null) return "";
  return pct <= 20 ? "read more negative than usual" : pct >= 80 ? "read more positive than usual" : "read within their usual range";
}
export function volumeWords(ratio: number | null): string {
  if (ratio == null) return "";
  return ratio >= 1.5 ? "more articles than on a usual day" : ratio <= 0.67 ? "fewer articles than on a usual day" : "about as many articles as on a usual day";
}
/** "Articles about oil read more negative than usual: 12th percentile of 88 days." */
export function toneLine(t: ToneTopic): string {
  if (t.day.tone == null) return t.missing[0] ? `Articles about ${t.about}: ${t.missing[0]}.` : `Articles about ${t.about}: no figure yet.`;
  if (t.day.pct == null) return `Articles about ${t.about}: tone ${tn(t.day.tone)} over the last 24 hours (${t.day.articles} articles); ${t.missing[0] ?? "no 90-day comparison yet"}.`;
  return `Articles about ${t.about} ${toneWords(t.day.pct)}: ${ordinal(t.day.pct)} percentile of ${t.range.days} days.`;
}
/** The line above the cards: how many topics sit low, in the middle and high in their own range. */
export function summaryLine(d: WorldToneData): string {
  const p = d.topics.map((t) => t.day.pct).filter((v): v is number => v != null);
  if (!p.length) return "";
  const lo = p.filter((v) => v <= 20).length, hi = p.filter((v) => v >= 80).length;
  return `Last 24 hours, against each topic's own ${d.windowDays} days: ${lo} of ${p.length} topics read more negative than usual, ${hi} more positive, ${p.length - lo - hi} within their usual range`;
}

function WinRows({ label, w, extra }: { label: string; w: ToneWin; extra?: string }) {
  return <div><dt>{label}</dt><dd className={side(w.pct)}>{tn(w.tone)}<small>{w.articles ?? "—"} articles{w.from ? ` · ${when(w.from)} to ${when(w.to)}` : ""}{w.pct != null ? ` · ${ordinal(w.pct)} percentile${extra ?? ""}` : ""}</small></dd></div>;
}

/** The hover card of a topic: every number with its window. */
function TopicPop({ t }: { t: ToneTopic }) {
  const max = Math.max(1, ...t.chart.map((b) => b[1]));
  return (
    <>
      <header className="oflow-pop-h"><div><b>{t.name}</b><small>GDELT, English articles</small></div><div className="r"><small>tone, 24 h</small><b className={side(t.day.pct)}>{tn(t.day.tone)}</b></div></header>
      <dl className="gtone-pop-dl">
        <WinRows label="Last 24 hours" w={t.day} extra={` of ${t.range.days} days`} />
        <WinRows label="Last 7 days" w={t.week} extra={` of ${t.week.stretches ?? 0} seven-day stretches`} />
        <div><dt>90-day range</dt><dd>{tn(t.range.low)} to {tn(t.range.high)}<small>median day {tn(t.range.median)} · {t.range.days} days with {"≥"}3 articles{t.range.from ? `, ${when(t.range.from)} to ${when(t.range.to)}` : ""}</small></dd></div>
        <div><dt>Articles, 24 h</dt><dd>{t.volume.day ?? "—"}<small>{t.volume.medianDay != null ? `median day ${t.volume.medianDay}` : "no usual day yet"}{t.volume.ratio != null ? ` · ${t.volume.ratio.toFixed(2)}× · ${ordinal(t.volume.pct ?? 0)} percentile` : ""}</small></dd></div>
      </dl>
      {t.chart.length > 0 && <div className="gtone-hist" aria-hidden="true">{t.chart.map(([b, n]) => <i key={b} className={b < 0 ? "n" : b > 0 ? "p" : ""} style={{ height: `${Math.max(4, (n / max) * 100)}%` }} title={`${b}`} />)}</div>}
      {t.chart.length > 0 && <p className="muted mood-pop-note">The bars: the last day's articles by tone step, {t.chart[0][0]} to {t.chart[t.chart.length - 1][0]}.</p>}
      <p className="muted mood-pop-note">Read {when(t.at.hours?.replace("+00:00", "Z") ?? null)} · history {when(t.at.days?.slice(0, 10) ?? null)}</p>
    </>
  );
}

/** The 90-day daily tone line, with the topic's median day dashed; the day under the pointer is marked. */
export function Spark({ t }: { t: ToneTopic }) {
  const tip = useTip();
  const [hi, setHi] = useState<number | null>(null);
  const pts = t.spark;
  if (pts.length < 2) return <p className="muted gtone-none">The 90-day line appears once the daily history has loaded.</p>;
  const W = 300, H = 72, P = 4;
  const vals = pts.map((p) => p[1]), lo = Math.min(...vals), top = Math.max(...vals), sp = top - lo || 1;
  const x = (i: number) => P + (i / (pts.length - 1)) * (W - 2 * P), y = (v: number) => P + ((top - v) / sp) * (H - 2 * P);
  const d = pts.map((p, i) => `${i ? "L" : "M"}${x(i).toFixed(1)},${y(p[1]).toFixed(1)}`).join("");
  const med = t.range.median;
  const at = (e: React.PointerEvent<SVGSVGElement>) => {
    const r = e.currentTarget.getBoundingClientRect();
    const i = Math.max(0, Math.min(pts.length - 1, Math.round(((e.clientX - r.left) / Math.max(1, r.width)) * (pts.length - 1))));
    setHi(i);
    const [day, v, n] = pts[i];
    tip.show(e, <><header className="oflow-pop-h"><div><b>{t.name}</b><small>{when(day)} (UTC day)</small></div><div className="r"><small>tone</small><b>{tn(v)}</b></div></header>
      <p className="mood-pop-t">{n ?? "—"} English articles that day{n != null && n < 3 ? ": fewer than 3, so not counted in the 90-day comparison" : ""}.</p>
      {med != null && <p className="muted mood-pop-note">The topic's median day over the 90: {tn(med)}.</p>}</>);
  };
  return (
    <svg className="gtone-spark" viewBox={`0 0 ${W} ${H}`} preserveAspectRatio="none" role="img"
      aria-label={`${t.name}: daily tone, ${when(pts[0][0])} to ${when(pts[pts.length - 1][0])}, from ${tn(lo)} to ${tn(top)}`}
      onPointerMove={at} onPointerLeave={() => { setHi(null); tip.hide(); }}>
      {lo < 0 && top > 0 && <line className="zero" x1={0} x2={W} y1={y(0)} y2={y(0)} />}
      {med != null && <line className="med" x1={0} x2={W} y1={y(med)} y2={y(med)} />}
      <path className="ln" d={d} />
      {hi != null && <circle className="dot" cx={x(hi)} cy={y(pts[hi][1])} r={3.5} />}
    </svg>
  );
}

function Headlines({ t }: { t: ToneTopic }) {
  const tip = useTip();
  const [all, setAll] = useState(false);
  if (!t.headlines.length) return <p className="muted gtone-none">{t.errors.arts ? `Headlines not read on the latest run: ${t.errors.arts}.` : "No English article in the last 24 hours."}</p>;
  const shown = all ? t.headlines : t.headlines.slice(0, SHOW);
  return (
    <>
      <ol className="gtone-heads" aria-label={`${t.name} headlines`}>{shown.map((h) => (
        <li key={h.url} onPointerMove={(e) => tip.show(e, <><header className="oflow-pop-h"><div><b>{h.domain}</b><small>{when(h.seen)}{h.country ? ` · ${h.country}` : ""}</small></div>
            <div className="r"><small>tone step</small><b className={h.tone == null ? "" : h.tone < 0 ? "loss" : h.tone > 0 ? "gain" : ""}>{h.tone == null ? "—" : `${h.tone > 0 ? "+" : h.tone < 0 ? "−" : ""}${Math.abs(h.tone)}`}</b></div></header>
            <p className="mood-pop-t">{h.title}</p>
            <p className="muted mood-pop-note">{h.tone == null ? "Not among the articles GDELT's tone chart lists for the last day, so its tone step is not known." : "GDELT's tone chart puts the article in this whole-number tone step (its tone rounded), on the −100 to +100 scale."}</p></>)} onPointerLeave={() => tip.hide()}>
          <span className={`mood-chip ${h.tone == null ? "neutral" : h.tone < 0 ? "negative" : h.tone > 0 ? "positive" : "neutral"}`}>{h.tone == null ? "—" : `${h.tone > 0 ? "+" : h.tone < 0 ? "−" : ""}${Math.abs(h.tone)}`}</span>
          <span className="t"><a href={h.url} target="_blank" rel="noopener noreferrer">{h.title}</a></span>
          <small className="muted">{h.domain} · {when(h.seen)}</small>
        </li>))}</ol>
      {t.headlines.length > SHOW && <button type="button" className="gtone-more" aria-expanded={all} onClick={() => setAll((v) => !v)}>{all ? "Show fewer" : `Show ${t.headlines.length - SHOW} more`}</button>}
    </>
  );
}

function Card({ t }: { t: ToneTopic }) {
  const tip = useTip();
  return (
    <article className="gtone-card" aria-label={t.name}>
      <header onPointerMove={(e) => tip.show(e, <TopicPop t={t} />)} onPointerLeave={() => tip.hide()}>
        <div><b>{t.name}</b><small className="muted">tone, last 24 hours</small></div>
        <span className={`gtone-v ${side(t.day.pct)}`}>{tn(t.day.tone)}</span>
      </header>
      <p className="gtone-line">{toneLine(t)}</p>
      <ChartZoom label={`${t.name}: daily news tone over 90 days`}><Spark t={t} /></ChartZoom>
      <dl className="gtone-kpis" onPointerMove={(e) => tip.show(e, <TopicPop t={t} />)} onPointerLeave={() => tip.hide()}>
        <div><dt>7 days</dt><dd className={side(t.week.pct)}>{tn(t.week.tone)}</dd><small>{t.week.pct != null ? `${ordinal(t.week.pct)} pct.` : "—"}</small></div>
        <div><dt>90-day range</dt><dd>{tn(t.range.low)} … {tn(t.range.high)}</dd><small>{t.range.days} days</small></div>
        <div><dt>Articles, 24 h</dt><dd>{t.volume.day ?? "—"}</dd><small>{t.volume.ratio != null ? `${t.volume.ratio.toFixed(1)}× a usual day` : "—"}</small></div>
      </dl>
      {t.volume.ratio != null && <p className="muted gtone-vol">{volumeWords(t.volume.ratio)} (median day {t.volume.medianDay})</p>}
      <Headlines t={t} />
    </article>
  );
}

/** Every topic's last-24-hour percentile in its own 90 days, on one 0–100 track. */
export function Ranks({ topics }: { topics: ToneTopic[] }) {
  const tip = useTip();
  const rows = topics.filter((t) => t.day.pct != null).sort((a, b) => (a.day.pct ?? 0) - (b.day.pct ?? 0));
  if (!rows.length) return null;
  return (
    <ol className="gtone-ranks" data-chart="" aria-label="Last 24 hours' tone, percentile in each topic's own 90 days">
      {rows.map((t) => (
        <li key={t.key} onPointerMove={(e) => tip.show(e, <TopicPop t={t} />)} onPointerLeave={() => tip.hide()}>
          <b>{t.name}</b>
          <span className="trk" aria-hidden="true"><i className="mid" /><i className={`pt ${side(t.day.pct)}`} style={{ left: `${t.day.pct}%` }} /></span>
          <span className={`pv ${side(t.day.pct)}`}>{ordinal(t.day.pct ?? 0)}</span>
        </li>))}
    </ol>
  );
}

export function WorldTone() {
  const q = useQuery({ queryKey: ["lab-mood", "tone"], queryFn: getTone, retry: false, refetchInterval: 600_000 });
  const d = q.data && Array.isArray(q.data.topics) && Array.isArray(q.data.groups) ? q.data : undefined;   // an answer of another shape shows nothing, never breaks the page
  const groups = useMemo(() => (d ? d.groups.map((g) => ({ ...g, topics: d.topics.filter((t) => t.group === g.key) })).filter((g) => g.topics.length) : []), [d]);
  return (
    <div className="mood-panel gtone" aria-labelledby="gtone-h">
      <h3 id="gtone-h">World news tone</h3>
      {q.isPending && <div className="skeleton" style={{ height: 320 }} aria-label="Loading world news tone" />}
      {q.isError && <div className="formerr" role="alert">{q.error instanceof ApiError && q.error.body.detail ? q.error.body.detail : "World news tone could not be read right now. Try again in a minute."}</div>}
      {d && <>
        {summaryLine(d) && <p className="oflow-money-line gtone-sum">{summaryLine(d)}.</p>}
        {d.ready && <div className="gtone-rankbox"><h4>Where the last 24 hours sit in each topic's own 90 days</h4>
          <ChartZoom label="World news tone: percentile of each topic's last 24 hours"><Ranks topics={d.topics} /></ChartZoom>
          <p className="muted opul-legend">0 = the most negative day of the 90, 100 = the most positive; the line in the middle is the 50th percentile.</p></div>}
        {d.ready && groups.map((g) => (
          <section key={g.key} className="gtone-group" aria-label={g.name}><h4>{g.name}</h4>
            <div className="gtone-cards">{g.topics.map((t) => <Card key={t.key} t={t} />)}</div></section>))}
        {d.notes.map((n) => <p key={n} className="muted oflow-note">{n}</p>)}
        <p className="muted gtone-src">Source: {d.source}. Read hourly{d.at ? `; latest run ${when(d.at.replace("+00:00", "Z"))}` : ""}.</p>
      </>}
      <details className="oflow-how"><summary>What GDELT's tone is, and what it is not</summary>
        <p className="muted oflow-method">Tone is the GDELT Project's machine score of an article's wording: the share of positive words less the share of negative words, on a scale from −100 (extremely negative) to +100 (extremely positive). Most news articles score between −10 and +10, and news on average reads a little negative, so a topic is compared with its own past, not with zero. Here: English-language articles only, matched by the keywords shown for each topic (the hover card of a topic lists its window and counts).</p>
        <p className="muted oflow-method">Last 24 hours and last 7 days: the article-weighted average of GDELT's hourly tone. Percentile: where that average sits among the topic's own daily averages of the last 90 days (only days with at least 3 articles count; the 7-day figure among every seven-day stretch of those days). Articles: the last 24 hours' count against the median day of the 90. Headlines: GDELT's most relevant English articles of the last day, each with its tone step from GDELT's tone chart (the article's tone rounded to a whole number).</p>
        <p className="muted oflow-method">What it is not: a reading of whether events are good or bad, a survey of what people think, or a view of where prices go next. A machine counts words; sarcasm, quotes and headlines that differ from their article can mislead it. It describes how the coverage was written.</p>
      </details>
    </div>
  );
}
