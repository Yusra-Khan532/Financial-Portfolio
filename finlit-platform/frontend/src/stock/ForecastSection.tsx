import { NoteDot } from "../components/DotNote";
// 25 Dec 2026 (founder: "should we show forecast as a separate section or remain as it is?"): the forecast has its own section, right after "Sales, profit and
// cash over the years": first what happened, then the estimate. It sat at the top of 05 Profit & loss, above the filed figures, so estimates came before
// facts. The figures are the Forecast studio's own (task #724), read the same way as before; one year switch for the three measures (each had its own three
// buttons showing the same choice); each measure draws its reported years and its estimates side by side, reported solid, estimates hatched, the range as a
// line. A plan without the model sees past growth carried on, in the same box. Describes estimates; never advice.
import { useId, useMemo, useState } from "react";
import { Link } from "react-router";
import type { Financials } from "../lib/api";
import { useForecast } from "../lib/forecast2";
import { Info } from "../components/Info";
import { SectionHead } from "./Sections";
import { MODEL_FOOT, PAST_INFO, studioLink, useModelPlan } from "./ForecastCard";
import { SPANS, firstSpan, project, type Projection, type Span } from "../lib/forecast";
import { cr, nf } from "../lib/format";
import { sectionNo } from "../lib/sectionNav";
import { useMedia } from "../components/header/shared";
import { buildStudio, type Studio } from "../forecastStudio/data";
import { metricsFor, METRIC_KEYS, type Metric, type MetricKey } from "../forecastStudio/format";
import { CARD_SPANS, cardFigures, epsCaveat, loadError, modelInfo, type CardFigure, type CardSpan } from "../forecastStudio/reportCard";
import { indian } from "../lib/changeWords";

/** The rate as words when a percentage would mislead: from a loss, or from so small a profit that the rate runs past 100% a year. */
export function rateWords(x: CardFigure, from: number | null): { text: string; tone: "up" | "down" | "flat" } {
  if (from != null && from < 0) return { text: x.value != null && x.value >= 0 ? "From a loss to a profit" : "Still a loss", tone: x.value != null && x.value >= 0 ? "up" : "down" };
  if (x.rate == null) return { text: "No yearly rate", tone: "flat" };
  if (x.rate > 1) return { text: "Up from a very small base", tone: "up" };
  if (Math.abs(x.rate) < 0.0005) return { text: "Held flat", tone: "flat" };
  return { text: `${x.rate > 0 ? "▲" : "▼"} ${x.rateText} a year`, tone: x.rate > 0 ? "up" : "down" };
}

/** Reported years and estimates as bars from one zero line; the chosen year full, its range a line with ends. */
/** "’29" for FY29 (the figures above say FY29 in full): ten years stand under one small chart, and "FY26" ran into "FY27" even on a laptop. */
const Yr = ({ y }: { y: string }) => (/^FY\d/.test(y) ? <>’{y.slice(2)}</> : <>{y}</>);
function Bars({ s, k, M, span, W = 340, word = "Estimate" }: { s: Studio; k: MetricKey; M: Metric; span: CardSpan; W?: number; word?: string }) {
  const id = useId().replace(/[^a-zA-Z0-9]/g, "");
  const hist = s.history.slice(-5), est = s.est.slice(0, 5), H = 158, top = 20, bot = 22;
  const pts = [...hist.map((r) => ({ y: r.y, v: r[k], est: false, lo: null as number | null, hi: null as number | null, h: 0 })), ...est.map((r, i) => ({ y: r.y, v: r[k], est: true, lo: r[`${k}Lo`], hi: r[`${k}Hi`], h: i + 1 }))];
  const vals = pts.map((p) => p.v).filter((v): v is number => v != null);
  if (!vals.length) return null;
  const sel = pts.find((p) => p.est && p.h === span), max = Math.max(0, ...vals), min = Math.min(0, ...vals), cap = max + (max - min) * 0.35;
  const hi = Math.max(max, Math.min(cap, sel?.hi ?? max)), y = (v: number) => top + ((hi - Math.min(hi, v)) / (hi - min || 1)) * (H - top - bot), z = y(0), step = W / pts.length, bw = Math.min(24, step * 0.66);
  return (
    <svg className="fcx-ch" viewBox={`0 0 ${W} ${H}`} role="img" aria-label={`${M.label}: ${pts.map((p) => `${p.y} ${p.v == null ? "not reported" : M.fmt(p.v)}${p.est ? " estimate" : ""}`).join("; ")}`}>
      <defs><pattern id={id} width="6" height="6" patternUnits="userSpaceOnUse" patternTransform="rotate(45)"><rect width="6" height="6" className="fcx-h0" /><line x1="0" y1="0" x2="0" y2="6" className="fcx-h1" /></pattern></defs>
      <line x1="0" x2={W} y1={z} y2={z} className="fcx-z" />
      {pts.map((p, i) => { const cx = step * (i + 0.5); if (p.v == null) return <text key={p.y} x={cx} y={H - 6} className="fcx-t"><Yr y={p.y} /></text>;
        const a = Math.min(y(p.v), z), h = Math.max(1.5, Math.abs(y(p.v) - z)), on = p.est && p.h === span, last = !p.est && i === hist.length - 1;
        return <g key={p.y}>
          <rect x={cx - bw / 2} y={a} width={bw} height={h} rx={Math.min(4, h / 2)} className={p.v < 0 ? "fcx-b loss" : p.est ? "fcx-b est" + (on ? " on" : "") : "fcx-b" + (last ? " last" : "")} style={p.est && p.v >= 0 && !on ? { fill: `url(#${id})` } : undefined} />
          {on && p.lo != null && p.hi != null && <g className="fcx-r"><line x1={cx} x2={cx} y1={Math.max(top - 8, y(p.hi))} y2={Math.min(H - bot, y(p.lo))} /><line x1={cx - 5} x2={cx + 5} y1={Math.max(top - 8, y(p.hi))} y2={Math.max(top - 8, y(p.hi))} /><line x1={cx - 5} x2={cx + 5} y1={Math.min(H - bot, y(p.lo))} y2={Math.min(H - bot, y(p.lo))} /></g>}
          <text x={cx} y={H - 6} className={"fcx-t" + (on ? " on" : last ? " last" : "")}><Yr y={p.y} /></text>
        </g>; })}
      <line x1={step * hist.length} x2={step * hist.length} y1="4" y2={H - bot} className="fcx-now" />
      <text x={step * hist.length - 6} y="12" className="fcx-l" textAnchor="end">Reported</text><text x={step * hist.length + 6} y="12" className="fcx-l">{word}</text>
    </svg>);
}

function Model({ f, sym, s }: { f: Financials; sym: string; s: Studio }) {
  const [span, setSpan] = useState<CardSpan>(3);
  const figs = useMemo(() => cardFigures(s, span), [s, span]), M = metricsFor(s.isLender), latest = s.history[s.history.length - 1], caveat = epsCaveat(s);
  const yearOf = (h: number) => s.est[h - 1]?.y ?? null;
  // the model reads net profit without one-off items; said beside the figure where the filed profit differs, so it never looks like a mistake against 05
  const filed = f.yearly.pl.rows.net_profit, oneOff = (k: MetricKey) => { const a = latest?.np, b = filed?.[filed.length - 1]; return k === "np" && a != null && b != null && Math.abs(a - b) > Math.max(1, Math.abs(b) * 0.01); };
  const flat = figs.np.rangeWhy && figs.eps.rangeWhy && figs.np.rangeWhy === figs.eps.rangeWhy;
  return (
    <div className="card acc acc-key fcx" data-testid="forecast-section" data-source="forecast-studio">
      <div className="fcx-top">
        <div className="seg" role="group" aria-label="Years ahead">{CARD_SPANS.map((h) => <button key={h} type="button" aria-pressed={h === span} onClick={() => setSpan(h)}>{h === 1 ? "Next year" : `In ${h} years`}{yearOf(h) ? <small>{yearOf(h)}</small> : null}</button>)}</div>
        <Link className="btn fcx-open" to={studioLink(sym)}>Open in Forecast studio<span aria-hidden="true"> →</span></Link>
      </div>
      <div className="fcx-g">{METRIC_KEYS.map((k) => { const x = figs[k], w = rateWords(x, latest?.[k] ?? null); return (
        <div className="fcx-m" key={k} data-measure={k}>
          <p className="fcx-k">{x.label}{x.year ? <span> · {x.year} estimate</span> : null}</p>
          {x.value != null ? <p className="fcx-v"><b>{x.text}</b><span className={"chip " + (w.tone === "flat" ? "ghost" : w.tone)}>{w.text}</span></p> : <p className="fcx-v"><b className="faint">—</b></p>}
          <p className="fcx-s">{x.value != null ? <>from {x.from} in {x.fromYear}{oneOff(k) ? ", one-off items left out" : ""}</> : x.why}</p>
          <Bars s={s} k={k} M={M[k]} span={span} />
          {x.value != null && <p className="fcx-rg">{x.range ? <>{x.level ?? 80}% range <b>{x.range.lo} to {x.range.hi}</b>{x.range.checked ? "" : ", not yet checked on later results"}</> : <span className="faint">No range this far ahead</span>}</p>}
        </div>); })}
      </div>
      <p className="fcx-n">{MODEL_FOOT}. {f.meta.statement === "consolidated" ? "Consolidated" : "Standalone"} accounts.{(figs.rev.rangeWhy || figs.np.rangeWhy || figs.eps.rangeWhy || caveat) && <NoteDot>{(figs.np.rangeWhy || figs.rev.rangeWhy) && <>Why no range: {(flat ? figs.np.rangeWhy : figs.np.rangeWhy ?? figs.rev.rangeWhy)!.replace(/^./, (c) => c.toLowerCase())} </>}{caveat ? indian(caveat) : null}</NoteDot>}</p>
    </div>);
}

/** Every plan without the tested model (25 Dec 2026: the same box as the model's, where the old gold card was a second look and named a year the line above it did not):
 *  the company's own past growth carried on for as many years as it was measured over (lib/forecast project(), unchanged arithmetic). Never a prediction. */
const PAST = [["rev", "revenue"], ["np", "net_profit"]] as const;
function PastGrowth({ f, lender = false }: { f: Financials; lender?: boolean }) {
  const pl = f.yearly.pl, M = metricsFor(lender);
  const ps = useMemo(() => Object.fromEntries(PAST.map(([k, row]) => [k, SPANS.map((x) => project(pl, row, x))])) as Record<"rev" | "np", Projection[]>, [pl]);
  const [chosen, setChosen] = useState<Span | null>(null), span = chosen ?? firstSpan([...ps.rev, ...ps.np]);
  const wide = useMedia("(min-width: 1100px)");
  const endYear = pl.periods[pl.periods.length - 1], ahead = (h: number) => { const m = /^FY(\d{2})$/.exec(endYear); return m ? `FY${String((Number(m[1]) + h) % 100).padStart(2, "0")}` : ""; };
  const pick = (k: "rev" | "np") => ps[k].find((x) => x.span === span)!;
  const s = useMemo(() => {
    const rate = (k: "rev" | "np") => { const p = ps[k].find((x) => x.span === span)!; return p.ok ? p : null; }, r = rate("rev"), n = rate("np"), at = (p: typeof r, h: number) => (p ? p.base * Math.pow(1 + p.rate / 100, h) : null);
    return { history: pl.periods.map((y, i) => ({ y, rev: pl.rows.revenue?.[i] ?? null, np: pl.rows.net_profit?.[i] ?? null, eps: null })),
      est: Array.from({ length: span }, (_, i) => ({ y: ahead(i + 1), rev: at(r, i + 1), np: at(n, i + 1), eps: null, revLo: null, revHi: null, npLo: null, npHi: null })) } as unknown as Studio;
  }, [pl, ps, span]);   // eslint-disable-line react-hooks/exhaustive-deps -- `ahead` reads only pl
  return (
    <div className="card acc acc-key fcx fcx-past" data-testid="forecast-section" data-source="past-growth">
      <div className="fcx-top">
        <div className="seg" role="group" aria-label="Years ahead">{SPANS.map((h) => <button key={h} type="button" aria-pressed={h === span} onClick={() => setChosen(h)}>{h === 1 ? "Next year" : `In ${h} years`}{ahead(h) ? <small>{ahead(h)}</small> : null}</button>)}</div>
      </div>
      <div className="fcx-g is-2">{PAST.map(([k]) => { const p = pick(k), label = M[k].label; return (
        <div className="fcx-m" key={k} data-measure={k}>
          <p className="fcx-k">{label}<span> · {ahead(span)} if past growth carried on</span></p>
          {p.ok ? <p className="fcx-v"><b>₹{cr(p.value)} Cr</b><span className={"chip " + (p.rate > 100 ? "up" : Math.abs(p.rate) < 0.05 ? "ghost" : p.rate > 0 ? "up" : "down")}>{p.rate > 0 ? "▲ +" : p.rate < 0 ? "▼ −" : ""}{nf(Math.abs(p.rate), 1)}% a year</span></p> : <p className="fcx-v"><b className="faint">—</b></p>}
          <p className="fcx-s">{p.ok ? <>from ₹{cr(p.base)} Cr in {p.to}, at its own yearly growth from {p.from} to {p.to}{p.rate > 40 ? ". Growth this fast rarely lasts" : ""}</> : p.why}</p>
          <Bars s={s} k={k as MetricKey} M={M[k]} span={span as CardSpan} W={wide ? 560 : 340} word="If carried on" />
        </div>); })}</div>
      <p className="fcx-n">Arithmetic on the filed accounts, not a prediction or advice. Estimates tested on past results, with EPS and a range, come with Platinum. <Link to="/plans">Compare the plans</Link></p>
    </div>);
}

export function ForecastSection({ f }: { f?: Financials }) {
  const model = useModelPlan(), sym = f?.meta.symbol ?? "";
  const q = useForecast(sym, f?.meta.statement ?? null, model && !!f);
  const s = useMemo<Studio | null>(() => (q.data ? buildStudio(q.data) : null), [q.data]);
  const simple = model && q.error?.status !== 403 ? false : true;
  const info = s && !simple ? { key: "forecast-724", label: "Forecast", ...modelInfo(s) } : null;
  return (
    <section className="block">
      <SectionHead id="forecast" no={simple ? `${sectionNo("forecast")} · Forecast of sales and profit` : "Forecast"} icon="growth" sub={simple ? "What sales and profit would come to if the company's own past growth carried on." : "What our statistical model expects, worked out from the company's own reported years."}
        aside={info || simple ? <span className="fcx-how">How it is worked out <Info g={info ?? PAST_INFO} /></span> : undefined} />
      {!f ? <div className="skeleton" style={{ height: 300 }} />
        : !f.yearly.pl.periods.length ? <div className="card acc acc-key"><p className="muted">There are no yearly results to work an estimate from yet.</p></div>
        : simple ? <PastGrowth f={f} />
        : q.isLoading ? <div className="skeleton" style={{ height: 300 }} aria-busy="true" />
        : q.error || !s ? <div className="card acc acc-key"><p className="muted" role="status">{q.error?.status === 404 ? "There is no estimate for this company yet. It is worked out once enough yearly results are stored." : loadError(q.error)}</p></div>
        : <Model f={f} sym={sym} s={s} />}
    </section>);
}
