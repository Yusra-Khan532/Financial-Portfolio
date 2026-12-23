// Task #890 (FinLit AI A14, UPGRADE-PLAN.md L4, step a): the charts of a deep report's Full report, built by the server from the figures FinLit keeps
// for the report (backend finlit/learn/charts.py: the nightly results, the nightly market values, the NSE index's valuation history). Quarters,
// margins and valuation are drawn by FinLit AI's chart (components/AskChart.tsx: plain SVG, a tooltip, "See the figures", the source and date);
// the share of the industry, and the company-by-company growth, margin, P/E and return (kind "rank", values may be negative), are lists
// of labelled bars, readable as text, with their tables. A chart the server could not build arrives as a reason,
// shown in its place. Styles: styles/learn890.css (lkc-), the site's tokens, light and dark.
import { AskChart } from "../components/AskChart";
import { ChartZoom } from "../components/ChartZoom";
import { fmtDate, MINUS, nf } from "../lib/format";
import "../styles/learn890.css";

export type ReportChart = {
  id: string; kind: "bar" | "line" | "share" | "rank"; title: string; unit: string; x: string[]; series: { name: string; values: (number | null)[] }[];
  source: string; asOf: string | null; note?: string; table?: { head: string[]; rows: (string | number | null)[][] };
  /** a KPI trend's newest figure per line, linked to its filing page (backend learn/charts.kpi_chart, learn/sources) */
  links?: { label: string; href: string | null }[];
  /** a ranked chart's group figure, written beside the companies (backend learn/charts.rank) */
  ref?: { label: string; value: number };
};

function ChartLinks({ links }: { links?: ReportChart["links"] }) {
  if (!links?.length) return null;
  return (
    <div className="lkc-links">
      <p className="lkc-links-h">Where the newest figures come from</p>
      <ul>{links.map((l, i) => <li key={i}>{l.label}{l.href && <> · <a href={l.href} target="_blank" rel="noopener noreferrer">{/#page=\d+$/.test(l.href) ? "open that page" : "open the document"}</a></>}</li>)}</ul>
    </div>
  );
}

const DRAWN = "Drawn by FinLit from the same figures as this report, on the date shown.";
const pct = (v: number | null) => (v == null ? "not available" : `${nf(v, 1)}%`);
const crore = (v: number | null) => (v == null ? "not available" : `₹${nf(v, 0)} Cr`);

function ShareBars({ c }: { c: ReportChart }) {
  const share = c.series[0]?.values ?? [], value = c.series[1]?.values ?? [];
  const max = Math.max(1, ...share.map((v) => v ?? 0));
  const asOf = c.asOf ? fmtDate(c.asOf) : "";
  return (
    <figure className="lkc lkc-share" aria-label={c.title}>
      <figcaption className="lkc-h">{c.title}<span className="lkc-unit">% of the group's market value</span></figcaption>
      <ChartZoom label={c.title}>
        <ol className="lkc-bars">
          {c.x.map((name, i) => {
            const other = i === c.x.length - 1 && name.startsWith("Other companies");
            return (
              <li key={name + i} className={other ? "is-other" : undefined}>
                <span className="lkc-name" title={name}>{name}</span>
                <span className="lkc-track" aria-hidden="true"><span className="lkc-fill" style={{ width: `${(100 * (share[i] ?? 0)) / max}%` }} /></span>
                <span className="lkc-val">{pct(share[i] ?? null)}</span>
              </li>
            );
          })}
        </ol>
      </ChartZoom>
      <details className="achart-table">
        <summary>See the figures</summary>
        <div className="achart-scroll">
          <table>
            <thead><tr><th scope="col">Company</th><th scope="col">Share of market value</th><th scope="col">Market value</th></tr></thead>
            <tbody>{c.x.map((name, i) => <tr key={name + i}><th scope="row">{name}</th><td>{pct(share[i] ?? null)}</td><td>{crore(value[i] ?? null)}</td></tr>)}</tbody>
          </table>
        </div>
      </details>
      <p className="achart-src">Source: {c.source}{asOf ? `, prices of ${asOf}` : ""}. {c.note ? `${c.note} ` : ""}{DRAWN}</p>
    </figure>
  );
}

const UNIT_WORD: Record<string, string> = { "%": "%", "×": "times" };
// nf writes the size only: the sign is written here, with the true minus sign (house style), so a fall never reads as a rise
const signed = (v: number) => `${v < 0 && nf(v, 1) !== "0.0" ? MINUS : ""}${nf(v, 1)}`;
const fmtUnit = (v: number | null, unit: string) => (v == null ? "not available" : unit === "×" ? `${signed(v)}×` : unit === "%" ? `${signed(v)}%` : `${signed(v)} ${unit}`);

/** A ranked list of labelled bars, one per company, values may be negative (growth, return): bars grow from a middle line when any value is
 *  below zero. Every figure is written beside its bar, and the group's figure under the list, so the chart reads as text too. */
function RankBars({ c }: { c: ReportChart }) {
  const vals = c.series[0]?.values ?? [];
  const neg = vals.some((v) => v != null && v < 0);
  const max = Math.max(1e-9, ...vals.map((v) => Math.abs(v ?? 0)), Math.abs(c.ref?.value ?? 0));
  const asOf = c.asOf ? fmtDate(c.asOf) : "";
  const head = c.table?.head ?? ["Company", c.series[0]?.name ?? ""];
  return (
    <figure className={`lkc lkc-rank${neg ? " has-neg" : ""}`} aria-label={c.title} data-chart={c.id}>
      <figcaption className="lkc-h">{c.title}{UNIT_WORD[c.unit] && <span className="lkc-unit">{c.series[0]?.name}, {UNIT_WORD[c.unit]}</span>}</figcaption>
      <ChartZoom label={c.title}>
        <ol className="lkc-bars">
          {c.x.map((name, i) => {
            const v = vals[i] ?? null;
            const w = v == null ? 0 : (Math.abs(v) / max) * (neg ? 50 : 100);
            const style = neg ? (v != null && v < 0 ? { width: `${w}%`, marginLeft: `${50 - w}%` } : { width: `${w}%`, marginLeft: "50%" }) : { width: `${w}%` };
            return (
              <li key={name + i} className={v != null && v < 0 ? "is-neg" : undefined}>
                <span className="lkc-name" title={name}>{name}</span>
                <span className="lkc-track" aria-hidden="true"><span className="lkc-fill" style={style} /></span>
                <span className="lkc-val">{fmtUnit(v, c.unit)}</span>
              </li>
            );
          })}
        </ol>
      </ChartZoom>
      {c.ref && <p className="lkc-ref">{c.ref.label}: <b>{fmtUnit(c.ref.value, c.unit)}</b></p>}
      <details className="achart-table">
        <summary>See the figures</summary>
        <div className="achart-scroll">
          <table>
            <thead><tr><th scope="col">{head[0]}</th><th scope="col">{head[1]}</th></tr></thead>
            <tbody>
              {c.x.map((name, i) => <tr key={name + i}><th scope="row">{name}</th><td>{fmtUnit(vals[i] ?? null, c.unit)}</td></tr>)}
              {c.ref && <tr className="is-ref"><th scope="row">{c.ref.label}</th><td>{fmtUnit(c.ref.value, c.unit)}</td></tr>}
            </tbody>
          </table>
        </div>
      </details>
      <p className="achart-src">Source: {c.source}{asOf ? `, figures of ${asOf}` : ""}. {c.note ? `${c.note} ` : ""}{DRAWN}</p>
    </figure>
  );
}

export function ReportCharts({ charts = [], notes = [] }: { charts?: ReportChart[]; notes?: string[] }) {
  if (!charts.length && !notes.length) return null;
  return (
    <div className="lkc-set">
      {charts.map((c) => (c.kind === "share" ? <ShareBars key={c.id} c={c} /> : c.kind === "rank" ? <RankBars key={c.id} c={c} />
        : <div key={c.id} className="lkc-ask" data-chart={c.id}>
            <AskChart chart={{ id: c.id, kind: c.kind, title: c.title, unit: c.unit, x: c.x, series: c.series, source: c.source, asOf: c.asOf, link: null, note: c.note }}
              drawn={DRAWN} xHead={c.table?.head[0] ?? "Period"} />
            <ChartLinks links={c.links} />
          </div>))}
      {notes.map((n) => <p key={n} className="lkc-why">{n}</p>)}
    </div>
  );
}
