// Task #546: sections 01 to 05 of the mutual fund report: Mutual Fund Score, What changed, Returns, Risk, Cost and exit load.
// The score and its history are Gold's: below Gold the section shows the Gold lock and what the plan adds, never an estimate. Every figure carries its
// source and date; a blank says why. Describe, never advise.
import { useState } from "react";
import { Link } from "react-router";
import { useUI } from "../../lib/ui";
import { dateIN, nf } from "../../lib/format";
import { MF_METHOD_URL, PART_HIGH, SCORE_BANDS, type ScoreMetric } from "../../lib/mfScore";
import { fundShort, ordinal, parseExitLoad, pctS, pctU, ptsS, ROM_LEVELS, stepText, toneOf } from "../../lib/mfReport";
import { AreaChart, Swatch, WeeklyChart, type Series } from "./charts";
import { fact, type Report } from "./data";
import { figures } from "./FundReport";
import { BAND_COLOR, Dd, Fig, HBar, Lead, LockIcon, Ring, Seg, labelBadge, labelCls, tip } from "./ui";
import { fundBadgeParts } from "../../components/ScoreBadge";
import { Info } from "../../components/Info";
import { MF_TIP } from "../../lib/mfTips";

/** Task #660 L (SW-15): the score reads as the badge reads it everywhere else on the site, a whole number ("59", "59 out of 100"), not "58.9";
 *  changes ("rose 0.4 points") and the parts' points keep their decimal. */
const whole = (v: number, label?: string | null) => String(fundBadgeParts(v, label).n);

const metric = (r: Report, id: string): ScoreMetric | null => (r.score && !r.score.locked ? r.score.metrics?.find((m) => m.id === id && m.state !== "N" && m.state !== "F") ?? null : null);
const shown = (r: Report) => !!r.score && !r.score.locked && r.score.final != null;
const partW = (v: number | null | undefined) => (v == null ? null : v >= 70 ? "Strong" : v >= 50 ? "Fair" : "Weak");
const partCls = (w: string | null | undefined) => (w === "Strong" ? "hi" : w === "Fair" ? "mid" : w === "Weak" ? "lo" : "");
const andList = (xs: string[]) => (xs.length < 2 ? xs.join("") : `${xs.slice(0, -1).join(", ")} and ${xs[xs.length - 1]}`);

// ------------------------------------------------------------------------------------------------ peeks (the key figure of a closed section)

export function peekScore(r: Report) {
  const s = r.score;
  if (!s) return r.scoreLoading ? "" : "Not available right now";
  if (s.locked) return "Part of the Gold plan";
  if (s.final == null) return "Not scored";
  return `${whole(s.final, s.label)}, ${s.label}${s.rank ? `, ${ordinal(s.rank.rank)} of ${s.rank.of}` : ""}`;
}
export function peekTrend(r: Report) {
  if (r.score?.locked) return "Part of the Gold plan";
  const c = r.hist.data?.changes, pts = r.hist.data?.points || [];
  if (c) return `${c.delta > 0 ? "Up" : c.delta < 0 ? "Down" : "Level"} ${nf(Math.abs(c.delta), 1)} since ${dateIN(c.since, { day: "numeric", month: "short" })}`;
  return pts.length ? `${pts.length} week${pts.length === 1 ? "" : "s"} stored` : shown(r) ? "History starts with the weekly runs" : "No score history";
}
export function peekReturns(r: Report) {
  const f = figures(r);
  return `1 year ${pctS(f.ret("1y"))}, 3 years ${pctS(f.ret("3y"))} a year`;
}
export function peekRisk(r: Report) {
  const dc = figures(r).dc;
  if (dc != null) return `Fell ${nf(dc, 0)}% as much as similar funds in their falling months`;
  const v = r.d.risk.vol3y.value ?? r.d.risk.vol1y.value;
  return v != null ? `Volatility ${pctU(v)} a year` : figures(r).rom ? `Risk-o-meter: ${figures(r).rom}` : "Not enough NAV history";
}
export function peekCost(r: Report) {
  const f = figures(r);
  const ex = parseExitLoad(String(fact(r.facts, "exitLoad").v ?? ""));
  const load = ex ? (ex.steps.filter((s) => s.pct > 0).length ? `exit load ${ex.steps.filter((s) => s.pct > 0).map((s) => nf(s.pct, s.pct % 1 ? 2 : 0) + "%").join(" then ")}` : "no exit load") : null;
  return [f.ter != null ? `${pctU(f.ter)} a year` : null, load].filter(Boolean).join(", ") || "Expense not on file";
}

// ------------------------------------------------------------------------------------------------ 01 Mutual Fund Score

function Locked({ what }: { what: "score" | "history" }) {
  const { upgrade } = useUI();
  return (
    <div className="msr-locked">
      <div className="msr-ringbox"><Ring score={null} label={null} size={176} stroke={13} color="var(--msr-mint)" /><span className="msr-lock"><LockIcon />Gold</span></div>
      <div>
        <p className="msr-lead" style={{ marginBottom: 8 }}>{what === "score" ? "The Mutual Fund Score is part of the Gold plan." : "The weekly history of the score is part of the Gold plan."}
          <span>It is never estimated: below Gold no score, part or rank is shown here.</span></p>
        <ul>{(what === "score"
          ? ["A 0 to 100 health score in four parts: Performance, Risk, Cost and Quality", "Rank among funds of the same category and plan, and the category median", "What lifts it and what to watch, in plain words"]
          : ["The total score week by week, with the four parts", "How the label and the rank moved", "The week-by-week numbers"]).map((x) => <li key={x}>{x}</li>)}</ul>
        <button type="button" className="msr-btn primary" onClick={() => upgrade("gold", "The Mutual Fund Score is part of Gold.")}>Unlock with Gold</button>
        <span className="msr-tiny" style={{ marginLeft: 12 }}><Link to="/plans">Compare plans</Link></span>
      </div>
    </div>
  );
}

export function ScoreSec({ r }: { r: Report }) {
  const s = r.score;
  if (r.scoreLoading) return <div className="msr-skel" style={{ height: 240 }} aria-busy="true" />;
  if (!s) return <p className="msr-empty">The Mutual Fund Score could not be read right now; the fund's other figures are not affected.</p>;
  if (s.locked) return <Locked what="score" />;
  if (s.final == null) return <p className="msr-empty"><b>{s.status === "NOT RATED" ? "Not rated" : "Not scored"}:</b> {(s.reason || "this fund has no score yet").replace(/^\s*not\s+(?:scored(?:\s+yet)?|rated)\s*:\s*/i, "")}</p>;
  const med = s.categoryMedian;
  const byWord = new Map<string, string[]>();
  for (const p of s.pillars) if (p.reading) byWord.set(p.reading, [...(byWord.get(p.reading) || []), p.name.toLowerCase()]);
  const lead = ["Strong", "Fair", "Weak"].filter((w) => byWord.has(w)).map((w, i) => `${i ? w.toLowerCase() : w} on ${andList(byWord.get(w)!)}`).join(", ") + ".";
  const color = BAND_COLOR[s.label || ""] || "var(--msr-mint)";
  const plan = s.rank?.plan || s.fundPlan || r.d.plan;
  const lifts = s.reasons?.strengths || [], watches = s.reasons?.watchouts || [];
  return (<>
    <Lead t={lead} sub={<>{whole(s.final, s.label)} out of 100 is {s.label}.{med?.final != null ? ` It sits ${+whole(s.final, s.label) === +whole(med.final) ? "level with" : s.final >= med.final ? "above" : "below"} the category median of ${whole(med.final)}.` : ""}</>} />
    {s.inherited && <p className="msr-note" style={{ marginBottom: 16 }}><span>The score of the Growth option of the same fund and plan: {s.inherited.why}{s.inherited.code ? <> <Link to={`/funds/${s.inherited.code}`}>{s.inherited.name}</Link></> : null}</span></p>}
    <div className="msr-score-grid">
      <div className="msr-ringbox"><Ring score={s.final} label={s.label} size={176} stroke={13} color={color} /><span className={"msr-badge big " + labelBadge(s.label)}>{s.label}</span>
        {s.rank && <p><b>{ordinal(s.rank.rank)} of {s.rank.of}</b> {s.rank.scope === "fam" ? "funds tracking the same index" : `${s.rank.categoryLabel || "similar"} funds`}<br />{s.rank.percentile != null && <span className="msr-muted">Higher than {s.rank.percentile}% ({plan} plan)</span>}</p>}</div>
      <div className="msr-quad">
        {s.pillars.map((p) => {
          const w = p.reading || partW(p.points), m = med?.[p.key] ?? null;
          return (
            <div className="msr-q" key={p.key} tabIndex={0} {...tip(`${p.name}${p.points != null ? ", " + p.points.toFixed(1) : ""}`, `${w || "Not scored"} on this part`, m ? `Median fund reads\t${m}` : null, `Higher is better: ${PART_HIGH[p.key]}`)}>
              <div className="msr-qh"><span>{p.name}</span><b>{p.points != null ? p.points.toFixed(1) : "—"}</b></div>
              <span className="msr-track"><i className={partCls(w)} style={{ width: `${Math.max(0, Math.min(100, p.points ?? 0))}%` }} /></span>
              <div className="msr-qf"><span className={"msr-badge " + (w === "Weak" ? "weak" : w === "Fair" ? "amber" : w ? "" : "grey")}>{w || "Not scored"}</span>{m && <span>Median fund: {m}</span>}</div>
              <p>Higher is better: {PART_HIGH[p.key]}</p>
            </div>);
        })}
      </div>
    </div>
    <div className="msr-scale" aria-label={`Score scale: this fund ${whole(s.final, s.label)}${med?.final != null ? `, category median ${whole(med.final)}` : ""}`}>
      <div className="msr-bands">{SCORE_BANDS.map(([n, a, b]) => <span key={n} style={{ width: `${b - a}%`, background: BAND_COLOR[n] }} {...tip(n, `Score range\t${a} to ${b}`, n === s.label ? `This fund: ${whole(s.final!, s.label)}` : null)} />)}</div>
      {/* task #660 (31-d2): the band names sit in their own row under the bar, on the page background (not inside the coloured band) */}
      <div className="msr-bandl" aria-hidden="true">{SCORE_BANDS.map(([n, a, b]) => <span key={n} style={{ width: `${b - a}%` }}>{n}</span>)}</div>
      {med?.final != null && <span className="msr-mk med" style={{ left: `${med.final}%` }}>Median {whole(med.final)}</span>}
      <span className="msr-mk me" style={{ left: `${s.final}%`, ...(s.final > 85 ? { transform: "translateX(-100%)", textAlign: "right" } : {}) }}>This fund {whole(s.final, s.label)}</span>
    </div>
    <div className="msr-g2 msr-mt">
      <div><h3 className="msr-h3">What lifts it</h3>{lifts.length ? lifts.slice(0, 3).map((x) => <Dd key={x.id} kind="msr-pt" title={<><span className="msr-ic" aria-hidden="true">✓</span>{x.label}</>}>{x.text}</Dd>) : <p className="msr-tiny">No single measure stands out above the typical fund of this group.</p>}</div>
      <div><h3 className="msr-h3">What to watch</h3>{watches.length ? watches.slice(0, 3).map((x) => <Dd key={x.id} kind="msr-pt" title={<><span className="msr-ic w" aria-hidden="true">!</span>{x.label}</>}>{x.text}</Dd>) : <p className="msr-tiny">No single measure stands out below the typical fund of this group.</p>}</div>
    </div>
    {med && <Dd title="Each part against the category median" sum="4 parts">
      <div className="msr-tablewrap"><table><thead><tr><th>Part</th><th className="r">This fund</th><th>Reads</th><th>Category median reads</th></tr></thead>
        <tbody>{s.pillars.map((p) => <tr key={p.key}><td><b>{p.name}</b></td><td className="r"><b>{p.points != null ? p.points.toFixed(1) : "—"}</b></td><td>{p.reading || "Not scored"}</td><td>{med[p.key] || "—"}</td></tr>)}</tbody></table></div>
      <p className="msr-tiny msr-mt12">Median of {med.n} {med.categoryLabel || "similar"} funds, {med.plan} plan{med.final != null ? `; median score ${whole(med.final)}` : ""}.</p>
    </Dd>}
    <Dd title="How this score is measured" sum={s.peers?.n ? `${s.peers.n} similar funds` : undefined}>
      <p className="msr-small msr-muted">Compared with {s.peers?.n ? `${s.peers.n} ` : ""}{s.peers?.text || "similar funds"}: Direct with Direct, Regular with Regular.
        {s.filled?.of ? ` ${s.filled.of - s.filled.n} of ${s.filled.of} measures used the fund’s own figures` : ""}{s.months ? `, over ${s.months} months of NAV history` : ""}.
        {s.runDate ? ` Scored ${dateIN(s.runDate)}.` : ""} It describes the past; it is not a forecast or a recommendation.{r.d.optionClass !== "Growth" ? " This payout option shows the score of the Growth option of the same fund and plan." : ""}</p>
      <Link className="msr-link" to={s.method || MF_METHOD_URL}>What the score means and how it is built</Link>
    </Dd>
  </>);
}

// ------------------------------------------------------------------------------------------------ 02 What changed

const PART_SERIES: { key: "performance" | "risk" | "cost" | "quality"; name: string; color: string; shape: Series["shape"] }[] = [
  { key: "performance", name: "Performance", color: "var(--msr-abroad)", shape: "s" }, { key: "risk", name: "Risk", color: "var(--msr-debt)", shape: "t" },
  { key: "cost", name: "Cost", color: "var(--msr-india)", shape: "d" }, { key: "quality", name: "Quality", color: "var(--msr-other)", shape: "v" },
];
export function TrendSec({ r }: { r: Report }) {
  const [off, setOff] = useState<Set<string>>(new Set());
  if (r.scoreLoading) return <div className="msr-skel" style={{ height: 200 }} aria-busy="true" />;
  if (r.score?.locked) return <Locked what="history" />;
  if (!shown(r)) return <p className="msr-empty">This fund has no Mutual Fund Score, so there is no score history to show.</p>;
  if (r.hist.isLoading) return <div className="msr-skel" style={{ height: 300 }} aria-busy="true" />;
  const h = r.hist.data;
  const pts = (h?.points || []).filter((p) => p.final != null);
  if (!h || pts.length < 2) return <p className="msr-empty">{h?.note || `The score's history is stored once a week${pts.length === 1 ? `; one week is stored so far (${dateIN(pts[0].date)})` : ""}. The chart starts when two weeks are stored.`}</p>;
  type HP = (typeof pts)[number] & { pillarScores?: Record<string, number | null> | null };
  const P = pts as HP[];
  const hasParts = P.some((p) => p.pillarScores && Object.values(p.pillarScores).some((v) => v != null));
  const all: Series[] = [
    { key: "Score", name: "Total score", color: "var(--msr-t1)", shape: "o", total: true, vals: P.map((p) => p.final) },
    ...(hasParts ? PART_SERIES.map((x) => ({ key: x.name, name: x.name, color: x.color, shape: x.shape, vals: P.map((p) => p.pillarScores?.[x.key] ?? null) })) : []),
  ];
  const vis = all.filter((s) => !off.has(s.key));
  const first = P[0], last = P[P.length - 1], c = h.changes;
  const delta = (last.final ?? 0) - (first.final ?? 0);
  const big = c?.pillar ? `${c.pillar.name} moved most since ${dateIN(c.since, { day: "numeric", month: "short" })} (${c.pillar.direction}).` : "";
  return (<>
    <Lead t={`The score ${delta > 0 ? "rose" : delta < 0 ? "slipped" : "held at"} ${delta ? nf(Math.abs(delta), 1) + " points" : whole(last.final!, last.label)} since ${dateIN(first.date, { day: "numeric", month: "long" })}.`}
      sub={<>{first.label !== last.label ? `The label moved from ${first.label} to ${last.label}. ` : `The label stayed ${last.label}. `}{big}</>} />
    <div className="msr-figs">
      <Fig label={`Score since ${dateIN(first.date, { day: "numeric", month: "short" })}`} value={ptsS(delta, 1)} sub={`${whole(first.final!, first.label)} to ${whole(last.final!, last.label)}`} cls={"msr-" + (toneOf(delta) || "muted")} />
      <Fig label="Label today" g={MF_TIP.label} value={last.label} sub={first.label !== last.label ? `was ${first.label}` : "unchanged"} cls={labelCls(last.label)} />
      <Fig label={last.rankOf ? `Rank of ${last.rankOf}` : "Rank"} value={last.rank ? ordinal(last.rank) : null} why="Not ranked that week." sub={first.rank ? `was ${ordinal(first.rank)}` : ""} />
    </div>
    <div className="msr-legend">{all.map((s) => {
      const k = s.vals.length - 1, v = s.vals[k];
      return <button type="button" key={s.key} className="msr-lg" aria-pressed={!off.has(s.key)} onClick={() => setOff((o) => { const n = new Set(o); if (n.has(s.key)) n.delete(s.key); else n.add(s.key); return n; })}><Swatch s={s} /><span>{s.name}</span><b>{v == null ? "—" : s.total ? whole(v, last.label) : v.toFixed(1)}</b></button>;
    })}</div>
    <p className="msr-tiny">{hasParts ? "Solid line is the total score. Dotted lines are the four parts. Tap a name to hide or show its line." : "The total score, week by week. The four parts' weekly figures are not in the stored history yet, so only the total is drawn."} Only stored weeks are drawn.</p>
    <WeeklyChart weeks={P.map((p) => p.date)} series={vis} aria={`Weekly Mutual Fund Score from ${dateIN(first.date)} to ${dateIN(last.date)}: ${whole(first.final!, first.label)} to ${whole(last.final!, last.label)}`} />
    <Dd title="Week-by-week numbers" sum={`${P.length} weeks`}>
      <div className="msr-tablewrap"><table style={{ minWidth: 420 }}><thead><tr><th>Week</th><th className="r">Total</th><th>Label</th><th className="r">Rank</th>{PART_SERIES.map((x) => <th key={x.key} className="r">{x.name}</th>)}</tr></thead>
        <tbody>{[...P].reverse().map((p) => <tr key={p.date}><td>{dateIN(p.date)}</td><td className="r"><b>{whole(p.final!, p.label)}</b></td><td>{p.label}</td><td className="r">{p.rank ? `${p.rank} of ${p.rankOf}` : "—"}</td>
          {PART_SERIES.map((x) => <td key={x.key} className="r">{p.pillarScores?.[x.key] != null ? p.pillarScores[x.key]!.toFixed(1) : p.pillars?.[x.key] || "—"}</td>)}</tr>)}</tbody></table></div>
      <p className="msr-tiny msr-mt12">{h.count ?? P.length} weekly runs stored{h.firstDate ? ` since ${dateIN(h.firstDate)}` : ""}. Every figure is a stored run; none is estimated.</p>
    </Dd>
  </>);
}

// ------------------------------------------------------------------------------------------------ 03 Returns

const RANGE_NAME: Record<string, string> = { "1M": "1 month", "6M": "6 months", "1Y": "1 year", "3Y": "3 years", "5Y": "5 years", "10Y": "10 years", MAX: "since the first NAV on file" };
function NavBlock({ r }: { r: Report }) {
  const keys = (["1M", "6M", "1Y", "3Y", "5Y", "10Y", "MAX"] as const).filter((k) => r.d.series[k] && r.d.series[k]!.v.length > 1);
  const [k, setK] = useState<(typeof keys)[number]>(keys.includes("1Y") ? "1Y" : keys[keys.length - 1]);
  if (!keys.length) return <p className="msr-empty">{r.d.returnsNote || r.d.history.note || "No NAV history is loaded for this scheme yet, so no chart is drawn."}</p>;
  const p = r.d.series[keys.includes(k) ? k : keys[0]]!;
  const chg = (p.v[p.v.length - 1] / p.v[0] - 1) * 100;
  return (
    <div className="msr-panel">
      <div className="msr-navhead"><div><span className="msr-fl">NAV change, {RANGE_NAME[k]}</span><b className={"msr-" + (toneOf(chg) || "muted")}>{pctS(chg)}</b><span className="msr-fs">in total, {dateIN(p.t[0])} to {dateIN(p.t[p.t.length - 1])}</span></div>
        <Seg value={k} label="Chart range" onChange={setK} options={keys.map((x) => [x, x === "MAX" ? "All" : x] as [typeof x, string])} /></div>
      <AreaChart key={k} t={p.t} v={p.v} height={typeof window !== "undefined" && innerWidth < 720 ? 220 : 300} aria={`NAV history, ${RANGE_NAME[k]}`} />
      <p className="msr-tiny">NAV in rupees, from AMFI. Long ranges are thinned to a few hundred points, so a hover value can fall between two NAV days.</p>
    </div>
  );
}
function PeerBars({ r }: { r: Report }) {
  const [per, setPer] = useState<"1Y" | "3Y">("1Y");
  const f = figures(r);
  const plan = r.d.plan === "Direct" ? "Direct" : "Regular";
  const sim = r.sim[plan];
  const k = per === "1Y" ? "r1y" : "r3y";
  const rows = [{ n: "This fund", v: per === "1Y" ? f.ret("1y") : f.ret("3y"), me: true }, ...sim.items.slice(0, 5).map((x) => ({ n: fundShort(x.name), v: x[k], me: false }))]
    .filter((x) => x.v != null).sort((a, b) => (b.v as number) - (a.v as number)) as { n: string; v: number; me: boolean }[];
  const mx = Math.max(...rows.map((x) => Math.abs(x.v)), 0.01);
  if (sim.loading) return <div className="msr-skel" style={{ height: 160 }} />;
  if (rows.length < 2) return <p className="msr-empty">{sim.failed ? "Funds from other fund houses could not be loaded right now." : "No similar-size fund from another fund house has this figure."}</p>;
  return (<div>
    <div className="msr-subh"><span>Closest-sized {r.d.category.split(" - ").pop()?.replace(/ Fund$/, "")} funds</span><Seg value={per} label="Period" onChange={setPer} options={[["1Y", "1 year"], ["3Y", "3 years a year"]]} /></div>
    {rows.map((x) => <HBar key={x.n} name={x.n} me={x.me} value={x.v} max={mx} text={pctS(x.v)} cls={x.me ? (x.v < 0 ? "neg" : "") : "dim"} tipLines={tip(x.n, `${per === "1Y" ? "1 year" : "3 years, a year"}\t${pctS(x.v)}`, `${plan} plan, Growth option`)} />)}
    <p className="msr-tiny msr-mt12">{plan} plan, Growth option, the five funds from other fund houses closest in size to this one. A list to look at, not a ranking or a recommendation.</p>
  </div>);
}
export function ReturnsSec({ r }: { r: Report }) {
  const { d } = r;
  const f = figures(r);
  const sim = (d.plan === "Direct" ? r.sim.Direct : r.sim.Regular).items.slice(0, 5);
  const r1 = f.ret("1y"), r3 = f.ret("3y");
  const below1 = r1 == null ? 0 : sim.filter((x) => x.r1y != null && x.r1y > r1).length, with1 = sim.filter((x) => x.r1y != null).length;
  const pos3 = r3 == null ? null : 1 + sim.filter((x) => x.r3y != null && x.r3y > r3).length, with3 = sim.filter((x) => x.r3y != null).length;
  const sub = [with1 >= 3 && r1 != null ? (below1 === with1 ? `The last year trailed all ${with1} closest-sized funds.` : below1 === 0 ? `The last year led all ${with1} closest-sized funds.` : `Over the last year it is ${ordinal(below1 + 1)} of ${with1 + 1} with the closest-sized funds.`) : null,
    with3 >= 3 && pos3 != null ? `Over 3 years it is ${ordinal(pos3)} of those ${with3 + 1}.` : null].filter(Boolean).join(" ");
  const ret = (k: "1m" | "6m" | "1y" | "3y" | "5y") => d.returns[k];
  const since = (iso: string | null | undefined, long = false) => (iso ? `since ${dateIN(iso, long ? { day: "numeric", month: "short", year: "numeric" } : { day: "numeric", month: "short" })}` : "");
  return (<>
    {r1 != null || r3 != null
      ? <Lead t={`${f.idcw ? "Growth option, before payouts: " : ""}${r3 != null ? `${pctS(r3)} a year over 3 years` : "No 3-year figure yet"}${r1 != null ? `, ${pctS(r1)} over the last one.` : "."}`} sub={sub || undefined} />
      : <Lead t="Returns are not worked out for this scheme yet." sub={f.retWhy("1y")} />}
    {f.idcw
      ? <div className="msr-figs msr-four">
          <Fig label="1 day" value={d.change ? pctS(d.change.pct) : null} why="The previous NAV is not on file." sub="this option's NAV" cls={"msr-" + (toneOf(d.change?.pct) || "muted")} />
          {(["1y", "3y", "5y"] as const).map((k) => <Fig key={k} label={k === "1y" ? "1 year" : k === "3y" ? "3 years" : "5 years"} value={f.ret(k) == null ? null : pctS(f.ret(k))} why={f.retWhy(k)} sub={k === "1y" ? "Growth option" : "Growth option, a year"} cls={"msr-" + (toneOf(f.ret(k)) || "muted")} />)}
        </div>
      : <div className="msr-figs msr-six">
          <Fig label="1 day" value={d.change ? pctS(d.change.pct) : null} why={d.active ? "The previous NAV is not on file." : "Stopped publishing NAVs."} sub={since(d.change?.since)} cls={"msr-" + (toneOf(d.change?.pct) || "muted")} />
          <Fig label="1 month" value={ret("1m").value == null ? null : pctS(ret("1m").value)} why={ret("1m").why} sub={since(ret("1m").from)} cls={"msr-" + (toneOf(ret("1m").value) || "muted")} />
          <Fig label="6 months" value={ret("6m").value == null ? null : pctS(ret("6m").value)} why={ret("6m").why} sub={since(ret("6m").from)} cls={"msr-" + (toneOf(ret("6m").value) || "muted")} />
          <Fig label="1 year" value={ret("1y").value == null ? null : pctS(ret("1y").value)} why={ret("1y").why} sub={since(ret("1y").from, true)} cls={"msr-" + (toneOf(ret("1y").value) || "muted")} />
          <Fig label="3 years" value={ret("3y").value == null ? null : pctS(ret("3y").value)} why={ret("3y").why} sub={ret("3y").from ? `a year, from ${dateIN(ret("3y").from!, { month: "short", year: "numeric" })}` : "a year"} cls={"msr-" + (toneOf(ret("3y").value) || "muted")} />
          <Fig label="5 years" value={ret("5y").value == null ? null : pctS(ret("5y").value)} why={ret("5y").why} sub={ret("5y").from ? `a year, from ${dateIN(ret("5y").from!, { month: "short", year: "numeric" })}` : "a year"} cls={"msr-" + (toneOf(ret("5y").value) || "muted")} />
        </div>}
    {f.idcw
      ? <div className="msr-note msr-mt16"><span>The NAV chart and the option's own returns are not worked out for payout options, because each payout lowers the NAV.</span>{d.growthReturns?.code && <Link className="msr-btn msr-sm primary" to={`/funds/${d.growthReturns.code}`}>See the Growth option</Link>}</div>
      : <NavBlock r={r} />}
    {/* Task #530 (team, 6 Dec 2026): XIRR "shall only be visibile in mf portfolio", so the pack's SIP drop-down is not drawn on a fund page. */}
    <Dd title={`Against ${Math.min(5, (d.plan === "Direct" ? r.sim.Direct : r.sim.Regular).items.length) || "the"} similar-size funds`} sum="1 year and 3 years"><PeerBars r={r} /></Dd>
    <Dd title="How returns are calculated">
      <p className="msr-small msr-muted">1 day, 1 month, 6 months and 1 year are the total NAV change. 3 and 5 years are yearly rates (CAGR): (latest NAV ÷ NAV then) ^ (365 ÷ days between) − 1. Figures ignore tax and exit load. NAVs are AMFI's{d.retDate ? `, as of ${dateIN(d.retDate)}` : ""}.</p>
    </Dd>
  </>);
}

// ------------------------------------------------------------------------------------------------ 04 Risk

export const RiskMeter = ({ level }: { level: number }) => (
  <div className="msr-rom" role="img" aria-label={`SEBI risk-o-meter: ${ROM_LEVELS[level - 1]}, level ${level} of six`}>
    {ROM_LEVELS.map((n, i) => <span key={n} className={`r${i}${i === level - 1 ? " on" : ""}`} tabIndex={0} {...tip(n, `Level ${i + 1} of 6`, i === level - 1 ? "This fund is here" : null)}><i /><em>{n}</em></span>)}
  </div>
);
/** The Risk section's lead from the fall in similar funds' falling months, as a share of theirs (%). The figure uses the months in which SIMILAR
 *  FUNDS fell, not the market's falls, and one that rounds to 100 (as the bar shows it) is "about as much" (KC-2's check, 27 Dec 2026). */
export function fallLead(dc: number): string {
  if (Math.round(dc) === 100) return "It fell about as much as similar funds in the months they fell.";
  return dc < 100 ? "It fell less than similar funds in the months they fell." : "It fell more than similar funds in the months they fell.";
}
export function RiskSec({ r }: { r: Report }) {
  const { d, me, peers } = r;
  const f = figures(r);
  const dc = f.dc;
  const mDown = metric(r, "DOWN_CAPTURE"), mDd = metric(r, "DD_RATIO");
  const fall = mDd?.own != null ? -Math.abs(mDd.own) : me?.fall3y ?? null, fallMed = mDd?.peer != null ? -Math.abs(mDd.peer) : peers?.fall ?? null;
  const { vol1y, vol3y, maxDrawdown: m } = (f.idcw && r.g ? r.g : d).risk;
  const lead = dc != null ? fallLead(dc)
    : fall != null && fallMed != null ? (fall > fallMed ? "Its biggest month-end fall was smaller than similar funds'." : "Its biggest month-end fall was deeper than similar funds'.") : "How bumpy the ride has been, from the NAV history.";
  return (<>
    <Lead t={lead} sub={f.rom ? `It is rated ${f.rom} on the SEBI risk-o-meter.` : undefined} />
    <div className="msr-g2 stretch">
      <div className="msr-panel"><h3 className="msr-h3">Fall in similar funds' falling months</h3>
        {mDown?.own != null && mDown.peer != null
          ? <><HBar name="This fund" value={Math.abs(mDown.own)} max={Math.max(Math.abs(mDown.own), Math.abs(mDown.peer))} text={pctU(Math.abs(mDown.own))} />
              <HBar name="Similar funds" value={Math.abs(mDown.peer)} max={Math.max(Math.abs(mDown.own), Math.abs(mDown.peer))} text={pctU(Math.abs(mDown.peer))} cls="dim" />
              <p className="msr-tiny msr-mt12">Average monthly fall. It fell {nf(Math.abs(mDown.own / mDown.peer) * 100, 0)}% as much as similar funds.</p></>
          : dc != null
            ? <><HBar name="This fund" value={dc} max={Math.max(dc, 100)} text={`${nf(dc, 0)}%`} tipLines={tip("This fund", `Fall, as a share of similar funds' fall\t${nf(dc, 0)}%`)} />
                <HBar name="Similar funds" value={100} max={Math.max(dc, 100)} text="100%" cls="dim" tipLines={tip("Similar funds", "Their own average fall\t100%")} />
                <p className="msr-tiny msr-mt12">In months when similar funds fell, it fell {nf(dc, 0)}% as much as they did on average (last 3 years, month-end NAVs).</p></>
            : <p className="msr-empty">Not worked out: it needs 3 years of month-end NAVs and similar funds to compare with.</p>}
      </div>
      <div className="msr-panel"><h3 className="msr-h3">Biggest month-end fall{mDd ? ", score period" : ", last 3 years"}</h3>
        {fall != null && fallMed != null
          ? <><HBar name="This fund" value={Math.abs(fall)} max={Math.max(Math.abs(fall), Math.abs(fallMed))} text={pctU(Math.abs(fall), mDd ? 1 : 2)} />
              <HBar name="Similar median" value={Math.abs(fallMed)} max={Math.max(Math.abs(fall), Math.abs(fallMed))} text={pctU(Math.abs(fallMed), mDd ? 1 : 2)} cls="dim" />
              <p className="msr-tiny msr-mt12">A smaller number means a calmer ride. Median of {mDd ? r.score?.peers?.n ?? "the" : peers?.nFall ?? "the"} similar {d.plan === "Direct" || d.plan === "Regular" ? d.plan + " " : ""}funds.</p></>
          : <p className="msr-empty">{fall == null ? "Not worked out: it needs 3 years of month-end NAVs." : "The similar-fund median is not worked out for this category."}</p>}
      </div>
    </div>
    {f.idcw && !r.g
      ? <div className="msr-note msr-mt16"><span>Volatility and the largest fall are shown on the Growth option only.</span>{d.growthReturns?.code && <Link className="msr-btn msr-sm" to={`/funds/${d.growthReturns.code}`}>See the Growth option</Link>}</div>
      : <div className="msr-figs msr-three msr-mt16">
          <Fig label={`Volatility, 1 year${f.idcw ? " (Growth option)" : ""}`} value={vol1y.value == null ? null : pctU(vol1y.value)} why={vol1y.why} sub="how much the NAV moves from day to day, as a yearly figure" />
          <Fig label="Volatility, 3 years" value={vol3y.value == null ? null : pctU(vol3y.value)} why={vol3y.why} sub="the steadier measure" />
          <Fig label={`Largest fall since ${m.since ? dateIN(m.since, { year: "numeric" }) : "the first NAV"}`} value={m.value == null ? null : pctU(m.value)} why={m.why} cls="msr-down"
            sub={m.peak && m.trough ? `${dateIN(m.peak, { day: "numeric", month: "short" })} to ${dateIN(m.trough)}, daily NAV` : "daily NAV"} />
        </div>}
    <h3 className="msr-h3 msr-mt">SEBI risk-o-meter</h3>
    {f.level ? <RiskMeter level={f.level} /> : <p className="msr-empty">{f.romWhy || "AMFI's file gives no risk-o-meter level for this scheme."}</p>}
    {f.level && <p className="msr-tiny msr-mt12">AMFI fund performance{fact(r.facts, "riskometer").asOf ? `, as of ${dateIN(fact(r.facts, "riskometer").asOf!)}` : ""}.</p>}
    <div className="msr-note msr-mt16"><span>“Risk” in the Mutual Fund Score only compares this fund with similar funds. A strong Risk part does not mean low risk.</span></div>
    <Dd title="What these words mean">
      <p className="msr-small msr-muted"><b>Volatility.</b> How much the NAV moves from day to day, shown as a yearly figure. <b>Largest fall.</b> The deepest fall from a NAV high to a later low, using daily NAVs; it shows how deep the worst stretch was, not what comes next. <b>Month-end fall</b> uses only month-end values, so it is usually smaller than the daily figure. <b>Falling months</b> are the months in which similar funds' median NAV fell.</p>
    </Dd>
  </>);
}

// ------------------------------------------------------------------------------------------------ 05 Cost and exit load

export function CostSec({ r }: { r: Report }) {
  const { d } = r;
  const f = figures(r);
  const dir = f.terOf("Direct"), reg = f.terOf("Regular");
  const mDir = d.plan === "Direct" ? r.peers?.ter : r.peersOther?.ter, mReg = d.plan === "Regular" ? r.peers?.ter : r.peersOther?.ter;
  const med = d.plan === "Direct" ? mDir : mReg;
  const terDate = r.me?.terDate || fact(r.facts, "terRegular").asOf;
  const exitF = fact(r.facts, "exitLoad");
  const exitText = typeof exitF.v === "string" ? exitF.v : null;
  const ex = parseExitLoad(exitText);
  const minF = fact(r.facts, "minInvestment");
  const min = minF.v != null && /^\d+(\.\d+)?$/.test(String(minF.v)) ? `₹${nf(Number(minF.v), 0)}` : minF.v != null ? String(minF.v) : null;
  const gap = reg != null && dir != null ? reg - dir : null;
  const mx = Math.max(dir ?? 0, reg ?? 0, med ?? 0, 0.01);
  const STEP_COL = ["var(--msr-neg)", "var(--msr-warn)", "var(--msr-weak)", "var(--msr-pos)"];
  return (<>
    {f.ter != null
      ? <Lead t={`${pctU(f.ter)} a year${med != null ? `, ${f.ter <= med ? "below" : "above"} the ${pctU(med)} median of similar ${d.plan === "Direct" || d.plan === "Regular" ? d.plan + " plans" : "funds"}` : ""}.`}
          sub={d.plan === "Regular" && dir != null ? `The Direct plan of the same fund costs ${pctU(dir)}.` : d.plan === "Direct" && reg != null ? `The Regular plan of the same fund costs ${pctU(reg)}.` : undefined} />
      : <Lead t="The expense ratio is not on file for this scheme." sub={fact(r.facts, d.plan === "Direct" ? "terDirect" : "terRegular").why || undefined} />}
    <div className="msr-g2 stretch">
      <div className="msr-panel"><h3 className="msr-h3">Yearly expense ratio</h3>
        {dir != null && <HBar name={`Direct plan${d.plan === "Direct" ? " (this)" : ""}`} value={dir} max={mx} text={pctU(dir)} cls="good" />}
        {reg != null && <HBar name={`Regular plan${d.plan === "Regular" ? " (this)" : ""}`} value={reg} max={mx} text={pctU(reg)} />}
        {med != null && <HBar name={`Similar median, ${d.plan}`} value={med} max={mx} text={pctU(med)} cls="dim" tipLines={tip(`Similar median, ${d.plan}`, `Expense a year\t${pctU(med)}`, r.peers?.nTer ? `Funds\t${r.peers.nTer}` : null)} />}
        {dir == null && reg == null && <p className="msr-empty">AMFI's TER file has no expense ratio for this fund's plans.</p>}
        <p className="msr-tiny msr-mt12">AMFI, TER of mutual fund schemes{terDate ? `, as of ${dateIN(terDate)}` : ""}.</p>
      </div>
      {gap != null && gap > 0
        ? <div className="msr-panel msr-gap-rs"><span className="msr-fl">On ₹1,00,000, Regular costs about</span><b>₹{nf(gap * 1000, 0)}</b><span className="msr-fs">a year more than Direct ({pctU(gap)} of the amount). Same holdings; the Regular plan includes the distributor's commission.</span></div>
        : <div className="msr-panel msr-gap-rs"><span className="msr-fl">Regular against Direct</span><span className="msr-fs">{gap == null ? "Both plans' expense ratios are needed to show the yearly rupee gap; one is not on file." : "The two plans cost the same."}</span></div>}
    </div>
    <h3 className="msr-h3 msr-mt">Exit load when you redeem<Info g={MF_TIP.exitLoad} /></h3>{/* task #660 part S (31-i3) */}
    {ex ? (<>
      <div className="msr-timeline" role="img" style={{ gridTemplateColumns: `repeat(${ex.steps.length}, minmax(0, 1fr))` }} aria-label={"Exit load: " + ex.steps.map((s) => `${s.pct ? nf(s.pct, s.pct % 1 ? 2 : 0) + " percent" : "nil"} ${stepText(s)}`).join(", ")}>
        {ex.steps.map((s, i) => <div key={i} tabIndex={0} style={{ borderColor: s.pct === 0 ? "var(--msr-pos)" : STEP_COL[Math.min(i, 2)] }} {...tip(stepText(s).replace(/^./, (c) => c.toUpperCase()), `Exit load\t${s.pct ? nf(s.pct, s.pct % 1 ? 2 : 0) + "%" : "Nil"}`, s.to != null ? `Redeemed ${s.from ? `after day ${s.from} and ` : ""}by day ${s.to}` : `Redeemed after day ${s.from}`)}>
          <b>{s.pct ? `${nf(s.pct, s.pct % 1 ? 2 : 0)}%` : "Nil"}</b><span>{stepText(s)}</span></div>)}
        <i style={{ left: 0 }}>Invested</i>{ex.steps.slice(1).map((s, i) => <i key={i} style={{ left: `${((i + 1) / ex.steps.length) * 100}%` }}>{s.from} days</i>)}
      </div>
    </>) : <p className="msr-empty">{exitText ? "The exit load is in AMFI's wording below; its steps could not be read into a timeline, so none is drawn." : exitF.why || "AMFI's scheme details give no exit load for this scheme."}</p>}
    <div className="msr-figs msr-two msr-mt16">
      <Fig label="Free to take out" value={ex?.freePct != null ? `${nf(ex.freePct, 0)}%` : ex ? "None" : null} why={exitText ? "Not stated in the exit-load wording." : exitF.why} sub={ex?.freePct != null ? "of your units, at any time, without exit load" : "no free share is stated"} />
      <Fig label="Minimum investment" value={min} why={minF.why} sub={minF.note ? "AMFI's figure; the fund house's documents give the current one" : minF.asOf ? `AMFI, as of ${dateIN(minF.asOf)}` : ""} />
    </div>
    {exitText && <Dd title="Full exit-load wording from AMFI" sum={exitF.asOf ? `as of ${dateIN(exitF.asOf)}` : undefined}><p className="msr-small msr-muted">{exitText}</p><p className="msr-tiny msr-mt12">{exitF.source}{exitF.asOf ? `, as of ${dateIN(exitF.asOf)}` : ""}.</p></Dd>}
  </>);
}
