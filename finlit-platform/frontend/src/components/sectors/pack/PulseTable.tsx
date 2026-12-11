// Sector Pulse, Full table view, as the "FinLit final pages" pack draws it (13 Nov 2026, docs/design/finlit-final-pages/06-sector-pulse-full-table.jpg): three cards, then
// "Every industry, every number": filters, the 6-month chart key, one row per industry grouped by state, and each row opens to its stocks (Platinum), best 6 months
// first, with two insights. Every figure is the server's. Describes, never advises.
import { SecH } from "./SecHead";
import { Fragment, useEffect, useMemo, useRef, useState } from "react";
import { usePinnedHead } from "../../../lib/pinnedHead";
import { Link, useSearchParams } from "react-router";
import { Hideable } from "../../Hideable";
import { useQuery } from "@tanstack/react-query";
import { ApiError, apiGet, useSearchIndex } from "../../../lib/api";
import { capBucket } from "../../../lib/capBuckets";
import { CoLogo } from "../../CoLogo";
import { LockedBlock } from "../Parts";
import { useSectorBoard, type Board, type GroupRow, type IndustryPage, type RankedStock } from "../../../lib/sectors";
import type { SectorHistory, StateKey } from "../../../lib/sectorHistory";
import { MEANING, ORDER, allChip, groupsN, groupsSplit, bouncedShort, byState, dayMon, fridayCards, inTableFilter, isEarly, keyOf, risingOf, short, standoutCounts, statesAt, tableCards, type Card, type TableFilter } from "../../../lib/pulsePack";
import { Wallet, BoxChip, Cards, InsideLine, InsightCard, Scroll, Spark, StateIcon, Tip, Why, useAccount } from "./Common";
import { StockCtx } from "./Stock537";
import { Fb, IndList, LETTER, fewIn, OneSub, StockList, Strip, StripKey, SubPanel, XFloat, XTabs, maxAbs, nbh, stateWord, subReading, useBasicIndustry, useScrollTo, weeksIn, weeksOf, type Week, type XTab } from "./FullParts";
import { AlertBell } from "./SectorAlert";
import { StandoutTable } from "./StandoutTable";
import { gl, sq, tw, wordsShow } from "../../../lib/groupWords";
import { Icon } from "../../../lib/icons";
import { capFirst } from "../../../lib/dots";

const pct0 = (v: number | null | undefined) => (v == null ? "–" : `${Math.round(v)}%`);
const signed = (v: number | null | undefined) => (v == null ? "–" : `${v > 0 ? "+" : v < 0 ? "−" : ""}${Math.abs(v).toFixed(1)}%`);

const COLS_KEY = "finlit-sx-cols-full";
/** Task #333 (file 30, 2a): the two callouts above the Full table: a Warning first, then a Good sign, then the first other. */
export function fullCards(rows: GroupRow[], week: Record<StateKey, number> | null): Card[] {
  const all = tableCards(rows, week), rank = (c: Card) => (c.kind === "warning" ? 0 : c.kind === "good" ? 1 : 2);
  return [...all].sort((a, c) => rank(a) - rank(c)).slice(0, 2);
}
export function FullCards({ b, h }: { b: Board; h: SectorHistory | undefined }) { return <Cards items={fullCards(b.rows, statesAt(h, 1))} />; }

// ------------------------------------------------------------------------------------------------ task #448 (03 §3, §5): the full table's columns, captions and sorts
// task #537 T (dev pack 47 v4.4): State is a column after the name (I2), filled from each row's own state whether grouped or sorted (L1); the 6-month line is
// 27 weekly squares (H4); Stocks rising and Below 1-yr high carry a small bar (J7); the band rows across the table are gone, a darker hairline marks where each
// state starts (I2, J3).
type FtCol = "name" | "state" | "spark" | "short" | "medium" | "longer" | "below" | "held" | "bounced" | "flags" | "box" | "rank" | "alert";
type FtSort = { col: FtCol; dir: "first" | "rev" } | null;
type Cap = "trend" | "fall" | "vs";
const CAP: Record<Cap, { label: () => string; tip: () => string }> = {
  trend: { label: () => "Above their trend", tip: () => tw("Out of the industry's counted stocks, the share above their short (about 2 weeks), medium (about a month) and longer (about 3 months) average price.") },
  fall: { label: () => "Depth of fall", tip: () => tw("How deep the fall was. Below high: how far the industry's typical stock is below its 1-year high. Held up: at the industry's last low, the share of stocks that stayed above their earlier low. A low figure (in red) means almost every stock fell to a new low: a deep fall.") },
  vs: { label: () => tw("Vs other industries"), tip: () => tw("The Sector Rotation box and rank: how the industry has done against the average group over 6 months and over the last month.") },
};
const FT_COLS: { key: FtCol; r?: boolean; only?: "all"; cap?: Cap; tip?: () => string }[] = [
  { key: "name" }, { key: "state" }, { key: "spark", tip: () => "One square a week for six months, coloured by its state at that week's close; the outlined square is this week, and the number is how many weeks it has been in this state." },
  { key: "short", r: true, only: "all", cap: "trend" }, { key: "medium", r: true, cap: "trend" }, { key: "longer", r: true, only: "all", cap: "trend" },
  { key: "below", r: true, cap: "fall" }, { key: "held", r: true, only: "all", cap: "fall" },
  { key: "bounced", tip: () => "When most of its stocks last turned up together, in trading days, and whether that bounce came after a deep fall or a fall." },
  { key: "flags", r: true, only: "all", tip: () => tw("How many of its stocks are at a new 1-year high while the industry is still well below its own high.") },
  { key: "box", cap: "vs" }, { key: "rank", r: true, cap: "vs" }, { key: "alert" },
];
const FT_HEAD: Record<FtCol, (cols: "key" | "all") => string> = {
  name: () => tw("Industry"), state: () => "State", spark: () => "Last 6 months", short: () => "Short", medium: (c) => (c === "key" ? "Stocks rising" : "Medium"), longer: () => "Longer",
  below: (c) => (c === "key" ? "Below 1-yr high" : "Below high"), held: () => "Held up", bounced: () => "Bounced", flags: () => "Standouts", box: () => "Box", rank: () => "Rank", alert: () => "Alert",
};
const FT_ORDERS: Record<FtCol, [string, string]> = {
  name: ["A to Z", "Z to A"], state: ["", ""], spark: ["", ""], short: ["high to low", "low to high"], medium: ["high to low", "low to high"], longer: ["high to low", "low to high"],
  below: ["low to high", "high to low"], held: ["high to low", "low to high"], bounced: ["low to high", "high to low"], flags: ["high to low", "low to high"],
  box: ["Ahead and gaining first", "Behind and slowing first"], rank: ["low to high", "high to low"], alert: ["", ""],
};
const FT_FIRST: Record<FtCol, "ascending" | "descending"> = { name: "ascending", state: "ascending", spark: "ascending", short: "descending", medium: "descending", longer: "descending", below: "ascending", held: "descending", bounced: "ascending", flags: "descending", box: "ascending", rank: "ascending", alert: "ascending" };
/** The captions over the columns showing: a group with two or more columns showing gets its caption; the others merge into empty cells. */
export function captions(cols: "key" | "all"): { cap: Cap | null; span: number }[] {
  const shown = FT_COLS.filter((c) => cols === "all" || c.only !== "all");
  const out: { cap: Cap | null; span: number }[] = [];
  for (const c of shown) {
    const n = shown.filter((x) => x.cap && x.cap === c.cap).length, cap = c.cap && n >= 2 ? c.cap : null, last = out[out.length - 1];
    if (last && last.cap === cap) last.span += 1; else out.push({ cap, span: 1 });
  }
  return out;
}
const BOX_RANK = (r: GroupRow) => { const c = r.rotation?.corner; const i = c ? ["ahead_gaining", "ahead_slowing", "middle", "behind_gaining", "behind_slipping"].indexOf(c) : -1; return i < 0 ? null : i; };
const ftKey = (c: FtCol, r: GroupRow): string | number | null =>
  c === "name" ? short(r.name) : c === "short" ? r.breadth.above_9 : c === "medium" ? r.breadth.above_20 : c === "longer" ? r.breadth.above_50
  : c === "below" ? (r.index_vs_52w_high == null ? null : Math.abs(r.index_vs_52w_high)) : c === "held" ? r.held_up ?? null : c === "bounced" ? (r.last_thrust ? r.last_thrust.sessions_ago : null)
  : c === "flags" ? r.leader_flags : c === "box" ? BOX_RANK(r) : c === "rank" ? r.rotation?.rank ?? null : null;
/** The rows in the column's order (natural on "first", reversed on "rev"); missing values always last, ties keep the site's order. */
export function sortRows(rows: GroupRow[], s: NonNullable<FtSort>): GroupRow[] {
  const sign = (FT_FIRST[s.col] === "ascending" ? 1 : -1) * (s.dir === "first" ? 1 : -1);
  return rows.map((r, i) => ({ r, i, v: ftKey(s.col, r) })).sort((a, b) => {
    if (a.v == null || b.v == null) return a.v == null && b.v == null ? a.i - b.i : a.v == null ? 1 : -1;
    const d = typeof a.v === "string" ? a.v.localeCompare(b.v as string, "en-IN", { sensitivity: "base" }) : (a.v as number) - (b.v as number);
    return d * sign || a.i - b.i;
  }).map((x) => x.r);
}
/** The state chip of a row, its meaning on hover (I2): from the row's own state, so the column shows grouped or sorted (L1). */
export function StateCell({ k }: { k: StateKey }) {
  return <td className="spx-td-state"><span className="sp-chipw"><span className={"sp-chip sp-st-" + k} title={MEANING[k]}><StateIcon k={k} />{stateWord(k)}</span></span></td>;
}

export function PulseTable({ b, h, mine }: { b: Board; h: SectorHistory | undefined; mine: Set<string> }) {
  const [params, setParams] = useSearchParams();
  const asked = params.get("open");
  const [f, setF] = useState<TableFilter>("all"), [open, setOpenRaw] = useState<string | null>(() => (asked && b.rows.some((r) => r.slug === asked) ? asked : null));
  const [tab, setTab] = useState<XTab>("stocks");                                   // J2: the last tab is kept while rows open and close
  const setOpen = (slug: string | null) => { setOpenRaw(slug); if (params.get("open")) { const p = new URLSearchParams(params); p.delete("open"); setParams(p, { replace: true }); } };
  // task #333 (file 30, third pass 1): Columns: Key figures · All columns; opens on Key figures and is remembered in this browser
  const [cols, setColsRaw] = useState<"key" | "all">(() => { try { return localStorage.getItem(COLS_KEY) === "all" ? "all" : "key"; } catch { return "key"; } });
  const setCols = (c: "key" | "all") => { setColsRaw(c); try { localStorage.setItem(COLS_KEY, c); } catch { /* private window */ } };
  const groups = useMemo(() => byState(b.rows.filter((r) => inTableFilter(r, f, mine))), [b.rows, f, mine]);
  const n = (x: TableFilter) => b.rows.filter((r) => inTableFilter(r, x, mine)).length;
  // task #448 (03 §7): each pill's count is a plain, lighter number after its label (never "· N"); "My sectors" carries the wallet; the Sectors view's "All" has no 19
  const filters: [TableFilter, string, number | null][] = [["all", allChip(b.rows.length), null], ["bounce", "Bouncing back", n("bounce")], ["sold_off", "Below trend", n("sold_off")], ["losing", "Losing steam", n("losing")],
    ...(b.leader_flags != null ? [["standouts", "With standout stocks", n("standouts")] as [TableFilter, string, number]] : []), ...(mine.size ? [["yours", tw("My industries"), n("yours")] as [TableFilter, string, number]] : [])];
  // task #448 (03 §5): every column with data sorts: first press the column's natural order, second the reverse, third the site's order (the groups)
  const [sort, setSort] = useState<FtSort>(null), tbl = useRef<HTMLTableElement>(null);
  // L3: a link to a row on this table (an industry chosen in an opened sector) opens it, on every filter, in the groups
  useEffect(() => { if (asked && b.rows.some((r) => r.slug === asked)) { setOpenRaw(asked); setF("all"); setSort(null); } }, [asked, b.rows]);
  const flat = useMemo(() => groups.flatMap((g) => g.rows), [groups]);
  const sorted = useMemo(() => (sort ? sortRows(flat, sort) : flat), [flat, sort]);
  const press = (c: FtCol) => setSort((x) => (!x || x.col !== c ? { col: c, dir: "first" } : x.dir === "first" ? { col: c, dir: "rev" } : null));
  const ariaSort = (c: FtCol) => (sort?.col !== c ? "none" : (sort.dir === "first") === (FT_FIRST[c] === "ascending") ? "ascending" : "descending");
  usePinnedHead(tbl, [cols, open, sort, f, tab]);
  const maxBelow = maxAbs(b.rows.map((r) => r.index_vs_52w_high));
  const span = FT_COLS.length;
  // the first row of each later state gets a darker hairline (grouped only; sorted rows are in one run)
  const firsts = useMemo(() => new Set(sort ? [] : groups.slice(1).map((g) => g.rows[0]?.slug)), [groups, sort]);
  return (
    <>
      <section className="sp-sec" aria-labelledby="sp-every">
        <SecH id="sp-every" title={<>{tw("Every industry, every number")}<Tip text={tw("Every industry, every number. Every group with a reading on one table: its state and since when, how many of its counted stocks are above their short, medium and longer trend, how far it is below its 1-year high, its Sector Rotation box and the last bounce.")} label={tw("About “Every industry, every number”")} /></>} sub={<p className="sp-sub">{tw("Grouped by state. Select an industry for its stocks.")}</p>} />{/* task #333 (file 30): Download CSV removed; no plan offers downloads (Pranjal, 23 Nov 2026) */}
        <div className="sp-filters" role="group" aria-label="Show">{filters.map(([k, label, ct]) => <button key={k} type="button" className={"sp-fbtn" + (f === k ? " on" : "")} aria-pressed={f === k} onClick={() => setF(k)}>{k === "yours" && <Wallet small />}{label}{ct != null && <> <span className="ct">{ct}</span></>}</button>)}
          {/* T17: "Columns" at the end of the filter row, after a hairline */}
          <div className="sx-src sx-colset spx-colset-in" role="group" aria-label="Columns"><span>Columns</span>
            <button type="button" aria-pressed={cols === "key"} onClick={() => setCols("key")}>Key figures</button><button type="button" aria-pressed={cols === "all"} onClick={() => setCols("all")}>All columns</button></div></div>
        <StripKey />
        {sort && <p className="sx-so-line sx-so-full" role="status">Sorted by <b>{FT_HEAD[sort.col](cols)}</b>, {FT_ORDERS[sort.col][sort.dir === "first" ? 0 : 1]}. Groups are hidden while sorted; the State column stays. <button type="button" className="sx-tlink" onClick={() => setSort(null)}>Back to groups</button></p>}
        <Scroll label={tw("every industry, every number")}><table ref={tbl} className={"sp-tb sp-full sx-ft spx-statecol" + (cols === "key" ? " sx-key" : "") + (sort ? " spx-statecol-sorted" : "")}>
          <thead>
            {/* task #448 (03 §3): each caption spans the columns that are showing; a group left with one column has no caption (its i moves beside that column's name) */}
            <tr className="sp-full-g">{captions(cols).map((c, n) => c.cap ? <th key={n} colSpan={c.span} scope="colgroup" className={"sx-cap sp-g-" + c.cap}>{CAP[c.cap].label()}<Tip text={CAP[c.cap].tip()} label={`About “${CAP[c.cap].label()}”`} /></th> : <td key={n} colSpan={c.span} role="none" />)}</tr>
            <tr>{FT_COLS.map((c) => { const only = c.only, tipOf = cols === "key" && (c.key === "medium" || c.key === "below") ? (c.key === "medium" ? "trend" : "fall") : null;
              const label = FT_HEAD[c.key](cols), sorts = c.key !== "spark" && c.key !== "alert" && c.key !== "state";
              if (c.key === "state") return <th key="state" scope="col" className="spx-th-state">State<small>Sector Pulse, this week</small></th>;
              return <th key={c.key} scope="col" className={[c.r ? "r" : "", only === "all" ? "sx-cx" : "", c.key === "alert" ? "sx-alh" : "", c.key === "spark" ? "spx-th-strip" : "", sorts ? "sx-sorth" : ""].filter(Boolean).join(" ") || undefined} aria-sort={sorts ? ariaSort(c.key) : undefined}>
                <span className="sx-thw">{sorts ? <button type="button" aria-label={`Sort by ${label}`} onClick={() => press(c.key)}>{nbh(label)}<span className="sx-arr" aria-hidden="true">{sort?.col !== c.key ? "↕" : ariaSort(c.key) === "ascending" ? "▲" : "▼"}</span></button> : label}
                {tipOf ? <Tip text={CAP[tipOf].tip()} label={`About “${label}”`} /> : c.tip && <Tip text={c.tip()} label={`About “${label}”`} />}</span></th>; })}</tr>
          </thead>
          <tbody>
            {(sort ? sorted : flat).map((r) => { const isOpen = open === r.slug, k = keyOf(r); return (<Fragment key={r.slug}>
              <tr className={"sp-row" + (isOpen ? " on" : "") + (mine.has(r.slug) ? " sx-mine" : "") + (firsts.has(r.slug) ? " spx-gfirst" : "")} data-state={k}>
                <td className="sx-ftn"><button type="button" className="sp-exp" title={r.name} aria-expanded={isOpen} aria-controls={"sp-x-" + r.slug} onClick={() => setOpen(isOpen ? null : r.slug)}><span aria-hidden="true"><Icon name={isOpen ? "chevronDown" : "chevronRight"} inline /></span>
                  <span className="sx-ftn-t"><b>{short(r.name)}</b>{mine.has(r.slug) && <>{"⁠"}<Wallet /></>}<small>{r.stocks_counted} stocks</small></span></button></td>
                <StateCell k={k} />
                <td className="spx-td-strip"><Strip weeks={weeksOf(h, r.slug)} /></td>
                <td className="r sx-cx">{pct0(r.breadth.above_9)}</td>
                <td className="r spx-fbc">{pct0(r.breadth.above_20)}<Fb v={r.breadth.above_20} max={100} kind="rise" /></td>
                <td className="r sx-cx">{pct0(r.breadth.above_50)}</td>
                <td className="r spx-fbc">{r.index_vs_52w_high == null ? "–" : `${Math.abs(r.index_vs_52w_high).toFixed(1)}%`}<Fb v={r.index_vs_52w_high} max={maxBelow} kind="below" /></td>
                <td className={"r sx-cx" + (r.held_up != null && r.held_up < 20 ? " sp-red" : "")}>{r.held_up == null ? "–" : `${Math.round(r.held_up)}%`}</td>
                <td>{bouncedShort(r) ?? "–"}</td><td className="r sx-cx">{r.leader_flags == null ? <span className="sp-nil" title="Standout stocks are part of the Platinum plan">Platinum</span> : r.leader_flags || "–"}</td>
                <td><BoxChip corner={r.rotation?.corner} /></td><td className="r">{r.rotation?.rank ?? "–"}</td>
                <td className="sx-alc"><AlertBell slug={r.slug} name={short(r.name)} compact /></td>
              </tr>
              {isOpen && <OpenRow r={r} span={span} rising={h?.groups.find((g) => g.slug === r.slug)?.rising ?? []} tab={tab} onTab={setTab} onClose={() => setOpen(null)} scroll={asked === r.slug} />}
            </Fragment>); })}
            {!flat.length && <tr><td colSpan={span}>{tw("No industry matches this filter today.")}</td></tr>}
          </tbody>
        </table></Scroll>
        {cols === "all" && <p className="sp-note">Red in "Held up" means very few stocks held above their earlier low: a deep fall.</p>}{/* task #448 (02 Full table 1): only with the Held up column */}
      </section>
    </>
  );
}
/** The opened row (tr.sp-xrow): its panel, and the floating bar while the panel fills the screen (K4). */
function OpenRow({ r, span, rising, tab, onTab, onClose, scroll }: { r: GroupRow; span: number; rising: (number | null)[]; tab: XTab; onTab: (t: XTab) => void; onClose: () => void; scroll: boolean }) {
  const [row, setRow] = useState<HTMLTableRowElement | null>(null);
  const [tabs, setTabs] = useState<{ stocks: number; subs: number } | null>(null);
  useScrollTo(row?.previousElementSibling as HTMLElement | null ?? null, scroll);
  return (
    <tr className="sp-xrow" ref={setRow}><td colSpan={span} id={"sp-x-" + r.slug}>
      <Opened r={r} rising={rising} tab={tab} onTab={onTab} onTabs={setTabs} />
      <XFloat row={row} name={short(r.name)} tab={tabs ? tab : undefined} onTab={(t) => onTab(t as XTab)} onClose={onClose}
        tabs={tabs ? [{ key: "stocks", label: <>Stocks <small>{tabs.stocks}</small></> }, { key: "sub", label: <>Sub-industries <small>{tabs.subs}</small></> }] : undefined} />
    </td></tr>
  );
}

// ------------------------------------------------------------------------------------------------ the sections under the full table
type Small = { slug: string; name: string; counted: number; listed: number | null; locked?: string; note?: string | null; stocks: { symbol: string; name: string; ret_6m: number | null }[] | null };
function SmallRow({ g, inside }: { g: { name: string; slug: string; kind?: string; stocks_counted: number }; inside?: { industry: string; companies: number | null }[] }) {
  const [open, setOpen] = useState(false);
  const q = useQuery<Small, ApiError>({ queryKey: ["sector-small", g.slug, wordsShow()], queryFn: () => apiGet<Small>(`/api/sectors/small/${encodeURIComponent(g.slug)}` + sq()), staleTime: 300_000, retry: false });
  const listed = q.data?.listed;
  return (
    <li><details onToggle={(e) => setOpen((e.currentTarget as HTMLDetailsElement).open)}>
      <summary><span className="sp-chev" aria-hidden="true"><Icon name={open ? "chevronDown" : "chevronRight"} inline /></span><b>{g.name === "Diversified" ? "Diversified (conglomerates)" : short(g.name)}</b>
        {g.kind === "sector" && <InsideLine list={inside} />}
        <small>{g.stocks_counted} counted{q.data?.note && q.data.stocks?.length ? ` · ${capFirst(q.data.stocks.length)} largest shown` : listed != null ? ` · ${capFirst(listed)} listed` : ""}</small></summary>
      {open && g.name === "Diversified" && <p className="sp-nil sx-divnote">Diversified is NSE's name for conglomerates, companies that run several unrelated businesses. It has nothing to do with diversifying your portfolio.</p>}{/* task #448 (07): no button inside a <summary> */}
      {open && (q.isLoading ? <span className="sp-nil">Loading…</span> : q.data?.locked ? <span className="sp-nil">The stocks are part of the Platinum plan.</span>
        : !q.data?.stocks?.length ? <span className="sp-nil">No listed stock carries this group's name in the screener today.</span>
        : <span className="sp-smalls">{q.data.stocks.map((x) => <Link key={x.symbol} to={`/stocks/${x.symbol}`} className="sp-sym"><CoLogo symbol={x.symbol} size={16} inline />{x.symbol}{x.ret_6m != null && <small className={x.ret_6m >= 0 ? "sp-good" : "sp-red"}> {signed(x.ret_6m)}</small>}</Link>)}{q.data.note && <span className="sp-nil sp-smallnote">{q.data.note}</span>}</span>)}
    </details></li>);
}
export function TooSmallFull({ b, inFold }: { b: Board; inFold?: boolean }) {
  const few = b.too_few_stocks ?? [], acc = useAccount(b);
  if (!few.length) return null;
  return (
    <section className="sp-sec" aria-labelledby="sp-small-f">
      {!inFold && <h2 id="sp-small-f">Too small for a reading</h2>}
      {!inFold && <p className="sp-sub">{groupsSplit(few)} have too few actively traded stocks for a steady reading.</p>}
      <Why>{tw("With only a handful of stocks, one share moving can flip the whole industry's state. Open any of them to see its stocks; we just do not give the industry a state.")}</Why>
      <ul className="sp-smallrows">{few.map((g) => <SmallRow key={g.slug} g={g} inside={acc?.inside[g.slug]} />)}</ul>
      {acc && <p className="sp-note" data-testid="all-59">{acc.line}</p>}
    </section>
  );
}
export function StandoutsFull({ b, mine }: { b: Board; mine?: Set<string> }) {
  const f = b.leader_flags;
  if (f == null) return <section className="sp-sec" aria-labelledby="sp-stand-f"><SecH bare id="sp-stand-f" title="Standout stocks" /><LockedBlock plan="silver" name="Platinum" title="The standout stocks are part of the Platinum plan">{tw("Platinum lists every stock at a new 1-year high inside a weak industry.")}</LockedBlock></section>;
  const c = standoutCounts(f);
  return (
    <section className="sp-sec" aria-labelledby="sp-stand-f">
      <SecH bare id="sp-stand-f" title={<>Standout stocks: {f.length}<Tip label="About “Standout stocks”" text={tw("Standout stocks. Stocks at a new 1-year high while their industry is still well below its own high. They are holding up better than their neighbours.")} /></>} sub={<p className="sp-sub">{tw("Stocks at a 1-year high while their industry is still well below its own high.")}</p>} />
      <div className="sp-two sp-two-tight">
        <div className="sp-sumc sp-good-bg"><b>Strong <span className="ct">{c.strong}</span></b><Tip label="About “Strong”" text={tw("Strong standout. The stock is at a 1-year high while its industry is still far below its own high. It stands out the most.")} /><p>{tw("Industry far below its high, so the stock stands out the most.")}</p></div>
        <div className="sp-sumc sp-watch-bg"><b>Early <span className="ct">{c.early}</span></b><Tip label="About “Early”" text={tw("Early standout. The stock is at a 1-year high while its industry is somewhat below its own high.")} /><p>{tw("Industry somewhat below its high.")}</p></div>
      </div>
      <Why>{tw("These are the stocks holding up most strongly inside weak industries: a research list, not a recommendation.")}</Why>
      {f.length ? <StandoutTable b={b} mine={mine} first={24} /> : <p className="sp-empty">{tw("No stock is at a new 1-year high inside a weak industry today.")}</p>}{/* task #448 (02 Full table 3): the same table and filters as step 6 */}
    </section>
  );
}
/** Task #448 (02 Full table 2): the width of a name at a given size, measured in the page's own font (an estimate where there is no canvas). */
let ctx2d: CanvasRenderingContext2D | null | undefined;
export function textWidth(text: string, size: number): number {
  if (ctx2d === undefined) { try { ctx2d = typeof document !== "undefined" && !/jsdom/i.test(navigator.userAgent) ? document.createElement("canvas").getContext("2d") : null; } catch { ctx2d = null; } }
  if (!ctx2d) return text.length * size * 0.54;
  const fam = getComputedStyle(document.documentElement).getPropertyValue("--sans").trim() || "sans-serif";
  ctx2d.font = `${size}px ${fam}`;
  return ctx2d.measureText(text).width;
}
const MON3 = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
/** Task #537 T (H5): each group's state at every Friday close for six months, grouped by this week's state (the groups of Every number), the longest stay
 *  first within a group; names on the left, a line at each month's first week, this week outlined and dated, and the weeks in this state at the end. */
export function sixGroups(h: SectorHistory): { key: StateKey; rows: { name: string; slug: string; weeks: Week[]; n: number }[] }[] {
  const rows = h.groups.map((g) => { const weeks = weeksOf(h, g.slug); return { name: g.name, slug: g.slug, weeks, n: weeksIn(weeks), now: weeks[weeks.length - 1]?.k ?? null }; }).filter((r) => r.now);
  return ORDER.map((key) => ({ key, rows: rows.filter((r) => r.now === key).sort((a, b) => b.n - a.n || short(a.name).localeCompare(short(b.name))) })).filter((g) => g.rows.length);
}
export function SixMonths({ h }: { h: SectorHistory }) {
  const groups = sixGroups(h), ends = h.week_ends ?? [], dates = ends.map((i) => h.dates[i]), cols = dates.length;
  const cards = fridayCards(h);
  const unit = (n: number) => tw(n === 1 ? "industry" : "industries");
  return (
    <Hideable id="pack.sp-six" title={tw("Six months of every industry")}>
    <section className="sp-sec" aria-labelledby="sp-six">
      <SecH id="sp-six" title={<>{tw("Six months of every industry")}<Tip label={`About “${tw("Six months of every industry")}”`} text={tw("Each industry's state at every Friday close for six months: one row per industry, one square per Friday, grouped by this week's state. The outlined column is the latest close; the last column is how many weeks it has been in this state.")} /></>} sub={<p className="sp-sub">{tw("One row per industry, one square per Friday.")}</p>} />
      <Cards items={cards} />
      <Scroll label={tw("six months of every industry")}><div className="spx-six-host"><div className="spx-six" style={{ ["--weeks" as string]: cols }} role="table" aria-label={tw(`Each of ${groupsN(groups.reduce((t, g) => t + g.rows.length, 0))} industries' state at ${cols} Friday closes${cols ? `, from ${dayMon(dates[0])} to ${dayMon(dates[cols - 1])}` : ""}`)}>
        <div className="spx-six-r spx-six-mh" role="row"><span className="spx-six-n" role="columnheader">{tw("Industry")}</span>
          {dates.map((d, j) => { const start = j === 0 || d.slice(5, 7) !== dates[j - 1].slice(5, 7), now = j === cols - 1;
            return <span key={d} className={"spx-six-m" + (start ? " is-start" : "") + (now ? " is-now" : "")} aria-hidden="true">{now ? <b>{dayMon(d)}</b> : start ? MON3[+d.slice(5, 7) - 1] : ""}</span>; })}
          <span className="spx-six-w" role="columnheader">Weeks in<br />this state</span></div>
        {groups.map((g) => <Fragment key={g.key}>
          <div className="spx-six-gh" role="row"><span role="cell" className="sp-chipw"><span className={"sp-chip sp-st-" + g.key} title={MEANING[g.key]}><StateIcon k={g.key} />{stateWord(g.key)}</span></span><b role="cell">{g.rows.length} {unit(g.rows.length)}</b></div>
          {g.rows.map((r) => (
            <div key={r.slug} className="spx-six-r" role="row">
              <Link className="spx-six-n" to={gl(r.slug)} title={short(r.name)} role="rowheader">{short(r.name)}</Link>
              {r.weeks.map((w, j) => <i key={w.date + j} role="cell" className={(w.k ? "spx-s-" + LETTER[w.k] : "") + (j === cols - 1 ? " is-now" : "")} title={`${short(r.name)}, ${dayMon(w.date)}: ${w.k ? stateWord(w.k) : "no reading"}`} aria-label={`${dayMon(w.date)}: ${w.k ? stateWord(w.k) : "no reading"}`} />)}
              <span className="spx-six-w" role="cell">{r.n}</span>
            </div>))}
        </Fragment>)}
      </div>
      <ul className="spx-six-key">{(["crash", "bouncing", "rising", "losing", "sold_off", "no_signal"] as StateKey[]).map((k) => <li key={k}><i className={"spx-sw spx-s-" + LETTER[k]} aria-hidden="true" />{stateWord(k)}</li>)}</ul></div></Scroll>
      {h.changed_this_week?.length > 0 && <details className="sp-more"><summary>What changed this week ({groupsN(h.changed_this_week.length)}) ▾</summary>
        <ul className="sp-changed">{h.changed_this_week.map((c) => <li key={c.slug}><Link to={gl(c.slug)}>{short(c.name)}</Link>: {c.last} → <b>{c.now}</b></li>)}</ul></details>}
    </section>
    </Hideable>
  );
}

/** One industry opened (G4, J2, K3, L3): two insights and its 6-month line as three cards; on the Sectors view the sector's industries; then Stocks | Sub-industries:
 *  its stocks, best 6 months first (the top 10 and the bottom 5, the middle on its own page), and its NSE sub-industries. */
function Opened({ r, rising, tab, onTab, onTabs }: { r: GroupRow; rising: (number | null)[]; tab: XTab; onTab: (t: XTab) => void; onTabs: (t: { stocks: number; subs: number } | null) => void }) {
  const q = useQuery<IndustryPage, ApiError>({ queryKey: ["sector", r.slug, wordsShow()], queryFn: () => apiGet<IndustryPage>(`/api/sectors/${encodeURIComponent(r.slug)}` + sq()), staleTime: 300_000, retry: false });
  const idx = useSearchIndex(true);
  const sectors = wordsShow() === "sectors";
  const ind = useSectorBoard("industries", sectors);                        // L3: an opened sector lists its industries (2 or more)
  const capOf = useMemo(() => { const rows = (idx.data?.rows ?? []) as unknown[][], mc = (idx.data as { mc?: (number | null)[] } | undefined)?.mc, at = new Map(rows.map((x, i) => [x[0] as string, i]));
    return (sym: string) => { const i = at.get(sym); return i != null && mc ? capBucket(mc[i] ?? null)?.label.replace(" cap", "") ?? null : null; }; }, [idx.data]);
  const k = keyOf(r), up9 = risingOf(r, "above_9"), up20 = risingOf(r), up50 = risingOf(r, "above_50"), nm = short(r.name), lc = nm.toLowerCase();
  const t = r.last_thrust, when = t ? (t.sessions_ago === 0 ? "today" : `${t.sessions_ago} trading ${t.sessions_ago === 1 ? "day" : "days"} ago`) : "";
  const first: Card = k === "crash" || k === "bouncing"
    ? { kind: "good", title: `${nm} bounced${k === "crash" ? " after a deep fall" : ""}, ${when}`, text: `${up9} of the ${r.stocks_counted} counted ${lc} stocks are above their short trend and ${up20} above their medium trend. Only ${up50} are above the longer trend so far.` }
    : k === "sold_off" ? { kind: isEarly(r) ? "insight" : "watch", title: isEarly(r) ? `${nm} is below trend, but most of its stocks are rising again` : `${nm} is below trend`, text: `${up9} of the ${r.stocks_counted} counted ${lc} stocks are above their short trend, ${up20} above their medium trend and ${up50} above the longer trend.` }
    : { kind: k === "losing" ? "warning" : "good", title: `${nm} is ${stateWord(k).toLowerCase()}`, text: `${up9} of the ${r.stocks_counted} counted ${lc} stocks are above their short trend, ${up20} above their medium trend and ${up50} above the longer trend.` };
  const stocks = useMemo<RankedStock[]>(() => (q.data?.stocks as RankedStock[] | null) ?? [], [q.data]);
  const top = stocks.slice(0, 3), flagged = stocks.filter((s) => s.leader_flag).length;
  const second: Card | null = top.length === 3 && top.every((s) => s.return_6m_pct != null)
    ? { kind: "insight", title: "The leaders of the last 6 months", text: `${top.map((s) => s.symbol).join(", ").replace(/, ([^,]*)$/, " and $1")} are up ${Math.min(...top.map((s) => s.return_6m_pct!)).toFixed(0)}% to ${Math.max(...top.map((s) => s.return_6m_pct!)).toFixed(0)}% in 6 months.${flagged ? ` ${flagged} ${lc} ${flagged === 1 ? "stock is a standout" : "stocks are standouts"}.` : ""}` } : null;
  const basic = useBasicIndustry(q.data?.stocks);
  const sr = useMemo(() => (basic && stocks.length ? subReading(stocks, basic) : null), [basic, stocks]);
  const subTab = !!sr && !sr.one && sr.all > 0;                             // one sub-industry that is the whole group: no tab, one line (K3)
  const cur: XTab = subTab ? tab : "stocks";
  useEffect(() => { onTabs(subTab && sr ? { stocks: stocks.length, subs: sr.all } : null); }, [subTab, sr?.all, stocks.length]);   // eslint-disable-line react-hooks/exhaustive-deps
  const lastRising = [...rising].reverse().find((v) => v != null);
  const inds = sectors ? (ind.data?.rows ?? []).filter((x) => x.sector === r.name || x.sector === r.sector).filter((x) => x.slug !== r.slug) : [];
  const id = "sp-xt-" + r.slug;
  const scope = useMemo(() => ({ sector: nm, sub: basic }), [nm, basic]);   // task #537 K1: each ticker's card names its sector and sub-industry
  return (
    <StockCtx.Provider value={scope}>
    <div className="sp-open">
      <div className="sp-cards" style={{ ["--cols" as string]: second ? 3 : 2 }}><InsightCard c={first} />{second && <InsightCard c={second} />}
        {/* G4.5: the 6-month line of stocks rising is the third card */}
        <div className="sp-card spx-xchart"><span className="sp-card-ic" aria-hidden="true"><svg viewBox="0 0 20 20" width="16" height="16" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round"><path d="M3 15l4-5 3 3 6-8" /></svg></span>
          <div><p className="sp-kind">Stocks rising, 6 months</p><h3 className="sp-ct">{lastRising != null ? `${Math.round(lastRising)} of every 100 above their medium trend now` : "No history yet"}</h3>
            <figure className="spx-xspark"><Spark values={rising} label={`${nm}: stocks rising over 6 months`} w={260} h={44} /></figure>
            <p className="spx-xspark-x" aria-hidden="true"><span>6 months ago</span><span>Dashed line: half</span><span>Now</span></p></div></div></div>
      <IndList sector={nm} to={(slug) => `/sectors?show=industries&view=full&open=${encodeURIComponent(slug)}`} few={sectors ? fewIn(ind.data, r.industries) : undefined}
        items={inds.map((x) => ({ slug: x.slug, name: short(x.name), stocks: x.stocks_counted, chip: <span className={"sp-chip sp-st-" + keyOf(x)} title={MEANING[keyOf(x)]}><StateIcon k={keyOf(x)} />{stateWord(keyOf(x))}</span> }))} />
      {q.isLoading ? <div className="sx-skel" style={{ height: 80 }} role="status" aria-label={`Loading the stocks of ${nm}`} />
        : q.data?.stocks == null ? <LockedBlock plan="silver" name="Platinum" title={tw("The stocks of each industry are part of the Platinum plan")}>{tw("The states and the stocks rising are open to everyone. Platinum lists every counted stock, strongest 6 months first, with where it falls inside its industry.")}</LockedBlock>
        : <>
          {subTab && sr && <XTabs id={id} tab={cur} onTab={onTab} stocks={stocks.length} subs={sr.all} label={tw("Inside this industry")} />}
          <div id={`${id}-p-stocks`} role={subTab ? "tabpanel" : undefined} aria-labelledby={subTab ? `${id}-t-stocks` : undefined} hidden={cur !== "stocks"} className="spx-xpanel">
            <div className="spx-xhead"><h4>Its {stocks.length} counted stocks, by 6-month return{stocks.length > 15 && <> <span>the top 10 and the bottom 5</span></>}</h4><Link to={gl(r.slug)} className="sp-link">Open the {nm} page →</Link></div>
            {sr?.one && <OneSub sr={sr} total={stocks.length} />}
            <StockList stocks={stocks} size={capOf} lockedPeer={!!q.data?.locked?.peer_label} />
          </div>
          {subTab && sr && <div id={`${id}-p-sub`} role="tabpanel" aria-labelledby={`${id}-t-sub`} hidden={cur !== "sub"} className="spx-sub spx-tabbed spx-sub10">
            {cur === "sub" && <SubPanel id={"spx-sb-" + r.slug} name={nm} sr={sr} size={capOf} />}</div>}
        </>}
    </div>
    </StockCtx.Provider>
  );
}
export { ORDER };
