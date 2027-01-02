// Task #621, pack 03 (Seasonality and cycles): a new page under Markets, /markets/seasonality, behind the p1_season switch (lib/features). With the
// switch off the address is the site's "page not found", as before this pack, and the one link on Markets today is not drawn.
// Three tabs: One index, month by month · Sectors by month · Sector cycles, and the note on industries. Every figure comes from
// /api/markets/seasonality, /seasonality/rank and /cycles (backend/finlit/seasonality.py), worked out from FinLit's own daily index closes.
// It describes the past; it is not a forecast.
import { useEffect, useMemo, useRef, useState } from "react";
import { Link } from "react-router";
import { useFeatureState } from "../../lib/features";
import { useDocTitle } from "../../lib/title";
import { NotFound } from "../../pages/Legal";
import { CycleLine, MonthBars } from "./charts";
import { GROUPS, MON, MONL, QUICK, day, heat, pc, pts, sinceYear, tone, useCycles, useRank, useSeason, val, type ListItem, type Series } from "./data";
import "../p1.css";
import "./season.css";
import { NewTag } from "../../components/NewTag";

type Tab = "one" | "month" | "cycle";
const TABS: { id: Tab; title: string; line: string }[] = [
  { id: "one", title: "One index, month by month", line: "Average month, how often it rose, every year" },
  { id: "month", title: "Sectors by month", line: "Which sectors usually beat the market in a month" },
  { id: "cycle", title: "Sector cycles", line: "Leaders and laggards, year by year" },
];

/** The page, or "page not found" while the switch is off (nothing is drawn until the switches have answered). */
export function SeasonalityPage() {
  const { on, ready } = useFeatureState("p1_season");
  if (!ready) return <div className="p1-root" data-p1="season" aria-busy="true" />;
  if (!on) return <NotFound />;
  return <Seasonality />;
}

export function Seasonality() {
  useDocTitle("Seasonality and cycles", "How each Indian index, sector and theme has done month by month, which sectors tend to lead in which months, and how leadership has turned from year to year. It describes the past; it is not a forecast.");
  const [tab, setTab] = useState<Tab>("one");
  const [a, setA] = useState("NIF50");
  const [b, setB] = useState("");
  const [cy, setCy] = useState<string | null>(null);
  const base = useSeason([a, ...(b ? [b] : [])]);
  const d = base.data;
  const nowM = d ? Number(d.as_of.slice(5, 7)) : new Date().getMonth() + 1;
  const nextM = (nowM % 12) + 1;
  const [month, setMonth] = useState<number | null>(null);
  const m = month ?? nextM;
  const pickA = (c: string) => { setA(c); if (b === c) setB(""); };
  const pickB = (c: string) => setB(c === a ? "" : c);
  const openOne = (c: string) => { pickA(c); setTab("one"); document.getElementById("p1sn-tabs")?.scrollIntoView({ block: "start" }); };
  const yrs = d?.years ?? [];
  return (
    <div className="wrap"><div className="p1-root" data-p1="season">
      <section className="p1-hero">
        <div className="p1-h1row"><h1 className="p1-h1">Seasonality and cycles</h1><NewTag of="seasonality" className="p1-new" /></div>{/* task #660 (N-13): the badge sits beside the heading, not inside it */}
        <p className="p1-sub">How each index, sector and theme has done month by month, which sectors tend to lead in which months, and how leadership has turned from year to year. It describes the past; it is not a forecast.</p>
        <p className="p1-meta">{d ? <>Full calendar years {yrs[0]} to {yrs[yrs.length - 1]} · {d.list.length} indices · history to {day(d.as_of)} · from {d.source}</> : "Reading FinLit's index history…"}</p>
        <div className="p1-row">{[["Markets today", "/markets"], ["Sector Pulse", "/sectors"], ["Sector Rotation", "/sectors/rotation"]].map(([t, to]) => <Link key={to} className="p1-pill" to={to}>{t} →</Link>)}</div>
      </section>
      <div className="p1sn-tabs" id="p1sn-tabs" role="tablist" aria-label="Seasonality views">
        {TABS.map((t) => <button key={t.id} type="button" role="tab" id={`p1sn-t-${t.id}`} aria-selected={tab === t.id} aria-controls="p1sn-panel" onClick={() => setTab(t.id)}><b>{t.title}</b><span>{t.line}</span></button>)}
      </div>
      <div id="p1sn-panel" role="tabpanel" aria-labelledby={`p1sn-t-${tab}`}>
        {base.isError && !d && <section className="p1-c"><p className="p1-sm">The month-by-month history is not available right now. Please try again in a minute.</p></section>}
        {!d && !base.isError && <section className="p1-c" aria-busy="true"><p className="p1-sm p1-mut">Reading FinLit's index history…</p></section>}
        {d && tab === "one" && <OneIndex list={d.list} years={yrs} asOf={d.as_of} s={d.indices.find((x) => x.code === a) ?? null} cmp={b ? d.indices.find((x) => x.code === b) ?? null : null}
          a={a} b={b} pickA={pickA} pickB={pickB} nowM={nowM} nextM={nextM} />}
        {d && tab === "month" && <ByMonth month={m} nextM={nextM} setMonth={setMonth} onOpen={openOne} />}
        {d && tab === "cycle" && <Cycles list={d.list} years={yrs} sel={cy} setSel={setCy} />}
      </div>
      <p className="p1-disc">Describes how indices moved in the past, from {d?.source ?? "NSE and BSE index closing levels"}; not a forecast and not a recommendation. Information only, not investment advice.</p>
    </div></div>
  );
}

/* ---------------------------------------------------------------- the index picker: search, grouped, "since <year>" */
export function Picker({ id, list, years, cur, onPick, none = false, label }: { id: string; list: ListItem[]; years: number[]; cur: string; onPick: (c: string) => void; none?: boolean; label: string }) {
  const [open, setOpen] = useState(false);
  const [q, setQ] = useState("");
  const box = useRef<HTMLDivElement>(null);
  useEffect(() => {
    if (!open) return;
    const close = (e: MouseEvent) => { if (!box.current?.contains(e.target as Node)) setOpen(false); };
    const esc = (e: KeyboardEvent) => { if (e.key === "Escape") setOpen(false); };
    document.addEventListener("mousedown", close); document.addEventListener("keydown", esc);
    return () => { document.removeEventListener("mousedown", close); document.removeEventListener("keydown", esc); };
  }, [open]);
  const name = list.find((x) => x.code === cur)?.name ?? (cur ? cur : "Nothing");
  const hits = list.filter((x) => !q || x.name.toLowerCase().includes(q.toLowerCase()));
  return (
    <div className="p1sn-pick" ref={box}>
      <button type="button" className="p1-dd" aria-haspopup="listbox" aria-expanded={open} aria-label={`${label}: ${name}`} onClick={() => { setOpen(!open); setQ(""); }}>{name}</button>
      {open && <div className="p1sn-menu" id={`p1sn-menu-${id}`}>
        <input type="search" autoFocus placeholder={`Search ${list.length} indices`} aria-label="Search indices" value={q} onChange={(e) => setQ(e.target.value)} />
        <div role="listbox" aria-label={label}>
          {none && !q && <button type="button" role="option" aria-selected={!cur} onClick={() => { onPick(""); setOpen(false); }}>Nothing</button>}
          {(["B", "S", "T"] as const).map((g) => { const rows = hits.filter((x) => x.group === g); return rows.length ? <div key={g} className="p1sn-g"><span>{GROUPS[g]}</span>
            {rows.map((x) => { const since = sinceYear(x, years); return <button key={x.code} type="button" role="option" aria-selected={x.code === cur} className={x.code === cur ? "p1m-on" : ""}
              onClick={() => { onPick(x.code); setOpen(false); }}>{x.name}{since != null && <small> since {since}</small>}</button>; })}</div> : null; })}
          {!hits.length && <p className="p1-sm p1-mut">No index called “{q}”.</p>}
        </div>
      </div>}
    </div>
  );
}

/* ---------------------------------------------------------------- One index, month by month */
function OneIndex({ list, years, asOf, s, cmp, a, b, pickA, pickB, nowM, nextM }: { list: ListItem[]; years: number[]; asOf: string; s: Series | null; cmp: Series | null; a: string; b: string;
  pickA: (c: string) => void; pickB: (c: string) => void; nowM: number; nextM: number }) {
  const curY = Number(asOf.slice(0, 4));
  if (!s) return <section className="p1-c"><p className="p1-sm">There is no month-by-month history for this index.</p></section>;
  const st = s.stats, ok = st.filter((x) => x.avg != null);
  const best = ok.reduce((p, x) => (x.avg! > p.avg! ? x : p), ok[0]), worst = ok.reduce((p, x) => (x.avg! < p.avg! ? x : p), ok[0]);
  const have = years.filter((y) => s.months.some((x) => x.y === y));
  const full = have.length === years.length;
  const mx = Math.max(...st.map((x) => x.up)), often = st.filter((x) => x.up === mx && x.n === have.length && x.n > 0).map((x) => MON[x.m - 1]);
  const list2 = (xs: string[]) => (xs.length > 2 ? `${xs.slice(0, -1).join(", ")} and ${xs[xs.length - 1]}` : xs.join(" and "));
  const sf = s.so_far, now = st[nowM - 1], nx = st[nextM - 1];
  const rows = [...have, ...(sf || s.months.some((x) => x.y === curY) ? [curY] : [])].filter((y, i, arr) => arr.indexOf(y) === i);
  return <>
    <section className="p1-c">
      <div className="p1-row p1sn-bar">
        <span className="p1-lab">Index</span>
        <Picker id="a" list={list} years={years} cur={a} onPick={pickA} label="Index" />
        <div className="p1sn-quick" role="group" aria-label="Quick picks">{QUICK.map((k) => { const x = list.find((l) => l.code === k); return x ? <button key={k} type="button" className={"p1-chip" + (k === a ? " p1m-on" : "")} aria-pressed={k === a} onClick={() => pickA(k)}>{k === "NIF50" ? "Nifty 50" : x.name.replace(/^Nifty /, "")}</button> : null; })}</div>
        <span className="p1-sp" />
        <span className="p1-lab">Compare with</span>
        <Picker id="b" list={list.filter((x) => x.code !== a)} years={years} cur={b} onPick={pickB} none label="Compare with" />
      </div>
      <div className="p1sn-sum">
        <p className="p1-sumln"><b>{s.name}, {full ? `${years[0]} to ${years[years.length - 1]}` : `${have[0] ?? years[0]} to ${years[years.length - 1]} (its history starts in ${s.first_month.slice(0, 4)})`}:</b>{" "}
          {best && worst ? <>{MON[best.m - 1]} had the best average month ({pc(best.avg)}) and {MON[worst.m - 1]} the worst ({pc(worst.avg)}).</> : null}
          {often.length > 0 && often.length < 12 ? <> {list2(often)}{often.length > 1 ? " each" : ""} ended higher in {mx} of {have.length} years.</> : null}</p>
        <div className="p1sn-next">
          <div><span className="p1-cap">{MONL[nowM - 1]} so far</span><b className={tone(sf?.pct)}>{pc(sf?.pct)}</b>
            <span>{sf ? <>to {day(sf.to).replace(/ \d{4}$/, "")} · {MON[nowM - 1]} averaged {pc(now.avg)}, higher in {now.up} of {now.n}</> : "No close this month yet"}</span></div>
          <div><span className="p1-cap">Coming up: {MONL[nextM - 1]}</span><b className={tone(nx.avg)}>{pc(nx.avg)}</b>
            <span>average · higher in {nx.up} of {nx.n}{nx.min != null ? <> · from {pc(nx.min)} to {pc(nx.max)}</> : null}</span></div>
        </div>
      </div>
      <p className="p1sn-care">{have.length === 4 ? "Four" : have.length} years is a short record: one big month can move an average a long way. The dots show every year, so you can see how far apart they were.</p>
    </section>
    <section className="p1-c">
      <div className="p1-row"><h2 className="p1-ct">Each month: the average, and every year</h2><span className="p1-sp" />
        <div className="p1-leg"><span><i className="p1m-avg" />Average</span><span><i className="p1m-one" />One year</span>{cmp && <span><i className="p1m-cmp" />{cmp.name}</span>}<span><i className="p1m-now" />Now and next</span></div></div>
      <MonthBars s={s} cmp={cmp} years={years} now={nowM} next={nextM} />
    </section>
    <section className="p1-c">
      <div className="p1-row"><h2 className="p1-ct">Every month, year by year</h2><span className="p1-sp" /><span className="p1-sm p1-fnt">{s.name}</span></div>
      <div className="p1-tw p1m-freeze"><table className="p1-heat">
        <thead><tr><th scope="col">Year</th>{MON.map((x, i) => <th key={x} scope="col" className={i + 1 === nowM || i + 1 === nextM ? "p1m-hl" : ""}>{x}</th>)}<th scope="col">Year</th></tr></thead>
        <tbody>
          {rows.map((y) => { const part = y === curY; const yr = s.year_moves[String(y)]; return <tr key={y} className={part ? "p1m-part" : ""}>
            <th scope="row" className="p1m-y">{part ? `${y} so far` : y}</th>
            {MON.map((x, i) => { const v = val(s, y, i + 1); return <td key={x} style={{ background: heat(v) }}>{pc(v)}</td>; })}
            <td className={"p1m-yr " + tone(yr)}>{pc(yr)}</td></tr>; })}
          <tr className="p1m-sum"><th scope="row" className="p1m-y">Average</th>{st.map((x) => <td key={x.m} style={{ background: heat(x.avg) }}>{pc(x.avg)}</td>)}<td /></tr>
          <tr><th scope="row" className="p1m-y">Higher in</th>{st.map((x) => <td key={x.m} className="p1m-cnt">{x.n ? `${x.up} of ${x.n}` : "—"}</td>)}<td /></tr>
        </tbody></table></div>
      <p className="p1-sm p1-fnt">A month runs from the last close of the month before to its own last close. {curY} so far is shown, not counted in the averages.</p>
    </section>
  </>;
}

/* ---------------------------------------------------------------- Sectors by month */
function ByMonth({ month, nextM, setMonth, onOpen }: { month: number; nextM: number; setMonth: (m: number) => void; onOpen: (c: string) => void }) {
  const q = useRank(month);
  const [all, setAll] = useState(false);
  const r = q.data;
  const rows = r?.rows.filter((x) => x.gap_vs_nifty500 != null) ?? [];
  const maxAbs = Math.max(0.01, ...rows.map((x) => Math.abs(x.gap_vs_nifty500!)));
  const shown: (typeof rows[number] | null)[] = all || rows.length <= 12 ? rows : [...rows.slice(0, 6), null, ...rows.slice(-6)];
  const yr = r ? `${r.years[0]} to ${r.years[r.years.length - 1]}` : "";
  const top = rows[0], low = rows[rows.length - 1];
  return <>
    <section className="p1-c">
      <div className="p1-row p1sn-bar"><span className="p1-lab">Month</span>
        <div className="p1-seg p1sn-months" role="group" aria-label="Month">{MON.map((x, i) => <button key={x} type="button" aria-pressed={i + 1 === month} onClick={() => setMonth(i + 1)}>{x}{i + 1 === nextM ? " · next" : ""}</button>)}</div></div>
      {!r && <p className="p1-sm p1-mut" aria-busy="true">Reading the ranking…</p>}
      {r && top && low && <p className="p1-sumln"><b>In {MONL[month - 1]}, {yr},</b> {top.name} did best against the NIFTY 500 ({pts(top.gap_vs_nifty500)} a year on average, ahead in {top.years_ahead} of {top.years} years) and {low.name} did worst ({pts(low.gap_vs_nifty500)}). The NIFTY 500 itself averaged {pc(r.nifty500_avg)}.</p>}
      {r && <div className="p1-tw p1m-freeze2"><table className="p1-t p1sn-rank">
        <thead><tr><th scope="col">#</th><th scope="col">Sector or theme</th><th scope="col" className="p1m-r">Average {MON[month - 1]}</th><th scope="col" className="p1m-c">Against the NIFTY 500</th><th scope="col" className="p1m-r">Gap</th><th scope="col" className="p1m-r">Years ahead</th></tr></thead>
        <tbody>{shown.map((x) => x ? <tr key={x.code}>
          <td className="p1m-rk">{rows.indexOf(x) + 1}</td>
          <td><button type="button" className="p1-lk" onClick={() => onOpen(x.code)}>{x.name}</button><div className="p1-xs p1-fnt">{GROUPS[x.group]}</div></td>
          <td className="p1m-r">{pc(x.avg)}</td>
          <td className="p1m-exb"><span className="p1m-zb" aria-hidden="true"><i className={x.gap_vs_nifty500! >= 0 ? "p1m-up" : "p1m-dn"} style={x.gap_vs_nifty500! >= 0 ? { left: "50%", width: `${(Math.abs(x.gap_vs_nifty500!) / maxAbs) * 50}%` } : { right: "50%", width: `${(Math.abs(x.gap_vs_nifty500!) / maxAbs) * 50}%` }} /></span></td>
          <td className="p1m-r"><b className={tone(x.gap_vs_nifty500)}>{pts(x.gap_vs_nifty500)}</b></td>
          <td className="p1m-r"><span className="p1m-dots" aria-hidden="true">{Array.from({ length: x.years }, (_, k) => <i key={k} className={k < x.years_ahead ? "p1m-on" : ""} />)}</span> {x.years_ahead} of {x.years}</td>
        </tr> : <tr key="gap" className="p1m-gaprow"><td colSpan={6}>… {rows.length - 12} in between · <button type="button" className="p1-lk" onClick={() => setAll(true)}>Show all {rows.length}</button></td></tr>)}</tbody>
      </table></div>}
      {r && all && rows.length > 12 && <button type="button" className="p1-more" onClick={() => setAll(false)}>Show top and bottom six only ▴</button>}
      {r && <p className="p1-xs p1-fnt">{rows.length} sectors and themes with all {r.years.length} years of history; the broad-market indices and the BSE copies of NSE themes are left out. Gap = the sector’s month minus the NIFTY 500’s month, averaged.</p>}
    </section>
    {r && <section className="p1-c">
      <div className="p1-row"><h2 className="p1-ct">The whole calendar</h2><span className="p1-sp" /><span className="p1-sm p1-fnt">average gap against the NIFTY 500 · green: usually ahead</span></div>
      <div className="p1-tw p1m-freeze"><table className="p1-heat p1sn-cal">
        <thead><tr><th scope="col">Sector or theme</th>{MON.map((x, i) => <th key={x} scope="col" className={i + 1 === month ? "p1m-hl" : ""}>{x}</th>)}</tr></thead>
        <tbody>{r.calendar.map((c) => <tr key={c.code}><th scope="row" className="p1m-y">{c.name.replace(/^Nifty /, "")}</th>
          {c.gaps.map((g, i) => <td key={i} style={{ background: heat(g, 4) }} title={`${c.name}, ${MONL[i]}: ${pts(g)}`}>{g == null ? "—" : Math.abs(g) < 0.05 ? "0" : pc(g).replace("%", "")}</td>)}</tr>)}</tbody>
      </table></div>
    </section>}
  </>;
}

/* ---------------------------------------------------------------- Sector cycles */
function Cycles({ list, years, sel, setSel }: { list: ListItem[]; years: number[]; sel: string | null; setSel: (c: string) => void }) {
  const q = useCycles();
  const [all, setAll] = useState(false);
  const c = q.data;
  const rows = useMemo(() => c?.rows ?? [], [c]);
  const pick = sel && rows.some((r) => r.code === sel) ? sel : rows.find((r) => r.code === "NIFPSUBAN")?.code ?? rows[0]?.code ?? "";
  const one = rows.find((r) => r.code === pick);
  const chart = useRef<HTMLElement>(null);
  const choose = (code: string) => { setSel(code); requestAnimationFrame(() => chart.current?.scrollIntoView?.({ block: "center", behavior: "smooth" })); };
  const pickList = useMemo(() => list.filter((x) => rows.some((r) => r.code === x.code)), [list, rows]);
  if (!c) return <section className="p1-c"><p className="p1-sm p1-mut" aria-busy="true">{q.isError ? "The year-by-year ranks are not available right now." : "Reading the year-by-year ranks…"}</p></section>;
  return <>
    <section className="p1-c">
      <p className="p1-sumln p1m-first">Leadership turns. Each column ranks {rows.length} sectors and themes by their calendar-year move; follow a row to see a sector rise and fall through the ranks. Select a sector for its cycle against the NIFTY 500.</p>
      <div className="p1-tw p1m-freeze2"><table className="p1-t p1sn-cyc">
        <thead><tr><th scope="col">Sector or theme</th>{c.years.map((y) => <th key={y} scope="col" className="p1m-c">{y === c.current ? `${y} so far` : y}<div className="p1-xs p1-fnt">NIFTY 500 {pc(c.nifty500[y], 1)}</div></th>)}</tr></thead>
        <tbody>{(all ? rows : rows.slice(0, 12)).map((r) => <tr key={r.code} className={r.code === pick ? "p1m-sel" : ""}>
          <th scope="row"><button type="button" className="p1-lk" aria-pressed={r.code === pick} onClick={() => choose(r.code)}>{r.name}</button></th>
          {c.years.map((y) => { const k = r.year_ranks[y]; if (!k) return <td key={y} className="p1m-c">—</td>;
            const t = k.rank <= 5 ? "p1m-top" : k.rank > k.of - 5 ? "p1m-bot" : "";
            return <td key={y} className="p1m-c"><span className={"p1m-rkc " + t}>#{k.rank}</span><small className={tone(k.pct)}>{pc(k.pct, 0)}</small></td>; })}
        </tr>)}</tbody></table></div>
      {rows.length > 12 && <button type="button" className="p1-more" onClick={() => setAll(!all)}>{all ? "Show the first 12 ▴" : `Show all ${rows.length} ▾`}</button>}
      <p className="p1-xs p1-fnt">Green: top five that year. Red: bottom five. Sorted by {c.current} so far. {years.length ? `Full years ${years[0]} to ${years[years.length - 1]}.` : ""}</p>
    </section>
    {one && <section className="p1-c" ref={chart}>
      <div className="p1-row"><h2 className="p1-ct">{one.name}: its cycle against the market</h2><span className="p1-sp" />
        <Picker id="cy" list={pickList} years={years} cur={pick} onPick={(x) => x && setSel(x)} label="Sector" /></div>
      <p className="p1-sm p1-mut">The line is the sector’s last 12 months minus the NIFTY 500’s. Above zero, it led the market over the past year; below, it lagged. The turns are its cycle.</p>
      <CycleLine name={one.name} rel={one.rel12} />
    </section>}
    <section className="p1-c p1m-note">
      <p className="p1-sm p1-mut"><b>Industries next.</b> FinLit keeps month-by-month history for indices only. Industry cycles (Sector Pulse’s 38 industries) need a monthly history of each industry, which the site does not store yet.</p>
    </section>
  </>;
}
