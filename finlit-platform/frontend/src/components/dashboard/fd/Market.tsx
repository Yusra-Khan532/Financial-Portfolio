// Task #616 (pack 07): 07 The market. The chart (TradingView Lightweight Charts with the Advanced screener's settings: candles with wicks, 50 EMA #f59e0b,
// 200 EMA #6366f1, a crosshair readout of open, high, low, close and change, the price line) with Nifty 50 / Sensex · D / W · Candles / Bars / Line ·
// 1M 6M 1Y 3Y 5Y (a range longer than the stored history is off, with the reason), the attribution line, the stats row, the indices table (sorts by
// heading, rows not hoverable) and Breadth with an index picker. Data: the stored daily index history (now with each day's open, high and low) and the
// EMAs worked out from its closes; today's levels from /api/indices; breadth from the screener's universe and NSE's index lists. Describes; never advice.
import { useEffect, useMemo, useRef, useState, type ReactNode } from "react";
import { Link } from "react-router";
import { BarSeries, CandlestickSeries, ColorType, CrosshairMode, LineSeries, LineStyle, createChart, type IChartApi, type MouseEventParams, type Time } from "lightweight-charts";
import { BAR_SERIES, CANDLE_SERIES } from "../../../charts/candleColours";
import { olderDate, isLive, niftyOf, useIndices } from "../../../lib/indices";
import { useMembers } from "../../../lib/markets";
import { useUIMaybe } from "../../../lib/ui";
import { Icon } from "../../../lib/icons";
import type { Row } from "../../../lib/screener";
import { SCOPE_ALL, SCOPE_GROUPS, isScope, scopeLabel, scopeRows } from "../../../lib/fdScopes";
import { ReadingCard, useMarketRead } from "../MarketRead";
import { FdInfo, useFdDrawer } from "./Kit";
import { axisPrice } from "../../screener/chartPanelParts";
import { CHART_IX, RANGES, breadth, changeOver, dm, dmy, hasOhlc, inRange, lvl, lvl0, nextSort, pct, rangeOff, sortRows, stats, tableRows, weekly, withEmas, withLive,
  useIndexLevels, VIX_NOTE, type ChartIx, type MBar, type Range, type TSort } from "../../../lib/fdMarket";
import { Waiting, RetryButton } from "../../LoadState";   // task #660 (SW-28): a wait says when it is slow; a failure offers Retry

type Mode = "candles" | "bars" | "line";
type Opt = { ix: ChartIx; w: boolean; mode: Mode; range: Range };
const MIN_BAR_SPACING = 0.05;   // as the Advanced screener chart (ChartPanel): every range fits its whole history
const KEY = "fd-market-v1", EMA50 = "#f59e0b", EMA200 = "#6366f1";
const readOpt = (): Opt => {
  const d: Opt = { ix: "NIF50", w: false, mode: "candles", range: "6M" };
  try { const o = JSON.parse(localStorage.getItem(KEY) || "{}"); return { ix: CHART_IX.some((x) => x.code === o.ix) ? o.ix : d.ix, w: o.w === true, mode: ["candles", "bars", "line"].includes(o.mode) ? o.mode : d.mode, range: RANGES.includes(o.range) ? o.range : d.range }; } catch { return d; }
};
const useHistory = (code: string) => useIndexLevels(code);   // one shared query with the tile's sparkline and Your money (lib/fdMarket)
const css = (v: string, fb: string) => { try { return getComputedStyle(document.documentElement).getPropertyValue(v).trim() || fb; } catch { return fb; } };
const cls = (v: number | null | undefined) => (v == null || v === 0 ? undefined : v > 0 ? "fd-up" : "fd-dn");

/** The section's chip ("Close · 11 Dec", or "Live · 11 Dec" while the market is open), the link to every index and the ⋯ menu. */
export function MarketTools({ menu, rows }: { menu: ReactNode; rows: readonly Row[] }) {
  const openRead = useOpenReadings(rows), idx = useIndices(), [open, setOpen] = useState(false), box = useRef<HTMLDivElement>(null);
  useEffect(() => { if (!open) return; const f = (e: MouseEvent) => { if (!box.current?.contains(e.target as Node)) setOpen(false); }; const k = (e: KeyboardEvent) => { if (e.key === "Escape") setOpen(false); };
    document.addEventListener("mousedown", f); document.addEventListener("keydown", k); return () => { document.removeEventListener("mousedown", f); document.removeEventListener("keydown", k); }; }, [open]);
  const d = idx.data, nifRow = niftyOf(d), day = nifRow?.date ?? d?.asOf ?? null, on = isLive(d, nifRow);   // task #748 rework: "Live" only for today's reading
  return (
    <div className="fd-m-tools fd-w-tools fd-mk-tools">
      {d && <Link className="fd-go" to="/markets">All {d.items.length} indices →</Link>}
      {day && <span className="fd-asof" title={on ? "Index levels update every minute while the market is open" : d?.marketOpen ? "Today's levels are still loading; this is the last close" : "The last close"}>{on ? "Live" : "Close"} · {dm(day)}</span>}
      <button type="button" className="fd-ib fd-hs" aria-label="Expand The market" title="What the market adds up to" onClick={openRead}><Icon name="expand" size={16} /></button>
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
function Chart({ bars, mode, w, height, onRead }: { bars: MBar[]; mode: Mode; w: boolean; height: number; onRead: (r: Read | null) => void }) {   // the averages are drawn on daily bars only (01 §06)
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
    const n = bars.length, last = bars[n - 1], prev = n > 1 ? bars[n - 2].c : null, upDay = prev == null || last.c >= prev;
    // the price tag at the right axis in the day's colour; the previous close as a dashed line (01 §06 C53)
    const own = { priceLineVisible: false, lastValueVisible: true };
    const main = mode === "line" ? c.addSeries(LineSeries, { ...pf, ...own, color: upDay ? pal.up : pal.down, lineWidth: 2 })
      : mode === "bars" ? c.addSeries(BarSeries, { ...pf, ...own, ...BAR_SERIES }) : c.addSeries(CandlestickSeries, { ...pf, ...own, ...CANDLE_SERIES });
    if (mode === "line") main.setData(bars.map((b) => ({ time: T(b.t), value: b.c })));
    else main.setData(bars.map((b) => ({ time: T(b.t), open: b.o as number, high: b.h as number, low: b.l as number, close: b.c })));
    if (prev != null) main.createPriceLine({ price: prev, color: pal.strong, lineWidth: 1, lineStyle: LineStyle.Dashed, axisLabelVisible: false, title: w ? "Last week's close" : "Previous close" });
    if (!w) for (const [k, color] of [["e50", EMA50], ["e200", EMA200]] as const) {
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

const BREADTH_PREF = "fd748-bscope";   // 07 options rule 4: the breadth group is remembered (in this browser)
const readScope = () => { try { const v = localStorage.getItem(BREADTH_PREF); return isScope(v) ? v : SCOPE_ALL; } catch { return SCOPE_ALL; } };
const VIX = "INDVIX";   // its change is drawn in the neutral colour (a rise in expected swings is neither good nor bad news)
/** The section's body. `rows` is the screener's universe (every listed company with today's move). */
export function MarketBody({ rows: every, compact }: { rows: readonly Row[]; compact: boolean }) {
  const rows = useMemo(() => every.filter((r) => !r.not_trading), [every]);   // the site's one count of listed companies leaves these out (task #660, C7)
  const [o, setO] = useState<Opt>(readOpt);
  const set = (p: Partial<Opt>) => { const n = { ...o, ...p }; setO(n); try { localStorage.setItem(KEY, JSON.stringify(n)); } catch { /* private window */ } };
  const idx = useIndices(), hist = useHistory(o.ix), mem = useMembers();
  const [sort, setSort] = useState<TSort>({ k: null, dir: 1 });
  const [pick, setPick0] = useState<string>(readScope), [tab, setTab] = useState<"chart" | "side">("chart"), openRead = useOpenReadings(rows);
  const setPick = (v: string) => { setPick0(v); try { localStorage.setItem(BREADTH_PREF, v); } catch { /* private window */ } };
  const [read, setRead] = useState<Read | null>(null);
  const name = CHART_IX.find((x) => x.code === o.ix)?.label ?? "Nifty 50";
  const h = hist.data;
  const live = idx.data?.items.find((x) => x.code === o.ix);
  // today's live bar is appended to the stored history (01 §06 C54), so the readout opens on today
  const all = useMemo(() => { if (!h?.rows?.length) return []; const r = withLive(h.rows, live); return withEmas(o.w ? weekly(r) : r); }, [h, o.w, live]);
  // switching to an index whose stored history is shorter than the range falls back to 1Y (Sensex on 3Y / 5Y)
  useEffect(() => { if (h && h.code === o.ix && rangeOff(o.range, h.from, h.to, name) && o.range !== "1Y") set({ range: "1Y" }); });   // eslint-disable-line react-hooks/exhaustive-deps
  const shown = useMemo(() => inRange(all, o.range), [all, o.range]);
  const ohlc = hasOhlc(shown), mode: Mode = ohlc ? o.mode : "line";
  const st = stats(shown);
  const unit = o.w ? "week" : "day";
  const pr = useMemo(() => breadth(scopeRows(pick, rows, mem.data?.indices)), [pick, rows, mem.data]);
  const pickName = scopeLabel(pick);
  // "Nifty 50 (50)": the members with a price today (07 options rule 3)
  const counts = useMemo(() => { const m = new Map<string, number>(); for (const g of SCOPE_GROUPS) for (const [k] of g.options) m.set(k, scopeRows(k, rows, mem.data?.indices).filter((r) => (r.price ?? 0) > 0 && r.change_pct != null).length); return m; }, [rows, mem.data]);
  const trows = sortRows(tableRows(idx.data?.items), sort);
  const aria = (k: NonNullable<TSort["k"]>) => (sort.k === k ? (sort.dir === 1 ? "ascending" : "descending") : "none") as "ascending" | "descending" | "none";
  const th = (k: NonNullable<TSort["k"]>, l: string, n = false) => (
    <th scope="col" aria-sort={aria(k)} className={n ? "n" : undefined}><button type="button" className="fd-mk-sb" onClick={() => setSort(nextSort(sort, k))}>{l}{sort.k === k ? (sort.dir === 1 ? " ▲" : " ▼") : ""}</button></th>);
  const tot = Math.max(1, pr.up + pr.flat + pr.down);
  return (
    <div className="fd-mk" data-mt={tab}>
      <div className="fd-mk-tabs" role="tablist" aria-label="The market on a phone">
        <button type="button" role="tab" aria-selected={tab === "chart"} onClick={() => setTab("chart")}>Chart</button>
        <button type="button" role="tab" aria-selected={tab === "side"} onClick={() => setTab("side")}>Indices and breadth</button>
      </div>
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
            <span className="fd-mk-now"><b>{name}<small> · {live?.date ? (live.source === "dhan" && idx.data?.marketOpen ? `live ${live.time?.slice(11, 16) ?? ""} IST` : `close of ${dm(live.date)}`) : ""}</small></b><strong>{lvl(live?.close)}</strong>
              <em className={cls(live?.changePct)}>{pct(live?.changePct)}{live?.points != null && <> · {live.points > 0 ? "+" : live.points < 0 ? "−" : ""}{Math.abs(live.points).toLocaleString("en-IN", { minimumFractionDigits: 2, maximumFractionDigits: 2 })}</>}</em></span>
            <span className="fd-mk-per">{(["1M", "6M", "1Y"] as Range[]).map((r) => { const v = changeOver(all, r); return <span key={r}>{r} <b className={cls(v)}>{pct(v)}</b></span>; })}
              {live?.pe != null && <span>P/E <b>{live.pe.toFixed(1)}</b></span>}</span>
          </div>
          {read && <p className="fd-mk-read" aria-live="off"><b>{o.w ? `Week to ${dmy(read.t)}` : dmy(read.t)}</b>
            {read.o != null && <> <span>O {lvl(read.o)}</span> <span>H {lvl(read.h)}</span> <span>L {lvl(read.l)}</span></>} <span>C {lvl(read.c)}</span> <em className={cls(read.ch)}>{pct(read.ch)}</em></p>}
          {read && !o.w && <p className="fd-mk-ema"><span><i style={{ background: EMA50 }} />50-day average {lvl(read.e50)}</span><span><i style={{ background: EMA200 }} />200-day average {lvl(read.e200)}</span><span><i className="fd-mk-pc" />Previous close</span></p>}
          {hist.isLoading ? <Waiting className="fd-wnone">Loading the chart…</Waiting> : hist.isError || !shown.length ? <p className="fd-wnone">The {name} history could not be loaded. <RetryButton /></p>
            : <Chart bars={shown} mode={mode} w={o.w} height={compact ? 250 : 320} onRead={setRead} />}
          <p className="fd-mk-attr">Charts by <a href="https://www.tradingview.com/lightweight-charts/" target="_blank" rel="noreferrer noopener">TradingView Lightweight Charts™</a>
            {h?.to && <> · stored closes to {dm(h.to)}{live?.date && live.date > h.to ? `; today's level is from the exchange feed` : ""}</>}</p>
          {st && <div className="fd-mk-st">
            <div><small>Period high</small><b>{lvl0(st.high)}</b></div><div><small>Period low</small><b>{lvl0(st.low)}</b></div>
            <div><small>From the low</small><b className={cls(st.fromLow)}>{pct(st.fromLow)}</b></div>
            <div><small>{o.range} change</small><b className={cls(st.change)}>{pct(st.change)}</b></div>
            <div><small>From the high <FdInfo about="From the high" text="All figures use today’s live level. Stored closes come from FinLit’s index store." /></small><b className={cls(st.belowHigh)}>{pct(st.belowHigh)}</b></div>
          </div>}
        </div>
        <div className="fd-mk-side">
          <div className="fd-mtw"><table className="fd-mt fd-mk-t">
            <thead><tr>{th("name", "Index")}{th("close", idx.data?.marketOpen ? "Level" : "Last close", true)}{th("pct", "Day", true)}</tr></thead>
            <tbody>{trows.map((r) => {
              const chartable = CHART_IX.some((x) => x.code === r.code);
              return <tr key={r.code} className={r.code === o.ix ? "fd-on" : undefined}>
                <td>{chartable ? <button type="button" className="fd-mk-ix" aria-pressed={r.code === o.ix} onClick={() => set({ ix: r.code as ChartIx })}>{r.name}</button> : r.name}{r.code === VIX && <> <FdInfo about="India VIX" text={VIX_NOTE} /></>}{olderDate(idx.data, r) && <small> · {dm(olderDate(idx.data, r)!)}</small>}</td>
                <td className="n">{lvl(r.close)}</td><td className={"n " + (r.code === VIX ? "fd-vix" : cls(r.pct) ?? "")}>{pct(r.pct)}</td></tr>;
            })}</tbody>
          </table></div>
          <div className="fd-mk-br">
            <div className="fd-mk-bph"><label className="fd-mk-bp"><span>Breadth of</span>
              <select value={pick} onChange={(e) => setPick(e.target.value)}>
                <option value={SCOPE_ALL}>All listed companies</option>
                {SCOPE_GROUPS.map((g) => <optgroup key={g.group} label={g.group}>{g.options.map(([k, l]) => <option key={k} value={k}>{l}{counts.get(k) ? ` (${counts.get(k)})` : ""}</option>)}</optgroup>)}
              </select></label>
            <FdInfo about="Breadth of" text="How many stocks are rising, flat or falling today. Size-weighted counts each company by market value (above ₹100 Cr); typical stock is the median move." /></div>
            {pr.n ? <>
              <small className="fd-mk-bn">{pr.n.toLocaleString("en-IN")} companies with a move{live?.date ? ` · ${dm(live.date)}` : ""}</small>
              <div className="fd-mk-bar" role="img" aria-label={`${pickName}: ${pr.up} rising, ${pr.flat} unchanged, ${pr.down} falling`}>
                <i className="fd-up-b" style={{ width: `${(pr.up / tot) * 100}%` }} /><i className="fd-fl-b" style={{ width: `${(pr.flat / tot) * 100}%` }} /><i className="fd-dn-b" style={{ width: `${(pr.down / tot) * 100}%` }} />
              </div>
              <div className="fd-mk-bk"><span className="fd-up">▲ {pr.up.toLocaleString("en-IN")} rising</span><span>{pr.flat.toLocaleString("en-IN")} unchanged</span><span className="fd-dn">▼ {pr.down.toLocaleString("en-IN")} falling</span></div>
              <p className="fd-mk-w">Weighted by size <b className={cls(pr.weighted)}>{pct(pr.weighted)}</b> <FdInfo about="Weighted by size" text="The average move of the group's companies above ₹100 Cr, each counted by its market value, so big companies count for more." /> · the typical {pick === SCOPE_ALL ? "company" : "member"} <b className={cls(pr.average)}>{pct(pr.average)}</b></p>
              <p className="fd-mk-adds"><b>What it adds up to:</b> {pr.words}.</p>
            </> : <p className="fd-wnone">{pick === SCOPE_ALL ? "Today's moves are not loaded yet." : pick.startsWith("idx:") && !mem.data?.indices?.[pick.slice(4)] ? `${pickName}'s member list is not on FinLit yet.` : `No prices for ${pickName}'s companies yet.`}</p>}
          </div>
        </div>
      </div>
      <Verdict rows={rows} onOpen={openRead} />
    </div>
  );
}

/** The verdict's colour follows the largest group (the pack: 1 good, 3 mixed, 2 warnings is gold); a tie with mixed reads as mixed. */
export const tone = (s: { good: number; mixed: number; warning: number }) => (s.mixed >= s.good && s.mixed >= s.warning ? "a" : s.good > s.warning ? "g" : s.warning > s.good ? "r" : "a");
/** "What the market adds up to": the verdict bar (01 §06 C57). A cream panel whose 4 px left edge is coloured by the overall reading. */
function Verdict({ rows, onOpen }: { rows: readonly Row[]; onOpen: () => void }) {
  const { read, data, idx } = useMarketRead(rows);
  if (!data.total) return null;
  const s = read.sum, open = !!idx.data?.marketOpen, day = idx.data?.items.find((x) => x.code === "NIF50")?.date ?? idx.data?.asOf?.slice(0, 10) ?? null;
  return (
    <div className="fd-mk-vd">
      <div className="fd-mk-vh"><span className="fd-lbl">What the market adds up to</span><button type="button" className="fd-lk fd-mk-six" onClick={onOpen} aria-haspopup="dialog">Show the six readings <span aria-hidden="true">→</span></button></div>
      <div className={"fd-verdict " + tone(s)}>
        <span className="fd-vk">{open ? "Today, so far" : `At the close${day ? ` · ${dm(day)}` : ""}`}</span>
        <span className="fd-tag g">{s.good} good {s.good === 1 ? "sign" : "signs"}</span><span className="fd-tag a">{s.mixed} mixed</span><span className="fd-tag r">{s.warning} {s.warning === 1 ? "warning" : "warnings"}</span>
        <p>{s.text}</p>
      </div>
    </div>
  );
}
const SIZE_ROWS: readonly [string, string][] = [["Nifty 50", "idx:NIFTY50"], ["Nifty Next 50", "idx:NIFTYNEXT50"], ["Nifty Midcap 150", "idx:NIFTYMIDCAP150"], ["Nifty Smallcap 250", "idx:NIFTYSMALLCAP250"], ["Nifty Microcap 250", "idx:NIFTYMICROCAP250"], ["All listed", SCOPE_ALL]];
/** The side panel: the verdict, the six readings and breadth by size (the pack's expanded market). */
function Readings({ rows }: { rows: readonly Row[] }) {
  const { read, data, idx } = useMarketRead(rows), mem = useMembers();
  if (!data.total) return <p className="fd-wnone">Today's moves are not loaded yet.</p>;
  const s = read.sum, open = !!idx.data?.marketOpen;
  return (
    <div className="fd-mk-rd">
      <div className={"fd-verdict " + tone(s)}><span className="fd-vk">{open ? "Today, so far" : "At the close"}</span>
        <span className="fd-tag g">{s.good} good {s.good === 1 ? "sign" : "signs"}</span><span className="fd-tag a">{s.mixed} mixed</span><span className="fd-tag r">{s.warning} {s.warning === 1 ? "warning" : "warnings"}</span><p>{s.text}</p></div>
      <p className="fd-note"><b>{read.lead}</b>{read.rest}</p>
      <div className="fd-mk-rds">{read.readings.map((r) => <ReadingCard key={r.k} r={r} />)}</div>
      <h4 className="fd-lbl">Breadth by size, today</h4>
      <table className="fd-mt fd-mk-bs"><thead><tr><th scope="col">Group</th><th scope="col" className="n">Rising</th><th scope="col" className="n">Falling</th><th scope="col" className="n">Size-weighted</th><th scope="col" className="n">Typical stock</th></tr></thead>
        <tbody>{SIZE_ROWS.map(([n, k]) => { const b = breadth(scopeRows(k, rows, mem.data?.indices)); return <tr key={k}><td>{n}</td><td className="n fd-up">{b.n ? b.up.toLocaleString("en-IN") : "–"}</td><td className="n fd-dn">{b.n ? b.down.toLocaleString("en-IN") : "–"}</td>
          <td className={"n " + (cls(b.weighted) ?? "")}>{pct(b.weighted)}</td><td className={"n " + (cls(b.average) ?? "")}>{pct(b.average)}</td></tr>; })}</tbody></table>
      <p className="fd-fa">Each reading says which stocks it is based on. Describes the market; not a recommendation.</p>
    </div>
  );
}
/** Opens the readings panel (the header's expand and "Show the six readings →"). */
function useOpenReadings(rows: readonly Row[]) {
  const dr = useFdDrawer();
  return () => dr.open({ title: "What the market adds up to", body: <Readings rows={rows} /> });
}
