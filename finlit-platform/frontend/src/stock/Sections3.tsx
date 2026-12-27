import { HScroll } from "../components/HScroll";
import { usePlanModel } from "../lib/planScore";
import { useMemo, useState } from "react";
import { Icon } from "../lib/icons";
import { Gate, LockTier } from "../components/Gate";
import { InfoTerm } from "../components/Info";
import { ChartHelp } from "../components/ChartHelp";
import { SimpleDot } from "../components/DotNote";
import { Spark } from "../charts/Small";
import { LineChart } from "../charts/LineChart";
import { MINUS, fmtUnit, houseDate, nf, num } from "../lib/format";
import { Fragment } from "react";
import { NotMeaningful, ReadingCell, ReadingFilter, ReadingMobileRow, useRatioReadings } from "./RatioReading";
import type { Peers, Ratios, Segments, Summary } from "../lib/api";
import { OneOffMark, notRated, oneOffOf, peNotCompared, peNotComparedWithPast } from "./oneOffMark";
import { metric } from "./derive";
import { useClassification } from "../lib/taxonomy";
import { useUI } from "../lib/ui";
import { SectionHead } from "./Sections";
import { TabGroup } from "../components/TabGroup";
import { ProfitabilityRatios } from "./ProfitabilityRatios";
import { DuPont } from "./DuPont";
import { EarningsCash, useEarningsFindings } from "./EarningsCash";
import { SegmentCard } from "./Sections2";
import { PeerRanking } from "./Leadership";
import { LeaderWhatIf } from "./pack/WhereStands";
import { peerValueCard } from "../lib/standsPack";
import { useLeadership } from "../lib/leadership";
import { ChartZoom } from "../components/ChartZoom";
import { PeerBoxes } from "./pack/PeerBoxes";
import { PeriodCut } from "./PeriodCut";   // task #660 (13-ph3)
import { yearEnds } from "../lib/yearEnd";   // #899: "year to Sep 2026" beside a non-March year

const v = (n: string) => `var(${n})`;

/* ================= Ratios ================= */
const GROUP_ICON: Record<string, string> = { valuation: "tag", returns: "quality", margins: "profit", growth: "growth", leverage: "balance", liquidity: "balance", efficiency: "activity", shareholder: "coins", quality: "quality" };
const GOLD_GROUPS = new Set(["leverage", "liquidity", "efficiency", "quality", "shareholder"]);
const DUPES: Record<string, string> = { sales_cagr: "revenue_cagr_5y", profit_cagr: "profit_cagr_5y", npm: "net_margin", opm: "operating_margin" };

/** Rule-of-thumb zones for the headline ratios. They are a starting point, not a verdict: compare within the same industry.
 *  Task #502 (dev-44 R6): "LOW" was red for ROE and ROCE (a weak return) and green for Debt/equity (little debt), so one word meant opposite things.
 *  Where a level has a clear outcome (a return, a debt load) the pill says the outcome, Weak, Comfortable or Strong, and the level moves to the line
 *  under the value ("Level: low, under 10%"). The valuation and yield meters keep their level words: a price level has no outcome of its own. */
export const METERS: { key: string; max: number; cuts: [number, number]; words: [string, string, string]; outcome?: [string, string, string]; good: "low" | "high" | "none"; say: (x: number) => string }[] = [
  { key: "pe", max: 60, cuts: [15, 30], words: ["Low", "Moderate", "High"], good: "low", say: (x) => `You pay ₹${nf(x, 1)} for every ₹1 the company earns in a year.` },
  { key: "pb", max: 8, cuts: [1.5, 4], words: ["Low", "Moderate", "High"], good: "low", say: (x) => `The price is ${nf(x, 1)} times what the company's books say it owns.` },
  { key: "roe", max: 30, cuts: [10, 15], words: ["Low", "Moderate", "High"], outcome: ["Weak", "Comfortable", "Strong"], good: "high", say: (x) => `It earns ₹${nf(x, 1)} a year for every ₹100 of shareholders' money.` },
  { key: "roce", max: 30, cuts: [10, 15], words: ["Low", "Moderate", "High"], outcome: ["Weak", "Comfortable", "Strong"], good: "high", say: (x) => `It earns ₹${nf(x, 1)} a year for every ₹100 of all capital used.` },
  { key: "debt_to_equity", max: 3, cuts: [0.5, 1.5], words: ["Low", "Moderate", "High"], outcome: ["Strong", "Comfortable", "Weak"], good: "low", say: (x) => `It owes ₹${nf(x, 2)} for every ₹1 of owners' money.` },
  { key: "dividend_yield", max: 6, cuts: [1, 3], words: ["Low", "Moderate", "High"], good: "none", say: (x) => `About ₹${nf(x, 2)} a year in dividends for every ₹100 invested.` },
];

/** The rule-of-thumb band of a level, in the ratio's own unit: "under 10%", "10% to 15%", "above 1.5×". */
export function levelRange(m: { cuts: [number, number] }, zone: number, unit: string | null): string {
  const f = (x: number) => fmtUnit(x, unit);
  return zone === 0 ? `under ${f(m.cuts[0])}` : zone === 1 ? `${f(m.cuts[0])} to ${f(m.cuts[1])}` : `${f(m.cuts[1])} or more`;
}

export function Meter({ m, r, on, onSel }: { m: (typeof METERS)[number]; r: Ratios; on: boolean; onSel: () => void }) {
  const e = r.latest[m.key]; if (!e) return null;
  const x = e.value, zone = x < m.cuts[0] ? 0 : x < m.cuts[1] ? 1 : 2;
  const tone = m.good === "none" ? ["--info", "--info", "--info"][zone] : m.good === "low" ? ["--gain", "--warn", "--loss"][zone] : ["--loss", "--warn", "--gain"][zone];
  const pos = Math.min(100, Math.max(0, (x / m.max) * 100)), a = (m.cuts[0] / m.max) * 100, b = (m.cuts[1] / m.max) * 100;
  const zc = m.good === "none" ? ["--info", "--info", "--info"] : m.good === "low" ? ["--gain", "--warn", "--loss"] : ["--loss", "--warn", "--gain"];
  const unrated = notRated(r, m.key);   // #2778: a figure mostly of one-off items, or one FinLit can't rebuild, is shown but not rated
  const pill = unrated ? "Not rated" : m.outcome ? m.outcome[zone] : m.words[zone];
  return (
    <div className={"mtr" + (on ? " on" : "") + (unrated ? " mtr-unrated" : "")} tabIndex={0} onMouseEnter={onSel} onFocus={onSel} style={{ "--mc": unrated ? "var(--faint)" : v(tone) } as React.CSSProperties}>
      <div className="mtr-h"><span className="label"><InfoTerm g={r.glossary[m.key]}>{e.label}</InfoTerm></span><span className="mtr-pill">{pill}</span></div>
      {/* task #502 (dev-44 R13): the date ("As of 02 Dec 2026", "TTM") has its own line under the value; beside it, it wrapped into the figure */}
      <div className="mtr-v">{fmtUnit(x, e.unit)}</div>
      {e.period !== "latest" && <div className="mtr-as">{houseDate(e.period)}</div>}
      {m.outcome && !unrated && <div className="mtr-lv">Level: {m.words[zone].toLowerCase()}, {levelRange(m, zone, e.unit)}</div>}
      <OneOffMark r={r} k={m.key} />
      <div className="mtr-bar" role="img" aria-label={`${e.label} ${fmtUnit(x, e.unit)}, ${pill}${m.outcome && !unrated ? `, level ${m.words[zone].toLowerCase()}` : ""}`}>
        <span style={{ left: 0, width: `${a}%`, background: v(zc[0]) }} /><span style={{ left: `${a}%`, width: `${b - a}%`, background: v(zc[1]) }} /><span style={{ left: `${b}%`, width: `${100 - b}%`, background: v(zc[2]) }} />
        {!unrated && <i style={{ left: `${pos}%` }} />}
      </div>
    </div>
  );
}

/** The change of a ratio in its own unit (+31 days, +0.33 pts, +0.10×): a percent change of a ratio misleads. */
/** Task #230: a label with its "i" kept on the label's last line, right after the last word, so a narrow card wraps the words and never strands the "i" alone or lays it over the text. */
export function LabelI({ text, children }: { text: string; children: React.ReactNode }) {
  const k = text.lastIndexOf(" ");
  return <>{k > 0 ? text.slice(0, k + 1) : ""}<span className="li-nw">{k > 0 ? text.slice(k + 1) : text}{children}</span></>;
}

export function ratioChange(unit: string | null | undefined, last: number, prev: number): { text: string; delta: number } {
  const d = last - prev, sg = d > 0 ? "+" : d < 0 ? MINUS : "", a = Math.abs(d);
  return { delta: d, text: unit === "days" ? `${sg}${nf(a, 0)} days` : unit === "x" ? `${sg}${nf(a, 2)}×` : `${sg}${nf(a, 2)} pts` };
}

/** Task #621 (pack 06): each ratio row of "All ratios today" carries an id, so the glossary's "Where to find it" opens the report on that row
 *  (/stocks/TCS#ratios-pe). The pack's names: ratios-pe, -peg, -roe, -roce, -de, -icr; every other ratio is its key with hyphens. */
export const ratioAnchor = (k: string) => "ratios-" + (({ debt_to_equity: "de", interest_coverage: "icr" } as Record<string, string>)[k] ?? k.replace(/_/g, "-"));

/** The ratios the history shows first (task #37): the rest are one tap away ("Show all"). */
const HEAD_RATIOS = ["roe", "roce", "net_margin", "debt_to_equity", "interest_coverage", "current_ratio", "asset_turnover", "debtor_days"];
const rank = (k: string) => { const i = HEAD_RATIOS.indexOf(k); return i < 0 ? 99 : i; };

export function HistoryTable({ r, profile }: { r: Ratios; profile?: unknown }) {
  const hist = r.history;
  const readings = useRatioReadings(r, profile);
  const [group, setGroup] = useState("all");
  const [all, setAll] = useState(false);
  const everyRow = Object.entries(hist.rows).filter(([k]) => r.glossary[k]?.label && (group === "all" || readings[k]?.group === group));
  // less text (task #37): the eight ratios people look at first, then "Show all N"; a filter always shows its whole group
  const rows = all || group !== "all" || everyRow.length <= HEAD_RATIOS.length + 1 ? everyRow : [...everyRow].sort(([a], [b]) => rank(a) - rank(b)).slice(0, HEAD_RATIOS.length).sort(([a], [b]) => rank(a) - rank(b));
  const hidden = everyRow.length - rows.length;
  const colSpan = hist.periods.length + 4;
  return (
    <>
    <ReadingFilter readings={readings} value={group} onChange={setGroup} />
    {/* developer file 49 (founder, 27 Nov 2026, 2:30 pm: "it is spilling out and bring it to the top"): the key reads first, above the table it explains;
        it and Show all sit outside the sideways-scrolling box, inside the card's padding, and stay in the enlarged view */}
    <PeriodCut periods={hist.periods.length} tail={3}><HScroll className="" label="ratio history" head={<p className="faint tkey tkey-top"><span><i className="tk-g" />Most favourable year</span><span><i className="tk-r" />Weakest</span><span><i />Not coloured where “better” depends on the business</span><span><b>n/m</b> cannot be read that year (for example a negative base)</span><span>Describes; not a recommendation.</span></p>}
      foot={(hidden > 0 || (all && group === "all" && everyRow.length > HEAD_RATIOS.length + 1)) && <p className="rh-more"><button type="button" className="mf-linkbtn" aria-expanded={all} onClick={() => setAll(!all)}>{all ? "Show the main eight" : `Show all ${everyRow.length}`}</button></p>}><table className="htab">
      <thead><tr><th className="fp-l">Ratio</th>{hist.periods.map((p, i) => <th key={p} className={i === hist.periods.length - 1 ? "latest" : ""}>{p}</th>)}<th>Change</th><th>Trend</th><th className="rr-col fp-l">What it tells you</th></tr>
        {yearEnds(hist.periodEnds) && <tr className="ye-row"><td className="fp-l faint">Year ends</td>{(yearEnds(hist.periodEnds) || []).map((t, i) => <td key={i} className={"faint" + (i === hist.periods.length - 1 ? " latest" : "")} style={{ fontSize: "var(--fs-12)" }}>{t}</td>)}<td /><td /><td /></tr>}</thead>
      <tbody>{rows.map(([k, vals]) => {
        const rd = readings[k];
        const nn = vals.filter((x, i): x is number => x != null && !rd?.nm?.[i]), lo = Math.min(...nn), hi = Math.max(...nn), better = r.glossary[k].better || r.latest[k]?.better;
        const lastI = vals.length - 1, last = vals[lastI], prev = vals[lastI - 1];
        const ch = last != null && prev != null && !rd?.nm?.[lastI] && !rd?.nm?.[lastI - 1] ? ratioChange(r.latest[k]?.unit, last, prev) : null;
        const up = (ch?.delta ?? 0) >= 0, good = better === "lower" ? !up : better === "higher" ? up : null;
        const sc = good == null ? "var(--c2)" : good ? "var(--gain)" : "var(--loss)";
        return (
          <Fragment key={k}>
          <tr className={rd?.group === "weak" ? "rr-weak-row" : undefined}><td className="fp-l"><InfoTerm g={r.glossary[k]}>{r.glossary[k].label}</InfoTerm></td>
            {vals.map((x, i) => {
              const bad = !!rd?.nm?.[i];
              let t = x == null || bad || hi === lo ? 0.5 : (x - lo) / (hi - lo); if (better === "lower") t = 1 - t;
              const n = Math.round(Math.abs(t - 0.5) * 44), heat = n === 0 ? 0 : Math.min(37, Math.round(6 + 1.4 * n));   // 7 to 37 per cent: the colours stay readable on the page, text keeps about 9:1 contrast
              const bg = x == null || bad ? "transparent" : t >= 0.5 ? `color-mix(in srgb, var(--gain) ${heat}%, transparent)` : `color-mix(in srgb, var(--loss) ${heat}%, transparent)`;
              return <td key={i} className={i === vals.length - 1 ? "latest" : ""} style={{ background: good == null ? undefined : bg }}>{x == null ? <span className="faint">—</span> : bad ? <NotMeaningful reason={rd.nm[i] as string} /> : num(x, r.latest[k]?.unit === "days" ? 0 : 2)}</td>;
            })}
            <td>{ch == null ? "—" : noChange(ch.text) ? <span className="dchip flat">No change</span> : <span className={"dchip " + (good == null ? "" : good ? "up" : "down")}>{ch.delta === 0 ? "" : up ? "▲ " : "▼ "}{ch.text}</span>}</td>
            <td><Spark values={vals.map((x, i) => (rd?.nm?.[i] ? null : x))} color={sc} w={84} h={30} /></td>
            <td className="rr-col fp-l"><ReadingCell reading={rd} /></td></tr>
          <ReadingMobileRow reading={rd} colSpan={colSpan} />
          </Fragment>
        );
      })}</tbody>
    </table></HScroll></PeriodCut>
    </>
  );
}

/** Task #725 (change 8): a change that reads as zero once rounded (0.00×, 0.0 pts, 0 days) is "No change", in grey, never a red or plain chip. */
export const noChange = (text: string): boolean => /^[+−-]?0(?:\.0+)?\s*(?:×|%|pts|days)?$/.test(text.trim());

function ValuationHistory({ r }: { r: Ratios }) {
  const [k, setK] = useState<"pe" | "pb" | "ps">("pe");
  const vh = r.valuationHistory, vals = vh.rows[k] || [], nn = vals.filter((x): x is number => x != null);
  if (!nn.length) return null;
  const mean = nn.reduce((a, b) => a + b, 0) / nn.length, now = nn[nn.length - 1], diff = ((now - mean) / mean) * 100;
  const name = { pe: "P/E", pb: "P/B", ps: "P/S" }[k];
  return (
    <div className="vh">
      <ChartZoom label="Valuation history" className="cz-r">
      <div className="tools"><div><div className="label" style={{ display: "flex", alignItems: "center", gap: 8 }}>Valuation history<ChartHelp id="valuation-history" /></div><p className="faint" style={{ margin: "4px 0 0", fontSize: "var(--fs-13)" }}>How much investors paid over the years</p></div><div className="seg">{(["pe", "pb", "ps"] as const).map((x) => <button key={x} aria-pressed={k === x} onClick={() => setK(x)}>{x === "pe" ? "P/E" : x === "pb" ? "P/B" : "P/S"}</button>)}</div></div>
      <LineChart periods={vh.periods} series={[{ key: k, label: name, color: "var(--c1)", values: vals }]} fmt={(x) => nf(x, 1) + "×"} area avg={mean} avgColor="var(--cmp)" avgAt="start" height={250} />
      {/* task #328 (developer file 27, change 5): the chart keeps its drawn size (720 × 250); the three figures are rows beside it, In simple words under them */}
      <div className="vh-side">
      <div className="vh-top">
        <div className="vh-k"><span className="label">{name} in {vh.periods[vh.periods.length - 1]}</span><b>{nf(now, 1)}×</b></div>
        <div className="vh-k"><span className="label">{vh.periods.length}-year average</span><b>{nf(mean, 1)}×</b></div>
        {k === "pe" && peNotComparedWithPast(r) ? <div className="vh-k vh-nc"><span className="label">Versus its history</span><span className="faint">{peNotComparedWithPast(r)}</span></div> :
        <div className={"vh-k " + (diff > 10 ? "hi" : diff < -10 ? "lo" : "")}><span className="label">Versus its history<SimpleDot tone={diff > 10 ? "warn" : diff < -10 ? "good" : "info"}>{diff > 10 ? `Investors are paying more than usual for each rupee of ${k === "pe" ? "profit" : k === "pb" ? "book value" : "sales"} — about ${nf(Math.abs(diff), 0)}% above this company's own average.` : diff < -10 ? `Investors are paying less than usual — about ${nf(Math.abs(diff), 0)}% below this company's own average.` : "The price is close to what investors have usually paid for this company."}</SimpleDot></span><b>{diff >= 0 ? "▲ " : "▼ "}{nf(Math.abs(diff), 0)}% {diff >= 0 ? "above" : "below"}</b></div>}
      </div>
      </div>
      </ChartZoom>
    </div>
  );
}

/** #2754 PR 2: one line under the P/E and the ROCE when one-off items are inside the figure ("some" or "most"). The text comes from the backend
 *  (finlit/oneoff.py line(), the entry's "line"), so the page and FinLit AI say the same; the figure is never changed or hidden. "unproven" and
 *  "unknown" carry no line, and a ratio the plan can't see has none (the backend drops it). */
/** The meter's plain sentence; for a figure made mostly of one-off items it says so (#2778). */
export function sayOf(m: (typeof METERS)[number], r: Ratios): string {
  const x = r.latest[m.key].value;
  if (notRated(r, m.key) === "most" && oneOffOf(r, m.key)?.kind === "charge") {   // a charge cut the profit: no one-off is left in it
    if (m.key === "pe") return `You pay ₹${nf(x, 1)} for every ₹1 of last year's profit, after a large one-off charge.`;
    if (m.key === "roce") return `It earned ₹${nf(x, 1)} for every ₹100 of all capital used, after a large one-off charge.`;
    if (m.key === "roe") return `It earned ₹${nf(x, 1)} for every ₹100 of shareholders' money, after a large one-off charge.`;
  }
  if (notRated(r, m.key) === "most") {
    if (m.key === "pe") return `You pay ₹${nf(x, 1)} for every ₹1 of last year's profit, most of it one-off.`;
    if (m.key === "roce") return `It earned ₹${nf(x, 1)} for every ₹100 of all capital used, most of it from one-off items.`;
    if (m.key === "roe") return `It earned ₹${nf(x, 1)} for every ₹100 of shareholders' money, most of it from one-off items.`;
  }
  return m.say(x);
}

export function OneOffLines({ r }: { r: Ratios }) {
  // 27 Dec 2026 (coordinator): one item per one-off and period, naming every ratio it is inside, made by the backend; every ratio's mark
  // leads to its item (an anchor per key, the first item a key appears in). A report built before then lists one item per ratio, as below.
  const listed = r.oneOff?.items?.filter((x) => x.keys.some((k) => r.latest[k]));
  if (listed) {
    if (!listed.length) return null;
    const seen = new Set<string>();
    return <ul className="oneoff-lines" aria-label="One-off items inside these ratios">{listed.map((x, i) => {
      const ids = x.keys.filter((k) => !seen.has(k)); ids.forEach((k) => seen.add(k));
      return <li key={i} id={ids[0] ? `oneoff-${ids[0]}` : undefined}>{ids.slice(1).map((k) => <span key={k} id={`oneoff-${k}`} />)}{x.label && <><b>{x.label}</b> </>}{x.text}</li>;
    })}</ul>;
  }
  const items = (["pe", "roce"] as const).flatMap((k) => {
    const shown = r.latest[k];
    // the P/E's line can name both: one-off items inside it, and profit from a business sold or closed left out of it (never both for one item)
    const text = [r.oneOff?.[k]?.line, k === "pe" ? r.oneOff?.peLeftOut?.line : undefined].filter(Boolean).join(" ");
    return text && shown ? [{ k, label: shown.label, line: text, keys: [k] as string[] }] : [];
  });
  // the other profit ratios (carry-over, 27 Dec 2026): ratios whose line is the same (ROE, ROA and net margin on one four quarters) share one item
  // that names them all; each ratio's mark leads to it (an anchor per ratio)
  const groups = new Map<string, { labels: string[]; keys: string[] }>();
  for (const [k, e] of Object.entries(r.oneOff?.ratios ?? {})) {
    if (!e?.line || !r.latest[k]) continue;
    const g = groups.get(e.line) ?? { labels: [], keys: [] };
    g.labels.push(r.latest[k].label); g.keys.push(k); groups.set(e.line, g);
  }
  for (const [line, g] of groups) items.push({ k: g.keys[0] as "pe", label: g.labels.join(", "), line, keys: g.keys });
  if (!items.length) return null;
  return <ul className="oneoff-lines" aria-label="One-off items inside these ratios">{items.map((x) => (
    <li key={x.k} id={`oneoff-${x.k}`}>{x.keys.slice(1).map((k) => <span key={k} id={`oneoff-${k}`} />)}<b>{x.label}</b> {x.line}</li>))}</ul>;
}

export function RatiosSection({ r, lender = false, sector, industry, labels }: { r?: Ratios; lender?: boolean; sector?: string | null; industry?: string | null; labels?: (string | null | undefined)[] }) {
  const { has, upgrade } = useUI();
  const [sel, setSel] = useState("pe");
  const ef = useEarningsFindings(r?.meta.symbol ?? "", lender, sector, industry, labels);
  if (!r) return <section className="block"><SectionHead id="ratios" no="Ratios" icon="gauge" tier="basic" /><div className="skeleton" style={{ height: 300 }} /></section>;
  const hist = r.history, meters = METERS.filter((m) => r.latest[m.key]);
  const cur = meters.find((m) => m.key === sel) || meters[0];
  return (
    <>
    <section className="block">
      <SectionHead id="ratios" no="Ratios" icon="gauge" tier="basic" sub="Latest value with its period. Point at or tap a ratio's name for what it means and how to read it." simple={{ text: "Ratios turn big numbers into fair comparisons. The meters below show where each one sits against common rules of thumb. Zones are a starting point: always compare with companies in the same industry." }}
        how={<>
        <p>Each ratio shows its latest value and the period it comes from. Ratio history lists the same ratios year by year, so a change over time
          can be read across a row.</p>
        <p>Point at, tap or move the keyboard focus to a ratio's name to see what it measures and how it is worked out.</p></>} />
      <div className="mtr-grid">{meters.map((m) => <Meter key={m.key} m={m} r={r} on={cur?.key === m.key} onSel={() => setSel(m.key)} />)}</div>
      {cur && <p className="mtr-say" aria-live="polite"><b>{r.latest[cur.key].label}</b> {sayOf(cur, r)}</p>}
      <OneOffLines r={r} />
      {/* task #216 (README 3.9): the meters stay above; the rest is one tab group with the Key view badge. Task #222 (owner, 18 Nov: "in 09 swap 1st and 3rd tabs - bring ratio history to the front"): it opens on Ratio history */}
      <TabGroup label="Ratios" variant="key" hint="Ratio history shown here" views={[
        { key: "history", label: "Ratio history", content: <>
      <Gate tier="gold" title="Detailed ratio analysis" points={["Every ratio with its history", "Quality, growth, solvency and efficiency", "Full multi-year table"]}>
        <div className="card acc acc-key" style={{ marginTop: 16 } as React.CSSProperties}>
          <div className="card-h"><h3><span className="ci"><Icon name="table" /></span>Ratio history<ChartHelp id="ratio-history" /></h3><LockTier tier="gold" /></div>
          <HistoryTable r={r} profile={{ sector, industry, subIndustry: labels?.[2] }} />
          <ValuationHistory r={r} />
        </div>
      </Gate>
        </> },
        { key: "today", label: "All ratios today", content: <>
      <div className="grid g3">
        {r.groups.filter((g) => g.keys.length).map((g) => {
          // 27 Dec 2026: only ratios with a figure: a stored report's group could still list one a bound took out (a days figure over ten years),
          // and its row read e.better of nothing, so the whole section failed (Vodafone Idea); the server now drops such keys too
          const keys = g.keys.filter((k) => r.latest[k] && !(DUPES[k] && r.latest[DUPES[k]]));
          const gold = GOLD_GROUPS.has(g.id) && !has("gold");
          const rows = gold ? keys.slice(0, 2) : keys;
          return (
            <div className="card acc hover-lift rg" key={g.id}>{/* developer file 45: the ratio groups' cards are gold like every card (they had five edge colours) */}
              <div className="card-h"><h3><span className="ci"><Icon name={GROUP_ICON[g.id] || "info"} /></span>{g.label}</h3><span className="chip ghost">{rows.length} ratios</span></div>
              {rows.map((k) => {
                const e = r.latest[k], gl = r.glossary[k];
                return (
                  <div className="mrow" key={k} id={ratioAnchor(k)}><span className="k"><i className={"bttr " + (e.better || "")} title={e.better ? `${e.better === "higher" ? "Higher" : "Lower"} is usually better` : ""}>{e.better === "higher" ? "▲" : e.better === "lower" ? "▼" : "•"}</i><InfoTerm g={gl}>{e.label}</InfoTerm></span><span className="v">{fmtUnit(e.value, e.unit)}<span className="unit" style={{ marginLeft: 6, fontSize: "var(--fs-12)" }}>{e.period === "latest" ? "" : e.period}</span><OneOffMark r={r} k={k} /></span></div>
                );
              })}
              {gold && keys.length > 2 && <div className="more-gold" role="button" tabIndex={0} onClick={() => upgrade("gold", "Detailed ratio analysis is a Gold feature.")} onKeyDown={(e) => e.key === "Enter" && upgrade("gold", "Detailed ratio analysis is a Gold feature.")}><Icon name="lock" /><span><b>+{keys.length - 2} more ratios</b> in detailed ratio analysis · Gold</span></div>}
            </div>
          );
        })}
      </div>
      <p className="faint" style={{ fontSize: "var(--fs-12)", margin: "10px 2px 0" }}>▲ higher is usually better · ▼ lower is usually better</p>
        </> },
        { key: "profit", label: "Profitability ratios", content: <>
      <div className="card acc" style={{ margin: "0 0 8px" } as React.CSSProperties}>
        <div className="card-h"><h3><span className="ci"><Icon name="gauge" /></span>Profitability ratios<ChartHelp id="profit-ratios" /></h3><span className="chip ghost">Annual · 8 years</span></div>
        <ProfitabilityRatios periods={hist.periods} rows={hist.rows as Record<string, (number | null)[]>} />
      </div>
        </> },
      ]} />
    </section>
      <DuPont symbol={r.meta.symbol} lender={lender}
        head={<SectionHead id="dupont" no="DuPont analysis" icon="layers" tier="basic" sub="ROE split into profit margin, asset turnover and leverage, then cleaned of one-off items and split further." />} />
      <section className="block">
        <SectionHead id="earnings" no="Earnings & cash quality" icon="shield" tier="gold" sub="Profit against cash, collections and stock, and one-off items." counts={ef ? [{ n: ef.red, label: ef.red === 1 ? "red flag" : "red flags", tone: "red" }, { n: ef.watch, label: "to watch", tone: "amb" }, { n: ef.investigate, label: "to investigate", tone: "amb" }] : undefined} />
        <EarningsCash symbol={r.meta.symbol} lender={lender} sector={sector} industry={industry} labels={labels} />
      </section>
    </>
  );
}

/* ================= Peers ================= */
export function PeersSection({ p, self, s, r }: { p?: Peers; self: string; s: Summary; r?: Ratios }) {
  const lead = useLeadership(self).data;
  const cls = useClassification(self).data;
  const items = (p?.items || p?.symbols.map((x) => ({ symbol: x, name: null })) || []) as NonNullable<Peers["items"]>;
  const peers = items.filter((i) => i.symbol !== self);
  // task #283: the score is FinLit Prism, for plans that have it; other plans see no score. Task #502 (dev pack 44, D1): the peers' figures and Prism
  // scores come with the peers answer itself (p.figures, p.prism), so the page no longer loads the screener list or asks /api/prism/scores for them.
  const model = usePlanModel();
  const mcap = s.profile.marketCapCr, pe = metric(s, "pe")?.value ?? null, roe = metric(s, "roe")?.value ?? null;
  const me = useMemo(() => ({ market_cap: mcap ?? null, pe, roe }), [mcap, pe, roe]);
  if (!p || !peers.length) return null;
  const N = peers.length, short1 = s.profile.name.split(" ")[0];
  return (
    <section className="block">
      <SectionHead id="peers" no="Peers" icon="layers" tier="basic" sub="Select a company to open its report." simple={{ text: <>{peNotCompared(r) ?? peerValueCard(s.profile.name.split(" ")[0], { pe: me.pe, roe: notRated(r, "roe") ? null : me.roe, peers: peers.map((i) => ({ pe: i.pe ?? null, roe: i.roe ?? null })) })?.text ?? "Comparing a company with its closest rivals is the quickest way to tell whether a number is good or just normal for the industry."} {cls?.industry ? `${short1} is in NSE's ${cls.industry} industry${cls.basic_industry ? ` (basic industry: ${cls.basic_industry})` : ""}; these ${N} are the companies the data provider lists as its peers.` : ""}</> }} />
      {/* developer file 48 (founder, 27 Nov 2026: "in sections 13 and 14, check if we are missing something"): 14's peers tab said where the P/E sits among the
          peers and how the return on equity compares; nothing else on the page did, so it is this section's plain words now (it opened with a general line) */}
      {/* developer file 52 (founder, 27 Nov 2026, 5:22 pm: "in section 13 make tabs, it is getting too long"): two tabs, the closest peers and the price
          against them (the 12-month ranking and the group leader what-if); without a ranking, the peers alone, as before. Developer file 54 (founder, 29 Nov
          2026: "remove the bubble and see how we can improve the boxes beside it, content wise"): the bubble map is gone; the first tab is the ranks on six
          measures and one box a company with the same six figures and how each peer differs (stock/pack/PeerBoxes). */}
      {(() => {
        const closest = <PeerBoxes self={self} selfName={s.profile.name} short={short1} me={me} peers={peers} data={p} showScores={model === "prism"} ratios={r} />;
        if (!lead?.available) return closest;
        const whatIf = (() => { const top = lead.peers.find((p) => p.rank === 1); return top && top.symbol !== self
        ? <div className="sp ws-wi13"><LeaderWhatIf symbol={self} name={s.profile.name.replace(/\s+(industries|limited|ltd\.?|corporation|corp\.?|company)\b.*$/i, "").trim() || s.profile.name} leader={top.symbol} leaderName={top.name ?? top.symbol} leaderCap={top.marketCap} myCap={lead.peers.find((p) => p.symbol === self)?.marketCap ?? null} /></div> : null; })();
        return <TabGroup label="Comparison with peers" hint="Its closest peers shown here" views={[
          { key: "peers", label: "Its closest peers", content: closest },
          { key: "price", label: "Price against peers", content: <><PeerRanking lead={lead} self={self} extras={items.map((i) => ({ symbol: i.symbol, name: i.name }))} />
            {/* developer file 47: "What if you had owned the group leader?" moved here from 14, whose "Against peers" tab repeated this section */}
            {whatIf}</> },
        ]} />;
      })()}
    </section>
  );
}

/* Gold insights (old section 15: "Triggers to watch and where the company fits") was removed in developer file 41 (founder, 25 Nov 2026). */

/** Segments: where the revenue comes from, by business segment (its own section since it left the old Gold insights). */
export function SegmentsSection({ seg }: { seg?: Segments }) {
  return (
    <section className="block">
      <SectionHead id="segments" no="Segments" icon="pie" tier="gold" sub="Each business segment's share of revenue, its growth and its profit, year by year." />
      <Gate tier="gold" title="Unlock revenue segmentation" points={["Revenue by business segment, year by year", "Each segment's share, growth and profit", "How dependent the company is on one segment"]}>
        <SegmentCard seg={seg} />
      </Gate>
    </section>
  );
}
