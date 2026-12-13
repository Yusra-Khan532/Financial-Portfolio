// Task #215 (Chinmay Jain, 17 Nov 2026): "in advanced report section 6 add a forecasting card as shown in the sample; when user clicks 3 then it shall show
// the 3rd year projection, same as for 1 and 5 too". Sits at the right of section 06's heading (under it on phones): Revenue (Forecast) and Profit
// (Forecast), the value for the chosen year with its rate, and 1Y · 3Y · 5Y chips that each show the past growth rate over that span. One press switches
// both halves, so the card always reads one year. Arithmetic on the accounts shown in section 06 (consolidated or standalone), never a prediction.
// Forecast v2, part 6: for signed-in Gold users (the Outlook page's test), each half also gives the tested range for the card's year from
// GET /api/forecast/{symbol} (same statement), and the card links to the tested estimates; nothing is asked for anyone else.
import { useMemo, useState } from "react";
import { Link } from "react-router";
import type { Financials } from "../lib/api";
import { Info } from "../components/Info";
import { Icon } from "../lib/icons";
import { cr, nf } from "../lib/format";
import { useUIMaybe } from "../lib/ui";
import { useAuthMaybe } from "../lib/auth";
import { DEMO } from "../lib/demo";
import { ACCURACY, SPANS, firstSpan, project, testedFor, type Projection, type Span, type Tested } from "../lib/forecast";
import { useForecast, type FcSeries, type Forecast2 } from "../lib/forecast2";
import "../styles/forecast215.css";

const signedPct = (v: number) => `${v >= 0 ? "+" : "−"}${nf(Math.abs(v), 1)}%`;
const INFO_ID = "forecast-215";
const lower1 = (t: string) => t.charAt(0).toLowerCase() + t.slice(1);

function TestedLine({ t, level }: { t: Tested; level: number | null | undefined }) {
  if (!t) return null;
  if ("reason" in t) return <p className="fcst-r is-none">No tested range for {t.year}: {lower1(t.reason)}</p>;
  return (
    <p className="fcst-r" title={`The range of the tested statistical estimate for ${t.year}, from how far such estimates missed in past tests${level ? ` (it aims to hold ${level}% of later results)` : ""}. It is not worked out from the growth rate above.`}>
      Tested range for {t.year}: <b>₹{cr(t.lo)}–{cr(t.hi)} Cr</b>{t.checked ? "" : " (not yet checked on later results)"}
    </p>);
}
const INFO = {
  key: INFO_ID, label: "Forecast",
  what: "For the year you choose, the figure the company would reach if it kept growing at its own past compound yearly rate. 1Y uses last year's growth and shows next year; 3Y uses the growth of the past 3 years and shows the 3rd year from now; 5Y the same over 5 years.",
  read: "Worked out as latest year × (1 + rate) for each year ahead, from the company's filed accounts shown in this section. Past growth does not say what will happen; it is not a prediction or a recommendation. "
    + ACCURACY,
};

function Half({ label, ps, span, pick, tested }: { label: string; ps: Projection[]; span: Span; pick: (s: Span) => void; tested?: FcSeries | null }) {
  const p = ps.find((x) => x.span === span)!;
  return (
    <div className="fcst-h">
      <p className="fcst-l">{label} (Forecast)</p>
      <div className="fcst-v">
        {p.ok ? <><b>₹{cr(p.value)} Cr</b><span className={"fcst-c " + (p.rate >= 0 ? "up" : "down")}><span aria-hidden="true">{p.rate >= 0 ? "▲" : "▼"}</span> CAGR {nf(Math.abs(p.rate), 1)}%{p.rate < 0 ? " fall" : ""}</span></>
          : <b className="fcst-na">—</b>}
      </div>
      <p className="fcst-y">{p.ok ? `${p.year} · At the ${p.span}-year rate (${p.from} to ${p.to})` : p.why}</p>
      {tested && <TestedLine t={testedFor(tested, p.ok ? p.year : undefined)} level={tested.rangeLevel} />}
      <div className="fcst-chips" role="group" aria-label={`${label}: past growth rate over 1, 3 and 5 years`}>
        {ps.map((x) => (
          <button key={x.span} type="button" aria-pressed={x.span === span} onClick={() => pick(x.span)}
            title={x.ok ? `${label} grew ${signedPct(x.rate)} a year from ${x.from} to ${x.to}. Press to show ${x.year}.` : x.why}>
            {x.span}Y <span className={x.ok ? (x.rate >= 0 ? "up" : "down") : "na"}>{x.ok ? signedPct(x.rate) : "—"}</span>
          </button>))}
      </div>
    </div>);
}

/** Gold: the same test as the Outlook page (has("gold"), signed in, not the demo). Outside the providers (a test rendering the card alone) it is false. */
function useGold() {
  const ui = useUIMaybe(), auth = useAuthMaybe();
  return !!ui?.has("gold") && !!auth?.user && !DEMO;
}

export function ForecastCard({ f }: { f: Financials }) {
  return useGold() ? <GoldCard f={f} /> : <Card f={f} fc={null} />;
}

/** Asks /api/forecast for the statement section 06 shows. While it loads, or when it fails (403, 404...), the card reads exactly as for everyone. */
function GoldCard({ f }: { f: Financials }) {
  const q = useForecast(f.meta?.symbol, f.meta?.statement ?? null, true);
  return <Card f={f} fc={q.data ?? null} link />;
}

function Card({ f, fc, link }: { f: Financials; fc: Forecast2 | null; link?: boolean }) {
  const pl = f.yearly.pl;
  const rev = useMemo(() => SPANS.map((s) => project(pl, "revenue", s)), [pl]);
  const np = useMemo(() => SPANS.map((s) => project(pl, "net_profit", s)), [pl]);
  const [chosen, setChosen] = useState<Span | null>(null);
  if (!pl.periods.length) return null;
  const span = chosen ?? firstSpan([...rev, ...np]);
  return (
    <div className="fcst" data-testid="forecast-card">
      <p className="fcst-t"><Icon name="bars" />Forecast<Info g={INFO} /></p>
      <div className="fcst-g">
        <Half label="Revenue" ps={rev} span={span} pick={setChosen} tested={fc?.kinds.revenue?.annual} />
        <Half label="Profit" ps={np} span={span} pick={setChosen} tested={fc?.kinds.profit?.annual} />
      </div>
      <p className="fcst-n">If past growth carried on · Not a prediction{link && f.meta?.symbol && <> · <Link className="fcst-k" to={`/outlook/${encodeURIComponent(f.meta.symbol.toUpperCase())}?model=stat`}>Tested estimates <span aria-hidden="true">→</span></Link></>}</p>
    </div>);
}
