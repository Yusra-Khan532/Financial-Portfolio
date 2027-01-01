// Task #722: the FinLit growth model (the page's earlier "Our model" and "Build your own growth model", tasks #146, #166 and #395) kept as the fifth
// method of the studio: every input with the company's or sector's own figure (and, for administrators only, its weight and what it adds: task #660, O8)
// (POST /api/outlook, docs/OUTLOOK.md), the reader's own growth rate for any input, the key takeaways, how close the method came on past results
// (WEIGHTS_TESTED), and "What this number assumes" where that is on.
import { useEffect, useRef, useState } from "react";
import { AssumePanel } from "../p1/assume/AssumePanel";
import { outlookRows } from "../p1/assume/rows";
import { nf } from "../lib/format";
import { useFeature } from "../lib/features";
import { HORIZONS, KIND_LABEL, VALUE_MAX, VALUE_MIN, VALUE_STEP, WEIGHTS_TESTED, changedValues, clampValue, companyValues, parseRate, signedPct, type Horizon, type Kind, type Outlook, type Values } from "../lib/outlook";
import { takeaways } from "../lib/outlookPick";
import { DASH } from "./format";

/** One rate box: the growth rate (percent a year) the reader expects for an input, typed in; empty keeps the company's figure (task #166's rules). */
function RateInput({ id, value, label, onCommit }: { id: string; value: number | null; label: string; onCommit: (v: number | null) => void }) {
  const shown = value == null ? "" : value.toFixed(1);
  const [text, setText] = useState(shown);
  const [bad, setBad] = useState(false);
  useEffect(() => { setText(shown); setBad(false); }, [shown]);
  const commit = (t: string) => { if (!t.trim()) { setBad(false); onCommit(null); return; } const v = parseRate(t); if (v == null) { setBad(true); return; } setBad(false); onCommit(v); };
  return (
    <span className={`fcs-numin fcs-numin-sm${bad ? " is-bad" : ""}`}>
      <input id={id} type="text" inputMode="decimal" autoComplete="off" value={text} placeholder="—" aria-label={`Your rate for ${label}, percent a year`} aria-invalid={bad || undefined}
        aria-describedby={bad ? `${id}-err` : undefined} onChange={(e) => setText(e.target.value)} onBlur={(e) => commit(e.target.value)} onKeyDown={(e) => { if (e.key === "Enter") commit((e.target as HTMLInputElement).value); }} />
      <span className="fcs-suf">%</span>
      {bad && <small id={`${id}-err`} className="fcs-err" role="alert">A rate from {VALUE_MIN}% to +{VALUE_MAX}% a year</small>}
    </span>
  );
}

export function GrowthModel({ horizon, model, mine, own, loading, onRate, onReset, note = null }: {
  horizon: Horizon; model: Record<Kind, Outlook | undefined>; mine: Record<Kind, Outlook | undefined>; own: Record<Kind, Values>; loading: boolean;
  onRate: (k: Kind, key: string, v: number | null) => void; onReset: (k: Kind) => void;
  /** known issue "cz": said here, where the rate was typed, when the page switched to All five methods to draw this model's line */
  note?: string | null;
}) {
  const [kind, setKind] = useState<Kind>("revenue");
  const assumeOn = useFeature("p1_assume");
  const ref = useRef<HTMLDivElement>(null);   // "How this estimate is built": the inputs table, where the assumptions panel's link goes
  const hz = HORIZONS.find((h) => h.key === horizon)!;
  const base = model[kind], d = mine[kind] ?? base;
  const moved = Object.keys(changedValues(companyValues(base), own[kind])).length;
  const lines = d ? takeaways(d, d.mode === "custom" ? base ?? null : null) : [];
  const full = !!d?.rate.rows.some((r) => r.weightPct != null);   // task #660 (O8): the server sends the weights to administrators only
  const arows = assumeOn && d ? outlookRows(d) : null;
  return (
    <section className="fcs-card fcs-pad24 fcs-gmc" aria-labelledby="fcs-gm-h">
      <div className="fcs-panel-h"><h2 id="fcs-gm-h" className="fcs-h2">FinLit growth model</h2><span className="fcs-qb">{moved ? "Your rates active" : full ? "Weights shown" : "Inputs shown"}</span></div>
      <p className="fcs-muted125">The fifth method beside our statistical model: one yearly growth rate from the company’s own growth and its sector’s, and FinLit’s own model combines them for {hz.span}. Type your own growth rate for any input; its line under “All five methods” follows it. Only changed rates are used.</p>
      {note && <p className="fcs-switched" role="status">{note}</p>}
      <div className="fcs-seg fcs-seg-sm fcs-gm-seg" role="group" aria-label="Revenue or net profit">
        {(["revenue", "profit"] as Kind[]).map((k) => <button key={k} type="button" className={kind === k ? "on" : ""} aria-pressed={kind === k} onClick={() => setKind(k)}>{k === "profit" ? "Net profit" : "Revenue"}</button>)}
      </div>
      <p className="fcs-hint fcs-mt4">{WEIGHTS_TESTED} This method has no range of its own, so read it beside the 80% range above.</p>
      {!d ? <p className="fcs-hint">{loading ? "Loading the FinLit growth model…" : "The FinLit growth model did not load for this company."}</p> : <>
        <div ref={ref} className="fcs-tw fcs-gm-tw"><table className="fcs-t fcs-t-gm">
          <caption className="fcs-sr">{full ? "Inputs, weights and what each adds to" : "Inputs to"} the {KIND_LABEL[kind].toLowerCase()} growth rate</caption>
          <thead><tr><th scope="col">Input</th><th scope="col">Company or sector figure</th>{full && <><th scope="col">Weight</th><th scope="col">Weight used</th><th scope="col">Adds</th></>}<th scope="col">Your rate</th></tr></thead>
          <tbody>{d.rate.rows.map((r) => {
            const b = base?.rate.rows.find((x) => x.key === r.key), fig = b?.valuePct ?? r.actualPct ?? null;
            return (
              <tr key={r.key} className={r.status === "unavailable" ? "is-na" : ""}>
                <td><b>{r.label}</b><small className="fcs-hint fcs-blk">{r.status === "ok" ? r.method ?? "" : r.reason}</small></td>
                <td className="fcs-num">{fig == null ? DASH : signedPct(fig, 2)}{r.capped && r.rawPct != null && <small className="fcs-hint fcs-blk">limited from {signedPct(r.rawPct, 1)}</small>}</td>
                {full && <><td className="fcs-num">{nf(r.weightPct ?? 0, 1)}%</td>
                <td className="fcs-num">{r.status === "ok" ? `${nf(r.effectiveWeightPct ?? 0, 1)}%` : DASH}</td>
                <td className="fcs-num">{r.contributionPts == null ? DASH : signedPct(r.contributionPts, 2)}</td></>}
                <td><RateInput id={`fcs-gm-${kind}-${r.key}`} label={r.label} value={own[kind][r.key] ?? null} onCommit={(v) => onRate(kind, r.key, v == null ? null : clampValue(v))} /></td>
              </tr>);
          })}</tbody>
          <tfoot><tr><th scope="row">{full ? "Weighted growth rate, a year" : "Growth rate used, a year"}</th>{full && <><td /><td className="fcs-num">{nf(d.rate.rows.reduce((s, r) => s + (r.weightPct ?? 0), 0), 1)}%</td><td className="fcs-num">{d.rate.ratePct == null ? "" : "100.0%"}</td></>}<td className="fcs-num"><b>{d.rate.ratePct == null ? DASH : signedPct(d.rate.ratePct, 2)}</b></td><td /></tr></tfoot>
        </table></div>
        {d.rate.unavailable.length > 0 && <p className="fcs-hint fcs-mt8">Not available for this company: {d.rate.unavailable.join("; ")}. FinLit’s own model combines the others.</p>}
        {!d.forecast.available && <p className="fcs-empty fcs-mt8" role="note">No estimate from this model: {d.forecast.reason}</p>}
        {lines.length > 0 && <ul className="fcs-take">{lines.map((l) => <li key={l}>{l.replace("Choose “Build your own growth model” to set", "Type a rate in the last column to set")}</li>)}</ul>}
        {arows && <AssumePanel rows={arows} tool="outlook" target={() => ref.current} />}
        <p className="fcs-hint fcs-mt4">Each input is limited to {signedPct(d.inputCapPct, 0).replace("+", "−")} to {signedPct(d.inputCapPct, 0)} a year before it is used; your own rate can be {VALUE_MIN}% to +{VALUE_MAX}% (steps of {VALUE_STEP}). Sector figures are the median of the company’s industry (or, with fewer than {d.minPeers} peers, its sector).{d.isLender ? " A bank or lender: total income is used as its revenue." : ""}</p>
        <button type="button" className="fcs-btn fcs-sm fcs-mt8" onClick={() => onReset(kind)} disabled={!moved}>Reset {kind === "profit" ? "net profit" : "revenue"} to the company’s figures</button>
      </>}
    </section>
  );
}
