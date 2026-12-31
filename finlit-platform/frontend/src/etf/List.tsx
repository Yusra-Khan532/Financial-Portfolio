// /etfs: every ETF listed on the NSE. Search that forgives spaces and typos, filters, sortable columns you can choose, and a compare tray.
// Task #656: the filters (the left panel of task #351, and the search) moved to the shared filter bar above the table (EtfBar).
import { etfFigures } from "../lib/headFigures";
import { PageHeader } from "../components/PageHeader";
import { useCallback, useEffect, useMemo, useRef, useState, type ReactNode } from "react";
import { Link, useSearchParams } from "react-router";
import { Icon } from "../lib/icons";
import { useDocTitle } from "../lib/title";
import {
  COLUMNS, move, COL_BY, DEFAULT_COLS, DEFAULT_STATE, MAX_COMPARE, PAGE, activeFilters, day, dayMonth, nextSort, priceHead, parseState, rupee, shortWhy, staleDate, toParams, useEtfList, useTray, whyBlank,
  type Col, type ColKey, type EtfItem, type ListState,
} from "../lib/etf";
import { Blank, DataNote, ErrorState, GlossInfo, Skeleton, Tone } from "./common";
import { isIdList, loadUi, saveUi } from "../lib/persist";
import { EtfBar } from "./EtfBar";
import { useOutside } from "../lib/outside";
import { useMedia } from "../components/header/shared";
import { ListHead, ListLinks, ListRow, SortList } from "../components/listpage/ListPage";
import "../styles/fgx.css";
import "../styles/task359.css";   // task #359: Hide filters in the box, the scrollbar inside it, the toolbar card
import "../styles/etf351.css";
import "../styles/task354.css";   // task #354: the Hide filters outline
import "../styles/task360.css";   // task #360: the toolbar stays in place; hidden filters leave a slim Show filters column
import "../styles/task363.css";   // task #363: the folded Show filters fits its words
import "../styles/task465.css";   // task #465: the Filters header fits the panel, nothing cut off
import "../styles/task461.css";   // task #461: each Ranges label inside its box, above the from / to inputs
import "../styles/etfvs.css";
import "../styles/etfbar656.css";   // task #656: the filter bar above the table, the Columns toolbar beside the count
import "../styles/etf660s.css";   // task #660 part S: phone headings on one line, compact phone rows, the pager clear of the Tools button
import { displayName } from "../lib/displayName";   // task #542 (item 12): names from data in capitals, for display

const COLS_KEY = "etf-cols";   // versioned by lib/persist: a different version or unknown column ids fall back to the default
const COL_IDS: ReadonlySet<string> = new Set(Object.keys(COL_BY));
// version 4 (task #133): expense ratio, price vs NAV and traded a day are on by default, so an older saved choice starts from the new default
const readCols = (): ColKey[] => loadUi<ColKey[]>(COLS_KEY, 4, isIdList<ColKey>(COL_IDS), DEFAULT_COLS);
const saveCols = (c: ColKey[]) => { saveUi(COLS_KEY, 4, c); };
/** Task #660 (F1): a phone's row has one small line under the name, so it starts with two figures and remembers its own choice; the price and the day's
 *  change are always in the row. */
const PHONE_KEY = "etf-cols-phone", PHONE_COLS: ColKey[] = ["ret1y", "turnover"];
const phoneSaved = (): ColKey[] => loadUi<ColKey[]>(PHONE_KEY, 1, isIdList<ColKey>(COL_IDS), PHONE_COLS);

/** Task #542 (R4): a figure column's heading and its i in one row (.etf-hw): a narrow heading ("5 years", "Expense ratio") wraps its words inside the
 *  button, and the i stays on the last word's line, 6 px after it, never alone on a line below. */
const headCell = (label: ReactNode, i: ReactNode) => (i ? <span className="etf-hw">{label}{i}</span> : label);
/** Task #660 part S (32-2, 32-ph2): a phone's heading for the long names, which wrapped to two and three lines in the 345 px box; the full name stays in
 *  the heading for screen readers (styles/etf660s.css draws it off screen there). */
const PHONE_HEAD: Partial<Record<ColKey, string>> = { ter: "Expense", premium: "vs NAV", turnover: "Traded" };
const headWords = (c: Col, words: string) => (PHONE_HEAD[c.key] ? <><span className="etf-hl">{words}</span><span className="etf-hsh" aria-hidden="true">{PHONE_HEAD[c.key]}</span></> : words);

/** Task #656 (item 2): "Header: 'Price (11 Dec)' when all rows share the date. Under each price, a small grey date when a row's date differs
 *  (suspended or thinly traded ETFs)." The header carries the list's close (the newest NSE close, `asOf`); a row whose last close is older shows its
 *  own date under the price, with the full date and the reason in its tooltip. */
function PriceDate({ i, asOf }: { i: EtfItem; asOf: string | null | undefined }) {
  const d = staleDate(i, asOf);
  return d ? <small className="etf-pdate" title={`Last close on ${day(d)}: it did not trade on ${day(asOf)}`}>{dayMonth(d)}</small> : null;
}

function Cell({ c, i, asOf }: { c: Col; i: EtfItem; asOf?: string | null }) {
  const v = c.get(i);
  const k = ` etf-c-${c.key}` + (c.key === "category" ? " fp-l" : "");   // task #542 (item 10): the name and Category columns are left
  if (v == null) { const why = whyBlank(i, c); return <td className={(c.num ? "num" : "") + k}><Blank why={why} short={shortWhy(why)} /></td>; }
  if (c.key === "price") return <td className={"num" + k}>{c.text(i)}<PriceDate i={i} asOf={asOf} /></td>;
  if (c.key === "change" || c.key.startsWith("ret") || c.key === "premium") return <td className={"num" + k}><Tone v={v as number}>{c.text(i)}</Tone></td>;
  return <td className={(c.num ? "num" : "etf-txt") + k}>{c.text(i)}</td>;
}

export function EtfListPage() {
  useDocTitle("ETFs", "Every exchange-traded fund listed on the NSE: price, returns, risk and how it compares. Information only.");
  const [sp, setSp] = useSearchParams();
  const state = useMemo(() => parseState(sp), [sp]);
  const phone = useMedia("(max-width: 767px)");   // the filter bar's own width for its sheet
  const [wideCols, setWideCols] = useState<ColKey[]>(readCols), [phoneCols, setPhoneCols] = useState<ColKey[]>(phoneSaved);
  const cols = phone ? phoneCols : wideCols;
  const setCols = (c: ColKey[]) => { if (phone) { setPhoneCols(c); saveUi(PHONE_KEY, 1, c); } else { setWideCols(c); saveCols(c); } };
  const { data, isLoading, isError, isFetching, refetch } = useEtfList(state);
  const { tray, has, toggle, full, remove, clear } = useTray();
  const [openCols, setOpenCols] = useState(false);
  // task #660 (SW-23, the 13 Dec v2 pack: "every menu closes on a click/tap anywhere outside it and on Esc"): the Columns menu stayed open until its
  // own button was pressed again; the shared outside-press rule (lib/outside.ts) and Escape (focus back on the button) now close it
  const colWrap = useRef<HTMLDivElement>(null), colBtn = useRef<HTMLButtonElement>(null);
  const closeCols = useCallback(() => setOpenCols(false), []);
  useOutside(openCols && !phone, [colWrap], closeCols);   // the sheet is outside the button's box and closes by its own scrim, × and Done
  useEffect(() => {
    if (!openCols || phone) return;
    const k = (e: KeyboardEvent) => { if (e.key === "Escape") { setOpenCols(false); colBtn.current?.focus(); } };
    document.addEventListener("keydown", k); return () => document.removeEventListener("keydown", k);
  }, [openCols, phone]);
  const update = (patch: Partial<ListState>) => setSp(toParams({ ...state, offset: 0, ...patch }), { replace: true });
  const shown = useMemo(() => COLUMNS.filter((c) => cols.includes(c.key)), [cols]);
  const setCol = (k: ColKey, on: boolean) => { const n = COLUMNS.map((c) => c.key).filter((x) => (x === k ? on : cols.includes(x))); setCols(n); };

  const items = data?.items ?? [];
  // the 36px fade at the table's right edge while more columns are hidden there (task #351)
  const tw = useRef<HTMLDivElement>(null), [more, setMore] = useState(false);
  const measure = () => { const el = tw.current; setMore(!!el && el.scrollLeft < el.scrollWidth - el.clientWidth - 2); };
  useEffect(() => {
    measure();
    const ro = typeof ResizeObserver !== "undefined" ? new ResizeObserver(measure) : null;
    if (tw.current) ro?.observe(tw.current);
    return () => ro?.disconnect();
  }, [items.length, cols]);   // eslint-disable-line react-hooks/exhaustive-deps
  const from = data && data.total ? data.offset + 1 : 0, to = data ? Math.min(data.total, data.offset + items.length) : 0;
  const nOn = activeFilters(state);
  const filtered = nOn > 0 || !!state.q;
  const resetFilters = () => setSp(toParams({ ...DEFAULT_STATE, sort: state.sort, order: state.order }), { replace: true });   // the search too (the bar's Reset)

  const hotNote = data && data.hotCount ? <p className="etf-foot faint etf-hotnote">The {data.hotCount} most traded open at once; the other {data.universe - data.hotCount} take a moment longer.</p> : null;
  const colReset = <button type="button" className="alx-link" onClick={() => { setCols(phone ? PHONE_COLS : DEFAULT_COLS); }}>Reset</button>;
  const colChecks = COLUMNS.filter((c) => !phone || (c.key !== "price" && c.key !== "change")).map((c) => (
    <label key={c.key} className="etf-check"><input type="checkbox" checked={cols.includes(c.key)} onChange={(e) => setCol(c.key, e.target.checked)} /><span><b>{c.label}</b><small>{c.help}</small></span></label>));

  return (
    <>
      {!phone && <PageHeader wrap plan="free" title="ETFs" art="funds" links={["/etfs/compare", { to: "/etfs/compare-index-funds", gold: true }, "/funds"]}
        description="Price and 1-day, 1-year and 5-year returns of every NSE ETF; search, filter, compare up to four."
        figures={etfFigures({ data, isError })} />}

      <div className="wrap etf-page etf-list">
        {/* task #660 (F1): on a phone the title and the count, one bar that stays, and the list; the sort and the columns are in the filters' sheet */}
        {phone && <ListHead title="ETFs" about="Price and 1-day, 1-year and 5-year returns of every NSE ETF; search, filter, compare up to four."
          line={<span role="status" aria-live="polite">{data ? <>{data.total} ETFs{data.total < data.universe ? ` of ${data.universe}` : ""}{data.asOf ? ` · NSE closes of ${day(data.asOf)}` : ""}</> : isError ? "The list could not be loaded" : "Loading the ETFs"}</span>} />}
        <EtfBar state={state} data={data} update={update} onReset={resetFilters} list={{ show: data ? `Show ${data.total} ETFs` : "Show the ETFs",
          sort: <SortList value={state.sort} dir={state.order} onPick={(v) => update(nextSort(state, v))} items={[{ v: "name", label: "Name" }, ...COLUMNS.filter((c) => c.sort).map((c) => ({ v: c.sort!, label: c.label }))]} />,
          columns: <>{colChecks}{colReset}</> }} />
        <div className="etf-body656">
          <div className="etf-main">
            {!phone && <div className="etf-countrow">
              <p className="etf-count" role="status" aria-live="polite">
                {isLoading ? "Loading ETFs…" : data ? <>Showing <b>{from}–{to}</b> of <b>{data.total}</b> ETFs{data.total < data.universe ? <> (filtered from {data.universe})</> : null}{data.asOf ? <> · Prices are NSE closes of {day(data.asOf)}</> : null}{isFetching ? " · Updating…" : ""}</> : ""}
              </p>
              {filtered && <button type="button" className="fgx-link" onClick={resetFilters}>Clear search and filters</button>}
              <div className="etf-colwrap" ref={colWrap}>
                <button type="button" ref={colBtn} className={"btn sm" + (openCols ? " is-on" : "")} aria-expanded={openCols} aria-controls="etf-cols" onClick={() => setOpenCols((o) => !o)}><Icon name="table" />Columns</button>
                {openCols && (<div className="etf-pop" id="etf-cols" role="group" aria-label="Choose the columns">
                    <div className="etf-pop-h"><b>Columns</b>{colReset}</div>
                    {colChecks}
                  </div>)}
              </div>
            </div>}
            {!phone && hotNote}

            {isError && !data ? <ErrorState what="The ETF list" onRetry={() => refetch()} /> : isLoading ? <Skeleton /> : (
              <>
                {items.length === 0 ? (
                  <div className="etf-state"><h2>No ETF matches</h2><p>{state.q ? `Nothing found for “${state.q}” with these filters. Check the spelling or clear a filter.` : "No ETF fits these filters."}</p>
                    <button className="btn" onClick={() => setSp(new URLSearchParams(), { replace: true })}>Clear search and filters</button></div>
                ) : (
                  phone ? <ul className="pl660 lp660-list" aria-label="ETFs">{items.map((i) => (
                    <ListRow key={i.symbol} to={`/etfs/${encodeURIComponent(i.symbol)}`} name={displayName(i.name)} value={i.price == null ? <span title="No price yet">–</span> : "₹" + rupee(i.price).replace("₹", "")}
                      right={<span className={i.changePct == null ? undefined : i.changePct > 0 ? "pl660-buy" : i.changePct < 0 ? "pl660-sell" : undefined}>{move(i.changePct)}</span>}
                      small={[i.symbol + (staleDate(i, data?.asOf) ? `, last close ${dayMonth(staleDate(i, data?.asOf)!)}` : ""), ...shown.filter((c) => c.key !== "price" && c.key !== "change").map((c) => `${c.short} ${c.text(i).replace("—", "–")}`)].join(" · ")}
                      lead={<label className="lp660-cb" title={!has(i.symbol) && full ? `You can compare up to ${MAX_COMPARE} ETFs` : undefined}><input type="checkbox" checked={has(i.symbol)} disabled={!has(i.symbol) && full} onChange={() => toggle(i.symbol)} aria-label={`Compare ${i.name}`} /></label>} />))}</ul>
                  : <div className={"tw etf-tw" + (more ? " has-more" : "")} tabIndex={0} role="region" aria-label="ETF table. Scroll sideways for more columns." ref={tw} onScroll={measure}>
                    <table data-pin-head className="etf-table">
                      <caption className="sr-only">Exchange-traded funds on the NSE. Returns are price returns.</caption>
                      <thead><tr>
                        <th scope="col" className="etf-first fp-l" aria-sort={state.sort === "name" ? (state.order === "asc" ? "ascending" : "descending") : "none"}>
                          <button className="etf-sort" onClick={() => update(nextSort(state, "name"))}>ETF{state.sort === "name" ? (state.order === "asc" ? " ▲" : " ▼") : ""}</button></th>
                        {shown.map((c, n) => (
                          <th key={c.key} scope="col" className={(c.num ? "num" : "") + ` etf-c-${c.key}` + (c.key === "category" ? " fp-l" : "")} aria-sort={c.sort && state.sort === c.sort ? (state.order === "asc" ? "ascending" : "descending") : "none"}>
                            {headCell(c.sort ? <button className="etf-sort" onClick={() => update(nextSort(state, c.sort!))} title={c.help}>{headWords(c, c.key === "price" ? priceHead(c.short, data?.asOf) : c.short)}{state.sort === c.sort ? (state.order === "asc" ? " ▲" : " ▼") : ""}</button> : <span title={c.help}>{headWords(c, c.short)}</span>,
                              // task #660 part S (32-if1): one i per term: 1 year and 5 years are both price returns, so only the first of them carries it
                              c.term && !shown.slice(0, n).some((x) => x.term === c.term) && <GlossInfo name={c.term} fallback={c.help} />)}
                          </th>))}
                      </tr></thead>
                      <tbody>{items.map((i) => (
                        <tr key={i.symbol} className={has(i.symbol) ? "is-picked" : undefined}>
                          <th scope="row" className="etf-first etf-name fp-l">
                            <div className="etf-nm">
                              <label className="etf-cbl" title={!has(i.symbol) && full ? `You can compare up to ${MAX_COMPARE} ETFs` : `Add to compare (up to ${MAX_COMPARE})`}>
                                <input type="checkbox" className="etf-cb" checked={has(i.symbol)} disabled={!has(i.symbol) && full} onChange={() => toggle(i.symbol)} aria-label={`Compare ${i.name}`} /></label>
                              <div><Link to={`/etfs/${encodeURIComponent(i.symbol)}`} title={displayName(i.name)}>{displayName(i.name)}</Link>
                                <div className="etf-sub"><span className="mono">{i.symbol}</span><span className="etf-pricem mono">{i.price == null ? "" : rupee(i.price)}{i.price != null && <PriceDate i={i} asOf={data?.asOf} />}</span></div></div>
                            </div>
                          </th>
                          {shown.map((c) => <Cell key={c.key} c={c} i={i} asOf={data?.asOf} />)}
                        </tr>))}</tbody>
                    </table>
                  </div>)}
                {data && data.total > PAGE && (
                  <nav className="etf-pager" aria-label="Pages">
                    <button className="btn" disabled={state.offset === 0} onClick={() => update({ offset: Math.max(0, state.offset - PAGE) })}>← Previous {PAGE}</button>
                    <span>{from}–{to} of {data.total}</span>
                    <button className="btn" disabled={to >= data.total} onClick={() => update({ offset: state.offset + PAGE })}>Next {PAGE} →</button>
                  </nav>)}
                {tray.length > 0 && <CompareBar tray={tray} remove={remove} clear={clear} />}
                {data && data.excluded > 0 && <p className="etf-foot">{data.excluded} ETF{data.excluded === 1 ? " was" : "s were"} left out because {data.excluded === 1 ? "it has" : "they have"} no figure for a range you chose (for example, listed less than a year).</p>}
              </>)}

            {phone && hotNote}
            {phone && <ListLinks title="Compare and more" links={[["/etfs/compare", "Compare ETFs"], ["/etfs/compare-index-funds", "ETF or index fund"], ["/funds", "Mutual funds"]]} />}
            <DataNote asOf={data?.asOf} updatedAt={data?.updatedAt} source={data?.source} fold notes={<>   {/* task #463: the notes under the table, in the Disclaimer drop-down */}
              <p>— means the figure is not available; the word under it says why (hover or open the ETF for the full reason). 1 day is the change from the previous close. 1 year and 5 years are price returns; 5 years is the total change over the five years, not a yearly rate. Dividends are not included. Expense ratio: a year, from AMFI's TER file or the fund house's own figure. Price vs NAV: the last close against AMFI's NAV of the same day. Traded a day: the average over the last 20 sessions. More periods, risk and the chart are on each ETF's page.</p>
              <p>Categories are read from each fund's registered name (AMFI); where the name does not say clearly, the category is left blank rather than guessed.</p>
            </>} />
          </div>
        </div>
      </div>
    </>
  );
}

/** The ETFs ticked to compare (up to four), under the table (task #133). */
function CompareBar({ tray, remove, clear }: { tray: string[]; remove: (s: string) => void; clear: () => void }) {
  return (
    <aside className="etf-cbar" aria-label="ETFs chosen to compare">
      <span className="etf-tray-l">Compare {tray.length}/{MAX_COMPARE}</span>
      <ul>{tray.map((s) => <li key={s}><span className="mono">{s}</span><button aria-label={`Remove ${s} from the comparison`} onClick={() => remove(s)}>×</button></li>)}</ul>
      <button className="alx-link" onClick={clear}>Clear</button>
      {tray.length >= 2 ? <Link className="btn primary" to={`/etfs/compare?symbols=${tray.join(",")}`}>Compare {tray.length} ETFs <Icon name="arrow" /></Link> : <span className="faint">Tick one more to compare</span>}
    </aside>
  );
}
