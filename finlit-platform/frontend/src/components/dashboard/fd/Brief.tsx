// Task #748 P4 (the Dashboard developer pack of 16 Dec 2026, 01 spec §05): 05 Market brief. A timeline Before open · At the open · Now ·
// After close (the body keeps one height when switching on a desktop), a lead sentence in the serif face and one plain line, the "What it
// means for you" panel (your money today beside the Nifty 50; Dragging, Lifting, Watch and Today rows whose chips open the company) and four
// tiles (a swipe row on a phone). "Read the full brief →" and the header's expand open every moment in the side panel with four more tiles.
// Built only from FinLit's stored figures (index feed, overseas closes, FII / DII, IPO, your holdings); every sentence describes, none advises.
import { useEffect, useLayoutEffect, useRef, useState, type ReactNode } from "react";
import { Link } from "react-router";
import { useQuery } from "@tanstack/react-query";
import { apiGet } from "../../../lib/api";
import { isLive, useIndices } from "../../../lib/indices";
import { useFlows } from "../../../lib/flows";
import { useIpos } from "../../../lib/ipo";
import { ipoLists } from "../../../lib/fdNews";
import { breadth, lvl, pct } from "../../../lib/fdMarket";
import { MINUS } from "../../../lib/format";
import { shortName } from "../../../lib/companyLabel";   // task 748 rework: no "Limited" in a one-line name
import { useCo } from "../../../lib/fdNames";
import type { WorldRow } from "../../../lib/worldRows";
import type { Row } from "../../../lib/screener";
import { Icon } from "../../../lib/icons";
import { STAGES, contribs, dayLead, dm, flowWords, hhmm, istDay, istMinutes, openLead, preLead, sizeLine, stageAt, stale, vsNifty, weekday, type Stage } from "../../../lib/fdBrief";
import { FdInfo, useFdDrawer } from "./Kit";
import { RetryButton, Waiting } from "../../LoadState";   // a slow wait says so; a failure offers Retry (task #748 rework)
import type { MoneyData } from "./Money";
import type { WeekData } from "./Week";

const cls = (v: number | null | undefined) => (v == null || Math.abs(v) < 0.005 ? undefined : v > 0 ? "fd-up" : "fd-dn");
const useWorld = () => useQuery<{ rows: WorldRow[] }>({ queryKey: ["global-markets"], queryFn: () => apiGet("/api/global-markets"), staleTime: 300_000, retry: 1 }).data?.rows;
// Task #748 (18 Dec, point 3): a chip names the company (no "Ltd"); the code and the full name are on hover. D-05 / U-08 kept: a BSE code is never a name.
const signRs = (v: number) => `${v > 0 ? "+" : v < 0 ? MINUS : ""}₹${Math.round(Math.abs(v)).toLocaleString("en-IN")}`;

/** The header: "Updated 10:25 IST", the expand button (desktop) and the ⋯ menu. */
export function BriefTools({ menu, ...c }: Ctx & { menu: ReactNode }) {
  const onExpand = useOpenBrief(c), idx = useIndices(), t = hhmm(idx.data?.items.find((x) => x.code === "NIF50")?.time), [open, setOpen] = useState(false), box = useRef<HTMLDivElement>(null);
  return (
    <div className="fd-m-tools fd-w-tools">
      {t && <span className="fd-asof" title="The time of the latest index level the brief is built from">Updated {t} IST</span>}
      <button type="button" className="fd-ib fd-hs" aria-label="Expand Market brief" title="Expand" onClick={onExpand}><Icon name="expand" size={16} /></button>
      <div className="fd-m-more" ref={box} onBlur={(e) => { if (!box.current?.contains(e.relatedTarget as Node)) setOpen(false); }}>
        <button type="button" className="fd-ib" aria-label="More for Market brief" aria-haspopup="menu" aria-expanded={open} onClick={() => setOpen(!open)} onKeyDown={(e) => { if (e.key === "Escape") setOpen(false); }}><Icon name="more" size={16} /></button>
        {open && <div className="fd-menu fd-m-menu" role="menu" onClick={() => setOpen(false)}>{menu}</div>}
      </div>
    </div>
  );
}

type Ctx = { money: MoneyData; week: WeekData; rows: readonly Row[]; onMoney: () => void };
function Tile({ k, v, s, tip, off }: { k: string; v: ReactNode; s: ReactNode; tip?: string; off?: boolean }) {
  return <div className={"fd-btile" + (off ? " fd-btile-off" : "")}><span className="k">{k}{tip && <FdInfo text={tip} about={k} />}</span><b className="v">{v}</b><small className="s">{s}</small></div>;
}
function Chip({ sym, name, v }: { sym: string; name?: string | null; v: ReactNode }) {
  const c = useCo()(sym, name);   // the price universe names an ETF or a share the row has no name for
  return <Link className="fd-fchip" to={`/stocks/${encodeURIComponent(sym)}`} title={[c.full, c.code].filter(Boolean).join(" · ")}><b>{c.name}</b>{v}</Link>;
}

/** The four moments' content; `full` adds the four extra tiles of the full brief. */
function useBrief({ money, week, rows }: Omit<Ctx, "onMoney">) {
  const idx = useIndices(), world = useWorld(), fl = useFlows().data?.latest, ipos = useIpos().data;
  const it = idx.data?.items ?? [], get = (c: string) => it.find((x) => x.code === c);
  const nif = get("NIF50"), today = istDay();
  const b = breadth(rows as Row[]);
  const w = (k: string) => world?.find((r) => r.key === k);
  return { world, nif, mid: get("NIFMID100"), small: get("NIFSMA100"), vix: get("INDVIX"), b, w, fl, today, ipos, money, week, marketOpen: isLive(idx.data, nif), loaded: !!idx.data, failed: idx.isError && !idx.data, retry: idx.refetch };   // task #748 rework: yesterday's close never reads as "now"
}
type B = ReturnType<typeof useBrief>;

function UsTile({ d }: { d: B }) {
  const sp = d.w("sp500"), nq = d.w("nasdaq"), dj = d.w("dow");
  return <Tile k="US last night" v={<span className={cls(sp?.d1)}>S&amp;P 500 {pct(sp?.d1)}</span>} s={`Nasdaq ${pct(nq?.d1)} · Dow ${pct(dj?.d1)}`}
    tip={sp?.asOf ? `Close of ${dm(sp.asOf)} (New York).` : "The last US close."} />;
}
function AsiaTile({ d }: { d: B }) {
  const nk = d.w("nikkei"), hs = d.w("hangseng"), sh = d.w("shanghai");
  return <Tile k={`Asia${nk?.asOf ? ` · close of ${dm(nk.asOf)}` : ""}`} v={<span className={cls(nk?.d1)}>Nikkei {pct(nk?.d1)}</span>} s={`Hang Seng ${pct(hs?.d1)} · Shanghai ${pct(sh?.d1)}`}
    tip="Tokyo, Hong Kong and Shanghai, at their last close. FinLit stores Asia's closes once a day, so a live Asian move is not shown here." />;
}
function FlowTile({ d }: { d: B }) {
  const f = d.fl, cr = (v: number | null | undefined) => (v == null ? "–" : `${v > 0 ? "+" : v < 0 ? "−" : ""}₹${Math.round(Math.abs(v)).toLocaleString("en-IN")}`);
  if (!f) return <Tile k="FII · DII" v="–" s="Figures load after each trading day" />;
  return <Tile k={`FII · DII on ${weekday(f.d)}`} v={<><span className={cls(f.fii.net)}>{cr(f.fii.net)}</span> · <span className={cls(f.dii?.net)}>{cr(f.dii?.net)}</span> Cr</>}
    s={flowWords(f.fii.net, f.dii?.net) ?? "Net buying (+) or selling (−)"} tip={`NSE provisional figures, ${dm(f.d)}, cash market.`} />;
}
function NiftyTile({ d, closed }: { d: B; closed: boolean }) {
  const n = d.nif, t = hhmm(n?.time);
  return <Tile k={closed ? "Nifty 50 at the close" : "Nifty 50 now"} v={lvl(n?.close)} s={<><span className={cls(n?.changePct)}>{pct(n?.changePct)}</span>{n?.points != null && ` · ${n.points > 0 ? "+" : n.points < 0 ? "−" : ""}${Math.abs(n.points).toFixed(2)} pts`}</>}
    tip={closed ? `The close of ${n?.date ? dm(n.date) : "the last session"}.` : `Live index level${t ? ` at ${t} IST` : ""}.`} />;
}
function Extra({ d }: { d: B }) {
  const inr = d.w("usdinr"), au = d.w("gold"), br = d.w("brent"), brOff = stale(br?.asOf, d.today);
  return <>
    <Tile k="Rupee" v={inr?.last != null ? `₹${inr.last.toFixed(2)} per $` : "–"} s={<><span className={cls(inr?.d1 == null ? null : -inr.d1)}>{pct(inr?.d1)}</span>{inr?.asOf ? ` on ${dm(inr.asOf)}` : ""}{inr?.d1 != null && Math.abs(inr.d1) >= 0.005 ? ` (rupee ${inr.d1 > 0 ? "weaker" : "stronger"})` : ""}</>} tip={`${inr?.source ?? "FBIL"} reference rate.`} />
    <Tile k="Gold" v={au?.last != null ? `US$${Math.round(au.last).toLocaleString("en-IN")}/oz` : "–"} s={<><span className={cls(au?.d1)}>{pct(au?.d1)}</span>{au?.asOf ? ` on ${dm(au.asOf)}` : ""}</>} tip="International spot price." />
    <Tile k="Brent crude" off={brOff} v={br?.last != null ? `US$${br.last.toFixed(2)}` : "–"} s={brOff ? `Last update ${br?.asOf ? dm(br.asOf) : "not known"}, so today's move is not known` : <><span className={cls(br?.d1)}>{pct(br?.d1)}</span>{br?.asOf ? ` on ${dm(br.asOf)}` : ""}</>}
      tip={brOff ? "The crude feed has not updated for more than four days. Shown greyed until fresh data arrives." : "Brent crude, US$ a barrel."} />
    <Tile k="India VIX" v={lvl(d.vix?.close)} s={d.vix?.changePct == null ? "Expected swings" : `${pct(d.vix.changePct)}: expected swings ${d.vix.changePct < 0 ? "a little calmer" : d.vix.changePct > 0 ? "a little wider" : "unchanged"}`} tip="NSE's volatility index: the market's expected swing over the next 30 days." />
  </>;
}

export function ForYou({ d, onMoney }: { d: B; onMoney: () => void }) {
  const t = d.money.classes.total, mine = t.todayPct, nif = d.nif?.changePct ?? null;
  const adding = !!d.money.adding;   // task #660 (W1): no figure of the day before shares, funds and ETFs are all in
  const { drag, lift } = adding ? { drag: [], lift: [] } : contribs([...d.money.eq.map((r) => ({ sym: r.sym, rs: r.todayRs })), ...d.money.etfRows.filter((e) => e.held).map((e) => ({ sym: e.sym, rs: e.rs }))]);
  const names = new Map([...d.money.eq.map((r) => [r.sym, r.name] as const), ...d.money.etfRows.map((e) => [e.sym, e.name] as const)]);
  const watch = [...d.money.eq].filter((r) => r.today != null).sort((a, b) => Math.abs(b.today as number) - Math.abs(a.today as number))[0];
  const ipo = ipoLists(d.ipos ?? [], d.today).open.filter((i) => i.closeDate === d.today);
  const top = [...ipo].sort((a, b) => (b.details?.subscription?.overall ?? 0) - (a.details?.subscription?.overall ?? 0))[0];
  const nRes = d.week.mineN, hasMoney = t.value != null && t.value > 0;
  return (
    <div className="fd-fy">
      <div className="fd-fy-h"><b>What it means for you</b><span>Shares and ETFs, {d.marketOpen ? "live" : "at the close"}{hhmm(d.nif?.time) ? ` ${hhmm(d.nif?.time)} IST` : ""}</span></div>
      <div className="fd-fy-g">
        <button type="button" className="fd-fy-me" onClick={onMoney} aria-label="Your money today: go to Your money">
          <span className="k">Your money today</span>
          {hasMoney ? <><b className={"v " + (cls(mine) ?? "")}>{pct(mine)}</b><span className={"a " + (cls(t.today) ?? "")}>{t.today == null ? "–" : signRs(t.today)}</span>
            <small className="c">Nifty 50 {pct(nif)}{vsNifty(mine, nif) ? ` · ${vsNifty(mine, nif)}` : ""}</small></>
            : <small className="c">{adding ? "Adding up…" : "Add a portfolio to see your day here."}</small>}
        </button>
        <div className="fd-fy-rows">
          <div className="fd-fy-r"><span className="fd-fy-k fd-dn">▼ Dragging</span><div className="fd-fy-v">{drag.length ? drag.map((x) => <Chip key={x.sym} sym={x.sym} name={names.get(x.sym)} v={<span className="fd-dn">{signRs(x.rs)}</span>} />) : <span className="fd-fy-n">{adding ? "Adding up…" : "Nothing you hold is down today"}</span>}</div></div>
          <div className="fd-fy-r"><span className="fd-fy-k fd-up">▲ Lifting</span><div className="fd-fy-v">{lift.length ? lift.map((x) => <Chip key={x.sym} sym={x.sym} name={names.get(x.sym)} v={<span className="fd-up">{signRs(x.rs)}</span>} />) : <span className="fd-fy-n">{adding ? "Adding up…" : "Nothing you hold is up today"}</span>}</div></div>
          {watch && <div className="fd-fy-r"><span className="fd-fy-k">Watch</span><div className="fd-fy-v"><Chip sym={watch.sym} name={watch.name} v={<span className={cls(watch.today)}>{pct(watch.today)}</span>} /><span className="fd-fy-n">The biggest move among your shares today</span></div></div>}
          <div className="fd-fy-r"><span className="fd-fy-k">Today</span><div className="fd-fy-v">
            <span className="fd-fy-t">{ipo.length ? <><b>{ipo.length === 1 ? "1 IPO closes" : `IPO closing today: ${ipo.length}`}</b>{top?.details?.subscription?.overall != null ? ` · ${shortName(top.name)} ${top.details.subscription.overall.toFixed(2)}× subscribed` : ""}</> : "No IPO closes today"}</span>
            <span className="fd-fy-t">{d.week.loading ? "Loading results dates…" : nRes ? `${nRes} of your companies report results this week` : "No results from your companies this week"}</span>
          </div></div>
        </div>
      </div>
    </div>
  );
}

function Moment({ k, d, full, onMoney }: { k: Stage; d: B; full: boolean; onMoney: () => void }) {
  const closed = !d.marketOpen && !!d.nif?.date;
  if (k === "pre") {
    const p = preLead(d.world);
    return <><p className="fd-blead fd-serif">{p.lead}</p><p className="fd-bline">{p.line}</p>
      <div className="fd-btiles"><UsTile d={d} /><AsiaTile d={d} /><FlowTile d={d} />{full ? <Extra d={d} /> : <Tile k="GIFT Nifty" off v="–" s="Not on FinLit yet" tip="NSE IX's GIFT Nifty, the usual pre-open hint, needs a data feed FinLit does not have yet." />}</div></>;
  }
  if (k === "open") {
    const o = openLead(d.nif, closed), n = d.nif;
    return <><p className="fd-blead fd-serif">{o.lead}</p>{o.line && <p className="fd-bline">{o.line}</p>}
      <div className="fd-btiles">
        <Tile k="Open" v={lvl(n?.open)} s={o.prev != null && n?.open != null ? <><span className={cls(n.open - o.prev)}>{pct(((n.open - o.prev) / o.prev) * 100)}</span> vs the previous close {lvl(o.prev)}</> : "–"} />
        <Tile k={closed ? "Day's high" : "High so far"} v={lvl(n?.high)} s={o.prev != null && n?.high != null ? <><span className={cls(n.high - o.prev)}>{pct(((n.high - o.prev) / o.prev) * 100)}</span> vs the previous close</> : "–"} />
        <Tile k={closed ? "Day's low" : "Low so far"} v={lvl(n?.low)} s={o.prev != null && n?.low != null ? <><span className={cls(n.low - o.prev)}>{pct(((n.low - o.prev) / o.prev) * 100)}</span> vs the previous close</> : "–"} />
        <Tile k={closed ? "Close vs open" : "Now vs open"} v={n?.close != null && n.open != null ? <span className={cls(n.close - n.open)}>{`${n.close - n.open > 0 ? "+" : n.close - n.open < 0 ? "−" : ""}${Math.abs(n.close - n.open).toFixed(2)} pts`}</span> : "–"} s={n?.close != null && n.open != null ? `${lvl(n.close)} against the open ${lvl(n.open)}` : "–"} />
        {full && <Extra d={d} />}
      </div></>;
  }
  if (k === "close" && !closed) return <div className="fd-bempty"><Icon name="clock" size={18} /><b>The closing brief comes after 15:30 IST</b><span>With the day's move, the biggest moves in your portfolio and the FII / DII figures.</span></div>;
  const shut = k === "close" || closed;   // Now, once the market has closed, reads as the close
  const l = dayLead(d.nif, d.b, shut), s = sizeLine(d.nif, d.mid, d.small);
  return <><p className="fd-blead fd-serif">{l.lead}</p>{(l.line || s) && <p className="fd-bline">{[l.line, s].filter(Boolean).join(" ")}</p>}
    <ForYou d={d} onMoney={onMoney} />
    <div className="fd-btiles"><NiftyTile d={d} closed={shut} /><AsiaTile d={d} /><UsTile d={d} /><FlowTile d={d} />{full && <Extra d={d} />}</div></>;
}

const DESK = 900;   // the steady height is a desktop rule (the pack: innerWidth >= 900)
/** The section's body. */
export function BriefBody({ money, week, rows, onMoney }: Ctx) {
  const d = useBrief({ money, week, rows });
  const auto = stageAt(istMinutes(), d.today, d.nif?.date ?? null);
  const [pick, setPick] = useState<Stage | null>(null), k = pick ?? auto;
  const box = useRef<HTMLDivElement>(null), [minH, setMinH] = useState(0), before = useRef<number | null>(null), openFull = useOpenBrief({ money, week, rows, onMoney });
  // The pack (01 §05, the preview's renderBrief): the body keeps its natural height; only when the reader switches moments on a desktop does it
  // hold the taller of the two, so the tiles below do not jump. Task #748 rework (17 Dec 2026): it used to keep the tallest height a
  // ResizeObserver ever saw from the first paint (a narrow or loading layout), which left a ~520 px gap under the tiles on every tab (min-height 943px).
  const choose = (s: Stage) => { before.current = box.current && window.innerWidth >= DESK ? box.current.offsetHeight : null; setPick(s); };
  useLayoutEffect(() => {
    const el = box.current, h0 = before.current; before.current = null;
    if (!el || h0 == null) return;
    el.style.minHeight = ""; const h1 = el.offsetHeight;
    setMinH((m) => Math.max(m, h0, h1));
  }, [k]);
  useEffect(() => { const f = () => setMinH(0); window.addEventListener("resize", f); return () => window.removeEventListener("resize", f); }, []);   // a new width: the natural height again
  const time = (s: Stage) => (s === "pre" ? "until 09:15" : s === "open" ? "09:15" : s === "now" ? (d.marketOpen ? hhmm(d.nif?.time) ?? "live" : "closed") : "from 15:30");
  return (
    <div className="fd-bf">
      <div className="fd-btl" role="tablist" aria-label="Moments of the day">
        {STAGES.map((s) => <button key={s.k} type="button" role="tab" aria-selected={k === s.k} className={k === s.k ? "on" : undefined} onClick={() => choose(s.k)}>{s.l}<small>{time(s.k)}</small></button>)}
      </div>
      <div className="fd-bbody" ref={box} role="tabpanel" aria-label={STAGES.find((s) => s.k === k)?.l} style={minH ? { minHeight: minH } : undefined}>
        {!d.loaded ? (d.failed ? <p className="fd-wnone" role="status">The index levels could not be loaded just now, so the brief waits for them. <RetryButton retry={d.retry} /></p>
          : <Waiting className="fd-wnone" role="status" retry={d.retry}>Loading the market brief…</Waiting>) : <Moment k={k} d={d} full={false} onMoney={onMoney} />}
      </div>
      <div className="fd-blinks"><button type="button" className="fd-lk fd-bfull" onClick={openFull} aria-haspopup="dialog">Read the full brief <span aria-hidden="true">→</span></button></div>
    </div>
  );
}
/** Every moment of the day, newest first, with the extra tiles (the pack's expanded brief). It reads the figures itself, so it stays current while open. */
export function FullBrief({ money, week, rows, onMoney }: Ctx) {
  const d = useBrief({ money, week, rows });
  const closed = !d.marketOpen && !!d.nif?.date;
  const ks: Stage[] = closed ? ["close", "open", "pre"] : ["now", "open", "pre"];
  const head = (k: Stage) => (k === "now" ? `Now · ${hhmm(d.nif?.time) ?? ""} IST` : k === "close" ? `After the close${d.nif?.date ? ` · ${dm(d.nif.date)}` : ""}` : k === "open" ? "At the open · 09:15" : "Before the open");
  return (
    <div className="fd-bf fd-bfullp">
      {ks.map((k) => <section key={k} className="fd-bsec"><h3 className="fd-lbl">{head(k)}</h3><Moment k={k} d={d} full onMoney={onMoney} /></section>)}
      <p className="fd-fa">Built automatically from FinLit's stored figures. Each figure's source and time is behind its (i). Information only, not investment advice.</p>
    </div>
  );
}
/** Opens the full brief in the side panel (the header's expand and "Read the full brief →"). */
export function useOpenBrief({ money, week, rows, onMoney }: Ctx) {
  const idx = useIndices(), dr = useFdDrawer(), day = idx.data?.items.find((x) => x.code === "NIF50")?.date;
  return () => dr.open({ title: `Market brief · ${day ? `${weekday(day).slice(0, 3)} ${dm(day)}` : "today"}`, body: <FullBrief money={money} week={week} rows={rows} onMoney={() => { dr.close(); onMoney(); }} /> });
}
