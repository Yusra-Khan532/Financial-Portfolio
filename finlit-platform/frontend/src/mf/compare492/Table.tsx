// Task #492 (section 7): the detailed comparison table, in five groups. Every row of the earlier table stays with the same figure and the same rule
// (Fund house, Category, Plan and option, Latest NAV, NAV history, 1 day, 1 year, 5 year per year, Volatility 1 and 3 years, Largest fall); the score rows
// (Score, its four parts, Rank, with ahead / level / behind against the first scheme) come from the same /api/mf/scores answer as before, and the cost rows
// from each scheme's /api/mf/{code}/facts (the fund page's own facts). A blank is a dash with a footnote letter that says why.
import type { ReactNode } from "react";
import { Link } from "react-router";
import { useQueries } from "@tanstack/react-query";
import { dateIN } from "../../lib/format";
import { GROWTH_RETURNS_LABEL, RETURN_LABELS, categoryShort, factValueText, growthFigure, mfGet, navText, type CompareFund, type FactVal, type FundFacts } from "../../lib/mf";
import { bandOf, scoreText, wordBand, type ScoreItem } from "../../lib/mfScore";
import { LEVEL_TOLERANCE, PILLARS, compareTo, compareWords } from "../../lib/mfScoreUp";
import { scoreWhy } from "../../lib/fundCompare492";
import { Icon } from "../../lib/icons";
import { Fig, PlanChip } from "../Bits";
import { ChartZoom } from "../../components/ChartZoom";
import { Swatch } from "./CompareChart";
import { TIPS, Tip, type TipText } from "./tips";

const shortAmc = (a: string) => a.replace(/\s*mutual fund\s*$/i, "");
const WORD = { ahead: "ahead", level: "level", behind: "behind", na: "" } as const;

/** Task #281: an IDCW option compared shows its same-plan Growth option's return, marked as that option's (before payouts), never as its own. Founder, 3 Dec
 *  2026 (task #492): every number in one upright font, so the mark is the Mutual funds list's small "G" (mf/FundTable.tsx), explained once in the notes below. */
function GrowthFig({ f, k }: { f: CompareFund; k: "r1y" | "r5y" }) {
  const g = f.growthReturns;
  if (!g || g[k] == null) return null;
  return <span className="mf-grf" title={`${GROWTH_RETURNS_LABEL}: ${g.name} (${f.plan}, Growth). This option's own NAV change is not shown because payouts would make it wrong.`}>
    <span className="mf-gfig"><Fig v={g[k]} d={2} /><sup className="mf-gmark" aria-hidden="true">G</sup></span><span className="sr-only"> {GROWTH_RETURNS_LABEL}</span></span>;
}

type Row = { label: ReactNode; tip?: TipText; key?: boolean; cell: (f: CompareFund, i: number) => ReactNode };
type Group = { title: string; rows: Row[] };

/** The plan's own expense ratio from the facts: Direct for a Direct plan, Regular for a Regular plan, and for an ETF (no Direct or Regular plan) the one AMFI lists. */
function terOf(f: CompareFund, facts: FundFacts | undefined): FactVal | null {
  if (!facts) return null;
  const d = facts.facts.terDirect, r = facts.facts.terRegular;
  if (f.plan === "Direct") return d ?? null;
  if (f.plan === "Regular") return r ?? null;
  return (r && factValueText(r) ? r : d && factValueText(d) ? d : r ?? d) ?? null;
}

export function DetailTable({ funds, names, scores, locked }: { funds: CompareFund[]; names: string[]; scores: ScoreItem[]; locked: boolean }) {
  const facts = useQueries({ queries: funds.map((f) => ({ queryKey: ["mf", "facts", f.code], queryFn: () => mfGet<FundFacts>(`/api/mf/${f.code}/facts`), staleTime: 3_600_000, retry: 1 })) });
  const by = new Map(scores.map((s) => [s.code, s]));
  const its = funds.map((f) => by.get(f.code));
  const ref = its[0];
  const notes: string[] = [];
  const usedG = funds.some((f) => (["1y", "5y"] as const).some((p) => f.returns[p].value == null && growthFigure(f, p === "1y" ? "r1y" : "r5y") != null));
  const mark = (why: string | null | undefined, who: string) => { if (!why) return null; const text = `${who}: ${why}`; let i = notes.indexOf(text); if (i < 0) { notes.push(text); i = notes.length - 1; } return String.fromCharCode(97 + (i % 26)); };
  const na = (why: string | null | undefined, who: string) => { const m = mark(why, who); return <span className="mf-na" aria-label={`No figure. ${why || ""}`}>—{m && <sup>{m}</sup>}</span>; };
  const val = (v: number | null, why: string | null, who: string, o: { d?: number; plain?: boolean; plus?: boolean } = {}) =>
    v != null ? <Fig v={v} d={o.d ?? 2} plain={o.plain} plus={o.plus} /> : na(why, who);
  const lock = <span className="mf-na" title="Part of the Gold plan"><Icon name="lock" /><span className="sr-only">Locked: Gold plan</span></span>;
  const fact = (i: number, v: FactVal | null | undefined, what: string) => {
    const q = facts[i];
    if (q.isLoading) return <span className="faint">…</span>;
    if (!v) return na(q.isError ? "The fund facts could not be loaded right now." : "Not published in the sources loaded for this scheme.", `${names[i]}, ${what}`);
    const text = factValueText(v);
    if (!text) return na("unavailable" in v ? v.unavailable : "The source gives no value.", `${names[i]}, ${what}`);
    return <span title={"unavailable" in v ? undefined : [v.asOf ? `As of ${dateIN(v.asOf)}` : "", v.source || ""].filter(Boolean).join(" · ")}>{text.replace(/ a year$/, "")}</span>;
  };

  const groups: Group[] = [
    { title: "Fund details", rows: [
      { label: "Fund house", cell: (f) => shortAmc(f.amc) },
      { label: "Category", cell: (f) => categoryShort(f.category) },
      { label: "Plan and option", tip: TIPS.plan, cell: (f) => <PlanChip plan={f.plan} option={f.option} category={f.category} /> },
      { label: "Latest NAV", tip: TIPS.nav, cell: (f) => <>{navText(f.nav)}<small className="muted"> {f.navDate ? dateIN(f.navDate, { day: "numeric", month: "short" }) : ""}</small></> },
      { label: "NAV history", tip: TIPS.history, cell: (f) => (f.history.source === "amfi" ? "AMFI" : f.history.source === "mirror" ? "Mirror of AMFI data" : "Not loaded") },
    ] },
    { title: "Historical returns", rows: [
      { label: RETURN_LABELS.d1, tip: TIPS.d1, cell: (f, i) => val(f.change?.pct ?? null, f.active ? "The previous NAV is not on file yet." : "Stopped publishing NAVs.", names[i] + ", 1 day") },
      { label: RETURN_LABELS.y1, tip: TIPS.y1, key: true, cell: (f, i) => f.returns["1y"].value == null && growthFigure(f, "r1y") != null ? <GrowthFig f={f} k="r1y" /> : val(f.returns["1y"].value, f.returns["1y"].why, names[i] + ", 1 year") },
      { label: RETURN_LABELS.y5, tip: TIPS.y5, key: true, cell: (f, i) => f.returns["5y"].value == null && growthFigure(f, "r5y") != null ? <GrowthFig f={f} k="r5y" /> : val(f.returns["5y"].value, f.returns["5y"].why, names[i] + ", 5 year") },
    ] },
    { title: "Risk and volatility", rows: [
      { label: "Volatility 1 year", tip: TIPS.vol1y, cell: (f, i) => val(f.risk.vol1y.value, f.risk.vol1y.why, names[i] + ", volatility 1 year", { plain: true, plus: false }) },
      { label: "Volatility 3 years", tip: TIPS.vol3y, key: true, cell: (f, i) => val(f.risk.vol3y.value, f.risk.vol3y.why, names[i] + ", volatility 3 years", { plain: true, plus: false }) },
      { label: "Largest fall", tip: TIPS.fall, key: true, cell: (f, i) => val(f.risk.maxDrawdown.value, f.risk.maxDrawdown.why, names[i] + ", largest fall", { plus: false }) },
    ] },
    { title: "Fund quality", rows: [
      { label: "Score (0 to 100)", tip: TIPS.score, key: true, cell: (_f, i) => { const it = its[i]; if (locked) return lock;
        const a = compareTo(it?.final, ref?.final);
        return it?.final != null ? <><b className={"mfs-pv b-" + bandOf(it.final)}>{scoreText(it.final)}</b>{it.label && <small className="muted"> {it.label}{it.status === "PROVISIONAL" ? ", provisional" : ""}</small>}{i > 0 && a !== "na" && <span className={"mfu-ahead " + a}>{WORD[a]}</span>}</>
          : <span className="fcx-noscore" title={scoreWhy(it)}>No score{(() => { const m = mark(scoreWhy(it), names[i] + ", score"); return m ? <sup>{m}</sup> : null; })()}</span>; } },
      ...PILLARS.map(([k, label]): Row => ({ label: <span className="fcx-sub">{label}</span>, cell: (_f, i) => { const it = its[i]; if (locked) return lock;
        const w = it?.pillars?.[k], pts = it?.pillarScores?.[k], a = compareWords(w, ref?.pillars?.[k]);
        if (!w || w === "Not scored") return <span className="mf-na" title={scoreWhy(it)}>—</span>;
        return <><b className={"mfs-pv b-" + wordBand(w)}>{pts != null ? `${scoreText(pts)} · ` : ""}{w}</b>{i > 0 && a !== "na" && <span className={"mfu-ahead " + a}>{WORD[a]}</span>}</>; } })),
      { label: "Rank in its category", tip: TIPS.rank, cell: (_f, i) => { const it = its[i]; return locked ? lock : it?.rank ? `${it.rank} of ${it.rankOf}` : <span className="mf-na" title={scoreWhy(it)}>—</span>; } },
    ] },
    { title: "Costs and fund size", rows: [
      { label: "Expense ratio, a year (this plan)", tip: TIPS.ter, cell: (f, i) => fact(i, terOf(f, facts[i].data), "expense ratio") },
      { label: "Fund size (AUM)", tip: TIPS.aum, cell: (_f, i) => fact(i, facts[i].data?.facts.aum, "fund size") },
    ] },
  ];
  return (
    <section className="fcx-sec" aria-labelledby="fcx-table-h" id="fcx-table">
      <div className="fcx-sh"><h2 id="fcx-table-h">Detailed comparison</h2><span className="fcx-hint" aria-hidden="true">Scroll sideways to see every scheme</span></div>
      {/* the notes sit inside the enlarge wrapper: the enlarged table keeps the meaning of its footnote letters, and the section stays heading + table, so
          the arrow lines up with the heading at every width */}
      <ChartZoom label="Detailed comparison" kind="table"><div className="fcx fcx-zin">{/* .fcx again: the enlarged view is moved out of the page, and keeps this page's look */}
      <div className="fcx-tw" data-chart="fcx-table" tabIndex={0} role="region" aria-label="Detailed comparison table, scrolls sideways">
        <table className="fcx-table">
          <caption className="sr-only">Side-by-side comparison of the chosen schemes, in five groups</caption>
          <thead><tr><th scope="col" className="fcx-mh">Metric</th>{funds.map((f, i) => (
            <th scope="col" key={f.code}><Swatch i={i} w={18} /><Link to={`/funds/${f.code}`}>{f.name}</Link></th>))}</tr></thead>
          {groups.map((g) => (
            <tbody key={g.title} className="fcx-grp">
              <tr className="fcx-gh"><th scope="colgroup" colSpan={funds.length + 1}><span>{g.title}</span></th></tr>
              {g.rows.map((r, k) => (
                <tr key={k} className={r.key ? "fcx-key" : undefined}><th scope="row"><span className="fcx-rl">{r.label}{r.tip && <Tip t={r.tip} />}</span></th>{funds.map((f, i) => <td key={f.code}>{r.cell(f, i)}</td>)}</tr>))}
            </tbody>))}
        </table>
      </div>
      {!locked && <p className="fcx-fine">Ahead, level or behind compares each scheme with the first one, part by part. The four parts are words: a higher word is ahead and the same word is level. The total score is level within {LEVEL_TOLERANCE} points. These are readings, not a verdict.</p>}
      <p className="fcx-fine">1 year is the total change in NAV over the year; 5 year is a yearly rate (CAGR), not the five-year total. Only Growth options have returns, because payouts change the NAV of IDCW options. Different plans of one fund differ only by cost. Marked rows are the ones the overview reads.</p>
      {usedG && <p className="fcx-fine fcx-gnote"><b className="mf-gmark" aria-hidden="true">G</b> after a return: an IDCW option's figure is its same-plan Growth option's return (before payouts), because payouts change an IDCW option's own NAV.</p>}
      {notes.length > 0 && <ol className="mf-notes faint fcx-notes" aria-label="Why some figures are blank">{notes.map((n, i) => <li key={i} value={i + 1}><sup>{String.fromCharCode(97 + (i % 26))}</sup> {n}</li>)}</ol>}
      </div></ChartZoom>
    </section>
  );
}
