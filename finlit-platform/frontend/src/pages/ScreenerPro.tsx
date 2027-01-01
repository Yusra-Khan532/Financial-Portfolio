// The Stock screener (task #64, handover file 04, 10 Nov; with tasks #73, #74 and #75 of 11 Nov): a short head with the Find stocks tabs, the ready-made
// screens, then "Your rules" (funnel, size, the one Sector filter, index, FinLit rating, rule cards, + Add a rule, Type rules) beside the results (count,
// Save screen, Download, the active rules, search, the standard columns (the company and its market cap; Gold also the two technical views, tasks #145 and #141) plus a "Your rules" band, the pager). A click on a row opens the chart panel
// with the company's figures, your rules first.
import { useHeadWide } from "../components/HeadFigures";
import { screenerFigures, useHeadline } from "../lib/headFigures";
import { HScroll } from "../components/HScroll";
import { titleOf, subOf, codeNote } from "../lib/companyLabel";
import { lazy, Suspense, useCallback, useEffect, useMemo, useRef, useState } from "react";
import { useCloseOutside } from "../lib/closeOutside";
import { Link, useNavigate, useSearchParams } from "react-router";
import { Plain } from "../components/Plain";
import { Icon } from "../lib/icons";
import { nf } from "../lib/format";
import { limitsFor, useAuth } from "../lib/auth";
import { ratioSentence } from "../components/screener/CustomRatio";
import { RatioDrawer, type Draft } from "../components/screener/RatioDrawer";
import { EXAMPLES as RATIO_EXAMPLES, valueText } from "../lib/customRatio";
import { apiSend } from "../lib/api";
import { decodeRatios, encodeRatios, loadRatios, saveRatios, loadSavedRatios, storeSavedRatios, ratioLabel, type CustomRatio, activeCount, linkLevels, takenOffLine, cellTone, chipColumn, colourColumns, colourNote, decodeState, emptyReason, encodeState, firstPeriod, fmtMetric, loadCols, norm, stack, standardColumns, storeCols, tableColumns, toBody, useCatalog, useReady, useScreen, type Catalog, type MetricInfo, type PState, type Range, type ReadyScreen, useScreenerDateLine, useScreenerDates } from "../lib/proscreen";
import { screens, useSavedScreens, type SavedScreen } from "../lib/screens";
import { CAP_BUCKETS } from "../lib/capBuckets";
import { SizeNote } from "../components/SizeNote";
import { useDocTitle } from "../lib/title";
import { useMedia } from "../components/header/shared";
import { DayMove, LIST_PHONE, ListBar, ListHead, ListRow, SheetTabs, SortList, type SheetTab } from "../components/listpage/ListPage";
import { TIER, useUI, type Plan } from "../lib/ui";
import { RowSkeleton } from "../components/ui";
import { techBandOf, trendWord } from "../lib/scoreScreen";
import { TableZoom } from "../components/TableZoom";
import { Safe3D } from "../three/Safe3D";
import { supports3d, whenIdle } from "../three/support";
import { rankMetrics } from "../lib/metricSearch";
import { CheckRow, SearchBox } from "../components/screener/FilterGroup";
import { ScreenerHead, STOCK_DESC, ScreenerBoxes, whichAnchor, WHICH_Q } from "../components/screener/ScreenerHead";
import { ChartPanel, type PanelRow } from "../components/screener/ChartPanel";
import { PanelTabs, ReadyOn, ReadyScreens, type PanelTab } from "../components/screener/ReadyScreens";
import { RuleCard, startRange } from "../components/screener/RuleCard";
import { RulePicker } from "../components/screener/RulePicker";
import { RuleTopics } from "../components/screener/RuleTopics";
import "../styles/task364.css";   // task #364: the Score and Filters panel
import "../styles/task383.css";   // task #383: Show filters / Hide filters and the table's scroller, as on the Mutual Fund Screener
import "../styles/task384.css";   // task #384: the filter panel's scrollbar, the divider's button, the results header row
import "../styles/task500.css";   // task #500: the (i) in the Save screen box
import { RuleFigures } from "../components/screener/RuleFigures";
import { SaveScreenInfo } from "../components/screener/SaveScreenInfo";
import { parseRules } from "../lib/typeRules";
import "../styles/fgx.css";
import "../styles/stockscreener.css";
import "../styles/tools.css";
import "../styles/task364b.css";   // task #364 PR B: the results table
import "../styles/task364c.css";   // task #364 PR C: page width, lower section, the phone drawer
import { SIDE, SplitDivider, useSideWidth } from "../components/SplitDivider";
import { CoLogo } from "../components/CoLogo";
import { PLAN_FOR_SCREENER } from "../lib/planGates";
import { ChecksBar, ChecksFoot, CheckCell, HeadTag, P2_KEYS, P2_UNIT, isP2, withChecks, type ChipId } from "./p2/ScreenerChecks";
import { afterDot, capFirst } from "../lib/dots";
import { keepParams, notHeldBy, withTraitsLink } from "../p2/traits/screenerLink";   // Phase 2 pack 03: filters from a "Stocks with similar traits" link (an option)
import { TraitsFrom, useHeldChip } from "../p2/traits/ScreenerFrom";
import { PlanButton } from "../components/PlanButton";

const Cloud3D = lazy(() => import("../three/Cloud3D"));

/** Task #229 (18 Nov 2026, the team: "add a meaning to this, use a box"): what the 3D picture under the results shows and how to read it. */
export function CubeMeaning({ n, axes }: { n: number; axes: [string, string, string] }) {
  return (
    <aside className="scr-3d-m" aria-label="What this picture shows">
      <h4>What this picture shows</h4>
      <p>Each dot is one company of this page: the {n} with all three figures.</p>
      <dl>
        <div><dt>Up</dt><dd>{axes[1]}: lowest at the bottom, highest at the top</dd></div>
        <div><dt>Across</dt><dd>{axes[0]}: lowest on the left, highest on the right</dd></div>
        <div><dt>Depth</dt><dd>{axes[2]}: lowest at the back, highest at the front</dd></div>
      </dl>
      <p>The three directions are the first three number columns of the table, each from the lowest to the highest value on this page, so the picture changes with the page and the columns shown.</p>
      <p>Move the pointer over the box to turn it. Point at a dot to see the company and its three figures; click it to open the company's report.</p>
      <p className="faint">It shows where the companies sit against each other; it is not a ranking.</p>
    </aside>
  );
}

export const PAGE = 25;
const MAX_COLS = 12;
const NO_RATIOS: CustomRatio[] = [];       // Silver: custom ratios are paused (stable, so the query does not change on every render)
const RULES_MIN_KEY = "finlit-screener-rules-min";
const rulesMinStored = () => { try { return localStorage.getItem(RULES_MIN_KEY) === "1"; } catch { return false; } };
const narrow = () => typeof window !== "undefined" && !!window.matchMedia && window.matchMedia("(max-width: 1000px)").matches;
const useDebounced = <T,>(v: T, ms: number) => { const [d, setD] = useState(v); useEffect(() => { const t = setTimeout(() => setD(v), ms); return () => clearTimeout(t); }, [v, ms]); return d; };

/** Short column names and the unit line under them (file 04 §5). */
const SHORT: Record<string, string> = { price: "LTP", market_cap: "Market cap", pe: "P/E", pb: "P/B", roe: "ROE", roce: "ROCE", sales_cagr_3y: "Sales growth 3Y", profit_cagr_3y: "Profit growth 3Y",
  debt_to_equity: "Debt to equity", ret_1y: "1 year", dividend_yield: "Dividend yield", pct_from_high: "Below 52W high" };
/** Task #631 S3: crore columns said "₹ Cr" above values such as "₹17.31 L Cr" (lib/format `cr` writes lakh crore over ₹1,00,000 Cr), so the line names the L. */
export const CR_UNIT = "₹ Cr · L = lakh";
const UNIT_LINE: Record<string, string> = { "%": "%", x: "×", Cr: CR_UNIT, Rs: "₹", d: "days", pts: "points", flag: "yes / no", n: "" };
/** Task #141: the two technical views (Gold) run from −100 to +100; the pill is green for an uptrend, red for a downtrend, plain for sideways (same edges as the Prism card). */
const TECH_COLS = ["prism_st_score", "prism_lt_score"];
const TECH_HEAD: Record<string, string> = { prism_st_score: "Short term", prism_lt_score: "Long term" };   // task #243 (pack T1): the group heading names the technical pillars   // non-breaking hyphen: the head never splits "Long-" / "term"
const TECH_PILL: Record<string, string> = { pos: "healthy", neutral: "", neg: "watch" };
const unitLine = (k: string, m: MetricInfo | undefined) => (k === "price" ? "₹ · 1 day" : k === "prism_st_score" ? "weeks" : k === "prism_lt_score" ? "months" : k === "market_cap" ? CR_UNIT : m ? UNIT_LINE[m.unit] ?? "" : "");
/** Task #243 (pack T1): the standard columns in named groups, each a run of neighbouring columns of one kind (Market cap, the Prism score,
 *  the two technical pillars, anything else). */
type Band = { kind: "size" | "score" | "tech" | "other"; n: number };
const kindOf = (k: string): Band["kind"] => (k === "market_cap" ? "size" : TECH_COLS.includes(k) ? "tech" : k === "prism_final" ? "score" : "other");
export function bandsOf(keys: string[]): Band[] {
  const out: Band[] = [];
  for (const k of keys) { const kind = kindOf(k), last = out[out.length - 1]; if (last && last.kind === kind) last.n++; else out.push({ kind, n: 1 }); }
  return out;
}
/** Task #631 S1 (UI/UX audit, 9 Dec 2026: "Screener results show only 2 columns at 1,023px …; the header row is duplicated"): the band row above the
 *  column names shows only when it says something they do not: the technical pillars' scale (−100 to +100), the
 *  rule columns or the custom ratios. With the standard Market cap column alone it read "Company · Market cap" over "Company · Market cap", and with the six figures of task #660 (B7) "2 columns · Market cap · 3 columns". */
export function bandRowShows(bands: Band[], ruleCount: number, ratioCount: number): boolean {
  return ruleCount > 0 || ratioCount > 0 || bands.some((b) => b.kind === "tech");
}
const BAND_WORD: Record<string, string> = { strong: "Strong", healthy: "Healthy", average: "Average", weak: "Weak", poor: "Poor" };   // FinLit Prism's words (task #283)
/** A Prism rating word on the site's three chip colours (green, amber, red). */
const PRISM_CLASS: Record<string, string> = { strong: "strong", healthy: "healthy", average: "mixed", weak: "watch", poor: "watch" };
// the industry step is named by its values, NSE's 59 industries (task #64, from #192); "sector" is the old filter of an older link (the company's own label)
const STEP_NAME: Record<string, string> = { held: "their named holdings left out", size: "Size", sector: "Sector", macro: "Macro sector", nsector: "Sector", industry: "Industry", index: "Index", band: "rating", model: "the ready-made screens on the plan's score" };

function Checks({ items, picked, toggle, search }: { items: { key: string; label: string; n: number }[]; picked: string[]; toggle: (k: string) => void; search?: boolean }) {
  const [q, setQ] = useState(""), [all, setAll] = useState(false);
  const shown = items.filter((i) => !q.trim() || i.label.toLowerCase().includes(q.trim().toLowerCase()));
  const list = all || q ? shown : shown.slice(0, 12);
  return (
    <>
      {search && items.length > 8 && <SearchBox value={q} onChange={setQ} placeholder="Search" label="Search this list" />}
      <ul className="fgx-list">{list.map((i) => <li key={i.key}><CheckRow label={i.label} count={i.n} checked={picked.includes(i.key)} onChange={() => toggle(i.key)} /></li>)}
        {!list.length && <li className="fgx-none">Nothing matches.</li>}</ul>
      {!q && shown.length > 12 && <button type="button" className="fgx-link" onClick={() => setAll(!all)}>{all ? "Show fewer" : `Show all ${shown.length}`}</button>}
    </>
  );
}

/** A list filter folded behind one line ("All sectors ▾"), so the panel stays short. */
function Fold({ id, title, summary, open, setOpen, children, named }: { id: string; title: string; summary: string; open: boolean; setOpen: (o: boolean) => void; children: React.ReactNode; named?: boolean }) {
  return (
    <div className="ssw-fold" data-facet={id}>
      {/* the title is said once: a summary that already starts with it ("Index: any") is not read as "Index: Index: any". `named` (task #259, pack 03 §3): the
          list's name is shown beside its value ("Macro sector  All 12"), as the mockup draws the three linked lists */}
      <button type="button" className="ssw-sel" aria-expanded={open} aria-controls={`ssw-f-${id}`} aria-label={named ? `${title}: ${summary}` : undefined} onClick={() => setOpen(!open)}>{named
        ? <span className="ssw-fl" aria-hidden="true"><span className="ssw-ft">{title}</span> <span className="ssw-fv">{summary}</span></span>
        : <>{!summary.startsWith(`${title}:`) && <span className="sr">{title}: </span>}{summary}</>}<i aria-hidden="true">▾</i></button>
      {open && <div id={`ssw-f-${id}`} role="group" aria-label={title}>{children}</div>}
    </div>
  );
}

export function ScreenerPro() {
  const { user } = useAuth();
  useDocTitle("Stock screener", "Filter every listed Indian company by size, valuation, growth, debt, ownership and price trend. Start from a ready-made screen or add your own rules; the list updates as you go.");
  const { upgrade, toast, plan: uiPlan } = useUI();
  const nav = useNavigate();
  const cat = useCatalog(), ready = useReady();
  const [params, setParams] = useSearchParams();
  const init = useRef(withTraitsLink(params, decodeState(params.get("s"))));
  const [notHeld, setNotHeld] = useState<string | null>(() => notHeldBy(params));   // p2_traits: an investor's named holdings left out (only from its link)
  const [f, setF] = useState<PState>(init.current.state);
  const [sort, setSort] = useState({ key: init.current.sort || "market_cap", dir: (init.current.dir || "desc") as "asc" | "desc" });
  const [cols, setCols] = useState<string[] | null>(loadCols);
  const [period, setPeriod] = useState<Record<string, string>>({});
  const [q, setQ] = useState(""), [pg, setPg] = useState({ k: "", p: 0 });
  const [order, setOrder] = useState<string[]>([]);          // the rule cards, in the order they were added (task #75: any number at once)
  const [hot, setHot] = useState<string | null>(null);
  const [find, setFind] = useState("");   // task #364: the search over every filter in the Score and Filters panel
  const finding = !!find.trim();
  const [picker, setPicker] = useState<false | { group?: string; q?: string }>(false), [colMenu, setColMenu] = useState(false), [colFind, setColFind] = useState("");
  const [saveOpen, setSaveOpen] = useState<null | "save" | "tell">(null), [saveName, setSaveName] = useState("");
  const [from, setFrom] = useState<string | null>(null);     // the ready-made screen the rules started from
  const [folds, setFolds] = useState<Record<string, boolean>>({});
  const [ptab, setPtab] = useState<PanelTab>("rules");   // task #243 (pack S): the left panel's three tabs, Your rules open on load
  // Your rules can be minimized (task #140): on a phone it starts closed; on a wide screen it starts open unless the reader minimized it last time (kept in this browser).
  // task #660 (F1): on a phone the filters, the sort and the columns are three tabs of one bottom sheet (the filters' own panel), and the list is rows
  const phone = useMedia(LIST_PHONE), [tab, setTab] = useState<SheetTab>("filters");
  const colBox = useRef<HTMLSpanElement>(null); useCloseOutside(colMenu, colBox, () => setColMenu(false));
  const [rulesOpen, setRulesOpenState] = useState(() => !narrow() && !rulesMinStored());
  const setRulesOpen = (open: boolean) => {
    setRulesOpenState(open);
    if (!narrow()) { try { if (open) localStorage.removeItem(RULES_MIN_KEY); else localStorage.setItem(RULES_MIN_KEY, "1"); } catch { /* private mode */ } }
  };
  // Task #140 (team note): the same sliding bar as the advanced screeners between Your rules and the results: drag it left or right to make the panel
  // narrower or wider, drag it far left (or double-click it) to minimize the panel, which the Your rules bar then brings back. The width is remembered.
  const [sideW, setSideW] = useSideWidth("pro");
  const resizeRules = (w: number, snap = false) => { if (w < (snap ? SIDE.min / 2 : 1)) { setRulesOpen(false); return; } setSideW(w); };
  // task #364 PR C: on a phone the open panel is a full-height drawer, so the page behind it does not scroll
  useEffect(() => {
    if (!rulesOpen || !window.matchMedia?.("(max-width: 720px)").matches) return;
    const was = document.body.style.overflow; document.body.style.overflow = "hidden";
    const key = (e: KeyboardEvent) => { if (e.key === "Escape") setRulesOpenState(false); };
    document.addEventListener("keydown", key);
    return () => { document.body.style.overflow = was; document.removeEventListener("keydown", key); };
  }, [rulesOpen]);
  const minimizeRules = () => {
    setRulesOpen(false);
    requestAnimationFrame(() => document.querySelector<HTMLElement>(".lp660-bar button, .ssw-rtoggle")?.focus({ preventScroll: true }));
    if (narrow()) requestAnimationFrame(() => document.querySelector(".ssw-res")?.scrollIntoView?.({ block: "start" }));
  };
  const saved = useSavedScreens();
  // One company score (task #283): the server sends Gold the FinLit Prism group, columns and rating words; below Gold the Prism words come locked and no score group.
  const data = cat.data;
  const prismOnly = data?.bandModel === "prism";
  const plan: Plan = data?.plan ?? "basic";
  const ask = (tier: Plan, why: string) => upgrade(tier, why);
  // Phase 2 pack 05 (switch p2_checks): the three accounting-check chips, page state only (not in the address or a saved screen); none while the switch is off
  const [acc, setAcc] = useState<ChipId[]>([]);
  const accOn: ChipId[] = data?.p2Checks ? acc : [];
  const byKey = useMemo(() => new Map((data?.groups || []).flatMap((g) => g.metrics.map((m) => [m.key, m] as const))), [data]);
  // a Now / 3Y / 5Y / 7Y figure (P/E, P/B, Price / Sales) is one rule: every variant key leads back to the figure it belongs to
  const baseOf = useMemo(() => { const m = new Map<string, string>(); byKey.forEach((x) => x.variants && Object.values(x.variants).forEach((k) => m.set(k, x.key))); return (k: string) => m.get(k) ?? k; }, [byKey]);
  // Ready-made screens stack (task #64 P-4): F is the screen that runs, the reader's own rules with every screen that is on added (the stricter range wins)
  const F = useMemo(() => stack(f, ready.data?.screens), [f, ready.data]);
  const rules = useMemo(() => [...new Set([...order, ...Object.keys(F.ranges).map(baseOf)])].filter((k) => !data || byKey.has(k)), [order, F.ranges, baseOf, data, byKey]);
  const periodOf = (m: MetricInfo) => period[m.key] ?? firstPeriod(m, F.ranges);
  const ruleKey = (m: MetricInfo) => (m.variants ? m.variants[periodOf(m)] ?? m.key : m.key);

  // columns: the visitor's own choice or the standard ones (company and market cap), then one for every rule (its current Now / 3Y / 5Y / 7Y figure)
  const base = useMemo(() => cols ?? standardColumns(data), [cols, data]);
  const ruleCols = rules.map((k) => chipColumn(byKey.get(k), byKey.get(k) ? periodOf(byKey.get(k)!) : undefined, byKey));
  // Phase 2 pack 05: while an accounting-check chip is on, its three columns come after the live ones
  const columns = useMemo(() => tableColumns(base, F.ranges, accOn.length ? [...ruleCols, ...P2_KEYS] : ruleCols, (k) => !data || byKey.has(k)), [base, F.ranges, ruleCols.join(","), data, byKey, accOn.length]); // eslint-disable-line react-hooks/exhaustive-deps
  // LTP carries the day's change under it: ask for it with the price, without a column of its own
  const asked0 = useMemo(() => (phone ? [...new Set([...columns, ...["price", "ret_1d"].filter((k) => byKey.get(k) && !byKey.get(k)!.locked)])] : columns.includes("price") && !columns.includes("ret_1d") && byKey.get("ret_1d") && !byKey.get("ret_1d")!.locked ? [...columns, "ret_1d"] : columns), [columns, byKey, phone]);
  // Phase 2 pack 05: M and Z say "n/a" for a lender, so the lender figure is asked for with them (no column of its own)
  const asked = useMemo(() => ((asked0.includes("beneish_m") || asked0.includes("altman_z")) && !asked0.includes("is_bank") && byKey.get("is_bank") && !byKey.get("is_bank")!.locked ? [...asked0, "is_bank"] : asked0), [asked0, byKey]);

  const dq = useDebounced(f, 150), dqq = useDebounced(q, 250);
  const pkey = JSON.stringify([dq, sort, dqq]), page = pg.k === pkey ? pg.p : 0, setPage = (p: number) => setPg({ k: pkey, p });
  // Custom ratios (task #64, Part 3): kept in the page address (`cr`, so a shared link and a saved screen carry them) and in this browser
  // Gold and Platinum only (CR-0, 13 Nov): on Silver the ratios in the address or this browser are kept but paused, not used and not deleted, so they come back on Gold
  const [allRatios, setRatiosState] = useState<CustomRatio[]>(() => decodeRatios(params.get("cr")) ?? loadRatios());
  const crGold = plan === "gold" || prismOnly, ratios = crGold ? allRatios : NO_RATIOS, pausedRatios = crGold || !data ? 0 : allRatios.length;   // the server says the plan
  const [rd, setRd] = useState<null | { start?: Draft | null }>(null), [savedRatios, setSavedRatiosState] = useState(() => loadSavedRatios());
  const setSavedRatios = (v: ReturnType<typeof loadSavedRatios>) => { setSavedRatiosState(v); storeSavedRatios(v); };
  const openRatio = (start?: Draft | null) => setRd({ start: start ?? null });
  const setRatios = (v: CustomRatio[]) => { setRatiosState(v); saveRatios(v); setPage(0); if (/^r[0-9]$/.test(sort.key) && !v.some((r) => r.id === sort.key)) setSort({ key: "market_cap", dir: "desc" }); };
  useEffect(() => { const n = new URLSearchParams(params); allRatios.length ? n.set("cr", encodeRatios(allRatios)) : n.delete("cr"); if (n.toString() !== params.toString()) setParams(n, { replace: true }); }, [allRatios]); // eslint-disable-line react-hooks/exhaustive-deps
  const addRatio = (d: Draft) => {
    const id = d.id ?? (["r1", "r2", "r3", "r4", "r5", "r6", "r7", "r8", "r9"].find((x) => !ratios.some((r) => r.id === x)) as string);
    const r: CustomRatio = { ...d, id };
    setRatios(d.id ? ratios.map((x) => (x.id === d.id ? r : x)) : [...ratios, r]);
    setRd(null);
    toast(d.id ? `Changed “${r.name}”.` : `Added “${r.name}”.`);
  };
  const saveRatio = (d: Draft) => { const { id: _drop, ...rest } = d; void _drop; setSavedRatios([rest, ...savedRatios.filter((x) => x.name !== rest.name)]); toast(`Saved “${rest.name}” to My ratios.`); };
  const known = (k: string) => !data || byKey.has(k);
  const dF = useMemo(() => stack(dq, ready.data?.screens), [dq, ready.data]);
  const safe = useMemo(() => ({ ...dF, ranges: Object.fromEntries(Object.entries(dF.ranges).filter(([k]) => known(k))) }), [dF, data]); // eslint-disable-line react-hooks/exhaustive-deps
  const safeSort = known(sort.key) || sort.key === "name" || sort.key === "symbol" || ratios.some((r) => r.id === sort.key) ? sort : { key: "market_cap", dir: "desc" as const };
  const body = useMemo(() => ({ ...withChecks(toBody(safe, safeSort, asked, dqq, page * PAGE, PAGE, ratios), accOn), ...(notHeld ? { not_held_by: notHeld } : {}) }), [safe, safeSort.key, safeSort.dir, asked, dqq, page, ratios, accOn.join(","), notHeld]); // eslint-disable-line react-hooks/exhaustive-deps
  const res = useScreen(body, !!data && asked.length > 0);
  const countWith = async (d: Draft): Promise<number> => {      // the drawer's live count: the companies the other rules leave that pass this ratio as well
    const others = ratios.filter((x) => x.id !== d.id), probe: CustomRatio = { ...d, id: ["r1", "r2", "r3", "r4"].find((x) => !others.some((r) => r.id === x)) as string };
    const r = await apiSend<{ total: number }>("POST", "/api/screener/query", { ...withChecks(toBody(safe, { key: "market_cap", dir: "desc" }, ["market_cap"], dqq, 0, 1, [...others, probe]), accOn), ...(notHeld ? { not_held_by: notHeld } : {}), funnel: false });
    return r.total;
  };
  const [chart, setChart] = useState<PanelRow | null>(null), [stepTo, setStepTo] = useState<"first" | "last" | null>(null);
  const [typed, setTyped] = useState(""), [typedErr, setTypedErr] = useState<string[]>([]);
  const rows = res.data?.rows || [];
  const shown = (res.data?.columns || []).filter((k) => columns.includes(k));
  const nActive = activeCount({ ...F, on: F.models }) + ratios.filter((r) => r.op !== "none").length;   // every rule that runs: the reader's, each screen's, the custom ratios
  const total = res.data?.total ?? 0;
  const onScreens = (f.on ?? []).map((id) => ready.data?.screens.find((x) => x.id === id)).filter((x): x is ReadyScreen => !!x);

  useEffect(() => { const s = encodeState(dq, sort.key, sort.dir); const n = keepParams(new URLSearchParams(params), notHeld); s ? n.set("s", s) : n.delete("s"); if (n.toString() !== params.toString()) setParams(n, { replace: true }); }, [dq, sort, notHeld]); // eslint-disable-line react-hooks/exhaustive-deps

  // changing a filter a screen set makes it the reader's own: it stays when the screen is turned off, and no screen touches it any more
  const setRange = (k: string, r: Range) => setF((s) => { const ranges = { ...s.ranges }; if (r.min == null && r.max == null) delete ranges[k]; else ranges[k] = r;
    const took = F.setBy[k] && !(s.mine ?? []).includes(k); return { ...s, ranges, ...(took ? { mine: [...(s.mine ?? []), k] } : {}) }; });
  const toggle = (key: "sectors" | "industries" | "indices" | "caps" | "bands", v: string) => setF((s) => ({ ...s, [key]: s[key].includes(v) ? s[key].filter((x) => x !== v) : [...s[key], v] }));
  // task #259 (pack 03 §3): Macro sector, Sector and Industry are linked: a pick that no longer fits the other lists is taken off, with a short message
  const pickLevel = (key: "macros" | "nsectors" | "industries", v: string) => {
    const cur = key === "industries" ? f.industries : f[key] ?? [];
    const next = { macros: f.macros ?? [], nsectors: f.nsectors ?? [], industries: f.industries, [key]: cur.includes(v) ? cur.filter((x) => x !== v) : [...cur, v] };
    const linked = linkLevels(next, cat.data);
    setF((s) => ({ ...s, macros: linked.macros, nsectors: linked.nsectors, industries: linked.industries }));
    if (linked.removed.length) toast(takenOffLine(linked.removed));
  };
  const removeRule = (k: string) => { const m = byKey.get(k); (m?.variants ? Object.values(m.variants) : [k]).forEach((x) => setRange(x, {})); setOrder((o) => o.filter((x) => x !== k)); };
  const addRule = (m: MetricInfo) => {
    setOrder((o) => (o.includes(m.key) ? o : [...o, m.key]));
    const k = m.variants ? m.variants.now ?? m.key : m.key, start = startRange(byKey.get(k) ?? m);
    if (start.min != null || start.max != null) setRange(k, start);
    setHot(m.key); window.setTimeout(() => setHot((h) => (h === m.key ? null : h)), 1400);
    setPicker(false);
    toast(`Added ${m.label}${start.min != null || start.max != null ? ", starting on its better quarter. Change the range on its card." : ". Set a range on its card."}`);
  };
  // Clear all (task #154: back to the normal screen): every filter, the screens that are on, the name search; a custom ratio the member built stays, as a
  // column, only its filter goes (the formula is their own work)
  const clearAll = () => {
    setF(norm({})); setOrder([]); setFrom(null); setQ(""); setNotHeld(null); setAcc([]);
    if (ratios.some((r) => r.op !== "none")) setRatios(ratios.map((r) => (r.op === "none" ? r : { ...r, op: "none" as const })));
  };
  // task #402: the filter list's checkbox: its column, with every company's figure (no range); unticking takes the rule and its column off
  const showRule = (m: MetricInfo) => { setOrder((o) => (o.includes(m.key) ? o : [...o, m.key])); toast(`${m.label} is shown as a column with every company's figure. Open its arrow to set a range.`); };
  // "Added · Edit" in the filter list (task #144): close the list, open the rules panel, bring that rule's card into view and put the cursor in its From box
  const goToRule = (m: MetricInfo) => {
    setPicker(false); setRulesOpen(true);
    setHot(m.key); window.setTimeout(() => setHot((h) => (h === m.key ? null : h)), 1400);
    window.setTimeout(() => {
      const card = document.querySelector<HTMLElement>(`[data-rule="${m.key}"]`);   // filter keys are lower-case letters, digits and _ (the catalogue)
      card?.scrollIntoView?.({ block: "center", behavior: "smooth" });
      (card?.querySelector<HTMLInputElement>("input[type=number]") ?? card?.querySelector<HTMLElement>("button"))?.focus({ preventScroll: true });
    }, 80);
  };
  // a rule added but with no range yet is still chosen: it is counted and kept until removed or cleared (task #75)
  const nWaiting = rules.filter((k) => { const m = byKey.get(k); return m && !(m.variants ? Object.values(m.variants) : [k]).some((x) => F.ranges[x]); }).length;

  const sortBy = (key: string) => setSort((s) => (s.key === key ? { key, dir: s.dir === "desc" ? "asc" : "desc" } : { key, dir: key === "name" || byKey.get(key)?.better === "lower" ? "asc" : "desc" }));
  const pickCols = (c: string[] | null) => { setCols(c); storeCols(c); };
  const toggleCol = (k: string) => { if (!base.includes(k) && columns.includes(k)) { toast("This column belongs to one of your rules. Remove the rule to hide it."); return; } if (base.includes(k)) pickCols(base.filter((x) => x !== k)); else if (base.length >= MAX_COLS) toast(`Up to ${MAX_COLS} columns at a time.`); else pickCols([...base, k]); };

  const rangeText = (m: MetricInfo | undefined, k: string, r: Range) => {
    if (m?.unit === "flag") return `${m.label}: ${r.min === 1 ? "Yes" : "No"}`;
    const name = SHORT[k] ?? m?.label ?? k, v = (x: number) => (m ? fmtMetric(m, x) : String(x));
    return r.min != null && r.max != null ? `${name} ${v(r.min)} to ${v(r.max)}` : r.min != null ? `${name} above ${v(r.min)}` : `${name} below ${v(r.max!)}`;
  };
  const heldChip = useHeldChip(notHeld, () => setNotHeld(null));
  const chips: { label: string; clear: () => void; title?: string }[] = [
    ...onScreens.map((x) => ({ label: `Screen: ${x.label}`, clear: () => toggleScreen(x) })),
    ...Object.entries(F.ranges as Record<string, Range>).map(([k, r]) => ({ label: rangeText(byKey.get(k), k, r), clear: () => setRange(k, {}),
      title: F.setBy[k] ? `Set by ${F.setBy[k].join(" and ")}${F.setBy[k].length > 1 || f.ranges[k] ? " (the stricter range)" : ""}. Change it and it becomes your own.` : undefined })),
    ...ratios.map((r) => ({ label: r.op === "none" || valueText(r) === "Column" ? `${r.name} (column)` : `${r.name} ${valueText(r)}`, title: ratioSentence(r, byKey), clear: () => setRatios(ratios.filter((x) => x.id !== r.id)) })),
    ...(f.macros ?? []).map((s) => ({ label: `Macro sector: ${s}`, clear: () => pickLevel("macros", s) })), ...(f.nsectors ?? []).map((s) => ({ label: `Sector: ${s}`, clear: () => pickLevel("nsectors", s) })),
    ...f.sectors.map((s) => ({ label: s, clear: () => toggle("sectors", s) })), ...f.industries.map((s) => ({ label: s, clear: () => toggle("industries", s) })),
    ...f.indices.map((s) => ({ label: data?.indices.find((i) => i.code === s)?.label || s, clear: () => toggle("indices", s) })), ...F.caps.map((s) => ({ label: `${s} cap`, clear: () => toggle("caps", s) })),
    ...F.bands.map((s) => ({ label: `FinLit Prism: ${BAND_WORD[s] ?? s}`, clear: () => toggle("bands", s) })),
    ...(notHeld ? [{ label: heldChip, clear: () => setNotHeld(null) }] : []),
  ];

  const nFiltersOn = chips.filter((c) => !c.label.endsWith(" (column)")).length;   // task #383: the filters on, counted on the folded Show filters (the search is not a filter)
  const nOn = nFiltersOn + (q.trim() ? 1 : 0);   // what Clear all takes away; a ratio shown as a column is not a filter

  // a ready-made screen turns on or off; several can be on, and each adds its filters to the reader's and to the other screens' (task #64 P-4)
  const toggleScreen = (s: ReadyScreen) => {
    const was = (f.on ?? []).includes(s.id);
    setF((x) => ({ ...x, on: was ? (x.on ?? []).filter((id) => id !== s.id) : [...(x.on ?? []), s.id] }));
    if (!was && s.state?.ranges) setOrder((o) => [...o, ...Object.keys(s.state!.ranges!).map(baseOf).filter((k) => !o.includes(k))]);
    setPg({ k: "", p: 0 });
    const n = (f.on ?? []).length + (was ? -1 : 1);
    toast(was ? `${s.label} turned off: only its own filters went.` : n > 1 || nActive ? `${s.label} added its filters to yours (${n} ${n === 1 ? "screen" : "screens"} on). Turn it off to take away only its own.` : `${s.label} is on. Its filters are under Your rules; add your own on top.`);
  };
  const allOff = () => { setF((x) => ({ ...x, on: [] })); setPg({ k: "", p: 0 }); toast("All ready-made screens are off. Your own rules stay."); };
  const openSaved = (s: SavedScreen) => { const n = norm(s.state as Partial<PState>); setF(n); setPtab("rules");   /* task #243: its rules show in Your rules */ setOrder(Object.keys(n.ranges).map(baseOf)); if (n.sort) setSort({ key: n.sort, dir: n.dir || "desc" }); if (n.cols?.length) pickCols(n.cols); setFrom(s.name); toast(`Opened “${s.name}”.`); };
  // Save screen keeps it quiet; "Tell me when a company joins" saves it with messages on: after each close the member gets a message (the site's inbox; no e-mail since 19 Nov 2026)
  // naming the companies that joined or left it (file 04 §9). Messages need an account, so a visitor is asked to sign in first.
  // task #660 T (08-ab4): "Saved screens" opens My screens itself (it opened the Everyday group); a delete can be undone for a while
  const [mineAsk, setMineAsk] = useState(0);
  const [gone, setGone] = useState<{ s: SavedScreen; at: number } | null>(null);
  const goneT = useRef<number>(0);
  const delSaved = (n: string) => {
    const at = saved.findIndex((x) => x.name === n); if (at < 0) return;
    const s = saved[at]; screens.remove(n); setGone({ s, at }); toast(`Deleted “${n}”. Undo is under My screens.`);
    window.clearTimeout(goneT.current); goneT.current = window.setTimeout(() => setGone(null), 15000);
  };
  const undoDel = () => { if (!gone) return; screens.restore(gone.s, gone.at); toast(`“${gone.s.name}” is back.`); window.clearTimeout(goneT.current); setGone(null); };
  useEffect(() => () => window.clearTimeout(goneT.current), []);
  const save = () => {
    const n = saveName.trim(); if (!n || !nRun) { toast("Add a rule and a name first."); return; }
    const max = limitsFor(uiPlan).screens; if (saved.length >= max && !saved.some((s) => s.name === n)) { toast(`Your plan keeps up to ${max} screens. Delete one under My screens first.`); return; }
    const tell = saveOpen === "tell";
    // task #660 T (08-ab2): an accounting-check chip that is on is a rule, so it is saved too, as the number rule it stands for (the same filter the chip
    // sends; the saved-screen messages read it from the same figures), and the screen comes back with it as a rule
    const state = accOn.length ? { ...f, ranges: withChecks({ filters: f.ranges }, accOn).filters } : f;
    screens.save(n, { ...state, sort: sort.key, dir: sort.dir, cols: cols ?? undefined } as never, max, tell); setSaveName(""); setSaveOpen(null);
    toast(tell ? `Saved “${n}”. After each close we send you a message naming the companies that join or leave it.` : `Saved “${n}”. It is under Ready-made screens, My screens.`);
  };
  const openSave = (mode: "save" | "tell") => {
    if (mode === "tell" && !user) { toast("Sign in to get a message when a company joins your screen."); nav(`/login?next=${encodeURIComponent("/screener" + (params.get("s") ? `?s=${params.get("s")}` : ""))}`); return; }
    setSaveName((x) => x || from || ""); setSaveOpen(saveOpen === mode ? null : mode);
  };

  const [webgl, setWebgl] = useState(false);
  useEffect(() => { if (supports3d()) return whenIdle(() => setWebgl(true)); }, []);
  const cloud = useMemo(() => {
    const cs = shown.filter((k) => byKey.get(k)?.unit !== "flag" && rows.filter((r) => typeof r.v[k] === "number").length >= 5).slice(0, 3);
    if (cs.length < 3) return null;
    const pts = rows.filter((r) => cs.every((k) => typeof r.v[k] === "number" && isFinite(r.v[k] as number)))
      .map((r) => ({ id: r.symbol, label: `${r.symbol}: ${cs.map((k) => `${byKey.get(k)?.label} ${fmtMetric(byKey.get(k)!, r.v[k])}`).map(afterDot).join(" · ")}`, x: r.v[cs[0]] as number, y: r.v[cs[1]] as number, z: r.v[cs[2]] as number }));
    return pts.length >= 5 ? { pts, axes: cs.map((k) => byKey.get(k)?.label || k) as [string, string, string] } : null;
  }, [rows, shown.join(","), byKey]); // eslint-disable-line react-hooks/exhaustive-deps
  // green and red: the best and the weakest quarter of ALL listed companies on that column (file 04 §5), from the catalog's quartiles
  const heat = useMemo(() => { const out: Record<string, [number, number]> = {}; byKey.forEach((m, k) => { if (m.stats?.p25 != null && m.stats.p75 != null) out[k] = [m.stats.p25, m.stats.p75]; }); return out; }, [byKey]);
  const tone = (k: string, v: number | null) => cellTone(byKey.get(k), heat[k], v);
  const dflt = useMemo(() => standardColumns(data), [data]);
  // the colour note shows only while a column beyond the standard set is on the table and carries a green or red cell (task #73)
  const coloured = useMemo(() => colourColumns(shown, dflt, byKey, heat, rows), [shown.join(","), dflt, byKey, heat, rows]); // eslint-disable-line react-hooks/exhaustive-deps
  const err = res.error as { status?: number; body?: { plan?: string; detail?: string } } | null;

  // the one Sector filter (task #74): the industry list, named Sector; a sector picked from an older link stays part of it
  const industryNames = useMemo(() => new Set((data?.industries || []).map((x) => x.name)), [data]);
  const legacySectors = useMemo(() => f.sectors.filter((s) => !industryNames.has(s)), [f.sectors, industryNames]);
  const toggleSector = (k: string) => (f.sectors.includes(k) ? toggle("sectors", k) : pickLevel("industries", k));
  const nSector = f.industries.length + f.sectors.length;
  // task #259: the Sector list follows the macro sectors picked, the Industry list both; each option's count follows the other filters set (SHARED §1)
  const facets = res.data?.facets;
  const countOf = (level: "macro" | "nsector" | "industry", name: string, n: number) => (facets ? facets[level][name] ?? 0 : n);
  const pickedMacros = f.macros ?? [], pickedNs = f.nsectors ?? [];
  const macroItems = useMemo(() => (data?.macros ?? []).map((x) => ({ key: x.name, label: x.name, n: countOf("macro", x.name, x.n) })), [data, facets]); // eslint-disable-line react-hooks/exhaustive-deps
  const nsItems = useMemo(() => (data?.nseSectors ?? []).filter((x) => !pickedMacros.length || pickedMacros.includes(x.macro ?? "")).map((x) => ({ key: x.name, label: x.name, n: countOf("nsector", x.name, x.n) })), [data, facets, pickedMacros.join("|")]); // eslint-disable-line react-hooks/exhaustive-deps
  const industryItems = useMemo(() => [...legacySectors.map((s) => ({ key: s, label: s, n: data?.sectors.find((x) => x.name === s)?.n ?? 0 })),
    ...(data?.industries || []).filter((x) => (!pickedMacros.length || pickedMacros.includes(x.sector ?? "")) && (!pickedNs.length || pickedNs.includes(x.nseSector ?? ""))).map((x) => ({ key: x.name, label: x.name, n: countOf("industry", x.name, x.n) }))],
  [legacySectors, data, facets, pickedMacros.join("|"), pickedNs.join("|")]); // eslint-disable-line react-hooks/exhaustive-deps

  const funnel = res.data?.funnel ?? [];
  const stepOf = (k: string) => funnel.find((s) => s.key === k);
  const tight = funnel.find((s) => s.after === 0);
  const removeStep = (k: string) => { if (k === "held") setNotHeld(null); else if (k === "size") setF((s) => ({ ...s, caps: [] })); else if (k === "sector" || k === "industry") setF((s) => ({ ...s, sectors: [], industries: [] })); else if (k === "macro") setF((s) => ({ ...s, macros: [] })); else if (k === "nsector") setF((s) => ({ ...s, nsectors: [] })); else if (k === "index") setF((s) => ({ ...s, indices: [] })); else if (k === "band") setF((s) => ({ ...s, bands: [] })); else if (k === "model") setF((s) => ({ ...s, model: undefined })); else removeRule(baseOf(k)); };
  const stepName = (k: string) => STEP_NAME[k] ?? ratios.find((r) => r.id === k)?.name ?? byKey.get(k)?.label ?? k;

  const panelRow = (r: (typeof rows)[number]): PanelRow => ({ symbol: r.symbol, name: r.name, sector: r.sector, price: r.v.price ?? null });
  const step = useCallback((d: 1 | -1) => {
    if (!chart) return;
    const i = rows.findIndex((r) => r.symbol === chart.symbol), n = rows[i + d];
    if (i >= 0 && n) { setChart(panelRow(n)); return; }
    if (d === 1 && (page + 1) * PAGE < total && !res.data?.capped) { setStepTo("first"); setPage(page + 1); }   // the next page follows
    else if (d === -1 && page > 0) { setStepTo("last"); setPage(page - 1); }
  }, [chart, rows, page, total, res.data?.capped]); // eslint-disable-line react-hooks/exhaustive-deps
  useEffect(() => { if (stepTo && rows.length && !res.isFetching) { setChart(panelRow(stepTo === "first" ? rows[0] : rows[rows.length - 1])); setStepTo(null); } }, [rows, stepTo, res.isFetching]); // eslint-disable-line react-hooks/exhaustive-deps
  const closeChart = () => { const s = chart?.symbol; setChart(null); window.setTimeout(() => Array.from(document.querySelectorAll<HTMLElement>(".ssw-t tbody tr[data-sym]")).find((t) => t.dataset.sym === s)?.focus(), 0); };

  const listed = data ? nf(data.total, 0) : "…";
  // Every group of filters with its count, up front (task #64, S-1): readers see how much they can filter without a click
  const numGroups = (data?.groups ?? []).map((g) => ({ ...g, n: g.metrics.filter((m) => !m.hidden).length })).filter((g) => g.n > 0);
  const nFilters = numGroups.reduce((a, g) => a + g.n, 0);
  // task #415: the filters the dropdown list holds with their own range (shown, not locked); their range card is drawn only there
  const inTopics = new Set(numGroups.flatMap((g) => g.metrics.filter((m) => !m.hidden && !m.locked).map((m) => m.key)));
  const asOfLine = useScreenerDateLine();   // task #542 (item 18): the screener family's one date line
  const datesLoading = useScreenerDates().isLoading;
  const headline = useHeadline(useHeadWide());   // task #660 (G4): the title card's figures, at 1280 px and wider
  // task #542 (M9b): while the list loads the heading and lines say so in words, never "…" in place of a count
  const nRun = nActive + accOn.length;   // Phase 2 pack 05: an accounting-check chip that is on is a rule too
  const sub = !data ? "Loading every listed company and its figures…" : nRun === 0 ? `every listed company, ${sort.key === "market_cap" && sort.dir === "desc" ? "biggest first" : "sorted by " + (SHORT[sort.key] ?? byKey.get(sort.key)?.label ?? "name")} · Of ${listed} listed`
    : `match all ${nRun} ${nRun === 1 ? "rule" : "rules"} · Of ${listed} listed${onScreens.length ? ` · ${capFirst(onScreens.length)} ready-made ${onScreens.length === 1 ? "screen" : "screens"} on` : ""}${from ? ` · Started from ${from}` : ""}`;
  const stdCount = shown.filter((k) => base.includes(k)).length, ruleCount = shown.length - stdCount;

  // the pieces a phone shows in another place than a computer (task #660, F1): Save and the messages, the accounting checks, the list of columns
  const saveActs = (
              <div className="ssw-acts">
                <span className="ssw-pop">{/* task #500: the (i) sits in the Save screen box, beside the button (not inside it), so it still opens while the button waits for a rule */}
                  <span className="ssw-savebx"><button type="button" className="btn" aria-expanded={saveOpen === "save"} onClick={() => openSave("save")} disabled={!nRun} aria-describedby={nRun ? undefined : "ssw-saveh"}><Icon name="star" />Save screen</button>
                    <SaveScreenInfo max={limitsFor(uiPlan).screens} signedIn={!!user} /></span>
                  <button type="button" className="btn" aria-expanded={saveOpen === "tell"} onClick={() => openSave("tell")} disabled={!nRun} aria-describedby={nRun ? undefined : "ssw-saveh"}><Icon name="bell" />Tell me when a company joins</button>
                  {/* task #660 T (08-ab2): why the two buttons wait, in view (it was only a hover title, which a phone never shows) */}
                  {!nRun && !cat.isError && <small className={"ssw-saveh" + (data ? "" : " room-kept")} id="ssw-saveh" data-testid="ssw-saveh">Add a rule first to save this screen or get messages.</small>}
                  {saveOpen && <span className="ssw-popb" role="group" aria-label={saveOpen === "tell" ? "Tell me when a company joins" : "Save screen"}>
                    {saveOpen === "tell" && <small className="ssw-popn">After each close you get a message in the site's inbox (the bell) naming the companies that joined or left this screen. Messages only; turn them off under My screens.</small>}
                    <input value={saveName} onChange={(e) => setSaveName(e.target.value)} placeholder="Name this screen" aria-label="Screen name" maxLength={40} autoFocus onKeyDown={(e) => { if (e.key === "Enter") save(); if (e.key === "Escape") setSaveOpen(null); }} />
                    <button type="button" className="btn primary" onClick={save}>{saveOpen === "tell" ? "Save and tell me" : "Save"}</button></span>}</span>
              </div>
  );
  const checksBar = <>
            {cat.isLoading && <div className="room-kept" aria-hidden="true"><ChecksBar on={[]} n={null} of={null} locked toggle={() => {}} /></div>}{/* task #918: the checks' room, so the table keeps its place when they come */}
            {data?.p2Checks && <ChecksBar on={accOn} n={res.data ? total : null} of={data.total} locked={P2_KEYS.some((k) => byKey.get(k)?.locked)}
              toggle={(id) => { if (P2_KEYS.some((k) => byKey.get(k)?.locked)) { ask(PLAN_FOR_SCREENER, "The accounting checks are part of every paid plan."); return; } setAcc((a) => (a.includes(id) ? a.filter((x) => x !== id) : [...a, id])); setPg({ k: "", p: 0 }); }} />}
  </>;
  const columnList = data && <>
                  <label className="scr-find sm" style={{ margin: "0 0 8px" }}><Icon name="search" /><input value={colFind} onChange={(e) => setColFind(e.target.value)} placeholder="Find a column" aria-label="Find a column" /></label>
                  {data.groups.map((g) => { const ms = (colFind.trim() ? rankMetrics(g.metrics, colFind) : g.metrics).filter((m) => !m.hidden || m.p2 || columns.includes(m.key)); return ms.length ? <div key={g.id}><div className="label">{g.label}</div>{ms.map((m) => <label key={m.key} className={m.locked ? "is-locked" : ""}><input type="checkbox" checked={columns.includes(m.key)} disabled={m.locked} onChange={() => toggleCol(m.key)} />{m.label}{m.locked && <Icon name="lock" />}</label>)}</div> : null; })}
  </>;
  const pricesDay = asOfLine?.split(" · ").find((x) => x.startsWith("Prices")), whichTo = whichAnchor("/screener");

  return (
    <>
      <div className={"wrap ssw" + (phone ? " lp660-page" : "")} style={{ paddingTop: phone ? 12 : 22 }}>
        {/* task #243 (pack H): the site's page header with the four screener boxes */}
        {phone ? <>
          <ListHead title="Stock screener" about={STOCK_DESC} line={<span aria-live="polite">{res.data ? `${nf(total, 0)} ${total === 1 ? "company" : "companies"}${nRun ? ` of ${listed}` : ""}` : "Loading the companies"}{pricesDay ? ` · ${pricesDay}` : ""}</span>} />
          <ListBar on={nFiltersOn + (q.trim() ? 1 : 0)} open={rulesOpen ? tab : null} controls="ssw-rules" onOpen={(t) => { setTab(t); setRulesOpen(true); }} />
        </> : <ScreenerHead title="Stock screener" desc={STOCK_DESC} date={asOfLine} dateLoading={datesLoading} figures={screenerFigures(headline)} />}


        {!phone && <button type="button" className={"btn ssw-rtoggle" + (rulesOpen ? "" : " min")} aria-expanded={rulesOpen} aria-controls="ssw-rules" onClick={() => setRulesOpen(!rulesOpen)}>
          <span className="ssw-rt-ico" aria-hidden="true"><Icon name="layers" /></span><b>Filters</b>{nActive + nWaiting ? ` (${nActive + nWaiting})` : ""}{onScreens.length ? ` · ${capFirst(onScreens.length)} ${onScreens.length === 1 ? "screen" : "screens"} on` : ""} · {capFirst(res.data ? `${nf(total, 0)} companies` : "Loading")} <i aria-hidden="true">{rulesOpen ? "▴" : "▾"}</i></button>}

        {notHeld && <TraitsFrom slug={notHeld} />}
        <div className={"ssw-work" + (rulesOpen ? "" : " rules-min")} style={{ "--side-w": `${sideW || SIDE.def}px` } as React.CSSProperties}>
          {/* task #383: hidden filters leave a slim vertical "Show filters" on the left (wide screens), as on the Mutual Fund Screener; the table takes the width */}
          {!rulesOpen && <button type="button" className="ssw-showf" onClick={() => setRulesOpen(true)} aria-expanded="false" aria-controls="ssw-rules"><Icon name="panel" /><span>Show filters</span>{nFiltersOn > 0 && <b aria-label={`${nFiltersOn} on`}>{nFiltersOn}</b>}</button>}
          {phone && rulesOpen && <div className="fb-scrim" aria-hidden="true" onClick={() => setRulesOpen(false)} />}
          <aside id="ssw-rules" className={"card ssw-rules" + (rulesOpen ? " open" : "") + (phone ? " lp660-sheet" : "")} aria-label={phone ? "Filters, sort and columns" : "Filters"}>
            {phone && <SheetTabs tab={tab} onTab={setTab} onClose={() => setRulesOpen(false)} />}
            {phone && tab === "sort" && <SortList value={sort.key} dir={sort.dir} onPick={sortBy}
              items={[...new Set(["market_cap", "ret_1d", "price", "name", ...shown])].filter((k) => k === "name" || (byKey.get(k) && !byKey.get(k)!.locked)).map((k) => ({ v: k, label: k === "name" ? "Name" : k === "ret_1d" ? "Day's change" : k === "price" ? "Price" : SHORT[k] ?? TECH_HEAD[k] ?? byKey.get(k)!.label }))} />}
            {phone && tab === "columns" && <div className="scr-colmenu lp660-cols" role="group" aria-label="Columns">{columnList}</div>}
            <div className="lp660-filters" hidden={phone && tab !== "filters"}>
            {phone && <label className="ssw-size-q srt-find"><Icon name="search" /><span className="sr">Search the results by name or symbol</span><input type="search" value={q} onChange={(e) => setQ(e.target.value)} placeholder="Company name or symbol" /></label>}
            {/* task #243 (pack S, v3): a calm header row (the label and the minimise button), then the three tabs on their own row */}
            {/* task #383: on a wide screen "Hide filters", as on the Mutual Fund Screener; on a phone the drawer keeps its × */}
            <div className="ssw-rh xsp-rh"><h2>Filters</h2>
              <button type="button" className="btn sm ssw-hidef" onClick={minimizeRules} aria-controls="ssw-rules" aria-expanded={rulesOpen} title="Hide the filters (your rules stay on)">Hide filters</button>
              <button type="button" className="ssw-rmin" onClick={minimizeRules} aria-controls="ssw-rules" aria-expanded={rulesOpen} aria-label="Minimize filters" title="Minimize filters (your rules stay on)"><Icon name="close" size={16} /></button></div>
            <SizeNote link={!!init.current.moved} saved={saved.some((x) => !!x.sizesMoved)} />
            <PanelTabs tab={ptab} setTab={setPtab} nOn={onScreens.length} nReady={ready.data?.screens.length ?? null} />
            <div role="tabpanel" id="xsp-p-rules" aria-labelledby="xsp-t-rules" hidden={ptab !== "rules"} className="xsp-panel">
            {(nActive > 0 || rules.length > 0) && <p className="xsp-clear"><button type="button" className="lnk" onClick={clearAll}>Clear all</button></p>}
            <ReadyOn screens={onScreens} onOff={(id) => { const x = onScreens.find((o) => o.id === id); if (x) toggleScreen(x); }} />
            {nWaiting > 0 && <p className="ssw-wait" role="status">{nWaiting} {nWaiting === 1 ? "rule has" : "rules have"} no range yet: set one on {nWaiting === 1 ? "its card" : "their cards"} to narrow the list.</p>}
            {nActive === 0 || !funnel.length
              ? <p className="ssw-funnel-0">{data ? `All ${listed} companies.` : "Loading the companies."} Each rule narrows the list; this line then shows how many are left after each one.</p>
              : <ol className="ssw-funnel" aria-label="What is left after each rule"><li><b>{listed}</b></li>{funnel.map((s) => <li key={s.key} title={`after ${stepName(s.key)}`}><span aria-hidden="true">→</span><b>{nf(s.after, 0)}</b><span className="sr"> after {stepName(s.key)}</span></li>)}</ol>}
            {cat.isError && <div className="state"><p>The filters are not available right now. Please try again in a moment.</p><button className="btn" onClick={() => cat.refetch()}>Try again</button></div>}
            {cat.isLoading && <RowSkeleton label="Loading the filters: size, sector, valuation, growth, debt, ownership and price trend…" rows={6} rowHeight={36} />}
            {data && <>
              {/* task #364: the search over every filter, near the top; it narrows the topic groups below at once (Enter opens the full list) */}
              <label className="ssw-size-q srt-find"><Icon name="search" /><span className="sr">Search every filter</span><input type="search" placeholder="Search filters: debt, ROE…" value={find}
                onChange={(e) => setFind(e.target.value)} onKeyDown={(e) => { if (e.key === "Enter") { e.preventDefault(); setPicker({ q: find }); } }} /></label>
              {/* task #660 (27 Dec 2026, B7): while a filter is searched for, the blocks between the box and the matches step aside, so the matches show right under it */}
              <p className="srt-grp" hidden={finding}>Start here</p>
              <div className="ssw-sec ssw-start" hidden={finding}><h3>Market cap</h3>
                <div className="ssw-chips" role="group" aria-label="Market cap">{data.caps.map((c) => <button key={c.name} type="button" className="ssw-chip" aria-pressed={F.caps.includes(c.name)} onClick={() => toggle("caps", c.name)}><b>{c.name}</b> <span>{nf(c.n, 0)}</span></button>)}</div>
                <p className="ssw-note">{CAP_BUCKETS.map((b) => `${b.short} ${b.range.replace(/^(Above|Below)/, (w) => w.toLowerCase())}`).map(afterDot).join(" · ")}</p></div>
              <div className="ssw-sec ssw-start" hidden={finding}><h3 className="sr">Sector, industry and index</h3>
                {!!data.macros?.length && <Fold id="macro" named title="Macro sector" summary={pickedMacros.length ? `${pickedMacros.length} picked` : `All ${data.macros?.length ?? 12}`} open={folds.macro ?? pickedMacros.length > 0} setOpen={(o) => setFolds((x) => ({ ...x, macro: o }))}>
                  <Checks items={macroItems} picked={pickedMacros} toggle={(k) => pickLevel("macros", k)} /></Fold>}
                {!!data.nseSectors?.length && <Fold id="nsector" named title="Sector" summary={pickedNs.length ? `${pickedNs.length} picked` : `All ${pickedMacros.length ? nsItems.length : data.nseSectors?.length ?? 22}`} open={folds.nsector ?? pickedNs.length > 0} setOpen={(o) => setFolds((x) => ({ ...x, nsector: o }))}>
                  <Checks search items={nsItems} picked={pickedNs} toggle={(k) => pickLevel("nsectors", k)} /></Fold>}
                <Fold id="industry" named title="Industry" summary={nSector ? `${nSector} picked` : `All ${pickedMacros.length || pickedNs.length ? industryItems.length : data.industries.length}`} open={folds.industry ?? nSector > 0} setOpen={(o) => setFolds((x) => ({ ...x, industry: o }))}>
                  <Checks search items={industryItems} picked={[...f.industries, ...f.sectors]} toggle={toggleSector} /></Fold>
                {data.indices.length > 0 && <Fold id="index" title="Index" summary={f.indices.length ? `Index: ${f.indices.map((c) => data.indices.find((i) => i.code === c)?.label ?? c).join(", ")}` : `Index: any (${data.indices.length} lists)`} open={folds.index ?? f.indices.length > 0} setOpen={(o) => setFolds((x) => ({ ...x, index: o }))}>
                  <Checks items={data.indices.map((x) => ({ key: x.code, label: x.label, n: x.n }))} picked={f.indices} toggle={(k) => toggle("indices", k)} /></Fold>}</div>
              {/* task #364: quick shortlist: the ready-made screens and the member's saved screens, one tap from here */}
              <p className="srt-grp" hidden={finding}>Quick shortlist</p>
              <div className="srt-quick" hidden={finding}>
                <button type="button" className="srt-qrow" onClick={() => setPtab("ready")}><span><b>Ready-made screens</b><small>{ready.data ? `${ready.data.screens.length} screens · Pick one to apply` : "Pick one to apply"}{onScreens.length ? ` · ${capFirst(onScreens.length)} on` : ""}</small></span><Icon name="chevronRight" size={16} /></button>
                <button type="button" className="srt-qrow" onClick={() => { setMineAsk((n) => n + 1); setPtab("ready"); }}><span><b>Saved screens</b><small>{saved.length ? `${saved.length} saved` : "None saved yet"}</small></span><Icon name="chevronRight" size={16} /></button>
              </div>
              <div className="ssw-sec ssw-rulesec"><h3 className="sr">Rules on numbers</h3>
                {onScreens.filter((x) => !x.state).map((x) => <div key={x.id} className="ssr-rule ssr-model" role="group" aria-label={`Screen on FinLit Prism: ${x.label}`}><div className="ssr-rt"><b>{x.label}</b>
                  <button type="button" className="ssr-x" aria-label={`Turn off ${x.label}`} onClick={() => toggleScreen(x)}>×</button></div>
                  <p className="ssr-say">{x.says}. Its cut-offs stay on the server.</p></div>)}
                {stepOf("model") && <p className="ssr-cnt">The screens on FinLit Prism keep <b>{nf(stepOf("model")!.after, 0)}</b> of {nf(stepOf("model")!.before, 0)}</p>}
                {/* task #415: a filter in the list below keeps its range card only in its dropdown; a card shows here only for a rule the list cannot hold */}
                {rules.filter((k) => !inTopics.has(k)).map((k) => { const m = byKey.get(k); if (!m) return null; const rk = ruleKey(m), cur = byKey.get(rk) ?? m;
                  return <RuleCard key={k} m={m} cur={cur} r={F.ranges[rk] || {}} set={(r) => setRange(rk, r)} remove={() => removeRule(k)} ask={ask} hot={hot === k}
                    period={periodOf(m)} setPeriod={(p) => setPeriod((x) => ({ ...x, [m.key]: p }))} count={stepOf(rk)} />; })}
                {ratios.map((r) => <div key={r.id} className="ssr-rule ssr-ratio" role="group" aria-label={`Custom ratio: ${r.name}`}><div className="ssr-rt"><b>{r.name}</b>
                  <button type="button" className="lnk" onClick={() => openRatio(r)}>Change</button><button type="button" className="ssr-x" aria-label={`Remove ${r.name}`} onClick={() => setRatios(ratios.filter((x) => x.id !== r.id))}>×</button></div>
                  <p className="ssr-say">{byKey.get(r.num)?.label ?? r.num} ÷ {byKey.get(r.den)?.label ?? r.den} · {capFirst(valueText(r))}</p>
                  {stepOf(r.id) && <p className="ssr-cnt">keeps <b>{nf(stepOf(r.id)!.after, 0)}</b> of {nf(stepOf(r.id)!.before, 0)}</p>}</div>)}
                <p className="srt-total"><b>{nf(nFilters, 0)} filters</b> in {numGroups.length} groups</p>
                <RuleTopics groups={numGroups} q={find} has={(k) => rules.includes(k) || !!F.ranges[k]} show={showRule} hide={(m) => removeRule(m.key)} ask={ask}
                  rangedKeys={Object.keys(F.ranges).map(baseOf)} focus={hot}
                  range={(m) => { const rk = ruleKey(m), cur = byKey.get(rk) ?? m;
                    return <RuleCard m={m} cur={cur} r={F.ranges[rk] || {}} set={(r) => setRange(rk, r)} remove={() => removeRule(m.key)} ask={ask} hot={hot === m.key}
                      period={periodOf(m)} setPeriod={(p) => setPeriod((x) => ({ ...x, [m.key]: p }))} count={stepOf(rk)} />; }} />
                <button type="button" className="btn ssw-add" onClick={() => setPicker({ q: find })}>+ Add a rule</button>
                <form className="ssw-typed" onSubmit={(e) => { e.preventDefault(); const r = parseRules(typed, (k) => byKey.has(k)); setTypedErr(r.errors); const ok = Object.entries(r.ranges).filter(([k]) => !byKey.get(k)?.locked);
                  const lockedOnes = Object.keys(r.ranges).filter((k) => byKey.get(k)?.locked); if (lockedOnes.length) setTypedErr((x) => [...x, `${lockedOnes.map((k) => byKey.get(k)!.label).join(", ")}: part of a higher plan.`]);
                  if (ok.length) { setF((o) => ({ ...o, ranges: { ...o.ranges, ...Object.fromEntries(ok) } })); setOrder((o) => [...o, ...ok.map(([k]) => baseOf(k)).filter((k) => !o.includes(k))]); setPg({ k: "", p: 0 }); if (!r.errors.length && !lockedOnes.length) setTyped(""); } }}>
                  <label className="sr" htmlFor="ssw-type">Type rules</label>
                  <input id="ssw-type" value={typed} onChange={(e) => setTyped(e.target.value)} placeholder="Or type: pe < 20 and roe > 15" aria-describedby="ssw-type-h" autoComplete="off" />
                  <p id="ssw-type-h">Names or short forms (pe, pb, roe, roce, debt, yield, mcap, price, sales3y, profit3y, 1d, 1m, 3m, 6m, 1y, high{prismOnly ? ", prism" : ""}) with &lt; or &gt;. Press Enter. For “or” and brackets use the <Link to="/query-builder">Query builder</Link>.</p>
                  {typedErr.map((m) => <p key={m} className="ssw-err" role="alert">{m}</p>)}
                </form>
              </div>
            </>}
            </div>
            <div role="tabpanel" id="xsp-p-ready" aria-labelledby="xsp-t-ready" hidden={ptab !== "ready"} className="xsp-panel">
              <ReadyScreens plan={plan} prism={prismOnly} on={f.on ?? []} total={res.data ? total : null} onToggle={toggleScreen} onAllOff={allOff} saved={saved} onOpenSaved={openSaved} onDeleteSaved={delSaved} ask={ask} mineAsk={mineAsk} undo={gone && { name: gone.s.name, run: undoDel }}
          onNotify={user ? (n, on) => { screens.setNotify(n, on); toast(on ? `Messages on for “${n}”: after each close we name the companies that join or leave it.` : `Messages off for “${n}”.`); } : undefined} />
            </div>
            <div role="tabpanel" id="xsp-p-ratio" aria-labelledby="xsp-t-ratio" hidden={ptab !== "ratio"} className="xsp-panel xsp-ratio">
              <p className="xsp-ratio-in">Make your own figure. Divide one figure by another, such as cash by market cap. It becomes a column you can sort, and a filter when you set a condition. Up to 3 at a time.</p>
                {crGold ? <div className="ssw-rl" role="group" aria-label="Custom ratio">
                  <b>Custom ratio</b>
                  <small>Divide one figure by another, such as cash by market cap. It becomes a column, and a filter if you set a condition. Up to 3 at a time.</small>
                  {ratios.length > 0 && <ul className="ssw-rlon">{ratios.map((r) => <li key={r.id}><button type="button" onClick={() => openRatio(r)} aria-label={`Change ${r.name}`}><span><b>{r.name}</b><small>{byKey.get(r.num)?.label ?? r.num} ÷ {byKey.get(r.den)?.label ?? r.den}</small></span><em>{valueText(r)}</em></button></li>)}</ul>}
                  <button type="button" className="btn primary ssw-rb" onClick={() => openRatio()} disabled={ratios.length >= 3} title={ratios.length >= 3 ? "You have 3 ratios on, the most at one time. Remove one to add another." : undefined}><Icon name="percent" />+ Build a ratio</button>
                  {ratios.length === 0 && <div className="ssw-rlex"><small>Examples</small>{RATIO_EXAMPLES.filter((x) => byKey.has(x.num) && byKey.has(x.den)).map((x) => <button key={x.name} type="button" className="lnk" onClick={() => openRatio({ name: x.name, num: x.num, den: x.den, show: x.show, op: "gt" })}>{x.name}</button>)}</div>}
                  <div className="ssw-rlex"><small>My ratios ({savedRatios.length})</small>{savedRatios.length === 0 ? <span className="muted">None saved yet. Save one from the drawer.</span>
                    : savedRatios.map((x) => <span key={x.name} className="ssw-rlmy">{x.name} <button type="button" className="lnk" onClick={() => openRatio(x)}>Use</button><button type="button" className="ssr-x" aria-label={`Delete ${x.name} from My ratios`} onClick={() => setSavedRatios(savedRatios.filter((y) => y.name !== x.name))}>×</button></span>)}</div>
                </div> : <div className="ssw-rl ssw-crlock" role="group" aria-label="Custom ratio, comes with Gold and Platinum">
                  <b>Custom ratio <span className="ssr-tier gold">GOLD</span></b>
                  <small>Divide one figure by another, such as cash by market cap or borrowings by market cap, and screen on the result. Custom ratios come with Gold and Platinum.</small>
                  <Link to="/plans#gold" className="btn ssw-rb">See what Gold adds</Link>
                </div>}
            </div>
            </div>
            <button type="button" className="btn primary ssw-rdone" onClick={minimizeRules}>Show {res.data ? `${nf(total, 0)} companies` : "the results"}</button>
          </aside>
          {rulesOpen && <SplitDivider width={sideW || SIDE.def} set={resizeRules} />}

          <section className="card ssw-res" aria-label="Results">
            {pausedRatios > 0 && <p className="ssw-crnote" role="status">This screen uses a custom ratio, which comes with Gold and Platinum. The rest of its rules are applied.</p>}
            {!phone && <div className="ssw-rhd">
              <div className="ssw-ttl"><h2 aria-live="polite">{res.isLoading || !res.data ? "Companies" : <><b>{nf(total, 0)}</b> {total === 1 ? "company" : "companies"}</>}</h2><p className="ssw-sub">{sub}</p></div>
              {saveActs}
            </div>}
            {chips.length > 0 && <div className="ssw-actv" aria-label="Your rules">{chips.map((c) => <span key={c.label} className={"ssw-a" + (c.label.startsWith("Screen: ") ? " is-screen" : "")} title={c.title}>{c.label}<button type="button" onClick={c.clear} aria-label={`Remove ${c.label}`}>×</button></span>)}
              {nOn >= 2 && <button type="button" className="ssw-clear" onClick={clearAll} aria-label={`Clear all ${nOn} filters`}>Clear all</button>}</div>}
            {!phone && checksBar}
            {!phone && <div className="ssw-tbar">
              <input className="ssw-srch" type="search" value={q} onChange={(e) => setQ(e.target.value)} placeholder="Search by name or symbol" aria-label="Search the results by name or symbol" />
              <span className="ssw-sp" />
              {res.data && total > 0 && <span className="ssw-pg">{nf(page * PAGE + 1, 0)}–{nf(Math.min(total, page * PAGE + rows.length), 0)} of {nf(total, 0)}</span>}
              <span className="scr-cm" ref={colBox}><button type="button" className="btn" aria-expanded={colMenu} onClick={() => setColMenu(!colMenu)}><Icon name="table" />Columns{data ? ` · ${columns.length}` : ""} ▾</button>
                {colMenu && data && <div className="scr-colmenu pl-colmenu" role="menu">
                  {columnList}
                  <div className="scr-cm-f"><button className="alx-link" onClick={() => pickCols(null)}>Back to the standard set</button><button type="button" className="btn primary" onClick={() => setColMenu(false)}>Done</button></div></div>}</span>
            </div>}
            {res.isError && err?.status !== 403 ? <div className="state"><h2>The screener is unavailable right now</h2><p>Please try again in a moment.</p><button className="btn" onClick={() => res.refetch()}>Try again</button></div>
              : res.isError ? <div className="state"><h2>That rule is part of a higher plan</h2><p>{err?.body?.detail}</p><button className="btn primary" onClick={() => ask((err?.body?.plan as Plan) || PLAN_FOR_SCREENER, err?.body?.detail || "")}>See the plan</button></div>
              : !res.data ? <RowSkeleton label="Loading the companies and their figures…" rows={9} rowHeight={44} /> : (
                <>
                  {total === 0 && tight && <div className="ssw-zero" role="status"><b>No company passes every rule.</b> {stepName(tight.key)} is the tightest: it leaves none of the {nf(tight.before, 0)} companies before it.
                    <button type="button" className="btn" onClick={() => removeStep(tight.key)}>Remove {stepName(tight.key)}</button></div>}
                  {phone ? <ul className="pl660 lp660-list" aria-label="Companies">{rows.map((r) => <ListRow key={r.symbol} to={`/stocks/${encodeURIComponent(r.symbol)}`} name={r.name || r.symbol}
                    value={r.v.price == null ? <span title="No price yet">–</span> : "₹" + nf(r.v.price, 2)} right={<DayMove v={r.v.ret_1d} />}
                    small={[...shown.filter((k) => k !== "price" && k !== "ret_1d").map((k) => { const m = byKey.get(k), v = r.v[k]; return `${SHORT[k] ?? TECH_HEAD[k] ?? m?.label ?? k} ${v == null || !m ? "–" : TECH_COLS.includes(k) ? trendWord(v) : k === "prism_final" ? `${Math.round(v)}${r.pband ? ` ${BAND_WORD[r.pband] ?? r.pband}` : ""}` : fmtMetric(m, v)}`; }),
                      ...ratios.map((x) => `${ratioLabel(x)} ${r.r?.[x.id] == null ? "–" : nf(r.r[x.id]!, 2) + (x.show === "pct" ? "%" : "×")}`)].join(" · ")} />)}
                    {!rows.length && !tight && <li className="pl660-call">No companies match all of these rules. <button type="button" className="alx-link" onClick={clearAll}>Clear them all</button></li>}</ul>
                  : <TableZoom label="Stock screener results"><HScroll className={"scr-tw ssw-tw" + (res.isFetching ? " is-busy" : "")} label="results table" tall><table className="scr-t ssw-t">
                    <thead>
                      {bandRowShows(bandsOf(shown.filter((k) => base.includes(k))), ruleCount, ratios.length) && <tr className="ssw-band"><th className="stick fp-l">Company</th>{bandsOf(shown.filter((k) => base.includes(k))).map((b, i) => <th key={i} colSpan={b.n} className={"xst-b-" + b.kind}>{
                        b.kind === "size" ? "Market cap" : b.kind === "tech" ? <>{prismOnly ? "FinLit Prism · " : ""}{b.n} technical {b.n === 1 ? "pillar" : "pillars"}<small>−100 to +100</small></> : b.kind === "score" ? "FinLit Prism" : null}</th>)}{ruleCount > 0 && <th colSpan={ruleCount} className="rb">Your rules</th>}{ratios.length > 0 && <th colSpan={ratios.length} className="cr-th">Custom ratios</th>}<th aria-label="Report" /></tr>}
                      <tr className="ssw-hd"><th className="stick fp-l" aria-sort={sort.key === "name" ? (sort.dir === "asc" ? "ascending" : "descending") : undefined}><button onClick={() => sortBy("name")}>Company <span className="ar">{sort.key === "name" ? (sort.dir === "asc" ? "▲" : "▼") : "▾"}</span></button><small>Name · Size</small></th>
                        {shown.map((k) => { const m = byKey.get(k), isRule = !base.includes(k); return <th key={k} className={isRule ? "rb" : "xst-c-" + kindOf(k)} aria-sort={sort.key === k ? (sort.dir === "asc" ? "ascending" : "descending") : undefined}>
                          <button onClick={() => sortBy(k)} title={m?.say} aria-label={`Sort by ${m?.label}`}>{SHORT[k] ?? TECH_HEAD[k] ?? m?.label} <span className="ar">{sort.key === k ? (sort.dir === "asc" ? "▲" : "▼") : "▾"}</span></button>{isP2(k) && <HeadTag k={k} />}<small>{isP2(k) ? P2_UNIT[k] : k === "price" && shown.includes("ret_1d") ? "₹" : unitLine(k, m)}</small></th>; })}
                        {ratios.map((r) => <th key={r.id} className="cr-th"><button onClick={() => sortBy(r.id)} title={`${byKey.get(r.num)?.label ?? r.num} ÷ ${byKey.get(r.den)?.label ?? r.den}`} aria-label={`Sort by ${ratioLabel(r)}`}>{ratioLabel(r)} <span className="ar">{sort.key === r.id ? (sort.dir === "asc" ? "▲" : "▼") : "▾"}</span></button></th>)}
                        <th className="ssw-rep"><span className="sr">Report</span></th></tr></thead>
                    <tbody>{rows.map((r) => (
                      <tr key={r.symbol} data-sym={r.symbol} tabIndex={0} className={chart?.symbol === r.symbol ? "cp-row" : ""} onClick={(e) => { if (!(e.target as HTMLElement).closest("a,button,input,select")) setChart(panelRow(r)); }} onKeyDown={(e) => e.key === "Enter" && setChart(panelRow(r))}>
                        <td className="stick fp-l"><span className="co"><CoLogo symbol={r.symbol} name={r.name} size={28} /><span><b title={codeNote(r)}>{titleOf(r)}</b><small>{[subOf(r), r.cap].filter(Boolean).map(afterDot).join(" · ")}</small></span></span></td>
                        {shown.map((k) => { const m = byKey.get(k), v = r.v[k], isRule = !base.includes(k);
                          if (k === "price") { const d = r.v.ret_1d; return <td key={k} className={isRule ? "rb" : ""}>{v == null ? "–" : fmtMetric(m!, v)}{d != null && !shown.includes("ret_1d") && <small className={"ssw-ch " + (d > 0 ? "up" : d < 0 ? "dn" : "")}>{(d > 0 ? "+" : d < 0 ? "−" : "") + nf(Math.abs(d), 1)}%</small>}</td>; }
                          if (k === "prism_final") return <td key={k} className={"ssw-iq" + (isRule ? " rb" : "")}>{v == null ? "–" : <><span className={"ssw-sc " + (PRISM_CLASS[r.pband ?? ""] ?? "")}>{Math.round(v)}</span>{r.pband && <small>{BAND_WORD[r.pband] ?? r.pband}</small>}</>}</td>;
                          if (TECH_COLS.includes(k)) { const w = trendWord(v), b = techBandOf(v); return <td key={k} className={"ssw-iq" + (isRule ? " rb" : " xst-c-tech")} title={v == null ? "No short or long price-trend reading yet for this company." : `${w} (${v > 0 ? "+" : v < 0 ? "−" : ""}${nf(Math.abs(v), 0)} on a scale of −100 to +100), from the latest prices`}>{v == null || !w || !b ? "–" : <><span className={"ssw-sc " + TECH_PILL[b]}>{(v > 0 ? "+" : v < 0 ? "−" : "") + nf(Math.abs(v), 0)}</span><small>{w}</small></>}</td>; }
                          if (isP2(k)) return <td key={k} className={isRule ? "rb" : "xst-c-" + kindOf(k)} title={v == null && !(k !== "piotroski_f" && (r.sector === "Financial Services" || r.v.is_bank === 1)) ? "Not enough figures" : undefined}><CheckCell k={k} v={v} row={r} m={m} /></td>;
                          return <td key={k} className={[tone(k, v), isRule ? "rb" : "xst-c-" + kindOf(k)].filter(Boolean).join(" ")} title={v == null ? emptyReason(k, r.full) : undefined}>{v == null || !m ? "–" : fmtMetric(m, v)}</td>; })}
                        {ratios.map((r2) => { const v = r.r?.[r2.id]; return <td key={r2.id} className="cr-td" title={v == null ? "No value: a figure is missing, or the bottom figure is zero or less" : undefined}>{v == null ? "–" : `${nf(v, Math.abs(v) >= 100 ? 1 : 2)}${r2.show === "pct" ? "%" : "×"}`}</td>; })}
                        <td className="ssw-rep"><Link to={`/stocks/${encodeURIComponent(r.symbol)}`} aria-label={`Open the report of ${r.name || r.symbol}`} title="Open the company report"><Icon name="notes" /></Link></td>
                      </tr>))}
                      {!rows.length && !tight && <tr><td colSpan={shown.length + ratios.length + 2} className="empty">No companies match all of these rules. Try loosening one, or <button className="alx-link" onClick={clearAll}>clear them all</button>.</td></tr>}
                    </tbody></table></HScroll></TableZoom>}
                  {(shown.includes("beneish_m") || shown.includes("altman_z")) && <ChecksFoot />}
                  {res.data.capped ? (
                    <div className="pl-cap"><Icon name="lock" /><span><b>Showing the first {res.data.limit} of {nf(total, 0)} matches.</b> Every paid plan shows every match and opens more filters.</span>
                      <PlanButton tier={PLAN_FOR_SCREENER} anyPaid feature="Stock screener, every match" onUnlock={() => ask(PLAN_FOR_SCREENER, "See every match and use every filter on a paid plan.")} /></div>
                  ) : total > PAGE && (
                    <div className="pm-pager ssw-pager"><span>Showing {nf(page * PAGE + 1, 0)}–{nf(Math.min(total, page * PAGE + PAGE), 0)} of {nf(total, 0)}</span><button className="btn" disabled={page === 0} onClick={() => setPage(page - 1)}>‹ Previous</button><button className="btn" disabled={(page + 1) * PAGE >= total} onClick={() => setPage(page + 1)}>Next {PAGE} ›</button></div>)}
                  {webgl && cloud && <div className="scr-3d">
                    <Safe3D><Suspense fallback={null}><Cloud3D points={cloud.pts} axes={cloud.axes} onPick={(id) => nav(`/stocks/${id}`)}
                      label={`The ${cloud.pts.length} companies on this page as points in 3D, spread by ${cloud.axes.join(", ")}. The table above lists the same numbers.`} /></Suspense></Safe3D>
                    <CubeMeaning n={cloud.pts.length} axes={cloud.axes} />
                  </div>}
                </>)}
            {phone && <div className="lp660-after">{saveActs}{checksBar}
              <div className="card lp660-which"><h2>Other screeners</h2><ScreenerBoxes />{whichTo && <Link className="sp-link" to={{ pathname: "/screener", search: params.toString(), hash: whichTo }}>{WHICH_Q} →</Link>}</div></div>}
            {!phone && coloured.length > 0 && <Plain>{colourNote(coloured, "all")}</Plain>}
            <p className="ssw-legend">{ruleCount > 0 && <><span className="ssw-lg rb" /> Your rules: the columns your rules use · </>}– means no figure yet · The Prism chip is coloured by its rating word. FinLit scores describe a company's financial health and its price trend. They are not advice to buy, sell or hold any share.</p>
          </section>
        </div>
        {data && data.withReport < data.total && <p className="faint scr-foot">All {nf(data.total, 0)} listed companies, with price and market cap. {nf(data.total - data.withReport, 0)} {data.total - data.withReport === 1 ? "has" : "have"} no ratios yet, so a rule on a ratio leaves {data.total - data.withReport === 1 ? "it" : "them"} out.</p>}
        <p id="scr-about" className="faint scr-foot">A screen narrows a long list; it does not say what to buy. Open a company's report to see why a number looks the way it does. Index lists come from NSE Indices. General information, not investment advice.</p>
        {/* task #364: the coverage ring and "Listed companies by sector (Top 5)" cards are gone, by the team's picture "what not to add" */}
      </div>
      {rd && data && crGold && <RatioDrawer groups={data.groups} byKey={byKey} start={rd.start} ratiosOn={ratios.length} firstSymbols={rows.map((r) => r.symbol)} countWith={countWith} currentTotal={res.data ? total : null}
        onAdd={addRatio} onSave={saveRatio} onClose={() => setRd(null)} onUseFilter={(m) => { setRd(null); addRule(m); }} />}
      {picker && data && <RulePicker groups={data.groups} byKey={byKey} has={(k) => rules.includes(k) || !!F.ranges[k]} add={addRule} go={goToRule} ask={ask} onClose={() => setPicker(false)} startGroup={picker.group} startQuery={picker.q} />}
      {chart && <ChartPanel key={chart.symbol} row={chart} onClose={closeChart} onStep={step} extra={<RuleFigures symbol={chart.symbol} ranges={F.ranges} byKey={byKey} />} />}
    </>
  );
}

export type { Catalog };
export const _TIER = TIER;   // kept for older imports of the plan names from this page
