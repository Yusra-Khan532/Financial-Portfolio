// Task #715 (01 §8, d07–d10, p06, p07): Sectors in three levels, NSE's own classification. Macro sectors: cards with the panel under the row, or the
// macro sector × theme map. Sectors: one grouped table (macro name once per group) with its own open panel. Industries: one table, 15 then all.
// Phone: the macro cards open a sheet; sectors are a grouped list; industries are cards with one note on readings at the top.
import { Fragment, type CSSProperties } from "react";
import { Icon } from "../../../lib/icons";
import { Link } from "react-router";
import { macroPath } from "../../../discovery/model";
import { RotChip, PulseChip } from "../../../discovery/Views";
import { useUI } from "../../../lib/ui";
import { chunk, companiesLink, indSub, inGroup, mapCell, plural, sortLevel, type IndustryFig, type LSort, type MacroFig, type SectorFig } from "./figures";
import { useFigs, useOpenTheme } from "./data";
import { useCols, usePhone, useUiStore } from "./store";
import { Sheet, Tip } from "./Tip";
import { Fig, Seg } from "./Themes";

const SSORT: [LSort, string][] = [["grp", "By macro sector"], ["n", "Most companies"], ["m3", "Best 3-month median"], ["m1y", "Best 1-year median"], ["up", "Most in a long-term uptrend"]];
const ISORT: [LSort, string][] = SSORT.slice(1);

function Bars({ items, max, go }: { items: [string, number][]; max: number; go?: (k: string) => string | null }) {
  return <ul className="d7-bars">{items.map(([k, n]) => { const to = go?.(k);
    return <li key={k}>{to ? <Link className="d7-bl" to={to}>{k}</Link> : <span className="d7-bl">{k}</span>}
      <span className="d7-bt"><i style={{ width: `${Math.max(2, Math.round((n * 100) / (max || 1)))}%` }} /></span><b>{inGroup(n)}</b></li>; })}</ul>;
}
function ThemeChips({ items }: { items: [string, number][] }) {
  const f = useFigs(), openTheme = useOpenTheme();
  return <div className="d7-thchips">{items.map(([t, n]) => <button key={t} type="button" className="d7-thchip" onClick={() => openTheme(t)}><span>{f.labelOf(t)}</span><b>{inGroup(n)}</b></button>)}</div>;
}
const SortSel = ({ value, opts, onChange, gold }: { value: LSort; opts: [LSort, string][]; onChange: (v: LSort) => void; gold: boolean }) =>
  <label className="d7-sel"><span>Sort</span><select value={value} aria-label="Sort" onChange={(e) => onChange(e.target.value as LSort)}>
    {opts.filter(([k]) => gold || k !== "up").map(([k, l]) => <option key={k} value={k}>{l}</option>)}</select></label>;
const noReadLine = "Sector Rotation: no reading for these industries this week, so the Rotation and Pulse labels are left out.";

function MacroPanel({ m, onClose }: { m: MacroFig; onClose: () => void }) {
  const f = useFigs(), phone = usePhone(), [, set] = useUiStore();
  const inds = f.industries.filter((x) => x.mac === m.name), anyRead = inds.some((x) => x.reading);
  const sub = `${inGroup(m.n)} companies placed in Discover · ${plural(m.sectors.length, "sector", "sectors")} · ${plural(m.industries.length, "industry", "industries")}`;
  const all = <Link className="d7-btn go" to={companiesLink({ mac: m.name })}>See all {plural(m.n, "company", "companies")} →</Link>;
  const page = <Link className="d7-btn d7-sec" to={macroPath(m.name)}>Open the sector page →</Link>;
  const body = <div className="d7-p2">
    <div className="d7-pc"><h4>Its sectors</h4>
      <ul className="d7-bars">{m.sectors.map(([k, n]) => <li key={k}><button type="button" className="d7-bl" onClick={() => set({ slev: "sct", scopen: k, sopen: "" })}>{k}</button>
        <span className="d7-bt"><i style={{ width: `${Math.round((n * 100) / (m.sectors[0]?.[1] || 1))}%` }} /></span><b>{inGroup(n)}</b></li>)}</ul></div>
    <div className="d7-pc"><h4>Its largest industries</h4>
      <Bars items={m.industries.slice(0, 8)} max={m.industries[0]?.[1] ?? 1} go={(k) => companiesLink({ ind: k })} />
      {m.industries.length > 8 && <button type="button" className="d7-more" onClick={() => set({ slev: "ind", sopen: "" })}>All {m.industries.length} industries →</button>}</div>
  </div>;
  const foot = anyRead ? "Sector Rotation and Pulse: see the Industries level for this week’s reading of these industries." : noReadLine;
  if (phone) return <Sheet title={m.name} sub={sub} onClose={onClose} foot={all}>{body}<p className="d7-muted">{foot}</p>{page}</Sheet>;
  return <section className="d7-panel" data-d7-panel="macro" aria-label={m.name}>
    <div className="d7-ph"><div><h3>{m.name}</h3><p>{sub}</p></div><div className="d7-pha"><button type="button" className="d7-x" aria-label="Close" onClick={onClose}>×</button></div></div>
    <div className="d7-pin">{body}<div className="d7-pfoot"><p className="d7-muted">{foot}</p><span className="d7-pfa">{page}{all}</span></div></div>
  </section>;
}

function MacroCards() {
  const f = useFigs(), [ui, set] = useUiStore(), phone = usePhone();
  const [ref, cols] = useCols(phone ? 150 : 240, phone ? 1 : 2, 4);
  const open = f.macros.find((m) => m.name === ui.sopen);
  return <div ref={ref}>{chunk(f.macros, cols).map((row, i) => <div key={i}>
    <div className="d7-grid" style={{ "--d7-cols": cols } as CSSProperties}>{row.map((m) => {
      const on = ui.sopen === m.name;
      return <div key={m.name} className={"d7-mc" + (on ? " on" : "")}>
        <button type="button" className="d7-tc-hit" aria-expanded={on} aria-label={(on ? "Close " : "Open ") + m.name} onClick={() => set({ sopen: on ? "" : m.name })} />
        <div className="d7-mc-h"><h3>{m.name}</h3><b>{inGroup(m.n)}</b></div>
        <p className="d7-muted">{plural(m.sectors.length, "sector", "sectors")} · {plural(m.industries.length, "industry", "industries")}</p>
        <p className="d7-mc-f"><span>3M <Fig v={m.m3} /></span><span>1Y <Fig v={m.m1y} /></span></p>
        <p className="d7-cap">Biggest themes</p>
        <ThemeChips items={m.themes.slice(0, 3)} />
      </div>;
    })}</div>
    {!phone && open && row.includes(open) && <MacroPanel m={open} onClose={() => set({ sopen: "" })} />}
  </div>)}{phone && open && <MacroPanel m={open} onClose={() => set({ sopen: "" })} />}</div>;
}

/** The macro sector × theme map (01 §8.2, d08): counts or % of the row, green by value, text by contrast; a cell opens All companies. */
function SectorThemeMap() {
  const f = useFigs(), [ui, set] = useUiStore(), { theme } = useUI(), dark = theme === "dark";
  const m = f.map;
  return <>
    <div className="d7-smap-bar"><b>Macro sector × theme map</b><Tip k="smap" />
      <Seg label="Show" value={ui.mapPct ? "p" : "n"} onChange={(v) => set({ mapPct: v === "p" })} opts={[["n", "Companies"], ["p", "% of the macro sector"]]} /></div>
    <div className="d7-smap-w" role="region" aria-label="Macro sector × theme map" tabIndex={0}>
      <table className="d7-smap"><thead><tr><th scope="col" className="d7-smap-m">Macro sector</th>
        {m.cols.map((c) => <th key={c.key} scope="col" className={"k-" + c.kind}>{c.label}</th>)}<th scope="col" className="k-all">All</th></tr></thead>
        <tbody>{m.rows.map((r) => <tr key={r.mac}><th scope="row" className="d7-smap-m">{r.mac}</th>
          {r.cells.map((n, i) => {
            const col = m.cols[i], p = r.all ? (n * 100) / r.all : 0;
            if (!n) return <td key={col.key} className={"z k-" + col.kind}>·</td>;
            const h = mapCell(ui.mapPct ? p / 60 : n / 150, dark), title = `${n} ${r.mac} ${col.kind === "other" ? "companies in other themes" : "companies in " + col.label}`;
            return <td key={col.key} className={"k-" + col.kind}><Link className={h.white ? "ink-l" : "ink-d"} style={{ background: h.bg }} title={title}
              to={companiesLink({ mac: r.mac, theme: col.theme })}>{ui.mapPct ? Math.round(p) + "%" : inGroup(n)}</Link></td>;
          })}<td className="k-all"><b>{inGroup(r.all)}</b></td></tr>)}</tbody></table>
    </div>
    <p className="d7-note">The {m.cols.filter((c) => c.kind === "top").length} largest themes, then the rest, then the {m.cols.filter((c) => c.kind === "broad").length} broad groups. Theme names are the same as on the cards.</p>
  </>;
}

function UpCell({ x }: { x: { up: number | null } }) {
  const f = useFigs();
  if (!f.gold) return <span className="d7-goldl d7-sm">Gold</span>;
  return x.up == null ? <span className="mut" title="No figure">—</span> : <span className="d7-upc"><b>{x.up}%</b><i><em style={{ width: `${x.up}%` }} /></i></span>;
}
function GroupHead({ withRead, first }: { withRead?: boolean; first: "mac" | "ind" }) {
  const f = useFigs();
  // a fixed table takes its column widths from the first row, which here is the group heads (colspans): the widths live on the <col>s instead
  const cols = [...(first === "mac" ? ["c-mac", "c-sct"] : ["c-ind"]), "c-n", "c-th", "c-m", "c-m", "c-up", ...(withRead ? ["c-rd"] : [])];
  return <><colgroup>{cols.map((c, i) => <col key={i} className={c} />)}</colgroup><thead>
    <tr className="d7-gh">
      <th colSpan={first === "mac" ? 2 : 1} className="g-plain">{first === "mac" ? "Where NSE places it" : ""}</th>
      <th colSpan={2} className="g-co">Its companies in Discover</th>
      <th colSpan={2} className="g-px">Their price moves</th>
      <th className="g-rd">FinLit’s reading{!f.gold && <span className="d7-lock" title="Part of Gold"><Icon name="lock" size={12} inline /><span className="d7-vh">Gold</span></span>}</th>
      {withRead && <th className="g-ind">The industry’s reading</th>}
    </tr>
    <tr className="d7-ch">
      {first === "mac" ? <><th className="g-plain c-mac">Macro sector</th><th className="g-plain c-sct">Sector</th></> : <th className="g-plain c-ind">Industry</th>}
      <th className="g-co d7-gs c-n">Companies</th><th className="g-co c-th">Largest specific theme <Tip k="ltheme" small /></th>
      <th className="g-px d7-gs c-m">3-month median <Tip k="median" small /></th><th className="g-px c-m">1-year median</th>
      <th className="g-rd d7-gs c-up">Long-term uptrend <Tip k="uptrend" small /></th>
      {withRead && <th className="g-ind d7-gs c-rd">Sector Rotation · Pulse <Tip k="rotc" small /></th>}
    </tr></thead></>;
}
const ThemeLink = ({ x }: { x: { spec: [string, number] | null } }) => {
  const f = useFigs(), openTheme = useOpenTheme();
  return x.spec ? <span className="d7-two"><button type="button" className="d7-link" onClick={() => openTheme(x.spec![0])}>{f.labelOf(x.spec[0])}</button><small>{inGroup(x.spec[1])} of its companies</small></span>
    : <span className="mut" title="No figure">—</span>;
};
const NBar = ({ n, max }: { n: number; max: number }) => <span className="d7-nbar"><b>{inGroup(n)}</b><i><em style={{ width: `${Math.max(2, Math.round((n * 100) / (max || 1)))}%` }} /></i></span>;

function SectorsTable() {
  const f = useFigs(), [ui, set] = useUiStore(), phone = usePhone();
  const key: LSort = !f.gold && ui.ssort === "up" ? "grp" : ui.ssort;
  const order = f.macros.map((m) => m.name), list = sortLevel(f.sectors, key, order), grouped = key === "grp";
  const max = Math.max(1, ...f.sectors.map((x) => x.n));
  const macN = (m: string) => f.macros.find((x) => x.name === m);
  const panel = (x: SectorFig) => <div className="d7-scp">
    <div className="d7-pc"><h4>Its industries</h4><Bars items={x.industries} max={x.industries[0]?.[1] ?? 1} go={(k) => companiesLink({ ind: k })} /><p className="d7-muted">Click an industry for its companies.</p></div>
    <div className="d7-pc"><h4>Biggest themes</h4><ThemeChips items={x.themes.slice(0, 3)} />
      <p className="d7-muted">{f.industries.some((i) => i.sct === x.name && i.reading) ? "Sector Rotation and Pulse: see the Industries level for this week’s reading." : "Sector Rotation and Pulse: no reading this week."}</p>
      <Link className="d7-btn go" to={companiesLink({ sector: x.name })}>See its {plural(x.n, "company", "companies")} →</Link></div>
  </div>;
  if (phone) return <div className="d7-plist">{order.map((m) => { const items = list.filter((x) => x.mac === m); if (!items.length) return null; const M = macN(m);
    return <section key={m} className="d7-pgrp"><header><b>{m}</b><small>{plural(items.length, "sector", "sectors")} · {inGroup(M?.n ?? 0)} companies</small></header>
      {items.map((x) => { const on = ui.scopen === x.name;
        return <div key={x.name} className={"d7-prow" + (on ? " on" : "")}>
          <button type="button" className="d7-prow-h" aria-expanded={on} onClick={() => set({ scopen: on ? "" : x.name })}>
            <span><b>{x.name}</b><small>{plural(x.industries.length, "industry", "industries")} · 3M <Fig v={x.m3} /> · 1Y <Fig v={x.m1y} /></small></span><em>{inGroup(x.n)}</em><i aria-hidden="true">{on ? "▴" : "▾"}</i></button>
          {on && <div className="d7-prow-b"><h4>Its industries</h4><Bars items={x.industries} max={x.industries[0]?.[1] ?? 1} go={(k) => companiesLink({ ind: k })} />
            <Link className="d7-btn go" to={companiesLink({ sector: x.name })}>See its {plural(x.n, "company", "companies")} →</Link></div>}
        </div>; })}</section>; })}</div>;
  return <div className="d7-tcard">
    <div className="d7-ttl"><span>{plural(f.sectors.length, "sector", "sectors")} in {plural(f.macros.length, "macro sector", "macro sectors")} · Open a sector (▸) for its industries and themes.</span>
      <SortSel value={key} opts={SSORT} onChange={(v) => set({ ssort: v })} gold={f.gold} /></div>
    <div className="d7-tw"><table className="d7-tbl d7-stbl"><GroupHead first="mac" />
      <tbody>{list.map((x, i) => {
        const first = grouped ? i === 0 || list[i - 1].mac !== x.mac : true, on = ui.scopen === x.name, M = macN(x.mac);
        const nIn = f.sectors.filter((y) => y.mac === x.mac).length;
        return <Fragment key={x.name}>
          <tr className={(first && grouped && i > 0 ? "gstart" : "") + (on ? " open" : "")}>
            <td className="g-plain c-mac">{(first || !grouped) && <span className="d7-two"><b>{x.mac}</b>{grouped && <small>{plural(nIn, "sector", "sectors")} · {inGroup(M?.n ?? x.n)} companies</small>}</span>}</td>
            <td className="g-plain c-sct"><span className="d7-scn"><button type="button" className={"d7-rb" + (on ? " on" : "")} aria-expanded={on} aria-label={(on ? "Close " : "Open ") + x.name} onClick={() => set({ scopen: on ? "" : x.name })}>›</button>
              <span className="d7-two"><b>{x.name}</b><small>{plural(x.industries.length, "industry", "industries")}</small></span></span></td>
            <td className="g-co d7-gs c-n"><NBar n={x.n} max={max} /></td>
            <td className="g-co c-th"><ThemeLink x={x} /></td>
            <td className="g-px d7-gs c-m"><Fig v={x.m3} /></td><td className="g-px c-m"><Fig v={x.m1y} /></td>
            <td className="g-rd d7-gs c-up"><UpCell x={x} /></td>
          </tr>
          {on && <tr className="d7-subrow"><td className="g-plain" /><td colSpan={6}>{panel(x)}</td></tr>}
        </Fragment>;
      })}</tbody></table></div>
  </div>;
}

function IndustriesTable() {
  const f = useFigs(), [ui, set] = useUiStore(), phone = usePhone();
  const key: LSort = (!f.gold && ui.isort === "up") || ui.isort === "grp" ? "n" : ui.isort;
  const all = sortLevel(f.industries, key), shown = ui.iall ? all : all.slice(0, 15), max = Math.max(1, ...f.industries.map((x) => x.n));
  const head = `${inGroup(f.industries.length)} of NSE’s 59 industries`;
  const read = (x: IndustryFig) => (x.reading ? <span className="d7-rdg"><RotChip cc={x.reading.cc} cn={x.reading.cn} /><PulseChip name={x.reading.pulse} /></span> : <span className="d7-muted">No reading this week</span>);
  const more = all.length > 15 && <div className="d7-tfoot"><span>{inGroup(shown.length)} of {inGroup(all.length)} industries</span>
    <button type="button" className="d7-link" onClick={() => set({ iall: !ui.iall })}>{ui.iall ? "Show the first 15" : `Show all ${all.length} industries`}</button></div>;
  if (phone) return <div>
    <div className="d7-ptop"><b>{head}</b><SortSel value={key} opts={ISORT} onChange={(v) => set({ isort: v })} gold={f.gold} /></div>
    {!f.reading && <p className="d7-muted">Sector Rotation and Sector Pulse have no reading this week, so they are left out.</p>}
    <div className="d7-icards">{shown.map((x) => <Link key={x.name} className="d7-icard" to={companiesLink({ ind: x.name })}>
      <span className="d7-icard-h"><b>{x.name}</b><em>{inGroup(x.n)}</em></span><small>{indSub(x)}</small>
      <span>3M <Fig v={x.m3} /> 1Y <Fig v={x.m1y} /></span>
      {x.spec && <span>Largest specific theme: <span className="d7-lk">{f.labelOf(x.spec[0])}</span></span>}
      {x.reading && read(x)}</Link>)}</div>{more}</div>;
  return <div className="d7-tcard">
    <div className="d7-ttl"><span>{head} have a company in Discover · Open an industry for its companies in All companies.</span>
      <SortSel value={key} opts={ISORT} onChange={(v) => set({ isort: v })} gold={f.gold} /></div>
    <div className="d7-tw"><table className="d7-tbl d7-itbl"><GroupHead first="ind" withRead />
      <tbody>{shown.map((x, i) => <tr key={x.name}>
        <td className="g-plain c-ind"><span className="d7-scn"><span className="d7-rk">{i + 1}</span><span className="d7-two"><Link to={companiesLink({ ind: x.name })}><b>{x.name}</b></Link><small>{indSub(x)}</small></span></span></td>
        <td className="g-co d7-gs c-n"><NBar n={x.n} max={max} /></td>
        <td className="g-co c-th"><ThemeLink x={x} /></td>
        <td className="g-px d7-gs c-m"><Fig v={x.m3} /></td><td className="g-px c-m"><Fig v={x.m1y} /></td>
        <td className="g-rd d7-gs c-up"><UpCell x={x} /></td>
        <td className="g-ind d7-gs c-rd">{read(x)}</td>
      </tr>)}</tbody></table></div>{more}
  </div>;
}

export function SectorsView() {
  const f = useFigs(), [ui, set] = useUiStore(), phone = usePhone();
  return <div className="d7-sectors">
    <div className="d7-tbar">
      {!phone && <p className="d7-line">NSE’s own classification: {f.macros.length} macro sectors, {f.sectors.length} sectors, {f.industries.length} of the 59 industries. <Tip k="nse" /></p>}
      <div className="d7-tbar-r">
        <Seg label="Level" cls="lvl" value={ui.slev} onChange={(v) => set({ slev: v, sopen: "", scopen: "" })}
          opts={[["mac", <>{phone ? "Macro" : "Macro sectors"} <small>{f.macros.length}</small></>], ["sct", <>Sectors <small>{f.sectors.length}</small></>], ["ind", <>Industries <small>{f.industries.length}</small></>]]} />
        {ui.slev === "mac" && <Seg label="Macro sectors as" value={ui.sview} onChange={(v) => set({ sview: v })} opts={[["cards", "Cards"], ["map", phone ? "Map" : "Sector × theme map"]]} />}
      </div>
    </div>
    {ui.slev === "mac" ? (ui.sview === "map" ? <SectorThemeMap /> : <MacroCards />) : ui.slev === "sct" ? <SectorsTable /> : <IndustriesTable />}
  </div>;
}
