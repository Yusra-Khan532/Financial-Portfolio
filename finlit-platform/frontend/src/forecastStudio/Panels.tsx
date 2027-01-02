// Task #722: the studio's side panel (how the estimate is built, or your assumptions), the three equal cards (year to year, guess the EPS, how EPS is
// calculated), the year table and the model card (the pack's components/Panels.jsx), on the site's own figures. A blank always says why.
import { useEffect, useRef, useState } from "react";
import { accuracyLines, stSeries, type Forecast2, type FcEpsSeries, type FcSeries, type Freq } from "../lib/forecast2";
import { methodValue, OWN_FIELDS, EXTRA_METHODS, METHOD_INFO, METHOD_ORDER, clampOwn, type MethodLine, type Own, type Row, type Studio } from "./data";
import { DASH, cagr, cr, fyShort, pc, rupee, yearsWord, type Metric, type MetricKey } from "./format";
import { I, Icon, Select } from "./ui";
import { touchWords } from "../lib/touchWords";

const tone = (v: number | null) => (v == null ? undefined : v >= 0 ? "var(--fcs-pos)" : "var(--fcs-neg)");

// ---------------------------------------------------------------------------------------------------------- side panel: the methods
/** How the shown net profit estimate is made, in one sentence (known issue "cz"): revenue x margin. A company whose margin cannot carry it has no net
 *  profit forecast at all since task #961, fix 11 (the latest year held flat is a stand-in, not a forecast). */
export const PROFIT_HOW = "Our statistical model multiplies each year's revenue estimate by the company's median net margin over its latest three reported years, so it moves with revenue year by year.";

export function MethodsPanel({ methods, H, row, metric, M, hoverMethod, onHoverMethod, note, why }: {
  methods: MethodLine[]; H: number; row: Row | undefined; metric: MetricKey; M: Metric; hoverMethod: string | null; onHoverMethod: (k: string | null) => void; note: string | null; why: string | null;
}) {
  const blend = row ? row[metric] : null;
  if (why) return (
    <div className="fcs-card fcs-panel">
      <div className="fcs-panel-h"><h2 className="fcs-h2">How the estimate is built</h2><span className="fcs-qb fcs-prop">Proprietary</span></div>
      <p className="fcs-empty" role="note">{why}</p>
    </div>);
  const name = metric === "eps" ? "EPS" : M.label.toLowerCase();
  return (
    <div className="fcs-card fcs-panel">
      <div className="fcs-panel-h"><h2 className="fcs-h2">How the estimate is built</h2><span className="fcs-qb fcs-prop">Proprietary</span></div>
      <p className="fcs-muted12">Five methods each make their own {name} estimate for {row?.y ?? "the year chosen"}. {metric === "rev"
        ? "Our statistical model takes the middle one of drift, damped trend and Theta each year, the combination that came closest in FinLit's tests."
        : PROFIT_HOW} A single method has no range of its own, so read its figure beside the range. {touchWords("Hover a method to draw its line.")}</p>
      {methods.map((m) => {
        const v = methodValue(m, metric, H), d = v != null && blend != null && blend !== 0 ? v / blend - 1 : null;
        return (
          <div key={m.key} className={`fcs-wrow fcs-tip${hoverMethod === m.key ? " on" : ""}`} tabIndex={0}
            onMouseEnter={() => onHoverMethod(m.key)} onMouseLeave={() => onHoverMethod(null)} onFocus={() => onHoverMethod(m.key)} onBlur={() => onHoverMethod(null)}>
            <i className="fcs-mdot" style={{ background: m.color }} />
            <span className="fcs-wrow-l">{m.label}{m.inEstimate[metric] && <small className="fcs-in">in our estimate</small>}</span>
            <span className="fcs-wrow-v"><span className="fcs-num">{v == null ? DASH : M.fmt(v)}</span>
              <span className="fcs-num" style={{ color: v == null ? "var(--fcs-tx3)" : tone(d) }}>{v == null ? "no estimate" : d == null ? "" : Math.abs(d) < 0.005 ? "in line with our estimate" : `${pc(d)} vs our estimate`}</span></span>
            <span className="fcs-tb">{m.full}: {m.desc}{v == null && m.reason ? ` No estimate here: ${m.reason}` : ""}</span>
          </div>
        );
      })}
      {row && row[`${metric}Lo` as const] != null && <div className="fcs-blend fcs-blend961"><b>80% range</b><b className="fcs-num">{M.fmt(row[`${metric}Lo` as const])} – {M.fmt(row[`${metric}Hi` as const])}</b></div>}
      <div className="fcs-blend"><span>Our statistical model, middle figure</span><span className="fcs-num">{blend == null ? DASH : M.fmt(blend)}</span></div>
      {note && <div className="fcs-note">{note}</div>}
    </div>
  );
}

// ---------------------------------------------------------------------------------------------------------- side panel: your assumptions
/** One assumption box. It keeps the text as typed while it has the focus (known issue "cz": the box used to show the stored value back after every
 *  key, as "1.0" after the "1" of "12", so typing 12 left 1.0); a valid number is used at once (within the limits) and the box shows the stored value
 *  again on leaving it or when a case is picked. */
function OwnInput({ f, value, onChange }: { f: (typeof OWN_FIELDS)[number]; value: number; onChange: (v: number) => void }) {
  const shown = (value * 100).toFixed(1);
  const [text, setText] = useState(shown);
  const typing = useRef(false);
  useEffect(() => { if (!typing.current) setText(shown); }, [shown]);
  return (
    <input type="number" inputMode="decimal" min={f.min} max={f.max} step={f.step} value={text} aria-label={f.label} aria-describedby={`fcs-own-${f.k}`}
      onFocus={() => { typing.current = true; }} onBlur={() => { typing.current = false; setText(shown); }}
      onChange={(e) => { setText(e.target.value); const v = parseFloat(e.target.value); if (!Number.isNaN(v)) onChange(clampOwn(f.k, v)); }} />
  );
}

/** The reader's own growth, margin and share change. `compact` (known issue "cz"): the same boxes under "How the estimate is built" in the other two
 *  modes, three in a row with short labels; typing in one or picking a case switches the page to Your assumptions (ForecastStudioPage). The element
 *  tree is the same in both forms, so the box being typed in keeps its focus when the page switches. */
export function AssumptionsPanel({ values, scenario, onScenario, onChange, hints, why, compact = false }: {
  values: Own | null; scenario: string; onScenario: (k: "low" | "mid" | "high") => void; onChange: (k: keyof Own, v: number) => void; hints: Record<keyof Own, string>; why: string | null; compact?: boolean;
}) {
  return (
    <div className={`fcs-card fcs-panel fcs-gap16${compact ? " fcs-own-mini" : ""}`} aria-label={compact ? "Your assumptions" : undefined} role={compact ? "group" : undefined}>
      <div><h2 className="fcs-h2">Your assumptions</h2><p className="fcs-muted12 fcs-mt4">{compact ? "Type a number or pick a case: the chart switches to them."
        : "Start from a case, then type your own numbers. Every year is recalculated line by line from the latest reported year."}</p></div>
      {why || !values ? <p className="fcs-empty" role="note">{why ?? "Your assumptions need the latest reported year."}</p> : <>
        <div className={`fcs-seg${compact ? " fcs-seg-sm" : ""}`} role="group" aria-label="Case">
          {([["low", "Lower"], ["mid", "Middle"], ["high", "Higher"]] as const).map(([k, l]) => <button key={k} type="button" className={scenario === k ? "on" : ""} aria-pressed={scenario === k} style={{ flex: 1 }} onClick={() => onScenario(k)}>{l}</button>)}
        </div>
        <div className="fcs-ofl">{OWN_FIELDS.map((f) => (
          <label key={f.k} className="fcs-fl">
            <span className="fcs-fl-l">{compact ? f.short : f.label}</span>
            <span className="fcs-numin">
              <OwnInput f={f} value={values[f.k]} onChange={(v) => onChange(f.k, v)} />
              <span className="fcs-suf">%</span>
            </span>
            <span className={compact ? "fcs-sr" : "fcs-hint"} id={`fcs-own-${f.k}`}>{compact ? `${f.label}. ` : ""}{hints[f.k]} Limits {f.min}% to {f.max}%.</span>
          </label>
        ))}</div>
        {!compact && <p className="fcs-hint">If these assumptions held. Not a prediction or advice; no range is drawn for your own numbers.</p>}
      </>}
    </div>
  );
}

// ---------------------------------------------------------------------------------------------------------- year to year
export function YearToYear({ years, from, to, onFrom, onTo, metrics, fyEnd }: { years: Row[]; from: string; to: string; onFrom: (y: string) => void; onTo: (y: string) => void; metrics: Record<MetricKey, Metric>; fyEnd: number | null }) {
  const a = years.find((y) => y.y === from), b = years.find((y) => y.y === to);
  if (!a || !b) return <div className="fcs-card fcs-l3c"><h2 className="fcs-h2">Year to year</h2><p className="fcs-empty">No years to compare: this company has no reported years stored.</p></div>;
  const ia = years.indexOf(a), ib = years.indexOf(b), n = Math.abs(ib - ia);
  const items = (["rev", "np", "eps"] as MetricKey[]).map((k) => { const M = metrics[k], va = a[k], vb = b[k]; return { M, k, va, vb, ch: va != null && vb != null && va > 0 ? vb / va - 1 : null }; });
  const mx = Math.max(...items.map((x) => Math.abs(x.ch ?? 0)), 0.0001);
  const opts: [string, string][] = years.map((y) => [y.y, `${y.y} · ${fyShort(y.y, fyEnd)}${y.est ? " · est." : ""}`]);
  return (
    <div className="fcs-card fcs-l3c">
      <div><h2 className="fcs-h2">Year to year</h2><p className="fcs-muted12 fcs-mt2">Pick any two years — reported or estimated — and see what changed.</p></div>
      <div className="fcs-yy-pick">
        <Select label="From" value={from} onChange={onFrom} options={opts} full />
        <button type="button" className="fcs-ic fcs-yy-swap" aria-label="Swap the two years" onClick={() => { onFrom(to); onTo(from); }}><Icon d={I.swap} size={14} /></button>
        <Select label="To" value={to} onChange={onTo} options={opts} full />
      </div>
      {items.map(({ M, k, va, vb, ch }) => {
        const yr = n && va != null && vb != null ? cagr(ia < ib ? va : vb, ia < ib ? vb : va, n) : null;
        const rate = ia < ib ? yr : yr == null ? null : 1 / (1 + yr) - 1;
        return (
          <div key={k} className="fcs-yy-row">
            <div className="fcs-yy-top"><b>{M.label}</b><span className="fcs-num">{M.fmt(va)} → <b>{M.fmt(vb)}</b></span></div>
            <div className="fcs-yyb"><i style={{ width: `${n && ch != null ? (Math.abs(ch) / mx) * 100 : 0}%`, background: tone(ch) }} /></div>
            <div className="fcs-yy-bot fcs-num"><b style={{ color: tone(ch) }}>{n ? (ch == null ? DASH : pc(ch)) : DASH}</b>
              <span>{!n ? "Same year" : va == null || vb == null ? "Not reported for one of the years" : k !== "rev" && (a.est || b.est) ? (k === "np" ? "Follows the revenue forecast" : "Follows the net profit forecast") : rate == null ? "No yearly rate: a loss or zero at one end" : `${pc(rate)} a year over ${yearsWord(n)}`}</span></div>
          </div>
        );
      })}
      {[a, b].filter((r) => r.est && r.epsLo != null).map((r) => <div key={r.y} className="fcs-hint fcs-num">{r.y} 80% range: revenue {metrics.rev.fmt(r.revLo)} – {metrics.rev.fmt(r.revHi)}, net profit {metrics.np.fmt(r.npLo)} – {metrics.np.fmt(r.npHi)}, EPS {metrics.eps.fmt(r.epsLo)} – {metrics.eps.fmt(r.epsHi)}.</div>)}
      <div className="fcs-hint">{a.est || b.est ? "Estimates are middle figures and come from our statistical model." : "Both years are reported figures."}</div>
    </div>
  );
}

// ---------------------------------------------------------------------------------------------------------- guess the EPS
const STEPS = [0.05, 0.1, 0.25, 0.5, 1, 2.5, 5, 10, 25, 50, 100, 250, 500];
/** The guess list: about 28 options from below the reported EPS to past the top of the range, a round step apart (the pack's ₹2.50 suits an EPS near ₹60). */
export function guessOptions(base: number, target: number, lo: number | null, hi: number | null) {
  const vals = [base, target, lo ?? target, hi ?? target];
  const span = Math.max(Math.abs(target) * 0.5, Math.max(...vals) - Math.min(...vals), 0.5);
  const from = Math.min(...vals) - span * 0.3, to = Math.max(...vals) + span * 0.25;
  const step = STEPS.find((s) => (to - from) / s <= 30) ?? 1000;
  const out: number[] = [];
  for (let x = Math.floor(from / step) * step; x <= Math.ceil(to / step) * step + 1e-9; x += step) out.push(Number(x.toFixed(2)));
  return { values: out, step, lo: out[0], hi: out[out.length - 1] };
}
export function GuessEps({ base, baseYear, target, guess, onGuess, revealed, onReveal, onAgain, log }: {
  base: number | null; baseYear: string | null; target: Row | undefined; guess: number | null; onGuess: (v: number | null) => void; revealed: boolean;
  onReveal: (r: { inside: boolean; miss: number }) => void; onAgain: () => void; log: { inside: boolean; miss: number }[];
}) {
  const head = <div><h2 className="fcs-h2">Guess the EPS</h2><p className="fcs-muted12 fcs-mt2">Before you peek: where do you think EPS lands in {target?.y ?? "the year chosen"}? Pick your guess, then reveal our estimate.</p></div>;
  if (base == null || !target || target.eps == null) {
    return <div className="fcs-card fcs-l3c">{head}<p className="fcs-empty" role="note">{base == null ? `No reported EPS for ${baseYear ?? "the latest year"} is stored, so there is nothing to guess from.` : `No EPS estimate to compare with: ${target?.epsWhy ?? "none for this year."}`}</p></div>;
  }
  const t = target.eps, { values, step, lo, hi } = guessOptions(base, t, target.epsLo, target.epsHi);
  const opts: [string, string][] = [["", "Pick a guess…"], ...values.map((x): [string, string] => [x.toFixed(2), `${rupee(x)}${Math.abs(x - base) < step / 2 ? `  · about ${baseYear}’s EPS` : ""}`])];
  const pos = (v: number) => `${Math.max(0, Math.min(100, ((v - lo) / (hi - lo)) * 100))}%`;
  const g = guess ?? base, diff = t !== 0 ? (g - t) / Math.abs(t) : 0;
  const hasRange = target.epsLo != null && target.epsHi != null, inside = hasRange && g >= (target.epsLo as number) && g <= (target.epsHi as number);
  return (
    <div className="fcs-card fcs-l3c">
      {head}
      <Select label={`Your EPS guess for ${target.y}`} value={guess == null ? "" : guess.toFixed(2)} onChange={(v) => onGuess(v === "" ? null : parseFloat(v))} options={opts} full />
      <span className="fcs-hint">{baseYear} reported EPS was {rupee(base)}. Each option is {rupee(step)} apart.</span>
      <div className="fcs-gtrack" aria-hidden="true">
        {revealed && <>{hasRange && <span className="fcs-rg" style={{ left: pos(target.epsLo as number), width: `${(((target.epsHi as number) - (target.epsLo as number)) / (hi - lo)) * 100}%` }} />}<span className="fcs-tm" style={{ left: pos(t) }} /></>}
        <span className="fcs-gm" style={{ left: pos(g) }} />
      </div>
      {!revealed
        ? <button type="button" className="fcs-btn fcs-bp fcs-self-start" onClick={() => onReveal({ inside, miss: Math.abs(diff) })} disabled={guess == null}>Reveal our estimate</button>
        : (
          <div className="fcs-reveal" aria-live="polite">
            <div className="fcs-num">{hasRange ? <>80% range <b className="fcs-acc-t">{rupee(target.epsLo)} – {rupee(target.epsHi)}</b></> : `No range: ${target.epsWhy ?? "none for this year."}`} · middle figure {rupee(t)}</div>
            <div className="fcs-reveal-m" style={{ color: inside ? "var(--fcs-pos)" : "var(--fcs-warn)" }}>{inside ? "Inside our 80% range — nicely judged." : Math.abs(diff) < 0.0005 ? "The same as our estimate." : `${diff > 0 ? "More hopeful" : "More cautious"} than our estimate, by ${Math.abs(diff * 100).toFixed(1)}%.`}</div>
            <button type="button" className="fcs-lnk" onClick={onAgain}>Guess again</button>
          </div>
        )}
      <div className="fcs-scores">
        <span className="fcs-score"><b className="fcs-num">{log.length}</b><span>guesses</span></span>
        <span className="fcs-score"><b className="fcs-num" style={{ color: "var(--fcs-pos)" }}>{log.filter((x) => x.inside).length}</b><span>inside the range</span></span>
        <span className="fcs-score"><b className="fcs-num">{log.length ? `${(Math.min(...log.map((x) => x.miss)) * 100).toFixed(1)}%` : DASH}</b><span>closest, off by</span></span>
      </div>
    </div>
  );
}

// ---------------------------------------------------------------------------------------------------------- how EPS is calculated
export function EpsFormula({ row, latest, mine }: { row: Row | undefined; latest: FcEpsSeries["latest"]; mine: boolean }) {
  const ok = row && row.np != null && row.sh != null && row.eps != null;
  return (
    <div className="fcs-card fcs-l3c">
      <div><h2 className="fcs-h2">How EPS is calculated</h2><p className="fcs-muted12 fcs-mt2">The formula, then {row?.y ?? "the first estimate year"} worked through with {mine ? "your assumptions" : "our estimate"}.</p></div>
      <div className="fcs-fx"><b>EPS</b><span className="fcs-op">=</span>(Net profit to equity shareholders <span className="fcs-op">−</span> preference dividends)<span className="fcs-op">÷</span>weighted average diluted shares</div>
      <div>
        {([[`Net profit, ${row?.y ?? ""} ${mine ? "your assumptions" : "estimate"}`, cr(row?.np)], ["Owners’ share after minority interest", "Already taken out"], ["Preference dividends", "Not stored separately"],
          ["Weighted average diluted shares", row?.sh != null ? `${row.sh.toFixed(2)} Cr` : DASH]] as [string, string][]).map(([k, v]) => (
          <div key={k} className="fcs-kvrow"><span>{k}</span><b className="fcs-num">{v}</b></div>
        ))}
      </div>
      {latest && latest.reportedEps != null && <p className="fcs-hint">Check on {latest.period}: the filed EPS was {rupee(latest.reportedEps)}; reported net profit ÷ diluted shares gives {rupee(latest.profitPerShare)}. The net profit above leaves out one-off items.</p>}
      <div className="fcs-worked">
        <div className="fcs-lbl">{row?.y ?? "Estimate"}, worked through</div>
        {ok ? <div className="fcs-num fcs-fx">{cr(row.np)} <span className="fcs-op">÷</span> {row.sh!.toFixed(2)} Cr shares <span className="fcs-op">=</span> <span className="fcs-rv">{rupee(row.eps)}</span></div>
          : <div className="fcs-hint">{row?.epsWhy && row.eps == null ? row.epsWhy : "No EPS estimate for this year: the net profit estimate or the share count is missing."}</div>}
      </div>
    </div>
  );
}

// ---------------------------------------------------------------------------------------------------------- year by year
function QuarterTable({ d }: { d: Forecast2 }) {
  const r = stSeries(d.kinds.revenue.quarterly, "quarterly"), p = stSeries(d.kinds.profit.quarterly, "quarterly");
  const periods = [...new Set([...r.points.map((x) => x.period), ...p.points.map((x) => x.period)])];
  const by = (s: typeof r, q: string) => s.points.find((x) => x.period === q);
  const rg = (x: ReturnType<typeof by>) => (!x || x.status === "actual" ? DASH : x.lo != null && x.hi != null ? `${cr(x.lo)} – ${cr(x.hi)}` : "No range");
  const why = [d.kinds.revenue.quarterly, d.kinds.profit.quarterly].map((s: FcSeries) => (!s.available ? s.reason : null)).filter(Boolean);
  const miss = ([["Revenue", d.kinds.revenue.quarterly], ["Net profit", d.kinds.profit.quarterly]] as const).map(([n, s]) => (s.available && s.pastError ? `${n}: ${s.pastError.text.charAt(0).toLowerCase()}${s.pastError.text.slice(1)}` : null)).filter(Boolean);
  return (
    <>
      {miss.length > 0 && <p className="fcs-hint fcs-mb8">{miss.join(" ")} An estimate’s figure is the middle of its range.</p>}
      <div className="fcs-card fcs-tw"><table className="fcs-t">
        <caption className="fcs-sr">Reported and estimated quarterly revenue and net profit, rupees crore</caption>
        <thead><tr><th scope="col">Quarter</th><th scope="col">Revenue 80% range</th><th scope="col">Revenue</th><th scope="col">Net profit 80% range</th><th scope="col">Net profit</th></tr></thead>
        <tbody>{periods.map((q) => { const a = by(r, q), b = by(p, q), est = a?.status === "estimate" || b?.status === "estimate"; return (
          <tr key={q}><td><b>{q}</b> <span className="fcs-hint">{est ? "estimate" : "reported"}</span></td>
            <td className="fcs-num fcs-muted" title={a?.reason ?? undefined}>{rg(a)}</td><td className={`fcs-num${est ? " est" : ""}`}>{a?.value == null ? DASH : Math.round(a.value).toLocaleString("en-IN")}</td>
            <td className="fcs-num fcs-muted" title={b?.reason ?? undefined}>{rg(b)}</td><td className={`fcs-num${est ? " est" : ""}`}>{b?.value == null ? DASH : Math.round(b.value).toLocaleString("en-IN")}</td></tr>); })}</tbody>
      </table></div>
      {why.map((w) => <p key={w} className="fcs-hint fcs-mt8">{w}</p>)}
      {(d.kinds.profit.quarterly.note || d.kinds.revenue.quarterly.method) && <p className="fcs-hint fcs-mt8">{[d.kinds.revenue.quarterly.method && `Revenue: ${d.kinds.revenue.quarterly.method}`, d.kinds.profit.quarterly.method && `Net profit: ${d.kinds.profit.quarterly.method}`].filter(Boolean).join(" ")} EPS is estimated by year only.</p>}
    </>
  );
}

export function YearTable({ s, d, rows, hoverYear, onHoverYear, mine, onCsv }: { s: Studio; d: Forecast2; rows: Row[]; hoverYear: string | null; onHoverYear: (y: string | null) => void; mine: boolean; onCsv: () => void }) {
  const [freq, setFreq] = useState<Freq>("annual");
  const all = [...s.history, ...rows];
  const noRange = rows.filter((r) => r.est && r.eps != null && r.epsLo == null && r.epsWhy);
  const groups = [...new Set(noRange.map((r) => r.epsWhy))].map((w) => ({ w, ys: noRange.filter((r) => r.epsWhy === w).map((r) => r.y) }));
  const n0 = (v: number | null) => (v == null ? DASH : Math.round(v).toLocaleString("en-IN"));
  return (
    <section aria-labelledby="fcs-yy">
      <div className="fcs-sec-h"><h2 id="fcs-yy" className="fcs-h2">Year by year</h2>
        <span className="fcs-sec-r">
          <span className="fcs-hint">{freq === "annual" ? (mine ? "Your assumptions in mint" : "Estimates in mint") + " · ₹ crore unless shown" : "Quarters · ₹ crore · tested estimates"}</span>
          {!mine && <span className="fcs-seg fcs-seg-sm" role="group" aria-label="Years or quarters">{([["annual", "Yearly"], ["quarterly", "Quarterly"]] as const).map(([k, l]) => <button key={k} type="button" className={freq === k ? "on" : ""} aria-pressed={freq === k} onClick={() => setFreq(k)}>{l}</button>)}</span>}
          {freq === "annual" && <button type="button" className="fcs-btn fcs-sm" onClick={onCsv}>Download CSV</button>}
        </span>
      </div>
      {freq === "quarterly" && !mine ? <QuarterTable d={d} /> : <>
        <div className="fcs-card fcs-tw"><table className="fcs-t">
          <caption className="fcs-sr">Revenue, net margin, net profit, diluted shares and EPS by financial year, reported then estimated</caption>
          <thead><tr><th scope="col" style={{ width: "14%" }}>Year</th><th scope="col" style={{ width: "15%" }}>Revenue</th><th scope="col" style={{ width: "11%" }}>Net margin</th><th scope="col" style={{ width: "15%" }}>Net profit</th><th scope="col" style={{ width: "14%" }}>Diluted shares (Cr)</th><th scope="col" style={{ width: "19%" }}>EPS 80% range</th><th scope="col" style={{ width: "12%" }}>EPS</th></tr></thead>
          <tbody>
            {all.map((r) => (
              <tr key={r.y} className={hoverYear === r.y ? "on" : ""} onMouseEnter={() => onHoverYear(r.y)}>
                <td><b>{r.y}</b> <span className="fcs-hint">{fyShort(r.y, s.fyEnd)} · {r.est ? (mine ? "yours" : "estimate") : "reported"}</span></td>
                <td className={`fcs-num${r.est ? " est" : ""}`}>{r.est && r.revLo != null && <span className="fcs-blk fcs-rgc961">{n0(r.revLo)} – {n0(r.revHi)}</span>}{n0(r.rev)}</td>
                <td className={`fcs-num${r.est ? " est" : ""}`}>{r.mar == null ? DASH : `${(r.mar * 100).toFixed(1)}%`}</td>
                <td className={`fcs-num${r.est ? " est" : ""}`}>{r.est && r.npLo != null && <span className="fcs-blk fcs-rgc961">{n0(r.npLo)} – {n0(r.npHi)}</span>}{n0(r.np)}</td>
                <td className={`fcs-num${r.est ? " est" : ""}`}>{r.sh == null ? DASH : r.sh.toFixed(1)}</td>
                <td className="fcs-num fcs-muted" title={r.est && r.epsLo == null ? r.epsWhy ?? undefined : undefined}>{!r.est ? DASH : r.epsLo != null ? `${rupee(r.epsLo)} – ${rupee(r.epsHi)}` : "No range"}</td>
                <td className={`fcs-num fcs-b${r.est ? " est" : ""}`}>{rupee(r.eps)}</td>
              </tr>
            ))}
          </tbody>
        </table></div>
        <p className="fcs-hint fcs-mt8">Net profit is to shareholders, without one-off items; reported EPS is the diluted EPS the company filed (with any one-off items).{s.history.some((r) => r.eps == null || r.rev == null || r.np == null) ? " A dash in a reported year: the figure is not stored for that year." : ""}</p>
        {!mine && rows.some((r) => r.revLo != null) && <p className="fcs-hint fcs-mt4">An estimated year shows its 80% range first, then the middle figure.</p>}
        {!mine && groups.map((g) => <p key={g.w} className="fcs-hint fcs-mt4"><b>{g.ys.join(", ")}:</b> {g.w}</p>)}
      </>}
    </section>
  );
}

// ---------------------------------------------------------------------------------------------------------- the model card
export function ModelNote({ s, d, metric, H }: { s: Studio; d: Forecast2; metric: MetricKey; H: number }) {
  const kind = metric === "rev" ? "revenue" : "profit";
  const block = d.kinds[kind].annual;
  const shown = stSeries(block, "annual", H);
  const acc = accuracyLines(block, "annual", H, shown);
  const checks: [string, typeof s.check.rev][] = [["Revenue", s.check.rev], ["Net profit", s.check.np]];
  return (
    <div className="fcs-card fcs-pad24">
      <div className="fcs-panel-h"><h2 className="fcs-h2">Our statistical model</h2><span className="fcs-qb fcs-prop">Proprietary</span></div>
      <p className="fcs-muted125">FinLit’s own choice of methods, tested on the past results of more than 1,100 listed companies using only the figures known at the time. Which method is shown and how its range is measured is FinLit’s own. In the background it uses these well-known methods:</p>
      {[...METHOD_ORDER.map((k) => METHOD_INFO[k]), ...EXTRA_METHODS].map((m) => <div key={m.full} className="fcs-mdl-li"><i /><span><b>{m.full}</b> — {m.desc}</span></div>)}
      <div className="fcs-walk">
        <h3 className="fcs-h3">How it did on this company</h3>
        <p className="fcs-muted12">We hid each of the latest years, estimated it from the years before only, then compared with what was reported.</p>
        {checks.map(([label, list]) => list.length ? list.map((w) => (
          <div key={label + w.period} className="fcs-walk-row"><b>{w.period}</b>
            <span className="fcs-num">{label}: {w.estimate == null ? w.reason : `estimated ${cr(w.estimate)} · reported ${cr(w.reported)}`}</span>
            <b className="fcs-num" style={{ color: w.missPct == null ? "var(--fcs-tx3)" : Math.abs(w.missPct) < 5 ? "var(--fcs-pos)" : "var(--fcs-warn)" }}>{w.missPct == null ? DASH : `${pc(w.missPct / 100)} off`}</b></div>
        )) : <p key={label} className="fcs-hint">{label}: {s.why[label === "Revenue" ? "rev" : "np"] ?? "no check for this company."}</p>)}
        {s.check.np.some((w) => w.estimate != null) && <p className="fcs-hint fcs-mt4">Net profit’s estimate is that year’s revenue estimate, made from the years before it only, times the median net margin of the three years before it.</p>}
      </div>
      <div className="fcs-walk">
        <h3 className="fcs-h3">How close it came across listed companies · {metric === "rev" ? "revenue" : metric === "eps" ? "net profit (EPS follows it)" : "net profit"}</h3>
        {acc.length ? <ul className="fcs-acc-l">{acc.map((l) => <li key={l}>{l}</li>)}</ul> : <p className="fcs-hint">{block.accuracy?.find((a) => a.reason)?.reason ?? "The accuracy appears after tonight's accuracy test has run."}</p>}
        {block.rangeWindow?.text && <p className="fcs-hint fcs-mt4">{block.rangeWindow.text} The range aims to hold about {block.rangeLevel ?? 80}% of later results.</p>}
        {block.spread?.text && <p className="fcs-hint fcs-mt4">{block.spread.text}</p>}
        {s.sizeNote && <p className="fcs-hint fcs-mt4">{s.sizeNote}</p>}
      </div>
    </div>
  );
}
