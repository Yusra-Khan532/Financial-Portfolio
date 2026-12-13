// Task #616 (pack 07): 07 The market. The chart (TradingView Lightweight Charts with the Advanced screener's settings: candles with wicks, 50 EMA #f59e0b,
// 200 EMA #6366f1, a crosshair readout of open, high, low, close and change, the price line) with Nifty 50 / Sensex · D / W · Candles / Bars / Line ·
// 1M 6M 1Y 3Y 5Y (a range longer than the stored history is off, with the reason), the attribution line, the stats row, the indices table (sorts by
// heading, rows not hoverable) and Breadth with an index picker. Data: the stored daily index history (now with each day's open, high and low) and the
// EMAs worked out from its closes; today's levels from /api/indices; breadth from the screener's universe and NSE's index lists. Describes; never advice.
import { useEffect, useMemo, useRef, useState, type ReactNode } from "react";
import { Link } from "react-router";
import { BarSeries, CandlestickSeries, ColorType, CrosshairMode, LineSeries, LineStyle, createChart, type IChartApi, type MouseEventParams, type Time } from "lightweight-charts";
import { useQuery, keepPreviousData } from "@tanstack/react-query";
import { BAR_SERIES, CANDLE_SERIES } from "../../../charts/candleColours";
import { apiGet, type ApiError } from "../../../lib/api";
import { useIndices } from "../../../lib/indices";
import { useMembers } from "../../../lib/markets";
import { useUIMaybe } from "../../../lib/ui";
import { Icon } from "../../../lib/icons";
import type { Row } from "../../../lib/screener";
import { GROUPS } from "../heatmapLogic";
import { axisPrice } from "../../screener/chartPanelParts";
import { CHART_IX, RANGES, breadth, changeOver, dm, dmy, hasOhlc, inRange, lvl, lvl0, nextSort, pct, rangeOff, sortRows, stats, tableRows, weekly, withEmas,
  type ChartIx, type LevelRow, type MBar, type Range, type TSort } from "../../../lib/fdMarket";
import { Waiting, RetryButton } from "../../LoadState";   // task #660 (SW-28): a wait says when it is slow; a failure offers Retry

type Levels = { code: string; name: string; rows: LevelRow[]; from: string | null; to: string | null };
type Mode = "candles" | "bars" | "line";
type Opt = { ix: ChartIx; w: boolean; mode: Mode; range: Range };
const MIN_BAR_SPACING = 0.05;   // as the Advanced screener chart (ChartPanel): every range fits its whole history
const KEY = "fd-market-v1", EMA50 = "#f59e0b", EMA200 = "#6366f1";
const readOpt = (): Opt => {
  const d: Opt = { ix: "NIF50", w: false, mode: "candles", range: "6M" };
  try { const o = JSON.parse(localStorage.getItem(KEY) || "{}"); return { ix: CHART_IX.some((x) => x.code === o.ix) ? o.ix : d.ix, w: o.w === true, mode: ["candles", "bars", "line"].includes(o.mode) ? o.mode : d.mode, range: RANGES.includes(o.range) ? o.range : d.range }; } catch { return d; }
};
const useHistory = (code: string) => useQuery<Levels, ApiError>({ queryKey: ["index-levels", code, 5], queryFn: () => apiGet<Levels>(`/api/indices/${encodeURIComponent(code)}/history?years=5`),
  staleTime: 600_000, placeholderData: keepPreviousData, retry: (n, e) => e.status >= 500 && n < 1 });
const css = (v: string, fb: string) => { try { return getComputedStyle(document.documentElement).getPropertyValue(v).trim() || fb; } catch { return fb; } };
const cls = (v: number | null | undefined) => (v == null || v === 0 ? undefined : v > 0 ? "fd-up" : "fd-dn");

/** The section's chip ("Close · 11 Dec", or "Live · 11 Dec" while the market is open), the link to every index and the ⋯ menu. */
export function MarketTools({ menu }: { menu: ReactNode }) {
  const idx = useIndices(), [open, setOpen] = useState(false), box = useRef<HTMLDivElement>(null);
  useEffect(() => { if (!open) return; const f = (e: MouseEvent) => { if (!box.current?.contains(e.target as Node)) setOpen(false); }; const k = (e: KeyboardEvent) => { if (e.key === "Escape") setOpen(false); };
    document.addEventListener("mousedown", f); document.addEventListener("keydown", k); return () => { document.removeEventListener("mousedown", f); document.removeEventListener("keydown", k); }; }, [open]);
  const d = idx.data, day = d?.items.find((x) => x.code === "NIF50")?.date ?? d?.asOf ?? null;
  return (
    <div className="fd-m-tools fd-w-tools fd-mk-tools">
      {d && <Link className="fd-go" to="/markets">All {d.items.length} indices →</Link>}
      {day && <span className="fd-asof" title={d?.marketOpen ? "Index levels update every minute while the market is open" : "The last close"}>{d?.marketOpen ? "Live" : "Close"} · {dm(day)}</span>}
      <div className="fd-m-more" ref={box}>
        <button type="button" className="fd-ib" aria-label="More for The market" aria-haspopup="menu" aria-expanded={open} onClick={() => setOpen(!open)}><Icon name="more" size={16} /></button>
        {open && <div className="fd-menu fd-m-menu" role="menu" onClick={() => setOpen(false)}>{menu}</div>}
      </div>
    </div>
  );
}

/** The line under the section's title: the day and what the breadth of all listed companies adds up to. */
export function marketNote(rows: readonly Row[], day: string | null, live = false): string {
  const b = breadth(rows);
  return `${day ? `${live ? "Today so far" : "Last close"} · ${dm(day)} · ` : ""}${b.n ? b.words.replace(/^a /, "") : "Indices, breadth and the Nifty 50 or Sensex chart"}`;
}

function Seg<T extends string>({ label, value, items, onPick }: { label: string; value: T; items: { v: T; l: string; off?: string | null }[]; onPick: (v: T) => void }) {
  return (
    <div className="fd-mk-seg" role="group" aria-label={label}>
      {items.map((x) => <button key={x.v} type="button" aria-pressed={value === x.v} disabled={!!x.off} title={x.off ?? undefined} onClick={() => onPick(x.v)}>{x.l}</button>)}
    </div>
  );
}

type Read = { t: string; o: number | null; h: number | null; l: number | null; c: number; ch: number | null; e50: number | null; e200: number | null };
function Chart({ bars, mode, w, height, onRead }: { bars: MBar[]; mode: Mode; w: boolean; height: number; onRead: (r: Read | null) => void }) {
  const host = useRef<HTMLDivElement>(null), theme = (useUIMaybe()?.theme ?? "light");
  useEffect(() => {
    const el = host.current;
    if (!el || !bars.length) return;
    const pal = { up: css("--gain", "#16a34a"), down: css("--loss", "#dc2626"), text: css("--muted", "#6b7280"), line: css("--border", "#e5e7eb"), strong: css("--border-strong", "#9ca3af") };
    let c: IChartApi;
    try {
      c = createChart(el, {
        autoSize: true,
        layout: { background: { type: ColorType.Solid, color: "transparent" }, textColor: pal.text, attributionLogo: false },
        grid: { vertLines: { visible: false }, horzLines: { visible: false } },
        crosshair: { mode: CrosshairMode.Normal, vertLine: { color: pal.strong, labelBackgroundColor: pal.strong }, horzLine: { color: pal.strong, labelBackgroundColor: pal.strong } },
        rightPriceScale: { borderColor: pal.line },
        timeScale: { borderColor: pal.line, rightOffset: 4, minimumHeight: 28, fixLeftEdge: true, minBarSpacing: MIN_BAR_SPACING },
      });
    } catch { return; }
    const T = (t: string) => t as Time, pf = { priceFormat: { type: "custom" as const, formatter: axisPrice, minMove: 0.01 } };
    if (mode === "line") c.addSeries(LineSeries, { ...pf, color: pal.up, lineWidth: 2, priceLineStyle: LineStyle.Dashed }).setData(bars.map((b) => ({ time: T(b.t), value: b.c })));
    else if (mode === "bars") c.addSeries(BarSeries, { ...pf, ...BAR_SERIES, priceLineStyle: LineStyle.Dashed }).setData(bars.map((b) => ({ time: T(b.t), open: b.o as number, high: b.h as number, low: b.l as number, close: b.c })));
    else c.addSeries(CandlestickSeries, { ...pf, ...CANDLE_SERIES, priceLineStyle: LineStyle.Dashed })
      .setData(bars.map((b) => ({ time: T(b.t), open: b.o as number, high: b.h as number, low: b.l as number, close: b.c })));
    for (const [k, color] of [["e50", EMA50], ["e200", EMA200]] as const) {
      const pts = bars.filter((b) => b[k] != null).map((b) => ({ time: T(b.t), value: b[k] as number }));
      if (pts.length) c.addSeries(LineSeries, { color, lineWidth: 1, priceLineVisible: false, lastValueVisible: false, crosshairMarkerVisible: false }).setData(pts);
    }
    c.timeScale().fitContent();
    const idx = new Map(bars.map((b, i) => [b.t, i]));
    const show = (p: MouseEventParams<Time>) => {
      const i = p.time != null ? idx.get(String(p.time)) : bars.length - 1;
      if (i == null) { onRead(null); return; }
      const b = bars[i], prev = i > 0 ? bars[i - 1].c : null;
      onRead({ t: b.t, o: b.o, h: b.h, l: b.l, c: b.c, ch: prev ? (b.c / prev - 1) * 100 : null, e50: b.e50, e200: b.e200 });
    };
    c.subscribeCrosshairMove(show);
    show({} as MouseEventParams<Time>);
    return () => { c.unsubscribeCrosshairMove(show); c.remove(); };
  }, [bars, mode, w, theme, onRead]);
  return <div className="fd-mk-plot" ref={host} style={{ height }} role="img" aria-label={`${w ? "Weekly" : "Daily"} chart, ${bars.length} ${w ? "weeks" : "days"} from ${bars.length ? dmy(bars[0].t) : ""} to ${bars.length ? dmy(bars[bars.length - 1].t) : ""}`} />;
}

const ALL = "ALL";
/** The section's body. `rows` is the screener's universe (every listed company with today's move); `readings` says the six readings card is shown below. */
export function MarketBody({ rows, compact, readings }: { rows: readonly Row[]; compact: boolean; readings: boolean }) {
  const [o, setO] = useState<Opt>(readOpt);
  const set = (p: Partial<Opt>) => { const n = { ...o, ...p }; setO(n); try { localStorage.setItem(KEY, JSON.stringify(n)); } catch { /* private window */ } };
  const idx = useIndices(), hist = useHistory(o.ix), mem = useMembers();
  const [sort, setSort] = useState<TSort>({ k: null, dir: 1 });
  const [pick, setPick] = useState<string>(ALL);
  const [read, setRead] = useState<Read | null>(null);
  const name = CHART_IX.find((x) => x.code === o.ix)?.label ?? "Nifty 50";
  const h = hist.data;
  const all = useMemo(() => (h?.rows?.length ? withEmas(o.w ? weekly(h.rows) : h.rows) : []), [h, o.w]);
  const shown = useMemo(() => inRange(all, o.range), [all, o.range]);
  const ohlc = hasOhlc(shown), mode: Mode = ohlc ? o.mode : "line";
  const st = stats(shown);
  const live = idx.data?.items.find((x) => x.code === o.ix);
  const unit = o.w ? "week" : "day";
  const pr = useMemo(() => { const b = breadth(pick === ALL ? rows : (() => { const set = new Set(mem.data?.indices?.[pick] ?? []); return rows.filter((r) => set.has(r.symbol)); })()); return b; }, [pick, rows, mem.data]);
  const pickName = pick === ALL ? "All listed companies" : GROUPS.flatMap((g) => g.items).find((x) => x.code === pick)?.label ?? pick;
  const trows = sortRows(tableRows(idx.data?.items), sort);
  const aria = (k: NonNullable<TSort["k"]>) => (sort.k === k ? (sort.dir === 1 ? "ascending" : "descending") : "none") as "ascending" | "descending" | "none";
  const th = (k: NonNullable<TSort["k"]>, l: string, n = false) => (
    <th scope="col" aria-sort={aria(k)} className={n ? "n" : undefined}><button type="button" className="fd-mk-sb" onClick={() => setSort(nextSort(sort, k))}>{l}{sort.k === k ? (sort.dir === 1 ? " ▲" : " ▼") : ""}</button></th>);
  const tot = Math.max(1, pr.up + pr.flat + pr.down);
  return (
    <div className="fd-mk">
      <div className="fd-mk-ctl">
        <Seg label="Index" value={o.ix} items={CHART_IX.map((x) => ({ v: x.code, l: x.label }))} onPick={(v) => set({ ix: v })} />
        <Seg label="Daily or weekly" value={o.w ? "W" : "D"} items={[{ v: "D", l: "D" }, { v: "W", l: "W" }]} onPick={(v) => set({ w: v === "W" })} />
        <Seg label="Chart type" value={mode} items={(["candles", "bars", "line"] as Mode[]).map((m) => ({ v: m, l: m === "candles" ? "Candles" : m === "bars" ? "Bars" : "Line",
          off: m !== "line" && !ohlc && shown.length ? `${name}'s open, high and low are not stored for every ${unit} in this range, so it draws as a line` : null }))} onPick={(v) => set({ mode: v })} />
        <Seg label="Range" value={o.range} items={RANGES.map((r) => ({ v: r, l: r, off: h ? rangeOff(r, h.from, h.to, name) : null }))} onPick={(v) => set({ range: v })} />
      </div>
      <div className="fd-mk-g">
        <div className="fd-mk-c">
          <div className="fd-mk-head">
            <span className="fd-mk-now"><b>{name}</b><strong>{lvl(live?.close)}</strong><em className={cls(live?.changePct)}>{pct(live?.changePct)}</em>
              <small>{live?.date ? `${live.source === "dhan" && idx.data?.marketOpen ? "live" : "close of"} ${dm(live.date)}` : ""}</small></span>
            <span className="fd-mk-per">{(["1M", "6M", "1Y"] as Range[]).map((r) => { const v = changeOver(all, r); return <span key={r}>{r} <b className={cls(v)}>{pct(v)}</b></span>; })}
              {live?.pe != null && <span>P/E <b>{live.pe.toFixed(1)}</b></span>}</span>
          </div>
          {read && <p className="fd-mk-read" aria-live="off"><b>{o.w ? `Week to ${dmy(read.t)}` : dmy(read.t)}</b>
            {read.o != null && <> <span>O {lvl(read.o)}</span> <span>H {lvl(read.h)}</span> <span>L {lvl(read.l)}</span></>} <span>C {lvl(read.c)}</span> <em className={cls(read.ch)}>{pct(read.ch)}</em></p>}
          {read && <p className="fd-mk-ema"><span><i style={{ background: EMA50 }} />50-{unit} EMA {lvl(read.e50)}</span><span><i style={{ background: EMA200 }} />200-{unit} EMA {lvl(read.e200)}</span></p>}
          {hist.isLoading ? <Waiting className="fd-wnone">Loading the chart…</Waiting> : hist.isError || !shown.length ? <p className="fd-wnone">The {name} history could not be loaded. <RetryButton /></p>
            : <Chart bars={shown} mode={mode} w={o.w} height={compact ? 250 : 320} onRead={setRead} />}
          <p className="fd-mk-attr">Charts by <a href="https://www.tradingview.com/lightweight-charts/" target="_blank" rel="noreferrer noopener">TradingView Lightweight Charts™</a>
            {h?.to && <> · stored closes to {dm(h.to)}{live?.date && live.date > h.to ? `; today's level is from the exchange feed` : ""}</>}</p>
          {st && <div className="fd-mk-st">
            <div><small>Period high</small><b>{lvl0(st.high)}</b></div><div><small>Period low</small><b>{lvl0(st.low)}</b></div>
            <div><small>From the period low</small><b className={cls(st.fromLow)}>{pct(st.fromLow)}</b></div>
            <div><small>Change over period</small><b className={cls(st.change)}>{pct(st.change)}</b></div>
            <div><small>Below the period high</small><b className={cls(st.belowHigh)}>{pct(st.belowHigh)}</b></div>
          </div>}
        </div>
        <div className="fd-mk-side">
          <div className="fd-mtw"><table className="fd-mt fd-mk-t">
            <thead><tr>{th("name", "Index")}{th("close", idx.data?.marketOpen ? "Level" : "Last close", true)}{th("pct", "Day", true)}</tr></thead>
            <tbody>{trows.map((r) => {
              const chartable = CHART_IX.some((x) => x.code === r.code);
              return <tr key={r.code} className={r.code === o.ix ? "fd-on" : undefined}>
                <td>{chartable ? <button type="button" className="fd-mk-ix" aria-pressed={r.code === o.ix} onClick={() => set({ ix: r.code as ChartIx })}>{r.name}</button> : r.name}</td>
                <td className="n">{lvl(r.close)}</td><td className={"n " + (cls(r.pct) ?? "")}>{pct(r.pct)}</td></tr>;
            })}</tbody>
          </table></div>
          <div className="fd-mk-br">
            <label className="fd-mk-bp"><span>Breadth of</span>
              <select value={pick} onChange={(e) => setPick(e.target.value)}>
                <option value={ALL}>All listed companies</option>
                {GROUPS.map((g) => <optgroup key={g.title} label={g.title}>{g.items.filter((x) => mem.data?.indices?.[x.code]?.length).map((x) => <option key={x.code} value={x.code}>{x.label}</option>)}</optgroup>)}
              </select></label>
            {pr.n ? <>
              <small className="fd-mk-bn">{pr.n.toLocaleString("en-IN")} companies with a move{live?.date ? ` · ${dm(live.date)}` : ""}</small>
              <div className="fd-mk-bar" role="img" aria-label={`${pickName}: ${pr.up} rising, ${pr.flat} unchanged, ${pr.down} falling`}>
                <i className="fd-up-b" style={{ width: `${(pr.up / tot) * 100}%` }} /><i className="fd-fl-b" style={{ width: `${(pr.flat / tot) * 100}%` }} /><i className="fd-dn-b" style={{ width: `${(pr.down / tot) * 100}%` }} />
              </div>
              <div className="fd-mk-bk"><span className="fd-up">▲ {pr.up.toLocaleString("en-IN")} rising</span><span>{pr.flat.toLocaleString("en-IN")} unchanged</span><span className="fd-dn">▼ {pr.down.toLocaleString("en-IN")} falling</span></div>
              <p className="fd-mk-w">Weighted by size <b className={cls(pr.weighted)}>{pct(pr.weighted)}</b> · the typical {pick === ALL ? "company" : "member"} <b className={cls(pr.average)}>{pct(pr.average)}</b></p>
              <p className="fd-mk-adds"><b>What it adds up to:</b> {pr.words}.</p>
            </> : <p className="fd-wnone">{pick === ALL ? "Today's moves are not loaded yet." : `No prices for ${pickName}'s companies yet.`}</p>}
            {readings && <a className="fd-mk-six" href="#dsh-b-marketread">The six readings ↓</a>}
          </div>
        </div>
      </div>
    </div>
  );
}
