// Sector Rotation, Full table view, as the "FinLit final pages" pack draws it (docs/design/finlit-final-pages/09): three cards, the ranking of every industry grouped by box
// (filters, CSV, an opened industry with its best and weakest 6-month stocks), Six months of ranks, How the ranking changed over 12 weeks. Describes the past; never advice.
import { SecH } from "../../sectors/pack/SecHead";
import { Fragment, useEffect, useMemo, useState, type ReactNode } from "react";
import { Link, useSearchParams } from "react-router";
import { useQuery } from "@tanstack/react-query";
import { ApiError, apiGet } from "../../../lib/api";
import { Hideable } from "../../Hideable";
import { Cards, Scroll, Section, StateChip, Tip, BoxChip } from "../../sectors/pack/Common";
import { LockedBlock } from "../../sectors/Parts";
import { BOX, keyOf, short } from "../../../lib/pulsePack";
import { useRotationMap, type RotationMap, type RotationRow } from "../../../lib/rotation";
import { useSectorBoard, type GroupRow, type IndustryPage, type RankedStock } from "../../../lib/sectors";
import { BOXES, breadthWord, byBox, climbers26, fullCards, inRotFilter, lastMonth, move, nextBox, pc, rankAgo, rowSummary, sixMonthRankCards, sixMonths, threeMonths, twelveWeekCards, type Box, type RotFilter } from "../../../lib/rotationPack";
import { BOX_COLOUR, RankLine } from "./RotationSimple";
import { Wallet } from "./Rotation449";
import { inkFor } from "../../../lib/rotation449";
import { LEVEL } from "../../../lib/rotationPack";
import { IndList, Rb, Ticker, fewIn, maxAbs, stateWord, useBasicIndustry, useScrollTo, useSort } from "../../sectors/pack/FullParts";
import { StockCtx } from "../../sectors/pack/Stock537";
import { gl, sq, wordsShow } from "../../../lib/groupWords";
import { rw, rwCards } from "../../../lib/rotationWords";
import { Icon } from "../../../lib/icons";

// ------------------------------------------------------------------------------------------------ task #449 (03 §5): sorting the ranking
export type RankSortKey = "now" | "move" | "name" | "box" | "weeks" | "m1" | "m3" | "m6" | "part" | "pulse";
export const RANK_SORT_NAME: Record<RankSortKey, string> = { now: "Now", move: "1W / 4W", name: "name", box: "Box now", weeks: "Weeks", m1: "1 month", m3: "3 months", m6: "6 months", part: "Taking part", pulse: "Sector Pulse" };
const PULSE_ORDER: Record<string, number> = { rising: 0, crash: 1, bouncing: 2, losing: 3, no_signal: 4, sold_off: 5 };
/** The column's natural order is ascending for Now and names, the box from Ahead and gaining and Sector Pulse from Rising together (03 §5's table). */
export const sortAsc = (k: RankSortKey) => k === "now" || k === "name" || k === "box" || k === "pulse";
export function sortRank(rows: RotationRow[], k: RankSortKey, rev: boolean, pulse: Map<string, GroupRow>): RotationRow[] {
  const v = (r: RotationRow): number | string | null => {
    switch (k) {
      case "now": return r.rank; case "move": return r.rank_change_4w; case "name": return short(r.name).toLowerCase();
      case "box": return r.corner in LEVEL ? -LEVEL[r.corner as Box] : null; case "weeks": return r.weeks_in_corner;
      case "m1": return lastMonth(r); case "m3": return threeMonths(r); case "m6": return sixMonths(r); case "part": return r.breadth_above_50;
      case "pulse": { const g = pulse.get(r.slug); return g?.state_code ? PULSE_ORDER[keyOf(g)] : null; }
    }
  };
  const asc = sortAsc(k) !== rev;
  return [...rows].sort((a, b) => {
    const x = v(a), y = v(b);
    if (x == null || y == null) return x == null && y == null ? 0 : x == null ? 1 : -1;     // blanks last either way
    const c = typeof x === "string" ? x.localeCompare(String(y)) : (x as number) - (y as number);
    return (asc ? c : -c) || (a.rank ?? 999) - (b.rank ?? 999);
  });
}

export const FullCardsRot = ({ m }: { m: RotationMap }) => <Cards items={rwCards(fullCards(m))} />;

const signed = (v: number | null | undefined) => (v == null ? "–" : `${v >= 0 ? "+" : "−"}${Math.abs(v).toFixed(1)}%`);
/** An opened row: its summary, its strongest and weakest 6-month stocks (K1: the ticker only, a link to its report in a new tab, the short name on hover), and on
 *  the Sectors view the sector's industries with each one's box and rank on the Industries ranking (L3), each opening its row on that table. */
function Opened({ r }: { r: RotationRow }) {
  const q = useQuery<IndustryPage, ApiError>({ queryKey: ["sector", r.slug, wordsShow()], queryFn: () => apiGet<IndustryPage>(`/api/sectors/${encodeURIComponent(r.slug)}` + sq()), staleTime: 300_000, retry: false });
  const sectors = wordsShow() === "sectors";
  const ind = useRotationMap("industries", sectors);
  const indB = useSectorBoard("industries", sectors), secB = useSectorBoard("sectors", sectors);   // L3: industries too small for a reading, named under the list
  const stocks = ((q.data?.stocks as RankedStock[] | null) ?? []).filter((s) => s.return_6m_pct != null);
  const best = stocks.slice(0, 5), weak = stocks.length > 5 ? stocks.slice(-3).filter((s) => !best.includes(s)) : [];
  const li = (s: RankedStock) => <li key={s.symbol}><Ticker s={s} logo={false} cls="" />{" "}<b className={(s.return_6m_pct ?? 0) >= 0 ? "sp-good" : "sp-red"}>{signed(s.return_6m_pct)}</b></li>;
  const inds = sectors ? (ind.data?.rows ?? []).filter((x) => (x.sector === r.name || (r.sector != null && x.sector === r.sector)) && x.slug !== r.slug) : [];
  const basic = useBasicIndustry(q.data?.stocks);                         // task #537 K1: each ticker's card names its sector and sub-industry
  const scope = useMemo(() => ({ sector: short(r.name), sub: basic }), [r.name, basic]);
  return (
    <StockCtx.Provider value={scope}>
    <div className="rp-open">
      <p>{rowSummary(r)} <Link to={gl(r.slug)} className="sp-link">Open the {short(r.name)} page →</Link></p>
      {q.isLoading ? <div className="sx-skel" style={{ height: 80 }} role="status" aria-label={`Loading the stocks of ${short(r.name)}`} />
        : q.data && q.data.stocks == null ? <LockedBlock plan="silver" title={rw("The stocks of each industry are part of every paid plan")}>{rw("The boxes and ranks are open to everyone. Silver lists each industry's stocks, strongest 6 months first.")}</LockedBlock>
        : stocks.length ? <div className="rp-open-l"><div><p className="sp-cap sp-good">Strongest 6-month stocks</p><ul>{best.map(li)}</ul></div>{weak.length > 0 && <div><p className="sp-cap sp-red">Weakest</p><ul>{weak.map(li)}</ul></div>}</div>
        : <p className="sp-nil">{rw("No stock list for this industry right now.")}</p>}
    </div>
    <IndList rot sector={short(r.name)} to={(slug) => `/sectors/rotation?show=industries&view=full&open=${encodeURIComponent(slug)}`}
      few={sectors ? fewIn(indB.data, secB.data?.rows.find((g) => g.slug === r.slug)?.industries) : undefined}
      items={inds.map((x) => ({ slug: x.slug, name: short(x.name), stocks: x.stocks_counted, rank: x.rank, chip: <BoxChip corner={x.corner} /> }))} />
    </StockCtx.Provider>
  );
}
/** The opened row (tr.rp-xrow); a row opened from a link (`?open=`) is scrolled to. */
function OpenRow({ r, span, scroll }: { r: RotationRow; span: number; scroll: boolean }) {
  const [row, setRow] = useState<HTMLTableRowElement | null>(null);
  useScrollTo(row?.previousElementSibling as HTMLElement | null ?? null, scroll);
  return <tr className="rp-xrow" id={"rp-x-" + r.slug} ref={setRow}><td colSpan={span}><Opened r={r} /></td></tr>;
}

/** Task #332 (developer file 31, third pass): "Columns: Key figures · All columns" above the table (opens on Key figures); the bell in its own last column, named
 *  after the sector; "best 1 · worst 24" on one line beside the rank line; no Download CSV (decided 23 Nov: no plan offers downloads). */
export function RankingRot({ m, mine, pulse, bell, wal = mine }: { m: RotationMap; mine: Set<string>; pulse: Map<string, GroupRow>; bell?: (r: RotationRow) => ReactNode; wal?: Set<string> }) {
  const [params, setParams] = useSearchParams();
  const asked = params.get("open");
  const [f, setF] = useState<RotFilter>("all"), [open, setOpenRaw] = useState<string | null>(() => (asked && m.rows.some((r) => r.slug === asked) ? asked : null)), [cols, setCols] = useState<"key" | "all">("key");
  // L3: a link to a row (an industry chosen in an opened sector) opens it; opening or closing a row drops the link's ?open=
  const setOpen = (slug: string | null) => { setOpenRaw(slug); if (params.get("open")) { const p = new URLSearchParams(params); p.delete("open"); setParams(p, { replace: true }); } };
  // task #449 (03 §5): every column sorts; first press the natural order, second the reverse, third back to the site's order (groups hide while sorted)
  const [sort, setSort] = useState<{ k: RankSortKey; rev: boolean } | null>(null);
  const press = (k: RankSortKey) => setSort((s) => (!s || s.k !== k ? { k, rev: false } : !s.rev ? { k, rev: true } : null));
  useEffect(() => { if (asked && m.rows.some((r) => r.slug === asked)) { setOpenRaw(asked); setF("all"); setSort(null); } }, [asked, m.rows]);
  const sh = (k: RankSortKey, label: ReactNode, cls = "", extra?: ReactNode) => <th scope="col" className={cls} aria-sort={sort?.k === k ? (sortAsc(k) !== sort.rev ? "ascending" : "descending") : undefined}>
    <button type="button" className="r49-sort" aria-label={`Sort by ${RANK_SORT_NAME[k]}`} onClick={() => press(k)}>{label}<span className="r49-sa" aria-hidden="true">{sort?.k === k ? (sortAsc(k) !== sort.rev ? "▲" : "▼") : "↕"}</span></button>{extra}</th>;
  const rows = useMemo(() => m.rows.filter((r) => inRotFilter(r, f, mine)), [m, f, mine]);
  const groups = byBox(rows);
  const n = (x: RotFilter) => m.rows.filter((r) => inRotFilter(r, x, mine)).length;
  const N = (x: number) => <span className="r49-n"> {x}</span>;
  const filters: [RotFilter, ReactNode][] = [["all", wordsShow() === "sectors" ? "All" : <>All{N(m.rows.length)}</>], ...BOXES.map((b) => [b, <>{BOX[b].word}{N(n(b))}</>] as [RotFilter, ReactNode]), ["next", <>May change next week{N(n("next"))}</>], ...(mine.size ? [["yours", <><Wallet small />{rw("My industries")}{N(n("yours"))}</>] as [RotFilter, ReactNode]] : [])];
  const sorted = sort ? sortRank(rows, sort.k, sort.rev, pulse) : null, key = cols === "key";
  const cls = (v: number | null) => (v == null ? "" : v > 0 ? "sp-good" : v < 0 ? "sp-red" : "");
  const max6 = maxAbs(m.rows.map(sixMonths));                                       // J7: the 6-month bar is scaled to the column's largest move
  const span = (key ? 8 : 11) + (bell ? 1 : 0);
  // J3: the box is a column already, so the band rows go; a darker hairline marks the first row of each later box (grouped only)
  const firsts = sorted ? new Set<string>() : new Set(groups.slice(1).map((g) => g.rows[0]?.slug));
  return (
    <Section id="rp-rank" title={rw("Ranking of every industry")} help={rw("Ranking of every industry. Every ranked group on one list this week, 1 the strongest, grouped by box: its rank and moves, its box and how long it has been there, how it did against the average group, how many of its stocks take part, and its rank over 26 weeks.")} sub={rw("Grouped by box, strongest rank first. Click an industry for its summary and its strongest and weakest stocks.")}>
      <div className="sp-filters" role="group" aria-label="Show">{filters.map(([k, label]) => <button key={k} type="button" className={"sp-fbtn" + (f === k ? " on" : "")} aria-pressed={f === k} onClick={() => setF(k)}>{label}</button>)}</div>
      <div className="sx-src sx-colset" role="group" aria-label="Columns"><span>Columns</span>{([["key", "Key figures"], ["all", "All columns"]] as const).map(([k, l]) => <button key={k} type="button" aria-pressed={cols === k} onClick={() => setCols(k)}>{l}</button>)}</div>
      {sort && <p className="r49-sorted">Sorted by <b>{RANK_SORT_NAME[sort.k]}</b>, {sort.k === "name" ? (sort.rev ? "Z to A" : "A to Z") : sortAsc(sort.k) !== sort.rev ? "low to high" : "high to low"}. Groups are hidden while sorted. <button type="button" className="r49-lnk" onClick={() => setSort(null)}>Back to groups</button></p>}
      <Scroll label={rw("ranking of every industry")}><table className={"sp-tb rp-full sx-ft" + (cols === "key" ? " sx-key" : "")}>
        <thead>
          <tr className="rp-bands r49-caps"><th colSpan={3} className="rp-band"><span>Ranking<Tip label="About “Ranking”" text="Its place among all ranked groups this week, 1 the strongest, and the places moved in 1 and 4 weeks." /></span></th>
            {key ? <td role="none" /> : <th colSpan={2} className="rp-band rp-band-box"><span>Box<Tip label="About “Box”" text="Its box and how many weekly closes it has been there." /></span></th>}
            <th colSpan={key ? 2 : 3} className="rp-band rp-band-vs"><span>Vs the average group<Tip label="About “Vs the average group”" text={rw("How much better (+) or worse (−) the industry did than the average group over 1, 3 and 6 months.")} /></span></th><th colSpan={2} className="rp-band rp-band-br"><span>Breadth<Tip label="About “Breadth”" text="Taking part: how many of its stocks are above their medium-term trend (Most, Some, Few). Sector Pulse: its state there today." /></span></th>
            {!key && <th className="rp-band rp-band-26"><span>26 weeks<Tip label="About “26 weeks”" text="Its rank at each of the last 26 weekly closes, with its best and worst." /></span></th>}{bell && <td role="none" />}</tr>
          <tr>{sh("now", "Now", "rp-w")}{sh("move", "1W / 4W")}{sh("name", wordsShow() === "sectors" ? "Sector" : "Group")}{sh("box", "Box now", "", key ? <Tip label="About “Box”" text="Its box and how many weekly closes it has been there." /> : null)}{sh("weeks", "Weeks", "r sx-cx")}{sh("m1", <span className="r49-nw">1 month</span>, "r")}{sh("m3", <span className="r49-nw">3 months</span>, "r sx-cx")}{sh("m6", <span className="r49-nw">6 months</span>, "r")}{sh("part", "Taking part")}{sh("pulse", "Sector Pulse")}<th scope="col" className="sx-cx">Rank line</th>{bell && <th scope="col" className="sx-alh">Alert</th>}</tr>
        </thead>
        <tbody>{(sorted ? [{ box: null as Box | null, rows: sorted }] : groups as { box: Box | null; rows: RotationRow[] }[]).map((g) => (
          <Fragment key={g.box ?? "sorted"}>
            {g.rows.map((r) => { const on = open === r.slug, bw = breadthWord(r), nb = nextBox(r), pg = pulse.get(r.slug); return (
              <Fragment key={r.slug}>
                <tr className={"rp-row" + (on ? " on" : "") + (mine.has(r.slug) ? " sx-mine" : "") + (firsts.has(r.slug) ? " spx-gfirst" : "")} data-box={r.corner}>
                  <td><button type="button" className="sp-exp" aria-expanded={on} aria-controls={"rp-x-" + r.slug} onClick={() => setOpen(on ? null : r.slug)}><span aria-hidden="true"><Icon name={on ? "chevronDown" : "chevronRight"} inline /></span><b className="rp-now">{r.rank ?? "–"}</b></button></td>
                  <td className="rp-mv2"><span className={(r.rank_change_1w ?? 0) > 0 ? "up" : (r.rank_change_1w ?? 0) < 0 ? "dn" : ""}>{move(r.rank_change_1w)}</span> / <span className={(r.rank_change_4w ?? 0) > 0 ? "up" : (r.rank_change_4w ?? 0) < 0 ? "dn" : ""}>{move(r.rank_change_4w)}</span></td>
                  <td><span className="rp-name r49-rn" title={short(r.name)}><b>{short(r.name)}{wal.has(r.slug) && <Wallet />}</b><small>{r.stocks_counted} stocks</small></span></td>
                  <td><BoxChip corner={r.corner} />{nb && <small className={"rp-maymove rp-t-" + BOX[nb].tone}>may move to {BOX[nb].word}</small>}</td>
                  <td className="r sx-cx">{r.weeks_in_corner}</td>
                  <td className={"r " + cls(lastMonth(r))}>{pc(lastMonth(r))}</td><td className={"r sx-cx " + cls(threeMonths(r))}>{pc(threeMonths(r))}</td><td className={"r spx-rbc " + cls(sixMonths(r))}>{pc(sixMonths(r))}<Rb v={sixMonths(r)} max={max6} /></td>
                  <td>{bw.w ? <span className="rp-bw"><b className={"rp-bw-" + bw.w.toLowerCase()}>{bw.w}</b> · {bw.pct}%</span> : "–"}</td>
                  <td>{pg?.state_code ? <span className="rp-pulse"><i className={"rp-pd rp-pd-" + keyOf(pg)} aria-hidden="true" />{stateWord(keyOf(pg))}</span> : "–"}</td>
                  <td className="sx-cx"><span className="rp-rl26">{r.rank != null ? <RankLine r={r} w={70} h={24} /> : <span className="sp-nil">too new</span>}<small>{r.rank_best_26w != null ? <>best {r.rank_best_26w} · worst {r.rank_worst_26w}</> : null}</small></span></td>
                  {bell && <td className="sx-alc">{bell(r)}</td>}
                </tr>
                {on && <OpenRow r={r} span={span} scroll={asked === r.slug} />}
              </Fragment>); })}
          </Fragment>))}</tbody>
      </table></Scroll>
    </Section>
  );
}
void StateChip;

// ------------------------------------------------------------------------------------------------ Six months of ranks
const rgbOf = (c: number[]) => `rgb(${c.join(",")})`;
const HEAT_RGB = (rank: number, n: number) => {
  const t = (rank - 1) / Math.max(1, n - 1);   // 0 best .. 1 worst: dark green → pale → dark red
  const g = [46, 125, 87], p = [236, 232, 222], r = [184, 58, 58];
  const mix = (a: number[], b: number[], u: number) => a.map((v, i) => Math.round(v + (b[i] - v) * u));
  return t < 0.5 ? mix(g, p, t / 0.5) : mix(p, r, (t - 0.5) / 0.5);
};
const HEAT = (rank: number | null, n: number) => (rank == null ? "transparent" : rgbOf(HEAT_RGB(rank, n)));
/** Task #449 (07 B4): a cell with a figure on it keeps 4.5:1 (white, else the dark ink, else a darker cell). */
const inked = (c: number[]) => { const k = inkFor(c); return { bg: rgbOf(k.bg), fg: k.ink === "light" ? "var(--ui-r49-ink-light)" : "var(--ui-r49-ink-dark)" }; };
const dm = (d: string) => { const M = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]; return `${+d.slice(8, 10)} ${M[+d.slice(5, 7) - 1]}`; };
export function SixMonthRanks({ m }: { m: RotationMap }) {
  const rows = m.rows.filter((r) => r.rank != null).sort((a, b) => a.rank! - b.rank!), weeks = m.rank_weeks, n = rows[0]?.ranked ?? 37, cols = weeks.length;
  // the name column fits the longest NSE name in full (task #192, T12: no shortened names), about 6.6 px a letter at 12 px
  const FX = Math.max(160, Math.ceil(Math.max(0, ...rows.map((r) => short(r.name).length)) * 6.6) + 12), FS = 22, FR = 15, FT = 22, W = FX + cols * FS + 70, H = FT + rows.length * FR + 4;
  // task #449 (02 Full table §2): the viewBox starts 12 px before the longest name, so there is no empty band on the left
  const X0 = Math.max(0, Math.floor(FX - 8 - Math.max(0, ...rows.map((r) => short(r.name).length)) * 6.6 - 12));
  const c26 = climbers26(m);
  return (
    <Hideable id="pack.rp-six" title="Six months of ranks">
      <section className="sp-sec" aria-labelledby="rp-six">
        <SecH id="rp-six" title={<>Six months of ranks<Tip label="About “Six months of ranks”" text={rw("Each industry's rank at every weekly close for six months. Dark green is near the top of the ranking, dark red near the bottom.")} /></>} sub={<p className="sp-sub">{rw("Each row is an industry, each square a week. Dark green is near the top of the ranking, dark red near the bottom. Sorted by this week's rank.")}</p>} />
        <p className="rp-heatkey"><span>Rank 1 (strongest)</span><i aria-hidden="true" /><span>Rank {n} (weakest)</span></p>
        <Scroll label="six months of ranks"><svg className="rp-heat" viewBox={`${X0} 0 ${W - X0} ${H}`} role="img" aria-label={`Ranks of every ranked ${wordsShow() === "sectors" ? "sector" : "group"} at ${cols} weekly closes`}>
          {weeks.map((d, j) => (cols - 1 - j) % 4 === 0 && <text key={d} x={FX + j * FS + 10} y={14} className="rp-hd" textAnchor="middle">{dm(d)}</text>)}
          <text x={FX + cols * FS + 40} y={14} className="rp-hd" textAnchor="middle">4 weeks</text>
          {rows.map((r, k) => { const y = FT + k * FR, by = new Map(r.rank_history.map((p) => [p.date, p.rank])); return (
            <g key={r.slug}>
              <text x={FX - 8} y={y + 10} className="rp-hn" textAnchor="end">{short(r.name)}</text>
              {weeks.map((d, j) => { const v = by.get(d) ?? null; return <rect key={d} x={FX + j * FS} y={y} width={20} height={13} rx={2} fill={HEAT(v, n)}><title>{`${short(r.name)}, ${dm(d)}: ${v == null ? "not ranked" : "rank " + v}`}</title></rect>; })}
              <rect x={FX + cols * FS + 4} y={y} width={20} height={13} rx={2} fill={inked(HEAT_RGB(r.rank!, n)).bg} /><text x={FX + cols * FS + 14} y={y + 10} className="rp-hr" style={{ fill: inked(HEAT_RGB(r.rank!, n)).fg }} textAnchor="middle">{r.rank}</text>
              <text x={FX + cols * FS + 40} y={y + 10} className={"rp-hm " + ((r.rank_change_4w ?? 0) > 0 ? "up" : (r.rank_change_4w ?? 0) < 0 ? "dn" : "")} textAnchor="middle">{r.rank_change_4w ? move(r.rank_change_4w) : "·"}</text>
            </g>); })}
        </svg></Scroll>
        <p className="sp-note">{rw("A row turning from red to green is an industry climbing the ranking; the right-hand arrow is the change over the last 4 weeks.")}</p>
        <Cards items={rwCards(sixMonthRankCards(m))} />
        <details className="sp-more"><summary>Biggest climbers and fallers over {cols} weeks ▾</summary>
          <ul className="sp-changed">{c26.up.map((x) => <li key={x.r.slug}><Link to={gl(x.r.slug)}>{short(x.r.name)}</Link>: from rank {x.from} to rank {x.r.rank} (▲{x.d})</li>)}
            {c26.down.map((x) => <li key={x.r.slug}><Link to={gl(x.r.slug)}>{short(x.r.name)}</Link>: from rank {x.from} to rank {x.r.rank} (▼{-x.d})</li>)}</ul></details>
      </section>
    </Hideable>
  );
}

// ------------------------------------------------------------------------------------------------ How the ranking changed over 12 weeks
/** Task #537 T (J6c): the same green-to-red scale as "Six months of ranks" on the same page (it was teal); every figure keeps 4.5:1 (task #449, 07 B4). */
export const RAMP12 = (rank: number | null, n: number) => (rank == null ? { bg: "transparent", fg: "inherit" } : inked(HEAT_RGB(rank, n)));
export function TwelveWeeks({ m, mine, wal = mine }: { m: RotationMap; mine: Set<string>; wal?: Set<string> }) {
  // task #449 (02 Full table §3): the wallet in place of the ★, and a filter row as in Who is ahead
  const [f, setF] = useState<"all" | "mine" | Box>("all");
  const every = m.rows.filter((r) => r.rank != null).sort((a, b) => a.rank! - b.rank!), weeks = m.rank_weeks.slice(-12), n = every[0]?.ranked ?? 37;
  const shown = every.filter((r) => f === "all" || (f === "mine" ? wal.has(r.slug) : r.corner === f));
  const change = (r: RotationRow) => { const v = r.rank_history.find((p) => p.date === weeks[0])?.rank; return v == null || r.rank == null ? null : v - r.rank; };
  // K8: rank now (1 first) and the 12-week change (the biggest climb first) sort; first press the best first, second the reverse, third the table's order
  const srt = useSort(shown, [{ key: "rank", label: rw("Industry · rank now"), get: (r) => r.rank, best: "asc" }, { key: "d", label: "12 weeks", get: change, best: "desc" }]);
  const rows = srt.rows;
  return (
    <Section id="rp-twelve" title="How the ranking changed over 12 weeks" help={rw("How the ranking changed. Each industry's rank at the last 12 weekly closes, in today's order. The last column is the places gained or lost over the 12 weeks.")}
      sub={rw("Each industry's rank at the last 12 weekly closes, in today's order. The last column is the places gained or lost.")}>
      <div className="sp-ckey rp-tkey"><span><b>How to read it:</b> rank 1 <i className="rp-tgrad spx-tgrad" aria-hidden="true" /> rank {n}</span><span>{rw("Each row is one industry; each column one week. A row turning")} <b>greener</b> towards the right is climbing; one turning <b>redder</b> is falling back.</span></div>
      <Cards items={rwCards(twelveWeekCards(m))} />
      <div className="sx-fl r49-fl" role="group" aria-label="Show"><span>Show</span>
        <button type="button" aria-pressed={f === "all"} onClick={() => setF("all")}>All</button>
        {wal.size > 0 && <button type="button" aria-pressed={f === "mine"} onClick={() => setF("mine")}><Wallet small />{rw("My industries")}<span className="r49-n"> {every.filter((r) => wal.has(r.slug)).length}</span></button>}
        {BOXES.map((b) => <button key={b} type="button" aria-pressed={f === b} onClick={() => setF(b)}><i className="r49-dot" style={{ background: BOX_COLOUR[b] }} aria-hidden="true" />{BOX[b].word}<span className="r49-n"> {every.filter((r) => r.corner === b).length}</span></button>)}</div>
      <Scroll label="ranks over 12 weeks"><table className="sp-tb rp-12 spx-h12 spx-sortable">
        <thead><tr>{srt.th("rank")}{weeks.map((d) => <th key={d} scope="col" className="c">{dm(d)}</th>)}{srt.th("d", { className: "r" })}</tr></thead>
        <tbody>{rows.map((r) => { const by = new Map(r.rank_history.map((p) => [p.date, p.rank])), first = by.get(weeks[0]) ?? null, d = first == null ? null : first - r.rank!, big = d != null && Math.abs(d) >= 12; return (
          <tr key={r.slug} className={(big ? "big" : "") + (mine.has(r.slug) ? " sx-mine" : "")}><th scope="row">{r.rank}. {short(r.name)}{wal.has(r.slug) && <Wallet />}</th>
            {weeks.map((w) => { const v = by.get(w) ?? null, c = RAMP12(v, n); return <td key={w} className="c"><span className="rp-cell" style={{ background: c.bg, color: c.fg }}>{v ?? ""}</span></td>; })}
            <td className={"r rp-12d" + (big ? " hl" : "") + (d == null ? "" : d > 0 ? " up" : d < 0 ? " dn" : "")}>{d == null ? "–" : d === 0 ? "same" : move(d)}</td></tr>); })}</tbody>
      </table></Scroll>
    </Section>
  );
}
export { rankAgo };
export type { Box };
