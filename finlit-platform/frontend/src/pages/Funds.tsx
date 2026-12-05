// Mutual funds: the scheme list, one scheme's page and the side-by-side comparison. Data is AMFI's own NAV files (see backend/finlit/mf.py); the section is free.
// Information only: no ranking, no "best", no advice. Every page shows the source, the data date and the disclaimer.
import { useEffect, useMemo, useState } from "react";
import { Link, Navigate, useLocation, useNavigate, useParams, useSearchParams } from "react-router";
import { Icon } from "../lib/icons";
import { RowSkeleton, buttonClass } from "../components/ui";
import { useUI } from "../lib/ui";
import { visits } from "../lib/recentVisits";
import { useDocTitle } from "../lib/title";
import { dateIN, nf } from "../lib/format";
import {
  AUM_BUCKETS, CHECKS, PAGE_DEFAULTS, TRAY_MAX, catNames, categoryShort, compareUrl, effectiveQuery, etfAddress, navFull, navText, parseIds, parseQuery, pctText, queryToParams, readCols, rememberName, rowSortValue, subCats, tone, trayName,
  useFundCompare, useFundDetail, useFundFacts, useFundFilters, useFundList, useFundPortfolio, useHotList, useTray, writeCols,
  tabDefaults, type ColId, type FundDetail, type FundRow, type ListQuery, type RangeKey, type SortKey,
} from "../lib/mf";
import { keyLabel, selectionTitle, tabLabel } from "../lib/mfCategories";
import { ColumnPicker, Controls, Pager } from "../mf/Controls";
import { CategoryPicker, cardOn } from "../mf/Dashboard";
import { FundChart } from "../mf/FundChart";
import { FundTable } from "../mf/FundTable";
import { LoadingNotice, SortPills, SummaryCards } from "../mf/Summary";
import { summarise } from "../lib/mfSummary";
import { Fig, Foot, GTerm, planLabel } from "../mf/Bits";
import { FactsCard } from "../mf/Facts";
import { AumWatchPanel } from "../mf/AumWatch";
import { FundGlance, FundSectionNav } from "../mf/FundGlance";
import { ReturnsBlock } from "../mf/Returns";
import { PageHeader, type PageHeaderProps } from "../components/PageHeader";
import { HoldingsSection } from "../holdings";
import { FundScoreCard } from "../mf/ScoreCard";
import { MF_METHOD_URL, MF_SCORE_COMPLIANCE } from "../lib/mfScore";
import { useScores } from "../lib/mfScore";
import { overview } from "../lib/fundCompare492";
import { ChartCard, Hero, HowTo, Method, Overview, RANGE_BUTTONS, Schemes } from "../mf/compare492/Sections";
import { ScoreSection } from "../mf/compare492/Score";
import { DetailTable } from "../mf/compare492/Table";
import "../styles/fundcompare492.css";   // task #492: the compare page only (every rule under .fcx)
import { FundHeadToHead } from "./FundHeadToHead";
import { SimilarFunds } from "../mf/SimilarFunds";
import { FundOverlap } from "../mf/FundOverlap";   // task #491: Portfolio Overlap & Diversification, under the NAV chart
import "../styles/mf.css";
import "../styles/task354.css";   // task #354: the Hide filters outline
import "../styles/prism-card.css";   // the (i) beside Volatility (task #311)
import { InfoTip } from "../stock/PrismCardView";
import "../styles/etfvs.css";
import "../styles/mf341.css";   // task #341: the page refinement (after mf.css and etfvs.css)
import "../styles/task355.css";   // task #355: the folded Show filters handle
import "../styles/task363.css";   // task #363: the folded Show filters fits its words
import "../styles/task374.css";   // task #374: the Ready list caption in line with Columns
import "../styles/task376.css";   // task #376: How to read this table as a drop-down at the top; Reset filters beside Hide filters
import { ChartZoom } from "../components/ChartZoom";
import { useFundWishlist, useWishRows, WISH_MAX } from "../lib/fundWishlist";   // task #375: the Wishlist tab and the star on each scheme
import "../styles/task375.css";
import "../styles/task468.css";   // task #468: the six figures as one Fund Market Overview panel
import "../styles/task481.css";   // task #481: an empty list keeps its card and column names
import { displayName } from "../lib/displayName";   // task #542 (item 12): names from data in capitals, for display
/** Task #311 (developer file 21, fund page row 1): the formula is off the page; one plain sentence behind the (i). */
const VOL_TIP = "How much the NAV moves from day to day, shown as a yearly figure.";

/** Task #345 (23 Nov 2026, the team): on the list page "Fund industry trends" (it was a card under the categories) and "Import my funds" are the first two
 *  buttons, each with a gold edge and a crown; the Fund score screener card went too (the header's "Fund Screener" opens the same page). */
const GOLD_LEAD = (
  <>
    <Link className={buttonClass("secondary", "sm", "ph-lk ph-gold")} to="/funds/insights" title="Where the industry's money sits and moves, month by month: assets, net flows and folios by fund category."><Icon name="crown" className="ph-crown" />Fund industry trends <span aria-hidden="true">→</span></Link>
    <Link className={buttonClass("secondary", "sm", "ph-lk ph-gold")} to="/mf-portfolio?tab=import"><Icon name="crown" className="ph-crown" />Import my funds <span aria-hidden="true">→</span></Link>
  </>
);
const HEAD = (title: string, lead: string, stats?: PageHeaderProps["stats"], gold = false) => (
  <PageHeader wrap plan="free" title={title} description={lead} stats={stats} art="funds" links={[{ to: "/fund-score-screener", primary: true }, "/funds/compare", "/etfs"]}
    lead={gold ? GOLD_LEAD : undefined}
    actions={gold ? undefined : <Link className="btn" to="/mf-portfolio?tab=import">Import my funds <span aria-hidden="true">→</span></Link>} />
);
const Problem = ({ title, text, retry }: { title: string; text: string; retry?: () => void }) => (
  <div className="wrap state" role="alert"><h2>{title}</h2><p>{text}</p>{retry && <button className="btn" onClick={retry}>Try again</button>} <Link className="btn" to="/funds">Back to all schemes</Link></div>
);
/** Periods that live in the Risk area of a scheme's page only (never as list or compare columns). */
const OTHER_PERIODS: { k: "1m" | "6m" | "3y"; label: string }[] = [{ k: "1m", label: "1 month" }, { k: "6m", label: "6 months" }, { k: "3y", label: "3 years, per year" }];
const axisFmt = (v: number) => nf(v, Math.abs(v) >= 1000 ? 0 : Math.abs(v) >= 100 ? 1 : 2);

// ================================================================================================ list

/** How to read the category table: what each figure is, where it comes from, and the checklist's rules. */
/** Every active Growth fund on the page has NAV rows but no return at all: the long history has not been loaded yet (not "the funds are young"). */
function historyLoading(items: FundRow[]): boolean {
  const growth = items.filter((r) => r.active && r.optionClass === "Growth");
  return growth.length >= 5 && growth.every((r) => r.r1y == null && r.r3y == null && r.r5y == null && r.noReturns === "short");
}

/** Task #130 C-12: "How to read this table": the nine notes as nine short cards, each opening its full text with "Read more". */
function NoteCard({ title, short, children }: { title: string; short: React.ReactNode; children: React.ReactNode }) {
  return (
    <li className="mf-note-card">
      <h4>{title}</h4>
      <p>{short}</p>
      <details><summary>Read more</summary><div className="mf-note-full">{children}</div></details>
    </li>
  );
}

function Legend({ stopped, facts }: { stopped: number | null; facts?: { source?: string | null; excludedAmcs?: string[] | null } | null }) {
  // task #376: shown inside the "How to read this table" drop-down at the top of the page, whose summary is its heading (mf-howto-t)
  return (
    <section className="mf-legend" aria-labelledby="mf-howto-t">
      {/* task #341 (prompt section 15): the same nine cards and their full text, in three groups */}
      <div className="mf-note-groups">
        <section className="mf-note-group" aria-labelledby="mf-ng-1"><h3 className="mf-ng-h" id="mf-ng-1"><i aria-hidden="true">1</i>Understanding returns</h3>
        <ul className="mf-note-cards">
          <NoteCard title="Returns" short={<>1 year is the total change in NAV; 3 and 5 years are yearly rates. SIP returns assume the same amount invested at each month-end.</>}>
          <p><b>1 year</b> is the total change in NAV over the year; <b>3 years</b> and <b>5 years</b> are yearly rates (<GTerm id="cagr-compound-annual-growth-rate">CAGR</GTerm>), not totals.
            <b> SIP returns</b> are the yearly rate (XIRR) of putting the same amount in every month for the last 3 or 5 years: one instalment at the last NAV of each month, everything valued at the latest NAV. A scheme without a month-end NAV for every one of those months shows a dash.
            Returns are worked out for <GTerm id="growth-option">Growth</GTerm> options only (<GTerm id="idcw-income-distribution-cum-capital-withdrawal">IDCW</GTerm> payouts change the NAV); an IDCW row shows its same-plan Growth option's return with a small <b>G</b> after it, named on hover or tap. Compare <GTerm id="direct-plan">Direct</GTerm> with Direct and <GTerm id="regular-plan">Regular</GTerm> with Regular.</p>
        </NoteCard>
          <NoteCard title="Return and cost bands" short="Hover or tap a return or an expense ratio to see its band. Compare a fund with its own category.">
          <p><b>Return and cost bands.</b> The table shows figures only; hover or tap a return to see its band: for 1 year, Negative, 0–8%, 8–15% or Above 15%; for 3 and 5 years (yearly rates), Below 8%, 8–12%, 12–15% or Above 15%. For an expense ratio the band is Low, Moderate or High against the median of the same category and plan (20% or more under or over it).
            These are screening bands, not performance standards: equity, debt and hybrid funds need different yardsticks, so compare a fund with its own category. Funds younger than the period show a dash (hover or tap it: <b>Insufficient history</b>) rather than being left out. A fund's benchmark return is not shown yet because AMFI does not put it in the NAV files.</p>
        </NoteCard>
          <NoteCard title="ELSS" short="ELSS units are locked in for three years. The 80C tax deduction applies under the old tax regime only.">
          <p>ELSS: up to ₹1.5 lakh a year put into ELSS can be deducted under Section 80C in the old tax regime; at the 30% slab plus 4% cess that saves up to ₹46,800 of tax. The new tax regime has no 80C deduction. ELSS units are locked in for three years.</p>
        </NoteCard>
        </ul></section>
        <section className="mf-note-group" aria-labelledby="mf-ng-2"><h3 className="mf-ng-h" id="mf-ng-2"><i aria-hidden="true">2</i>Understanding Mutual Fund Scores</h3>
        <ul className="mf-note-cards">
          <NoteCard title="Mutual Fund Score" short="The fund's score, 0 to 100, from its NAV history, costs and holdings. It describes the past; it is not a forecast.">
          <p><b>Mutual Fund Score</b> (Gold) rates each fund from 0 to 100, with its label. {MF_SCORE_COMPLIANCE} <Link to={MF_METHOD_URL}>What the score means</Link>.</p>
        </NoteCard>
          <NoteCard title="The 5-check checklist" short="Five plain checks against funds of the same category and plan. Hover or tap the figure to see each check.">
          <p>Five plain checks, each against the active Growth options of the same category and plan:</p>
          <ol>{CHECKS.map((c) => <li key={c.key}><b>{c.label}</b>: {c.rule}.</li>)}</ol>
          <p>“3/5” means three checks passed out of five that could be worked out. A check counts only when the scheme has the figure and at least 3 schemes of its category have it too. It sums up past figures; it is not a rating, a ranking or a recommendation, and no star ratings are shown. A dash (—) anywhere means no figure; hover or tap it for the reason.</p>
        </NoteCard>
          <NoteCard title="Fund size bands" short="Very large, Large, Medium, Small and Very small, by assets under management. Size is not a measure of quality.">
          <div className="mf-bands">
            <p>The size band (hover or tap a fund size) is only a way to read scale: a very small fund can be young or niche, a very large one is harder to move quickly. Size is not a measure of quality.</p>
            <table><caption className="sr-only">Fund size bands in rupees crore</caption>
              <thead><tr><th scope="col">Fund size</th><th scope="col">Label</th></tr></thead>
              <tbody>{AUM_BUCKETS.map((b, i) => <tr key={b.label}><td>{b.range}</td><td><span className={"mf-size s" + (i + 1)}><i aria-hidden="true" />{b.label}</span></td></tr>)}</tbody></table>
          </div>
        </NoteCard>
        </ul></section>
        <section className="mf-note-group" aria-labelledby="mf-ng-3"><h3 className="mf-ng-h" id="mf-ng-3"><i aria-hidden="true">3</i>Fund data and methodology</h3>
        <ul className="mf-note-cards">
          <NoteCard title="Fund size and expense ratio" short="Fund size is assets under management from AMFI. Expense ratio is the plan's yearly cost from AMFI's TER file.">
          <p><b>Fund size</b> is AMFI's average assets under management for the latest quarter, all plans of the scheme together (where AMFI lists none, the fund house's month-end net assets; the tooltip says which). <b>Expense ratio</b> is the plan's own total expense ratio from AMFI's latest file, percent a year.</p>
        </NoteCard>
          <NoteCard title="Older schemes" short={stopped ? <>{stopped.toLocaleString("en-IN")} schemes on record have stopped publishing NAVs. They are listed too; choose Status “Still publishing” to leave them out.</> : <>Schemes that stopped publishing NAVs are listed too; choose Status “Still publishing” to leave them out.</>}>
          <p>A scheme that has stopped publishing NAVs (merged, wound up or closed) stays on record, and the list shows it with every other scheme, as no filter is chosen when the page opens. It carries a “Stopped publishing” tag and no returns, and with the list in fund size order it comes after the schemes still running. Choose Status “Still publishing” above the table to list only schemes still running, or “Stopped” to list only the others.</p>
        </NoteCard>
          <NoteCard title="Source" short="AMFI NAV and TER files. Some fund houses are not listed yet.">
          <p>Source: {facts?.source || "AMFI (Association of Mutual Funds in India), official NAV files"}; expense ratios from AMFI's TER file; fund size from AMFI's quarterly AUM report or the fund house's month-end portfolio file.</p>
          {facts?.excludedAmcs && facts.excludedAmcs.length > 0 && <p>Some fund houses are not listed here: {facts.excludedAmcs.join(", ")}.</p>}
        </NoteCard>
        </ul></section>
      </div>
    </section>
  );
}

/** Task #130 C-9: the dark bar under the table once a fund is ticked: the chosen names and "Compare N funds →" (2 to 4), which opens Fund compare. */
export function CompareBar({ tray, onClear, onOpen }: { tray: number[]; onClear: () => void; onOpen: () => void }) {
  if (!tray.length) return null;
  return (
    <div className="mf-cmpbar" role="region" aria-label="Funds chosen for comparison">
      <span className="mf-cmpbar-l">Compare</span>
      <ul className="mf-cmpbar-n">{tray.map((c) => <li key={c}>{trayName(c) ?? `Scheme ${c}`}</li>)}</ul>
      <span className="mf-cmpbar-sp" />
      {tray.length < 2 && <span className="mf-cmpbar-hint">Tick one more fund to compare.</span>}
      <button type="button" className="mf-cmpbar-clear" onClick={onClear}>Clear</button>
      <button type="button" className="btn primary mf-cmpbar-go" disabled={tray.length < 2} onClick={onOpen}>Compare {tray.length} fund{tray.length === 1 ? "" : "s"} →</button>
    </div>
  );
}

export function FundListPage() {
  const { toast, has } = useUI();
  const nav = useNavigate();
  const [sp, setSp] = useSearchParams();
  const q = useMemo(() => parseQuery(sp), [sp]);
  const canScore = has("gold");
  // with no chosen order: largest funds first. The server refuses the score order below Gold (an order would give the ranking away), so a shared link to it falls back to the same
  const eq = useMemo(() => { const e = effectiveQuery(q); return e.sort === "score" && !canScore ? { ...e, sort: "aum" as const, dir: "desc" as const } : e; }, [q, canScore]);
  const [text, setText] = useState(q.q);
  const [cols, setCols] = useState<ColId[]>(readCols);
  const [tray, toggle, clear] = useTray(true);
  const filt = useFundFilters();
  const subs = useMemo(() => (q.tab === "all" ? [] : subCats(filt.data?.categories, q.tab, q)), [filt.data, q]);
  const names = useMemo(() => (q.tab === "all" || q.cats === null ? null : filt.data ? catNames(filt.data.categories, q.tab, q.cats) : undefined), [filt.data, q.tab, q.cats]);
  const ready = q.view === "ready", wishing = q.view === "wish";
  const list = useFundList(eq, names, !ready && !wishing);
  const year = (filt.data?.dataDate || list.data?.dataDate || new Date().toISOString()).slice(0, 4);
  const chosen = q.tab === "all" ? [] : (q.cats ?? []).map(keyLabel).sort((a, b) => a.localeCompare(b));
  const title = `${selectionTitle(q.tab, chosen, q.cats === null)} mutual funds ${year}`;
  // task #352 (team, 23 Nov 2026): the heading is just "Mutual Funds"; the browser tab title keeps the chosen categories and the year for search results
  useDocTitle(title, "Compare all mutual funds in the chosen categories based on latest returns, historic returns, SIP returns, latest NAV, checklist and more. Information only.");

  const set = (patch: Partial<ListQuery>) => setSp(queryToParams({ ...q, page: 1, ...patch }), { replace: !("page" in patch) });
  useEffect(() => { if (text.trim() === q.q) return; const t = window.setTimeout(() => set({ q: text.trim() }), 350); return () => window.clearTimeout(t); }, [text]);   // eslint-disable-line react-hooks/exhaustive-deps
  useEffect(() => { setText(q.q); }, [q.q]);
  const onSort = (s: SortKey) => set(eq.sort === s ? { sort: s, dir: eq.dir === "asc" ? "desc" : "asc" } : { sort: s, dir: s === "name" || s === "amc" || s === "category" ? "asc" : "desc" });
  // Task #130 C-9: up to 4 funds; a fifth replaces the oldest. The names on the compare bar come from the rows they were ticked on.
  const pick = (code: number, name?: string) => { if (name) rememberName(code, name); const replacing = tray.length >= TRAY_MAX && !tray.includes(code); toggle(code); if (replacing) toast(`Up to ${TRAY_MAX} funds at a time: the first one chosen was replaced.`); };
  // Task #130 C-4: "See these funds by Mutual Fund Score" switches the tab and sub-category below to that category, orders it by Mutual Fund Score and scrolls to the list.
  const showByScore = (c: { tab: ListQuery["tab"]; key: string }) => {
    set({ tab: c.tab, cats: [c.key], view: "", ...(canScore ? { sort: "score" as SortKey, dir: "desc" as const } : {}) });
    requestAnimationFrame(() => document.getElementById("mf-list")?.scrollIntoView({ behavior: "smooth", block: "start" }));
  };
  const hot = useHotList(ready);
  // task #375: the member's wishlist (mutual funds and ETFs, by scheme code) and the star's messages
  const wish = useFundWishlist();
  const wishRows = useWishRows(wish.codes, wishing);
  const onWish = (code: number, name: string) => {
    const r = wish.toggle(code);
    toast(r === "added" ? `${name} is in your wishlist (Wishlist tab).` : r === "removed" ? `${name} is out of your wishlist.`
      : r === "full" ? `Your wishlist keeps up to ${WISH_MAX} schemes. Remove one to add another.` : "Sign in to keep a wishlist: it is free, and it follows you to every device.");
  };
  const wishProp = { has: wish.has, toggle: onWish };
  // task #481 ("the column is missing out here the borders are missing"): an empty list keeps the table's card, its Columns button and its column
  // names, and says why it is empty under the head, instead of a loose box with a faint dashed edge and no columns
  const emptyTable = (words: React.ReactNode, tq: typeof q) => (
    <div className="card mf-tablecard mf-tableempty">
      <div className="mf-tbar"><ColumnPicker cols={cols} onChange={(c) => { setCols(c); writeCols(c); }} /></div>
      <FundTable rows={[]} cols={cols} q={tq} onSort={onSort} picked={tray} onPick={pick} wish={wishProp} empty={words} />
    </div>);
  useEffect(() => { if (wish.failed) toast("Your wishlist could not be saved just now. Please try again."); }, [wish.failed]);   // eslint-disable-line react-hooks/exhaustive-deps
  // task #347: the filter panel's open or folded state, remembered in this browser; with nothing saved it starts open on a desktop and folded on a phone
  // (where it would sit above the list and push it down)
  const [fOpen, setFOpen] = useState(() => { let v: string | null = null; try { v = localStorage.getItem("finlit-mf-filters"); } catch { /* */ }
    return v ? v !== "closed" : !(typeof window !== "undefined" && window.matchMedia?.("(max-width: 760px)").matches); });
  const setF = (v: boolean) => { setFOpen(v); try { localStorage.setItem("finlit-mf-filters", v ? "open" : "closed"); } catch { /* private window: not remembered */ } };
  // task #376: the filters are at their start when nothing differs from the page's defaults (the address carries only what differs)
  //   the order, the page size and the Chosen/Ready view are not filters: they stay as they are
  const keep = { view: q.view, sort: q.sort, dir: q.dir, size: q.size };
  const atStart = queryToParams({ ...q, page: 1, view: "", sort: "", dir: "asc", size: 50 }).toString() === "" && !text.trim();
  const resetAll = () => { setText(""); setSp(queryToParams({ ...PAGE_DEFAULTS, ...keep }), { replace: false }); };
  const none = q.tab !== "all" && q.cats !== null && q.cats.length === 0;
  const d = ready || wishing || none ? undefined : list.data;
  const hotRows = useMemo(() => {
    const rows = hot.data?.items || [];
    if (!q.sort) return rows;
    const key = q.sort, sgn = q.dir === "desc" ? -1 : 1;
    return [...rows].sort((a, b) => { const x = rowSortValue(a, key), y = rowSortValue(b, key); return x == null ? 1 : y == null ? -1 : (x < y ? -1 : x > y ? 1 : 0) * sgn; });
  }, [hot.data, q.sort, q.dir]);
  const wishSorted = useMemo(() => {   // task #375: the kept order (newest first) unless a column is sorted
    const rows = wishRows.data?.items || [];
    if (!q.sort) return rows;
    const key = q.sort, sgn = q.dir === "desc" ? -1 : 1;
    return [...rows].sort((a, b) => { const x = rowSortValue(a, key), y = rowSortValue(b, key); return x == null ? 1 : y == null ? -1 : (x < y ? -1 : x > y ? 1 : 0) * sgn; });
  }, [wishRows.data, q.sort, q.dir]);
  const facts = (ready ? hot.data : wishing ? wishRows.data : d) || filt.data;
  const t = filt.data?.totals;
  // Task #468: the "Fund Market Overview" panel carries the count line on its right ("14,010 schemes • NAVs up to …"); the publishing / stopped split
  // and the Status filter note move into its (i), so nothing the old line said is lost.
  const overview = !ready && !wishing && !none && !!d && d.total > 0 && summarise(d.items).n > 0;
  const ovMeta = d ? <>{d.total.toLocaleString("en-IN")} scheme{d.total === 1 ? "" : "s"}{q.tab === "all" ? (q.plan === "" && q.option === "All" ? ", every plan and option" : "") : " in the chosen categories"}
    {facts?.dataDate && <> • NAVs up to {dateIN(facts.dataDate)}</>}</> : null;
  const ovAbout = [
    d && t && q.tab === "all" && !q.status && d.total === t.schemes ? `Of the ${t.schemes.toLocaleString("en-IN")} schemes, ${t.active.toLocaleString("en-IN")} are still publishing a NAV and ${(t.schemes - t.active).toLocaleString("en-IN")} have stopped.` : "",
    t && q.tab === "all" && q.status === "active" ? `${(t.schemes - t.active).toLocaleString("en-IN")} schemes that stopped publishing are left out by the Status filter.` : "",
    facts?.dataDate ? `NAVs are AMFI's, up to ${dateIN(facts.dataDate)}.` : "",
  ].filter(Boolean).join(" ");

  return (
    <>
      {HEAD("Mutual Funds", "Funds in your chosen categories by returns, SIP returns, latest NAV, checklist and more.", [{ icon: "layers", value: t ? t.active.toLocaleString("en-IN") : null, label: "Active schemes" }, { icon: "line", value: t ? t.withHistory.toLocaleString("en-IN") : null, label: "With return history" }], true)}
      <div className="wrap mf mf-list">
        {/* Task #347 (23 Nov 2026, the team): the categories and the filters are one filter panel on the left of the table, "Hide filters" folds it to a
            narrow "Show filters" handle in the same place (never on the table), and it has the search box at the top. The choice is remembered here. */}
        {/* Task #376 (team, 24 Nov 2026): "How to read this table" is a drop-down, closed at first, at the top of the page above the filters and the table
            (where the team's arrow points); it was a long open section under the table. */}
        <details className="mf-howto">
          <summary><span className="mf-howto-tx"><b id="mf-howto-t">How to read this table</b><small>What each column means and where the figures come from</small></span>
            <span className="mf-howto-show" aria-hidden="true"><span className="mf-howto-s">Show</span><span className="mf-howto-h">Hide</span><i className="mf-howto-chev" /></span></summary>
          <Legend stopped={t ? t.schemes - t.active : null} facts={facts} />
        </details>
        <div className={"mf-layout" + (fOpen ? "" : " closed")}>
          <aside className="mf-side" aria-label="Filters">
            {fOpen ? (<>
              <div className="mf-side-h"><h2>Filters</h2>
                {/* task #376: Reset filters beside Hide filters, the pair the same size; it goes back to the page's start (every scheme, no filter) */}
                <span className="mf-side-acts">
                  <button type="button" className="btn sm mf-resetf" disabled={atStart} title={atStart ? "No filter is set" : "Clear every filter and the search"} onClick={resetAll}>Reset filters</button>
                  <button type="button" className="btn sm mf-hidef" aria-expanded="true" aria-controls="mf-side-b" onClick={() => setF(false)}>Hide filters</button></span></div>
              <div id="mf-side-b" className="mf-side-b">
                <Controls part="search" q={q} text={text} onText={setText} set={set} filters={filt.data} loading={list.isFetching} />
        <CategoryPicker side q={q} subs={subs} loading={filt.isLoading} onTab={(tab) => set({ tab, cats: null, ...tabDefaults(tab) })} onCats={(cats) => set({ cats })}
          frequent={{ onPick: (c) => set(cardOn(q, c) ? { cats: null, view: "" } : { tab: c.tab, cats: [c.key], view: "" }), onScore: showByScore }} />{/* task #344: the six frequently visited categories in the box (was "Six categories most people start with"); task #340: pressed again clears */}
                <Controls part="rest" q={q} text={text} onText={setText} set={set} filters={filt.data} loading={list.isFetching} />
              </div></>)
              : <button type="button" className="mf-showf" aria-expanded="false" aria-controls="mf-side-b" onClick={() => setF(true)}><Icon name="panel" /><span>Show filters</span></button>}
          </aside>
          <div className="mf-main">
        <div className="mf-bar" id="mf-list">
          <div className="seg" role="group" aria-label="Which schemes to show">
            <button aria-pressed={!ready && !wishing} onClick={() => set({ view: "" })}>Chosen categories</button>
            <button aria-pressed={ready} onClick={() => set({ view: "ready" })}>Ready list ({hot.data?.items.length ?? 100})</button>
            <button aria-pressed={wishing} onClick={() => set({ view: "wish" })}><svg className="mf-wish-ic" viewBox="0 0 24 24" aria-hidden="true"><path d="M12 3.6l2.6 5.3 5.8.8-4.2 4.1 1 5.8L12 16.9l-5.2 2.7 1-5.8-4.2-4.1 5.8-.8z" /></svg>Wishlist{wish.signedIn ? ` (${wish.codes.length})` : ""}</button>
          </div>
          <p className={"mf-count" + (overview ? " mf-count468" : "")} role="status" aria-live="polite">{/* task #468: while the overview panel shows, its header carries this line; it stays here for screen readers */}
            {wishing ? (!wish.signedIn ? "Your wishlist: the mutual funds and ETFs you keep, for a signed-in member." : wish.loading ? "Loading your wishlist…"
              : <>Your wishlist: <b>{wish.codes.length}</b> scheme{wish.codes.length === 1 ? "" : "s"} you keep (mutual funds and ETFs), newest first. Press the star on any scheme to add or remove it.</>)
              : ready ? (hot.data ? <>The <b>{hot.data.items.length}</b> schemes kept ready for instant opening, from every category.</> : "Loading…")
              : none ? "No category ticked."
                : d ? <>Showing <b>{d.total.toLocaleString("en-IN")}</b> scheme{d.total === 1 ? "" : "s"}{q.tab === "all" ? (q.plan === "" && q.option === "All" ? " · every plan and option" : "") : " in the chosen categories"}{d.total === 0 ? " (none match)" : ""}</> : "Loading schemes…"}
            {/* task #369: every scheme is listed on arrival; on "All funds" with no plan, option or status chosen the two parts add up to the total shown */}
            {!ready && !wishing && d && t && q.tab === "all" && !q.status && d.total === t.schemes &&
              <span className="faint"> ({t.active.toLocaleString("en-IN")} still publishing a NAV, {(t.schemes - t.active).toLocaleString("en-IN")} stopped)</span>}
            {!ready && !wishing && t && q.tab === "all" && q.status === "active" && <span className="faint"> · {(t.schemes - t.active).toLocaleString("en-IN")} schemes that stopped publishing are left out by the Status filter</span>}
            {facts?.dataDate && <span className="faint"> · NAVs up to {dateIN(facts.dataDate)}</span>}
          </p>
        </div>

        {wishing ? (
          !wish.signedIn ? <div className="pm-empty mf-empty mf-wishempty"><b>Keep the funds you follow in one place.</b><p>Sign in to add any mutual fund or ETF to your wishlist with the star beside its name. It is free, and it is kept with your account, on every device.</p>
            <Link className="btn primary" to={`/login?next=${encodeURIComponent("/funds?view=wish")}`}>Sign in</Link> <Link className="btn" to={`/login?mode=signup&next=${encodeURIComponent("/funds?view=wish")}`}>Create a free account</Link></div>
          : wish.loading || (wish.codes.length > 0 && !wishRows.data && !wishRows.isError) ? <RowSkeleton label="Loading the funds on your wishlist…" rows={5} rowHeight={44} />
          : wish.codes.length === 0 ? emptyTable(<div className="mf-empty mf-wishempty"><b>Your wishlist is empty.</b><p>Press the star beside any scheme in “Chosen categories” or the “Ready list”, or on a fund's own page, to keep it here. Mutual funds and ETFs both go in.</p>
            <button className="btn" onClick={() => set({ view: "" })}>Browse the schemes</button></div>, q)
          : wishRows.isError ? <Problem title="Your wishlist could not be shown right now" text="It is saved; please try again in a moment." retry={() => wishRows.refetch()} />
          : (
            <div className="card mf-tablecard">
              <div className="mf-tbar"><ColumnPicker cols={cols} onChange={(c) => { setCols(c); writeCols(c); }} /></div>
              {wishSorted.length < wish.codes.length && <p className="faint mf-fine mf-pad">{wish.codes.length - wishSorted.length} kept scheme{wish.codes.length - wishSorted.length === 1 ? " is" : "s are"} no longer in AMFI's list and cannot be shown.</p>}
              <FundTable rows={wishSorted} cols={cols} q={q} onSort={onSort} picked={tray} onPick={pick} peers={wishRows.data?.peers} wish={wishProp} />
              <CompareBar tray={tray} onClear={clear} onOpen={() => nav(compareUrl(tray))} />
            </div>)
        ) : ready ? (
          !hot.data ? <RowSkeleton label="Loading the ready list of schemes…" rows={9} rowHeight={44} /> : (
            <div className="card mf-tablecard">
              <div className="mf-tbar">{/* task #346: the Columns button inside the table, beside its enlarge button */}<ColumnPicker cols={cols} onChange={(c) => { setCols(c); writeCols(c); }} /></div>
              <p className="faint mf-fine mf-tbar-cap">{hot.data.basis}</p>{/* task #374: on the same line as Columns and the enlarge button */}
              <FundTable rows={hotRows} cols={cols} q={q} onSort={onSort} picked={tray} onPick={pick} wish={wishProp} />
              <CompareBar tray={tray} onClear={clear} onOpen={() => nav(compareUrl(tray))} />
            </div>)
        ) : none ? (
          emptyTable(<div className="mf-empty"><b>Tick at least one category.</b><p>Use the tick boxes above, “Select All”, or one of the cards.</p>
            <button className="btn" onClick={() => set({ cats: null })}>Tick every {tabLabel(q.tab).toLowerCase()} category</button></div>, eq)
        ) : list.isError && !d ? <Problem title="The scheme list is unavailable right now" text="Please try again in a moment." retry={() => list.refetch()} /> : !d ? (
          <RowSkeleton label="Loading the schemes, with their latest NAV and returns…" rows={9} rowHeight={44} />   /* task #542 (M25): rows with the message inside, not an empty table box */
        ) : d.total === 0 ? (
          emptyTable(<div className="mf-empty"><b>No schemes match.</b><p>Try fewer filters or a shorter search. Spaces and small typos do not matter.{q.tab !== "all" && " The search covers the chosen categories only."}</p>
            {q.tab !== "all" && q.q && <button className="btn primary" onClick={() => set({ tab: "all", cats: null, ...tabDefaults("all") })}>Search every category</button>}{" "}
            <button className="btn" onClick={() => { setText(""); setSp(new URLSearchParams(), { replace: true }); }}>Clear search and filters</button></div>, eq)
        ) : (
          <>
          <SummaryCards items={d.items} total={d.total} plan={q.plan} scope={q.tab === "all" ? "across all categories" : "in the chosen categories"} meta={ovMeta} about={ovAbout} />
          {summarise(d.items).extrasLoading && <LoadingNotice />}
          {historyLoading(d.items) && <p className="mf-note" role="status"><Icon name="info" /><span><b>Return history is still loading.</b> None of the funds on this page has its 1, 3 or 5 year return yet because the NAV history from AMFI is loaded one fund house at a time. The figures appear as each house finishes; nothing here is missing for good.</span></p>}
          <SortPills q={eq} onSort={(sort, dir) => set({ sort: sort as SortKey, dir })} />
          <div className="card mf-tablecard">
            <div className="mf-tbar">{/* task #346: the Columns button inside the table, beside its enlarge button */}<ColumnPicker cols={cols} onChange={(c) => { setCols(c); writeCols(c); }} /></div>
            <FundTable rows={d.items} cols={cols} q={eq} onSort={onSort} picked={tray} onPick={pick} peers={d.peers} wish={wishProp} />
            <CompareBar tray={tray} onClear={clear} onOpen={() => nav(compareUrl(tray))} />
            <Pager q={q} pages={d.pages} total={d.total} onPage={(p) => { set({ page: p }); window.scrollTo({ top: 0 }); }} onSize={(n) => set({ size: n })} />
          </div>
          </>
        )}
          </div>
        </div>
        <Foot facts={facts} fold />{/* task #377: the box named Disclaimer, a drop-down closed at first */}
      </div>


    </>
  );
}

// ================================================================================================ one scheme

function Risk({ d }: { d: FundDetail }) {
  const { vol1y, vol3y, maxDrawdown: m } = d.risk;
  return (
    <div className="card mf-card">
      <div className="card-h"><h3><span className="ci"><Icon name="gauge" /></span>Risk, from the NAV history</h3></div>
      <div className="mf-risk">
        <div><span className="label"><GTerm id="volatility">Volatility</GTerm> · 1 year<InfoTip text={VOL_TIP} /></span><b>{vol1y.value == null ? <Fig v={null} why={vol1y.why} /> : pctText(vol1y.value, 2, false)}</b>
          <p className="muted">{vol1y.value == null ? vol1y.why : "How much the NAV swings, as a yearly figure. A fund at 14% typically moves about 14% either side of its average yearly path; one at 1% barely moves. It says how bumpy the ride was, not which way the NAV went."}</p></div>
        <div><span className="label"><GTerm id="volatility">Volatility</GTerm> · 3 years<InfoTip text={VOL_TIP} /></span><b>{vol3y.value == null ? <Fig v={null} why={vol3y.why} /> : pctText(vol3y.value, 2, false)}</b>
          <p className="muted">{vol3y.value == null ? vol3y.why : "The same measure over three years, so one calm or wild year counts for less."}</p></div>
        <div><span className="label"><GTerm id="drawdown">Largest fall</GTerm> (maximum drawdown)</span><b>{m.value == null ? <Fig v={null} why={m.why} /> : <span className={tone(m.value)}>{pctText(m.value, 2, false)}</span>}</b>
          <p className="muted">{m.value == null ? m.why : m.peak && m.trough && m.value < 0 ? `The deepest fall from a NAV high (${dateIN(m.peak)}) to a later low (${dateIN(m.trough)}) since ${dateIN(m.since || m.peak)}. It shows how deep the worst stretch was, not what comes next.` : "The NAV never fell below an earlier high in the history on file."}</p></div>
      </div>
      <h4 className="mf-h4">Other periods</h4>
      <ul className="mf-other">{OTHER_PERIODS.map(({ k, label }) => { const r = d.returns[k]; return (
        <li key={k}><span>{label}</span><b><Fig v={r.value} why={r.why} /></b><small className="muted">{r.value == null ? r.why : r.kind === "cagr" ? "per year" : "total change"}</small></li>); })}</ul>
    </div>
  );
}

// AMFI's NAV history starts on 1 April 2006 (task #162 keeps all of it): a series that starts later began with the fund's launch; one that starts then
// only reaches back as far as AMFI's file, so "since launch" would not be true.
export const maxLabel = (first?: string) => (first && first > "2006-04-15" ? "Since launch" : "Since 2006");

function NavChart({ d }: { d: FundDetail }) {
  const keys = (["1M", "6M", "1Y", "3Y", "5Y", "10Y", "MAX"] as RangeKey[]).filter((k) => d.series[k]);
  const [range, setRange] = useState<RangeKey>(keys.includes("1Y") ? "1Y" : keys[keys.length - 1]);
  if (!keys.length) return <div className="card mf-card"><div className="card-h"><h3><span className="ci"><Icon name="line" /></span>NAV chart</h3></div><p className="muted mf-pad">{d.returnsNote || d.history.note || "No NAV history is loaded for this scheme yet."}</p></div>;
  const p = d.series[keys.includes(range) ? range : keys[0]]!;
  const change = (p.v[p.v.length - 1] / p.v[0] - 1) * 100;
  return (
    <div className="card mf-card">
      <ChartZoom label="NAV chart" className="cz-r">
      <div className="card-h"><h3><span className="ci"><Icon name="line" /></span>NAV chart</h3>
        <div className="seg" role="group" aria-label="Chart range">{keys.map((k) => <button key={k} aria-pressed={k === range} onClick={() => setRange(k)}>{k === "MAX" ? maxLabel(d.series.MAX?.t[0]) : k}</button>)}</div></div>
      <FundChart series={[{ key: String(d.code), label: d.name, t: p.t, v: p.v }]} format={axisFmt} label={`NAV of ${d.name}, ${range === "MAX" ? "since the first NAV on file" : "last " + range}`} />
      <p className="faint mf-fine">Total change over this range: <b className={tone(change)}>{pctText(change)}</b> (NAV of {dateIN(p.t[0])} to NAV of {dateIN(p.t[p.t.length - 1])}).
        The chart shows NAV in rupees; the line is thinned to at most a few hundred points for long periods.</p>
      </ChartZoom>
    </div>
  );
}

export function FundDetailPage() {
  const { id = "" } = useParams();
  const code = /^\d{1,7}$/.test(id) ? Number(id) : 0;
  const { data: d, isLoading, error, refetch } = useFundDetail(code);
  const nav = useNavigate();
  const loc = useLocation();
  const { toast } = useUI();
  const [tray, toggle] = useTray();
  const facts = useFundFacts(code), portfolio = useFundPortfolio(code);
  const wish = useFundWishlist();   // task #375: add this scheme (a mutual fund or an ETF) to the wishlist on the Mutual Funds page
  useDocTitle(d ? displayName(d.name) : "Mutual fund", d ? `${displayName(d.name)}: NAV, returns and risk from AMFI data. Information only.` : undefined);
  useEffect(() => { if (d?.code && !d.etfSymbol) visits.add({ k: "mf", id: String(d.code), name: d.name.replace(/\s*[-–(]\s*(direct|regular)\b.*$/i, ""), sub: d.amc }); }, [d?.code]); // eslint-disable-line react-hooks/exhaustive-deps

  if (d?.etfSymbol) return <Navigate replace to={etfAddress(d.etfSymbol, loc.search, loc.hash)} />;   // task #542 (item 14): an ETF has one page
  if (!code || (error && (error as { status?: number }).status === 404)) return <><div className="wrap state" role="alert"><h2>We could not find this scheme</h2><p>No mutual fund scheme has the code “{id}”.</p><Link className="btn primary" to="/funds">Search all schemes</Link></div></>;
  if (error && !d) return <Problem title="This scheme is unavailable right now" text="Please try again in a moment." retry={() => refetch()} />;
  if (isLoading || !d) return <div className="wrap mf" aria-busy="true"><div className="skeleton" style={{ height: 140, marginTop: 28 }} /><div className="skeleton" style={{ height: 320, marginTop: 16 }} /></div>;

  const inTray = tray.includes(d.code);
  const ch = d.change;
  return (
    <div className="wrap mf mf-detail">
      <p className="mf-back"><Link to="/funds">← All mutual fund schemes</Link></p>
      <header className="mf-head">
        <div>
          <span className="eyebrow">{d.categoryGroup}</span>
          <h1 className="ui-title">{displayName(d.name)}</h1>
          <ul className="mf-chips" aria-label="About this scheme">
            <li><Link className="chip gold" to={`/funds?amc=${encodeURIComponent(d.amc)}`}>{d.amc}</Link></li>
            <li><Link className="chip ghost" to={`/funds?category=${encodeURIComponent(d.category)}`}>{categoryShort(d.category)}</Link></li>
            <li><GTerm box="chip ghost" id={d.plan === "Regular" ? "regular-plan" : "direct-plan"}>{d.plan === "Unspecified" ? planLabel(d.plan, d.category) : d.plan + " plan"}</GTerm></li>
            <li><GTerm box="chip ghost" id={d.optionClass === "IDCW" ? "idcw-income-distribution-cum-capital-withdrawal" : "growth-option"}>{d.option}</GTerm></li>
            <li><GTerm box="chip ghost" id="open-ended-and-closed-ended-funds">{d.schemeType}</GTerm></li>
          </ul>
          <p className="faint mf-ids">{d.isin ? <><GTerm id="isin">ISIN</GTerm> {d.isin} · </> : null}AMFI scheme code {d.code}{d.isinReinvest ? <> · reinvestment ISIN {d.isinReinvest}</> : null}</p>
        </div>
        <div className="mf-navbox card">
          <span className="label"><GTerm id="net-asset-value-nav">NAV</GTerm> · {d.navDate ? dateIN(d.navDate) : "no date"}</span>
          <b className="mf-nav" title={navFull(d.nav)}>{navText(d.nav)}</b>
          {ch ? <span className={"mf-chg " + tone(ch.pct)}>{ch.abs > 0 ? "+" : ch.abs < 0 ? "−" : ""}₹{nf(Math.abs(ch.abs), 4)} ({pctText(ch.pct)}) <small className="muted">vs NAV of {ch.since ? dateIN(ch.since) : "the previous day"}</small></span>
            : <span className="muted">Previous NAV not on file yet, so no day change is shown.</span>}
          <div className="mf-acts">
            <button className={"btn" + (inTray ? " on" : "")} aria-pressed={inTray} onClick={() => { if (!toggle(d.code)) toast(`You can compare up to ${TRAY_MAX} schemes at a time.`); }}><Icon name="compare" />{inTray ? "Chosen to compare" : "Add to compare"}</button>
            {tray.length >= 2 && <button className="btn primary" onClick={() => nav(compareUrl(tray))}>Compare {tray.length}</button>}
            <button className={"btn mf-wishbtn" + (wish.has(d.code) ? " on" : "")} aria-pressed={wish.has(d.code)} onClick={() => {
              const r = wish.toggle(d.code);
              toast(r === "added" ? "In your wishlist: see it under Mutual Funds, Wishlist." : r === "removed" ? "Out of your wishlist." : r === "full" ? `Your wishlist keeps up to ${WISH_MAX} schemes. Remove one to add another.` : "Sign in to keep a wishlist: it is free, and it follows you to every device.");
            }}><Icon name="star" />{wish.has(d.code) ? "In your wishlist" : "Add to wishlist"}</button>
            {wish.has(d.code) && <Link className="mf-wishlink" to="/funds?view=wish">Open wishlist →</Link>}
          </div>
        </div>
      </header>
      <FundGlance d={d} facts={facts.data} factsLoading={facts.isLoading} />
      <AumWatchPanel code={d.code} />   {/* task #497: an unusual AUM move is shown directly on the report */}
      <FundSectionNav present={["fd-returns", "fd-score", "fd-chart", "fd-facts", "fd-risk", "fd-holdings", "fd-plans", "fd-about"]} />

      {!d.active && <p className="mf-note warn" role="note"><Icon name="alert" /><span>This scheme has stopped publishing NAVs{d.navDate ? `; its last NAV is dated ${dateIN(d.navDate)}` : ""}. Matured, merged and closed schemes stay in AMFI's file.</span></p>}
      {d.history.source === "mirror" && <p className="mf-note" role="note"><Icon name="info" /><span>{d.history.note}. AMFI's own history for this scheme is not loaded yet; the mirror's newest NAV was checked against AMFI's.</span></p>}

      {d.optionClass !== "Growth" && (() => {
        const g = d.family.find((f) => f.optionClass === "Growth" && f.plan === d.plan && f.active) || d.family.find((f) => f.optionClass === "Growth" && f.active);
        return g ? <p className="mf-note" role="note"><Icon name="info" /><span>Returns are shown for the Growth option of this fund: <Link to={`/funds/${g.code}`}>{g.name}</Link>.</span></p> : null;
      })()}
      <div id="fd-returns" className="fd-anchor"><ReturnsBlock d={d} /></div>
      <div id="fd-score" className="fd-anchor"><FundScoreCard code={d.code} /></div>
      <div id="fd-chart" className="fd-anchor"><NavChart key={d.code} d={d} /></div>
      <div className="mf-grid">
        <div id="fd-facts" className="fd-anchor"><FactsCard facts={facts.data} loading={facts.isLoading} failed={facts.isError} /></div>
        <div id="fd-risk" className="fd-anchor"><Risk d={d} /></div>
      </div>
      <div id="fd-holdings" className="fd-anchor"><HoldingsSection portfolio={portfolio.data} title="What it invests in" unit="fund" layout="bars" fundPage /></div>

      {/* task #473: other plans of this fund (Same AMC) and comparable funds of other houses (Different AMC), five rows and a link to the full list */}
      <SimilarFunds d={d} />

      <div className="mf-grid">
        <div className="card mf-card fd-anchor" id="fd-about">
          <div className="card-h"><h3><span className="ci"><Icon name="notes" /></span>About the data</h3></div>
          <ul className="mf-facts">
            <li><span>NAV history on file</span><b>{d.history.points ? `${d.history.points.toLocaleString("en-IN")} daily NAVs, ${dateIN(d.history.from!)} to ${dateIN(d.history.to!)}` : "None yet"}</b></li>
            <li><span>History source</span><b>{d.history.source === "amfi" ? "AMFI's official NAV history" : d.history.source === "mirror" ? "Third-party mirror of AMFI data (api.mfapi.in)" : "—"}</b></li>
            <li><span>Latest NAV source</span><b>AMFI NAVAll file</b></li>
          </ul>
        </div>
      </div>
      <Foot facts={d} history={d.history} nav={d.navDate} />
    </div>
  );
}

// ================================================================================================ compare

/** /funds/compare: the head-to-head Fund Compare by default; the 2 to 4 scheme compare when the address has ?ids= (also empty, from its link). */
export function FundComparePage() {
  const [sp] = useSearchParams();
  return sp.has("ids") ? <FundMultiCompare /> : <FundHeadToHead />;
}

/** Task #492 (the team's redesign brief, 3 Dec 2026): hero, how to use, the schemes, an overview of what stands out, the Mutual Fund Score, the ₹100 chart,
 *  task #491's portfolio overlap, the grouped table, then methodology and questions. The figures are /api/mf/compare's, /api/mf/scores' and each scheme's
 *  facts and portfolio, as before; nothing is worked out anew. Styles: styles/fundcompare492.css, all under .fcx (this page only). */
function FundMultiCompare() {
  useDocTitle("Compare mutual funds", "Put 2 to 4 mutual fund schemes side by side: an overview, the Mutual Fund Score, growth of ₹100, returns, risk, costs and how much their holdings overlap. Information only.");
  const { toast, has } = useUI();
  const [sp, setSp] = useSearchParams();
  const ids = useMemo(() => parseIds(sp.get("ids")), [sp]);
  const rangeParam = sp.get("range");
  const range: RangeKey = RANGE_BUTTONS.includes(rangeParam as RangeKey) ? (rangeParam as RangeKey) : "1Y";
  const [tray] = useTray();
  const { data, error, isFetching, refetch } = useFundCompare(ids, range);
  const scoresQ = useScores(ids, ids.length >= 2);
  const locked = !has("gold") || !!scoresQ.data?.locked;
  const put = (next: number[], r: RangeKey = range) => setSp((() => { const p = new URLSearchParams(); p.set("ids", next.join(",")); if (r !== "1Y") p.set("range", r); return p; })(), { replace: true });
  const [said, setSaid] = useState("");
  const tell = (msg: string) => { setSaid(msg); toast(msg); };
  const funds = (data?.funds.filter((f) => ids.includes(f.code)) ?? []).sort((a, b) => ids.indexOf(a.code) - ids.indexOf(b.code));
  const names = funds.map((f) => f.name);   // complete names everywhere (the team: "show complete scheme names wherever possible")
  const runDate = (scoresQ.data as { runDate?: string | null } | undefined)?.runDate ?? null;
  const items = useMemo(() => overview(funds, names, locked ? null : scoresQ.data?.items ?? null, locked, runDate), [data, scoresQ.data, locked]);   // eslint-disable-line react-hooks/exhaustive-deps
  const ready = ids.length >= 2 && !!data;

  return (
    <div className="fcx">
      <Hero />
      <div className="wrap mf fcx-body">
        <HowTo />
        <Schemes ids={ids} funds={data?.funds} tray={tray} onUseTray={() => put(tray)}
          onAdd={(c, name) => { put([...ids, c]); tell(`Added ${name} to the comparison.`); }}
          onRemove={(c, name) => { put(ids.filter((x) => x !== c)); tell(`Removed ${name} from the comparison.`); }}
          onCopy={() => { navigator.clipboard?.writeText(location.href).then(() => toast("Link to this comparison copied."), () => toast(location.href)); }} />
        <p className="sr-only" aria-live="polite">{said}</p>

        {ids.length >= 2 && error && !data && <Problem title="This comparison is unavailable right now" text={(error as { status?: number }).status === 404 ? "One of these schemes could not be found." : "Please try again in a moment."} retry={() => refetch()} />}
        {ids.length >= 2 && !data && !error && <div className="card" aria-busy="true"><div className="skeleton" style={{ height: 360 }} /></div>}
        {ready && (
          <>
            <Overview items={items} />
            <ScoreSection codes={funds.map((f) => f.code)} names={names} items={scoresQ.data?.items ?? []} locked={locked} loading={scoresQ.isLoading} runDate={runDate} />
            <ChartCard data={data} funds={funds} names={names} range={range} onRange={(k) => put(ids, k)} busy={isFetching} />
            {/* task #491's Portfolio Overlap & Diversification: right under the ₹100 chart and before the detailed table, in the schemes' order (their colours) */}
            <section className="fcx-sec fcx-mfo" aria-labelledby="fcx-mfo-h" id="fcx-overlap">
              <div className="fcx-sh"><h2 id="fcx-mfo-h">Portfolio overlap &amp; diversification</h2></div>
              <FundOverlap funds={funds} />
            </section>
            <DetailTable funds={funds} names={names} scores={scoresQ.data?.items ?? []} locked={locked} />
          </>)}
        <Method facts={data ?? null} mirror={!!data?.funds.some((f) => f.history.source === "mirror")} />
        {ready ? <Foot facts={data} history={data.funds.find((f) => f.history.source === "mirror")?.history} /> : <Foot facts={null} />}
      </div>
    </div>
  );
}
