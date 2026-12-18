// Task #548: the chart panel beside the table (the pack's panel()): "Close chart ×", the group tabs, the measure menu, ‹ › through every measure, a one-line
// plain reading, then the chart for the row: returns ladder, return against risk, largest fall with its dates, score over time and the score parts, one
// part, the yearly cost on ₹1 lakh with exit loads, or the money split and common stocks. Missing figures are named with their reason, never drawn as zero.
import { Link } from "react-router";
import { Icon } from "../../lib/icons";
import { dateIN, nf } from "../../lib/format";
import { GROUPS, PARTS, PART_MEANS, ROWS, dayNum, groupOf, reading, rowOf, sgn, type Fund, type GroupKey } from "../../lib/fundCompare548";
import type { Overlap } from "../../lib/fundOverlap";
import type { ManyHistory } from "../../lib/mfScoreUp";
import { Bars, CostBars, Ladder, LineChart, PartsLanes, Scatter } from "./charts";
import { Dot, FName, Hd, tip } from "./ui";
import { afterDot } from "../../lib/dots";

export type PanelProps = {
  picked: Fund[]; row: string; hl: number[]; overlap: Overlap;
  hist: { data: ManyHistory | undefined; loading: boolean; error: boolean };
  hidden: Set<number>; onLegend: (code: number) => void;
  onRow: (k: string) => void; onGroup: (k: GroupKey) => void; onClose: () => void;
};

function GoldBox({ what }: { what: string }) {
  return <div className="mfc-note"><span className="mfc-ic mfc-w" aria-hidden="true"><Icon name="lock" /></span><span>{what} {"is part of the Gold plan; a score is never estimated."} <Link to="/plans">See plans</Link></span></div>;
}

function ScoreHistory({ picked, hist, hidden, onLegend, faded }: Pick<PanelProps, "picked" | "hist" | "hidden" | "onLegend"> & { faded: (f: Fund) => boolean }) {
  const scored = picked.filter((f) => f.score.state === "ok");
  if (!scored.length) return null;
  if (hist.loading) return <p className="mfc-muted mfc-small">Loading the weekly scores…</p>;
  if (hist.error || !hist.data) return <p className="mfc-muted mfc-small">The weekly score history could not be loaded right now.</p>;
  if (hist.data.locked) return <GoldBox what="The score history" />;
  const series = scored.filter((f) => !hidden.has(f.code)).map((f) => {
    const pts = (hist.data!.series[`mf:${f.code}`] ?? []).filter((p) => p.final != null);
    return { f, t: pts.map((p) => dayNum(p.date)), v: pts.map((p) => p.final as number), faded: faded(f) };
  }).filter((s) => s.t.length > 0);
  const none = scored.filter((f) => !(hist.data!.series[`mf:${f.code}`] ?? []).some((p) => p.final != null));
  return (
    <>
      <Hd title="Score over time" k="hist" right={<span className="mfc-tiny">weekly</span>} />
      <div className="mfc-legend" role="group" aria-label="Show or hide schemes in the chart">
        {scored.map((f) => <button type="button" key={f.code} className="mfc-lg" aria-pressed={!hidden.has(f.code)} onClick={() => onLegend(f.code)}><Dot f={f} /><span>{f.short}</span></button>)}
      </div>
      <LineChart series={series} height={230} aria="Weekly Mutual Fund Score of each scheme" fmt={(v) => nf(v, 1)} head={(d) => `Week of ${dateIN(new Date(d * 86_400_000).toISOString().slice(0, 10))}`}
        bands nodes lo={Math.max(0, Math.floor(Math.min(...series.flatMap((s) => s.v), 100) / 5) * 5 - 10)} hi={Math.min(100, Math.ceil(Math.max(...series.flatMap((s) => s.v), 0) / 5) * 5 + 10)}
        xLabel={(d) => dateIN(new Date(d * 86_400_000).toISOString().slice(0, 10), { day: "numeric", month: "short" })} empty="Every scheme is hidden. Use the legend to show one." />
      {none.length > 0 && <p className="mfc-tiny">No stored weekly scores yet: {none.map((f) => f.short).join(", ")}.</p>}
    </>
  );
}

function HoldPanel({ picked, overlap }: Pick<PanelProps, "picked" | "overlap">) {
  // `picked` are in slot order; overlap.funds follow the same order
  const known = picked.filter((_, i) => overlap.funds[i]?.state === "ok"), miss = picked.filter((_, i) => overlap.funds[i]?.state === "missing"), wait = picked.filter((_, i) => overlap.funds[i]?.state === "loading");
  const idx = (f: Fund) => picked.indexOf(f);
  const common = [...overlap.common].sort((a, b) => b.contribution - a.contribution || b.holders - a.holders || a.name.localeCompare(b.name));
  const dates = overlap.dates.distinct;
  return (
    <>
      {miss.length > 0 && <div className="mfc-note"><span className="mfc-ic mfc-w" aria-hidden="true">!</span><span>{miss.map((f) => f.short).join(" and ")}: holdings not loaded yet, so left out (never counted as zero overlap). {miss.map((f) => f.hold.why).filter(Boolean).slice(0, 1).join("")}</span></div>}
      {wait.length > 0 && <p className="mfc-muted mfc-small">Loading the holdings of {wait.map((f) => f.short).join(", ")}…</p>}
      {known.length > 1 ? (
        <>
          <Hd title="Where the money sits" k="unique" right={<span className="mfc-tiny">{dates.length === 1 ? `disclosed ${dateIN(dates[0])}` : dates.length ? `disclosed ${dates.map((d) => dateIN(d)).join(", ")}` : ""}</span>} />
          {known.map((f) => { const fe = overlap.funds[idx(f)], u = overlap.perFund.find((x) => x.index === idx(f)); if (!u) return null;
            const s = Math.max(0, u.sharedPct), o = Math.max(0, 100 - fe.equityPct);
            return <div className="mfc-spl" key={f.code}><FName f={f} /><span className="mfc-splb">
              <i className="mfc-s" style={{ width: `${s}%` }} {...tip(f.short, `In stocks another compared scheme also holds\t${nf(s, 2)}%`)} />
              <i className="mfc-u" style={{ width: `${u.pct}%`, background: f.color }} {...tip(f.short, `In stocks only it holds\t${nf(u.pct, 2)}%`, `Stocks only it holds\t${u.count}`)} />
              <i className="mfc-o" style={{ width: `${o}%` }} {...tip(f.short, `Cash, debt and other\t${nf(o, 2)}%`)} /></span></div>; })}
          <div className="mfc-ovleg"><span><i className="mfc-ks" />Shared stocks</span><span><i className="mfc-ku" />Only in this fund</span><span><i className="mfc-ko" />Cash, debt, other</span></div>
          <Hd title={`${common.length} stock${common.length === 1 ? "" : "s"} in common`} right={<span className="mfc-tiny">{overlap.avg != null ? `${known.length > 2 ? "average pair " : "overlap "}${nf(overlap.avg, 1)}%, ${overlap.band?.toLowerCase()}` : ""}</span>} />
          {common.length ? (
            <div className="mfc-scrollbox mfc-common" tabIndex={0}>
              <table className="mfc-ct"><thead><tr><th>Stock</th>{known.map((f) => <th key={f.code} className="mfc-r"><Dot f={f} /><span className="mfc-sr">{f.short}</span></th>)}<th className="mfc-r" title={known.length > 2 ? "Its part of the average pair's overlap" : "Counts at the smaller weight"}>Counts</th></tr></thead>
                <tbody>{common.map((s) => (
                  <tr key={s.key} {...tip(s.name, ...known.map((f) => `${f.short}\t${(s.weights[idx(f)] ?? 0) > 0 ? nf(s.weights[idx(f)]!, 2) + "%" : "not held"}`), `Counts toward overlap\t${nf(s.contribution, 2)}%`)}>
                    <td>{s.short}</td>{known.map((f) => <td key={f.code} className="mfc-r">{(s.weights[idx(f)] ?? 0) > 0 ? nf(s.weights[idx(f)]!, 2) + "%" : "—"}</td>)}<td className="mfc-r"><b>{nf(s.contribution, 2)}%</b></td></tr>))}
                </tbody></table>
            </div>) : <p className="mfc-muted mfc-small">The schemes with loaded holdings share no stock.</p>}
          {known.length > 2 && <p className="mfc-tiny mfc-mt8">With three or more schemes, “Counts” is the stock’s part of the average pair’s overlap.</p>}
        </>
      ) : !wait.length && <p className="mfc-muted mfc-small">Pick two schemes with loaded holdings to see what they share.</p>}
    </>
  );
}

export function Panel(p: PanelProps) {
  const r = rowOf(p.row), f = p.picked, g = groupOf(r.g), idx = ROWS.findIndex((x) => x.k === r.k);
  const faded = (x: Fund) => p.hl.length > 0 && !p.hl.includes(x.code);
  const rr = r.dir || r.k === "aum" || r.k === "ov" || r.k === "uq" ? r : ROWS.find((x) => x.viz === r.viz && x.dir) ?? r;
  const read = reading(rr, f);
  const locked = f.some((x) => x.score.state === "locked");
  let body: React.ReactNode = null;
  if (r.viz === "ret") body = <><Hd title="Returns ladder" right={<span className="mfc-tiny">every period at once</span>} /><p className="mfc-cap">Each group of bars is one period; the highlighted group is the row you picked. The ₹100 chart is above the table.</p><Ladder funds={f} period={r.k} faded={faded} /></>;
  else if (r.viz === "risk") body = <><Hd title="Return against risk" k="rpr" right={<span className="mfc-tiny">3 years</span>} /><p className="mfc-cap">Up is more return, left is a steadier ride. The shaded corner holds schemes with more return and a steadier ride than the average of those compared.</p><Scatter funds={f} faded={faded} />
    {f.filter((x) => x.ret["3y"].v == null || x.vol3y.v == null).map((x) => <p key={x.code} className="mfc-tiny">{x.short}: not drawn. {x.ret["3y"].why ?? x.vol3y.why}</p>)}</>;
  else if (r.viz === "dd") body = <><Hd title="Largest fall on record" k="dd" /><Bars funds={f} get={(x) => x.dd} fmt={(v) => sgn(v)} label="Largest fall" low abs sort signed leadWord="fell least" extra={(x) => (x.dd.peak && x.dd.trough ? `When\t${dateIN(x.dd.peak)} to ${dateIN(x.dd.trough)}` : null)} />
    <div className="mfc-whens">{[...f].filter((x) => x.dd.v != null).sort((a, b) => b.dd.v! - a.dd.v!).map((x) => <span key={x.code}><Dot f={x} />{x.short}<small>{x.dd.peak && x.dd.trough ? `${dateIN(x.dd.peak)} to ${dateIN(x.dd.trough)}` : "dates not on file"}{x.dd.since ? ` (history since ${dateIN(x.dd.since)})` : ""}</small></span>)}</div></>;
  else if (r.viz === "score") body = locked ? <GoldBox what="The Mutual Fund Score" /> : <><ScoreHistory picked={f} hist={p.hist} hidden={p.hidden} onLegend={p.onLegend} faded={faded} />
    {f.some((x) => x.score.state === "ok") && <><Hd title="Score parts" k="parts" right={<span className="mfc-tiny">0 to 100</span>} /><PartsLanes funds={f} /></>}
    {f.filter((x) => x.score.state === "none").map((x) => <p key={x.code} className="mfc-tiny">{x.short}: no score. {x.score.why}</p>)}</>;
  else if (r.viz === "part" && r.part != null) body = locked ? <GoldBox what="The Mutual Fund Score" /> : <><Hd title="Score parts" k="parts" right={<span className="mfc-tiny">0 to 100</span>} /><PartsLanes funds={f} hl={r.part} />
    <Hd title={PARTS[r.part][1]} right={<span className="mfc-tiny">{PART_MEANS[PARTS[r.part][0]].toLowerCase()}</span>} />
    <Bars funds={f} get={(x) => ({ v: x.score.parts[r.part!].v, why: x.score.why ?? "This part has no figure in the stored score." })} fmt={(v) => nf(v, 1)} label={PARTS[r.part][1]} sort extra={(x) => (x.score.parts[r.part!].word ? `Reads\t${x.score.parts[r.part!].word}` : null)} /></>;
  else if (r.viz === "cost") body = <><Hd title="What it costs on ₹1 lakh, each year" k="cost" /><CostBars funds={f} />
    <p className="mfc-tiny">{f.map((x) => `${x.short}: compared on its ${x.plan === "ETF" ? "ETF expense ratio" : x.plan + " plan"}`).map(afterDot).join(" · ")}</p>
    {r.k === "aum" && <><Hd title="Fund size" k="aum" /><Bars funds={f} get={(x) => x.aum} fmt={(v) => `₹${nf(v, 0)} Cr`} label="Fund size" sort leadWord={null} extra={(x) => (x.aum.asOf ? `As of\t${dateIN(x.aum.asOf)}` : null)} /></>}
    <Hd title="Exit load" /><div className="mfc-exits">{f.map((x) => <span key={x.code}><FName f={x} /><small>{x.exit.v ?? <>Not in our data: {x.exit.why}</>}</small></span>)}</div></>;
  else if (r.viz === "hold") body = <HoldPanel picked={f} overlap={p.overlap} />;
  // task #751 B1: the fund details side by side, in words, each with its date or reason (nothing to chart)
  else if (r.viz === "about") body = <><Hd title="Fund details" right={<span className="mfc-tiny">as on each fund’s page</span>} />
    <div className="mfc-exits mfc-about751">{f.map((x) => { const nav = rowOf("nav").get(x);
      return <span key={x.code}><FName f={x} /><small>{x.category || "No category on file"}</small>
        <small>NAV {nav.v != null ? <>{rowOf("nav").fmt(nav.v, x)}{nav.asOf ? `, ${dateIN(nav.asOf)}` : ""}</> : <>not in our data: {nav.why}</>}</small>
        <small>Fund manager: {x.mgr.v ?? <>not in our data yet: {x.mgr.why}</>}</small></span>; })}</div></>;
  return (
    <aside className="mfc-cpanel" aria-label="Chart" aria-live="polite">
      <div className="mfc-pin">
        <div className="mfc-cpt">
          <div className="mfc-cph"><span className="mfc-tiny">Chart</span><button type="button" className="mfc-btn mfc-sm mfc-pclose" onClick={p.onClose} aria-label="Close the chart">Close chart ×</button></div>
          <div className="mfc-ptabs" role="tablist" aria-label="Chart group">{GROUPS.map((x) => <button type="button" role="tab" key={x.k} aria-selected={x.k === r.g} onClick={() => p.onGroup(x.k)}>{x.tab}</button>)}</div>
          <div className="mfc-pmeas">
            <button type="button" className="mfc-pnav" onClick={() => p.onRow(ROWS[(idx - 1 + ROWS.length) % ROWS.length].k)} aria-label="Previous measure">‹</button>
            <label className="mfc-psel"><span className="mfc-sr">Measure to chart</span><select value={r.k} onChange={(e) => p.onRow(e.target.value)}>{g.rows.map((x) => <option key={x.k} value={x.k}>{x.l}</option>)}</select></label>
            <button type="button" className="mfc-pnav" onClick={() => p.onRow(ROWS[(idx + 1) % ROWS.length].k)} aria-label="Next measure">›</button>
          </div>
          <p className="mfc-ptip">Or press → at the end of any row in the table. Point at a chart for its figures.</p>
        </div>
        <div className="mfc-pbody">
          {read && !(locked && (r.viz === "score" || r.viz === "part")) && <p className="mfc-read"><b>{read.top.short}</b>{read.text.slice(read.top.short.length)}</p>}
          {body}
        </div>
      </div>
    </aside>
  );
}
