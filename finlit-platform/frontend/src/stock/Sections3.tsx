import { perWord } from "./Hero";
import { shortCo } from "../portfolio/shared/words";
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
  { key: "pe", max: 60, cuts: [15, 30], words: ["Low", "Moderate", "High"], good: "low", say: (x) => `You pay ₹${num(x, 1)} for every ₹1 the company earns in a year.` },
  { key: "pb", max: 8, cuts: [1.5, 4], words: ["Low", "Moderate", "High"], good: "low", say: (x) => `The price is ${num(x, 1)} times what the company's books say it owns.` },
  { key: "roe", max: 30, cuts: [10, 15], words: ["Low", "Moderate", "High"], outcome: ["Weak", "Comfortable", "Strong"], good: "high", say: (x) => `It earns ₹${num(x, 1)} a year for every ₹100 of shareholders' money.` },
  { key: "roce", max: 30, cuts: [10, 15], words: ["Low", "Moderate", "High"], outcome: ["Weak", "Comfortable", "Strong"], good: "high", say: (x) => `It earns ₹${num(x, 1)} a year for every ₹100 of all capital used.` },
  { key: "debt_to_equity", max: 3, cuts: [0.5, 1.5], words: ["Low", "Moderate", "High"], outcome: ["Strong", "Comfortable", "Weak"], good: "low", say: (x) => `It owes ₹${num(x, 2)} for every ₹1 of owners' money.` },
  { key: "dividend_yield", max: 6, cuts: [1, 3], words: ["Low", "Moderate", "High"], good: "none", say: (x) => `About ₹${num(x, 2)} a year in dividends for every ₹100 invested.` },
];

/** The rule-of-thumb band of a level, in the ratio's own unit: "under 10%", "10% to 15%", "above 1.5×". */
export function levelRange(m: { cuts: [number, number] }, zone: number, unit: string | null): string {
  const f = (x: number) => fmtUnit(x, unit).replace(/\.0+(?=\D|$)/, "").replace(/(\.\d*?)0+(?=\D|$)/, "$1");
  return zone === 0 ? `under ${f(m.cuts[0])}` : zone === 1 ? `${f(m.cuts[0])} to ${f(m.cuts[1])}` : `${f(m.cuts[1])} or more`;
}

export function Meter({ m, r, on, onSel }: { m: (typeof METERS)[number]; r: Ratios; on: boolean; onSel: () => void }) {
  const e = r.latest[m.key]; if (!e) return null;
  const x = e.value, zone = x < m.cuts[0] ? 0 : x < m.cuts[1] ? 1 : 2;
  const tone = m.good === "none" ? ["--info", "--info", "--info"][zone] : m.good === "low" ? ["--gain", "--warn", "--loss"][zone] : ["--loss", "--warn", "--gain"][zone];
  const pos = Math.min(100, Math.max(0, (x / m.max) * 100)), a = (m.cuts[0] / m.max) * 100, b = (m.cuts[1] / m.max) * 100;
  const zc = m.good === "none" ? ["--info", "--info", "--info"] : m.good === "low" ? ["--gain", "--warn", "--loss"] : ["--loss", "--warn", "--gain"];
  const pill = m.outcome ? m.outcome[zone] : m.words[zone];
  const rows = r.history?.rows?.[m.key], fy = rows?.length ? rows[rows.length - 1] : null, lastP = r.history?.periods?.[r.history.periods.length - 1], nm = e.unit === "%" ? Math.abs(fy ?? 0) > 200 : Math.abs(fy ?? 0) > 500;
  return (
    <div className={"mtr" + (on ? " on" : "")} tabIndex={0} onMouseEnter={onSel} onFocus={onSel} style={{ "--mc": v(tone) } as React.CSSProperties}>
      <div className="mtr-h"><span className="label"><InfoTerm g={r.glossary[m.key]}>{e.label}</InfoTerm></span><span className="mtr-pill">{pill}</span></div>
      {/* task #502 (dev-44 R13): the date ("As of 02 Dec 2026", "TTM") has its own line under the value; beside it, it wrapped into the figure */}
      <div className="mtr-v">{fmtUnit(x, e.unit)}</div>
      {/* 25 Dec 2026: the history under these tiles shows the last full year (ROE 36.80% beside this tile's 23.55%); the tile says both */}
      {e.period !== "latest" && <div className="mtr-as">{perWord(houseDate(e.period))}{fy != null && !nm && <span>{lastP}: {fmtUnit(fy, e.unit)}</span>}</div>}
      {m.outcome && <div className="mtr-lv">Level: {m.words[zone].toLowerCase()}, {levelRange(m, zone, e.unit)}</div>}
      <div className="mtr-bar" role="img" aria-label={`${e.label} ${fmtUnit(x, e.unit)}, ${pill}${m.outcome ? `, level ${m.words[zone].toLowerCase()}` : ""}`}>
        <span style={{ left: 0, width: `${a}%`, background: v(zc[0]) }} /><span style={{ left: `${a}%`, width: `${b - a}%`, background: v(zc[1]) }} /><span style={{ left: `${b}%`, width: `${100 - b}%`, background: v(zc[2]) }} />
        <i style={{ left: `${pos}%` }} />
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
  return { delta: d, text: unit === "days" ? `${sg}${num(a, 0)} days` : unit === "x" ? `${sg}${num(a, 2)}×` : `${sg}${num(a, 2)} pts` };
}

/** Task #621 (pack 06): each ratio row of "All ratios today" carries an id, so the glossary's "Where to find it" opens the report on that row
 *  (/stocks/TCS#ratios-pe). The pack's names: ratios-pe, -peg, -roe, -roce, -de, -icr; every other ratio is its key with hyphens. */
export const ratioAnchor = (k: string) => "ratios-" + (({ debt_to_equity: "de", interest_coverage: "icr" } as Record<string, string>)[k] ?? k.replace(/_/g, "-"));

/** The ratios the history shows first (task #37): the rest are one tap away ("Show all"). */
const HEAD_RATIOS = ["roe", "roce", "net_margin", "debt_to_equity", "interest_coverage", "current_ratio", "asset_turnover", "debtor_days"];
const rank = (k: string) => { const i = HEAD_RATIOS.indexOf(k); return i < 0 ? 99 : i; };

/** The history without the years at its start in which no ratio can be read (a table opened on a column of dashes). */
export function trimYears(h: Ratios["history"]): Ratios["history"] {
  let k = 0; const rows = Object.values(h.rows);
  while (k < h.periods.length - 1 && rows.filter((v) => v[k] != null).length < Math.max(2, rows.length * 0.25)) k++;
  return k ? { ...h, periods: h.periods.slice(k), periodEnds: h.periodEnds?.slice(k), rows: Object.fromEntries(Object.entries(h.rows).map(([a, v]) => [a, v.slice(k)])) } : h;
}
/** 25 Dec 2026: the shading's two ends, without letting one freak year (an ROE of −5,238%) wash every other year to one colour. */
export function heatRange(v: number[]): [number, number] {
  if (!v.length) return [0, 1];
  const s = [...v].sort((a, b) => a - b), q = (p: number) => s[Math.round((s.length - 1) * p)], span = (q(0.75) - q(0.25)) * 2.5;
  return s.length < 5 || !span ? [s[0], s[s.length - 1]] : [Math.max(s[0], q(0.25) - span), Math.min(s[s.length - 1], q(0.75) + span)];
}

export function HistoryTable({ r: r0, profile }: { r: Ratios; profile?: unknown }) {
  const r = useMemo(() => ({ ...r0, history: trimYears(r0.history) }), [r0]), hist = r.history;
  const readings = useRatioReadings(r, profile);
  const [group, setGroup] = useState("all");
  const [all, setAll] = useState(false);
  const everyRow = Object.entries(hist.rows).filter(([k]) => r.glossary[k]?.label && (group === "all" || readings[k]?.group === group));
  // less text (task #37): the eight ratios people look at first, then "Show all N"; a filter always shows its whole group
  const rows = all || group !== "all" || everyRow.length <= HEAD_RATIOS.length + 1 ? everyRow : [...everyRow].sort(([a], [b]) => rank(a) - rank(b)).slice(0, HEAD_RATIOS.length).sort(([a], [b]) => rank(a) - rank(b));
  const hidden = everyRow.length - rows.length;
  if (!hist.periods.length || !Object.keys(hist.rows).length) return <p className="muted" style={{ margin: "4px 0 0" }}>There is no yearly history for this company's ratios yet. Today's figures are above, and in “All ratios today”.</p>;
  const one = hist.periods.length < 2, short = hist.periods.length < 3, colSpan = hist.periods.length + (one ? 2 : 4);   // one or two years: no trend to read, so no trend column and no "too little data" on every line
  return (
    <>
    {/* developer file 49 (founder, 27 Nov 2026, 2:30 pm: "it is spilling out and bring it to the top"): the key reads first, above the table it explains;
        it and Show all sit outside the sideways-scrolling box, inside the card's padding, and stay in the enlarged view */}
    <PeriodCut periods={hist.periods.length} tail={3}><HScroll className="" zoomClass="cz-in" label="ratio history" head={<>{short ? <p className="faint rh-short">{one ? "One year" : "Two years"} of figures so far, too few to read a trend. Each line says what the latest year means.</p> : <ReadingFilter readings={readings} value={group} onChange={setGroup} />}<p className="faint tkey tkey-top"><span><i className="tk-g" />Most favourable year</span><span><i className="tk-r" />Weakest</span><span><i />Not coloured where “better” depends on the business</span><span><b>n/m</b> cannot be read that year (for example a negative base)</span><span>Margins here are out of total income (sales plus other income); in 04, 05 and 10 they are out of sales</span><span>Describes; not a recommendation.</span></p></>}
      foot={(hidden > 0 || (all && group === "all" && everyRow.length > HEAD_RATIOS.length + 1)) && <p className="rh-more"><button type="button" className="ui-btn ui-btn--secondary ui-btn--sm" aria-expanded={all} onClick={() => setAll(!all)}>{all ? "Show the main eight" : `Show all ${everyRow.length} ratios`}</button></p>}><table className="htab">
      <thead><tr><th className="fp-l">Ratio</th>{hist.periods.map((p, i) => <th key={p} className={i === hist.periods.length - 1 ? "latest" : ""}>{p}</th>)}{!one && <><th>Change</th><th>Trend</th></>}<th className="rr-col fp-l">What it tells you</th></tr>
        {yearEnds(hist.periodEnds) && <tr className="ye-row"><td className="fp-l faint">Year ends</td>{(yearEnds(hist.periodEnds) || []).map((t, i) => <td key={i} className={"faint" + (i === hist.periods.length - 1 ? " latest" : "")} style={{ fontSize: "var(--fs-12)" }}>{t}</td>)}{!one && <><td /><td /></>}<td /></tr>}</thead>
      <tbody>{rows.map(([k, vals]) => {
        const rd = readings[k], pctRow = r.latest[k]?.unit === "%" || k === "roe" || k === "roce", freak = (x: number | null) => pctRow && x != null && Math.abs(x) > 1000;   // an ROE of −5,238%: that year's equity was close to zero
        const nn = vals.filter((x, i): x is number => x != null && !rd?.nm?.[i] && !freak(x)), lo = Math.min(...nn), hi = Math.max(...nn), [low, high] = heatRange(nn), better = r.glossary[k]?.better || r.latest[k]?.better;
        const lastI = vals.length - 1, last = vals[lastI], prev = vals[lastI - 1];
        const ch = last != null && prev != null && !rd?.nm?.[lastI] && !rd?.nm?.[lastI - 1] ? ratioChange(r.latest[k]?.unit, last, prev) : null;
        const up = (ch?.delta ?? 0) >= 0, good = better === "lower" ? !up : better === "higher" ? up : null;
        const sc = good == null ? "var(--c2)" : good ? "var(--gain)" : "var(--loss)";
        return (
          <Fragment key={k}>
          <tr className={rd?.group === "weak" ? "rr-weak-row" : undefined}><td className="fp-l"><InfoTerm g={r.glossary[k]}>{k === "operating_margin" ? "Operating margin (after depreciation)" : r.glossary[k].label}</InfoTerm></td>
            {vals.map((x, i) => {
              const bad = !!rd?.nm?.[i] || freak(x);
              let t = x == null || bad || hi === lo ? 0.5 : (Math.max(low, Math.min(high, x)) - low) / (high - low || 1); if (better === "lower") t = 1 - t;
              if (better === "higher" && x != null && x < 0) t = Math.min(t, 0.15);   // a loss year is never painted green because another year was worse
              const n = Math.round(Math.abs(t - 0.5) * 44), heat = n === 0 ? 0 : Math.min(37, Math.round(6 + 1.4 * n));   // 7 to 37 per cent: the colours stay readable on the page, text keeps about 9:1 contrast
              const bg = x == null || bad ? "transparent" : t >= 0.5 ? `color-mix(in srgb, var(--gain) ${heat}%, transparent)` : `color-mix(in srgb, var(--loss) ${heat}%, transparent)`;
              return <td key={i} className={i === vals.length - 1 ? "latest" : ""} style={{ background: good == null ? undefined : bg }}>{x == null ? <span className="faint">—</span> : bad ? <NotMeaningful reason={(rd?.nm?.[i] as string) ?? "the equity was close to zero that year"} /> : num(x, r.latest[k]?.unit === "days" ? 0 : 2)}</td>;
            })}
            {!one && <><td>{ch == null ? "—" : noChange(ch.text) ? <span className="dchip flat">No change</span> : <span className={"dchip " + (good == null ? "" : good ? "up" : "down")}>{ch.delta === 0 ? "" : up ? "▲ " : "▼ "}{ch.text}</span>}</td>
            <td><Spark values={vals.map((x, i) => (rd?.nm?.[i] || freak(x) ? null : x))} color={sc} w={84} h={30} /></td></>}
            <td className="rr-col fp-l"><ReadingCell reading={rd} plain={short} /></td></tr>
          <ReadingMobileRow reading={rd} colSpan={colSpan} plain={short} />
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
  const mean = nn.reduce((a, b) => a + b, 0) / nn.length, at = vals.reduce<number>((j, x, i) => (x != null ? i : j), -1), now = vals[at] as number, first = vals.findIndex((x) => x != null), few = nn.length < 3, diff = ((now - mean) / mean) * 100;
  const name = { pe: "P/E", pb: "P/B", ps: "P/S" }[k];
  return (
    <div className={"vh" + (nn.length < 2 ? " vh-one" : "")}>
      <ChartZoom label="Valuation history" className="cz-r">
      <div className="tools"><div><div className="label" style={{ display: "flex", alignItems: "center", gap: 8 }}>Valuation history<ChartHelp id="valuation-history" /></div><p className="faint" style={{ margin: "4px 0 0", fontSize: "var(--fs-13)" }}>How much investors paid over the years</p></div><div className="seg">{(["pe", "pb", "ps"] as const).map((x) => <button key={x} aria-pressed={k === x} onClick={() => setK(x)}>{x === "pe" ? "P/E" : x === "pb" ? "P/B" : "P/S"}</button>)}</div></div>
      {nn.length > 1 && <LineChart periods={vh.periods.slice(first, at + 1)} series={[{ key: k, label: name, color: "var(--c1)", values: vals.slice(first, at + 1) }]} fmt={(x) => num(x, 1) + "×"} area avg={few ? undefined : mean} avgColor="var(--cmp)" avgAt="start" height={250} />}
      {/* task #328 (developer file 27, change 5): the chart keeps its drawn size (720 × 250); the three figures are rows beside it, In simple words under them */}
      <div className="vh-side">
      <div className="vh-top">
        <div className="vh-k"><span className="label">{name} in {vh.periods[at]}{at < vals.length - 1 ? ", the latest" : ""}</span><b>{num(now, 1)}×</b></div>
        {!few && <div className="vh-k"><span className="label">Average of {nn.length} years</span><b>{num(mean, 1)}×</b></div>}
        {few ? <p className="vh-few">Only {nn.length === 1 ? "one year has" : "two years have"} a {name} that can be read, too few for an average.</p> : <div className={"vh-k " + (diff > 10 ? "hi" : diff < -10 ? "lo" : "")}><span className="label">Versus its history<SimpleDot tone={diff > 10 ? "warn" : diff < -10 ? "good" : "info"}>{diff > 10 ? `Investors are paying more than usual for each rupee of ${k === "pe" ? "profit" : k === "pb" ? "book value" : "sales"} — about ${nf(Math.abs(diff), 0)}% above this company's own average.` : diff < -10 ? `Investors are paying less than usual — about ${nf(Math.abs(diff), 0)}% below this company's own average.` : "The price is close to what investors have usually paid for this company."}</SimpleDot></span><b>{diff >= 0 ? "▲ " : "▼ "}{nf(Math.abs(diff), 0)}% {diff >= 0 ? "above" : "below"}</b></div>}
      </div>
      </div>
      </ChartZoom>
    </div>
  );
}

/** The groups over three columns of about the same height: the largest first, each to the shortest column so far; inside a column in their usual order. */
export function balanced<T>(items: T[], size: (x: T) => number, cols = 3): T[][] {
  const at = items.map((x, i) => ({ x, i, s: size(x) })).filter((o) => o.s > 2.4).sort((a, b) => b.s - a.s || a.i - b.i), out = Array.from({ length: cols }, () => ({ h: 0, l: [] as typeof at }));
  for (const o of at) { const c = out.reduce((m, y) => (y.h < m.h - 0.01 ? y : m)); c.h += o.s; c.l.push(o); }
  return out.filter((c) => c.l.length).map((c) => c.l.sort((a, b) => a.i - b.i)).sort((a, b) => a[0].i - b[0].i).map((c) => c.map((o) => o.x));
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
      {cur && <p className="mtr-say" aria-live="polite"><b>{r.latest[cur.key].label}</b> {cur.say(r.latest[cur.key].value)}</p>}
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
      {/* 25 Dec 2026: the groups go to whichever column is shortest, so the three end together (Shareholder returns stood alone over an empty column) */}
      <div className="rgs">
        {balanced(r.groups.filter((g) => g.keys.length), (g) => 2.4 + g.keys.filter((k) => r.latest[k] && !(DUPES[k] && r.latest[DUPES[k]])).length).map((col, ci) => <div className="rgc" key={ci}>{col.map((g) => {
          const keys = g.keys.filter((k) => r.latest[k] && !(DUPES[k] && r.latest[DUPES[k]]));   // a ratio named in the group but without a figure (IRFC) took the whole section down
          if (!keys.length) return null;
          const gold = GOLD_GROUPS.has(g.id) && !has("gold");
          const rows = gold ? keys.slice(0, 2) : keys;
          return (
            <div className="card acc hover-lift rg" key={g.id}>{/* developer file 45: the ratio groups' cards are gold like every card (they had five edge colours) */}
              <div className="card-h"><h3><span className="ci"><Icon name={GROUP_ICON[g.id] || "info"} /></span>{g.label}</h3><span className="chip ghost">{rows.length} {rows.length === 1 ? "ratio" : "ratios"}</span></div>
              {rows.map((k) => {
                const e = r.latest[k], gl = r.glossary[k];
                return (
                  <div className="mrow" key={k} id={ratioAnchor(k)}><span className="k"><i className={"bttr " + (e.better || "")} title={e.better ? `${e.better === "higher" ? "Higher" : "Lower"} is usually better` : ""}>{e.better === "higher" ? "▲" : e.better === "lower" ? "▼" : "•"}</i><InfoTerm g={gl}>{k === "operating_margin" ? "Operating margin (after depreciation)" : e.label}</InfoTerm></span><span className="v">{fmtUnit(e.value, e.unit)}<span className="unit" style={{ marginLeft: 6, fontSize: "var(--fs-12)" }}>{e.period === "latest" ? "" : perWord(e.period).replace("Last 12 months", "12 months")}</span></span></div>
                );
              })}
              {gold && keys.length > 2 && <div className="more-gold" role="button" tabIndex={0} onClick={() => upgrade("gold", "Detailed ratio analysis is a Gold feature.")} onKeyDown={(e) => e.key === "Enter" && upgrade("gold", "Detailed ratio analysis is a Gold feature.")}><Icon name="lock" /><span><b>+{keys.length - 2} more ratios</b> in detailed ratio analysis · Gold</span></div>}
            </div>
          );
        })}</div>)}
      </div>
      <p className="faint" style={{ fontSize: "var(--fs-12)", margin: "10px 2px 0" }}>▲ higher is usually better · ▼ lower is usually better</p>
        </> },
        { key: "profit", label: "Profitability ratios", content: <>
      <div className="card acc" style={{ margin: "0 0 8px" } as React.CSSProperties}>
        <div className="card-h"><h3><span className="ci"><Icon name="gauge" /></span>Profitability ratios<ChartHelp id="profit-ratios" /></h3><span className="chip ghost">Yearly</span></div>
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
export function PeersSection({ p, self, s }: { p?: Peers; self: string; s: Summary }) {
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
  const N = peers.length, short1 = shortCo(s.profile.name, self);   // "HDFC Bank", not "HDFC": the first word alone names another company
  return (
    <section className="block">
      <SectionHead id="peers" no="Peers" icon="layers" tier="basic" sub="Select a company to open its report." simple={{ text: <>{peerValueCard(s.profile.name.split(" ")[0], { pe: me.pe, roe: me.roe, peers: peers.map((i) => ({ pe: i.pe ?? null, roe: i.roe ?? null })) })?.text ?? "Comparing a company with its closest rivals is the quickest way to tell whether a number is good or just normal for the industry."} {cls?.industry ? `${short1} is in NSE's ${cls.industry} industry${cls.basic_industry ? ` (basic industry: ${cls.basic_industry})` : ""}; these ${N} are the companies the data provider lists as its peers.` : ""}</> }} />
      {/* developer file 48 (founder, 27 Nov 2026: "in sections 13 and 14, check if we are missing something"): 14's peers tab said where the P/E sits among the
          peers and how the return on equity compares; nothing else on the page did, so it is this section's plain words now (it opened with a general line) */}
      {/* developer file 52 (founder, 27 Nov 2026, 5:22 pm: "in section 13 make tabs, it is getting too long"): two tabs, the closest peers and the price
          against them (the 12-month ranking and the group leader what-if); without a ranking, the peers alone, as before. Developer file 54 (founder, 29 Nov
          2026: "remove the bubble and see how we can improve the boxes beside it, content wise"): the bubble map is gone; the first tab is the ranks on six
          measures and one box a company with the same six figures and how each peer differs (stock/pack/PeerBoxes). */}
      {(() => {
        const closest = <PeerBoxes self={self} selfName={s.profile.name} short={short1} me={me} peers={peers} data={p} showScores={model === "prism"} />;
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
