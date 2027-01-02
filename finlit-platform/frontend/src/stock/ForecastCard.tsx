// Task #215 (Chinmay Jain, 17 Nov 2026): "in advanced report section 6 add a forecasting card as shown in the sample; when user clicks 3 then it shall show
// the 3rd year projection, same as for 1 and 5 too". It opens the Financials section (developer file 47: a gold band above the key figures): one half per
// measure, the value for the chosen year with its rate, and 1Y · 3Y · 5Y chips. One press switches every half, so the card always reads one year.
// Task #724 (Chinmay Jain, 14 Dec 2026): "The revenue forecasting being done with new models shall be reflected on the revenue profit and eps forecasting
// in company report section financials". For a member whose plan has forecasting (Platinum, the server's gate on GET /api/forecast), the card shows the
// Forecast studio's "Our statistical model": revenue, net profit AND EPS, each with its tested range, read through the studio's own code
// (forecastStudio/data.ts buildStudio, forecastStudio/reportCard.ts) from the same answer, and links to the studio. Every other plan sees the card exactly
// as before (past growth carried on, arithmetic on the accounts shown in the section), and no forecast is asked for. Never a prediction or advice.
import { useMemo, useState } from "react";
import { Link } from "react-router";
import type { Financials } from "../lib/api";
import { Info } from "../components/Info";
import { Icon } from "../lib/icons";
import { cr, nf } from "../lib/format";
import { useUIMaybe } from "../lib/ui";
import { useAuthMaybe } from "../lib/auth";
import { DEMO } from "../lib/demo";
import { ACCURACY, SPANS, firstSpan, project, type Projection, type Span } from "../lib/forecast";
import { useForecast } from "../lib/forecast2";
import { buildStudio, type Studio } from "../forecastStudio/data";
import { metricsFor, METRIC_KEYS, type MetricKey } from "../forecastStudio/format";
import { CARD_SPANS, cardFigures, cardLine, epsCaveat, loadError, modelInfo, type CardFigure, type CardSpan } from "../forecastStudio/reportCard";
import "../styles/forecast215.css";

const signedPct = (v: number) => `${v >= 0 ? "+" : "−"}${nf(Math.abs(v), 1)}%`;
const INFO_ID = "forecast-215";
const lower1 = (t: string) => t.charAt(0).toLowerCase() + t.slice(1);
/** The foot line of the model card: what the figures are (the studio's words), and the way to every year and method. */
export const MODEL_FOOT = "Our statistical model · Estimates, not predictions or advice";

export const PAST_INFO = {
  key: INFO_ID, label: "If past growth carried on",
  what: "For the year you choose, the figure the company would reach if it kept growing at its own past compound yearly rate. Next year uses last year's growth; In 3 years uses the growth of the past 3 years and shows the 3rd year from now; In 5 years the same over 5 years.",
  read: "Worked out as latest year × (1 + rate) for each year ahead, from the company's filed accounts in 05. This is arithmetic, not a forecast: it has no range and no past error of its own. Past growth does not say what will happen. "
    + ACCURACY,
};

function Half({ label, ps, span, pick }: { label: string; ps: Projection[]; span: Span; pick: (s: Span) => void }) {
  const p = ps.find((x) => x.span === span)!;
  return (
    <div className="fcst-h">
      <p className="fcst-l">{label}</p>
      <div className="fcst-v">
        {p.ok ? <><b>₹{cr(p.value)} Cr</b><span className={"fcst-c " + (p.rate >= 0 ? "up" : "down")}><span aria-hidden="true">{p.rate >= 0 ? "▲" : "▼"}</span> CAGR {nf(Math.abs(p.rate), 1)}%{p.rate < 0 ? " fall" : ""}</span></>
          : <b className="fcst-na">—</b>}
      </div>
      <p className="fcst-y">{p.ok ? `${p.year} · At the ${p.span}-year rate (${p.from} to ${p.to})` : p.why}</p>
      <div className="fcst-chips" role="group" aria-label={`${label}: past growth rate over 1, 3 and 5 years`}>
        {ps.map((x) => (
          <button key={x.span} type="button" aria-pressed={x.span === span} onClick={() => pick(x.span)}
            title={x.ok ? `${label} grew ${signedPct(x.rate)} a year from ${x.from} to ${x.to}. Press to show ${x.year}.` : x.why}>
            {x.span}Y <span className={x.ok ? (x.rate >= 0 ? "up" : "down") : "na"}>{x.ok ? signedPct(x.rate) : "—"}</span>
          </button>))}
      </div>
    </div>);
}

/** Forecasting is a Platinum tool (task #410): the server answers GET /api/forecast only for Platinum (outlook/router.py gold_ctx, is_platinum), so the
 *  card asks only then (signed in, not the demo). Outside the providers (a test rendering the card alone) it is false. */
export function useModelPlan() {
  const ui = useUIMaybe(), auth = useAuthMaybe();
  return !!ui?.has("platinum") && !!auth?.user && !DEMO;
}

export function ForecastCard({ f }: { f: Financials }) {
  return useModelPlan() ? <ModelCard f={f} /> : <Card f={f} />;
}

/** The card before task #724, for every plan without forecasting: past growth carried on, from the accounts the section shows. */
export function Card({ f }: { f: Financials }) {
  const pl = f.yearly.pl;
  const rev = useMemo(() => SPANS.map((s) => project(pl, "revenue", s)), [pl]);
  const np = useMemo(() => SPANS.map((s) => project(pl, "net_profit", s)), [pl]);
  const [chosen, setChosen] = useState<Span | null>(null);
  if (!pl.periods.length) return null;
  const span = chosen ?? firstSpan([...rev, ...np]);
  return (
    <div className="fcst" data-testid="forecast-card">
      <p className="fcst-t"><Icon name="bars" />If past growth carried on<Info g={PAST_INFO} /></p>
      <div className="fcst-g">
        <Half label="Revenue" ps={rev} span={span} pick={setChosen} />
        <Half label="Profit" ps={np} span={span} pick={setChosen} />
      </div>
      <p className="fcst-n">Arithmetic on past growth, not a forecast and not advice</p>
    </div>);
}

// ---------------------------------------------------------------------------------------------------------- task #724: the studio's model
export const studioLink = (sym: string) => `/outlook/${encodeURIComponent(sym.toUpperCase())}?model=stat`;   // ?model=stat opens "Our statistical model"

function Foot({ sym }: { sym?: string }) {
  return <p className="fcst-n">{MODEL_FOOT}{sym && <> · <Link className="fcst-k" to={studioLink(sym)}>Open in Forecast studio <span aria-hidden="true">→</span></Link></>}</p>;
}

function ModelHalf({ x, figs, span, pick, caveat }: { x: CardFigure; figs: Record<CardSpan, CardFigure>; span: CardSpan; pick: (s: CardSpan) => void; caveat: string | null }) {
  const tone = x.rate == null ? "na" : Math.abs(x.rate) < 0.0005 ? "na" : x.rate > 0 ? "up" : "down";
  return (
    <div className="fcst-h" data-measure={x.k}>
      <p className="fcst-l">{x.label} (Forecast)</p>
      <div className="fcst-v">
        {x.value != null && x.range ? <b className="fcst-rg961">{x.range.lo} – {x.range.hi}</b> : <b className="fcst-na">—</b>}
      </div>
      {x.value != null && (x.range
        ? <p className="fcst-r fcst-r1" title={`The range of our statistical model's estimate for ${x.year}, from how far such estimates missed on later results${x.level ? ` (it aims to hold ${x.level}% of them)` : ""}.`}>
          {x.level ?? 80}% range for {x.year}{x.range.wide ? ", very wide" : ""}{x.range.checked ? "" : ", not yet checked on later results"}</p>
        : <p className="fcst-r is-none">No range for {x.year}: {lower1(x.rangeWhy ?? "none for this estimate.")}</p>)}
      {x.value != null && x.past && <p className="fcst-r fcst-r2">{x.past}</p>}
      <p className="fcst-y">{x.value != null ? <>Middle figure {x.text} ({x.months}), from {x.from} in {x.fromYear}{x.follows ? `. ${x.follows}` : x.rate == null ? "" : <> · <span className={tone}>{x.rateText} a year</span></>}</> : x.why}</p>
      {x.k === "eps" && x.value != null && caveat && <p className="fcst-r fcst-e">{caveat}</p>}
      <div className="fcst-chips" role="group" aria-label={`${x.label}: our statistical model 1, 3 and 5 years ahead`}>
        {CARD_SPANS.map((h) => {
          const c = figs[h];
          return (
            <button key={h} type="button" aria-pressed={h === span} onClick={() => pick(h)}
              title={c.value != null ? `${x.label}, our statistical model for ${c.year}: ${c.range ? `${c.range.lo} to ${c.range.hi}, ` : ""}middle figure ${c.text}. Press to show ${c.year}.` : c.why ?? undefined}>
              {h}Y{c.value == null ? <span className="na"> —</span> : null}
            </button>);
        })}
      </div>
    </div>);
}

/** Loading, or an answer that did not come: the card's frame with a dash and the reason in every half. */
function Frame({ sym, msg, busy }: { sym?: string; msg: string; busy: boolean }) {
  const M = metricsFor(false);
  return (
    <div className="fcst fcst-m" data-testid="forecast-card" aria-busy={busy || undefined}>
      <p className="fcst-t"><Icon name="bars" />Forecast</p>
      <div className="fcst-g is-3">{METRIC_KEYS.map((k) => (
        <div className="fcst-h" key={k} data-measure={k}><p className="fcst-l">{M[k].label} (Forecast)</p><div className="fcst-v"><b className="fcst-na">—</b></div><p className="fcst-y" role={busy ? undefined : "status"}>{msg}</p></div>))}
      </div>
      <Foot sym={sym} />
    </div>);
}

/** Asks /api/forecast for the statement the section shows, the same answer the Forecast studio reads. A refused plan (403) gets the card as before. */
function ModelCard({ f }: { f: Financials }) {
  const sym = f.meta?.symbol;
  const q = useForecast(sym, f.meta?.statement ?? null, true);
  const studio = useMemo<Studio | null>(() => (q.data ? buildStudio(q.data) : null), [q.data]);
  const [span, setSpan] = useState<CardSpan>(3);
  const figs = useMemo(() => (studio ? Object.fromEntries(CARD_SPANS.map((h) => [h, cardFigures(studio, h)])) as Record<CardSpan, Record<MetricKey, CardFigure>> : null), [studio]);
  if (!f.yearly.pl.periods.length) return null;
  if (q.error?.status === 403) return <Card f={f} />;
  if (q.isLoading) return <Frame sym={sym} msg="Loading our statistical model…" busy />;
  if (q.error || !studio || !figs) return <Frame sym={sym} msg={loadError(q.error)} busy={false} />;
  const info = { key: "forecast-724", label: "Forecast", ...modelInfo(studio) };
  const caveat = epsCaveat(studio);
  return (
    <div className="fcst fcst-m" data-testid="forecast-card" data-source="forecast-studio">
      <p className="fcst-t"><Icon name="bars" />Forecast<Info g={info} /></p>
      <div className="fcst-g is-3">
        {METRIC_KEYS.map((k) => <ModelHalf key={k} x={figs[span][k]} span={span} pick={setSpan} caveat={caveat}
          figs={Object.fromEntries(CARD_SPANS.map((h) => [h, figs[h][k]])) as Record<CardSpan, CardFigure>} />)}
      </div>
      <p className="fcst-d961">{cardLine(studio)}</p>
      <Foot sym={sym} />
    </div>);
}
