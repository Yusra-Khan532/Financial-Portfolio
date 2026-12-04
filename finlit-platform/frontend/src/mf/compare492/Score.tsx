// Task #492 (section 5): the Mutual Fund Score of the compared schemes, moved above the chart and the table. The figures are the stored scores from
// /api/mf/scores (the same request and the same Gold rule as mf/ScoreCompare.tsx; nothing is scored here). A scheme without a score shows a dashed ring and
// the reason, never a 0; a real 0 is drawn as an empty ring with "0.0". Below Gold every card shows a lock and no value is shown.
import { useState } from "react";
import { Link } from "react-router";
import { Icon } from "../../lib/icons";
import { dateIN } from "../../lib/format";
import { MF_METHOD_URL, MF_SCORE_COMPLIANCE, PART_HIGH, bandOf, SCORE_BANDS, scoreText, wordBand, wordPos, type ScoreItem } from "../../lib/mfScore";
import { PILLARS } from "../../lib/mfScoreUp";
import { bandVar } from "../../lib/scoreBands";
import { scoreWhy } from "../../lib/fundCompare492";
import { Radar } from "../Radar";
import { Lines } from "../ScoreCompare";
import { SERIES_STYLE } from "../FundChart";
import { Swatch } from "./CompareChart";
import { TIPS, Tip } from "./tips";

const RC = 2 * Math.PI * 40;

/** The score ring: a value, a dashed "No score" ring, or a lock below Gold. */
export function Ring({ v, locked, label }: { v: number | null | undefined; locked: boolean; label: string | null | undefined }) {
  if (locked) return <svg className="fcx-ring fcx-lock" viewBox="0 0 100 100" role="img" aria-label="Score locked: part of the Gold plan"><circle cx="50" cy="50" r="40" className="fcx-trk" /><text x="50" y="47" textAnchor="middle" className="fcx-rn">Gold</text><text x="50" y="63" textAnchor="middle" className="fcx-ru">plan</text></svg>;
  if (v == null) return <svg className="fcx-ring fcx-none" viewBox="0 0 100 100" role="img" aria-label="No score"><circle cx="50" cy="50" r="40" className="fcx-trk fcx-dash" /><text x="50" y="50" textAnchor="middle" className="fcx-rn">—</text><text x="50" y="65" textAnchor="middle" className="fcx-ru">no score</text></svg>;
  const frac = Math.max(0, Math.min(1, v / 100));
  return (
    <svg className="fcx-ring" viewBox="0 0 100 100" role="img" aria-label={`Score ${scoreText(v)} out of 100${label ? `: ${label}` : ""}`}>
      <circle cx="50" cy="50" r="40" className="fcx-trk" />
      {frac > 0 && <circle cx="50" cy="50" r="40" fill="none" stroke={bandVar(bandOf(v))} strokeWidth="8" strokeLinecap="round" strokeDasharray={`${frac * RC} ${RC}`} transform="rotate(-90 50 50)" />}
      <text x="50" y="52" textAnchor="middle" className="fcx-rn">{scoreText(v)}</text>
      <text x="50" y="67" textAnchor="middle" className="fcx-ru">/ 100</text>
    </svg>
  );
}

function Parts({ it }: { it: ScoreItem }) {
  return (
    <ul className="fcx-parts" aria-label="The four parts of the score">
      {PILLARS.map(([k, name]) => {
        const word = it.pillars?.[k] ?? null, pts = it.pillarScores?.[k] ?? null, band = wordBand(word);
        const width = pts != null ? Math.max(0, Math.min(100, pts)) : wordPos(word) ?? 0;
        return (
          <li key={k} title={PART_HIGH[k] ? `Higher is better: ${PART_HIGH[k]}` : undefined}>
            <span className="fcx-pn">{name}</span>
            <span className={"fcx-bar" + (word ? "" : " fcx-bar-none")} aria-hidden="true"><i style={{ width: `${width}%`, background: bandVar(band) }} /></span>
            <b className={"fcx-pv b-" + band}>{pts != null && <span className="fcx-num">{scoreText(pts)}</span>}{word || "Not scored"}</b>
          </li>);
      })}
    </ul>
  );
}

export function ScoreSection({ codes, names, items, locked, loading, runDate }: { codes: number[]; names: string[]; items: ScoreItem[]; locked: boolean; loading: boolean; runDate?: string | null }) {
  const [open, setOpen] = useState(true);
  const by = new Map(items.map((i) => [i.code, i]));
  const its = codes.map((c) => by.get(c));
  const drawn = codes.map((c, i) => ({ c, i, it: its[i] })).filter((x) => x.it?.pillars && PILLARS.every(([k]) => wordPos(x.it!.pillars![k]) != null));
  const notDrawn = codes.map((c, i) => ({ c, i })).filter((x) => !drawn.some((d) => d.c === x.c));
  const passive = !locked && its.some((i) => i?.group === "OT-PASSIVE");
  return (
    <section className="fcx-sec" aria-labelledby="fcx-score-h" id="fcx-score">
      <div className="fcx-sh"><h2 id="fcx-score-h">Mutual Fund Score <Tip t={TIPS.score} /></h2>
        <button type="button" className="fcx-btn" aria-expanded={open} aria-controls="fcx-score-mean" onClick={() => setOpen((o) => !o)}><Icon name="info" />What does this score mean?</button></div>
      <div className="fcx-mean" id="fcx-score-mean" hidden={!open} role="note">
        <h3>How to read this score</h3>
        <p>Each scheme gets a score from 0 to 100 that sums up how its past looks on four parts: <b>Performance</b>, <b>Risk</b>, <b>Cost</b> and <b>Quality</b>, each against funds of the same category and plan. On every part a higher figure is better: on Risk it means a calmer ride, on Cost lower costs.</p>
        <p>The label follows the score: {SCORE_BANDS.slice().reverse().map(([w, a, b], i) => <span key={w}>{i ? ", " : ""}<b>{w}</b> {a}–{b}</span>)}. Use it to see where schemes differ, not to pick one.</p>
        <p><b>A higher score does not guarantee better future returns.</b> “No score” means no score is available for that scheme (for example an ETF, or too little history); it is not the same as a score of 0. <Link to={MF_METHOD_URL}>How the score is worked out</Link>.</p>
      </div>
      {loading && !items.length && !locked ? <div className="skeleton" style={{ height: 180 }} aria-busy="true" /> : (
        <div className="fcx-scoregrid">
          <ul className="fcx-scards" aria-label="Score of each scheme">
            {codes.map((c, i) => { const it = its[i]; return (
              <li key={c} className="fcx-scard">
                <Ring v={locked ? null : it?.final} locked={locked} label={it?.label} />
                <div className="fcx-sb">
                  <p className="fcx-sn"><Swatch i={i} w={18} /><Link to={`/funds/${c}`}>{names[i]}</Link></p>
                  {locked ? <p className="faint">Part of the Gold plan. <Link to="/plans">See plans</Link></p>
                    : it?.final != null ? <>
                      <p className="fcx-sl">{it.label}{it.status === "PROVISIONAL" ? ", provisional" : ""}{it.rank && it.rankOf ? <span className="faint"> · {it.rank} of {it.rankOf} in its category</span> : null}</p>
                      <Parts it={it} /></>
                    : <p className="fcx-why"><b>No score.</b> {scoreWhy(it)}</p>}
                </div>
              </li>); })}
          </ul>
          {!locked && drawn.length > 0 && (
            <div className="fcx-radar">
              <h3>Score shape <Tip t={TIPS.part} /></h3>
              <Radar label="The four parts of each scored scheme" series={drawn.map((d) => ({ name: names[d.i], values: PILLARS.map(([k]) => wordPos(d.it!.pillars![k])), color: SERIES_STYLE[d.i % 4].color }))} />
              {notDrawn.length > 0 && <p className="faint">Not drawn (no score): {notDrawn.map((x) => names[x.i]).join(", ")}.</p>}
            </div>)}
        </div>)}
      {!locked && <Lines codes={codes} names={names} />}
      {passive && <p className="fcx-fine"><Link to="/etfs/compare-index-funds">ETF vs index fund</Link>: see an ETF and an index fund on the same index side by side.</p>}
      <p className="fcx-fine">{MF_SCORE_COMPLIANCE} Compare funds of the same category and plan: a score is measured against funds of the same kind.{runDate && !locked ? ` Scored ${dateIN(runDate)}.` : ""}</p>
    </section>
  );
}
