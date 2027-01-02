// Score and the four parts of two to four funds side by side (Fund Compare): score rings, a radar overlay, the measure table with ahead / level / behind
// per part (level means within LEVEL_TOLERANCE points), and the score lines over time. Gold; below that the rows show a lock and no value is requested.
import { Link } from "react-router";
import { useUI } from "../lib/ui";
import { Icon } from "../lib/icons";
import { OwnModelMark } from "../components/OwnModelMark";
import { MF_METHOD_URL, MF_SCORE_COMPLIANCE, MF_SCORE_NAME, bandOf, scoreText, wordBand, wordPos, useScores, type ScoreItem } from "../lib/mfScore";
import { LEVEL_TOLERANCE, PILLARS, compareTo, compareWords, useManyHistory } from "../lib/mfScoreUp";
import { Radar } from "./Radar";
import { ScoreRing } from "./ScoreCard";
import { dateIN } from "../lib/format";
import "../styles/mfup.css";
import { FundChart, SERIES_STYLE, type LineStyle } from "./FundChart";
import type { LineSeries } from "../lib/mf";
import { capFirst } from "../lib/dots";
import { touchWords } from "../lib/touchWords";

const COLORS = ["var(--gold)", "var(--k1)", "var(--k2)", "var(--k3)"];
const WORD = { ahead: "ahead", level: "level", behind: "behind", na: "" } as const;
const wordCell = (locked: boolean, w: string | null | undefined, why?: string | null) =>
  locked ? <span className="mf-na" title="Part of the Gold plan"><Icon name="lock" /><span className="sr-only">Locked: Gold plan</span></span>
    : !w || w === "Not scored" ? <span className="mf-na" title={why || "No score"}>—</span> : <b className={"mfs-pv b-" + wordBand(w)}>{w}</b>;
const cellOf = (locked: boolean, v: number | null | undefined, why?: string | null) =>
  locked ? <span className="mf-na" title="Part of the Gold plan"><Icon name="lock" /><span className="sr-only">Locked: Gold plan</span></span>
    : v == null ? <span className="mf-na" title={why || "No score"}>—</span> : <b className={"mfs-pv b-" + bandOf(v)}>{scoreText(v)}</b>;

/** Task #514 ("we dont know what graph is it, where are the grid lines, when we hover over line it shall show some data"): the score history is drawn by
 *  the NAV chart (FundChart), so it has a title, dashed grid lines with the score on the left and dates below, and a hover / arrow-key read-out of each
 *  scheme's score and label for that week. `styles` keeps each scheme's colour and dash the same as elsewhere on the page. */
export function Lines({ codes, names, styles, heading = "h3" }: { codes: number[]; names: string[]; styles?: LineStyle[]; heading?: "h3" | "h4" }) {
  const h = useManyHistory(codes);
  const raw = codes.map((c) => (h.data?.series?.[`mf:${c}`] || []).filter((p) => p.final != null));
  const all = raw.flat();
  if (!h.data || all.length < 2 || raw.every((s) => s.length < 2)) return <p className="mfu-empty" role="status">Score history: not enough history yet. The score is stored weekly{all.length ? ` from ${dateIN(all.map((p) => p.date).sort()[0])}` : ""}.</p>;
  const shown = codes.map((_, i) => i).filter((i) => raw[i].length > 0), none = codes.map((_, i) => i).filter((i) => !raw[i].length);
  const style = (i: number) => styles?.[i] ?? SERIES_STYLE[i % SERIES_STYLE.length];
  const series: LineSeries[] = shown.map((i) => ({ key: String(codes[i]), label: names[i], t: raw[i].map((p) => p.date), v: raw[i].map((p) => p.final!) }));
  const weeks = new Set(all.map((p) => p.date)).size, dates = all.map((p) => p.date).sort();
  const vs = all.map((p) => p.final!), domain: [number, number] = [Math.max(0, Math.floor((Math.min(...vs) - 5) / 10) * 10), Math.min(100, Math.ceil((Math.max(...vs) + 5) / 10) * 10)];   // whole steps of 10, so a small move looks small
  const H = heading;
  return (
    <figure className="mfu-lines">
      <H className="mfu-lt">Score over time</H>
      <p className="mfu-ld">Each scheme&apos;s Mutual Fund Score, 0 to 100, as stored every week. {touchWords("Point at the chart, or focus it and use the arrow keys, to read a week's score and its label.")}</p>
      <FundChart series={series} label="Score over time" zoomLabel="Fund score over time, compared" format={(v) => String(Math.round(v))} domain={domain} styles={shown.map(style)}
        tip={(si, k, v) => { const l = raw[shown[si]][k]?.label; return `${scoreText(v)} / 100${l ? ` · ${capFirst(l)}` : ""}`; }}
        idle={`${weeks} weekly ${weeks === 1 ? "reading" : "readings"} from ${dateIN(dates[0])} to ${dateIN(dates[dates.length - 1])}. ${touchWords("Point at the chart, or focus it and use the arrow keys, to read each scheme's score.")}`} />
      <figcaption className="mfu-leg">{shown.map((i) => <span key={codes[i]}><i className="mfu-sw" style={{ borderTopColor: style(i).color, borderTopStyle: style(i).dash ? "dashed" : "solid" }} aria-hidden="true" />{names[i]}</span>)}</figcaption>
      {none.length > 0 && <p className="mfu-ld">No score history yet: {none.map((i) => names[i]).join(", ")}.</p>}
    </figure>
  );
}

export function ScoreCompare({ codes, names = [] }: { codes: number[]; names?: string[] }) {
  const { has } = useUI();
  const q = useScores(codes);
  const locked = !has("gold") || !!q.data?.locked;
  const by = new Map((q.data?.items || []).map((i) => [i.code, i]));
  const nm = codes.map((c, i) => names[i] || String(c));
  const its = codes.map((c) => by.get(c));
  const ref = its[0];
  const passive = !locked && its.some((i) => i?.group === "OT-PASSIVE");
  return (
    <section className="card mf-card mfs-cmpcard mfu" aria-label={`${MF_SCORE_NAME}, side by side`}>
      <div className="card-h"><h3><span className="ci"><Icon name="quality" /></span>{MF_SCORE_NAME}<OwnModelMark /></h3><Link className="mf-linkbtn" to={MF_METHOD_URL}>What the score means</Link></div>
      {!locked && its.some((i) => i?.final != null) && (
        <div className="mfu-cmptop">
          <div className="mfu-rings">{codes.map((c, i) => <div key={c}><ScoreRing score={its[i]?.final ?? null} label={its[i]?.label ?? null} size={92} /><small style={{ color: COLORS[i] }}>{nm[i]}</small></div>)}</div>
          <Radar label="The four parts of each fund" series={codes.map((_, i) => ({ name: nm[i], values: PILLARS.map(([k]) => wordPos(its[i]?.pillars?.[k])), color: COLORS[i], dashed: i > 0 && false }))} />
        </div>)}
      <div className="tw"><table className="mf-cmp"><caption className="sr-only">Score and its four parts</caption>
        <thead><tr><th scope="col"><span className="sr-only">Measure</span></th>{codes.map((c, i) => <th scope="col" key={c}><Link to={`/funds/${c}`}>{nm[i]}</Link></th>)}</tr></thead>
        <tbody>
          <tr><th scope="row">Score (0 to 100)</th>{codes.map((c, i) => { const it = its[i]; return <td key={c}>{cellOf(locked, it?.final, it?.reason)}{!locked && it?.label && <small className="muted"> {it.label}{it.status === "PROVISIONAL" ? ", provisional" : ""}</small>}{!locked && i > 0 && compareTo(it?.final, ref?.final) !== "na" && <em className={"mfu-ahead " + compareTo(it?.final, ref?.final)}>{WORD[compareTo(it?.final, ref?.final)]}</em>}</td>; })}</tr>
          {PILLARS.map(([k, label]) => <tr key={k}><th scope="row">{label}</th>{codes.map((c, i) => { const it: ScoreItem | undefined = its[i], a = compareWords(it?.pillars?.[k], ref?.pillars?.[k]); return <td key={c}>{wordCell(locked, it?.pillars?.[k], it?.reason)}{!locked && i > 0 && a !== "na" && <em className={"mfu-ahead " + a}>{WORD[a]}</em>}</td>; })}</tr>)}
          <tr><th scope="row">Rank in its category</th>{codes.map((c, i) => { const it = its[i]; return <td key={c}>{locked ? <Icon name="lock" /> : it?.rank ? `${it.rank} of ${it.rankOf}` : "—"}</td>; })}</tr>
        </tbody></table></div>
      {!locked && <p className="faint mf-fine">Ahead, level or behind compares each fund with the first one, part by part. The four parts are shown as words: a higher word is ahead and the same word is level. The total score is level within {LEVEL_TOLERANCE} points. These are readings, not a verdict.</p>}
      {!locked && <Lines codes={codes} names={nm} heading="h4" styles={COLORS.map((color) => ({ color, dash: "" }))} />}
      {passive && <p className="mf-fine"><Link to="/etfs/compare-index-funds">ETF vs index fund</Link>: see an ETF and an index fund on the same index side by side.</p>}
      <p className="faint mf-fine">{MF_SCORE_COMPLIANCE} Compare funds of the same category and plan: a score is measured against funds of the same kind.</p>
    </section>
  );
}
