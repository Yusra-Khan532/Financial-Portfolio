// Task #710 part B (Results page rework, pack of 13 Dec 2026, 01 §10, §11, §13): the Industries view. Title "N groups with enough results to compare" with its
// i, the "4 things to know" pill (four dots; hover or click opens the panel), one table in three coloured sections whose every heading sorts and has the live
// page's i, the first 20 groups then "Show all", and a row's panel (How its companies did, Results vs share prices, Biggest companies that declared). No row
// opens by itself. On a phone: group cards, a bottom sheet for the 4 things and for every i. The data logic (Sector Rotation and Sector Pulse joined on one
// name key, results against prices, the member's groups) is the one IndustriesView used. Figures are the server's. Describes; never advice.
import { Fragment, useEffect, useMemo, useRef, useState } from "react";
import { useSearchParams } from "react-router";
import { useQuery } from "@tanstack/react-query";
import { ApiError, apiGet } from "../../../lib/api";
import { usePortfolio } from "../../../lib/portfolio";
import { useNseName } from "../../../lib/taxonomy";
import { displayName } from "../../../lib/displayName";
import { BOX, WORD, keyOf } from "../../../lib/pulsePack";
import { useQuarterResults, type QRow } from "../../../lib/qresults";
import { RetryButton, Waiting } from "../../LoadState";
import { useRotationMap, type RotationRow } from "../../../lib/rotation";
import { useSectorBoard, type GroupRow as PulseRow } from "../../../lib/sectors";
import { agreeOf, nameKey, type Ind } from "../pack/IndustriesView";
import { I7, Sheet, TipScope, useNarrow, useOutside, useTipSlot } from "./Tip710";
import { GROUPS_FOOT, TIPS } from "./texts710b";
import {
  FIRST_N, ISORT_DEFAULT, comparableGroups, coFull, coTitle, groupsTip, insightsOf, n0, nextISort, pct, perfRows, rpText, showAllLabel, sortGroups, tone, visibleGroups,
  type Agree, type GroupRow, type ISort, type ISortKey, type Insight, type RotWord,
} from "./logic710b";
import "../../../styles/results710b.css";

export type { Ind };
const LOCK_TEXT = "Each company's verdict is part of every paid plan.";
const VCLS: Record<string, string> = { Strong: "v-strong", Good: "v-good", "In line": "v-inline", Weak: "v-weak", Poor: "v-poor", Loss: "v-loss" };
const ROTC: Record<string, string> = { "↗ Ahead and gaining": "c-good", "→ Ahead but slowing": "c-watch", "↘ Behind and slowing": "c-bad", "↑ Behind but gaining": "c-info" };
const PULC: Record<string, string> = { "Rising together": "p-good", "Bouncing back after a deep fall": "p-teal", "Bouncing back": "p-teal", "Losing steam": "p-gold", "Below trend": "p-bad" };
const RPC: Record<string, string> = { Agree: "a-agree", "Prices lag": "a-lag", Mixed: "a-mixed", "Prices run ahead": "a-ahead" };
const rotWord = (r: RotationRow | undefined): RotWord | null => { const b = r?.corner && r.corner !== "middle" ? BOX[r.corner] : undefined; return b ? (`${b.arrow} ${b.word}` as RotWord) : null; };   // an unknown corner reads as no reading, never a crash

function VsLabel({ v }: { v: GroupRow["vs"] }) {
  if (v === undefined) return <span className="b7-paid" title="Part of every paid plan">Paid plans</span>;
  if (v === null) return <span className="b7-na" title="Too few companies with figures to compare">–</span>;
  return <span className={"b7-vm " + (v === "Ahead" ? "vm-ahead" : v === "Behind" ? "vm-behind" : "vm-inline")}>{v}</span>;
}
const Chip = ({ v, map, none = "No reading", why }: { v: string | null; map: Record<string, string>; none?: string; why?: string }) =>
  v ? <span className={"b7-ch " + (map[v] ?? "c-none")}>{v}</span> : <span className="b7-ch c-none" title={why}>{none}</span>;
const Fig = ({ v, locked }: { v: number | null | undefined; locked: boolean }) =>
  locked ? <span className="b7-paid" title="Part of every paid plan">Paid plans</span> : <span className={tone(v)}>{pct(v)}</span>;
const Chev = () => <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.4" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true"><path d="m6 9.5 6 6 6-6" /></svg>;

/** The four lines of the "4 things to know" panel; each opens to its text and the groups it names (a group opens its row in the table). */
function Insights({ items, opened, setOpened, onGroup }: { items: Insight[]; opened: Set<string>; setOpened: (s: Set<string>) => void; onGroup: (name: string) => void }) {
  return <>{items.map((x) => {
    const on = opened.has(x.id);
    return <div key={x.id} className={"b7-ins ins-" + x.id}>
      <button type="button" className="b7-ins-r" aria-expanded={on} onClick={() => { const n = new Set(opened); if (on) n.delete(x.id); else n.add(x.id); setOpened(n); }}>
        <i className={"b7-dot d-" + x.id} aria-hidden="true" /><span className="b7-ins-t"><small>{x.kind}</small><b>{x.title}</b></span>
        <span className={"b7-cv" + (on ? " on" : "")}><Chev /></span></button>
      {on && <div className="b7-ins-b"><p>{x.text}</p>
        {x.groups.length ? <div className="b7-gch">{x.groups.map((g) => <button key={g.name} type="button" className="b7-gc" onClick={() => onGroup(g.name)}>{g.label}</button>)}</div>
          : <p className="b7-mut">No group this quarter.</p>}</div>}
    </div>;
  })}</>;
}

function FourThings({ items, onGroup, phone }: { items: Insight[]; onGroup: (n: string) => void; phone: boolean }) {
  const { open, setOpen } = useTipSlot();
  const [hover, setHover] = useState(false);
  const [opened, setOpened] = useState<Set<string>>(new Set());
  const wrap = useRef<HTMLDivElement>(null);
  useOutside("dots", wrap);
  const pinned = open === "dots", show = pinned || (hover && !phone && !open);
  const allOpen = opened.size === items.length;
  const openAll = <button type="button" className="b7-fb sm" onClick={() => setOpened(allOpen ? new Set() : new Set(items.map((x) => x.id)))}>{allOpen ? "Close all" : "Open all"}</button>;
  const go = (n: string) => { setOpen(null); setHover(false); onGroup(n); };
  return <div ref={wrap} className="b7-dotw" onMouseEnter={() => setHover(true)} onMouseLeave={() => setHover(false)}>
    <button type="button" className="b7-dots" aria-haspopup="dialog" aria-expanded={show} onClick={() => setOpen(pinned ? null : "dots")}>
      <span className="b7-dset" aria-hidden="true"><i className="b7-dot d-g" /><i className="b7-dot d-i" /><i className="b7-dot d-w" /><i className="b7-dot d-x" /></span>{phone ? "4 things" : "4 things to know"}</button>
    {phone ? pinned && <Sheet title="Four things to know" onClose={() => setOpen(null)} head={openAll}><Insights items={items} opened={opened} setOpened={setOpened} onGroup={go} /></Sheet>
      : show && <div className="b7-dpw" data-b7-pop=""><div className="b7-dpop" role="dialog" aria-label="Four things to know">
        <div className="b7-dp-h"><b>Four things to know</b>{openAll}<button type="button" className="b7-x" aria-label="Close" onClick={() => { setOpen(null); setHover(false); }}>×</button></div>
        <Insights items={items} opened={opened} setOpened={setOpened} onGroup={go} /></div></div>}
  </div>;
}

/** The biggest companies that declared: the 5 largest by market value (the server's order). */
function useBiggest(name: string, enabled: boolean) {
  return useQuarterResults({ industry: name, status: "declared", sort: "marketCap", dir: "desc", limit: 5 }, enabled);
}
type Big = { r: QRow & { verdict?: string | null }; go: () => void };
/** The company name first (send-back point 8, as in #246), its code on the small line. */
const bigName = (r: QRow) => coTitle(r);
const bigSub = (r: QRow) => (displayName(r.name) ? (/^\d+$/.test(r.symbol) ? `BSE ${r.symbol}` : r.symbol) : "");
/** What the Companies search box gets when a company is clicked: its code, or its name for a BSE-only company (the code alone is a number). */
const bigKey = (r: QRow) => (/^\d+$/.test(r.symbol) && r.name ? r.name : r.symbol);
const profitText = (r: QRow) => (r.loss && r.profitYoY == null ? "Loss" : pct(r.profitYoY));
const VLabel = ({ v }: { v: string | null | undefined }) => (v ? <span className={"b7-pill " + (VCLS[v] ?? "v-none")}>{v}</span> : <span className="b7-pill v-none">Not judged</span>);

/** One group's panel (01 §11): two cards. Phone: one column (01 §13, p06). */
function Panel({ i, g, phone, onCompany, onAll }: { i: Ind; g: GroupRow; phone: boolean; onCompany: (r: QRow) => void; onAll: () => void }) {
  const locked = i.medianRevenueYoY === undefined;
  const q = useBiggest(i.name, true);
  const rows = (q.data?.rows ?? []) as Big["r"][];
  const lockedRows = !!q.data?.locked || locked;
  const perf = perfRows(i);
  const all = <button type="button" className="b7-lnk end" onClick={onAll}>See all {n0(i.companies)} companies in {g.label} →</button>;
  const beat = i.beatShare == null ? "–" : `${Math.round(i.beatShare)}%`;
  const bigBody = lockedRows ? <p className="b7-mut b7-lock">{LOCK_TEXT}</p> : !rows.length ? (q.isLoading ? <Waiting className="b7-mut" retry={() => q.refetch()}>Loading…</Waiting>
    : q.isError ? <p className="b7-mut" role="alert">The companies could not be loaded. <RetryButton retry={() => q.refetch()} /></p>
    : <p className="b7-mut">No company in this group has declared yet.</p>) : null;
  if (phone) return <div className="b7-pc-d">
    <div className="b7-dh">How its companies did <I7 id={"perf-" + i.name} tip={TIPS.perf} /></div>
    {locked ? <p className="b7-mut b7-lock">Each group's figures are part of every paid plan. {n0(i.declared)} of {n0(i.companies)} companies have declared.</p> : <>
      <div className="b7-perfp">{perf.map((x) => <div key={x.key} className={x.key === "rev" ? "cl-rev" : "cl-np"}>
        <div className="b7-pr1"><span>{x.up}</span><span className="b7-bt"><i className={"b7-bf b-" + x.key} style={{ width: `${Math.max(1, Math.min(100, x.share ?? 0))}%` }} /></span><b>{x.share == null ? "–" : `${Math.round(x.share)}%`}</b></div>
        <div className="b7-pr2">Typical <b className={x.typTone}>{x.typical}</b> · market {x.market} · <span className={x.gap.c}>{x.gap.t}</span></div></div>)}</div>
      <p className="b7-rpl"><b>{beat}</b> beat their industry. {rpText(g.rp)}</p></>}
    <div className="b7-dh">Biggest companies that declared <I7 id={"big-" + i.name} tip={TIPS.big} /></div>
    {bigBody ?? <><div className="b7-bigk"><span>Revenue</span><span>Profit</span><span>Result</span></div>
      <div className="b7-bigp">{rows.slice(0, 3).map((r) => <button key={r.symbol} type="button" className="b7-bigr" onClick={() => onCompany(r)}>
        <span className="b7-bn"><b>{bigName(r)}</b><small>{bigSub(r)}</small></span><span className={tone(r.revenueYoY)}>{pct(r.revenueYoY)}</span>
        <span className={r.loss ? "dn" : tone(r.profitYoY)}>{profitText(r)}</span><VLabel v={r.verdict} /></button>)}</div></>}
    {all}
  </div>;
  return <div className="b7-idw"><div className="b7-idr">
    <div className="b7-idc">
      <div className="b7-dh">How its companies did <I7 id={"perf-" + i.name} tip={TIPS.perf} /></div>
      {locked ? <p className="b7-mut b7-lock">Each group's figures are part of every paid plan. {n0(i.declared)} of {n0(i.companies)} companies in {g.label} have declared.</p> : <>
        <table className="b7-mini b7-perf"><thead><tr><th scope="col" style={{ width: "27%", textAlign: "left" }}>Figure, on a year ago</th><th scope="col" style={{ width: "27%", textAlign: "left" }}>Companies that improved</th>
          <th scope="col" style={{ width: "15%" }}>Typical</th><th scope="col" style={{ width: "13%" }}>Market</th><th scope="col" style={{ width: "18%" }}>Gap</th></tr></thead>
          <tbody>{perf.map((x) => <tr key={x.key}><th scope="row" className={"b7-cmpl " + (x.key === "rev" ? "cl-rev" : "cl-np")} style={{ textAlign: "left" }}>{x.label}</th>
            <td style={{ textAlign: "left" }}><div className="b7-bcell"><span className="b7-bt"><i className={"b7-bf b-" + x.key} style={{ width: `${Math.max(1, Math.min(100, x.share ?? 0))}%` }} /></span><b>{x.share == null ? "–" : `${Math.round(x.share)}%`}</b></div></td>
            <td className={"b " + x.typTone}>{x.typical}</td><td className={x.mktTone}>{x.market}</td><td className={"gap " + x.gap.c}>{x.gap.t}</td></tr>)}</tbody></table>
        <div className="b7-rvp">
          <div className="b7-rvp-h">Results vs share prices <I7 id={"rp2-" + i.name} tip={TIPS.i_rp2} /><Chip v={g.rp} map={RPC} none="No reading" /></div>
          <p>{rpText(g.rp)}</p>
          <div className="b7-rvp-c"><span>Sector Rotation</span><Chip v={g.rot} map={ROTC} /><span className="b7-gap8">Sector Pulse</span><Chip v={g.pulse} map={PULC} /><span className="b7-end"><b>{beat}</b> beat their industry</span></div>
        </div></>}
    </div>
    <div className="b7-idc">
      <div className="b7-dh">Biggest companies that declared <I7 id={"big-" + i.name} tip={TIPS.big} /></div>
      {bigBody ?? <table className="b7-mini b7-big"><thead><tr><th scope="col" style={{ width: "46%", textAlign: "left" }}>Company</th><th scope="col" className="h-rev" style={{ width: "17%" }}>Revenue</th>
        <th scope="col" className="h-np" style={{ width: "17%" }}>Net profit</th><th scope="col" style={{ width: "20%" }}>Result</th></tr></thead>
        <tbody>{rows.map((r) => <tr key={r.symbol}><th scope="row" style={{ textAlign: "left" }}><button type="button" className="b7-cob" title={coFull(r)} onClick={() => onCompany(r)}><b>{bigName(r)}</b><small>{bigSub(r)}</small></button></th>
          <td className={"g-rev " + tone(r.revenueYoY)}>{pct(r.revenueYoY)}</td><td className={"g-np " + (r.loss ? "dn" : tone(r.profitYoY))}>{profitText(r)}</td><td><VLabel v={r.verdict} /></td></tr>)}</tbody></table>}
      {all}
    </div>
  </div></div>;
}

const HEADS: [ISortKey, string, string, string | null, string][] = [
  ["name", "Group", "20%", null, ""], ["vs", "Vs market", "9%", "i_vs", "h-res gf"], ["revY", "Revenue growth", "11%", "i_rg", "h-res"], ["prY", "Profit growth", "10%", "i_pg", "h-res"],
  ["beat", "Beat their industry", "12%", "i_beat", "h-res"], ["rot", "Sector Rotation", "13%", "i_rot", "h-pr gf"], ["pulse", "Sector Pulse", "13%", "i_pulse", "h-pr"], ["rp", "Results and prices", "12%", "i_rp", "h-tg gf"],
];

function Body({ inds }: { inds: Ind[] }) {
  const nse = useNseName();
  const phone = useNarrow();
  const [sp, setSp] = useSearchParams();
  const pf = usePortfolio();
  // "Yours" (01 §10): the member holds a company in the group
  const heldKey = useMemo(() => [...new Set(pf.holdings.map((h) => h.symbol.toUpperCase()))].sort().join(","), [pf.holdings]);
  const mem = useQuery<{ groups: Record<string, { name: string }> }, ApiError>({ queryKey: ["sectors", "membership", heldKey], queryFn: () => apiGet(`/api/sectors/membership?symbols=${encodeURIComponent(heldKey)}`), enabled: !!heldKey, staleTime: 3_600_000, retry: false });
  const yours = useMemo(() => new Set(Object.values(mem.data?.groups ?? {}).map((g) => nameKey(g.name))), [mem.data]);
  const rq = useRotationMap(), bq = useSectorBoard();
  const rotM = useMemo(() => new Map((rq.data?.rows ?? []).map((r) => [nameKey(r.name), r])), [rq.data]);
  const pulseM = useMemo(() => new Map((bq.data?.rows ?? []).map((r) => [nameKey(r.name), r] as [string, PulseRow])), [bq.data]);
  const shown = useMemo(() => comparableGroups(inds), [inds]);
  const byName = useMemo(() => new Map(shown.map((i) => [i.name, i])), [shown]);
  const rows: GroupRow[] = useMemo(() => shown.map((i) => {
    const r = rotM.get(nameKey(i.name)), p = pulseM.get(nameKey(i.name));
    return { name: i.name, label: nse(i.name), companies: i.companies, declared: i.declared, kind: p?.kind, vs: i.vsMarket, revY: i.medianRevenueYoY, prY: i.medianProfitYoY,
      beat: i.beatShare === undefined ? undefined : i.beatShare == null ? null : Math.round(i.beatShare), rot: rotWord(r), pulse: p ? WORD[keyOf(p)] : null,
      rp: agreeOf(i.vsMarket, r?.corner) as Agree | null, yours: yours.has(nameKey(i.name)) };
  }), [shown, rotM, pulseM, nse, yours]);
  const locked = shown.length > 0 && shown[0].medianRevenueYoY === undefined;
  const [sort, setSort] = useState<ISort>(ISORT_DEFAULT);
  const [all, setAll] = useState(false);
  const [open, setOpen] = useState<string | null>(null);   // no row opens by itself (01 §10, B7)
  const sorted = useMemo(() => sortGroups(rows, sort), [rows, sort]);
  const list = visibleGroups(sorted, all);
  const more = showAllLabel(sorted.length, all);
  const insights = useMemo(() => insightsOf(rows), [rows]);
  const [scrollTo, setScrollTo] = useState<string | null>(null);
  useEffect(() => {
    if (!scrollTo) return;
    document.getElementById("b7-g-" + nameKey(scrollTo))?.scrollIntoView?.({ block: "center", behavior: "smooth" });
    setScrollTo(null);
  }, [scrollTo]);
  const openGroup = (name: string) => { setOpen(name); if (sorted.findIndex((g) => g.name === name) >= FIRST_N) setAll(true); setScrollTo(name); };
  const toCompanies = (set: Record<string, string>) => {
    const n = new URLSearchParams(sp);
    for (const k of ["q", "open", "industry", "day"]) n.delete(k);
    for (const [k, v] of Object.entries(set)) n.set(k, v);
    n.set("view", "companies");
    setSp(n);
    window.scrollTo?.({ top: 0 });
  };
  const onCompany = (r: QRow) => toCompanies({ q: bigKey(r), open: r.symbol });
  const onAll = (name: string) => toCompanies({ industry: name });
  const title = `${n0(shown.length)} ${shown.length === 1 ? "group" : "groups"} with enough results to compare`;
  const gTip = { t: title, b: groupsTip(rows.map((g) => g.kind), !!bq.data), foot: GROUPS_FOOT };
  const why = (g: GroupRow) => (g.rot ? undefined : "No Sector Rotation reading: the group has too few stocks with a long enough price history.");

  if (!shown.length) return <section className="b7-ic"><div className="b7-ic-h"><div><h2>No group has enough results to compare yet</h2>
    <p className="b7-mut">A group shows once at least five of its companies have declared with figures.</p></div></div></section>;

  if (phone) return <div className="b7-phone">
    <div className="b7-pih"><div><h2>{n0(shown.length)} groups <I7 id="i_all" tip={TIPS.i_all} label="What the labels mean" /></h2><p className="b7-mut">Tap a group to see how its companies did.</p></div>
      {!locked && <FourThings items={insights} onGroup={openGroup} phone />}</div>
    {locked && <p className="b7-mut b7-lock">{LOCK_TEXT} The group figures open on every paid plan; the counts are open to everyone.</p>}
    {list.map((g) => { const on = open === g.name, i = byName.get(g.name)!; return (
      <article key={g.name} id={"b7-g-" + nameKey(g.name)} className={"b7-card" + (on ? " on" : "")}>
        <button type="button" className="b7-pc-top" aria-expanded={on} onClick={() => setOpen(on ? null : g.name)}>
          <span className="b7-pc-n"><span className="b7-l1"><span className="b7-nm">{g.label}</span>{g.yours && <span className="b7-yours">Yours</span>}</span><span className="b7-l2">{n0(g.declared)} of {n0(g.companies)} declared</span></span>
          <VsLabel v={g.vs} /></button>
        <div className="b7-pc-kv"><div className="k-rev"><span>Revenue growth</span><b><Fig v={g.revY} locked={g.revY === undefined} /></b></div>
          <div className="k-np"><span>Profit growth</span><b><Fig v={g.prY} locked={g.prY === undefined} /></b></div>
          <div className="k-0"><span>Beat industry</span><b>{g.beat === undefined ? <span className="b7-paid">Paid plans</span> : g.beat == null ? "–" : `${g.beat}%`}</b></div></div>
        <div className="b7-pc-v"><Chip v={g.rp} map={RPC} none="Results and prices: –" /><Chip v={g.rot} map={ROTC} why={why(g)} none="Rotation: no reading" /><Chip v={g.pulse} map={PULC} none="Pulse: no reading" /></div>
        {on && <Panel i={i} g={g} phone onCompany={onCompany} onAll={() => onAll(g.name)} />}
      </article>); })}
    {more && <div className="b7-pmore"><button type="button" className="b7-fb" onClick={() => setAll(!all)}>{more}</button></div>}
  </div>;

  return <section className="b7-ic" aria-label="Industries">
    <div className="b7-ic-h">
      <div><h2>{title} <I7 id="groups" tip={gTip} label={`About the ${n0(shown.length)} groups`} /></h2><p className="b7-mut">Click a group to see how its companies did.</p></div>
      {!locked && <FourThings items={insights} onGroup={openGroup} phone={false} />}
    </div>
    {locked && <p className="b7-mut b7-lock b7-lockbar">{LOCK_TEXT} The group figures open on every paid plan; the counts are open to everyone.</p>}
    <div className="b7-tw">
      <table className="b7-rt b7-rt-ind">
        <colgroup>{HEADS.map((h) => <col key={h[0]} style={{ width: h[2] }} />)}</colgroup>
        <thead className="b7-thd">
          <tr className="b7-grp"><th className="c-co" aria-hidden="true" /><th colSpan={4} scope="colgroup" className="gl1 c-res">Results this quarter</th>
            <th colSpan={2} scope="colgroup" className="gl1 c-pr">Share prices now</th><th scope="colgroup" className="gl1 c-tg">Together</th></tr>
          <tr>{HEADS.map(([k, l, , tip, cls]) => { const on = sort.k === k;
            return <th key={k} scope="col" className={cls} style={k === "name" ? { textAlign: "left" } : undefined} aria-sort={on ? (sort.dir === -1 ? "descending" : "ascending") : undefined}>
              <span className="b7-thw"><button type="button" className={"b7-thb" + (on ? " on" : "")} onClick={() => setSort(nextISort(sort, k))}>{l}<span className="b7-ar" aria-hidden="true">{on ? (sort.dir === -1 ? (k === "name" ? "↑" : "↓") : (k === "name" ? "↓" : "↑")) : "↕"}</span></button>
                {tip && <I7 id={tip} tip={TIPS[tip]} small />}</span></th>; })}</tr>
        </thead>
        <tbody>{list.map((g) => { const on = open === g.name, i = byName.get(g.name)!; return <Fragment key={g.name}>
          <tr id={"b7-g-" + nameKey(g.name)} className={"b7-row" + (on ? " open" : "")}>
            <td><div className="b7-gn"><button type="button" className="b7-gbtn" aria-expanded={on} aria-label={`${on ? "Close" : "Open"} ${g.label}`} onClick={() => setOpen(on ? null : g.name)}>
              <span className={"b7-ich" + (on ? " on" : "")} aria-hidden="true"><Chev /></span><span className="b7-gnm" title={g.label}>{g.label}</span></button>
              {g.yours && <span className="b7-yours" title="A company in your portfolio is in this group">Yours</span>}</div>
              <div className="b7-l2 pad">{n0(g.declared)} of {n0(g.companies)} declared</div></td>
            <td className="n g-res gf"><VsLabel v={g.vs} /></td>
            <td className="n g-res"><Fig v={g.revY} locked={g.revY === undefined} /></td>
            <td className="n g-res"><Fig v={g.prY} locked={g.prY === undefined} /></td>
            <td className="n g-res">{g.beat === undefined ? <span className="b7-paid">Paid plans</span> : g.beat == null ? <span className="b7-na">–</span> : `${g.beat}%`}</td>
            <td className="n g-pr gf"><Chip v={g.rot} map={ROTC} why={why(g)} /></td>
            <td className="n g-pr"><Chip v={g.pulse} map={PULC} why="Too small for a Sector Pulse reading" /></td>
            <td className="n g-tg gf"><Chip v={g.rp} map={RPC} none="–" why={locked ? "Part of every paid plan" : "Needs both the results and a Sector Rotation reading"} /></td>
          </tr>
          {on && <tr className="b7-drow"><td colSpan={8}><Panel i={i} g={g} phone={false} onCompany={onCompany} onAll={() => onAll(g.name)} /></td></tr>}
        </Fragment>; })}</tbody>
      </table>
    </div>
    {more && <div className="b7-ic-f"><button type="button" className="b7-fb" onClick={() => setAll(!all)}>{more}</button></div>}
  </section>;
}

/** The Industries view (task #710): same input as the old IndustriesView (the quarter answer's `industries`). */
export function IndustriesView710({ inds }: { inds: Ind[] }) {
  return <div className="r7b r7b-ind"><TipScope><Body inds={inds} /></TipScope></div>;
}
