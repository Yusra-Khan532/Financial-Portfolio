import { ProviderMark } from "../components/ProviderMark";   // task #923
import { useContext, useEffect, useMemo, useState, useRef } from "react";
import { fromYears, priceFrom, priceLastMonths } from "../lib/chartAxis";
import { Icon } from "../lib/icons";
import { Gate, LockTier, OpenAccess } from "../components/Gate";
import { useReportBasis, useReportPeriod } from "../lib/reportView";
import { Info } from "../components/Info";
import { PriceChart } from "../charts/PriceChart";
import { usePriceLevels } from "../alerts2/AddAlert";   // task #958
import { IntradayChart } from "../charts/IntradayChart";
import { RsiGauge, Spark } from "../charts/Small";
import { ChartHelp } from "../components/ChartHelp";
import { MINUS, dateIN, nf, num, rs, signed } from "../lib/format";
import { useBasis, setBasis, wasAutomatic, wasChosen, type Basis } from "../lib/basis";
import { useIntraday, usePrice, useSection, type ApiError, type Financials, type Intraday, type IntradayRange, type Ratios, type Summary, type Table } from "../lib/api";
import { barSpan, changePct, istDay, status as intradayStatus } from "../lib/intraday";
import { hasOhlc } from "../lib/candles";
import { CANDLE } from "../charts/candleColours";
import { useAuth } from "../lib/auth";
import { finTiles } from "./derive";
import { useUI, type Plan } from "../lib/ui";
import { NoteDot, SimpleDot } from "../components/DotNote";
import { ChartZoom } from "../components/ChartZoom";
import { StatementCharts, StatementTable, quarterGaps } from "./Statements";   // 25 Dec 2026: the three statements one below the other
import { PriceStats } from "./MoreCharts";
import { cashWords, lossWords } from "../lib/changeWords";
import { Defer } from "./Defer";
import { TIP_52W } from "./reportTips";
import { flaggedNotes, staleNote, withheldNotes } from "./sanityNotes789";   // task #789
import { yearEndNote } from "../lib/yearEnd";                       // #899: "year to Sep 2026" beside a non-March year
import { HEADING, sectionNo } from "../lib/sectionNav";

/** Section header (task #216, compact): the number large (40 px; 32 on phones), a thin rule, the eyebrow with the plan badge, the title (24 px), and under it
 *  one line: the counts as coloured chips (if any), a dot, then the description (13 px, muted). Controls (toggles, a link) go on the right in `aside`.
 *  The number comes from the report's one order (lib/sectionNav); a heading without one keeps its icon tile. */
import "../styles/insights.css";
import { PLAN_FOR_REPORT_EXTRAS } from "../lib/planGates";
import { partOf } from "../lib/planNames";
import { capFirst } from "../lib/dots";
import { touchWords } from "../lib/touchWords";
export type HeadCount = { n: number; label: string; tone: "red" | "amb" | "pos" };
/** Task #312 (developer file 20, the check): "above its 200-day average, which suggests the longer trend is healthy" sat beside FinLit's long-term view
 *  of a downtrend (Reliance, 22 Nov: −32, "Bounce in a downtrend"). Above the 200-day average while the 50-day average is still below it is a rise after a
 *  fall, not yet a healthy longer trend, and is said so. */
export function longTrend(t: { vsEma200Pct: number | null; ema50: number | null; ema200: number | null }): string {
  if (t.vsEma200Pct == null) return "";
  if (t.vsEma200Pct < 0) return "which suggests the longer trend is weak";
  if (t.ema50 != null && t.ema200 != null && t.ema50 < t.ema200) return "after a fall: its 50-day average is still below the 200-day, so the longer trend has not turned up yet";
  return "which suggests the longer trend is healthy";
}

export function CountChips({ counts }: { counts: HeadCount[] }) {
  return <span className="cchips">{counts.map((c) => <span key={c.label} className={"cchip " + (c.n === 0 ? "zero" : c.tone)}><b>{c.n}</b> {c.label}</span>)}</span>;
}
/** Developer file 45 (founder, 27 Nov 2026: "too many colours? yes"): every section's number, name and icon are the one brand gold (they were six colours with no
 *  pattern), so the head takes no colour of its own.
 *  Developer file 47 (founder, 27 Nov 2026: "why are we showing two headings in each section ... the main headings are way too big and no need to write the
 *  company name"): one plain heading, the section's name, at a modest size, with the number before it and the plan chip after it; the old second heading
 *  (often a question with the company's name) is gone, and the one-line description stays under it, small. */
export function SectionHead({ id, no, icon, tier, sub, aside, counts, simple, note, noteTitle, how }: { id: string; no: string; icon: string; tier?: "basic" | "silver" | "gold"; sub?: string; aside?: React.ReactNode; counts?: HeadCount[];
  /** task #725 (change 24): the section's "In simple words", a coloured dot after the title */ simple?: { tone?: "info" | "good" | "warn"; text: React.ReactNode } | null;
  /** task #725 (change 29): a long grey note, a grey dot at the end of the description line */ note?: React.ReactNode; noteTitle?: string;
  /** task #725 (change 22): "How to read this", a link at the end of the description line; its text opens under the title */ how?: React.ReactNode }) {
  // developer file 41: a report section's number comes from the one order in lib/sectionNav (pass its name only); "07 · Name" still works elsewhere
  const n = sectionNo(id), m = /^(\d{1,2})\s*·\s*(.+)$/.exec(no) ?? (n ? [no, n, HEADING[id] ?? no] : null);   // developer file 48: a report section's heading from HEADING
  const [howOpen, setHowOpen] = useState(false);
  const howId = `${id}-how`;
  const desc = !!(counts?.length || sub || note || how);
  return (
    <>
    <div className="sh" id={id} style={{ "--sc": "var(--gold)" } as React.CSSProperties}>
      <div className="sh-l">
        {m ? <span className="sh-n" aria-hidden="true">{m[1]}</span> : <div className="sh-ic"><Icon name={icon} /></div>}
        <div className="sh-t"><div className="sh-tl"><h2>{m ? m[2] : no}</h2>{simple ? <SimpleDot tone={simple.tone}>{simple.text}</SimpleDot> : null}{tier && <LockTier tier={tier} />}</div>
          {desc ? <p className="sh-desc">{counts?.length ? <CountChips counts={counts} /> : null}{counts?.length && sub ? <span className="sh-dot" aria-hidden="true">·</span> : null}{sub ? <span>{sub}</span> : null}
            {how ? <button type="button" className="sh-how" aria-expanded={howOpen} aria-controls={howId} onClick={() => setHowOpen((o) => !o)}>How to read this</button> : null}
            {note ? <NoteDot title={noteTitle}>{note}</NoteDot> : null}</p> : null}
        </div>
      </div>
      {aside ? <div className="sh-r">{aside}</div> : null}
    </div>
    {how && howOpen ? <div className="sh-howb" id={howId}>{how}</div> : null}
    </>
  );
}

/* ---------------- Price & technicals ---------------- */
const RANGES = ["1M", "3M", "6M", "1Y", "3Y", "5Y", "MAX"];   // task #659 E24: 3M is cut from the stored 6M (lib/chartAxis priceLastMonths)
/** Intraday ranges (Dhan) and the plan each needs; every one needs a signed-in account, except on the free example company. */
const INTRA: [IntradayRange, Plan][] = [["1D", "basic"], ["5D", PLAN_FOR_REPORT_EXTRAS], ["1M", PLAN_FOR_REPORT_EXTRAS]];
const CAP: React.CSSProperties = { fontSize: "var(--fs-12)", padding: "0 6px 0 8px", alignSelf: "center", whiteSpace: "nowrap" };
/** Developer file 42 (founder, 26 Nov 2026): the chart's two views, the close line and candles; every range and plan has both. */
export type PriceView = "line" | "candles";
/** The legend's swatches for candles: green closed at or above its open, red below; volume in the candle's own colour. */
export function CandleKey() {
  return <><span><i style={{ background: CANDLE.up }} />Closed higher</span><span><i style={{ background: CANDLE.down }} />Closed lower</span></>;
}
const VOL_KEY = (view: PriceView) => <span><i style={view === "candles" ? { background: `linear-gradient(90deg, ${CANDLE.volUp} 50%, ${CANDLE.volDown} 50%)` } : { background: "var(--cmp)", opacity: 0.6 }} />Volume</span>;   // developer file 45: volume is context, grey
/** The room the price card has left when the card beside it is taller: the chart draws into it (it left about 90 px of nothing above the legend). */
function useCardRoom() {
  const ref = useRef<HTMLDivElement>(null), [px, setPx] = useState(0), cur = useRef(0);
  useEffect(() => {
    const el = ref.current, side = el?.nextElementSibling as HTMLElement | null;
    if (!el || !side || typeof ResizeObserver === "undefined") return;
    const need = (c: HTMLElement) => { const k = ([...c.children] as HTMLElement[]).filter((x) => x.offsetHeight > 0 && getComputedStyle(x).position !== "absolute"), last = k.pop(); return last ? last.getBoundingClientRect().bottom - c.getBoundingClientRect().top + parseFloat(getComputedStyle(c).paddingBottom) : 0; };
    const fit = () => {
      const card = side.classList.contains("card") ? side : side.querySelector<HTMLElement>(".card") ?? side, key = [...el.querySelectorAll<HTMLElement>(".legend")].pop();
      if (!key || !el.contains(key)) return;
      const beside = Math.abs(side.getBoundingClientRect().top - el.getBoundingClientRect().top) < 4;
      const gap = Math.max(0, parseFloat(getComputedStyle(key).marginTop) - 18);   // the key is pushed to the foot of the card: what lies above it is free
      const v = beside ? Math.max(0, Math.min(320, Math.round(need(card) - (el.getBoundingClientRect().height - gap - cur.current)))) : 0;
      if (Math.abs(v - cur.current) > 6) { cur.current = v; setPx(v); }
    };
    const ro = new ResizeObserver(fit); ro.observe(el); ro.observe(side); for (const c of side.querySelectorAll(".card > *")) ro.observe(c);
    return () => ro.disconnect();
  }, []);
  return { ref, px };
}

export function PriceSection({ s, symbol, ratios }: { s: Summary; symbol: string; ratios?: Ratios }) {
  const room = useCardRoom();
  const [range, setRange] = useState("1Y"), [from, setFrom] = useState<number | undefined>();
  const [intra, setIntra] = useState<IntradayRange | null>(null);
  const [ind, setInd] = useState({ e50: true, e200: false, vol: true });
  const [view, setView] = useState<PriceView>("line");
  const levels = usePriceLevels(symbol);   // task #958: the member's own price alerts as dashed lines; none while the feature is off
  const [meas, setMeas] = useState<{ on: boolean; out: string | null }>({ on: false, out: null });   // task #659 E24: Measure, the change between two clicks
  const { has, upgrade } = useUI();
  const { user } = useAuth();
  const open = useContext(OpenAccess);
  const momLocked = !open && !has("gold");   // the momentum card is a one-line lock then, under a full-width chart
  const mayIntra = (tier: Plan) => open || (!!user && has(tier));
  const { data: full, isLoading, isError } = usePrice(symbol, from ? "MAX" : range === "3M" ? "6M" : range);
  const iq = useIntraday(symbol, intra ?? "1D", !!intra);
  const idata = intra && iq.data?.range === intra ? iq.data : undefined;
  const data = useMemo(() => (!full ? full : from ? priceFrom(full, from) : range === "3M" ? priceLastMonths(full, 3) : full), [full, from, range]);
  const t = data?.technical, series = data?.series, c = series?.c || [];
  useEffect(() => { setMeas((m) => (m.on ? { on: true, out: "Click the start point" } : m)); }, [range, from, view, intra]);   // a new range or view starts Measure again
  const chg = intra ? (idata?.series ? changePct(idata) : null) : c.length > 1 ? (c[c.length - 1] / c[0] - 1) * 100 : null;
  const gold = has("gold"), e = (k: string, on: boolean) => gold ? on : k === "e50" ? true : k === "vol";
  // candles need the open, high and low: intraday bars always have them; a daily or weekly range from an older server may send closes only
  const ohlc = intra ? true : series ? hasOhlc(series) : true, candles = view === "candles" && ohlc;
  const pickIntra = (r: IntradayRange, tier: Plan) => {
    if (mayIntra(tier)) { setIntra(r); setFrom(undefined); return; }
    upgrade(tier, tier === "basic" ? "Intraday charts come with a free account." : `The 5D and 1M intraday charts are part of ${partOf(tier)}.`);
  };
  return (
    <section className="block sec-price">
      <SectionHead id="price" no="Price & technicals" icon="line" tier="basic" sub={touchWords("Intraday bars from Dhan for 1D, 5D and 1M; daily closes up to one year, weekly closes beyond. Point at or tap the chart for detail.")} simple={((intra && idata?.series && chg != null) ? { tone: chg >= 0 ? "good" : "warn", text: <>Since the open {idata.sessions.length > 1 ? "of " + istDay(idata.sessions[0]) : "on " + istDay(idata.session ?? "")}, the price {chg >= 0 ? "rose" : "fell"} {nf(Math.abs(chg), 2)}%.</> } : (!intra && chg != null) ? { tone: chg >= 0 ? "good" : "warn", text: <>Over this period the price {chg >= 0 ? "rose" : "fell"} {nf(Math.abs(chg), 1)}%.{t?.vsEma200Pct != null && <> It trades {nf(Math.abs(t.vsEma200Pct), 1)}% {t.vsEma200Pct < 0 ? "below" : "above"} its 200-day average, {longTrend(t)}.</>}</> } : null)} />
      <div className={"grid g3" + (momLocked ? " mom-off" : "")}>
        <div className="card acc acc-key span2" ref={room.ref}>
          <div className="stats">
            {[["52W high", s.range52.high == null ? "—" : "₹" + nf(s.range52.high)], ["52W low", s.range52.low == null ? "—" : "₹" + nf(s.range52.low)], [intra ? "Since the open" : "Range change", chg == null ? "—" : signed(chg)], ["vs 200-day average", t?.vsEma200Pct == null ? "—" : signed(t.vsEma200Pct)]].map(([k, v]) => <div className="stat" key={k}><div className="k">{k}{k.startsWith("52W") && <Info g={TIP_52W} />}</div><div className={"v " + (k === "Range change" || k === "Since the open" || k.startsWith("vs") ? (v.includes("▼") ? "neg" : v.includes("▲") ? "pos" : "") : "")}>{v}</div></div>)}
          </div>
          {s.range52.high == null && s.profile.perShareNote && <p className="faint" role="note" style={{ fontSize: "var(--fs-13)", margin: "0 0 10px" }}>{s.profile.perShareNote}</p>}
          <ChartZoom label="Price chart" className="cz-r">
          <div className="tools">
            <div style={{ display: "flex", flexWrap: "wrap", alignItems: "center", gap: 8, minWidth: 0, maxWidth: "100%" }}>
              <div className="seg" role="group" aria-label="Chart view">{([["line", "Line"], ["candles", "Candles"]] as const).map(([k, lab]) => <button key={k} aria-pressed={view === k} disabled={k === "candles" && !ohlc} title={k === "candles" && !ohlc ? "This range has closing prices only" : undefined} onClick={() => setView(k)}>{lab}</button>)}</div>
              <div className="seg" role="group" aria-label="Intraday range"><span className="faint" style={CAP}>Intraday</span>{INTRA.map(([r, tier]) => { const ok = mayIntra(tier); return <button key={r} aria-pressed={intra === r} aria-label={ok ? `${r} intraday` : `${r} intraday (${tier === "basic" ? "sign in" : "Paid plans"})`} onClick={() => pickIntra(r, tier)}>{!ok && <Icon name="lock" />}{r}</button>; })}</div>
              <div className="seg pc-range" role="group" aria-label="Range"><span className="faint" style={CAP}>Daily</span>{RANGES.map((r) => <button key={r} aria-pressed={!intra && !from && range === r} onClick={() => { setRange(r); setFrom(undefined); setIntra(null); }}>{r}</button>)}</div>
            </div>
            <div className="px-row">
            {gold ? <div className="seg" role="group" aria-label="Indicators">
              {!intra && <><button aria-pressed={ind.e50} onClick={() => setInd((x) => ({ ...x, e50: !x.e50 }))}>EMA 50</button><button aria-pressed={ind.e200} onClick={() => setInd((x) => ({ ...x, e200: !x.e200 }))}>EMA 200</button></>}<button aria-pressed={ind.vol} onClick={() => setInd((x) => ({ ...x, vol: !x.vol }))}>Volume</button></div>
              : <button type="button" className="up-line" onClick={() => upgrade("gold", "More indicators come with Gold.")}>More indicators come with Gold →</button>}
            <label className="px-from">From year <select aria-label="From year" value={intra ? "" : from ?? ""} onChange={(e) => { setFrom(e.target.value ? Number(e.target.value) : undefined); setIntra(null); }}><option value="">Any</option>{fromYears().map((y) => <option key={y} value={y}>{y}</option>)}</select></label><ChartHelp id="price-section" />
            {!intra && <div className="seg" role="group" aria-label="Measure"><button type="button" aria-pressed={meas.on} title="Click two points on the chart to see the change between them" onClick={() => setMeas((m) => ({ on: !m.on, out: m.on ? null : "Click the start point" }))}>Measure</button></div>}
            </div>
          </div>
          {intra ? <IntradayBody q={iq} data={idata} showVol={e("vol", ind.vol)} chg={chg} view={candles ? "candles" : "line"} /> : <>
          {isLoading && <div className="skeleton" style={{ height: 340 }} />}
          {isError && <p className="muted">Price history is unavailable right now.</p>}
          {data && series && c.length > 1 && <PriceChart data={data} min={470 + room.px} showEma50={e("e50", ind.e50)} showEma200={e("e200", ind.e200)} showVol={e("vol", ind.vol)} candles={candles} measure={meas.on} onMeasure={(out) => setMeas((m) => ({ ...m, out }))} levels={levels} />}
          {data && series && levels.length > 0 && <p className="faint" style={{ fontSize: "var(--fs-12)", margin: "10px 0 0" }}>Dashed lines are the price alerts you have set.</p>}{/* task #958 */}
          {meas.on && meas.out && <p className="pc-meas" role="status">{meas.out}</p>}
          {data && !data.complete && <p className="faint" style={{ fontSize: "var(--fs-12)", margin: "10px 0 0" }}>History for this company starts {data.startsAt ? dateIN(data.startsAt, { month: "short", year: "numeric" }) : "later"}, so this range is shorter than {range}.</p>}
          {data && <div className="legend"><span className={"chip " + ((chg ?? 0) >= 0 ? "up" : "down")}>{signed(chg)} since {c.length ? dateIN(series!.t[0]) : "the start"}, price only</span>{candles ? <CandleKey /> : <span><i className="ln" style={{ background: "var(--line)" }} />Close</span>}{e("e50", ind.e50) && <span><i className="ln" style={{ background: "var(--c2)" }} />EMA 50</span>}{e("e200", ind.e200) && <span><i className="ln" style={{ background: "var(--c3)" }} />EMA 200</span>}{e("vol", ind.vol) && VOL_KEY(candles ? "candles" : "line")}{data.provisionalLastBar && <span className="faint">Latest bar is the live quote</span>}</div>}
          </>}
          </ChartZoom>
        </div>
        <Gate tier="gold" title="Advanced technical score" points={["RSI momentum gauge and trend signals", "Price vs 50- and 200-day averages", "Returns across every holding period"]}>
          <div className="card acc mom-card" style={{ height: "100%" } as React.CSSProperties}>
            <div className="card-h"><h3><span className="ci"><Icon name="activity" /></span>Momentum<ChartHelp id="momentum" /></h3><LockTier tier="gold" /></div>
            {t?.rsi14 != null && <RsiGauge value={t.rsi14} />}
            <div className="mrow" style={{ marginTop: 6 }}><span className="k">What is RSI? <Info g={ratios?.glossary.rsi14} /></span><span className="v faint" style={{ fontWeight: 400, fontSize: "var(--fs-13)" }}>0 to 100 scale</span></div>
            <div className="mrow"><span className="k">vs 50-day average</span><span className={"v " + ((t?.vsEma50Pct ?? 0) < 0 ? "neg" : "pos")}>{signed(t?.vsEma50Pct)}</span></div>
            <div className="mrow"><span className="k">vs 200-day average</span><span className={"v " + ((t?.vsEma200Pct ?? 0) < 0 ? "neg" : "pos")}>{signed(t?.vsEma200Pct)}</span></div>
            <div className="label" style={{ margin: "16px 0 6px" }}>Total return, dividends included</div>
            <ReturnBars rows={s.returns} />
          </div>
        </Gate>
      </div>
      {/* developer file 41: the price statistics of the old Chart lab (section 08), drawn when the section comes near the screen */}
      <div className="rp-more"><p className="label rp-more-h">Price statistics <LockTier tier={PLAN_FOR_REPORT_EXTRAS} /></p><Defer all={false} onShow={noop} height={560}><PriceStats symbol={symbol} /></Defer></div>
    </section>
  );
}
const noop = () => {};

/** The intraday chart with what it shows (session, source, as-of time), or why it cannot be shown. */
function IntradayBody({ q, data, showVol, chg, view }: { q: { isPending: boolean; isError: boolean; error: ApiError | null }; data?: Intraday; showVol: boolean; chg: number | null; view: PriceView }) {
  if (!data && q.isError) return <p className="muted">{q.error?.body.detail || "Intraday prices are unavailable right now."}</p>;
  if (!data) return <div className="skeleton" style={{ height: 340 }} />;
  const st = intradayStatus(data), sr = data.series, n = sr?.t.length ?? 0;
  return (
    <>
      <div className="faint" style={{ fontSize: "var(--fs-12)", margin: "0 0 10px", display: "flex", flexWrap: "wrap", gap: "2px 12px" }}><b style={{ color: "var(--text)", fontWeight: 600 }}>{st.title}</b><span>{st.asOf}</span></div>
      {st.note && <p className={data.stale ? "neg" : "faint"} style={{ fontSize: "var(--fs-12)", margin: "0 0 10px" }}>{st.note}</p>}
      {!data.available && <p className="muted">{data.detail || "No recent trades."}</p>}
      {sr && n > 1 && <IntradayChart data={data} showVol={showVol} candles={view === "candles"} />}
      {sr && n === 1 && <p className="muted">One price bar so far in this session: ₹{nf(sr.c[0])}, {barSpan(sr.t[0], data.interval)} IST.</p>}
      {sr && n > 0 && <div className="legend"><span className={"chip " + ((chg ?? 0) >= 0 ? "up" : "down")}>{signed(chg)} since the open</span>{view === "candles" && n > 1 ? <CandleKey /> : <span><i className="ln" style={{ background: "var(--line)" }} />Close</span>}{showVol && VOL_KEY(view === "candles" && n > 1 ? "candles" : "line")}<span className="faint">Times are Indian (IST)</span></div>}
    </>
  );
}

function ReturnBars({ rows }: { rows: Summary["returns"] }) {
  const have = rows.filter((r) => r.total != null);
  const max = Math.max(...have.map((r) => Math.abs(r.total as number)), 1);
  return (
    <div>
      {rows.map((r) => (
        <div className="rrow" key={r.period}><span className="muted">{r.period}</span>
          <div className="rtrack">{r.total != null && <b style={r.total >= 0 ? { left: "50%", width: `${(Math.abs(r.total) / max) * 50}%`, background: "linear-gradient(90deg,color-mix(in srgb,var(--gain) 45%,transparent),var(--gain))" } : { right: "50%", width: `${(Math.abs(r.total) / max) * 50}%`, background: "linear-gradient(270deg,color-mix(in srgb,var(--loss) 45%,transparent),var(--loss))" }} />}</div>
          <span className={r.total == null ? "faint" : r.total >= 0 ? "pos" : "neg"} style={{ textAlign: "right", fontWeight: 600, whiteSpace: "nowrap" }} title={r.withheld || undefined}>{r.total == null ? (r.withheld ? "held back" : "n/a") : signed(r.total)}</span></div>
      ))}
      {rows.some((r) => r.total == null) && <p className="faint" style={{ fontSize: "var(--fs-12)", margin: "10px 0 0" }}>“n/a” means this company's price history does not cover that period.{rows.some((r) => r.withheld) && " “Held back” means the dividend part of that figure did not pass our check against the company's own earnings, so we do not show it rather than show a number we cannot stand behind."}</p>}
    </div>
  );
}

/* ---------------- Financials ---------------- */
/** Missing financial years between the shown ones ("FY14 to FY24"), so columns that are not consecutive are never read as if they were (task #190). */
export function yearGaps(periods: string[]): string[] {
  const ys = periods.map((p) => /^FY(\d{2})$/.exec(p)).map((m) => (m ? Number(m[1]) : NaN));
  const out: string[] = [];
  for (let i = 1; i < ys.length; i++) {
    const a = ys[i - 1], b = ys[i];
    if (Number.isFinite(a) && Number.isFinite(b) && b - a > 1) out.push(b - a === 2 ? `FY${String(a + 1).padStart(2, "0")}` : `FY${String(a + 1).padStart(2, "0")} to FY${String(b - 1).padStart(2, "0")}`);
  }
  return out;
}

/** Task #907: one line per period shown blank because its figures were exactly an earlier period's ("Mar 2026: same figures as Mar 2025; being checked"). */
export function blankedNotes(t?: Pick<Table, "blanked"> | null): string[] {
  return (t?.blanked || []).map((b) => `No figures shown for ${b.period}: ${b.reason.charAt(0).toLowerCase()}${b.reason.slice(1)} against the company's own filing, so nothing on this page is worked out from it.`);
}

export function FinancialsSection({ f: page, lender = false }: { f?: Financials; lender?: boolean }) {
  // task #502 (R9): Quarterly | Yearly and Consolidated | Standalone are the report's one setting, shared with 06 Trends (lib/reportView); the statement
  // tab stays this section's own. Quarterly figures exist for profit and loss only, so the balance sheet and cash flow are yearly.
  // 25 Dec 2026: the three statements stand one below the other, so there is no statement tab. Quarterly figures exist for profit and loss only; the
  // balance sheet and the cash flow are yearly whatever the period is.
  const [period, setPeriod] = useReportPeriod();
  const basis = useBasis(page?.meta.symbol ?? ""), sym = page?.meta.symbol ?? "";
  // Task #190: the reader can switch THIS section between consolidated and standalone accounts (the rest of the page keeps its own basis).
  // The other basis is asked for only when its button is pressed (asking for an unstored basis makes the server build it). Its figures are shown only
  // once an answer for exactly that basis is here: never the previous basis's numbers under the new label (the reason the old switch was removed).
  const [chosen, setChosen] = useReportBasis(sym);   // task #502 (R9): shared with 06 Trends
  const wantOther = !!page && chosen != null && chosen !== page.meta.statement;
  const other = useSection<Financials>(sym, "financials", wantOther, chosen ?? undefined);
  const otherReady = wantOther && other.data?.meta.symbol === sym && other.data.meta.statement === chosen ? other.data : undefined;
  const f = wantOther ? otherReady : page;
  const shownBasis: Basis | undefined = f?.meta.statement;
  const empty = (x?: Financials) => !!x && x.yearly.pl.periods.length === 0 && x.quarterly.pl.periods.length === 0;
  // a basis found to have no statements stays greyed out (with its reason) for this company, also after switching back
  const [none, setNone] = useState<string[]>([]);
  useEffect(() => { if (otherReady && empty(otherReady) && chosen && !none.includes(sym + ":" + chosen)) setNone((n) => [...n, sym + ":" + chosen]); }, [otherReady, chosen, sym, none]);
  const isNone = (b: Basis) => none.includes(sym + ":" + b) || (b === chosen && !!otherReady && empty(otherReady));
  const noneFor: Basis | null = chosen && isNone(chosen) ? chosen : null;
  // A company whose consolidated accounts are short (an insurer that began consolidating lately, a merger) often has a longer standalone history:
  // look at it quietly, and switch to it unless the reader has chosen. The switch is shown on the page and one press undoes it.
  const years = page?.yearly.pl.periods.length ?? 0;
  const alt = useSection<Financials>(sym, "financials", !!page && basis === "consolidated" && years > 0 && years < 5 && !wasChosen(sym), "standalone");
  const altYears = alt.data?.yearly.pl.periods.length ?? 0;
  useEffect(() => { if (basis === "consolidated" && years > 0 && altYears >= years + 2) setBasis(sym, "standalone", true); }, [basis, years, altYears, sym]);
  if (!page) return <section className="block"><SectionHead id="financials" no="Financials" icon="bars" tier="basic" /><div className="skeleton" style={{ height: 380 }} /></section>;
  const name = (b: Basis) => (b === "consolidated" ? "Consolidated" : "Standalone");
  const active: Basis = chosen ?? page.meta.statement;
  const basisSeg = (
    <div className="seg" role="group" aria-label="Accounts: consolidated or standalone">
      {(["consolidated", "standalone"] as Basis[]).map((b) => {
        const off = isNone(b);
        return <button key={b} type="button" aria-pressed={active === b} disabled={off && active !== b}
          title={b === "consolidated" ? "The group: the company and its subsidiaries together" + (off ? ". Not available for this company." : "") : "The parent company alone, without its subsidiaries" + (off ? ". Not available for this company." : "")}
          onClick={() => setChosen(b === page.meta.statement ? null : b)}>{name(b)}</button>;
      })}
    </div>);
  // the chosen basis is still loading, failed, or has no statements: the section says which, with the switch still there to go back
  if (!f || noneFor) {
    const why = noneFor ? `${name(noneFor)} statements are not available for this company in our data sources, so this section can only show ${page.meta.statement} accounts.`
      : other.isError ? `${name(chosen as Basis)} accounts could not be loaded right now (${other.error?.status === 503 ? "the data provider did not answer" : "please try again in a moment"}). The ${page.meta.statement} accounts are still here: press ${name(page.meta.statement)}.`
        : `Loading ${(chosen as Basis)} accounts…`;
    return (
      <section className="block">
        <SectionHead id="financials" no="Financials" icon="bars" tier="basic" sub={`${name(chosen as Basis)}, ₹ crore. L Cr = lakh crore. FY = April–March.`} />
        <div className="card acc acc-key">
          <div className="tools"><span className="faint" style={{ fontSize: "var(--fs-13)" }}>Accounts</span><div className="tools-r">{basisSeg}</div></div>
          <p className={noneFor || other.isError ? "muted" : "faint"} role="status" style={{ fontSize: "var(--fs-14)", margin: "6px 0 0" }}>{why}</p>
          {!noneFor && !other.isError && <div className="skeleton" style={{ height: 320, marginTop: 14 }} />}
        </div>
      </section>);
  }
  const tiles = finTiles(f), q = period === "q" && f.quarterly.pl.periods.length > 0, pl = q ? f.quarterly.pl : f.yearly.pl, bs = f.yearly.bs, cf = f.yearly.cf;
  const small = (t: React.ReactNode, k: string) => <p key={k} className="faint st-note">{t}</p>;
  // each table says what is missing from it, right under its own name
  const plNotes = [f.perShareNote, ...blankedNotes(pl), ...(q ? [staleNote(pl)] : []), ...withheldNotes(pl), ...flaggedNotes(pl), ...(q ? quarterGaps(pl.periods).map((g) => `No ${shownBasis} figures for the ${g} quarter in our data sources, so nothing is compared with it.`) : [yearEndNote(pl.periods, pl.periodEnds), ...yearGaps(pl.periods).map((g) => `No ${shownBasis} figures for ${g} in our data sources: the columns on either side are not consecutive years.`)])].filter(Boolean) as string[];
  const other2 = (t: Table) => [...blankedNotes(t), ...yearGaps(t.periods).map((g) => `No ${shownBasis} figures for ${g} in our data sources: the columns on either side are not consecutive years.`),
    ...(t.periods.length > 0 && t.periods.length + 2 < f.yearly.pl.periods.length ? [`Our data sources hold ${t.periods.length} year${t.periods.length === 1 ? "" : "s"} of this statement, against ${f.yearly.pl.periods.length} years of profit and loss.`] : [])];
  const go = (id: string) => (e: React.MouseEvent) => { e.preventDefault(); document.getElementById(id)?.scrollIntoView({ block: "start", behavior: matchMedia("(prefers-reduced-motion: reduce)").matches ? "auto" : "smooth" }); };
  return (
    <section className="block">
      <SectionHead id="financials" no="Financials" icon="bars" tier="basic" sub={`${f.meta.statement === "consolidated" ? "Consolidated" : "Standalone"}, ₹ crore. L Cr = lakh crore. FY = April–March. Point at or tap a row's name for what it means.`} simple={(() => { const [rv, np, , mg] = tiles; return rv.delta != null && np.delta != null ? { tone: np.delta >= 0 ? "good" : "warn", text: <>Sales {rv.delta >= 0 ? "grew" : "fell"} {nf(Math.abs(rv.delta), 1)}% last year and profit {np.delta >= 0 ? "rose" : "fell"} {nf(Math.abs(np.delta), 1)}%.{typeof mg.value === "number" && <> Out of every ₹100 of sales, about ₹{nf(mg.value, 1)} is kept as profit.</>}</> } : null; })()}
        how={<>        <p>Each row is a line from the company's filed statements, in ₹ crore; the newest period is on the right. Yearly shows financial years
          (April to March); Quarterly shows the last quarters of the profit and loss, the only statement filed every quarter in full. The change in a cost is
          in grey, because a cost that rises is neither good nor bad by itself. Consolidated counts the company with its subsidiaries; Standalone counts
          the parent company alone. Both settings are shared with 06 Trends.</p>
        <p>Point at, tap or move the keyboard focus to a row's name to see what the line means.</p></>} />
      <ProviderMark mark={f.provider} />{/* task #923: results due and not in FinLit's data after the feed ended */}
      <div className="fin-top">
        <div className="fstrip" role="list" aria-label="Key figures, latest year">{tiles.map((t) => { const n = t.series.length, a = t.series[n - 1], b = t.series[n - 2], c = t.k === "Operating cash" ? cashWords(a, b) : null, w = t.k === "Net profit" ? lossWords(a, b) : c ? { text: c, tone: (a ?? 0) > (b ?? 0) ? "up" : "down" } : null; return (
          <div className="fs-c" role="listitem" key={t.k}>
            <p className="fs-k"><Icon name={t.icon} />{t.k} · {capFirst(t.fy)}</p>
            <p className="fs-v"><b>{t.value == null ? "—" : t.unit === "cr" ? rs(t.value) + " Cr" : num(t.value) + "%"}</b>{w ? <span className={"chip " + (w.tone === "down" ? "down" : "up")}>{w.text}</span> : t.delta == null ? null : <span className={"chip " + (t.delta >= 0 ? "up" : "down")}>{signed(t.delta, 1, t.suffix)} YoY</span>}</p>
            <Spark values={t.series} color="var(--c1)" w={84} h={28} />
          </div>); })}
        </div>
      </div>
      {!chosen && wasAutomatic(sym) && basis === "standalone" && small(<>Showing standalone accounts ({f.yearly.pl.periods.length} years) because this company's consolidated accounts cover far fewer. Press Consolidated to see the group's accounts.</>, "auto")}
      {shownBasis && shownBasis !== basis && chosen && small(<>This section now shows {shownBasis} accounts; the rest of this page uses {basis} accounts.</>, "basis")}
      {f.yearly.pl.periods.length > 0 && f.yearly.pl.periods.length < 5 && (chosen || !wasAutomatic(sym)) && small(<>Only {f.yearly.pl.periods.length} year{f.yearly.pl.periods.length === 1 ? "" : "s"} of {shownBasis} statements are available for this company (it may be newly listed, or have started publishing these accounts recently).</>, "few")}
      <div className="st-bar">
        <nav className="st-jump" aria-label="In this section"><a href="#fin-pl" onClick={go("fin-pl")}>Profit &amp; loss</a><a href="#fin-bs" onClick={go("fin-bs")}>Balance sheet</a><a href="#fin-cf" onClick={go("fin-cf")}>Cash flow</a><a href="#fin-charts" onClick={go("fin-charts")}>Charts</a></nav>
        <span className="st-to">Estimates are in <a href="#forecast" onClick={go("forecast")}>{sectionNo("forecast")} Forecast</a></span>
        {basisSeg}
      </div>
      <StatementTable kind={q ? "q" : "pl"} t={pl} lender={lender} notes={plNotes.map((t) => small(t, t))} tools={
        <div className="seg seg-period" role="group" aria-label="Period: quarterly or yearly"><button aria-pressed={q} onClick={() => setPeriod("q")} title="Profit and loss for each quarter">Quarterly</button><button aria-pressed={!q} onClick={() => setPeriod("a")} title={yearEndNote(f.yearly.pl.periods, f.yearly.pl.periodEnds) ? "Each financial year, named by the year it ends in" : "Each financial year (April to March)"}>Yearly</button></div>} />
      {bs.periods.length > 0 ? <StatementTable kind="bs" t={bs} lender={lender} notes={other2(bs).map((t) => small(t, t))} /> : <div className="card acc st-card" id="fin-bs"><div className="st-h"><h3>Balance sheet</h3></div><p className="muted">No {shownBasis} balance sheet for this company in our data sources yet.</p></div>}
      {cf.periods.length > 0 ? <StatementTable kind="cf" t={cf} lender={lender} notes={other2(cf).map((t) => small(t, t))} /> : <div className="card acc st-card" id="fin-cf"><div className="st-h"><h3>Cash flow</h3></div><p className="muted">No {shownBasis} cash flow statement for this company in our data sources yet.</p></div>}
      <StatementCharts f={f} quarterly={q} />
    </section>
  );
}

void MINUS;
