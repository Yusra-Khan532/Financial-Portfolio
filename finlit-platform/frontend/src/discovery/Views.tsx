// Task #251 (the 19 Nov Discover pack), task #260 (the 20 Nov pack): the views of /discover. Themes (opening) · What changed · Sectors · All companies;
// each theme, event, macro sector, sector and industry has its own page and path with a breadcrumb, so Back works and a link can be shared (model.ts).
// Task #715: the opening views (Themes, What changed, Sectors) moved to components/discover/v715; this file keeps the detail pages and All companies.
import { useMemo, useState, type ReactNode } from "react";
import { Link } from "react-router";
import { prefs, usePrefs } from "../lib/prefs";
import { StateChip } from "../components/sectors/Parts";
import { stateParts } from "../lib/sectors";
import { I, type InfoKey } from "./Info";
import { useDsc } from "./ctx";
import { CompanyTable, Locked, Stage, useStickyHead } from "./CompanyTable";
import { feedFor } from "./bucket";
import { Dd, Ico } from "./Toolbar";
import { dateFormat } from "../lib/format";
import { alsoWords } from "./words";
import { ARROW, BASE, BRIEF_CARDS, CORNERS, EVENTS, STAGES, STAGE_CLASS, VIEW_PATH, daysOld, filterRows, fmtDate, useFeed, industryPath, macroPath, pct,
  sectorPath, short, slug, stat, themePath, tone, type Corner as CornerT, type Filing, type DRow, type TState } from "./model";
import { capFirst } from "../lib/dots";

const pctOf = (n: number, of: number) => (of ? Math.round((n / of) * 100) : 0);
const scrollToTable = () => setTimeout(() => document.getElementById("dsc-tbl-top")?.scrollIntoView?.({ block: "start", behavior: "smooth" }), 40);
function count<T>(rows: T[], key: (r: T) => string | null | undefined): [string, number][] {
  const m = new Map<string, number>();
  rows.forEach((r) => { const k = key(r); if (k) m.set(k, (m.get(k) || 0) + 1); });
  return [...m.entries()].sort((a, b) => b[1] - a[1] || a[0].localeCompare(b[0]));
}

// ------------------------------------------------------------------------------------------------ small parts
function StageBar({ rows, tall }: { rows: DRow[]; tall?: boolean }) {
  const sg: Record<string, number> = {};
  rows.forEach((r) => { sg[r.st] = (sg[r.st] || 0) + 1; });
  return <div className={"dsc-bar" + (tall ? " tall" : "")} aria-hidden="true">{STAGES.map((k) => sg[k] ? <i key={k} className={"dsc-s-" + STAGE_CLASS[k]} style={{ flex: sg[k] }} /> : null)}</div>;
}
/** Task #505 (D6): the key line under the Themes sentence. The "i" buttons sit here, each with its name, instead of inside the sentence:
 *  "Stage ⓘ ● Operating … | Median move ⓘ  Long-term uptrend ⓘ". */
export function StageLegend() {
  return <div className="dsc-leg"><span className="dsc-leg-k">Stage<I k="stage" /></span>{STAGES.map((k) => <span key={k}><i className={"dsc-s-" + STAGE_CLASS[k]} />{k}</span>)}
    <span className="dsc-leg-sep" aria-hidden="true" /><span className="dsc-leg-k">Median move<I k="median" /></span><span className="dsc-leg-k">Long-term uptrend<I k="uptrend" /></span></div>;
}
function Kpi({ l, v, i, small, cls }: { l: string; v: ReactNode; i?: InfoKey; small?: ReactNode; cls?: string }) {
  return <div className="dsc-kpi"><div className="l">{l}{i ? <I k={i} /> : null}</div><div className={"v " + (cls ?? "")}>{v}</div>{small ? <small>{small}</small> : null}</div>;
}
function Crumb({ trail, here }: { trail: [string, string][]; here: string }) {
  return <nav className="dsc-crumb" aria-label="Breadcrumb">{trail.map(([to, l]) => <span key={to} className="dsc-cr"><Link to={to}>{l}</Link><span aria-hidden="true">›</span></span>)}<span aria-current="page">{here}</span></nav>;
}
const Jump = () => <button type="button" className="dsc-btn" onClick={scrollToTable}>Companies ↓</button>;

/** The Sector Rotation box with its arrow and colour (SHARED §3). */
export function RotChip({ cc, cn }: { cc: CornerT | null; cn?: string | null }) {
  return cc ? <span className={"dsc-rc dsc-rc-" + cc}><b aria-hidden="true">{ARROW[cc]}</b>{cn ?? CORNERS[cc]}</span> : <span className="dsc-na">No reading</span>;
}
/** The Sector Pulse state as on the Sector Pulse page: its chip and the shared words. */
/** The Sector Pulse state as on the Sector Pulse page's table (task #86): the chip carries the main words and "after a deep fall" sits under it, so it fits a
 *  column. `.sx` carries the Pulse page's chip colours. */
export function PulseChip({ name }: { name: string | null }) {
  if (!name) return <span className="dsc-na">No reading</span>;
  const w = stateParts(name);
  return <span className="sx dsc-sxw"><StateChip state={name} word={w.main} />{w.note ? <small className="dsc-pn">{w.note}</small> : null}</span>;
}
/** "rank 13 of 37 · 2 wks"; and "read as part of …" when a small industry is read inside its sector (SHARED §3). */
export function RankLine({ r, ind }: { r: Pick<DRow, "rk" | "of" | "wk" | "grpName">; ind?: string | null }) {
  const part = r.grpName && ind && r.grpName.replace(/,/g, "") !== ind.replace(/,/g, "") ? r.grpName : null;
  return <>{r.rk ? <small className="dsc-rk">rank {r.rk} of {r.of ?? 37}{r.wk != null ? ` · ${capFirst(r.wk)} wk${r.wk === 1 ? "" : "s"}` : ""}</small> : null}{part ? <small className="dsc-rk">read as part of {part}</small> : null}</>;
}
/** A red "N days old" tag when a reading is more than a week old (SHARED §3). */
export function Stale({ date }: { date: string | null }) {
  const n = daysOld(date);
  return n != null && n > 7 ? <span className="dsc-stale" title="Sector Pulse is read every day and Sector Rotation every week; this page shows the newest reading there is">{n} days old</span> : null;
}
function ReadingsNote() {
  const c = useDsc();
  return <p className="dsc-foot">Sector Rotation (weekly) and Sector Pulse (daily) readings of {c.d.rotLabel ?? (fmtDate(c.d.rotDate) || "the latest week")}.<Stale date={c.d.rotDate} /> An industry with no reading has too few liquid stocks; a small industry is read as part of its sector.</p>;
}
/** Six bars, then "Show all N …" with the rest (SPEC §5.3, §7). */
function HBars({ items, unit, onPick, picked, href }: { items: [string, number, string?][]; unit: string; onPick?: (k: string) => void; picked?: string | null; href?: (k: string) => string | null }) {
  const max = Math.max(1, ...items.map((x) => x[1]));
  const row = ([k, n, label]: [string, number, string?]) => {
    const to = href?.(k), l = label ?? k;
    return <div key={k} className="dsc-hb">
      {onPick ? <button type="button" aria-pressed={picked === k} title={l} onClick={() => onPick(k)}>{l}</button> : to ? <Link to={to} title={l}>{l}</Link> : <span title={l}>{l}</span>}
      <span className="t"><i style={{ width: `${Math.max(1.5, (n / max) * 100)}%` }} /></span><b>{n}</b></div>;
  };
  const top = items.slice(0, 6), rest = items.slice(6);
  return <><div className="dsc-hbars">{top.map(row)}</div>
    {rest.length > 0 && <details className="dsc-more"><summary><span>Show all {items.length} {unit}</span><i aria-hidden="true">▾</i></summary><div className="dsc-hbars">{rest.map(row)}</div></details>}</>;
}
/** Task #303 (version 3): the latest filings, one line each, full width: date · kind · company and headline · open; three shown, then "Show all N" (SPEC
 *  §5.4, §6). It follows the table's filters below it (task #296). */
const dshort = (d: string, now = new Date()) => {
  const x = new Date(d.length === 10 ? d + "T00:00:00" : d);
  if (Number.isNaN(x.getTime())) return "";
  return x.getFullYear() === now.getFullYear() ? dateFormat({ day: "numeric", month: "short" }).format(x) : dateFormat({ month: "short", year: "numeric" }).format(x);
};
function FeedPanel({ title, list, filtered, total }: { title: string; list: Filing[]; filtered: boolean; total: number }) {
  const c = useDsc();
  const li = (f: Filing) => <li key={f.s + f.d + f.t}><span className="dw-fd" title={fmtDate(f.d)}>{dshort(f.d)}</span><span className="dw-fe">{f.el}</span>
    <span className="dw-ft" title={f.t}><b>{short(c.by.get(f.s)?.n ?? f.n)}</b> {f.t}</span>
    {f.l ? <a href={f.l} target="_blank" rel="noopener noreferrer" aria-label={`Open the filing: ${short(c.by.get(f.s)?.n ?? f.n)}`}>{Ico.ext}</a> : <span title="The exchange link is not held" />}</li>;
  return <section className="dsc-panel dsc-mb dw-feed" aria-label={title}><div className="dw-fh"><h3>{title}</h3>
    <span className="dw-fn">{filtered ? `${list.length} for your filters` : `${total} newest`}</span></div>
    {list.length ? <><ul className="dw-fl">{list.slice(0, 3).map(li)}</ul>
      {list.length > 3 && <details className="dw-fmore"><summary><span>Show all {list.length}</span><i aria-hidden="true">▾</i></summary><ul className="dw-fl">{list.slice(3).map(li)}</ul></details>}</>
      : <p className="dsc-na">{filtered ? "No filing from a company in your filters." : `No such filing in the last ${c.d.board?.days ?? 90} days.`}</p>}
  </section>;
}
/** Task #296: the "Latest …" panel of a theme or event page follows the table's filters below it: only the filings of companies that pass them (null = no
 *  filter on, the whole feed). */
function useFeedKeep(rows: DRow[], by: { event?: string; theme?: string }, board: Filing[], sort?: string): { list: Filing[]; filtered: boolean } {
  const c = useDsc(), S = c.T("", sort);
  const on = !!(S.stage || S.size || S.lt || S.pr || S.cn || S.mac || S.sct || S.ind || S.mine || S.q || S.lenses.length || S.cell);
  const full = useFeed(by, on);       // the board has the newest 12; a filtered panel reads the whole 90 days
  const keep = useMemo(() => (on ? new Set(filterRows(rows, S, c.onList).map((r) => r.s)) : null), [on, rows, S, c]); // eslint-disable-line react-hooks/exhaustive-deps
  return { list: feedFor(on ? full.data?.filings ?? board : board, keep), filtered: on };
}
function FourKpis({ rows }: { rows: DRow[] }) {
  const c = useDsc(), s = stat(rows);
  return <div className="dsc-kpis">
    <Kpi l="Companies" v={s.n} />
    <Kpi l="3-month median" i="median" v={pct(s.m3)} cls={tone(s.m3)} />
    <Kpi l="1-year median" i="m1y" v={pct(s.m1y)} cls={tone(s.m1y)} />
    <Kpi l="In a long-term uptrend" i="uptrend" v={c.prismOpen ? s.up : <Locked />} small={c.prismOpen ? `of ${s.n}` : "part of Gold"} />
  </div>;
}

// ------------------------------------------------------------------------------------------------ Theme page (§5)
type Lvl = "mac" | "sct" | "ind";
const LVL_WORD: Record<Lvl, [string, string, string]> = { mac: ["Macro sector", "macro sector", "macro sectors"], sct: ["Sector", "sector", "sectors"], ind: ["Industry", "industry", "industries"] };
function WhereTheySit({ rows }: { rows: DRow[] }) {
  const c = useDsc(), key = "", S = c.T(key);
  const [lvl, setLvl] = useState<Lvl>("ind");
  const items = count(rows, (r) => r[lvl === "mac" ? "mac" : lvl === "sct" ? "sct" : "ind"]);
  const pick = (k: string) => { const on = S[lvl] === k; c.setT(key, { mac: "", sct: "", ind: "", [lvl]: on ? "" : k, page: 0 } as Partial<TState>); if (!on) scrollToTable(); };
  const nClass = lvl === "mac" ? 12 : lvl === "sct" ? 22 : 59;
  return <div className="dsc-panel"><h3>Where these companies sit <I k="nse" /></h3>
    <div className="dsc-seg sm" role="group" aria-label="Level">{(["mac", "sct", "ind"] as Lvl[]).map((k) => <button key={k} type="button" aria-pressed={lvl === k} onClick={() => setLvl(k)}>{LVL_WORD[k][0]}</button>)}</div>
    <p className="dsc-line">{items.length} {items.length === 1 ? LVL_WORD[lvl][1] : LVL_WORD[lvl][2]} of NSE’s {nClass} on NSE’s classification. Pick one to list its companies below.</p>
    {items.length ? <HBars items={items} unit={LVL_WORD[lvl][2]} onPick={pick} picked={S[lvl] || null} /> : <p className="dsc-na">No NSE classification for these companies yet.</p>}
  </div>;
}
export function ThemePage({ theme }: { theme: string }) {
  const c = useDsc(), b = c.d.board!, t = b.themes.find((x) => x.name === theme)!;
  const rows = useMemo(() => c.d.rows.filter((r) => r.th === theme), [c.d.rows, theme]);
  const feed = useFeedKeep(rows, { theme }, b.thfil?.[theme] ?? []);
  const s = stat(rows), yours = rows.filter((r) => c.onList(r.s));
  const sg = count(rows, (r) => r.st), sgN = new Map(sg);
  const p = usePrefs(), id = slug(theme), following = p.followThemes.includes(id);
  const follow = () => prefs.set({ followThemes: following ? p.followThemes.filter((x) => x !== id) : [...p.followThemes, id] });
  return <>
    <Crumb trail={[[BASE, "Themes"]]} here={t.label} />
    <div className="dsc-dh"><div><h1 className="ui-title dsc-th1">{t.label}{t.broad && <><span className="dsc-flg">Broad</span><I k="broad" /></>}</h1>
      <p>{s.n} {s.n === 1 ? "company has" : "companies have"} this as their main theme{t.also ? <>, and {alsoWords(t.also)} <I k="also" /></> : null}.</p></div>
      <div className="dsc-dha"><Jump />
        <Dd label="What to check" icon={Ico.list} title="What to check in this theme" wide right cls="dw-chk">{() => <>
          {t.verify.length ? <ol className="dbx-vl">{t.verify.slice(0, 5).map((v) => <li key={v}>{v}</li>)}</ol> : <p className="dbx-pn">No checklist for this theme yet.</p>}
          <p className="dbx-pn">Questions to answer from the company’s own documents before taking a theme mention at face value.</p>
          <p className="dbx-pn">A theme word or a filing alone is not proof of real business. Check the figures, orders and status in the company’s own documents.</p></>}</Dd>
        <button type="button" className="dsc-btn dsc-follow" aria-pressed={following} onClick={follow} title="Kept with your settings; FinLit does not send a message about a theme yet">{following ? "✓ Following" : "☆ Follow this theme"}</button></div></div>
    <div className="dsc-kpis">
      <Kpi l="Companies" v={s.n} small={yours.length ? `${yours.length} of yours` : c.signedIn ? "none of yours" : undefined} />
      <Kpi l="3-month median" i="median" v={pct(s.m3)} cls={tone(s.m3)} />
      <Kpi l="1-year median" i="m1y" v={pct(s.m1y)} cls={tone(s.m1y)} />
      <Kpi l="In a long-term uptrend" i="uptrend" v={c.prismOpen ? s.up : <Locked />} small={c.prismOpen ? `of ${s.n} (${pctOf(s.up, s.n)}%)` : "part of Gold"} />
      <Kpi l="Filings, 90 days" i="filings" v={t.news.filings} small={`${t.news.positive} positive, ${t.news.negative} negative tone`} />
    </div>
    <div className="dsc-two">
      <div className="dsc-panel"><h3>How far along <I k="stage" /></h3><StageBar rows={rows} tall />
        <table className="dsc-stg"><tbody>{STAGES.map((k) => { const n = sgN.get(k) ?? 0; return <tr key={k}><td><Stage st={k} /></td><td className="r num">{n}</td><td className="r num dsc-na">{pctOf(n, s.n)}%</td></tr>; })}</tbody></table></div>
      <WhereTheySit rows={rows} />
    </div>
    <FeedPanel title="Latest filings in this theme" list={feed.list} filtered={feed.filtered} total={(b.thfil?.[theme] ?? []).length} />
    <CompanyTable title={"Companies in " + t.label} base={rows} />
  </>;
}

export function EventPage({ k }: { k: string }) {
  const c = useDsc(), b = c.d.board!;
  const brief = BRIEF_CARDS.find((x) => x.k === k);
  const rows = useMemo(() => c.d.rows.filter((r) => r.ev[k]), [c.d.rows, k]);
  const feed = useFeedKeep(rows, { event: k }, b.efil[k] ?? [], "ev");
  if (brief) return <>
    <Crumb trail={[[VIEW_PATH["what-changed"], "What changed"]]} here={brief.t} />
    <div className="dsc-dh"><div><h1 className="ui-title dsc-th1">{brief.t} <span className="dsc-flg teal">From briefs</span></h1><p>Each item comes from a full company brief, with its value, its date and the page of the filing it is on. More companies appear as briefs are written.</p></div></div>
    <div className="dsc-panel"><p className="dsc-na">No full company brief with these items is published yet.</p></div>
  </>;
  const e = EVENTS.find((x) => x.k === k)!;
  const s = stat(rows);
  return <>
    <Crumb trail={[[VIEW_PATH["what-changed"], "What changed"]]} here={e.t} />
    <div className="dsc-dh"><div><h1 className="ui-title dsc-th1">{e.t}</h1><p>{s.n} {s.n === 1 ? "company" : "companies"} made at least one exchange filing in the last {b.days} days that FinLit sorts under {e.t}. Sorted by how many such filings each made.</p></div><div className="dsc-dha"><Jump /></div></div>
    <FourKpis rows={rows} />
    <FeedPanel title="Latest of these filings" list={feed.list} filtered={feed.filtered} total={(b.efil[k] ?? []).length} />
    <CompanyTable title={"Companies with " + e.t.toLowerCase()} base={rows} defaultSort="ev" event={k} />
  </>;
}

// ------------------------------------------------------------------------------------------------ Sectors (§7)
/** One reading per industry: the first company of it that carries a Rotation box (they all share their industry's group). */
function indReading(rows: DRow[]): DRow | undefined { return rows.find((r) => r.cc) ?? rows.find((r) => r.pulse) ?? rows[0]; }
/** One industry row: the columns of SPEC §7 (Industry with "sector · macro sector", Companies, Largest specific theme, 3-month median, Long-term uptrend,
 *  Sector Rotation with "rank N of 37 · W wks", Sector Pulse). */
function IndRow({ ind, rows, sub = true, cls }: { ind: string; rows: DRow[]; sub?: boolean; cls?: string }) {
  const c = useDsc(), st = stat(rows), ro = indReading(rows), theme = (t: string) => c.d.board?.themes.find((x) => x.name === t);
  const ts = count(rows, (r) => r.th), tt = ts.find(([x]) => !theme(x)?.broad);
  return <tr className={cls}><td className="indc"><Link className="rowa" to={industryPath(ind)}>{ind}</Link>{sub && ro?.sct ? <small>{ro.sct} · {capFirst(ro.mac)}</small> : null}</td>
    <td className="r num dsc-gs">{rows.length}</td>
    <td>{tt ? <><Link className="dsc-tl" to={themePath(tt[0])}>{theme(tt[0])?.short ?? tt[0]}</Link> <span className="dsc-na">{tt[1]}</span></> : <span className="dsc-na">Broad groups only</span>}</td>
    <td className={"r num dsc-gs " + tone(st.m3)}>{pct(st.m3)}</td>
    <td className="r num">{c.prismOpen ? `${st.up} of ${st.n}` : <Locked />}</td>
    <td className="rotc dsc-gs"><RotChip cc={ro?.cc ?? null} cn={ro?.cn} />{ro && <RankLine r={ro} ind={ind} />}</td>
    <td><PulseChip name={ro?.pulse ?? null} /></td></tr>;
}
/** Developer file 53: the industries table's columns in three named groups over the column names, a divider where each starts (as in the company table). */
export const IND_GROUPS = ["Its companies in Discover", "Their price moves", "The industry's readings"];
const IND_HEAD = (first: string) => <>
  <tr className="dsc-grp"><th scope="col" className="indc" />{IND_GROUPS.map((g) => <th key={g} scope="colgroup" colSpan={2} className="dsc-gs"><span>{g}</span></th>)}</tr>
  <tr className="dsc-cols"><th scope="col">{first}</th><th scope="col" className="r dsc-gs">Companies</th><th scope="col">Largest specific theme <I k="largest" /></th>
  <th scope="col" className="r dsc-gs">3-month median <I k="median" /></th><th scope="col" className="r">Long-term uptrend <I k="uptrend" /></th>
  <th scope="col" className="dsc-gs">Sector Rotation <I k="corner" /></th><th scope="col">Sector Pulse <I k="pulse" /></th></tr></>;
/** The highest level above with exactly these companies (backend board.sector_pages `same`): a macro sector with one sector, a sector with one industry. */
export function sameList(all: DRow[], rows: DRow[], mac: string | null, sct?: string | null): { kind: string; name: string; to: string } | null {
  const is = (list: DRow[]) => list.length === rows.length && rows.every((r) => r.mac === mac);
  if (!mac || !rows.length) return null;
  if (is(all.filter((r) => r.mac === mac))) return { kind: "macro sector", name: mac, to: macroPath(mac) };
  return sct && rows.every((r) => r.sct === sct) && is(all.filter((r) => r.mac === mac && r.sct === sct)) ? { kind: "sector", name: sct, to: sectorPath(mac, sct) } : null;
}
const SameAs = ({ at }: { at: ReturnType<typeof sameList> }) => at && <> The same companies as in the {at.kind} <Link to={at.to}>{at.name}</Link>.</>;

/** A macro sector page (/discover/sectors/<macro>) or a sector page (/discover/sectors/<macro>/<sector>). */
export function MacroPage({ m, sc }: { m: string; sc?: string }) {
  const c = useDsc();
  const rows = useMemo(() => c.d.rows.filter((r) => r.mac === m && (!sc || r.sct === sc)), [c.d.rows, m, sc]);
  const name = sc ?? m, s = stat(rows), tl = count(rows, (r) => r.th);
  const inds = count(rows, (r) => r.ind), secs = count(rows, (r) => r.sct);
  const theme = (t: string) => c.d.board?.themes.find((x) => x.name === t);
  const S = c.T(""), cell = S.cell, box = useStickyHead();
  const lead = sc ? `${s.n} ${s.n === 1 ? "company" : "companies"} in ${inds.length} ${inds.length === 1 ? "industry" : "industries"}, placed in ${tl.length} ${tl.length === 1 ? "theme" : "themes"}.`
    : `${s.n} ${s.n === 1 ? "company" : "companies"} in ${secs.length} ${secs.length === 1 ? "sector" : "sectors"} and ${inds.length} ${inds.length === 1 ? "industry" : "industries"}, placed in ${tl.length} ${tl.length === 1 ? "theme" : "themes"}.`;
  const indRows = (list: DRow[]) => count(list, (r) => r.ind).map(([i]) => [i, list.filter((r) => r.ind === i)] as [string, DRow[]]);
  return <>
    <Crumb trail={sc ? [[VIEW_PATH.sectors, "Sectors"], [macroPath(m), m]] : [[VIEW_PATH.sectors, "Sectors"]]} here={name} />
    <div className="dsc-dh"><div><p className="dsc-kind">{sc ? "Sector" : "Macro sector"} · NSE</p><h1 className="ui-title dsc-th1">{name}</h1><p>{lead}{sc && <SameAs at={sameList(c.d.rows, rows, m)} />}</p></div><div className="dsc-dha"><Jump /></div></div>
    <FourKpis rows={rows} />
    <div className="dsc-panel dsc-mb"><h3>{sc ? "Industries in this sector" : "Sectors and industries"}</h3>
      <div className="dsc-tw dsc-stick" ref={box}><table className="dsc-ind"><thead>{IND_HEAD(sc ? "Industry" : "Sector › industry")}</thead>
        <tbody>{sc ? indRows(rows).map(([i, r]) => <IndRow key={i} ind={i} rows={r} sub={false} />)
          : secs.map(([sct]) => { const sr = rows.filter((r) => r.sct === sct), st = stat(sr); return [
            <tr key={"s-" + sct} className="dsc-secrow"><td className="indc"><Link className="rowa" to={sectorPath(m, sct)}>{sct}</Link><small>{((n) => `${n} ${n === 1 ? "industry" : "industries"}`)(new Set(sr.map((r) => r.ind).filter(Boolean)).size)}</small></td>
              <td className="r num dsc-gs">{sr.length}</td><td /><td className={"r num dsc-gs " + tone(st.m3)}>{pct(st.m3)}</td><td className="r num">{c.prismOpen ? `${st.up} of ${st.n}` : <Locked />}</td><td className="dsc-gs" /><td /></tr>,
            ...indRows(sr).map(([i, r]) => <IndRow key={i} ind={i} rows={r} sub={false} cls="dsc-indrow" />)]; })}</tbody></table></div>
      <ReadingsNote /></div>
    <div className="dsc-panel dsc-mb"><h3>Themes in this {sc ? "sector" : "macro sector"} <I k="themesin" /></h3>
      <HBars items={tl.map(([t, n]) => [t, n, theme(t)?.label ?? t])} unit="themes" picked={cell}
        onPick={(t) => { c.setT("", { cell: cell === t ? null : t, page: 0 }); if (cell !== t) scrollToTable(); }} /></div>
    <CompanyTable title={"Companies in " + name} base={rows} />
  </>;
}
/** An industry page (/discover/industries/<industry>), new in the 20 Nov pack. */
export function IndustryPage({ ind }: { ind: string }) {
  const c = useDsc();
  const rows = useMemo(() => c.d.rows.filter((r) => r.ind === ind), [c.d.rows, ind]);
  const ro = indReading(rows), mac = ro?.mac ?? null, sct = ro?.sct ?? null, tl = count(rows, (r) => r.th), S = c.T(""), cell = S.cell;
  const theme = (t: string) => c.d.board?.themes.find((x) => x.name === t);
  const trail: [string, string][] = [[VIEW_PATH.sectors, "Sectors"], ...(mac ? [[macroPath(mac), mac] as [string, string]] : []), ...(mac && sct ? [[sectorPath(mac, sct), sct] as [string, string]] : [])];
  return <>
    <Crumb trail={trail} here={ind} />
    <div className="dsc-dh"><div><p className="dsc-kind">Industry · NSE</p><h1 className="ui-title dsc-th1">{ind}</h1><p>{rows.length} {rows.length === 1 ? "company" : "companies"}, placed in {tl.length} {tl.length === 1 ? "theme" : "themes"}.<SameAs at={sameList(c.d.rows, rows, mac, sct)} /></p></div><div className="dsc-dha"><Jump /></div></div>
    <FourKpis rows={rows} />
    <div className="dsc-two">
      <div className="dsc-panel dsc-endp"><h3>This industry today</h3>
        <dl className="dsc-dl">
          <dt>Sector Rotation <I k="corner" /></dt><dd><RotChip cc={ro?.cc ?? null} cn={ro?.cn} />{ro && <RankLine r={ro} ind={ind} />}</dd>
          <dt>Sector Pulse <I k="pulse" /></dt><dd><PulseChip name={ro?.pulse ?? null} /></dd>
          <dt>Sector</dt><dd>{mac && sct ? <><Link to={sectorPath(mac, sct)}>{sct}</Link><small>in {mac}</small></> : <span className="dsc-na">Not classified</span>}</dd>
        </dl>
        <p className="dsc-foot dsc-end">Readings of {c.d.rotLabel ?? (fmtDate(c.d.rotDate) || "the latest week")}.<Stale date={c.d.rotDate} /></p></div>
      <div className="dsc-panel"><h3>Themes in this industry <I k="themesin" /></h3>
        <HBars items={tl.map(([t, n]) => [t, n, theme(t)?.label ?? t])} unit="themes" picked={cell}
          onPick={(t) => { c.setT("", { cell: cell === t ? null : t, page: 0 }); if (cell !== t) scrollToTable(); }} /></div>
    </div>
    <CompanyTable title={"Companies in " + ind} base={rows} hideCls />
  </>;
}

export function AllView() {
  const c = useDsc();
  return <><div className="dsc-toolbar"><p>Every company placed in Discover. Use the ready-made views and filters to narrow it down.</p></div><CompanyTable title="All companies" base={c.d.rows} /></>;
}
