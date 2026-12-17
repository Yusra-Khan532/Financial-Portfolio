// The Mutual Fund Screener's filters: collapsible groups with an "n on" badge, checkbox lists and chips with the count beside every value, and numeric
// filters (histogram + slider + typed boxes + quick ranges + "N of M funds have this figure"). They only edit the query; the page asks the server.
// Task #131 (the team's 14 Nov design): a "Find a filter" box jumps to the matching group and opens it; every group shows how many choices are on (task
// #369: none on arrival). Task #740 (Chinmay Jain, 14 Dec 2026): "mkae filters in mutual fund screener at top just like we have in mutual fund in sense of
// ui rest we need to have all filter options present". The left panel became the shared filter bar above the table (components/filterbar, as on /funds):
// the filter row holds Search, Fund type (type and sub-category), Fund house (with the fund house size), Plan, Option and Returns; "+ More filters" opens
// every other group, in the team's four headings, with "Find a filter" at its top. Every choice the panel had is still here, in the same words.
import { useEffect, useId, useMemo, useRef, useState, type ReactNode } from "react";
import { Icon } from "../../lib/icons";
import { fmtMonth, nf } from "../../lib/format";
import { isBoolMap, loadUi, saveUi } from "../../lib/persist";
import { CheckRow, FilterGroup, SearchBox } from "../../components/screener/FilterGroup";
import { FbChoices, FbDrop } from "../../components/filterbar/FilterBar";
import {
  AUMRANK_OPTS, BASIS_OPTS, CAP_OPTS, CFLOW_OPTS, CHK_EACH, CSIZE_OPTS, CSTREAK_OPTS, EXIT_OPTS, FRESH_OPTS, HOUSE_OPTS, INST_OPTS, MAT_OPTS, NUM_BY, OPTION_OPTS, PFDATE_OPTS,
  PLAN_OPTS, RK_BANDS, STATUS_OPTS, STRUCT_OPTS, STYLE_OPTS, TAG_KIND_LABEL, TICK_FALL, TYPE_OPTS, type Opt,
} from "../../lib/mfScreenDefs";
import { rangeOf, toggleIn, useStockSearch, withRange, withScore, type SQ, type ScreenFacets } from "../../lib/mfScreen";
import { RangeFilter } from "./RangeFilter";
import "../../styles/task358.css";   // task #358: the section headings and the score sliders
import "../../styles/task372.css";   // task #372: section headings above the group titles, the score group's crown
import "../../styles/task455.css";   // task #455: the section headings in green, as on every other filter panel
import { ScoreFilters, scoreOn } from "./ScoreFilter";


export type PanelProps = { q: SQ; set: (fn: (q: SQ) => SQ) => void; fac?: ScreenFacets; waiting: boolean; canScore: boolean };

/** Every filter group, in the order the team set (tasks #358 and #372), with the words "Find a filter" matches on: the group's title, its sub-headings and
 *  the measures inside it. Task #740: `row` names the control of the bar's filter row that holds a group; the others are under "+ More filters". */
export const GROUPS: { id: string; title: string; words: string; row?: string }[] = [
  { id: "score", title: "FinLit Mutual Fund Score", words: "finlit mutual fund score total pillar pillars performance quality rating gold" },   // task #350
  { id: "type", title: "Type and category", words: "type equity debt hybrid solution oriented others", row: "Fund type" },
  { id: "subcat", title: "Sub-category", words: "sub-category subcategory category index funds sectoral thematic fof fund of funds liquid flexi cap elss tax saver gilt overnight arbitrage", row: "Fund type" },
  { id: "plan", title: "Plan and option", words: "plan direct regular unspecified option growth idcw dividend payout reinvestment other", row: "Plan and Option" },
  { id: "status", title: "Instrument and status", words: "instrument etf mutual fund status still publishing stopped freshness nav updated family view one row" },
  { id: "risk", title: "Risk", words: "risk volatility downside deviation biggest fall worst fall worst month worst 12 months falling month time below high downside capture sharpe" },
  { id: "returns", title: "Returns", words: "returns return 1 year 3 years 5 years category median rank short-term change calendar year monthly gain months ahead track record", row: "Returns" },
  { id: "cost", title: "Cost", words: "cost expense expense ratio ter regular direct gap fee share exit load" },
  { id: "size", title: "Size and age", words: "size aum fund size assets age launch date net assets rank by size share" },
  { id: "house", title: "Fund house", words: "fund house amc asset management company fund house size", row: "Fund house" },
  { id: "cap", title: "Cap size", words: "cap size large mid small multi flexi" },
  { id: "style", title: "Investment style", words: "investment style active passive index" },
  { id: "mat", title: "Debt maturity band", words: "debt maturity band duration sebi short long medium" },
  { id: "struct", title: "Scheme structure", words: "scheme structure open ended close ended interval" },
  { id: "portfolio", title: "Portfolio", words: "portfolio holdings asset split equity debt cash top-10 concentration largest holding industry exposure sector holds this stock portfolio date" },
  { id: "tags", title: "Theme, sector and strategy", words: "theme sector strategy defence aerospace ai technology global factor index tracked" },
  { id: "market", title: "Category market view", words: "category market view net flow inflow streak category size folios share of industry" },
  { id: "checklist", title: "FinLit checklist", words: "finlit checklist checks each check" },
];
/** The first group "Find a filter" matches: every word typed must be in the group's title or words (case does not matter). */
export function findGroup(term: string): (typeof GROUPS)[number] | null {
  const words = term.toLowerCase().split(/\s+/).filter((w) => w.length > 0);
  if (!words.length || term.trim().length < 2) return null;
  return GROUPS.find((g) => { const hay = (g.title + " " + g.words).toLowerCase(); return words.every((w) => hay.includes(w)); }) ?? null;
}

// ------------------------------------------------------------------------------------------------ small pieces

/** Toggle chips with a count each. `any` adds a leading "All" chip that clears the selection. */
function Chips({ opts, sel, counts, onToggle, label, any }: { opts: Opt[]; sel: string[]; counts?: Record<string, number>; onToggle: (v: string) => void; label: string; any?: () => void }) {
  return (
    <div className="fgx-chips mfs-chips" role="group" aria-label={label}>
      {any && <button type="button" className={"fgx-chip" + (sel.length === 0 ? " is-on" : "")} aria-pressed={sel.length === 0} onClick={any}>{sel.length === 0 && <i aria-hidden="true">&#10003;</i>}All</button>}
      {opts.map((o) => { const on = sel.includes(o.v), n = counts?.[o.v]; return (
        <button key={o.v} type="button" className={"fgx-chip" + (on ? " is-on" : "") + (n === 0 && !on ? " is-zero" : "")} aria-pressed={on} title={o.hint} onClick={() => onToggle(o.v)}>
          {on && <i aria-hidden="true">&#10003;</i>}{o.label}{n != null && <small>{nf(n, 0)}</small>}</button>); })}
    </div>);
}
function Opts({ opts, sel, counts, onToggle, label }: { opts: Opt[]; sel: string[]; counts?: Record<string, number>; onToggle: (v: string) => void; label: string }) {
  return <ul className="fgx-list mfs-opts" aria-label={label}>{opts.map((o) => <li key={o.v}><CheckRow label={<>{o.label}{o.hint && <small className="mfs-sub">{o.hint}</small>}</>} count={counts?.[o.v] ?? null} checked={sel.includes(o.v)} onChange={() => onToggle(o.v)} disabled={counts?.[o.v] === 0 && !sel.includes(o.v)} /></li>)}</ul>;
}
const Sub = ({ children }: { children: ReactNode }) => <h4 className="mfs-sh">{children}</h4>;
const Tabs = ({ items, value, onPick, label }: { items: { v: string; label: string; off?: boolean }[]; value: string; onPick: (v: string) => void; label: string }) => (
  <div className="mfs-tabs" role="group" aria-label={label}>{items.map((t) => <button key={t.v} type="button" aria-pressed={value === t.v} disabled={t.off} onClick={() => onPick(t.v)}>{t.label}</button>)}</div>);

type Fig = { field: string; label: string; tabs?: { v: string; label: string; field: string }[]; firstTab?: boolean };
/** The three calendar years the nightly run works out: the years before the run's year (the same years for every fund). */
const calendarFig = (run: string | null | undefined): Fig => {
  const y = Number((run ?? "").slice(0, 4)) || new Date().getFullYear();
  return { field: "", label: "Calendar year", firstTab: true, tabs: [1, 2, 3].map((i) => ({ v: "cy" + i, label: String(y - i), field: "cy" + i })) };
};
const RETURN_FIGS: Fig[] = [
  { field: "", label: "Return", tabs: [{ v: "1y", label: "1Y", field: "r1y" }, { v: "3y", label: "3Y", field: "r3y" }, { v: "5y", label: "5Y", field: "r5y" }] },
  { field: "", label: "Against category median", tabs: [{ v: "1y", label: "1Y", field: "ex1y" }, { v: "3y", label: "3Y", field: "ex3y" }, { v: "5y", label: "5Y", field: "ex5y" }] },
  { field: "", label: "Short-term change", tabs: [{ v: "1d", label: "1 day", field: "r1d" }, { v: "1m", label: "1M", field: "r1m" }, { v: "6m", label: "6M", field: "r6m" }] },
  calendarFig(null),   // the panel relabels the tabs with the years of the latest run
  { field: "up_m", label: "Biggest monthly gain" },
  { field: "consist", label: "Months ahead of peers" },
];
const RISK_FIGS: Fig[] = [
  { field: "", label: "Volatility", tabs: [{ v: "1y", label: "1Y", field: "vol1" }, { v: "3y", label: "3Y", field: "vol3" }] },
  { field: "vol_rel", label: "Volatility vs category" }, { field: "down_dev", label: "Downside deviation" },
  { field: "fall", label: "Biggest fall" }, { field: "worst_m", label: "Worst month" }, { field: "worst_12m", label: "Worst 12 months" }, { field: "neg_share", label: "Months with a fall" },
  { field: "below_high", label: "Time below high" }, { field: "down_cap", label: "Downside capture" }, { field: "sharpe", label: "Sharpe ratio" },
];
const PORT_FIGS: Fig[] = [{ field: "eq_pct", label: "Equity" }, { field: "debt_pct", label: "Debt" }, { field: "cash_pct", label: "Cash" }, { field: "other_pct", label: "Other" }];
const COST_FIGS: Fig[] = [{ field: "ter", label: "Expense ratio" }, { field: "ter_rel", label: "Against category" }, { field: "ter_gap", label: "Regular − Direct" }, { field: "fee_share", label: "Fee share of return" }, { field: "exit_pct", label: "Exit load %" }];
const MARKET_FIGS: Fig[] = [{ field: "cf_aum_mom", label: "Net assets, month" }, { field: "cf_aum_yoy", label: "Net assets, year" }, { field: "cf_folio_mom", label: "Folios, month" }, { field: "cf_share", label: "Share of industry" }];
const fieldsOf = (figs: Fig[]) => figs.flatMap((f) => (f.tabs ? f.tabs.map((t) => t.field) : [f.field]));

function useUiState<T>(key: string, init: T): [T, (v: T) => void] {
  const [v, setV] = useState<T>(() => loadUi(key, 1, (d) => (d && typeof d === "object" ? (d as T) : null), init));
  return [v, (n: T) => { setV(n); saveUi(key, 1, n); }];
}

// ------------------------------------------------------------------------------------------------ the filters

/** The pieces of the shared filter bar (mf/screen/ScreenBar.tsx): the row's controls, the More filters panel, how many More filters are on and what "Find
 *  a filter" says. A hook (not a component), so the bar can place each piece where it belongs: on a phone the bar puts them all in its bottom sheet. */
export function useScreenFilters({ q, set, fac, waiting, canScore }: PanelProps) {
  const [open, setOpenMap] = useState<Record<string, boolean>>(() => loadUi("mfscreen.groups", 2, isBoolMap, {}));
  const og = (id: string) => ({ open: open[id], onOpenChange: (o: boolean) => { const n = { ...open, [id]: o }; setOpenMap(n); saveUi("mfscreen.groups", 2, n); }, activeWord: "on" });
  // "Find a filter": the first matching group opens and scrolls into view while you type; Enter moves to its heading.
  const [find, setFind] = useState("");
  const hit = findGroup(find), box = useRef<HTMLDivElement>(null);
  const reveal = (id: string, focus: boolean) => {
    if (GROUPS.find((g) => g.id === id)?.row) return;   // task #740: a group of the filter row: the line under the box names its control
    setOpenMap((m) => { const n = { ...m, [id]: true }; saveUi("mfscreen.groups", 2, n); return n; });
    window.setTimeout(() => { const el = box.current?.querySelector<HTMLElement>(`[data-fgx="${id}"]`); el?.scrollIntoView?.({ block: "nearest" }); if (focus) el?.querySelector<HTMLButtonElement>("button.fgx-hb")?.focus(); }, 0);
  };
  useEffect(() => { if (!hit) return; const t = window.setTimeout(() => reveal(hit.id, false), 250); return () => window.clearTimeout(t); }, [hit?.id]);   // eslint-disable-line react-hooks/exhaustive-deps
  const upd = (p: Partial<SQ>) => set((s) => ({ ...s, ...p, page: 1 }));
  const tog = <K extends keyof SQ>(k: K) => (v: string) => upd({ [k]: toggleIn(q[k] as string[], v) } as Partial<SQ>);
  const rf = (field: string, hideHead = false) => {
    const def = NUM_BY[field]; const [lo, hi] = rangeOf(q, field);
    return <RangeFilter key={field} def={def} hist={fac?.numeric[field]} lo={lo} hi={hi} nodata={q.nd.includes(field)} waiting={waiting} builtRows={fac?.built.rows} hideHead={hideHead}
      onRange={(a, b) => set((s) => withRange(s, field, a, b))} onNodata={(on) => set((s) => ({ ...s, nd: on ? [...s.nd.filter((f) => f !== field), field] : s.nd.filter((f) => f !== field), page: 1 }))} />;
  };
  const nr = (fields: string[]) => fields.filter((f) => f in q.rng).length;
  const [fig, setFig] = useUiState<Record<string, string>>("mfscreen.figs", {});
  /** Task #459 (team, 28 Nov 2026): picking a figure chip (Asset split "Other", Risk "Worst month" …) swaps the slider under the chips, and in a short
   *  page that slider landed below the filter box's bottom edge with its heading cut in half. Once it has drawn, the box scrolls just enough to show the
   *  whole slider block ("nearest": nothing moves when it is already in view). */
  const revealSlider = (chip: HTMLElement) => {
    const chips = chip.closest(".mfs-chips");
    window.setTimeout(() => {
      let el = chips?.nextElementSibling ?? null;
      while (el && !el.classList.contains("mfs-rf")) el = el.nextElementSibling;
      el?.scrollIntoView?.({ block: "nearest" });
    }, 0);
  };
  /** A group whose chips pick the figure the slider works on, and whose tabs pick the period (spec section 1). */
  const figured = (id: string, figs: Fig[], tabLabel = "Period") => {
    const cur = figs.find((f) => f.label === fig[id]) ?? figs[0];
    const tab = cur.tabs ? (cur.tabs.find((t) => t.v === fig[id + ":t"]) ?? cur.tabs[cur.firstTab ? 0 : Math.min(1, cur.tabs.length - 1)]) : null;
    const field = tab ? tab.field : cur.field;
    return (
      <>
        <div className="fgx-chips mfs-chips" role="group" aria-label="Which figure the slider works on">
          {figs.map((f) => { const on = f.label === cur.label, act = fieldsOf([f]).some((x) => x in q.rng); return (
            <button key={f.label} type="button" className={"fgx-chip" + (on ? " is-on" : "") + (act && !on ? " has-set" : "")} aria-pressed={on} onClick={(e) => { setFig({ ...fig, [id]: f.label }); if (!on) revealSlider(e.currentTarget); }}>{on && <i aria-hidden="true">&#10003;</i>}{f.label}{act && <b className="mfs-dot" aria-label="has a range set" />}</button>); })}
        </div>
        {cur.tabs && <Tabs label={tabLabel} value={tab!.v} items={cur.tabs.map((t) => ({ v: t.v, label: t.label }))} onPick={(v) => setFig({ ...fig, [id + ":t"]: v })} />}
        {rf(field)}
      </>);
  };

  const subsAll = fac?.subs ?? [];
  const [subQ, setSubQ] = useState(""), [showAllSubs, setShowAllSubs] = useState(false), [houseQ, setHouseQ] = useState(""), [showAllHouses, setShowAllHouses] = useState(false);
  const [stock, setStock] = useState("");
  const stocks = useStockSearch(stock.trim());
  const subs = useMemo(() => subsAll.filter((s) => (!q.group || s.tab === q.group) && s.label.toLowerCase().includes(subQ.trim().toLowerCase())), [subsAll, q.group, subQ]);
  const subRows = showAllSubs || subQ ? subs : subs.slice(0, 12);
  const houses = useMemo(() => (fac?.amcs ?? []).filter((a) => a.name.toLowerCase().includes(houseQ.trim().toLowerCase())), [fac, houseQ]);
  const houseRows = showAllHouses || houseQ ? houses : houses.slice(0, 10);
  const tagsBy = useMemo(() => { const m: Record<string, ScreenFacets["tags"]> = {}; for (const t of fac?.tags ?? []) (m[t.kind] ||= []).push(t); return m; }, [fac]);
  const short = (n: string) => n.replace(/\s*mutual fund\s*$/i, "");
  const subLabel = (k: string) => subsAll.find((s) => s.key === k)?.label ?? k;
  const typeCounts = fac?.type ?? {};

  const sfx = useId();
  const findBox = (
    <div className="mfs-find" role="search">
      <label className="sr-only" htmlFor={`mfs-find-in${sfx}`}>Find a filter</label>
      <input id={`mfs-find-in${sfx}`} type="search" className="mfs-find-in" placeholder="Find a filter, e.g. ELSS" value={find} autoComplete="off"
        onChange={(e) => setFind(e.target.value)} onKeyDown={(e) => { if (e.key === "Enter" && hit) { e.preventDefault(); reveal(hit.id, true); } }} aria-describedby={`mfs-find-say${sfx}`} />
      <p id={`mfs-find-say${sfx}`} className="mfs-find-say" role="status">{find.trim().length >= 2 ? (hit ? (hit.row ? <><b>{hit.title}</b> is in the filter row: open <b>{hit.row}</b>.</> : <>Opened <b>{hit.title}</b>. Press Enter to go to it.</>) : <>No filter matches “{find.trim()}”.</>) : null}</p>
    </div>);

  // ---------------------------------------------------------------- the filter row (task #740: as /funds' row: Fund type, Fund house, Plan, Option, Returns)
  const typeName = q.group ? TYPE_OPTS.find((t) => t.v === q.group)?.label ?? q.group : "All funds";
  const typeOn = (q.group ? 1 : 0) + q.subs.length;
  const typeBody = (
    <div className="mfs-panel mfs-fb-pop">
      <FbChoices name="Type" items={[{ value: "", label: "All funds" }, ...TYPE_OPTS.map((t) => ({ value: t.v, label: t.label, count: fac ? typeCounts[t.v] ?? 0 : null }))]}
        picked={[q.group]} onPick={(v) => upd({ group: v, subs: v === q.group ? q.subs : [] })} />
      <div className="mfs-fb-sub">
        <Sub>Sub-category</Sub>
        <SearchBox value={subQ} onChange={setSubQ} placeholder="Search sub-category" label="Search sub-categories" />
        <ul className="fgx-list mfs-opts" aria-label="Sub-categories">
          {subRows.map((s) => <li key={s.key}><CheckRow label={s.label} count={s.n} checked={q.subs.includes(s.key)} onChange={() => upd({ subs: toggleIn(q.subs, s.key) })} disabled={s.n === 0 && !q.subs.includes(s.key)} /></li>)}
          {q.subs.filter((k) => !subs.some((s) => s.key === k)).map((k) => <li key={k}><CheckRow label={subLabel(k)} count={0} checked onChange={() => upd({ subs: toggleIn(q.subs, k) })} /></li>)}
          {!subs.length && <li className="fgx-none">{fac ? (subQ ? `No sub-category matches “${subQ}”.` : "No sub-category in this result.") : "Loading…"}</li>}
        </ul>
        {!subQ && subs.length > 12 && <button type="button" className="fgx-link mfs-all" onClick={() => setShowAllSubs(!showAllSubs)}>{showAllSubs ? "Show fewer" : `Show all ${subs.length}`}</button>}
      </div>
    </div>);
  const houseOn = q.amcs.length + q.house.length;
  const houseVal = q.amcs.length === 0 ? "All fund houses" : q.amcs.length === 1 ? short(q.amcs[0]) : `${q.amcs.length} fund houses`;
  const houseBody = (
    <div className="mfs-panel mfs-fb-pop">
      <SearchBox value={houseQ} onChange={setHouseQ} placeholder="Search fund house" label="Search fund houses" />
      <ul className="fgx-list mfs-opts" aria-label="Fund houses">
        {houseRows.map((a) => <li key={a.name}><CheckRow label={short(a.name)} count={a.n} checked={q.amcs.includes(a.name)} onChange={() => upd({ amcs: toggleIn(q.amcs, a.name) })} disabled={a.n === 0 && !q.amcs.includes(a.name)} /></li>)}
        {q.amcs.filter((n) => !houses.some((a) => a.name === n)).map((n) => <li key={n}><CheckRow label={short(n)} count={0} checked onChange={() => upd({ amcs: toggleIn(q.amcs, n) })} /></li>)}
        {!houses.length && <li className="fgx-none">{fac ? `No fund house matches “${houseQ}”.` : "Loading…"}</li>}
      </ul>
      {!houseQ && houses.length > 10 && <button type="button" className="fgx-link mfs-all" onClick={() => setShowAllHouses(!showAllHouses)}>{showAllHouses ? "Show fewer" : `Show all ${houses.length}`}</button>}
      <div className="mfs-fb-sub">
        <Sub>Fund house size</Sub>
        <p className="fgx-note">All the house's funds together (each scheme counted once); understated where a scheme has no size.</p>
        <Chips opts={HOUSE_OPTS} sel={q.house} counts={fac?.house} onToggle={tog("house")} label="Fund house size" />
      </div>
    </div>);
  const returnsOn = nr(fieldsOf(RETURN_FIGS)) + q.rk.length + (q.tick.includes("has_hist3") ? 1 : 0) + (q.tick.includes("has_hist5") ? 1 : 0);
  const returnsBody = (
    <div className="mfs-panel mfs-fb-pop">
      {figured("ret", RETURN_FIGS.map((f) => (f.label === "Calendar year" ? calendarFig(fac?.built.run) : f)))}
      <Sub>Rank inside its category</Sub>
      {(["1y", "3y", "5y"] as const).map((p) => (
        <div key={p} className="mfs-rkrow"><span>{p.replace("y", " year")}</span>
          <Chips opts={RK_BANDS} sel={q.rk.filter((r) => r.startsWith(p + ":")).map((r) => r.slice(3))} onToggle={(b) => upd({ rk: toggleIn(q.rk, `${p}:${b}`) })} label={`Rank inside the category, ${p}`} /></div>))}
      <p className="fgx-note">Rank among funds of the same category and plan. Q1 is the top quarter.</p>
      <Sub>Track record</Sub>
      <CheckRow label="Has a 3-year return" count={fac?.tick.has_hist3 ?? null} checked={q.tick.includes("has_hist3")} onChange={() => upd({ tick: toggleIn(q.tick, "has_hist3") })} />
      <CheckRow label="Has a 5-year return" count={fac?.tick.has_hist5 ?? null} checked={q.tick.includes("has_hist5")} onChange={() => upd({ tick: toggleIn(q.tick, "has_hist5") })} />
      <p className="fgx-note">IDCW and Other options have no return figures by design: they drop out while a returns filter is set.</p>
    </div>);
  const row = (<>
    <FbDrop label="Fund type" value={q.subs.length ? `${typeName} · ${q.subs.length === 1 ? subLabel(q.subs[0]) : `${q.subs.length} sub-categories`}` : typeName} on={typeOn} wide>{typeBody}</FbDrop>
    <FbDrop label="Fund house" value={houseVal} on={houseOn} wide>{houseBody}</FbDrop>
    <MultiSeg label="Plan" opts={PLAN_OPTS} sel={q.plans} counts={fac?.plans} onToggle={tog("plans")} onAll={() => upd({ plans: [] })} />
    <MultiSeg label="Option" opts={OPTION_OPTS} sel={q.options} counts={fac?.options} onToggle={tog("options")} onAll={() => upd({ options: [] })} />
    <FbDrop label="Returns" value={returnsOn ? "On" : undefined} on={returnsOn} wide>{returnsBody}</FbDrop>
  </>);

  // ---------------------------------------------------------------- More filters: every other group, under the team's four headings (tasks #358, #372)
  const riskOn = nr(fieldsOf(RISK_FIGS)) + q.tick.filter((t) => TICK_FALL.some((o) => o.v === t)).length;
  const costOn = nr(fieldsOf(COST_FIGS)) + q.exit.length;
  const sizeOn = nr(["aum", "age", "aum_share", "na_chg"]) + q.aumbasis.length + q.aumrank.length + (q.launchFrom || q.launchTo ? 1 : 0);
  const portOn = nr([...fieldsOf(PORT_FIGS), "n_hold", "top10", "max_hold"]) + (q.sector ? 1 : 0) + (q.holds ? 1 : 0) + q.pfdate.length;
  const marketOn = nr(fieldsOf(MARKET_FIGS)) + q.cflow.length + q.cstreak.length + q.csize.length;
  const chkOn = (q.chk ? 1 : 0) + q.chkEach.length;
  const moreOn = scoreOn(q.sc) + statusOn(q) + riskOn + costOn + sizeOn + q.cap.length + q.style.length + q.mat.length + q.struct.length + portOn + q.tags.length + marketOn + chkOn;
  const more = (
    <div className="mfs-panel mfs-more740" ref={box}>
      {findBox}
      <div className="mfs-msec" role="group" aria-labelledby={`mfs-sec-short${sfx}`}>
      <p className="mfs-sec" id={`mfs-sec-short${sfx}`}>Quick shortlist</p>
      <FilterGroup id="score" icon="crown" title="FinLit Mutual Fund Score" active={scoreOn(q.sc)} meta={canScore ? undefined : <span className="mfs-soon-n"><Icon name="lock" /> Gold</span>} {...og("score")}>
        <ScoreFilters sc={q.sc} canScore={canScore} onSet={(f, lo, hi) => set((s) => withScore(s, f, lo, hi))} />
      </FilterGroup>
      </div>
      <div className="mfs-msec" role="group" aria-labelledby={`mfs-sec-start${sfx}`}>
      <p className="mfs-sec" id={`mfs-sec-start${sfx}`}>Start here · What and how</p>
      <FilterGroup id="status" title="Instrument and status" autoOpen={false} active={statusOn(q)} {...og("status")}>
        <p className="fgx-note">Plan and option are in the filter row above.</p>
        <Sub>Instrument</Sub>
        <Chips opts={INST_OPTS} sel={q.inst} counts={fac?.inst} onToggle={tog("inst")} label="Instrument" />
        <Sub>Status</Sub>
        {/* task #369: no status chosen ("All") lists both; one chosen narrows to it, the other one switches to it, and choosing it again goes back to All */}
        <Chips opts={STATUS_OPTS} sel={q.status === "both" ? [] : [q.status]} counts={fac?.status} label="Status" any={() => upd({ status: "both" })}
          onToggle={(v) => upd({ status: q.status === v ? "both" : (v as "active" | "stopped") })} />
        <Sub>Data freshness</Sub>
        <Chips opts={FRESH_OPTS} sel={q.fresh ? [q.fresh] : []} counts={fac?.fresh} onToggle={(v) => upd({ fresh: q.fresh === v ? "" : v })} label="Data freshness" />
        <Sub>Family view</Sub>
        <CheckRow label="One row per fund family (plans and options collapsed)" checked={q.family} onChange={() => upd({ family: !q.family })} />
      </FilterGroup>
      </div>
      <div className="mfs-msec" role="group" aria-labelledby={`mfs-sec-rrc${sfx}`}>
      <p className="mfs-sec" id={`mfs-sec-rrc${sfx}`}>Risk, returns and cost</p>
      <FilterGroup id="risk" title="Risk" active={riskOn} {...og("risk")}>
        <p className="fgx-hint">Figures to the end of last month.</p>
        {figured("risk", RISK_FIGS)}
        <Sub>Quick ticks</Sub>
        <Opts opts={TICK_FALL} sel={q.tick} counts={fac?.tick} onToggle={tog("tick")} label="Quick risk ticks" />
      </FilterGroup>
      <FilterGroup id="cost" title="Cost" active={costOn} {...og("cost")}>
        {figured("cost", COST_FIGS)}
        <Sub>Exit load</Sub>
        <p className="fgx-note">Read from the fund house's wording; about three in four funds have a readable text.</p>
        <Chips opts={EXIT_OPTS} sel={q.exit} counts={fac?.exit} onToggle={tog("exit")} label="Exit load" />
      </FilterGroup>
      </div>
      <div className="mfs-msec mfs-msec-wide" role="group" aria-labelledby={`mfs-sec-narrow${sfx}`}>
      <p className="mfs-sec" id={`mfs-sec-narrow${sfx}`}>Narrow down</p>
      <div className="mfs-mgrid">
      <FilterGroup id="size" title="Size and age" active={sizeOn} {...og("size")}>
        {rf("aum")}
        <Sub>Size basis</Sub>
        <Chips opts={BASIS_OPTS} sel={q.aumbasis} counts={fac?.aumbasis} onToggle={tog("aumbasis")} label="Size basis" />
        <Sub>Rank by size inside its category</Sub>
        <Chips opts={AUMRANK_OPTS} sel={q.aumrank} counts={fac?.aumrank} onToggle={tog("aumrank")} label="Rank by size inside the category" />
        <Sub>Share of its category's size</Sub>{rf("aum_share", true)}
        <Sub>Net assets, change over the stored month-ends</Sub>{rf("na_chg", true)}
        <Sub>Age</Sub>{rf("age", true)}
        <Sub>Launch date</Sub>
        <div className="mfs-dates" role="group" aria-label="Launch date range">
          <label>From<input type="date" value={q.launchFrom} max={q.launchTo || undefined} onChange={(e) => upd({ launchFrom: e.target.value })} /></label>
          <label>To<input type="date" value={q.launchTo} min={q.launchFrom || undefined} onChange={(e) => upd({ launchTo: e.target.value })} /></label>
        </div>
        <p className="fgx-note">A few schemes have no launch date from AMFI; they are left out while a date is set.</p>
      </FilterGroup>
      <FilterGroup id="cap" title="Cap size" active={q.cap.length} {...og("cap")}>
        <Chips opts={CAP_OPTS} sel={q.cap} counts={fac?.cap} onToggle={tog("cap")} label="Cap size" />
      </FilterGroup>
      <FilterGroup id="style" title="Investment style" active={q.style.length} {...og("style")}>
        <Chips opts={STYLE_OPTS} sel={q.style} counts={fac?.style} onToggle={tog("style")} label="Investment style" />
      </FilterGroup>
      <FilterGroup id="mat" title="Debt maturity band" active={q.mat.length} hint="The band SEBI sets for the category, not the fund's measured duration (which is not in our data)." {...og("mat")}>
        {q.group === "" || q.group === "debt"
          ? <Chips opts={MAT_OPTS} sel={q.mat} counts={fac?.mat} onToggle={tog("mat")} label="Debt maturity band of the category" />
          : <p className="fgx-note">Only debt funds have a maturity band. Choose All funds or Debt under Fund type to use it.</p>}
      </FilterGroup>
      <FilterGroup id="struct" title="Scheme structure" active={q.struct.length} {...og("struct")}>
        <Opts opts={STRUCT_OPTS} sel={q.struct} counts={fac?.struct} onToggle={tog("struct")} label="Scheme structure" />
      </FilterGroup>
      <FilterGroup id="portfolio" title="Portfolio" active={portOn} {...og("portfolio")}>
        <p className="fgx-hint">From each fund's latest monthly portfolio. {fac ? <>{nf(fac.portfolio.none ?? 0, 0)} {(fac.portfolio.none ?? 0) === 1 ? "fund" : "funds"} here {(fac.portfolio.none ?? 0) === 1 ? "has" : "have"} no figure and {(fac.portfolio.none ?? 0) === 1 ? "is" : "are"} counted as “no data”.</> : null}</p>
        <Sub>Asset split</Sub>
        {figured("port", PORT_FIGS)}
        <Sub>Number of holdings</Sub>{rf("n_hold", true)}
        <Sub>Top-10 concentration</Sub>{rf("top10", true)}
        <Sub>Largest single holding</Sub>{rf("max_hold", true)}
        <Sub>Industry exposure</Sub>
        <label className="mfs-sel"><span className="sr-only">Industry</span>
          <select value={q.sector} onChange={(e) => upd({ sector: e.target.value, sectorMin: e.target.value ? q.sectorMin || "10" : "" })}>
            <option value="">Any industry</option>
            {(fac?.sectors ?? []).map((s) => <option key={s.name} value={s.name}>{s.name} ({s.n})</option>)}
            {q.sector && !(fac?.sectors ?? []).some((s) => s.name === q.sector) && <option value={q.sector}>{q.sector}</option>}
          </select></label>
        {q.sector && <div className="mfs-mm"><span>at least</span><input className="mfs-box" inputMode="decimal" aria-label="Minimum share of net assets in the industry" value={q.sectorMin} onChange={(e) => upd({ sectorMin: e.target.value.replace(/[^0-9.]/g, "").slice(0, 5) })} /><span>% of net assets</span></div>}
        <Sub>Holds this stock</Sub>
        <SearchBox value={stock} onChange={(v) => setStock(v.toUpperCase())} placeholder="NSE symbol, e.g. RELIANCE" label="Find a stock held by funds" />
        {stock.trim().length >= 2 && stocks.data && (
          <ul className="fgx-list mfs-opts" aria-label="Stocks found">
            {stocks.data.items.map((s) => <li key={s.isin}><CheckRow label={s.symbol} count={s.families} checked={q.holds === s.symbol} onChange={() => { upd({ holds: q.holds === s.symbol ? "" : s.symbol }); setStock(""); }} /></li>)}
            {!stocks.data.items.length && <li className="fgx-none">No fund holds a stock that starts with “{stock}”.</li>}
          </ul>)}
        {q.holds && <p className="fgx-note">Showing funds that hold <b>{q.holds}</b> in their latest portfolio. <button type="button" className="fgx-link" onClick={() => upd({ holds: "" })}>Clear</button></p>}
        <Sub>Portfolio date</Sub>
        <Chips opts={PFDATE_OPTS} sel={q.pfdate} counts={fac?.portfolio} onToggle={tog("pfdate")} label="Portfolio date" />
      </FilterGroup>
      <FilterGroup id="tags" title="Theme, sector and strategy" active={q.tags.length} {...og("tags")}>
        <p className="fgx-hint">Tags come from the scheme name (and, for sector themes, from where the portfolio is invested). They are our own editable table, reviewed {fac ? "from time to time" : ""}; a fund can carry more than one.{fac && fac.built.rows > 0 && <> {nf(fac.built.tagged, 0)} funds carry a tag; {nf(fac.built.indexTagged, 0)} passive funds have an index name read from their name.</>}</p>
        {Object.keys(TAG_KIND_LABEL).map((kind) => {
          const rows = (tagsBy[kind] ?? []).filter((t) => t.n > 0 || q.tags.includes(t.tag));
          return rows.length ? (<div key={kind}><Sub>{TAG_KIND_LABEL[kind]}</Sub>
            <ul className="fgx-list mfs-opts" aria-label={TAG_KIND_LABEL[kind]}>{rows.map((t) => <li key={t.tag}><CheckRow label={t.label} count={t.n} checked={q.tags.includes(t.tag)} onChange={() => upd({ tags: toggleIn(q.tags, t.tag) })} /></li>)}</ul></div>) : null;
        })}
        {fac && !fac.tags.some((t) => t.n > 0) && <p className="fgx-note">No tagged fund in this result{fac.built.rows === 0 ? ": the nightly job that works tags out has not run yet" : ""}.</p>}
      </FilterGroup>
      <FilterGroup id="market" title="Category market view" active={marketOn} {...og("market")}>
        <p className="fgx-hint">What the fund's whole category is doing, from AMFI's monthly category report{fac?.built.flowMonth ? ` (${fmtMonth(fac.built.flowMonth.slice(0, 7))})` : ""}. It says nothing about the fund itself.</p>
        <Sub>Category net flow, last month</Sub>
        <Chips opts={CFLOW_OPTS} sel={q.cflow} counts={fac?.cflow} onToggle={tog("cflow")} label="Category net flow, last month" />
        <Sub>Inflow streak</Sub>
        <Chips opts={CSTREAK_OPTS} sel={q.cstreak} counts={fac?.cstreak} onToggle={tog("cstreak")} label="Category inflow streak" />
        <Sub>Category size</Sub>
        <Chips opts={CSIZE_OPTS} sel={q.csize} counts={fac?.csize} onToggle={tog("csize")} label="Category size" />
        {figured("mkt", MARKET_FIGS)}
        {/* task #367 (Chinmay, 24 Nov 2026): "Net flow of the categories in this result" left the filter list; the same bars stay in the result's own
            category market view ("Where the money is moving", pages/MfScreener.tsx), where they belong */}
      </FilterGroup>
      <FilterGroup id="checklist" title="FinLit checklist" active={chkOn} {...og("checklist")}>
        <p className="fgx-hint">Five plain checks against funds of the same category and plan. It sums up past figures; it is not a rating.</p>
        <Chips opts={[{ v: "5", label: "5 of 5" }, { v: "4", label: "4 or more" }, { v: "3", label: "3 or more" }]} sel={q.chk ? [q.chk] : []} counts={fac?.chk} onToggle={(v) => upd({ chk: q.chk === v ? "" : v })} label="Checks passed" />
        <Sub>Each check</Sub>
        <Opts opts={CHK_EACH} sel={q.chkEach} counts={fac?.chk_each} onToggle={tog("chkEach")} label="Each check" />
      </FilterGroup>
      </div></div>
      {/* task #368 (Chinmay, 24 Nov 2026): "Data quality and lists" (and its "Needs a data source" list) is off the filter list completely */}
    </div>);
  return { row, more, moreOn };
}

/** Task #740: Plan and Option in the filter row as /funds draws them (a segmented control, "All" last), each choice still a toggle of its own, as the
 *  panel's chips were: several can be on (Direct and Unspecified, say), "All" clears them. The count of each choice in the result is in its tooltip. */
function MultiSeg({ label, opts, sel, counts, onToggle, onAll }: { label: string; opts: Opt[]; sel: string[]; counts?: Record<string, number>; onToggle: (v: string) => void; onAll: () => void }) {
  const id = useId();
  const word = (o: Opt) => o.label.replace(/\s*\(.*\)$/, "");   // "IDCW (payout, reinvestment)" reads "IDCW"; the full name is in its tooltip
  return (
    <div className="fb-seg mfs-fb-seg">
      <span className="fb-sl" id={id}>{label}</span>
      <div className="seg" role="group" aria-labelledby={id}>
        {opts.map((o) => { const n = counts?.[o.v]; return (
          <button key={o.v} type="button" aria-pressed={sel.includes(o.v)} title={`${o.label}${n != null ? `: ${nf(n, 0)} in this result` : ""}`} onClick={() => onToggle(o.v)}>{word(o)}</button>); })}
        <button type="button" aria-pressed={sel.length === 0} onClick={onAll}>All</button>
      </div>
    </div>);
}

/** How many plan, option, instrument and status choices are on. Task #369: nothing is chosen on arrival, so it starts at 0 (it read "4 on" with the old defaults). */
export const planOn = (q: SQ) => q.plans.length + q.options.length + q.inst.length + (q.status === "both" ? 0 : 1) + (q.family ? 1 : 0) + (q.fresh ? 1 : 0);
/** Task #740: how many choices "Instrument and status" (under More filters) has on; Plan and Option are counted by the filter row's own controls. */
export const statusOn = (q: SQ) => q.inst.length + (q.status === "both" ? 0 : 1) + (q.family ? 1 : 0) + (q.fresh ? 1 : 0);
