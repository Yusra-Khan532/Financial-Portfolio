// The page frame of the Advanced stock screener (FinLit Prism): header, filter sidebar (quick views, size, sector, then the page's own filters), summary tiles, active-filter
// chips, sector mix, the results table with selection, compare, watchlist and CSV, and the pager. The page supplies the model-specific parts.
import { titleOf, subOf, codeNote } from "../../lib/companyLabel";
import { useEffect, useRef, useState, type ReactNode } from "react";
import { Link } from "react-router";
import { HScroll } from "../HScroll";
import { TableZoom } from "../TableZoom";
import { SplitDivider, useSideWidth } from "../SplitDivider";
import { Plain } from "../Plain";
import { ChartHelp } from "../ChartHelp";
import { Icon } from "../../lib/icons";
import { OwnModelMark } from "../OwnModelMark";
import { cr, nf } from "../../lib/format";
import { watch } from "../../lib/watchlist";
import { SizeNote } from "../SizeNote";
import { CAPS, PAGE_SIZES, pageList, type SortKey } from "../../lib/scoreScreen";
import type { Plan } from "../../lib/ui";
import { CheckRow, FgxFocus, FilterGroup, SearchBox } from "./FilterGroup";
import { SectorTree } from "./SectorTree";
import { SortMenu, Toolbar } from "./PageParts";
import "../../styles/fgx.css";
import "../../styles/hf.css";   // the header-row layout (the bar and the chips under it); the filters themselves are the page's own (topFilters)
import type { PageHeaderProps } from "../PageHeader";
import { Dash } from "./cells";
import { ScreenerHead } from "./ScreenerHead";
import type { Screener } from "./useScreener";
import { CoLogo } from "../CoLogo";
import { ChartPanel, type PanelRow } from "./ChartPanel";
import { HeadStrip } from "./HeadStrip";

export type Tile = [label: string, value: string, why?: string];

/** The coloured group row above the column names. Only the one-column "Company" band is sticky (a band over six columns used to stay pinned at the left
 *  and cover every other group's label). The checkbox and # columns, and the Action column, have no band. */
export type SubGroup = { k: string; n: number; label: string; sub?: string };
/** `own`: the band names one of FinLit's own models, so the "FinLit's own model" mark follows its name (task #542 item 56). */
export function GroupRow({ groups }: { groups: { g: string; n: number; label: string; sub?: string; own?: boolean; parts?: SubGroup[] }[] }) {
  // task #504 (file 45, A4/S7): the rank shares the first column with the tick box, so the band row starts with one empty cell (was two)
  const subs = groups.some((x) => x.parts?.length);
  return (<>
    <tr className="gh tg-row">
      <th aria-hidden="true" className="tg-none fz1" />
      <th scope="colgroup" data-g="company" className="stick fp-l fz3 fz-last">Company</th>
      {/* LTP and Market cap: two columns (a span of 3 pushed every band one column right, 14 Nov N-25 / N-37) */}<th scope="colgroup" colSpan={2} data-g="price"><span className="gh-lab">Price &amp; size</span></th>
      {groups.map((x) => <th key={x.g} scope="colgroup" colSpan={x.n} data-g={x.g}><span className="gh-lab">{x.label}{x.own && <OwnModelMark />}{x.sub && <span className="gh-sub">{x.sub}</span>}</span></th>)}
      <th aria-hidden="true" className="tg-none" />
    </tr>
    {/* task #504 (file 45, S17): a second row naming the parts of a group (FinLit Prism: Score, 4 fundamental pillars, 2 technical pillars); blank elsewhere */}
    {subs && <tr className="gh tg-sub">
      <th aria-hidden="true" className="fz1 tg-blank" /><th aria-hidden="true" className="stick fz3 fz-last tg-blank" /><th aria-hidden="true" colSpan={2} className="tg-blank" />
      {groups.flatMap((x) => x.parts?.length ? x.parts.map((p) => <th key={x.g + p.k} scope="colgroup" colSpan={p.n} data-k={p.k}><span className="gh-lab">{p.label}{p.sub && <span className="gh-sub">{p.sub}</span>}</span></th>)
        : [<th key={x.g} aria-hidden="true" colSpan={x.n} className="tg-blank" />])}
      <th aria-hidden="true" className="tg-blank" />
    </tr>}
  </>);
}

export function SortTh({ s, k, label, short, cls = "", help, title, of }: { s: Screener; k: SortKey; label: string; /** task #504 (S7): the heading on one line ("Growth"); `label` stays the sort button's name */ short?: string; cls?: string; help?: string; title?: string; of?: string }) {
  const { sort } = s;
  return (
    <th scope="col" className={cls} data-of={of} title={title} aria-sort={sort.key === k ? (sort.dir === 1 ? "ascending" : "descending") : "none"}>
      <button type="button" onClick={() => s.sortBy(k)} aria-label={`Sort by ${label}`}>{short ?? label} <span aria-hidden="true">{sort.key === k ? (sort.dir > 0 ? "▲" : "▼") : "▾"}</span></button>{help && <ChartHelp id={help} />}
    </th>);
}

type Props = {
  s: Screener; splitKey: string; eyebrow: string; title: string; intro: ReactNode; sideLabel: string;
  /** The Prism quick views at the top of the sidebar (Advanced page); null when the page has none. */ presets: ReactNode;
  /** The screens, above the table. */ screens?: ReactNode;
  /** The page's own filters, after Market cap and Sector. */ filters: ReactNode;
  tiles: Tile[]; lead?: ReactNode; beforeTable?: ReactNode; errorTitle: string;
  groupHead: ReactNode; columnHeads: ReactNode; cells: (r: Screener["pg"]["view"][number]) => ReactNode; colSpan: number;
  plain: string; how: ReactNode;
  /** The plan badge in the title card. */ tier: Plan;
  /** Columns offered in the "Sort by" list (beside Stock name and Market cap). */ sortChoices: { key: SortKey; label: string }[];
  /** The header's key figures, quick links and illustration (real data only). */ head?: Pick<PageHeaderProps, "stats" | "links" | "art" | "meta">;
  /** The head bar (task #243, pack H): the data date in words and the name of the "How … works" dialog; the screener boxes replace the link to the other screener. */
  dateLine?: string | null; howTitle?: string;
  /** The Columns menu in the toolbar (the 52-week and return columns). */ columnsMenu?: ReactNode;
  /** A tag after the company name (Leader / In line / Laggard on the Advanced page). */ leadTag?: (r: Screener["pg"]["view"][number]) => ReactNode;
  /** Task #257 (SPEC §1): no left panel; every filter opens from the header row, active filters sit under it as chips, and the table takes the full width. */
  headerFilters?: boolean;
  /** Task #258 (Advanced SPEC §1): the header row's own filters (the Advanced page's Market cap · Macro sector · Sector · Industry · Prism score · Technical view · 52-week high);
   *  given, the page uses the header-row layout (#257) with these filters. */ topFilters?: ReactNode;
  /** Task #258 (SPEC §4) / #504 (file 45, S6): the industry for the company cell's second line ("Name · Industry"), with NSE's macro sector › sector ›
   *  industry for the hover text and screen readers. */ coLine?: (r: Screener["pg"]["view"][number]) => { industry: string; path?: string | null };
};
/** Task #504 (file 45, S3): the action icons (24 x 24, stroke 1.8); the bookmark fills when saved (CSS). */
const ActIcon = ({ d }: { d: string[] }) => <svg viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">{d.map((x) => <path key={x} d={x} />)}</svg>;
const narrow = () => typeof window !== "undefined" && !!window.matchMedia && window.matchMedia("(max-width: 1000px)").matches;
export function ScreenerFrame({ s, splitKey, title, intro, sideLabel, presets, screens, filters, lead, beforeTable, errorTitle, groupHead, columnHeads, cells, colSpan, plain, how, tier, sortChoices, dateLine, howTitle = "How scores work", columnsMenu, leadTag, headerFilters: hfProp = false, topFilters, coLine }: Props) {
  const headerFilters = hfProp || !!topFilters;   // the header-row layout (#257, #258)
  const [sideW, setSide] = useSideWidth(splitKey);
  const { draft, setDraft, facets, drawer, setDrawer, sort, size, pg, rows, sel, bad, dirty, isLoading, isError, chips, filterCount, maxCompare } = s;
  const [chart, setChart] = useState<PanelRow | null>(null);
  // where the frozen columns end, so each group heading can stay in view just after them while the table scrolls sideways
  const tableRef = useRef<HTMLTableElement>(null);
  useEffect(() => {
    const t = tableRef.current; if (!t) return;
    const set = () => { const h = t.querySelector<HTMLElement>("thead .fz3"); if (h) t.style.setProperty("--fz-end", `${h.offsetLeft + h.offsetWidth}px`); };
    set();
    if (typeof ResizeObserver === "undefined") return;
    const ro = new ResizeObserver(set); ro.observe(t); return () => ro.disconnect();
  }, [isLoading, isError]);
  // the toolbar sticks just under the site bar, whatever that bar's height (it changes with the screen width)
  const wrapRef = useRef<HTMLDivElement>(null);
  useEffect(() => {
    const bar = document.querySelector<HTMLElement>(".top"), w = wrapRef.current;
    if (!w) return;
    const set = () => w.style.setProperty("--sx-top", `${bar ? Math.round(bar.getBoundingClientRect().height) : 0}px`);
    set();
    if (!bar || typeof ResizeObserver === "undefined") return;
    const ro = new ResizeObserver(set); ro.observe(bar); return () => ro.disconnect();
  }, []);
  const [collapsed, setCollapsed] = useState(false), [want, setWant] = useState<{ id: string | null; n: number }>({ id: null, n: 0 });
  const showPanel = (id: string | null) => { if (narrow()) setDrawer(true); else setCollapsed(false); if (id) setWant((w) => ({ id, n: w.n + 1 })); };
  useEffect(() => {   // Escape closes the filter drawer on narrow screens
    if (!drawer) return;
    const k = (e: KeyboardEvent) => { if (e.key === "Escape") setDrawer(false); };
    window.addEventListener("keydown", k); return () => window.removeEventListener("keydown", k);
  }, [drawer, setDrawer]);
  const qTrim = s.q.trim();
  /** Task #504 (file 45, S6): line 2 of the company cell, "Name · Industry" on one line (cut with "…"), the whole of it and NSE's path on hover and for
   *  screen readers. The size bucket is in the Market cap column. A company with no short symbol has its name on line 1 already. */
  const coSub = (r: Screener["pg"]["view"][number]) => {
    const c = coLine ? coLine(r) : { industry: r.lv?.industry ?? r.sector ?? "Sector not listed", path: r.lv ? `${r.lv.macro} › ${r.lv.sector} › ${r.lv.industry}` : null };
    const text = [subOf(r), c.industry].filter(Boolean).join(" · ");
    return <small className="sxp-sub" title={text + (c.path ? ` (${c.path})` : "")}>{text}{c.path && <span className="sr"> ({c.path})</span>}</small>;
  };
  const sortVal = `${sort.key}:${sort.dir}`;
  const choices: { key: SortKey; label: string; asc: string; desc: string }[] = [
    { key: "name", label: "Stock name", asc: "A to Z", desc: "Z to A" }, { key: "market_cap", label: "Market cap", asc: "low to high", desc: "high to low" },
    { key: "sector", label: "Sector", asc: "A to Z", desc: "Z to A" },
    ...sortChoices.map((c) => ({ ...c, asc: "low to high", desc: "high to low" })),
  ];
  const sortOpts = choices.flatMap((c) => (c.key === "name" || c.key === "sector" ? [[c.key, 1, `${c.label}, ${c.asc}`], [c.key, -1, `${c.label}, ${c.desc}`]] : [[c.key, -1, `${c.label}, ${c.desc}`], [c.key, 1, `${c.label}, ${c.asc}`]]) as [SortKey, 1 | -1, string][]);
  return (
    <>
      <div className="wrap scr-wrap sx-root" style={{ paddingTop: 22 }} ref={wrapRef}>
        {/* task #243 (pack H): the site's page header with the four screener boxes, in place of the tab strip and the head card */}
        <ScreenerHead title={title} tier={tier} desc={intro} date={dateLine} how={{ label: howTitle, open: () => s.setHow(true) }} />
        {screens}
        {beforeTable}
        {/* 14 Nov file N-24 / N-33: no "not scored yet" ring and no sector box above the list (they were drawn for admin accounts); "Not scored yet" stays on each row */}
        {headerFilters ? (<>
          <div className="sx-stick hf-bar"><div className="fgx-tool hf-tool" role="search"><SearchBox value={s.q} onChange={s.setQ} placeholder="Company name or symbol" label="Search company name or symbol" />{topFilters}</div></div>
          {(chips.length > 0 || !!qTrim) && <div className="hf-chips" aria-label="Active filters">
            {<>
              {qTrim && <button type="button" className="fchip" onClick={() => s.setQ("")} aria-label={`Remove search ${qTrim}`}>Search: {qTrim}<span aria-hidden="true">×</span></button>}
              {chips.map((c) => <button type="button" key={c.id} className="fchip" onClick={() => s.drop(c.id)} aria-label={`Remove filter ${c.label}`}>{c.label}<span aria-hidden="true">×</span></button>)}
              <button type="button" className="hf-clear" onClick={() => { s.setQ(""); s.clear(); }}>Clear all</button></>}
          </div>}
          {!topFilters && <SizeNote link={s.sizeMoved} />}   {/* task #262: with the header row, an old link's Small-now-Micro note sits under the filters */}
        </>) : (
        <div className="sx-stick"><Toolbar q={s.q} setQ={s.setQ} searchLabel="Search company name, sector or keyword" buttons={[
          { id: "cap", label: "Market cap", active: draft.caps.length, onClick: () => showPanel("cap") },
          { id: "sector", label: "Macro sector & industry", active: draft.sectors.length + draft.industries.length, onClick: () => showPanel("sector") },
          { id: "score", label: "Score filters", active: Math.max(0, filterCount - draft.caps.length - draft.sectors.length - draft.industries.length), onClick: () => showPanel("score") }]}
          sort={<>{columnsMenu}<SortMenu value={sortVal} options={sortOpts.map(([k, d, l]) => ({ v: `${k}:${d}`, label: l }))}
            onPick={(v) => { const [k, d] = v.split(":"); s.go({ sort: { key: k as SortKey, dir: Number(d) as 1 | -1 }, page: 0 }); }} /></>} /></div>
        )}
        <div className={"scr sx" + (headerFilters ? " hf-full" : "") + (drawer ? " sx-open" : "") + (collapsed ? " fgx-collapsed" : "")} style={{ "--side-w": `${sideW}px` } as React.CSSProperties}>
          {drawer && <div className="sx-back" onClick={() => setDrawer(false)} aria-hidden="true" />}
          {!headerFilters && <>
          <aside className="scr-side card sx-side" aria-label={sideLabel} hidden={sideW === 0 || (collapsed && !drawer)}>
            <button type="button" className="sx-close btn" onClick={() => setDrawer(false)}>Close filters</button>
            <form onSubmit={(e) => { e.preventDefault(); s.apply(s.draft, true); }} onBlurCapture={(e) => { if ((e.target as HTMLElement).matches?.('input[type="number"]') && dirty && !bad) s.apply(); }} noValidate>
              <FgxFocus.Provider value={want}>
              <div className="fgx-top"><span>Filters{filterCount > 0 ? ` · ${filterCount} active` : ""}</span><span className="fgx-tl"><button type="button" className="fgx-link" onClick={() => s.setHow(true)}><Icon name="info" /> {howTitle}</button></span></div>
              {presets && <FilterGroup id="quick" title="Quick views" defaultOpen hint={<>Ready-made score combinations. <ChartHelp id="score-filter" /></>}>{presets}</FilterGroup>}
              <FilterGroup id="cap" title="Market cap" defaultOpen active={draft.caps.length}>
                <div role="group" aria-label="Market cap size">{CAPS.map((c) => <CheckRow key={c} label={`${c} cap`} count={facets.caps[c]} checked={draft.caps.includes(c)} onChange={() => setDraft((d) => ({ ...d, caps: s.toggle(d.caps, c) }))} />)}</div>
                <SizeNote link={s.sizeMoved} />
              </FilterGroup>
              <FilterGroup id="sector" title="Macro sector and industry" defaultOpen active={draft.sectors.length + draft.industries.length}>
                <SectorTree tree={facets.tree} picked={draft.industries} set={(next) => setDraft((d) => ({ ...d, industries: next }))} loading={isLoading} />
                {draft.sectors.length > 0 && <ul className="fgx-list" aria-label="From an older link">{draft.sectors.map((x) => (     /* an old link's label filter stays visible until cleared */
                  <li key={x}><CheckRow label={x} checked onChange={() => setDraft((d) => ({ ...d, sectors: s.toggle(d.sectors, x) }))} /></li>))}</ul>}
              </FilterGroup>
              {filters}
              </FgxFocus.Provider>
              <div className="sx-hint" role="status" aria-live="polite">{bad ? "Fix the highlighted ranges to apply them." : dirty ? "Updating results…" : filterCount ? "Results are up to date with these filters." : ""}</div>
              <div className="ss-actions"><button type="submit" className="btn primary" disabled={bad}>{dirty ? "Apply filters" : isLoading ? "Done" : `Show ${nf(rows.length, 0)} ${rows.length === 1 ? "company" : "companies"}`}</button><button type="button" className="btn" onClick={s.clear}>Clear all</button></div>
            </form>
          </aside>
          <SplitDivider width={sideW} set={setSide} />
          </>}

          <section className="scr-main card" aria-label="Results">
            {headerFilters ? <div className="hf-top"><p className="hf-count" aria-live="polite">{isLoading ? "Loading companies…" : <>{nf(rows.length, 0)} {rows.length === 1 ? "company" : "companies"}{chips.length || qTrim ? " match these filters" : <span className="hf-none"> · no filters applied</span>}</>}</p>
              <div className="hf-tools">{columnsMenu}<SortMenu value={sortVal} options={sortOpts.map(([k, d, l]) => ({ v: `${k}:${d}`, label: l }))} onPick={(v) => { const [k, d] = v.split(":"); s.go({ sort: { key: k as SortKey, dir: Number(d) as 1 | -1 }, page: 0 }); }} /></div></div> :
            <div className="sx-top">
              <button type="button" className="btn sx-fbtn" onClick={() => setDrawer(true)} aria-haspopup="dialog">Filters{filterCount > 0 && <span className="dotn">{filterCount}</span>}{dirty && <span className="sr"> (unsaved changes)</span>}</button>
            </div>}
            {lead}
            {!headerFilters && (chips.length > 0 || !!qTrim) && <div className="scr-chips" aria-label="Active filters">{qTrim && <button type="button" className="fchip" onClick={() => s.setQ("")} aria-label={`Remove search ${qTrim}`}>Search: {qTrim}<span aria-hidden="true">×</span></button>}{chips.map((c) => <button type="button" key={c.id} className="fchip" onClick={() => s.drop(c.id)} aria-label={`Remove filter ${c.label}`}>{c.label}<span aria-hidden="true">×</span></button>)}<button type="button" className="alx-link" onClick={() => { s.setQ(""); s.clear(); }}>Clear all</button></div>}
            <p className="sr" role="status" aria-live="polite" aria-atomic="true">{isLoading || isError ? "" : `${nf(rows.length, 0)} ${rows.length === 1 ? "company matches" : "companies match"}${filterCount || qTrim ? " the current filters" : ""}.`}</p>
            {isError ? <div className="state"><h2>{errorTitle}</h2><p>Please try again in a moment.</p></div> : isLoading ? <div className="skeleton" style={{ height: 380 }} /> : (
              <>
                {!headerFilters && <p className="sx-count" aria-live="polite">{sel.length ? `${nf(sel.length, 0)} selected` : `${nf(rows.length, 0)} ${rows.length === 1 ? "company" : "companies"} in this result`}</p>}
                <TableZoom label="Score screener results"><HScroll className="scr-tw" label="results table" controls={false} head={<HeadStrip table={tableRef} />}><table className={"scr-t ss-t sx-t" + (headerFilters ? " sx-hfix" : "")} ref={tableRef}>
                  <caption className="sr">Companies matching the filters, sorted by {(choices.find((c) => c.key === sort.key)?.label ?? String(sort.key).replace(/_/g, " ")).toLowerCase()}. Select a column heading to sort.</caption>
                  <thead>{groupHead}
                  <tr>
                    <th scope="col" className="fz1"><span className="sxp-n" aria-hidden="true">#</span><span className="sr">Rank</span><input ref={s.headBox} type="checkbox" checked={s.allOnPage} onChange={s.toggleAll} aria-label="Select all companies on this page" disabled={!pg.view.length} /></th>
                    <SortTh s={s} k="name" label="Stock" cls="stick fp-l fz3 fz-last" /><SortTh s={s} k="price" label="LTP (₹)" cls="ss-px" /><SortTh s={s} k="market_cap" label="Market cap" cls="ss-mc" />
                    {columnHeads}
                    <th scope="col" className="ss-act"><span className="sr">Actions</span></th></tr></thead>
                  <tbody>{pg.view.map((r, i) => {
                    const on = sel.includes(r.symbol);
                    return (
                    <tr key={r.symbol} className={(on ? "sx-sel " : "") + (chart?.symbol === r.symbol ? "cp-row" : "")} onClick={(e) => { if (!(e.target as HTMLElement).closest("input,a,button,select")) setChart(r); }}>
                      <td className="fz1"><span className="sxp-n"><span className="sr">Rank </span>{pg.page * size + i + 1}</span><input type="checkbox" checked={on} onChange={() => s.togglePick(r.symbol)} aria-label={`Select ${r.symbol}`} /></td>
                      <td className="stick fp-l fz3 fz-last"><Link to={`/stocks/${r.symbol}`} className="co"><CoLogo symbol={r.symbol} name={r.name} size={24} /><span><span className="sxp-top"><b title={codeNote(r)}>{titleOf(r)}</b>{leadTag?.(r)}</span>{coSub(r)}</span></Link></td>
                      <td className="ss-px">{r.price != null ? nf(r.price) : <Dash why="no price yet" />}</td>
                      <td className="ss-mc">{r.market_cap != null ? <><span className="ss-mcv">₹{cr(r.market_cap)} Cr</span>{r.cap && <small className="sx-cap">{r.cap} cap</small>}</> : <Dash why="market value not available" />}</td>
                      {cells(r)}
                      <td className="ss-act"><div className="sxp-act">{/* task #504 (S3): an ordinary cell; three icon buttons, their names in aria-label and title */}
                        <button type="button" className="btn" onClick={() => setChart(r)} aria-label={`Open ${r.symbol} chart`} title="Chart"><ActIcon d={["M3 3v18h18", "M7 15l4-4 3 3 5-6"]} /></button>
                        <Link className="btn" to={`/stocks/${r.symbol}`} aria-label={`Open ${r.symbol} report`} title="Report"><ActIcon d={["M14 3H7a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h10a2 2 0 0 0 2-2V8z", "M14 3v5h5", "M9 13h6M9 17h4"]} /></Link>
                        <button type="button" className={"btn" + (watch.has(r.symbol) ? " on" : "")} aria-pressed={watch.has(r.symbol)} aria-label={`${watch.has(r.symbol) ? "Remove" : "Add"} ${r.symbol} ${watch.has(r.symbol) ? "from" : "to"} watchlist`} title={watch.has(r.symbol) ? "In your watchlist" : "Add to watchlist"} onClick={() => s.addWatch(r.symbol)}><ActIcon d={["M6 3h12v18l-6-4.5L6 21z"]} /></button></div></td>
                    </tr>);
                  })}
                    {!rows.length && <tr><td colSpan={colSpan} className="empty"><div className="fgx-empty">No companies match all of these filters.{" "}{chips.length || qTrim ? <>Try removing one:{" "}
                      {qTrim && <button type="button" className="fchip" onClick={() => s.setQ("")}>Search: {qTrim} ×</button>}{" "}{chips.map((c) => <button type="button" key={c.id} className="fchip" onClick={() => s.drop(c.id)}>{c.label} ×</button>)}</> : "Try clearing the search."}</div></td></tr>}
                  </tbody>
                </table></HScroll></TableZoom>
                <div className="ss-foot">
                  <label className="muted">Rows per page <select value={size} onChange={(e) => s.go({ size: Number(e.target.value), page: 0 })} aria-label="Rows per page">{PAGE_SIZES.map((n) => <option key={n} value={n}>{n}</option>)}</select></label>
                  <span className="muted" aria-live="polite">{pg.from}–{pg.to} of {nf(rows.length, 0)}</span>
                  <nav className="sx-pager" aria-label="Pages">
                    <button type="button" className="btn" disabled={pg.page <= 0} onClick={() => s.go({ page: pg.page - 1 })} aria-label="Previous page"><Icon name="chevronLeft" inline /></button>
                    {pageList(pg.page, pg.pages).map((n, i) => n == null ? <span key={"g" + i} aria-hidden="true">…</span> :
                      <button type="button" key={n} className={"btn" + (n === pg.page ? " on" : "")} aria-current={n === pg.page ? "page" : undefined} aria-label={`Page ${n + 1}`} onClick={() => s.go({ page: n })}>{n + 1}</button>)}
                    <button type="button" className="btn" disabled={pg.page >= pg.pages - 1} onClick={() => s.go({ page: pg.page + 1 })} aria-label="Next page"><Icon name="chevronRight" inline /></button>
                  </nav>
                </div>
              </>
            )}
            <Plain>{plain}</Plain>
          </section>
        </div>
      </div>
      {sel.length > 0 && (
        <div className="sx-cbar" role="region" aria-label="Selected companies">
          <b aria-live="polite">{nf(sel.length, 0)} selected</b>
          <button type="button" className="btn primary" disabled={sel.length < 2 || sel.length > maxCompare} onClick={() => s.nav(`/compare?c=${sel.join(",")}`)}
            aria-label={sel.length >= 2 && sel.length <= maxCompare ? `Compare ${sel.length}` : "Compare"}>Compare {sel.length}</button>
          <button type="button" className="btn" onClick={s.addSelected}>Add to watchlist</button>
          <button type="button" className="alx-link" onClick={() => s.setPicked([])}>Clear</button>
          {sel.length < 2 && <small>Tick one more company to compare.</small>}
          {sel.length > maxCompare && <small>{s.has("gold") ? "Compare takes up to 4 companies." : "Your plan compares up to 2 companies; Gold compares 4."}</small>}
        </div>)}
      {s.how && how}
      {chart && <ChartPanel key={chart.symbol} row={chart} onClose={() => setChart(null)} onStep={(d) => { const i = pg.view.findIndex((r) => r.symbol === chart.symbol), n = pg.view[i + d]; if (i >= 0 && n) setChart(n); }} />}
    </>
  );
}
