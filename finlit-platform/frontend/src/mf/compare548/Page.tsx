// Task #548 (the team's design pack "FinLit-MF-Compare", design C, 6 Dec 2026): /funds/compare?ids=<AMFI codes>, two to four schemes side by side.
// Page order (the pack's DEVELOPER_PROMPT): title with i and the 30-second tour; the picker (1 Pick schemes, 2 Compare against); the quick take; Growth of
// ₹100 as a drop-down; the comparison table with its chart panel; the footnote, Methodology and Common questions, and the Disclaimer drop-down.
// First load: no chart open, every group closed, Growth of ₹100 closed, all funds picked and ticked. Old ?ids= links keep working (the list is the URL's
// ids, in order: slot i keeps colour and shape i). Every figure is the live API's; styles are styles/fundcompare548.css under .mfc (this page only).
import { useEffect, useMemo, useRef, useState } from "react";
import { Link, useSearchParams } from "react-router";
import { useQueries } from "@tanstack/react-query";
import { useUI } from "../../lib/ui";
import { useDocTitle } from "../../lib/title";
import { dateIN, nf } from "../../lib/format";
import { EMPTY_QUERY, TRAY_MAX, mfGet, parseIds, rememberName, trayName, useFundCompare, useFundList, useFundPortfolios, useTray, categoryShort, AMFI_RISK_LINE, notLoadedHousesLine, type FundFacts } from "../../lib/mf";
import { MF_SCORE_COMPLIANCE, useScores } from "../../lib/mfScore";
import { useManyHistory } from "../../lib/mfScoreUp";
import { GROUPS, RANGES, RANGE_NAME, SLOTS, buildFunds, fullWindow, groupOf, isZoomed, periodLabel, quickTake, rowOf, sgn, toSeries, windowed, worth, zoom, planWord, shortName, type Fund, type GRange, type GroupKey, type Win } from "../../lib/fundCompare548";
import { LineChart } from "./charts";
import { Matrix } from "./Matrix";
import { Panel } from "./Panel";
import { Chev, Dd, Dot, FName, Info, quickTip, tip, useOverlays } from "./ui";
import "../../styles/fundcompare548.css";
import "../../styles/fundcompare751.css";   // task #751 B1
import { capFirst } from "../../lib/dots";

const ICON: Record<string, React.ReactNode> = {
  up: <path d="M3 13l5-5 3 3 6-6M12 5h5v5" />, wave: <path d="M2 10c2.5-4 4.5-4 7 0s4.5 4 7 0" />, shield: <path d="M10 2l6 2.5v5c0 4-2.7 6.6-6 8-3.3-1.4-6-4-6-8v-5z" />,
  coin: <><circle cx="10" cy="10" r="7" /><path d="M7.5 7h5M7.5 9.5h5M9 7c2.5 0 2.5 5 0 5l3.5 3" /></>, star: <path d="M10 2.5l2.3 4.8 5.2.7-3.8 3.6.9 5.2L10 14.3 5.4 16.8l.9-5.2L2.5 8l5.2-.7z" />,
};
const Ico = ({ k }: { k: string }) => <svg className="mfc-qi" width="20" height="20" viewBox="0 0 20 20" aria-hidden="true" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round">{ICON[k]}</svg>;

// ------------------------------------------------------------------------------------------------ picker: + Add a scheme

function AddBox({ list, onAdd, onClose }: { list: number[]; onAdd: (code: number, name: string) => void; onClose: () => void }) {
  const [text, setText] = useState("");
  const [q, setQ] = useState("");
  useEffect(() => { const t = window.setTimeout(() => setQ(text.trim()), 300); return () => window.clearTimeout(t); }, [text]);
  const res = useFundList({ ...EMPTY_QUERY, q: q.length >= 2 ? q : "", size: 12, option: "Growth", status: "active" });   // Growth options still publishing (the pack: Growth options only)
  const items = q.length >= 2 ? (res.data?.items ?? []).filter((r) => !list.includes(r.code)).slice(0, 8) : [];
  return (
    <div className="mfc-addbox">
      <label className="mfc-search"><span className="mfc-sr">Find a scheme</span>
        <input type="search" autoFocus value={text} onChange={(e) => setText(e.target.value)} onKeyDown={(e) => { if (e.key === "Escape") onClose(); }} placeholder="Type a fund name, e.g. axis large cap direct" autoComplete="off" /></label>
      <ul className="mfc-addl">
        {q.length < 2 && <li className="mfc-muted mfc-small">Type at least two letters. Growth options only, as returns are compared for Growth options.</li>}
        {items.map((r) => <li key={r.code}><button type="button" onClick={() => { rememberName(r.code, r.name); onAdd(r.code, r.name); }}>{shortName(r.name)}<small>{r.amc.replace(/\s*mutual fund\s*$/i, "")} · {capFirst(categoryShort(r.category))} · {capFirst(planWord(r.plan, r.category))} · Growth</small></button></li>)}
        {q.length >= 2 && !res.isFetching && !items.length && <li className="mfc-muted mfc-small">No Growth-option scheme matches “{q}”. Try another name.</li>}
        {q.length >= 2 && res.isFetching && !items.length && <li className="mfc-muted mfc-small">Searching…</li>}
      </ul>
    </div>
  );
}

// ------------------------------------------------------------------------------------------------ growth of ₹100

function Growth({ data, funds, hl, range, onRange, open, onOpen }: {
  data: ReturnType<typeof useFundCompare>["data"]; funds: Fund[]; hl: number[]; range: GRange; onRange: (r: GRange) => void; open: boolean; onOpen: (o: boolean) => void;
}) {
  const series = useMemo(() => (data?.chart?.series ?? []).filter((s) => funds.some((f) => f.code === s.code) && s.t.length > 1).map(toSeries), [data, funds]);
  const full = useMemo(() => fullWindow(series), [series]);
  const [win, setWin] = useState<Win | null>(null);
  useEffect(() => setWin(null), [range, data?.chart?.from]);
  const w = win ?? full;
  const colCls = (c: number) => (hl.length ? (hl.includes(c) ? " mfc-hl" : " mfc-dim") : "");
  const byCode = new Map(funds.map((f) => [f.code, f]));
  const rows = w ? series.map((s) => ({ f: byCode.get(s.code)!, e: worth(s, w) })).filter((x) => x.f && x.e != null).sort((a, b) => b.e! - a.e!) : [];
  const missing = funds.filter((f) => !series.some((s) => s.code === f.code));
  const label = full && w ? periodLabel(range, full, w) : RANGE_NAME[range];
  return (
    <details className="mfc-card mfc-gw" open={open} onToggle={(e) => onOpen((e.currentTarget as HTMLDetailsElement).open)}>
      <summary className="mfc-gws">
        <Chev />
        <span className="mfc-gwt"><span className="mfc-gwh"><b>Growth of ₹100</b><Info k="growth" /></span>
          <span className="mfc-gwp"><span className={"mfc-gwperiod" + (full && w && isZoomed(full, w) ? " mfc-z" : "")}>{label}</span>
            <span className="mfc-tiny">{open ? "Hide the chart" : "Open the chart"} · ₹100 at the start became:</span></span></span>
        <span className="mfc-worth">{rows.map(({ f, e }) => (
          <span key={f.code} className={"mfc-wv" + colCls(f.code)} style={{ ["--fc" as string]: f.color }} {...tip(f.short, `Period\t${label.replace(/^[^:]*: /, "")}`, `₹100 became\t₹${nf(e!, 1)}`, `Change\t${sgn(e! - 100)}`)}>
            <FName f={f} /><b>₹{nf(e!, 1)}</b><small className={e! >= 100 ? "mfc-up" : "mfc-down"}>{sgn(e! - 100)}</small></span>))}
          {!data && <span className="mfc-tiny">Loading…</span>}
          {data && !data.chart && <span className="mfc-tiny">{data.chartNote || "No chart for this range."}</span>}</span>
      </summary>
      <div className="mfc-gwb">
        <div className="mfc-gwr"><span className="mfc-tiny">Time period</span>
          <span className="mfc-seg" role="group" aria-label="Time period">{RANGES.map((r) => <button type="button" key={r} aria-pressed={r === range} onClick={() => onRange(r)}>{r}</button>)}</span></div>
        {open && full && w && (
          <LineChart height={280} aria={`Growth of 100 rupees over ${RANGE_NAME[range]}`} base={100}
            series={series.map((s) => ({ f: byCode.get(s.code)!, ...windowed(s, w, isZoomed(full, w)), faded: hl.length > 0 && !hl.includes(s.code) }))}
            fmt={(v) => "₹" + nf(v, 1)} head={(d) => dateIN(new Date(d * 86_400_000).toISOString().slice(0, 10))}
            zoom={{ zoomed: isZoomed(full, w), onZoom: (how, c) => setWin(zoom(full, w, how, c)) }} />)}
        {missing.length > 0 && <p className="mfc-tiny">Not drawn: {missing.map((f) => f.short).join(", ")}, no NAV history for this whole period.</p>}
        <p className="mfc-tiny">Each scheme starts at ₹100 on {data?.chart ? dateIN(data.chart.from) : "the same date"} (the latest start among them for this period) and follows its daily NAV. A picture of past NAVs, not a forecast.</p>
      </div>
    </details>
  );
}

// ------------------------------------------------------------------------------------------------ reference area

const FAQ: [string, string][] = [
  ["What is volatility?", "How widely the NAV swings around its average over a year. Lower means a steadier ride. It says nothing about which way the NAV will move next."],
  ["What does “largest fall” mean?", "The deepest drop from a high to the following low, from the daily NAVs on file. −31% means ₹100 at the peak fell to ₹69 before it recovered."],
  ["Why does a scheme show “No score”?", "There is no score for ETFs or schemes with too little history or too few similar funds. It is not the same as a score of 0."],
  ["Why are NAV dates different?", "Fund houses publish on their own schedule. Each figure uses that scheme’s latest NAV; the ₹100 chart starts every scheme on the same day."],
  ["Can I compare ETFs with mutual funds?", "Yes for returns, risk, cost and holdings. ETFs have no Direct or Regular plan and no Mutual Fund Score."],
];
const METHOD: [string, React.ReactNode][] = [
  ["How the score is worked out", <>Four parts, each against funds of the same category and plan: Performance, Risk, Cost and Quality. The total is 0 to 100. <Link to="/methodology/mf-score">The full method</Link>.</>],
  ["Data sources", "AMFI official NAV files; AMFI TER (or the fund house’s own TER page) and quarterly average AUM; AMFI scheme details for exit loads; fund house monthly portfolio disclosures; FinLit’s weekly score run."],
  ["How the ₹100 chart is built", "Each scheme starts at ₹100 on the latest common start date for the period and follows its NAV. Zoomed in, every line starts again at ₹100 on the first day shown."],
  ["How ranks and “Leads on” are counted", "Each row ranks the schemes compared (or only the ticked ones, when two or more are ticked) in that row’s direction: higher is better for returns, score and return per 1% of swing; lower for volatility, costs and rank; the smaller fall for largest fall. Ties share a rank. “Leads on” counts the rows where a scheme ranks 1, among the rows where every compared scheme has a figure."],
];

function Disclaimer({ dates }: { dates: string }) {
  return (
    <details className="mfc-disc" data-own-disc="">
      <summary><span className="mfc-ic mfc-w" aria-hidden="true">!</span><span className="mfc-dsum"><b>Disclaimer</b><span>Mutual fund investments are subject to market risks. Read all scheme-related documents carefully. Information only, not advice.</span></span><Chev /></summary>
      <div className="mfc-dg">
        <div><h3>Market risk</h3><p>{AMFI_RISK_LINE} Past returns do not guarantee future returns.</p></div>
        <div><h3>Information only</h3><p>This page compares past data. It is not investment advice and not a recommendation to buy, sell or switch. “Leads” and the quick take describe past figures only. {MF_SCORE_COMPLIANCE}</p></div>
        <div><h3>Sources and dates</h3><p>{dates}</p></div>
      </div>
    </details>
  );
}

// ------------------------------------------------------------------------------------------------ the page

export function FundCompare548() {
  useDocTitle("Compare mutual funds", "Put 2 to 4 mutual fund schemes side by side: returns, risk, the Mutual Fund Score, costs and holdings, with a chart for every measure. Information only.");
  const { has } = useUI();
  const [sp, setSp] = useSearchParams();
  const list = useMemo(() => parseIds(sp.get("ids")), [sp]);
  const rp = sp.get("range");
  const range: GRange = (RANGES as readonly string[]).includes(rp ?? "") ? (rp as GRange) : "1Y";
  const put = (next: number[], r: GRange = range) => { const p = new URLSearchParams(); p.set("ids", next.join(",")); if (r !== "1Y") p.set("range", r); setSp(p, { replace: true }); };
  const [tray] = useTray();

  // picked = in the table (list minus the unticked); hl = ticked in "Compare against"
  const [off, setOff] = useState<number[]>([]);
  const [hlOff, setHlOff] = useState<number[] | null>(null);   // null: every picked fund is ticked (the first load)
  const [gOpen, setGOpen] = useState<Partial<Record<GroupKey, boolean>>>({});
  const [panel, setPanel] = useState(false);
  const [row, setRow] = useState("1y");
  const [gwOpen, setGwOpen] = useState(false);
  const [adding, setAdding] = useState(false);
  const [hidden, setHidden] = useState<Set<number>>(new Set());
  const [said, setSaid] = useState("");
  const [lastList, setLastList] = useState<number[]>([]);
  const pickedCodes = list.filter((c) => !off.includes(c));
  const hl = hlOff == null ? pickedCodes : pickedCodes.filter((c) => !hlOff.includes(c));

  const cmp = useFundCompare(list, range);
  const spark = useFundCompare(list, "1Y");
  const scoresQ = useScores(list, list.length >= 1);
  const locked = !has("gold") || !!scoresQ.data?.locked;
  const factsQ = useQueries({ queries: list.map((code) => ({ queryKey: ["mf", "facts", code], queryFn: () => mfGet<FundFacts>(`/api/mf/${code}/facts`), staleTime: 3_600_000, retry: 1 })) });
  const portQ = useFundPortfolios(list);
  const histQ = useManyHistory(pickedCodes, !locked && panel && (rowOf(row).viz === "score"));

  const ordered = useMemo(() => (cmp.data?.funds ?? []).filter((f) => list.includes(f.code)).sort((a, b) => list.indexOf(a.code) - list.indexOf(b.code)), [cmp.data, list]);
  const inListOrder = ordered.length === list.length;
  const model = useMemo(() => {
    if (!ordered.length) return null;
    const ix = ordered.map((f) => list.indexOf(f.code));
    return buildFunds({
      funds: ordered, spark: spark.data?.chart ?? null, scores: scoresQ.data?.items ?? null, scoresLoading: scoresQ.isLoading, locked,
      facts: ix.map((i) => factsQ[i]?.data), factsState: ix.map((i) => (factsQ[i]?.isError ? "error" : factsQ[i]?.data ? "ok" : "loading")),
      portfolios: ix.map((i) => portQ[i]?.data), portfolioErrors: ix.map((i) => (portQ[i]?.isError ? "The holdings could not be loaded right now." : null)),
    }, pickedCodes);
  }, [ordered, spark.data, scoresQ.data, scoresQ.isLoading, locked, factsQ.map((q) => q.dataUpdatedAt + ":" + q.status).join(), portQ.map((q) => q.dataUpdatedAt + ":" + q.status).join(), pickedCodes.join()]);   // eslint-disable-line react-hooks/exhaustive-deps
  const all = model?.funds ?? [];
  // slot = place in the list (the URL's order), so a fund keeps its colour when others are unticked
  const byCode = new Map(all.map((f) => [f.code, f]));
  const picked = pickedCodes.map((c) => byCode.get(c)).filter((f): f is Fund => !!f);
  const known = useRef(new Map<number, Fund>());
  for (const f of all) known.current.set(f.code, f);
  const nameOf = (c: number) => known.current.get(c)?.short ?? (trayName(c) ? shortName(trayName(c)!) : `Scheme ${c}`);

  const rootRef = useRef<HTMLDivElement>(null), popRef = useRef<HTMLDivElement>(null), gtipRef = useRef<HTMLDivElement>(null), panelWrap = useRef<HTMLDivElement>(null);
  useOverlays(rootRef, popRef, gtipRef);
  const [scrollKey, setScrollKey] = useState(0);
  useEffect(() => { if (scrollKey && panel && window.matchMedia?.("(max-width:1100px)").matches) panelWrap.current?.querySelector(".mfc-cpanel")?.scrollIntoView({ block: "start" }); }, [scrollKey]);   // eslint-disable-line react-hooks/exhaustive-deps

  // ---- actions (the pack's app.js)
  const tell = (m: string) => setSaid(m);
  const setPicked = (next: number[]) => {
    const allTicked = hlOff == null || pickedCodes.every((c) => !hlOff.includes(c));
    const added = next.filter((c) => !pickedCodes.includes(c));
    setOff(list.filter((c) => !next.includes(c)));
    if (!allTicked) setHlOff((h) => [...(h ?? []), ...added]);   // a newly picked fund is ticked only when every picked fund was ticked
  };
  const togglePick = (c: number) => { setPicked(pickedCodes.includes(c) ? pickedCodes.filter((x) => x !== c) : list.filter((x) => pickedCodes.includes(x) || x === c)); tell(`${nameOf(c)} ${pickedCodes.includes(c) ? "taken out of" : "added to"} the comparison.`); };
  const toggleHl = (c: number) => { const cur = hl.includes(c) ? hl.filter((x) => x !== c) : [...hl, c]; setHlOff(pickedCodes.filter((x) => !cur.includes(x))); };
  const drop = (c: number) => { put(list.filter((x) => x !== c)); setOff((o) => o.filter((x) => x !== c)); setHlOff((h) => h && h.filter((x) => x !== c)); tell(`${nameOf(c)} removed from the list. Bring it back with “Add a scheme”.`); };
  const add = (c: number, name: string) => {
    if (list.length >= TRAY_MAX) { tell(`Four schemes is the most. Remove one first.`); return; }
    put([...list, c]); setAdding(false); tell(`${shortName(name)} added to the comparison.`);
    if (hlOff != null && !pickedCodes.every((x) => !hlOff.includes(x))) setHlOff((h) => [...(h ?? []), c]);
  };
  const openRow = (k: string, fromClick = true) => { const r = rowOf(k); setGOpen((g) => ({ ...g, [r.g]: true })); setRow(k); setPanel(true); if (fromClick) setScrollKey((n) => n + 1); };
  const toggleGroup = (k: GroupKey) => {
    const opening = !gOpen[k]; const next = { ...gOpen, [k]: opening }; setGOpen(next);
    if (opening) { const g = groupOf(k); setRow((g.rows.find((r) => r.dir) ?? g.rows[0]).k); setPanel(true); setScrollKey((n) => n + 1); }
    else if (panel && rowOf(row).g === k) { const og = GROUPS.find((x) => next[x.k]); if (og) setRow((og.rows.find((r) => r.dir) ?? og.rows[0]).k); else setPanel(false); }
  };
  const onAll = (o: boolean) => { setGOpen(Object.fromEntries(GROUPS.map((g) => [g.k, o]))); if (!o) setPanel(false); };
  const onPgrp = (k: GroupKey) => { const g = groupOf(k); openRow((g.rows.find((r) => r.dir) ?? g.rows[0]).k, false); };
  const openPair = (codes: number[]) => { const nl = [...new Set([...list, ...codes])].slice(0, TRAY_MAX); if (nl.join() !== list.join()) put(nl); setOff(nl.filter((c) => !codes.includes(c))); setHlOff(null); };
  const restoreAll = (codes: number[]) => { put(codes); setOff([]); setHlOff(null); };
  const removeAll = () => { setLastList(list); put([]); setOff([]); setHlOff(null); setPanel(false); tell("All schemes removed. Add schemes or pick a pair below."); };

  // ---- dates for the footnote and the disclaimer (each figure group with its date)
  const retDate = cmp.data?.dataDate ?? null, runDate = (scoresQ.data as { runDate?: string | null } | undefined)?.runDate ?? null;
  const hDates = model ? [...new Set(picked.map((f) => f.hold.asOf).filter((d): d is string => !!d))].sort() : [];
  const terDates = [...new Set(picked.map((f) => f.terOwn.asOf).filter((d): d is string => !!d))].sort();
  const dateLine = [retDate && `NAVs and returns to ${dateIN(retDate)}`, !locked && runDate && `Mutual Fund Scores ${dateIN(runDate)}`, terDates.length && `expense ratios ${terDates.map((d) => dateIN(d)).join(", ")}`, hDates.length && `holdings ${hDates.map((d) => dateIN(d)).join(", ")}`].filter(Boolean).join("; ");
  const sources = `${cmp.data?.source || "AMFI (Association of Mutual Funds in India), official NAV files"}${retDate ? `, data date ${dateIN(retDate)}` : ""}. ${!locked && runDate ? `Mutual Fund Scores from FinLit’s weekly run of ${dateIN(runDate)}. ` : ""}Expense ratios and fund size from AMFI (or the fund house’s TER page)${terDates.length ? `, ${terDates.map((d) => dateIN(d)).join(", ")}` : ""}. Holdings from fund house monthly disclosures${hDates.length ? `, ${hDates.map((d) => dateIN(d)).join(", ")}` : ""}.${cmp.data?.excludedAmcs?.length ? ` Some fund houses are not listed yet: ${cmp.data.excludedAmcs.join(", ")}.` : ""}${notLoadedHousesLine(cmp.data?.notLoadedAmcs) ? ` ${notLoadedHousesLine(cmp.data?.notLoadedAmcs)}` : ""}`;

  const plans = [...new Set(picked.map((f) => f.plan))];
  const n = picked.length;
  const hint = hl.length === 0 ? "Tick one to see every other fund as a difference from it. Tick two or more to compare just those."
    : hl.length === 1 ? <>Showing every other fund against <b>{byCode.get(hl[0])?.short}</b>: green is better, orange is worse.</>
    : hl.length === n ? `All ${n} are ticked, so ranks run 1 to ${n}. Untick a fund to compare just the others.`
    : `Comparing ${hl.length} ticked funds: ranks and “Leads on” count only between them (1 to ${hl.length}).`;
  const ready = n >= 2 && !!model && picked.length === n;
  const qt = ready ? quickTake(picked) : [];
  const pairsFrom = list.length >= 2 ? list : lastList;
  const pairIdx: [number, number][] = [[0, 1], [2, 3], [0, 3], [1, 2], [0, 2]];
  const pairs = pairIdx.filter(([a, b]) => pairsFrom[a] != null && pairsFrom[b] != null).slice(0, 3).map(([a, b]) => [pairsFrom[a], pairsFrom[b]]);
  const chip = (c: number) => known.current.get(c) ? byCode.get(c) ?? known.current.get(c)! : null;

  return (
    <div className="mfc" ref={rootRef}>
      <div className="wrap mfc-page">
        <header className="mfc-phead">
          <div className="mfc-phl"><h1 className="ui-title">Compare mutual funds</h1><Info k="how" /><button type="button" className="mfc-btn mfc-sm mfc-tourb" data-act="tour">New here? Take a 30-second tour</button></div>
          <p className="mfc-psub">Returns, risk, score and holdings of up to four schemes, side by side. Past data, not advice.</p>
        </header>

        <section className="mfc-picker" aria-label="Choose and highlight schemes">
          <div className="mfc-prw">
            <span className="mfc-pl"><span className="mfc-stp">1</span>Pick schemes<Info k="pick" /></span>
            <div className="mfc-pks">
              {list.map((c, i) => { const f = chip(c); const on = pickedCodes.includes(c); const color = f?.color ?? SLOTS[i].color; return (
                <span key={c} className={"mfc-pkw" + (on ? " mfc-on" : "")} style={{ ["--fc" as string]: color }}>
                  <button type="button" className={"mfc-pk" + (on ? " mfc-on" : "")} aria-pressed={on} onClick={() => togglePick(c)} title={f?.name}>
                    <span className="mfc-cb" aria-hidden="true">{on ? "✓" : ""}</span>{f ? <Dot f={f} /> : null}<span>{f?.short ?? nameOf(c)}</span></button>
                  <button type="button" className="mfc-pkx" onClick={() => drop(c)} aria-label={`Remove ${f?.name ?? nameOf(c)} from the list`} title="Remove from the list">×</button>
                </span>); })}
              {list.length < TRAY_MAX && <button type="button" className="mfc-pk mfc-add" aria-expanded={adding} onClick={() => setAdding((a) => !a)}>+ Add a scheme</button>}
            </div>
            <div className="mfc-pall">
              {n < list.length && <button type="button" className="mfc-btn mfc-sm" onClick={() => { setOff([]); setHlOff(null); }}>Select all</button>}
              {n > 0 && <button type="button" className="mfc-btn mfc-sm" title="Untick every scheme, keep them in the list" onClick={() => { setOff([...list]); setHlOff(null); }}>Clear all</button>}
              {list.length > 0 && <button type="button" className="mfc-btn mfc-sm mfc-danger" title="Take every scheme off the list" onClick={removeAll}>Remove all</button>}
            </div>
          </div>
          {adding && <AddBox list={list} onAdd={add} onClose={() => setAdding(false)} />}
          {n >= 2 && (<>
            <div className="mfc-prw mfc-p2">
              <span className="mfc-pl"><span className="mfc-stp">2</span>Compare against<Info k="base" /></span>
              <div className="mfc-pks">{picked.map((f) => (
                <button type="button" key={f.code} className={"mfc-pk mfc-hlb" + (hl.includes(f.code) ? " mfc-on" : "")} aria-pressed={hl.includes(f.code)} style={{ ["--fc" as string]: f.color }} onClick={() => toggleHl(f.code)} title={f.name}>
                  <span className="mfc-cb" aria-hidden="true">{hl.includes(f.code) ? "✓" : ""}</span><Dot f={f} /><span>{f.short}</span></button>))}</div>
              <div className="mfc-pall">{hl.length < n && <button type="button" className="mfc-btn mfc-sm" onClick={() => setHlOff(null)}>Select all</button>}{hl.length > 0 && <button type="button" className="mfc-btn mfc-sm" onClick={() => setHlOff([...pickedCodes])}>Clear</button>}</div>
            </div>
            <p className="mfc-phint">{hint}</p>
            {plans.length > 1 && <p className="mfc-phint mfc-plannote">These schemes are on different plans ({plans.join(", ")}). A Direct plan’s lower expense ratio shows up in its returns; scores compare Direct with Direct and Regular with Regular.</p>}
          </>)}
        </section>
        <p className="mfc-sr" aria-live="polite">{said}</p>

        {list.length >= 2 && cmp.error && !cmp.data && (
          <div className="mfc-emptyc" role="alert"><h2>This comparison is unavailable right now</h2><p className="mfc-muted">{cmp.error.status === 404 ? "One of these schemes could not be found." : "Please try again in a moment."}</p>
            <div className="mfc-pairs"><button type="button" className="mfc-btn" onClick={() => cmp.refetch()}>Try again</button><Link className="mfc-btn" to="/funds">All schemes</Link></div></div>)}
        {list.length >= 2 && !cmp.data && !cmp.error && <div className="mfc-card" aria-busy="true"><div className="skeleton" style={{ height: 360 }} /><span className="mfc-sr">Loading the comparison…</span></div>}

        {n < 2 && !(list.length >= 2 && !cmp.data) && (
          <section className="mfc-emptyc">
            <div className="mfc-ei" aria-hidden="true"><svg width="40" height="40" viewBox="0 0 40 40" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round"><rect x="5" y="9" width="12" height="22" rx="3" /><rect x="23" y="9" width="12" height="22" rx="3" /><path d="M11 16h0M29 16h0" /></svg></div>
            <h2>{n ? "Pick one more scheme" : "Pick two schemes to start"}</h2>
            <p className="mfc-muted">{n ? <>You have {picked[0]?.short ?? nameOf(pickedCodes[0])}. Add or tick one more to see them side by side.</> : pairs.length ? "Tick at least two schemes above, or start with one of these pairs." : "Add schemes with “+ Add a scheme” above, or tick “compare” on the mutual funds list."}</p>
            <div className="mfc-pairs">
              {pairs.map(([a, b]) => { const A = known.current.get(a), B = known.current.get(b); return (
                <button type="button" key={a + "-" + b} className="mfc-btn mfc-pairb" onClick={() => openPair([a, b])}>{A && <Dot f={A} />}{A?.short ?? nameOf(a)} and {B && <Dot f={B} />}{B?.short ?? nameOf(b)}</button>); })}
              {pairsFrom.length > 2 && <button type="button" className="mfc-btn mfc-primary" onClick={() => restoreAll(pairsFrom)}>Compare all {pairsFrom.length === 4 ? "four" : "three"}</button>}
              {pairsFrom.length === 2 && list.length === 0 && <button type="button" className="mfc-btn mfc-primary" onClick={() => restoreAll(pairsFrom)}>Compare both again</button>}
              {!pairs.length && tray.length >= 2 && <button type="button" className="mfc-btn mfc-primary" onClick={() => restoreAll(tray)}>Compare the {tray.length} you ticked in the list</button>}
              {!pairs.length && <Link className="mfc-btn" to="/funds">Go to the mutual funds list</Link>}
            </div>
          </section>)}

        {ready && inListOrder && model && (<>
          <section className="mfc-quick" aria-label="Quick take">
            <div className="mfc-hd"><h2>Quick take</h2><span className="mfc-hr"><span className="mfc-tiny">past figures, in plain words · Tap a card to see its chart</span></span></div>
            <div className="mfc-qcards">{qt.map((q) => { const w = q.leaders[0]; return (
              <button type="button" key={q.key} className="mfc-qcard" style={{ ["--fc" as string]: w?.color ?? "var(--mfc-t3)" }} onClick={() => { openRow(q.row); }}
                {...quickTip(q)}>
                <span className="mfc-qic"><Ico k={q.icon} /></span><span className="mfc-qt">{q.title}</span>
                {q.locked ? <><b className="mfc-qlock">Gold plan</b><span className="mfc-qv">Scores are part of the Gold plan</span></>
                  : w ? <><b>{q.leaders.map((x) => <FName key={x.code} f={x} />)}</b><span className="mfc-qv">{q.text}</span></>
                  : <><b className="mfc-muted">—</b><span className="mfc-qv mfc-muted">{q.missing[0]?.why ?? "No compared scheme has this figure."}</span></>}
              </button>); })}</div>
          </section>

          <Growth data={cmp.data} funds={picked} hl={hl} range={range} onRange={(r) => put(list, r)} open={gwOpen} onOpen={setGwOpen} />

          <div className={"mfc-cwrap" + (panel ? "" : " mfc-nopanel")} ref={panelWrap}>
            <Matrix picked={picked} hl={hl} gOpen={gOpen} panel={panel} row={row} onGroup={toggleGroup} onRow={openRow} onAll={onAll} onUntick={(c) => togglePick(c)} />
            {panel && <Panel picked={picked} row={row} hl={hl} overlap={model.overlap} hist={{ data: histQ.data, loading: histQ.isLoading, error: histQ.isError }}
              hidden={hidden} onLegend={(c) => setHidden((h) => { const x = new Set(h); if (x.has(c)) x.delete(c); else x.add(c); return x; })}
              onRow={(k) => openRow(k, false)} onGroup={onPgrp} onClose={() => setPanel(false)} />}
          </div>
          <p className="mfc-tiny mfc-foot">Rank 1 leads among the schemes compared. Green and orange in “Compare against” mean better or worse on that one measure. Past figures, not a verdict.{dateLine ? ` ${dateLine}.` : ""}</p>

          {/* task #698 (Chinmay, 13 Dec 2026: "give a dropdown for this so as to optimize space overall"): Methodology and Common questions fold into one
              drop-down, closed on arrival, built as the Disclaimer drop-down under it; opened, it shows the two columns as before */}
          <details className="mfc-disc mfc-learnd">
            <summary><span className="mfc-ic" aria-hidden="true">i</span><span className="mfc-dsum"><b>Methodology and common questions</b>
              <span>How the score, the data, the ₹100 chart and the ranks are worked out, and {FAQ.length} common questions answered.</span></span><Chev /></summary>
            <div className="mfc-learn">
              <div><div className="mfc-hd"><h3>Methodology</h3></div>{METHOD.map(([q, a]) => <Dd key={q} title={q}><p className="mfc-small mfc-muted">{a}</p></Dd>)}</div>
              <div><div className="mfc-hd"><h3>Common questions</h3></div>{FAQ.map(([q, a]) => <Dd key={q} title={q}><p className="mfc-small mfc-muted">{a}</p></Dd>)}</div>
            </div>
          </details>
        </>)}

        <Disclaimer dates={sources} />
      </div>
      <div id="mfc-pop" ref={popRef} role="dialog" hidden />
      <div className="mfc-gtip" ref={gtipRef} role="tooltip" />
    </div>
  );
}
