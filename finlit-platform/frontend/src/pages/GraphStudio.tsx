import { PageHeader } from "../components/PageHeader";
import { DrawLayer, DrawToggle } from "../components/DrawLayer";
import { ChartInference } from "../components/ChartInference";
import { ChartReading } from "../components/ChartReading";
import { topicOfChart } from "../lib/chartSays";
import { readBars, readBreakdown, readCandles, readCorrelationMatrix, readTimeSeries } from "../lib/chartReading";
import { chartInference, pFromR } from "../lib/chartInference";
import { clearShapes, viewId } from "../lib/drawings";
import { FilterNote, SearchFilters, useIndexFilter } from "../components/SearchFilters";
import { useEffect, useMemo, useRef, useState } from "react";
import { useQueries } from "@tanstack/react-query";
import { useSearchParams } from "react-router";
import { apiGet, apiSend, ApiError, useSection, type Glossary, type Ratios } from "../lib/api";
import { Info } from "../components/Info";

/** Task #660 T (18-i2): what the three ways of drawing a chart's lines mean. */
const TF_HELP: Glossary = { key: "gx-tf", label: "Values, Period change and Index to 100", what: "Values: the figures as reported. Period change: the change from one period to the next, in per cent. Index to 100 starts every line at 100 so you can compare moves." };
import { useIndices } from "../lib/indices";
import { useAuth, type Plan } from "../lib/auth";
import { DEMO } from "../lib/demo";
import { Icon } from "../lib/icons";
import { useUI, useThemeKey } from "../lib/ui";
import { gateTag, partOf } from "../lib/planNames";
import { useDocTitle } from "../lib/title";
import { Candles, Heat, HBars, Pie, Scatter, TimeChart, useWidth, type Colors, type PS } from "../components/GraphCharts";
import { ZoomGlyph } from "../components/ChartZoom";
import { alignSeries, changes, corrMatrix, csvRow, pearson, rebase, RANGES, strength, windowPts } from "../lib/graphData";
import { BY_ID, extract, GROUPS, IDX, indexCode, isIndexSym, metricFor, metricsIn, unsupportedWhy, UNITS, type Bundle, type Extracted, type Metric, type UnitId } from "../lib/graphMetrics";
import { graphLimits, chartTier, type ChartKind } from "../lib/graphLimits";
import { CHART_LABEL, LAYOUTS, LAYOUT_BUTTONS, MAX_CHARTS, nextFreeCell, placeFor, cellCount, layoutAbove, withoutCell, chartCheck, decodeView, defaultView, encodeView, sanitize, type CellFacts, type CellSpec, type SeriesSpec, type View } from "../lib/graphState";
import "../styles/graphs.css";
import { capFirst } from "../lib/dots";

const CHARTS = Object.keys(CHART_LABEL) as ChartKind[];
const LKEY = "finlit-graph-views";
const readLocal = (): Record<string, View> => { try { const v = JSON.parse(localStorage.getItem(LKEY) || "{}"); return v && typeof v === "object" ? v : {}; } catch { return {}; } };
const writeLocal = (v: Record<string, View>) => { try { localStorage.setItem(LKEY, JSON.stringify(v)); } catch { /* private mode */ } };

function readColors(): Colors {
  const cs = getComputedStyle(document.documentElement), g = (n: string, d = "#888") => cs.getPropertyValue(n).trim() || d;
  return { s: [1, 2, 3, 4, 5, 6, 7, 8].map((i) => g(`--gx-${i}`)), surface: g("--gx-surface", "#fff"), text: g("--text", "#111"), muted: g("--gx-muted"), grid: g("--gx-grid"), axis: g("--gx-axis"), gain: g("--gx-gain"), loss: g("--gx-loss"), pos: g("--gx-pos"), neg: g("--gx-neg"), mid: g("--gx-mid") };
}

type Src = "fin" | "ratios" | "own" | "seg" | "price" | "ixl" | "ixv";
const SRC_OF: Record<string, Src> = { ixval: "ixv", pl: "fin", bs: "fin", cf: "fin", ratio: "ratios", val: "ratios", own: "own", ownnow: "own", seg: "seg", price: "price" };
const PATH: Record<"fin" | "ratios" | "own" | "seg" | "price", string> = { fin: "/financials", ratios: "/ratios", own: "/ownership", seg: "/segments", price: "/price" };

function useBundles(view: View, count: number, plan: Plan) {
  const need = useMemo(() => { const m = new Map<string, Set<Src>>(); view.cells.slice(0, count).forEach((c) => c.series.forEach((s) => { const mt = BY_ID[s.m]; if (!mt || unsupportedWhy(s.s, mt)) return;
    const ix = isIndexSym(s.s), src: Src = ix && mt.id === "price" ? "ixl" : SRC_OF[mt.src];
    if (src === "ixv" && plan !== "gold") return;   // the index valuation history is a Gold tool: not even asked for
    const set = m.get(s.s) ?? new Set<Src>(); set.add(src); if (c.chart === "candlestick" && !ix) set.add("price"); m.set(s.s, set); })); return m; }, [view.cells, count, plan]);
  const jobs = useMemo(() => [...need].flatMap(([sym, set]) => [...set].map((src) => ({ sym, src }))), [need]);
  const qs = useQueries({ queries: jobs.map(({ sym, src }) => {
    const ix = src === "ixl" || src === "ixv";
    const path = src === "ixl" ? "/history?years=5" : src === "ixv" ? "/valuation?years=5" : src === "price" ? `/price?range=${view.from ? "MAX" : view.range}` : PATH[src as "fin"];
    const url = ix ? `/api/indices/${encodeURIComponent(indexCode(sym))}${path}` : `/api/stocks/${encodeURIComponent(sym)}${path}`;
    return { queryKey: [ix ? "index" : "stock", sym, path], queryFn: () => apiGet<unknown>(url), staleTime: ix ? 300_000 : 60_000,
      retry: (n: number, e: ApiError) => (e.status === 202 ? n < 100 : e.status === 429 ? n < 8 : e.status >= 500 && n < 2),
      retryDelay: (_: number, e: ApiError) => (e.status === 202 ? (e.body.retryAfter || 3) * 1000 : 1500) };
  }) });
  const bundles = new Map<string, { b: Bundle; st: Partial<Record<Src, "loading" | "ok" | "error" | "locked">>; err?: string }>();
  jobs.forEach((j, i) => {
    const q = qs[i], e = bundles.get(j.sym) ?? { b: {}, st: {} };
    e.st[j.src] = q.isPending ? "loading" : q.isError ? ((q.error as ApiError)?.status === 403 ? "locked" : "error") : "ok";
    if (q.data) (e.b as Record<string, unknown>)[j.src] = q.data;
    if (q.isError) e.err = (q.error as ApiError)?.status === 404 ? (isIndexSym(j.sym) ? "No history for this index." : "No data for this company in this build.") : "Could not load this company's data.";
    bundles.set(j.sym, e);
  });
  return bundles;
}

const RANK: Record<Plan, number> = { basic: 0, silver: 1, gold: 2 };
type RS = { sp: SeriesSpec; mt: Metric; ex: Extracted; label: string; color: string; sym: string; err?: string };
const name = (rows: [string, string][] | undefined, s: string) => rows?.find((r) => r[0] === s)?.[1] ?? s;

const PANEL_KEY = "finlit-gx-panel";
/** Task #164: open or shut chart n's markup toolbar without touching the others. */
/** Task #660 T (18-g1): why Index to 100 is off for this chart, said under the buttons (null when it is on). */
export const indexWhy = (chart: ChartKind, ratioUnits: boolean): string | null =>
  ["scatter", "heatmap"].includes(chart) ? `Index to 100 is for lines over time, not a ${CHART_LABEL[chart].toLowerCase()}.` : ratioUnits ? "Index to 100 needs amounts, not ratios." : null;
export const toggleDraw = (open: number[], n: number, on: boolean): number[] => (on ? (open.includes(n) ? open : [...open, n].sort((a, b) => a - b)) : open.filter((x) => x !== n));
/** When chart n is removed, its toolbar goes and the charts after it move up one place, keeping theirs. */
export const shiftDraw = (open: number[], n: number): number[] => open.filter((x) => x !== n).map((x) => (x > n ? x - 1 : x));

function Cell({ i, cell, view, bundles, active, onActive, onChange, onDrop, onRemove, onZoom, zoomed, plan, c, drawing, onDraw }: { i: number; cell: CellSpec; view: View; bundles: ReturnType<typeof useBundles>; active: boolean; onActive: () => void; onChange: (n: CellSpec) => void; onDrop: (m: string) => void; onRemove: () => void; onZoom: () => void; zoomed: boolean; plan: Plan; c: Colors; drawing: boolean; onDraw: (open: boolean) => void }) {
  const { ref, w } = useWidth();
  const { upgrade } = useUI();
  const lim = graphLimits(plan);
  const multi = new Set(cell.series.map((s) => s.s)).size > 1;
  const rs: RS[] = cell.series.map((sp, k) => {
    const mt = metricFor(sp.s, BY_ID[sp.m]), bd = bundles.get(sp.s), ix = isIndexSym(sp.s), sname = ix ? indexCode(sp.s) : sp.s;
    const src: Src = ix && mt.id === "price" ? "ixl" : SRC_OF[mt.src], st = bd?.st[src];
    let ex = unsupportedWhy(sp.s, mt) ? { status: "unsupported" as const, pts: [], note: unsupportedWhy(sp.s, mt)! } : extract(mt, bd?.b ?? {}, view.basis, plan, st !== "loading");
    if (st === "error") ex = { status: "error", pts: [] };
    if (st === "locked" || (src === "ixv" && RANK[plan] < RANK[mt.tier])) ex = { status: "locked", pts: [] };
    return { sp, mt, ex: { ...ex, pts: mt.grain === "composition" ? ex.pts : windowPts(ex.pts, view.range, view.from) }, label: multi ? `${sname} · ${capFirst(mt.label)}` : mt.label, color: c.s[k % 8], sym: sp.s, err: bd?.err };
  });
  const bad = rs.find((r) => r.ex.status !== "ok");
  const ok = rs.filter((r) => r.ex.status === "ok");
  const comp = ok.some((r) => r.mt.grain === "composition");
  const facts: CellFacts = { n: ok.length, comp, mixedComp: comp && ok.some((r) => r.mt.grain !== "composition"), units: ok.map((r) => r.mt.unit), ratioUnits: ok.some((r) => r.mt.kind === "ratio"), maxPts: Math.max(0, ...ok.map((r) => r.ex.pts.length)), ohlc: ok.length === 1 && !!ok[0].ex.ohlc, priceOnly1: ok.length === 1 && ok[0].mt.id === "price", companies: new Set(ok.map((r) => r.sym)).size };
  const chk = chartCheck(cell.chart, facts, plan);
  const tfDefault = ["scatter", "heatmap"].includes(cell.chart) && ok.length > 0 && ok.every((r) => r.mt.grain === "price") ? "change" : "values";
  const tf = cell.tf ?? tfDefault;
  const idxWhy = indexWhy(cell.chart, facts.ratioUnits);
  const asSet = (patch: Partial<CellSpec>) => onChange({ ...cell, ...patch });
  const title = rs.length === 0 ? `Chart ${i + 1}` : rs.length <= 2 ? rs.map((r) => r.label).join(" and ") : `${rs[0].label} and ${rs.length - 1} more`;

  // series for time charts, after the chosen transformation
  const ps: PS[] = ok.filter((r) => r.mt.grain !== "composition").flatMap((r): PS[] => {
    let pts = r.ex.pts, unit: UnitId = r.mt.unit;
    if (tf === "index") { const rb = rebase(pts); if (!rb || r.mt.kind === "ratio") return []; pts = rb; unit = "idx"; }
    else if (tf === "change" && ["line", "area", "column", "combo"].includes(cell.chart)) { const ch = changes(pts.map((p) => p.v), r.mt.kind); pts = pts.map((p, k) => ({ ...p, v: ch[k] })); unit = r.mt.kind === "amount" ? "pct" : r.mt.unit; }
    return [{ key: r.sp.s + r.sp.m, label: r.label, unit, pts, color: r.color, as: r.mt.grain === "price" ? "line" : (r.sp.as ?? "bar"), periodic: r.mt.grain === "periodic" }];
  });
  const comboPs = ps.map((p, k) => ({ ...p, as: cell.chart === "combo" ? (rs[k]?.sp.as ?? (k === 0 && p.periodic ? "bar" : "line")) : p.as })) as PS[];
  const align = useMemo(() => (["scatter", "heatmap"].includes(cell.chart) && ok.length ? alignSeries(ok.filter((r) => r.mt.grain !== "composition").map((r) => ({ pts: r.ex.pts, grain: r.mt.grain as "price" | "periodic" })), view.basis) : null), [cell.chart, ok.map((r) => r.sp.s + r.sp.m + r.ex.pts.length).join("|"), view.basis]);
  const tfCols = align ? align.cols.map((col, k) => (tf === "change" ? changes(col, ok[k].mt.kind) : col)) : [];
  const units = (k: number): UnitId => (tf === "change" && ok[k]?.mt.kind === "amount" ? "pct" : ok[k]?.mt.unit);

  let body: React.ReactNode = null;
  if (rs.length === 0) body = <div className="gx-empty"><Icon name="line" /><b>Drop a metric here</b><span>Tick a measure in the list; it is added to the chart you have selected.</span></div>;
  else if (bad && ok.length === 0) body = <div className="gx-note"><b>{bad.ex.status === "loading" ? "Loading…" : bad.ex.status === "locked" ? `${bad.mt.label} is part of ${partOf(bad.mt.tier)}.` : bad.ex.status === "unsupported" ? `${bad.mt.label} is not available for ${isIndexSym(bad.sym) ? "an index" : "a company"}. ${bad.ex.note ?? ""}` : bad.ex.status === "noperiod" ? `${bad.mt.label} is reported once a year. Switch to Annual to see it.` : bad.ex.status === "error" ? bad.err ?? "Could not load the data." : `No ${bad.mt.label} figures for ${isIndexSym(bad.sym) ? indexCode(bad.sym) : bad.sym}.`}</b>{bad.ex.status === "locked" && <button className="btn" onClick={() => upgrade(bad.mt.tier, `${bad.mt.label} history`)}>Unlock</button>}</div>;
  else if (!chk.ok) body = <div className="gx-note"><b>{CHART_LABEL[cell.chart]} does not fit this data</b><span>{chk.why}.</span><button className="btn ghost" onClick={() => asSet({ chart: comp ? "pie" : "line" })}>Show as {comp ? "pie" : "line"}</button></div>;
  else if (w > 0) {
    const k = cell.chart;
    if (k === "pie" || (comp && k === "bar")) { const r = ok[0]; const cats = r.ex.cats ?? []; body = k === "pie" ? <Pie cats={cats} unit={r.mt.unit} c={c} w={w} /> : <HBars rows={cats.map((x, n) => ({ key: x.name, label: x.name, v: x.value, color: c.s[n % 8], note: x.note }))} unit={r.mt.unit} c={c} w={w} />; }
    else if (k === "bar") body = <HBars rows={ok.map((r) => { const l = [...r.ex.pts].reverse().find((p) => p.v != null); return l ? { key: r.sp.s + r.sp.m, label: `${r.label} (${l.l ?? l.t})`, v: l.v as number, color: r.color } : null; }).filter(Boolean) as never} unit={ok[0].mt.unit} c={c} w={w} />;
    else if (k === "candlestick") body = <Candles pts={ok[0].ex.pts} c={c} w={w} />;
    else if (k === "scatter" && align) {
      const xi = Math.min(cell.x ?? 0, ok.length - 1), yi = Math.min(cell.y ?? 1, ok.length - 1), xs: number[] = [], ys: number[] = [], lb: string[] = [];
      align.dates.forEach((_, n) => { const a = tfCols[xi][n], b = tfCols[yi][n]; if (a != null && b != null) { xs.push(a); ys.push(b); lb.push(align.labels[n]); } });
      const pr = pearson(tfCols[xi], tfCols[yi]);
      body = xi === yi ? <div className="gx-note"><b>Pick two different series for X and Y.</b></div> : xs.length < 2 ? <div className="gx-note"><b>Not enough overlapping periods.</b><span>{pr.why}</span></div> : <>
        <Scatter xs={xs} ys={ys} labels={lb} xl={ok[xi].label} yl={ok[yi].label} xu={units(xi)} yu={units(yi)} r={pr.r} c={c} w={w} />
        <ChartInference inference={chartInference({ kind: "series", n: pr.n, r: pr.r, p: pFromR(pr.r, pr.n), xName: ok[xi].label, yName: ok[yi].label, who: view.basis === "annual" ? "years" : "periods" })} id="gx-inf" />
        <p className="gx-r">{pr.r != null ? <><b>Pearson r = {pr.r.toFixed(2).replace("-", "−")}</b> ({strength(pr.r)}) over {pr.n} {view.basis === "annual" ? "years" : "periods"}. </> : <>{pr.why} </>}{pr.r != null && pr.n < 6 && "Few points: treat it as a hint. "}{tf === "values" && pr.r != null && Math.abs(pr.r) > 0.8 && "Two rising series correlate even when unrelated; try “Period change”. "}Correlation shows that two measures moved together, not that one causes the other.{align.maxGap > 31 && ` Period ends differ by up to ${align.maxGap} days.`}</p></>;
    } else if (k === "heatmap" && align) {
      const mode = cell.mode ?? (ok.length > 1 ? "corr" : "grid");
      const labels = ok.map((r) => r.label);
      if (mode === "corr" && ok.length < 2) body = <div className="gx-note"><b>A correlation matrix needs two or more series.</b></div>;
      else if (mode === "grid" && align.dates.length > 24) body = <div className="gx-note"><b>Too many periods for a grid ({align.dates.length}).</b><span>Use Annual or Quarterly with a shorter range, or add a statement measure.</span></div>;
      else body = <><Heat mode={mode} labels={labels} matrix={mode === "corr" ? corrMatrix(tfCols) : undefined} grid={tfCols} cols={align.labels} units={ok.map((_, n) => units(n))} c={c} w={w} />
        {mode === "corr" && <p className="gx-r">Pearson r between each pair, using only the {align.dates.length} dates both have. Blue: move together. Red: move opposite. Not a cause.</p>}</>;
    } else if (ps.length) body = <TimeChart kind={k as "line"} series={k === "combo" ? comboPs : ps} c={c} w={w} />;
    else body = <div className="gx-note"><b>Nothing to draw.</b><span>Index to 100 needs a positive starting value and an amount, not a ratio.</span></div>;
  }
  const dualNote = ps.length > 1 && new Set(ps.map((p) => p.unit)).size === 2 && ["line", "area", "column", "combo"].includes(cell.chart);
  const csvOnly = ps.length > 0;

  // the plain-words reading under every chart (the scatter writes its own, above)
  const k0 = cell.chart;
  const reading = !chk.ok || ok.length === 0 || k0 === "scatter" ? null
    : k0 === "pie" || (comp && k0 === "bar") ? readBreakdown(ok[0].label, (ok[0].ex.cats ?? []).map((x) => ({ name: x.name, value: x.value })))
    : k0 === "bar" ? readBars(ok.map((r) => { const l = [...r.ex.pts].reverse().find((p) => p.v != null); return l ? { label: r.label, v: l.v as number } : null; }).filter(Boolean) as { label: string; v: number }[], ok[0].mt.unit)
    : k0 === "candlestick" ? readCandles(ok[0].ex.pts)
    : k0 === "heatmap" ? ((cell.mode ?? (ok.length > 1 ? "corr" : "grid")) === "corr" && align && ok.length > 1 ? (() => { const m = corrMatrix(tfCols); return readCorrelationMatrix(ok.map((r) => r.label), m.r, m.n); })() : null)
    : ps.length ? readTimeSeries(ps.map((p) => ({ label: p.label, unit: p.unit, pts: p.pts })), view.basis, { change: tf === "change" }) : null;

  // Drawings are kept per what the chart shows (so a saved view finds them again). Task #117: when a measure leaves the chart, or the chart is removed, its
  // drawing goes with it; before, ticking the same measure again brought the old drawing back. A change of range or chart type keeps them.
  const drawId = "gx:" + viewId(JSON.stringify([cell.chart, tf, cell.x, cell.y, cell.mode, view.range, view.from, view.basis, cell.series.map((x) => [x.s, x.m, x.as])]));
  const seriesKeys = cell.series.map((x) => `${x.s}|${x.m}|${x.as ?? ""}`);
  const prevDraw = useRef({ id: drawId, keys: seriesKeys });
  const drawable = w > 0 && ok.length > 0 && chk.ok && (ps.length > 0 || !!align || comp || cell.chart === "candlestick" || cell.chart === "bar");
  const [marks, setMarks] = useState(0);                                     // drawings on this chart, for the pencil's badge
  useEffect(() => {
    const p = prevDraw.current;
    if (p.id !== drawId && p.keys.some((k) => !seriesKeys.includes(k))) clearShapes(p.id);   // a series was taken off this chart
    prevDraw.current = { id: drawId, keys: seriesKeys };
  }, [drawId]); // eslint-disable-line react-hooks/exhaustive-deps

  return (
    <section className={"gx-cell" + (active ? " on" : "") + (zoomed ? " gx-zoomed" : "")} onClick={onActive} onDragOver={(e) => e.preventDefault()} onDrop={(e) => { e.preventDefault(); const m = e.dataTransfer.getData("text/plain"); if (BY_ID[m]) onDrop(m); }} aria-label={`Chart ${i + 1}: ${title}`}>
      <header><h3 title={title}>{title}</h3>
        <select aria-label={`Chart ${i + 1} type`} value={cell.chart} onChange={(e) => { const v = e.target.value as ChartKind; if (!lim.charts.includes(v)) upgrade(chartTier(v), `The ${CHART_LABEL[v]} chart`); else asSet({ chart: v }); }}>
          {CHARTS.map((k) => { const r = chartCheck(k, facts, plan); return <option key={k} value={k} disabled={!r.ok && k !== cell.chart && !!r.why && r.why !== "Not in your plan"}>{CHART_LABEL[k]}{!r.ok && r.why ? ` — ${r.why}` : ""}</option>; })}
        </select>
        {drawable && <DrawToggle open={drawing} count={marks} onToggle={() => { onActive(); onDraw(!drawing); }} className="gx-x gx-draw" />}{/* task #124: the pencil in the chart's top-right controls */}
        <button className="gx-x gx-zoom" aria-label={zoomed ? `Restore chart ${i + 1}` : `Enlarge chart ${i + 1}`} aria-pressed={zoomed} title={zoomed ? "Back to the grid (Esc)" : "Enlarge this chart"} onClick={(e) => { e.stopPropagation(); onZoom(); }}><ZoomGlyph zoomed={zoomed} /></button>
        <button className="gx-x" aria-label={`Remove chart ${i + 1}`} title="Remove this chart" onClick={(e) => { e.stopPropagation(); clearShapes(drawId); onRemove(); }}>×</button></header>
      <div ref={ref} className="gx-body"><DrawLayer id={drawId} enabled={drawable} open={drawing} onOpenChange={onDraw} onCount={setMarks}>{body}</DrawLayer></div>
      {/* task #660 (27 Dec 2026, B10): the chart first, its settings under it */}
      <div className="gx-set">
      <div className="gx-legend">{rs.map((r, n) => <span key={r.sp.s + r.sp.m} className="gx-chip"><i style={{ background: r.color }} />{r.label} <small>{UNITS[r.mt.unit].label}</small>
        {cell.chart === "combo" && r.mt.grain !== "price" && <button className="gx-mini" title="Switch between bars and line" onClick={() => onChange({ ...cell, series: cell.series.map((s, m) => (m === n ? { ...s, as: (s.as ?? (n === 0 ? "bar" : "line")) === "bar" ? "line" : "bar" } : s)) })}>{(r.sp.as ?? (n === 0 ? "bar" : "line")) === "bar" ? "bars" : "line"}</button>}
        {r.ex.status !== "ok" && <em title={r.ex.status}>{r.ex.status === "loading" ? "loading" : r.ex.status === "locked" ? "plan" : r.ex.status === "noperiod" ? "annual only" : r.ex.status === "unsupported" ? "n/a" : "no data"}</em>}
        <button aria-label={`Remove ${r.label}`} onClick={(e) => { e.stopPropagation(); onChange({ ...cell, series: cell.series.filter((_, m) => m !== n) }); }}>×</button></span>)}</div>
      {cell.chart === "scatter" && ok.length >= 2 && <div className="gx-xy"><label>X <select value={Math.min(cell.x ?? 0, ok.length - 1)} onChange={(e) => asSet({ x: +e.target.value })}>{ok.map((r, n) => <option key={n} value={n}>{r.label}</option>)}</select></label><label>Y <select value={Math.min(cell.y ?? 1, ok.length - 1)} onChange={(e) => asSet({ y: +e.target.value })}>{ok.map((r, n) => <option key={n} value={n}>{r.label}</option>)}</select></label></div>}
      {cell.chart === "heatmap" && ok.length >= 1 && <div className="gx-seg" role="group" aria-label="Heatmap kind">{(["corr", "grid"] as const).map((m) => <button key={m} aria-pressed={(cell.mode ?? (ok.length > 1 ? "corr" : "grid")) === m} onClick={() => asSet({ mode: m })}>{m === "corr" ? "Correlation" : "Period × measure"}</button>)}</div>}
      {ok.length > 0 && !comp && !["candlestick", "bar"].includes(cell.chart) && <div className="gx-tfrow"><div className="gx-seg" role="group" aria-label="Values or changes">{([["values", "Values"], ["change", "Period change"], ["index", "Index to 100"]] as const).map(([v, l]) => <button key={v} aria-pressed={tf === v} disabled={v === "index" && !!idxWhy} aria-describedby={v === "index" && idxWhy ? `gx-tfw-${i}` : undefined} onClick={() => asSet({ tf: v })}>{l}</button>)}</div>
        {/* task #660 T (18-i2, 18-g1): one (i) for the three ways of drawing, and why Index to 100 waits, in view (it was disabled with no reason) */}
        <Info g={TF_HELP} />{idxWhy && <small className="gx-why" id={`gx-tfw-${i}`}>{idxWhy}</small>}</div>}
      </div>
      {dualNote && <p className="gx-r">Two units, so two axes: {[...new Set(ps.map((p) => p.unit))].map((u, n) => `${n ? "right" : "left"} ${UNITS[u].label}`).join(", ")}. Compare shapes, not heights.</p>}
      {csvOnly && ps.some((p) => p.pts.filter((x) => x.v != null).length < 3) && !["scatter", "heatmap"].includes(cell.chart) && <p className="gx-r faint">Few points in this window; widen the range or switch to Quarterly.</p>}
      <ChartReading id={"gx-rd-" + i} reading={reading} topic={topicOfChart(cell.chart, { matrix: (cell.mode ?? (ok.length > 1 ? "corr" : "grid")) === "corr" })} />
    </section>
  );
}

export function GraphStudio() {
  useDocTitle("Chart builder", "Put several graphs side by side: choose companies and measures, pick a chart type for each, and compare patterns and correlation.");
  const { user } = useAuth();
  const { plan, toast, upgrade } = useUI();
  const theme = useThemeKey();
  const lim = graphLimits(plan);
  const [sp, setSp] = useSearchParams();
  const [view, setView] = useState<View>(() => decodeView(sp.get("g"), plan) ?? defaultView(sp.get("c")?.split(",")[0]?.toUpperCase().match(/^[A-Z0-9&_.-]{1,24}$/)?.[0] ?? "RELIANCE"));
  const [companies, setCompanies] = useState<string[]>(() => [...new Set(view.cells.flatMap((c) => c.series.map((s) => s.s)))].slice(0, 6));
  // task #660 T (18-i1): each measure's (i) carries the company report's own text (the ratios glossary, read for the first company that is not an index)
  const gsym = companies.find((c) => !isIndexSym(c)) ?? "";
  const gq = useSection<Ratios>(gsym, "ratios", !!gsym);
  const helpOf = (m: Metric): Glossary | null => { const g = gq.data?.glossary?.[m.key] ?? gq.data?.glossary?.[m.id]; return g?.what ? { ...g, key: "gx." + m.id, label: m.label } : m.hint ? { key: "gx." + m.id, label: m.label, what: m.hint } : null; };
  const [more, setMore] = useState(false);                             // the second row: from year, save a view, copy link, PNG and CSV
  const [drawCells, setDrawCells] = useState<number[]>([]);          // task #164: every chart keeps its own markup toolbar open or shut (was one at a time, task #124)
  const [zoom, setZoom] = useState<number | null>(null), [active, setActive] = useState(0), [tab, setTab] = useState<"list" | "drag">("list"), [group, setGroup] = useState("popular"), [q, setQ] = useState(""), [cq, setCq] = useState("");
  const [panel, setPanelState] = useState(() => { if (typeof window === "undefined") return true; if (window.innerWidth < 900) return false; try { return localStorage.getItem(PANEL_KEY) !== "shut"; } catch { return true; } });
  const setPanel = (open: boolean) => { setPanelState(open); if (typeof window !== "undefined" && window.innerWidth >= 900) { try { localStorage.setItem(PANEL_KEY, open ? "open" : "shut"); } catch { /* private mode */ } } };   // task #164: the desktop choice is remembered
  const sf = useIndexFilter(true), idx = sf.idx;
  const feed = useIndices(true);
  const rows = useMemo(() => [...((idx.data?.rows as [string, string][] | undefined) ?? []), ...(feed.data?.items ?? []).map((x): [string, string] => [IDX + x.code, x.name])], [idx.data, feed.data]);
  const colors = useMemo(readColors, [theme]); // eslint-disable-line react-hooks/exhaustive-deps
  const count = Math.min(cellCount(view.layout), lim.cells);
  const bundles = useBundles(view, count, plan);
  const gridRef = useRef<HTMLDivElement>(null);
  const [views, setViews] = useState<Record<string, View>>(readLocal), [vname, setVname] = useState("");
  const clamp = (v: View) => sanitize(v, plan);

  useEffect(() => { // keep the address current so "Copy link" always shares what is on screen
    const t = window.setTimeout(() => setSp({ g: encodeView({ ...view, cells: view.cells.slice(0, count) }) }, { replace: true }), 400);
    return () => window.clearTimeout(t);
  }, [view, count, setSp]);
  useEffect(() => { // signed-in members keep views on the server; visitors keep them in this browser
    if (DEMO || !user) { setViews(readLocal()); return; }
    apiGet<{ views: { name: string; config: View }[] }>("/api/me/graph-views").then((r) => setViews(Object.fromEntries(r.views.map((x) => [x.name, clamp(x.config)])))).catch(() => setViews(readLocal()));
  }, [user?.id]); // eslint-disable-line react-hooks/exhaustive-deps

  const set = (n: View) => setView(n);
  const setCell = (i: number, c: CellSpec) => { const cells = [...view.cells]; while (cells.length <= i) cells.push({ chart: "line", series: [] }); cells[i] = c; set({ ...view, cells }); };
  const cellOf = (i: number): CellSpec => view.cells[i] ?? { chart: "line", series: [] };
  const addTo = (i: number, mid: string, only?: string, base: View = view) => {
    const mt = BY_ID[mid], cell = base.cells[i] ?? { chart: "line" as const, series: [] }; if (!mt) return;
    const syms = only ? [only] : companies.length ? companies : ["RELIANCE"];
    const isComp = mt.grain === "composition", hasComp = cell.series.some((s) => BY_ID[s.m]?.grain === "composition");
    if ((isComp && cell.series.length && !hasComp) || (!isComp && hasComp)) { toast("A breakdown (pie) can't share a chart with time series. Use another chart."); return; }
    let series = isComp ? [] : [...cell.series], added = 0;
    for (const s of isComp ? syms.slice(0, 1) : syms) { const why = unsupportedWhy(s, mt); if (why) { toast(`${mt.label} for ${isIndexSym(s) ? name(rows, s) : s}: ${why}`); continue; } if (isComp && isIndexSym(s)) { toast("Breakdowns are for companies."); continue; } if (series.some((x) => x.s === s && x.m === mid)) continue; if (series.length >= lim.series) { toast(`Your plan allows ${lim.series} series per chart.`); break; } series.push({ s, m: mid }); added++; }
    if (!added && !isComp) return;
    const cells = [...base.cells]; while (cells.length <= i) cells.push({ chart: "line", series: [] });
    cells[i] = { ...cell, series, chart: isComp ? "pie" : cell.chart === "pie" ? "line" : cell.chart, x: undefined, y: undefined };
    set({ ...base, cells });
    return true;
  };
  /** One measure per chart (tasks #114 and #163), however a measure is added: on chart `i` when it is empty or shows only this measure, otherwise on a
   *  chart of its own (the first empty one, or one more), so measures in different units never share a chart and the charts already drawn stay as they are.
   *  `say`: a drop or a row's Add menu names the chart the measure went to, because it is not the one the person aimed at. */
  const place = (i: number, mid: string, only?: string, say = false) => {
    const to = placeFor(view, i, mid, Math.min(MAX_CHARTS, lim.cells));
    if (!to) { toast(`${MAX_CHARTS} charts is the most a view can hold. Remove one to add another.`); return; }
    if (!to.own) { addTo(i, mid, only); return; }
    if (addTo(to.index, mid, only, { ...view, layout: to.layout })) {
      setActive(to.index);
      if (say) toast(`${BY_ID[mid]?.label ?? "This measure"} has a chart of its own (Chart ${to.index + 1}): one measure per chart, so measures in different units are never mixed.`);
    }
  };
  /** A row's Add menu, "An empty chart": the first empty chart, or one more. */
  const placeNew = (mid: string) => {
    const free = nextFreeCell(view, Math.min(MAX_CHARTS, lim.cells));
    if (!free) { toast(`${MAX_CHARTS} charts is the most a view can hold. Remove one to add another.`); return; }
    if (addTo(free.index, mid, undefined, { ...view, layout: free.layout })) setActive(free.index);
  };
  /** Ticking in the list (task #114): unticking removes the measure from the chart picked; ticking places it as above. */
  const toggle = (mid: string) => {
    const cell = cellOf(active); const has = cell.series.some((s) => s.m === mid);
    if (has) { setCell(active, { ...cell, series: cell.series.filter((s) => s.m !== mid) }); return; }
    place(active, mid);
  };
  /** What a chart shows, for the rows' Add menus: its measure ("empty" when it has none), so it is clear where a measure will land (task #163). */
  const chartHolds = (n: number) => { const ms = [...new Set(cellOf(n).series.map((x) => BY_ID[x.m]?.label).filter(Boolean))]; return ms.length ? ms.join(", ") : "empty"; };
  const nCo = (l: string[]) => l.filter((x) => !isIndexSym(x)).length;
  const addCompany = (s: string) => { if (companies.includes(s)) return; if (!isIndexSym(s) && nCo(companies) >= lim.companies) { upgrade(plan === "basic" ? "silver" : "gold", `Comparing more than ${lim.companies} companies`); return; } setCompanies([...companies, s]); setCq("");
    // the new company joins every chart: each measure already drawn gets a line for it (breakdown charts stay with one company; the plan's series limit and unsupported measures are respected)
    let changed = false;
    const cells = view.cells.map((c) => {
      const series = [...c.series];
      for (const m of [...new Set(c.series.map((x) => x.m))]) {
        const mt = BY_ID[m]; if (!mt || mt.grain === "composition" || unsupportedWhy(s, mt) || series.some((x) => x.s === s && x.m === m)) continue;
        if (series.length >= lim.series) break;
        series.push({ s, m }); changed = true;
      }
      return series.length === c.series.length ? c : { ...c, series };
    });
    if (changed) set({ ...view, cells });
  };
  const removeCompany = (s: string) => { const left = companies.filter((x) => x !== s); setCompanies(left); set({ ...view, cells: view.cells.map((c) => ({ ...c, series: c.series.filter((x) => x.s !== s) })) }); };
  const searchRows = useMemo(() => (sf.on ? (sf.rows as unknown as [string, string][]) : idx.data?.was ? rows.filter((r) => !idx.data!.was![r[0]]) : rows), [sf.on, sf.rows, rows, idx.data]);   // with a filter on, indices (no sector or size) drop out
  const hits = useMemo(() => { const n = cq.trim().toLowerCase(); if (n.length < 1) return sf.on ? searchRows.slice(0, 8) : []; const f = searchRows.filter((r) => r[0].toLowerCase().startsWith(n) || r[1].toLowerCase().includes(n)), ixs = f.filter((r) => isIndexSym(r[0])).slice(0, 3); return [...f.filter((r) => !isIndexSym(r[0])).slice(0, 8 - ixs.length), ...ixs]; }, [cq, searchRows, sf.on]);
  /** "×" on a chart removes it: the charts after it move up, and the layout steps down when one with exactly one chart fewer exists (otherwise the grid keeps its shape and ends with an empty chart). The only chart left is cleared, not removed. */
  const removeCell = (i: number) => {
    setZoom(null);
    const v = withoutCell(view, i);
    set(v);
    setActive((a) => Math.max(0, Math.min(a > i ? a - 1 : a, cellCount(v.layout) - 1)));
  };
  /** "+ Add chart" steps to the next larger layout (plan limits and the upgrade prompt apply as for the layout buttons) and selects the new chart. */
  const addChart = () => {
    const n = cellCount(view.layout), next = layoutAbove(view.layout);
    if (!next || n >= MAX_CHARTS) { toast(`${MAX_CHARTS} charts is the most a view can hold. Remove one to add another.`); return; }
    if (cellCount(next) > lim.cells) { upgrade(plan === "basic" ? "silver" : "gold", `Layouts with ${cellCount(next)} charts`); return; }
    set({ ...view, layout: next });
    setActive(n);
  };
  useEffect(() => { if (zoom === null) return; const k = (e: KeyboardEvent) => { if (e.key === "Escape") setZoom(null); }; window.addEventListener("keydown", k); return () => window.removeEventListener("keydown", k); }, [zoom]);
  const setLayout = (l: string) => { if (cellCount(l) > lim.cells) { upgrade(plan === "basic" ? "silver" : "gold", `Layouts with ${cellCount(l)} charts`); return; } set({ ...view, layout: l }); };

  const save = async () => {
    const nm = vname.trim(); if (!nm) { toast("Give the view a name first."); return; }
    const v = clamp({ ...view, cells: view.cells.slice(0, count) });
    if (!DEMO && user) { try { await apiSend("PUT", `/api/me/graph-views/${encodeURIComponent(nm)}`, { config: v }); setViews({ ...views, [nm]: v }); toast(`Saved “${nm}” to your account.`); setVname(""); return; } catch (e) { if (e instanceof ApiError && e.status === 403) { toast(e.body.detail || "Your plan's limit for saved views is reached."); return; } toast("Could not reach your account; saved in this browser instead."); } }
    if (Object.keys(views).length >= lim.views && !(nm in views)) { toast(`Your plan keeps ${lim.views} saved views.`); return; }
    const next = { ...readLocal(), [nm]: v }; writeLocal(next); setViews(next); setVname(""); toast(`Saved “${nm}” in this browser.`);
  };
  const load = (nm: string) => { const v = views[nm]; if (!v) return; set(clamp(v)); setCompanies([...new Set(v.cells.flatMap((c) => c.series.map((s) => s.s)))]); toast(`Loaded “${nm}”.`); };
  const del = async (nm: string) => { if (!DEMO && user) { try { await apiSend("DELETE", `/api/me/graph-views/${encodeURIComponent(nm)}`); } catch { return; } } else writeLocal(Object.fromEntries(Object.entries(readLocal()).filter(([k]) => k !== nm))); const { [nm]: _, ...rest } = views; setViews(rest); };
  const copy = () => { const u = `${location.origin}${location.pathname}?g=${encodeView({ ...view, cells: view.cells.slice(0, count) })}`; navigator.clipboard?.writeText(u).then(() => toast("Link to this view copied."), () => toast(u)); };

  const download = (blob: Blob, file: string) => { const a = document.createElement("a"); a.href = URL.createObjectURL(blob); a.download = file; a.click(); setTimeout(() => URL.revokeObjectURL(a.href), 2000); };
  const exportCsv = () => {
    const out = [csvRow(["chart", "chart_type", "company", "measure", "unit", "period_or_date", "value"])];
    view.cells.slice(0, count).forEach((cell, i) => cell.series.forEach((s) => { const mt0 = BY_ID[s.m], bd = bundles.get(s.s); if (!mt0 || !bd || unsupportedWhy(s.s, mt0)) return; const mt = metricFor(s.s, mt0); const ex = extract(mt, bd.b, view.basis, plan, true);
      (ex.cats ?? []).forEach((x) => out.push(csvRow([i + 1, cell.chart, s.s, mt.label, UNITS[mt.unit].name, x.name, x.value])));
      windowPts(ex.pts, view.range, view.from).forEach((p) => out.push(csvRow([i + 1, cell.chart, s.s, mt.label, UNITS[mt.unit].name, p.l && mt.grain === "periodic" ? p.l : p.t, p.v]))); }));
    download(new Blob([out.join("\n")], { type: "text/csv" }), "finlit-graphs.csv");
  };
  const exportPng = async () => {
    const cells = [...(gridRef.current?.querySelectorAll<HTMLElement>(".gx-cell") ?? [])]; if (!cells.length) return;
    const cols = LAYOUTS[view.layout].cols, cw = 640, ch = 420, rowsN = Math.ceil(cells.length / cols), cv = document.createElement("canvas"); cv.width = cols * cw; cv.height = rowsN * ch + 36;
    const g = cv.getContext("2d")!; g.fillStyle = colors.surface; g.fillRect(0, 0, cv.width, cv.height); g.font = "12px system-ui, sans-serif"; g.fillStyle = colors.muted; g.fillText("FinLit Graph Studio · Information only, not investment advice", 14, 22);
    for (let n = 0; n < cells.length; n++) {
      const x0 = (n % cols) * cw, y0 = Math.floor(n / cols) * ch + 36, svg = cells[n].querySelector<SVGSVGElement>(".gx-body svg");
      g.fillStyle = colors.text; g.font = "600 16px system-ui, sans-serif"; g.fillText((cells[n].querySelector("h3")?.textContent ?? "").slice(0, 70), x0 + 14, y0 + 20);
      let lx = x0 + 14; g.font = "12px system-ui, sans-serif"; cells[n].querySelectorAll<HTMLElement>(".gx-chip").forEach((chip) => { const dot = chip.querySelector("i")?.style.background ?? "#888", t = (chip.childNodes[1]?.textContent ?? "").trim(); g.fillStyle = dot; g.fillRect(lx, y0 + 34, 14, 3); g.fillStyle = colors.text; g.fillText(t, lx + 20, y0 + 40); lx += 28 + g.measureText(t).width; });
      if (!svg) continue;
      const s = svg.cloneNode(true) as SVGSVGElement; s.setAttribute("xmlns", "http://www.w3.org/2000/svg"); s.setAttribute("font-family", "system-ui, sans-serif");
      const wv = +(svg.getAttribute("width") || 300), hv = +(svg.getAttribute("height") || 300); s.setAttribute("viewBox", `0 0 ${wv} ${hv}`);
      const img = new Image(); await new Promise<void>((res) => { img.onload = () => res(); img.onerror = () => res(); img.src = "data:image/svg+xml;charset=utf-8," + encodeURIComponent(new XMLSerializer().serializeToString(s)); });
      const k = Math.min((cw - 28) / wv, (ch - 56) / hv); g.drawImage(img, x0 + 14, y0 + 50, wv * k, hv * k);
    }
    cv.toBlob((b) => b && download(b, "finlit-graphs.png"));
  };

  const needsLoad = [...bundles.values()].some((b) => Object.values(b.st).includes("loading"));
  const list = metricsIn(group, q), whyOff = (m: Metric) => (companies.length ? (companies.every((s) => unsupportedWhy(s, m)) ? unsupportedWhy(companies[0], m) : null) : null);
  const activeCell = cellOf(active);
  const co = LAYOUTS[view.layout];

  return (
    <>
      <PageHeader wrap plan="free" title="Chart builder" art="chart" links={[{ to: "/graphs/advanced", primary: true }, "/compare", "/research"]}
        description="Put charts side by side to spot patterns: pick companies, measures and a chart type for each." />
      <div className={"wrap gx" + (panel ? "" : " gx-wide")}>
        <aside className={"gx-panel" + (panel ? "" : " gx-shut")} aria-label="Choose companies and measures" id="gx-panel">
          <button className="btn ghost gx-toggle" aria-expanded={panel} onClick={() => setPanel(!panel)}>{panel ? "Hide" : "Choose"} companies and measures</button>
          {/* task #164: on a wide screen an arrow on the panel's edge folds it away so the charts get the full width, and opens it again */}
          <button type="button" className="gx-edge" aria-expanded={panel} aria-controls="gx-panel" title={panel ? "Hide companies and measures (wider charts)" : "Show companies and measures"} onClick={() => setPanel(!panel)}>
            <span aria-hidden="true">{panel ? "‹" : "›"}</span><span className="sr">{panel ? "Hide" : "Show"} companies and measures</span></button>
          <div hidden={!panel}>
            <h2>1. Companies</h2>
            <div className="gx-chips">{companies.map((s) => <span key={s} className="gx-chip">{name(rows, s)}{isIndexSym(s) && <small> Index</small>}<button aria-label={`Remove ${name(rows, s)}`} onClick={() => removeCompany(s)}>×</button></span>)}</div>
            {/* task #631 G1: the count had sat in the placeholder, cut off at "(1/2"; it is its own line, and the placeholder fits */}
            <p className="faint gx-hint" id="gx-co-n">{nCo(companies)} of {lim.companies} companies</p>
            <div className="gx-search sf-host"><label className="sr" htmlFor="gx-co">Add a company or index</label><input id="gx-co" value={cq} onChange={(e) => setCq(e.target.value)} placeholder="Add a company or index" aria-describedby="gx-co-n" autoComplete="off" />
              <SearchFilters variant="panel" className="sf-inline" facets={sf.facets} value={sf.filter} onChange={sf.setFilter} count={sf.count} />
              {sf.on && !hits.length && idx.data && <FilterNote filter={sf.filter} q={cq.trim()} onChange={sf.setFilter} hidden={sf.hidden(cq)} />}
              {hits.length > 0 && <ul role="listbox" aria-label="Companies and indices">{hits.map((r) => <li key={r[0]} role="option" aria-selected={false}><button onClick={() => addCompany(r[0])}>{r[1]} <small>{isIndexSym(r[0]) ? "Index" : r[0]}</small></button></li>)}</ul>}</div>
            <h2>2. Measures</h2>
            <div className="gx-seg" role="tablist" aria-label="How to pick">{([["list", "Choose from list"], ["drag", "Drag & drop"]] as const).map(([k, l]) => <button key={k} role="tab" aria-selected={tab === k} aria-pressed={tab === k} onClick={() => setTab(k)}>{l}</button>)}</div>
            <p className="faint gx-hint">{tab === "list" ? <>Ticks apply to <b>Chart {active + 1}</b> (click a chart to change it).</> : <>Drag a measure onto a chart, or use the Add menu on each row. <b>One measure per chart:</b> a measure dropped on a chart that already shows another gets a chart of its own.</>}</p>
            <label className="sr" htmlFor="gx-q">Search measures</label><input id="gx-q" className="gx-q" type="search" value={q} onChange={(e) => setQ(e.target.value)} placeholder="Search: revenue, P/E, ROE…" />
            {!q && <div className="gx-groups">{GROUPS.map((g) => <button key={g.id} aria-pressed={group === g.id} onClick={() => setGroup(g.id)}>{g.label}</button>)}</div>}
            <ul className="gx-list">{list.map((m) => { const on = activeCell.series.some((s) => s.m === m.id); return (
              <li key={m.id} draggable={!whyOff(m)} className={whyOff(m) ? "off" : undefined} onDragStart={(e) => { e.dataTransfer.setData("text/plain", m.id); e.dataTransfer.effectAllowed = "copy"; }}>
                {tab === "list" ? <label><input type="checkbox" checked={on} disabled={!!whyOff(m)} onChange={() => toggle(m.id)} /><span>{m.label}</span></label> : <><span className="grip" aria-hidden="true">⋮⋮</span><span>{m.label}</span></>}
                {(() => { const g = helpOf(m); return g ? <Info g={g} /> : null; })()}
                {whyOff(m) && <small className="faint">{whyOff(m)}</small>}<small>{UNITS[m.unit].label}{m.tier !== "basic" && <> · {gateTag(m.tier)}</>}</small>
                {tab === "drag" && <select aria-label={`Add ${m.label} to a chart`} disabled={!!whyOff(m)} value="" onChange={(e) => { const v = e.target.value; if (v === "new") { placeNew(m.id); return; } const n = +v; if (v !== "" && !Number.isNaN(n)) place(n, m.id, undefined, true); }}><option value="">Add to…</option>{Array.from({ length: count }, (_, n) => <option key={n} value={n}>Chart {n + 1} · {capFirst(chartHolds(n))}</option>)}<option value="new">An empty chart</option></select>}
              </li>); })}{!list.length && <li className="faint">No measure matches.</li>}</ul>
          </div>
        </aside>
        <div className="gx-main">
          <div className="gx-bar">
            <div className="gx-seg" role="group" aria-label="Time range">{RANGES.map((r) => <button key={r.id} aria-pressed={!view.from && view.range === r.id} onClick={() => set({ ...view, range: r.id, from: undefined })}>{r.label}</button>)}</div>
            <div className="gx-seg" role="group" aria-label="Annual or quarterly">{(["annual", "quarterly"] as const).map((b) => <button key={b} aria-pressed={view.basis === b} onClick={() => set({ ...view, basis: b })}>{b === "annual" ? "Annual" : "Quarterly"}</button>)}</div>
            <div className="gx-seg" role="group" aria-label="Layout">{LAYOUT_BUTTONS.map((l) => <button key={l} aria-pressed={view.layout === l || (l === "2x3" && view.layout === "2x3-5")} aria-label={`Layout ${l.replace("x", " by ")}`} onClick={() => setLayout(l)}>{l.replace("x", "×")}{cellCount(l) > lim.cells && <Icon name="lock" />}</button>)}</div>
            <button className="btn ghost gx-addchart" aria-label="Add a chart" title={count >= MAX_CHARTS ? `${MAX_CHARTS} charts is the most a view can hold. Remove one to add another.` : "Add a chart"} onClick={addChart} disabled={count >= MAX_CHARTS}><span aria-hidden="true">+</span> Add chart</button>
            <span className="gx-count" aria-live="polite" title="Charts in this view">{count}/{MAX_CHARTS}</span>
            {count >= MAX_CHARTS && <span className="gx-max" role="status">You have reached the most charts a view can hold ({MAX_CHARTS}). Remove one to add another.</span>}
            <button type="button" className="btn ghost" aria-expanded={more} aria-controls="gx-more" onClick={() => setMore(!more)}>Save and share <span aria-hidden="true">{more ? "▴" : "▾"}</span></button>
          </div>
          <div id="gx-more" className="gx-more" hidden={!more}>
            <div className="gx-bar">
            <label className="gx-yr">From year <select value={view.from ?? ""} onChange={(e) => set({ ...view, from: e.target.value ? Number(e.target.value) : undefined })}><option value="">Any</option>{Array.from({ length: new Date().getFullYear() - 2009 }, (_, i) => new Date().getFullYear() - i).map((y) => <option key={y} value={y}>{y}</option>)}</select></label>
            <button className="btn ghost" onClick={copy}><Icon name="spark" />Copy link</button>
            <button className="btn ghost" onClick={exportPng}>PNG</button><button className="btn ghost" onClick={exportCsv}>CSV</button>
            </div>
          <div className="gx-bar gx-views">
            <label className="sr" htmlFor="gx-vn">View name</label><input id="gx-vn" value={vname} onChange={(e) => setVname(e.target.value)} maxLength={60} placeholder="Name this view" /><button className="btn ghost" onClick={save}>Save view</button>
            {Object.keys(views).length > 0 && <><label className="sr" htmlFor="gx-vl">Saved views</label><select id="gx-vl" value="" onChange={(e) => e.target.value && load(e.target.value)}><option value="">Load a saved view…</option>{Object.keys(views).map((n) => <option key={n} value={n}>{n}</option>)}</select>
              <select aria-label="Delete a saved view" value="" onChange={(e) => e.target.value && del(e.target.value)}><option value="">Delete…</option>{Object.keys(views).map((n) => <option key={n} value={n}>{n}</option>)}</select></>}
            <span className="faint">{DEMO || !user ? "Views are kept in this browser. Sign in to keep them in your account." : `${Object.keys(views).length}/${lim.views} saved in your account`}</span>
          </div>
          </div>
          {needsLoad && <p className="faint" role="status">Loading company data…</p>}
          {zoom !== null && <div className="gx-backdrop" onClick={() => setZoom(null)} aria-hidden="true" />}
          <div className="gx-grid" ref={gridRef} style={{ "--cols": co.cols } as React.CSSProperties}>
            {Array.from({ length: count }, (_, i) => <Cell key={i} i={i} cell={cellOf(i)} view={view} bundles={bundles} active={active === i} onActive={() => setActive(i)} plan={plan} c={colors}
              drawing={drawCells.includes(i)} onDraw={(o) => setDrawCells((d) => toggleDraw(d, i, o))}
              onRemove={() => { setDrawCells((d) => shiftDraw(d, i)); removeCell(i); }} onZoom={() => setZoom(zoom === i ? null : i)} zoomed={zoom === i} onChange={(n) => setCell(i, n)} onDrop={(m) => (m.includes("@") ? place(i, m.split("@")[0], m.split("@")[1], true) : place(i, m, undefined, true))} />)}
          </div>
          <p className="faint gx-foot">Figures are as reported by each company, in the units shown. Each series covers the chosen range back from its own latest reading. Information only; not advice to buy or sell.</p>
        </div>
      </div>
    </>
  );
}
