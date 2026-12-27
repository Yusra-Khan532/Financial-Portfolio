// Mutual funds: the scheme list, one scheme's page and the side-by-side comparison. Data is AMFI's own NAV files (see backend/finlit/mf.py); the section is free.
// Information only: no ranking, no "best", no advice. Every page shows the source, the data date and the disclaimer.
import { useEffect, useMemo, useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { Link, useNavigate, useSearchParams } from "react-router";
import { Icon } from "../lib/icons";
import { RowSkeleton, buttonClass } from "../components/ui";
import { useUI } from "../lib/ui";
import { useDocTitle } from "../lib/title";
import { dateIN } from "../lib/format";
import {
  AUM_BUCKETS, CHECKS, PAGE_DEFAULTS, TRAY_MAX, catNames, compareUrl, effectiveQuery, mfGet, parseQuery, queryToParams, readCols, rememberName, rowSortValue, subCats, trayName,
  useFundFilters, useFundList, useHotList, useTray, writeCols,
  tabDefaults, type ColId, type FundCompare, type FundRow, type ListQuery, type SortKey,
} from "../lib/mf";
import { keyLabel, selectionTitle, tabLabel } from "../lib/mfCategories";
import { ColumnPicker, Pager } from "../mf/Controls";
import { FundsBar } from "../mf/FundsBar";   // task #656: the filters in the shared bar above the table
import { FundTools } from "../components/filterbar/FundTools";
import { dataChip } from "../lib/fundChip";
import { FundTable } from "../mf/FundTable";
import { FundHouses } from "../mf/FundHouses";
import { LoadingNotice, SortPills, SummaryCards } from "../mf/Summary";
import { summarise } from "../lib/mfSummary";
import { Foot, planWords } from "../mf/Bits";
import { GTerm } from "../mf/GTerm";
import { displayName } from "../lib/displayName";
import { PageHeader, type PageHeaderProps } from "../components/PageHeader";
import { MF_METHOD_URL, MF_SCORE_COMPLIANCE } from "../lib/mfScore";
import { FundHeadToHead } from "./FundHeadToHead";
import { FundCompare548 } from "../mf/compare548/Page";
import "../styles/mf.css";
import "../styles/task354.css";   // task #354: the Hide filters outline
import "../styles/prism-card.css";   // the (i) beside Volatility (task #311)
import "../styles/etfvs.css";
import "../styles/mf341.css";   // task #341: the page refinement (after mf.css and etfvs.css)
import "../styles/task355.css";   // task #355: the folded Show filters handle
import "../styles/task363.css";   // task #363: the folded Show filters fits its words
import "../styles/task374.css";   // task #374: the Ready list caption in line with Columns
import "../styles/task376.css";   // task #376: How to read this table as a drop-down at the top; Reset filters beside Hide filters
import { useFundWishlist, useWishRows, WISH_MAX } from "../lib/fundWishlist";   // task #375: the Wishlist tab and the star on each scheme
import "../styles/task375.css";
import "../styles/task468.css";   // task #468: the six figures as one Fund Market Overview panel
import "../styles/mfaudit624c.css";   // task #624 part 3: the audit's P3 items (after task468.css, whose rules it adjusts)
import "../styles/task747.css";   // task #747: the overview as a drop-down above the quick screens, closed at first
import "../styles/task481.css";   // task #481: an empty list keeps its card and column names
import { capFirst } from "../lib/dots";
import { scrollToUnderBars } from "../lib/keepPlace";
import "../styles/funds656.css";   // task #656: the bar on /funds, the table at full width, the narrow right-edge fade   // task #624 (MF-16): a new page of the list opens at the table, not the page top

/** Task #345 (23 Nov 2026, the team): on the list page "Fund industry trends" (it was a card under the categories) and "Import my funds" are the first two
 *  buttons, each with a gold edge and a crown; the Fund score screener card went too (the header's "Fund Screener" opens the same page). */
const GOLD_LEAD = (
  <>
    <Link className={buttonClass("secondary", "sm", "ph-lk ph-gold")} to="/funds/insights" title="Where the industry's money sits and moves, month by month: assets, net flows and folios by fund category.">Mutual fund industry trends <span aria-hidden="true">→</span></Link>
    <Link className={buttonClass("secondary", "sm", "ph-lk ph-gold")} to="/mf-portfolio?tab=import">Import my mutual funds <span aria-hidden="true">→</span></Link>
  </>
);
/** Task #918: a data chip of the usual length (lib/fundChip dataChip), drawn unseen while the real one loads. */
const CHIP_ROOM = "NAVs of 18 Dec 2026 for 8,372 of 8,408 live schemes · AUM: AMFI quarterly average to Sep 2026";
const HEAD = (title: string, lead: string, stats?: PageHeaderProps["stats"], gold = false, tools?: React.ReactNode) => (
  <PageHeader wrap plan="free" title={title} description={lead} stats={stats} art="funds" links={tools ? undefined : [{ to: "/fund-score-screener", primary: true }, "/funds/compare", "/etfs"]}
    lead={gold ? GOLD_LEAD : undefined}
    actions={gold ? undefined : <Link className="btn" to="/mf-portfolio?tab=import">Import my mutual funds <span aria-hidden="true">→</span></Link>}>{tools}</PageHeader>
);
const Problem = ({ title, text, retry }: { title: string; text: string; retry?: () => void }) => (
  <div className="wrap state" role="alert"><h2>{title}</h2><p>{text}</p>{retry && <button className="btn" onClick={retry}>Try again</button>} <Link className="btn" to="/funds">Back to all schemes</Link></div>
);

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
        <section className="mf-note-group" aria-labelledby="mf-ng-1"><h3 className="mf-ng-h" id="mf-ng-1" data-step={1}>Understanding returns</h3>
        <ul className="mf-note-cards">
          <NoteCard title="Returns" short={<>1 year is the total change in NAV; 3 and 5 years are yearly rates.</>}>
          <p><b>1 year</b> is the total change in NAV over the year; <b>3 years</b> and <b>5 years</b> are yearly rates (<GTerm id="cagr-compound-annual-growth-rate">CAGR</GTerm>), not totals.
            Returns are worked out for <GTerm id="growth-option">Growth</GTerm> options only (<GTerm id="idcw-income-distribution-cum-capital-withdrawal">IDCW</GTerm> payouts change the NAV); on an IDCW (payout) row, the returns and the score shown are the same plan's Growth option's, before payouts, named on hover. Compare <GTerm id="direct-plan">Direct</GTerm> with Direct and <GTerm id="regular-plan">Regular</GTerm> with Regular.</p>
        </NoteCard>
          <NoteCard title="Return and cost bands" short="Hover or tap a return or an expense ratio to see its band. Compare a fund with its own category.">
          <p><b>Return and cost bands.</b> The table shows figures only; hover or tap a return to see its band: for 1 year, Negative, 0–8%, 8–15% or Above 15%; for 3 and 5 years (yearly rates), Below 8%, 8–12%, 12–15% or Above 15%. For an expense ratio the band is Low, Moderate or High against the median of the same category and plan (20% or more under or over it).
            These are screening bands, not performance standards: equity, debt and hybrid funds need different yardsticks, so compare a fund with its own category. Funds younger than the period show a dash (hover or tap it: <b>Insufficient history</b>) rather than being left out. A fund's benchmark return is not shown yet because AMFI does not put it in the NAV files.</p>
        </NoteCard>
          <NoteCard title="ELSS" short="ELSS units are locked in for three years. The section 123 (earlier 80C) tax deduction applies under the old tax regime only.">
          <p>ELSS: up to ₹1.5 lakh a year put into ELSS can be deducted under section 123 of the Income-tax Act, 2025 (earlier Section 80C) in the old tax regime; at the 30% slab plus 4% cess that saves up to ₹46,800 of tax. The new tax regime has no such deduction. ELSS units are locked in for three years.</p>
        </NoteCard>
        </ul></section>
        <section className="mf-note-group" aria-labelledby="mf-ng-2"><h3 className="mf-ng-h" id="mf-ng-2" data-step={2}>Understanding mutual fund scores</h3>
        <ul className="mf-note-cards">
          {/* task #624 (the Mutual funds QA audit, MF-13): the four letters under each score, spelled out */}
          <NoteCard title="Mutual Fund Score" short={<>The fund's score, 0 to 100, from its NAV history, costs and holdings. It describes the past; it is not a forecast. Under it, <b>P</b> Performance · <b>R</b> Risk · <b>C</b> Cost · <b>Q</b> Quality, each coloured by its own band.</>}>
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
        <section className="mf-note-group" aria-labelledby="mf-ng-3"><h3 className="mf-ng-h" id="mf-ng-3" data-step={3}>Fund data and methodology</h3>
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

/** Task #130 C-9: the bar under the table once a fund is ticked (task #697: in the theme's colours, not a dark slab): the chosen names and "Compare N funds →" (2 to 4), which opens Fund compare. */
// Task #624 (the Mutual funds QA audit, MF-17): each chosen fund has its own remove button, and its chip names the plan ("… · Direct · Growth"); a fund
// whose name was never kept (ticked before names were kept) reads "Fund 120334" with a link to its page rather than a bare code.
/** Task #697 (upgrade): a fund ticked before names were kept (or added from a link) read "Fund 120334"; its name, plan and option are now looked up
 *  once (the compare API, which also names funds) and kept as if it had been ticked from the list. Only when a chosen fund has no name. */
function useTrayNames(tray: number[]): Map<number, string> {
  const missing = tray.filter((c) => !trayName(c));
  const q = useQuery({
    queryKey: ["mf", "tray-names", missing.join(",")], enabled: missing.length > 0, staleTime: 3_600_000, retry: 1,
    queryFn: async () => {
      const d = await mfGet<FundCompare>(`/api/mf/compare?ids=${missing.join(",")}`);
      const m = new Map<number, string>();
      for (const f of d.funds || []) { const n = `${displayName(f.name)} · ${planWords(f.plan, f.option, f.category)}`; rememberName(f.code, n); m.set(f.code, n); }
      return m;
    },
  });
  return q.data ?? new Map();
}

export function CompareBar({ tray, onClear, onOpen, onRemove }: { tray: number[]; onClear: () => void; onOpen: () => void; onRemove?: (code: number) => void }) {
  const looked = useTrayNames(tray);
  if (!tray.length) return null;
  return (
    <div className="mf-cmpbar" role="region" aria-label="Funds chosen for comparison">
      <span className="mf-cmpbar-l">Compare</span>
      <ul className="mf-cmpbar-n">{tray.map((c) => { const n = trayName(c) ?? looked.get(c) ?? null; return (
        <li key={c} title={n ?? undefined}><span className="mf-cmpbar-t">{n ?? <Link to={`/funds/${c}`}>Fund {c}</Link>}</span>
          {onRemove && <button type="button" className="mf-cmpbar-x" aria-label={`Remove ${n ?? `fund ${c}`} from the comparison`} onClick={() => onRemove(c)}><span aria-hidden="true">×</span></button>}</li>); })}</ul>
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
  const [ovOpen, setOvOpen] = useState(false);   // task #747: the overview drop-down starts closed; kept here so a new filter or page does not close it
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
  useDocTitle(title, "Compare all mutual funds in the chosen categories based on latest returns, historic returns, latest NAV, checklist and more. Information only.");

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
  // Task #468: the "Fund Market Overview" panel carries the count line on its right ("14,010 schemes • NAV as of …", task #656); the publishing / stopped split
  // and the Status filter note move into its (i), so nothing the old line said is lost.
  const overview = !ready && !wishing && !none && !!d && d.total > 0 && summarise(d.items).n > 0;
  const ovMeta = d ? <>{d.total.toLocaleString("en-IN")} scheme{d.total === 1 ? "" : "s"}{q.tab === "all" ? (q.plan === "" && q.option === "All" ? ", every plan and option" : "") : " in the chosen categories"}
    {facts?.dataDate && <> • NAV as of {dateIN(facts.dataDate)}</>}</> : null;
  const ovAbout = [
    d && t && q.tab === "all" && !q.status && d.total === t.schemes ? `Of the ${t.schemes.toLocaleString("en-IN")} schemes, ${t.active.toLocaleString("en-IN")} are still publishing a NAV and ${(t.schemes - t.active).toLocaleString("en-IN")} have stopped.` : "",
    t && q.tab === "all" && q.status === "active" ? `${(t.schemes - t.active).toLocaleString("en-IN")} schemes that stopped publishing are left out by the Status filter.` : "",
    q.status === "stopped" ? "Every scheme listed has stopped publishing NAVs; each shows its last NAV and its date." : "",
    facts?.dataDate ? `NAVs are AMFI's, as of ${dateIN(facts.dataDate)}.` : "",
    // task #656: the live schemes whose fund house has not published that day's NAV yet (their date shows in amber)
    facts?.navLate ? `${facts.navLate.toLocaleString("en-IN")} scheme${facts.navLate === 1 ? " is" : "s are"} still publishing but on an older NAV: the fund house has not published ${dateIN(facts.dataDate!)}'s yet, and the date shows in amber.` : "",
  ].filter(Boolean).join(" ");

  return (
    <>
      {HEAD("Mutual funds", "Mutual funds in your chosen categories by returns, latest NAV, checklist and more.", [{ icon: "layers", value: t ? t.active.toLocaleString("en-IN") : null, label: "Active schemes" }, { icon: "line", value: t ? t.withHistory.toLocaleString("en-IN") : null, label: "With return history" }], true,
        <FundTools chip={dataChip(filt.data)} wait={filt.isLoading ? CHIP_ROOM : undefined} />)}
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
        {/* Task #656 (team review, 12 Dec 2026): "Filters move from a left column into a full-width bar above the table, built the way the Advanced stock
            screener header is built. This gives the table the whole page width". Search, the frequently visited funds (now the quick screens), Fund type,
            Fund house, Plan, Option, Return range and Status all moved into it (mf/FundsBar.tsx, components/filterbar). */}
        {/* Task #747 (Chinmay Jain, 16 Dec 2026): "give this a drop box and take it above quick screens and intially it shall be closed and dont change
            anything else even by mistake": the Mutual fund market overview moved here from above the table, as a drop-down that starts closed. It shows
            when it did before (Chosen categories, with schemes listed), with the same figures. */}
        {overview && d && <SummaryCards items={d.items} total={d.total} plan={q.plan} scope={q.tab === "all" ? "across all categories" : "in the chosen categories"} meta={ovMeta} about={ovAbout}
          open={ovOpen} onToggle={() => setOvOpen((o) => !o)} />}
        {!d && list.isLoading && !ready && !wishing && !none && <section className="mf-ov468 mf-ov747 room-kept" aria-hidden="true">{/* task #918: the overview line's room while the schemes load */}
          <header className="mf-ov468-head"><h2>Mutual fund market overview</h2><p className="mf-ov468-meta">14,084 schemes, every plan and option • NAV as of 18 Dec 2026</p><span className="mf-howto-show mf-ov747-show">Show<i className="mf-howto-chev" /></span></header></section>}
        <FundsBar q={q} set={set} text={text} setText={setText} filters={filt.data} subs={subs} loading={list.isFetching} canScore={canScore}
          total={ready || wishing || none ? null : d ? d.total : null} onReset={resetAll} atStart={atStart} onScore={showByScore} />
        <div className="mf-main mf-full">
        <div className="mf-bar" id="mf-list">
          <div className="seg" role="group" aria-label="Which schemes to show">
            <button aria-pressed={!ready && !wishing} onClick={() => set({ view: "" })}>Chosen categories</button>
            <button aria-pressed={ready} onClick={() => set({ view: "ready" })}>Ready list ({hot.data?.items.length ?? 100})</button>
            <button aria-pressed={wishing} onClick={() => set({ view: "wish" })}><Icon name="star" inline className="mf-wish-ic" />Wishlist{wish.signedIn ? ` (${wish.codes.length})` : ""}</button>
          </div>
          <p className={"mf-count" + (overview ? " mf-count468" : "")} role="status" aria-live="polite">{/* task #468: while the overview panel shows, its header carries this line; it stays here for screen readers */}
            {wishing ? (!wish.signedIn ? "Your wishlist: the mutual funds and ETFs you keep, for a signed-in member." : wish.loading ? "Loading your wishlist…"
              : <>Your wishlist: <b>{wish.codes.length}</b> scheme{wish.codes.length === 1 ? "" : "s"} you keep (mutual funds and ETFs), newest first. Press the star on any scheme to add or remove it.</>)
              : ready ? (hot.data ? <>The <b>{hot.data.items.length}</b> schemes kept ready for instant opening, from every category.</> : "Loading…")
              : none ? "No category ticked."
                : d ? <>Showing <b>{d.total.toLocaleString("en-IN")}</b> scheme{d.total === 1 ? "" : "s"}{q.tab === "all" ? (q.plan === "" && q.option === "All" ? " · Every plan and option" : "") : " in the chosen categories"}{d.total === 0 ? " (none match)" : ""}</> : "Loading schemes…"}
            {/* task #369: every scheme is listed on arrival; on "All funds" with no plan, option or status chosen the two parts add up to the total shown */}
            {!ready && !wishing && d && t && q.tab === "all" && !q.status && d.total === t.schemes &&
              <span className="faint"> ({t.active.toLocaleString("en-IN")} still publishing a NAV, {(t.schemes - t.active).toLocaleString("en-IN")} stopped)</span>}
            {!ready && !wishing && t && q.tab === "all" && q.status === "active" && <span className="faint"> · {capFirst((t.schemes - t.active).toLocaleString("en-IN"))} schemes that stopped publishing are left out by the Status filter</span>}
            {/* task #660 part S (29-d4): the rows of the Stopped view no longer carry the label each; this line says it once */}
            {!ready && !wishing && q.status === "stopped" && <span className="faint"> · every one has stopped publishing NAVs and shows its last NAV</span>}
            {facts?.dataDate && <span className="faint"> · NAV as of {dateIN(facts.dataDate)}</span>}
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
              <FundTable rows={wishSorted} cols={cols} q={q} onSort={onSort} picked={tray} onPick={pick} peers={wishRows.data?.peers} wish={wishProp} navLatest={facts?.dataDate} />
              <CompareBar tray={tray} onClear={clear} onOpen={() => nav(compareUrl(tray))} onRemove={(c) => toggle(c)} />
            </div>)
        ) : ready ? (
          !hot.data ? <RowSkeleton label="Loading the ready list of schemes…" rows={9} rowHeight={44} /> : (
            <div className="card mf-tablecard">
              <div className="mf-tbar">{/* task #346: the Columns button inside the table, beside its enlarge button */}<ColumnPicker cols={cols} onChange={(c) => { setCols(c); writeCols(c); }} /></div>
              <p className="faint mf-fine mf-tbar-cap">{hot.data.basis}</p>{/* task #374: on the same line as Columns and the enlarge button */}
              <FundTable rows={hotRows} cols={cols} q={q} onSort={onSort} picked={tray} onPick={pick} wish={wishProp} navLatest={facts?.dataDate} />
              <CompareBar tray={tray} onClear={clear} onOpen={() => nav(compareUrl(tray))} onRemove={(c) => toggle(c)} />
            </div>)
        ) : none ? (
          emptyTable(<div className="mf-empty"><b>Tick at least one category.</b><p>Use Fund type in the filters above, or one of the quick screens.</p>
            <button className="btn" onClick={() => set({ cats: null })}>Tick every {tabLabel(q.tab).toLowerCase()} category</button></div>, eq)
        ) : list.isError && !d ? <Problem title="The scheme list is unavailable right now" text="Please try again in a moment." retry={() => list.refetch()} /> : !d ? (
          <RowSkeleton label="Loading the schemes, with their latest NAV and returns…" rows={9} rowHeight={44} />   /* task #542 (M25): rows with the message inside, not an empty table box */
        ) : d.total === 0 ? (
          emptyTable(<div className="mf-empty"><b>No schemes match.</b><p>Try fewer filters or a shorter search. Spaces and small typos do not matter.{q.tab !== "all" && " The search covers the chosen categories only."}</p>
            {q.tab !== "all" && q.q && <button className="btn primary" onClick={() => set({ tab: "all", cats: null, ...tabDefaults("all") })}>Search every category</button>}{" "}
            <button className="btn" onClick={() => { setText(""); setSp(new URLSearchParams(), { replace: true }); }}>Clear search and filters</button></div>, eq)
        ) : (
          <>
          {summarise(d.items).extrasLoading && <LoadingNotice />}
          {historyLoading(d.items) && <p className="mf-note" role="status"><Icon name="info" /><span><b>Return history is still loading.</b> None of the funds on this page has its 1, 3 or 5 year return yet because the NAV history from AMFI is loaded one fund house at a time. The figures appear as each house finishes; nothing here is missing for good.</span></p>}
          <div className="card mf-tablecard">
            <div className="mf-tbar">{/* task #346: the Columns button inside the table, beside its enlarge button */}<ColumnPicker cols={cols} onChange={(c) => { setCols(c); writeCols(c); }} /></div>
            {/* task #656 (layout item 6: "Table toolbar and table. Sort dropdown on the left; Columns and full-screen on the right"): Sort moved from
                above the card into the table's own toolbar line */}
            <div className="mf-tbar-sort"><SortPills q={eq} onSort={(sort, dir) => set({ sort: sort as SortKey, dir })} /></div>
            <FundTable rows={d.items} cols={cols} q={eq} onSort={onSort} picked={tray} onPick={pick} peers={d.peers} wish={wishProp} navLatest={facts?.dataDate} start={(d.page - 1) * d.size} />
            <CompareBar tray={tray} onClear={clear} onOpen={() => nav(compareUrl(tray))} onRemove={(c) => toggle(c)} />
            <Pager q={q} pages={d.pages} total={d.total} onPage={(p) => { set({ page: p }); scrollToUnderBars(document.querySelector(".mf-tablecard")); }} onSize={(n) => set({ size: n })} />
          </div>
          </>
        )}
        </div>
        <FundHouses />
        <Foot facts={facts} fold />{/* task #377: the box named Disclaimer, a drop-down closed at first */}
      </div>


    </>
  );
}

// ================================================================================================ one scheme

// Task #546: the scheme report (/funds/<code>) is mf/report/FundReport.tsx (the FinLit-MF-Report pack).

// ================================================================================================ compare

/** /funds/compare: the head-to-head Fund Compare by default; the 2 to 4 scheme compare when the address has ?ids= (also empty, from its link). */
export function FundComparePage() {
  const [sp] = useSearchParams();
  return sp.has("ids") ? <FundCompare548 /> : <FundHeadToHead />;   // task #548: the team's design pack (mf/compare548), for 2 to 4 schemes
}
