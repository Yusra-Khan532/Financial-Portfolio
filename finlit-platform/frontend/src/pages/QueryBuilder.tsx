// Query builder: type a rule in plain words, get the listed companies that match it, and keep it as a basket. The language, every error and the
// matching happen on the server (backend/finlit/screener/ql.py, qeval.py); this page helps a person write the query without mistakes:
// autocomplete, live checking with one-click fixes, an "Add a condition" helper, examples and a list of every ratio.
// Founder, 25 Nov 2026: My baskets is part of this page (a drop-down between the rules and the examples); /baskets opens it here.
import { viewAsHeader } from "../lib/adminView";
import { titleOf, subOf, codeNote } from "../lib/companyLabel";
import { PageHeader } from "../components/PageHeader";
import { Fragment, memo, useCallback, useEffect, useLayoutEffect, useMemo, useRef, useState } from "react";
import { Link, useLocation, useNavigate, useSearchParams } from "react-router";
import { Plain } from "../components/Plain";
import { HScroll } from "../components/HScroll";
import { Icon } from "../lib/icons";
import { nf } from "../lib/format";
import { API_BASE, ApiError, apiUrl } from "../lib/api";
import { useAuth } from "../lib/auth";
import { DEMO } from "../lib/demo";
import { fmtMetric, useScreenerDateLine } from "../lib/proscreen";
import {
  BUILDER_OPS, CATEGORIES, CONNECTORS, OPS, acceptCompletion, conditionCount, inCategory, addCondition, applyFix, basketNameProblem, completionAt, conditionText, draftProblem, leftOutLines, nameSet, quarterLabel, rankRatios,
  runQuery, segments, unitHint, useBasket, useBasketActions, useBaskets, useRatios, validateQuery,
  type Basket, type Completion, type Problem, type Ratio, type Reading, type RunBad, type RunBody, type RunOk, type Validation,
} from "../lib/query";
import { QueryRules } from "../components/QueryRules";
import { BasketsView } from "../components/BasketsView";
import { ScreenerHead } from "../components/screener/ScreenerHead";
import { onlyFix, ruleFor } from "../lib/queryRules";
import { saveFile } from "../stock/derive";
import { useDocTitle } from "../lib/title";
import { TIER, useUI, type Plan } from "../lib/ui";
import { PLAN_FOR_SCREENER } from "../lib/planGates";
import { useDropPlace } from "../lib/dropPlace";
import { syncMirror } from "../lib/mirrorMetrics";
import "../styles/qbuilder.css";
import { CoLogo } from "../components/CoLogo";
import { Info } from "../components/Info";
import { afterDot, capFirst } from "../lib/dots";
import { COMPARE_FAQ, ComparedLines, CompareFigures, FyTag, NewTag } from "./p2/CompareFigures";
import { setFaqGroup } from "../lib/p2FaqGroups";
import { PlanButton } from "../components/PlanButton";

const PAGE = 50;
const DRAFT = "finlit-qb-draft";
const readDraft = () => { try { return localStorage.getItem(DRAFT) || ""; } catch { return ""; } };
const keepDraft = (t: string) => { try { localStorage.setItem(DRAFT, t); } catch { /* private mode */ } };
/** A callback that keeps one identity across renders but always runs the latest code, so memoised parts of the page are not re-rendered by it. */
function useStable<A extends unknown[], R>(fn: (...a: A) => R): (...a: A) => R {
  const ref = useRef(fn);
  useLayoutEffect(() => { ref.current = fn; });
  return useCallback((...a: A) => ref.current(...a), []);
}

function ReadingTree({ r, top = true }: { r: Reading; top?: boolean }) {
  if (r.type === "cond") return <li>{r.text}</li>;
  const word = r.type === "and" ? "All of these are true" : "At least one of these is true";
  const body = <ul>{r.items.map((i, k) => <ReadingTree key={k} r={i} top={false} />)}</ul>;
  return top ? <div className="qb-read"><b>{word}:</b>{body}</div> : <li><b>{word}:</b>{body}</li>;
}

/** A search box over the ratios; picking one calls onPick. Used by the "Add a condition" helper and the column menu. */
function RatioPicker({ ratios, onPick, placeholder = "Search a ratio, e.g. ROE or debt", label = "Search ratios", autoFocus }: { ratios: Ratio[]; onPick: (r: Ratio) => void; placeholder?: string; label?: string; autoFocus?: boolean }) {
  const [q, setQ] = useState(""), [hi, setHi] = useState(0);
  const list = useMemo(() => rankRatios(ratios, q, 8), [ratios, q]);
  useEffect(() => setHi(0), [q]);
  const pick = (r: Ratio) => { onPick(r); setQ(""); };
  return (
    <div className="qb-pick">
      <label className="scr-find sm"><Icon name="search" /><input value={q} autoFocus={autoFocus} onChange={(e) => setQ(e.target.value)} placeholder={placeholder} aria-label={label} role="combobox" aria-expanded={list.length > 0} aria-controls="qb-pick-list"
        onKeyDown={(e) => { if (e.key === "ArrowDown") { e.preventDefault(); setHi((h) => Math.min(list.length - 1, h + 1)); } else if (e.key === "ArrowUp") { e.preventDefault(); setHi((h) => Math.max(0, h - 1)); } else if (e.key === "Enter" && list[hi]) { e.preventDefault(); pick(list[hi]); } }} /></label>
      <ul id="qb-pick-list" className="qb-opts" role="listbox" aria-label="Matching ratios">
        {list.map((r, i) => <li key={r.key} role="option" aria-selected={i === hi}><button className={i === hi ? "on" : ""} onClick={() => pick(r)} onMouseEnter={() => setHi(i)}><b>{r.label}</b><small>{r.groupLabel} · {capFirst(r.unitLabel)}</small>{r.locked && <span className="qb-lk"><Icon name="lock" />{TIER[r.tier].n}</span>}</button></li>)}
        {!list.length && <li className="faint qb-none">No ratio is called that. Try another word, or open “Show all ratios”.</li>}
      </ul>
    </div>
  );
}

/** Task #501: "Add condition" is a structured builder: category, ratio, comparison (Greater than … Between), value, a live preview of the line, then Add condition.
 *  It writes the parser's own text (conditionText), and the line is added to the query without removing anything already there (addCondition). */
export function ConditionHelper({ ratios, hasText, onAdd, onClose }: { ratios: Ratio[]; hasText: boolean; onAdd: (text: string, joiner: "AND" | "OR") => void; onClose: () => void }) {
  const [cat, setCat] = useState("valuation"), [ratio, setRatio] = useState<Ratio | null>(null), [op, setOp] = useState(">"), [value, setValue] = useState(""), [value2, setValue2] = useState("");
  const [yes, setYes] = useState(true), [joiner, setJoiner] = useState<"AND" | "OR">("AND"), [touched, setTouched] = useState(false);
  const draft = { ratio, op, value, value2, yes };
  const bad = draftProblem(draft), text = conditionText(draft);
  const inCat = useMemo(() => ratios.filter((r) => inCategory(r, cat)), [ratios, cat]);
  const add = () => { setTouched(true); if (bad) return; onAdd(text, joiner); setValue(""); setValue2(""); setTouched(false); };
  const n = (k: number) => <span className="qb-n" aria-hidden="true">{k}</span>;
  return (
    <div className="qb-help" role="group" aria-label="Add a condition">
      <div className="qb-help-h"><h3>Add a condition</h3><button type="button" className="btn sm" onClick={onClose}>Close</button></div>
      <p className="qb-sub">Choose what matters, how it should compare and the number. We write the line and add it to your query; nothing you typed is removed.</p>
      <div className="qb-help-g">
        <label className="qb-step">{n(1)}<span>Category<select value={cat} onChange={(e) => { setCat(e.target.value); setRatio(null); }} aria-label="Category">{CATEGORIES.map((c) => <option key={c.id} value={c.id}>{c.label}</option>)}</select></span></label>
        <div className="qb-step">{n(2)}<span>Ratio
          {ratio ? <span className="qb-chosen"><b>{ratio.label}</b><small>{ratio.unitLabel}</small><button className="lnk" onClick={() => setRatio(null)}>Change</button></span>
            : <RatioPicker ratios={inCat} onPick={(r) => { setRatio(r); setTouched(false); }} placeholder={`Search ${CATEGORIES.find((c) => c.id === cat)?.label.toLowerCase()} ratios`} />}</span></div>
        {ratio && ratio.unit !== "flag" && <>
          <label className="qb-step">{n(3)}<span>Comparison<select value={op} onChange={(e) => setOp(e.target.value)} aria-label="How to compare">{BUILDER_OPS.map((o) => <option key={o.op} value={o.op}>{o.say}</option>)}</select></span></label>
          <div className="qb-step">{n(4)}<span>{op === "between" ? "From and to" : "Value"}<span className="qb-vals">
            <input value={value} inputMode="decimal" onChange={(e) => setValue(e.target.value)} onKeyDown={(e) => e.key === "Enter" && add()} placeholder={ratio.example.replace(/^.*[<>=!]+\s*/, "")} aria-label={op === "between" ? `Lower value for ${ratio.label}` : `Value for ${ratio.label}`} aria-invalid={touched && !!bad} />
            {op === "between" && <><span aria-hidden="true">and</span><input value={value2} inputMode="decimal" onChange={(e) => setValue2(e.target.value)} onKeyDown={(e) => e.key === "Enter" && add()} aria-label={`Upper value for ${ratio.label}`} aria-invalid={touched && !!bad} /></>}
          </span><small>{unitHint(ratio)}</small></span></div>
        </>}
        {ratio && ratio.unit === "flag" && <div className="qb-step">{n(3)}<span>Value<span className="seg" role="group" aria-label="Yes or no">{[true, false].map((y) => <button key={String(y)} aria-pressed={yes === y} onClick={() => setYes(y)}>{y ? "Yes" : "No"}</button>)}</span></span></div>}
        {hasText && <div className="qb-step">{n(!ratio ? 3 : ratio.unit === "flag" ? 4 : 5)}<span>Join with the rest<span className="seg" role="group" aria-label="How it joins the rest">
          {CONNECTORS.map((c) => <button key={c.op} aria-pressed={joiner === c.op} onClick={() => setJoiner(c.op as "AND" | "OR")}>{c.op === "AND" ? "AND: must also match" : "OR: or this instead"}</button>)}</span></span></div>}
      </div>
      {ratio && ratio.definition && <small className="qb-def">{ratio.definition}</small>}
      <div className="qb-help-f">
        <div className="qb-prev" aria-live="polite">{bad && touched ? <span className="qb-err">{bad}</span> : text ? <><small>Preview</small><code>{text}</code></> : <small>Your line appears here as you choose.</small>}</div>
        <button className="btn qb-add" onClick={add} disabled={!ratio}><Icon name="check" />Add condition</button>
      </div>
    </div>
  );
}

const GUIDE = "finlit-qb-guide";
const guideShown = () => { try { return localStorage.getItem(GUIDE) === "shown"; } catch { return false; } };   // task #660 (P12): closed until someone opens it, then the last choice
const GUIDE_EXAMPLE = "Market cap > 500 Cr AND P/E < 15 AND ROCE > 22%";
const STEPS: [string, string, string][] = [
  ["spark", "Start with an example", "Start with an example or type a financial ratio."],
  ["list", "Add conditions", "Add conditions such as Market Cap > 500 Cr, P/E < 15 or ROCE > 22%."],
  ["layers", "Combine them", "Combine conditions using AND / OR."],
  ["play", "Run the query", "Press Run this query to see matching companies."],
  ["star", "Save it", "Save your query as a basket to revisit it later."],
];

/** Task #501: "What is Query Builder & How to use it?", right under the header and above the examples; folds with Hide guide / Show guide, remembered. */
export function QbGuide({ onTry }: { onTry: (q: string) => void }) {
  const [open, setOpen] = useState(guideShown);
  const flip = () => setOpen((o) => { try { localStorage.setItem(GUIDE, o ? "hidden" : "shown"); } catch { /* private mode */ } return !o; });
  return (
    <section className="card qb-guide" aria-labelledby="qb-guide-h">
      <div className="qb-sec-h">
        <div><h2 id="qb-guide-h">What Query builder does, and how to use it</h2>{open && <p className="qb-sub">A two-minute guide: combine a few conditions and let FinLit find the matching companies.</p>}</div>
        <button type="button" className="btn sm qb-guide-t" aria-expanded={open} aria-controls="qb-guide-b" onClick={flip}>{open ? "Hide guide" : "Show guide"}<Icon name={open ? "chevronUp" : "chevronDown"} size={16} /></button>
      </div>
      <div id="qb-guide-b" hidden={!open}>
        <div className="qb-what">
          <div className="qb-what-t"><h3>What is it?</h3><p>Query builder allows you to find stocks by combining multiple financial conditions. Instead of manually checking hundreds of companies, define your requirements and let FinLit identify the matching companies.</p></div>
          <div className="qb-what-x"><span className="qb-lbl">Example</span><code>{GUIDE_EXAMPLE}</code><button type="button" className="btn sm" onClick={() => onTry(GUIDE_EXAMPLE)}>Try this example</button></div>
        </div>
        <h3 className="qb-lbl qb-how-h">How to use it</h3>
        <ol className="qb-steps">{STEPS.map(([ic, t, d], i) => (
          <li key={t}><span className="qb-st-ic" aria-hidden="true"><Icon name={ic} /><b>{i + 1}</b></span><span className="qb-st-t"><b><span className="sr-only">Step {i + 1}: </span>{t}</b><small>{d}</small></span></li>))}</ol>
      </div>
    </section>
  );
}

/** A small mark per strategy, so the nine read as different kinds of screen. */
const EX_ICON: Record<string, string> = { "large-profitable": "building", quality: "growth", "low-debt-growth": "shield", value: "tag", dividend: "coins", "own-history": "calendar", promoters: "users", "small-clean": "sprout", either: "layers" };

/** Every ratio, searchable, with its meaning, unit and plan. Slides in from the right (full screen on a phone). */
function RatioDrawer({ ratios, open, onClose, seed, onAdd, onInsert, ask }: { ratios: Ratio[]; open: boolean; onClose: () => void; seed: string; onAdd: (r: Ratio) => void; onInsert: (r: Ratio) => void; ask: (t: Plan, why: string) => void }) {
  const [q, setQ] = useState(seed), [group, setGroup] = useState("");
  useEffect(() => { if (open) setQ(seed); }, [open, seed]);
  useEffect(() => { if (!open) return; const k = (e: KeyboardEvent) => e.key === "Escape" && onClose(); addEventListener("keydown", k); return () => removeEventListener("keydown", k); }, [open, onClose]);
  const groups = useMemo(() => Array.from(new Map(ratios.map((r) => [r.group, r.groupLabel])).entries()), [ratios]);
  const list = useMemo(() => rankRatios(ratios.filter((r) => !group || r.group === group), q, 400), [ratios, q, group]);
  if (!open) return null;
  return (
    <>
      <div className="qb-scrim" onClick={onClose} aria-hidden="true" />
      <aside className="qb-drawer" role="dialog" aria-modal="true" aria-label="All ratios">
        <header><h2>All ratios <small>{ratios.length}</small></h2><button className="btn" onClick={onClose} aria-label="Close the list of ratios">Close</button></header>
        <label className="scr-find"><Icon name="search" /><input autoFocus value={q} onChange={(e) => setQ(e.target.value)} placeholder="Search by name, short form or meaning" aria-label="Search all ratios" /></label>
        <div className="qb-groups" role="group" aria-label="Filter by group"><button aria-pressed={!group} onClick={() => setGroup("")}>All</button>{groups.map(([id, label]) => <button key={id} aria-pressed={group === id} onClick={() => setGroup(id)}>{label}</button>)}</div>
        <ul className="qb-all">
          {list.map((r) => (
            <li key={r.key} className={r.locked ? "is-locked" : ""}>
              <div className="qb-allh"><b>{r.label}</b><span className="qb-unit">{r.unitLabel}</span>{r.new && <NewTag />}{/* task #542 item 16: a ratio's plan tag only when it is locked */}{r.tier !== "basic" && r.locked && <span className={"tier " + r.tier}><Icon name="lock" />{TIER[r.tier].n}</span>}</div>
              {r.definition && <p>{r.definition}</p>}
              <small className="qb-names">You can also write: {r.names.slice(1, 6).join(", ") || r.label}</small>
              <div className="qb-allx"><code>{r.example}</code>
                {r.locked ? <PlanButton tier={r.tier} feature={`Query builder: ${r.label}`} className="btn" onUnlock={() => ask(r.tier, `${r.label} is part of the ${TIER[r.tier].n} plan.`)} />
                  : <><button className="btn" onClick={() => { onAdd(r); onClose(); }}>Add this example</button><button className="btn" onClick={() => { onInsert(r); onClose(); }}>Insert the name</button></>}</div>
            </li>))}
          {!list.length && <li className="faint qb-none">No ratio matches “{q}”. We only offer ratios we can calculate, so a name that is not here cannot be used.</li>}
        </ul>
      </aside>
    </>
  );
}

/** Task #522: the results table (up to 50 rows, a logo each) re-renders only when the results, the sort or Running change, never on a key typed in the query box. */
const ResultsTable = memo(function ResultsTable({ res, byKey, running, onSort, onOpen }: { res: RunOk; byKey: Map<string, Ratio>; running: boolean; onSort: (key: string) => void; onOpen: (symbol: string) => void }) {
  const colsToShow = res.columns;
  const sortMark = (k: string) => (res.sort.key === k ? (res.sort.dir === "asc" ? "▲" : "▼") : "▾");
  return (
    <HScroll className={"scr-tw" + (running ? " is-busy" : "")} label="query results table"><table className="scr-t">
      <thead><tr><th className="stick"><button onClick={() => onSort("name")}>Company {sortMark("name")}</button></th>
        {colsToShow.map((k) => { const m = byKey.get(k); return <th key={k}><button onClick={() => onSort(k)} title={m?.definition} aria-label={`Sort by ${m?.label ?? k}`}>{m?.label ?? k} {sortMark(k)}</button></th>; })}</tr></thead>
      <tbody>{res.rows.map((r) => (
        <tr key={r.symbol} tabIndex={0} onClick={() => onOpen(r.symbol)} onKeyDown={(e) => e.key === "Enter" && onOpen(r.symbol)}>
          <td className="stick"><span className="co"><CoLogo symbol={r.symbol} name={r.name} size={24} /><span><b title={codeNote(r)}>{titleOf(r)}</b><small>{[subOf(r), r.cap].filter(Boolean).map(afterDot).join(" · ")}</small><FyTag fy={r.fy} /></span></span></td>
          {colsToShow.map((k) => { const m = byKey.get(k); return <td key={k}>{m ? fmtMetric(m, r.v[k]) : "—"}</td>; })}
        </tr>))}
        {!res.rows.length && <tr><td colSpan={colsToShow.length + 1} className="empty">No company matches every part of this query. Loosen one of the numbers, or switch an AND to an OR.</td></tr>}
      </tbody></table></HScroll>
  );
});

export function QueryBuilder() {
  const dateLine = useScreenerDateLine();   // task #542 (item 18): the screener family's one date line
  useDocTitle("Query builder", "Type a rule such as Market cap > 500 AND P/E < 15 and get every listed Indian company that matches. Live checking, one-click fixes, examples, and your saved baskets on the same page.");
  const { upgrade, toast } = useUI();
  const { user } = useAuth();
  const nav = useNavigate();
  const [params, setParams] = useSearchParams();
  const rat = useRatios();
  const ratios = useMemo(() => rat.data?.ratios ?? [], [rat.data]);   // one list for the page's memos (task #522)
  const byKey = useMemo(() => new Map(ratios.map((r) => [r.key, r])), [ratios]);
  const names = useMemo(() => nameSet(ratios), [ratios]);
  // Phase 2 pack 04: the p2_compare switch (the server sends p2Compare and the 11 new fields only while it is shown to this reader)
  const cmpOn = !!rat.data?.p2Compare;
  const today = useMemo(() => ratios.filter((r) => !r.new), [ratios]);   // Add condition and Columns keep today's lists
  const { pathname } = useLocation();
  useEffect(() => {
    if (!cmpOn) return;
    setFaqGroup(pathname, COMPARE_FAQ);
    return () => setFaqGroup(pathname, null);
  }, [cmpOn, pathname]);
  const basketId = params.get("basket");
  const loaded = useBasket(basketId);
  const baskets = useBaskets(!!user && !DEMO);
  const act = useBasketActions();

  const [text, setText] = useState(() => params.get("q") ?? readDraft());
  const [undo, setUndo] = useState<string | null>(null);
  const [val, setVal] = useState<Validation | null>(null), [checking, setChecking] = useState(false), [netErr, setNetErr] = useState(false);
  const [cols, setCols] = useState<string[]>([]), [recent, setRecent] = useState(false);
  const [sort, setSort] = useState<{ key: string; dir: "asc" | "desc" }>({ key: "market_cap", dir: "desc" });
  const [page, setPage] = useState(0), [running, setRunning] = useState(false);
  const [res, setRes] = useState<RunOk | null>(null), [bad, setBad] = useState<RunBad | null>(null), [ranText, setRanText] = useState(""), [runErr, setRunErr] = useState("");
  const [caret, setCaret] = useState(0), [hi, setHi] = useState(0), [force, setForce] = useState(false), [closed, setClosed] = useState(false);
  const [rulesOpen, setRulesOpen] = useState(false), [hot, setHot] = useState("");
  const [exOpen, setExOpen] = useState(false);   // task #534: "Start with an example" is a drop-down, hidden at the start of every visit
  const [drawer, setDrawer] = useState(false), [seed, setSeed] = useState(""), [helper, setHelper] = useState(false), [colMenu, setColMenu] = useState(false);
  const [saveName, setSaveName] = useState(""), [saveNote, setSaveNote] = useState(""), [saveErr, setSaveErr] = useState("");
  const colBtn = useRef<HTMLButtonElement>(null), colBox = useRef<HTMLDivElement>(null), colPop = useRef<HTMLDivElement>(null);
  const colPlace = useDropPlace(colMenu, colBtn, colPop);   // task #521: opens downwards, flips up only when there is no room below
  useEffect(() => {
    if (!colMenu) return;
    const out = (e: PointerEvent) => { if (!colBox.current?.contains(e.target as Node)) setColMenu(false); };
    const esc = (e: KeyboardEvent) => { if (e.key === "Escape") { setColMenu(false); colBtn.current?.focus(); } };
    document.addEventListener("pointerdown", out); document.addEventListener("keydown", esc);
    return () => { document.removeEventListener("pointerdown", out); document.removeEventListener("keydown", esc); };
  }, [colMenu]);
  const taRef = useRef<HTMLTextAreaElement>(null), mirrorRef = useRef<HTMLDivElement>(null), seq = useRef(0), loadedFor = useRef<string | null>(null);

  // ---- a basket opened from ?basket= (or with Open in My baskets)
  const basket: Basket | undefined = loaded.data?.basket;
  const putBasket = (b: Basket) => {
    loadedFor.current = b.id;
    setText(b.query); setCols(b.columns); setRecent(b.recent); setSaveName(b.name); setSaveNote(b.note || ""); if (b.sort) setSort(b.sort);
    setRes(null); setBad(null); setUndo(null);
  };
  useEffect(() => {
    if (!basket || loadedFor.current === basket.id) return;
    putBasket(basket);
  }, [basket]);   // eslint-disable-line react-hooks/exhaustive-deps

  // ---- My saved baskets, on this page below the query (task #501): /baskets (and any link with ?view=baskets) brings it into view
  const bksRef = useRef<HTMLDivElement>(null);
  const showBaskets = useCallback(() => { requestAnimationFrame(() => bksRef.current?.scrollIntoView?.({ block: "start", behavior: "smooth" })); }, []);
  useEffect(() => {
    if (params.get("view") !== "baskets") return;
    showBaskets();
    const n = new URLSearchParams(params); n.delete("view"); setParams(n, { replace: true });
  }, [params, setParams, showBaskets]);
  /** Edit: the basket's query goes into the box (its saved version, even when it is open already) and the box comes into view. */
  const openBasket = (b: Basket) => {
    if (b.id === basketId) putBasket(b); else setParams({ basket: b.id });
    requestAnimationFrame(() => { const t = taRef.current; if (!t) return; t.scrollIntoView?.({ block: "center", behavior: "smooth" }); t.focus({ preventScroll: true }); });
  };
  /** Run again (task #501): the basket goes into the box and runs at once with its own columns, sort and recent setting; the results come into view. */
  const runBasket = (b: Basket) => {
    loadedFor.current = b.id; putBasket(b); if (b.id !== basketId) setParams({ basket: b.id }, { replace: true });
    run(0, b.sort ?? sort, { query: b.query, columns: b.columns, recent: b.recent, ...(b.sort ? { sort: b.sort } : {}) }).then(() => requestAnimationFrame(() => document.getElementById("qb-results")?.scrollIntoView?.({ block: "start", behavior: "smooth" })));
  };
  useEffect(() => { if (!basketId) { loadedFor.current = null; } }, [basketId]);
  // the draft is kept a moment after typing stops, and when the page is left or closed, instead of on every key (task #522)
  const draftNow = useRef<string | null>(null);
  useEffect(() => {
    draftNow.current = basketId ? null : text;
    if (basketId) return;
    const t = setTimeout(() => keepDraft(text), 400);
    return () => clearTimeout(t);
  }, [text, basketId]);
  useEffect(() => {
    const flush = () => { if (draftNow.current != null) keepDraft(draftNow.current); };
    addEventListener("pagehide", flush);
    return () => { removeEventListener("pagehide", flush); flush(); };
  }, []);

  // ---- live checking, a moment after typing stops
  useEffect(() => {
    if (!text.trim()) { setVal(null); setChecking(false); return; }
    setChecking(true);
    const id = ++seq.current;
    const t = setTimeout(() => {
      validateQuery(text).then((v) => { if (id === seq.current) { setVal(v); setNetErr(false); setChecking(false); } })
        .catch(() => { if (id === seq.current) { setNetErr(true); setChecking(false); } });
    }, 280);
    return () => clearTimeout(t);
  }, [text]);

  const problems: Problem[] = val ? [...val.errors, ...val.warnings] : [];
  const errors = val?.errors ?? [], warnings = val?.warnings ?? [];
  const valid = !!val && val.ok && !checking && !netErr;
  const ask = useCallback((tier: Plan, why: string) => upgrade(tier, why), [upgrade]);

  // ---- autocomplete
  const comp: Completion = useMemo(() => {
    const c = completionAt(text, caret, names);
    return c.kind === "none" && force ? { kind: "metric", start: caret, end: caret, prefix: "" } : c;
  }, [text, caret, names, force]);
  type Opt = { label: string; sub: string; locked?: Ratio["tier"] | null; insert: string };
  const opts: Opt[] = useMemo(() => {
    if (closed || !ratios.length) return [];
    if (comp.kind === "metric") return rankRatios(ratios, comp.prefix, 8).map((r) => ({ label: r.label, sub: `${r.groupLabel} · ${capFirst(r.unitLabel)}`, locked: r.locked ? r.tier : null, insert: r.label }));
    if (comp.kind === "operator") return OPS.map((o) => ({ label: o.op, sub: o.say, insert: o.op }));
    if (comp.kind === "connector") return CONNECTORS.map((c) => ({ label: c.op, sub: c.say, insert: c.op }));
    return [];
  }, [comp, ratios, closed]);
  useEffect(() => setHi(0), [comp.kind, comp.prefix]);
  const edit = (next: string, at?: number) => {
    setText(next); setUndo(null); setClosed(false); setForce(false);
    if (at != null) requestAnimationFrame(() => { const t = taRef.current; if (t) { t.focus(); t.setSelectionRange(at, at); setCaret(at); } });
  };
  const accept = (o: Opt) => { const r = acceptCompletion(text, comp, o.insert); edit(r.text, r.caret); };

  // task #522: resetting the height to "auto" and reading it back on every key laid the whole page out twice per key. The box now keeps its
  // height while the text still fits, and is measured again (the same way, so it looks exactly as before) only when the text no longer fits,
  // got shorter or lost a line.
  const last = useRef({ len: 0, lines: 0 });
  const grow = useCallback(() => {
    const t = taRef.current;
    if (!t) return;
    const len = t.value.length, lines = t.value.split("\n").length, shrank = len < last.current.len || lines < last.current.lines;
    last.current = { len, lines };
    if (!shrank && t.style.height && t.scrollHeight <= t.clientHeight) return;
    t.style.height = "auto"; t.style.height = Math.min(Math.max(t.scrollHeight, 116), 360) + "px";
  }, []);
  useEffect(grow, [text, grow]);
  // task #554: the underline mirror takes its font, line height, padding, wrapping width and scroll position from the textarea's own computed
  // style (lib/mirrorMetrics), so the red underline sits under the word on every line. It is laid out again when the text or the marks change,
  // when the box changes size (typing, the drag handle, a breakpoint) and when the web font finishes loading.
  const syncScroll = useCallback(() => { if (mirrorRef.current && taRef.current) syncMirror(taRef.current, mirrorRef.current); }, []);
  useLayoutEffect(syncScroll, [text, val, hot, syncScroll]);
  useEffect(() => {
    const t = taRef.current;
    if (!t) return;
    const ro = typeof ResizeObserver === "function" ? new ResizeObserver(syncScroll) : null;
    ro?.observe(t);
    const fonts = document.fonts as FontFaceSet | undefined;
    fonts?.addEventListener?.("loadingdone", syncScroll);
    void fonts?.ready?.then(syncScroll);
    window.addEventListener("resize", syncScroll);
    return () => { ro?.disconnect(); fonts?.removeEventListener?.("loadingdone", syncScroll); window.removeEventListener("resize", syncScroll); };
  }, [syncScroll]);

  const onKey = (e: React.KeyboardEvent<HTMLTextAreaElement>) => {
    if ((e.ctrlKey || e.metaKey) && e.key === "Enter") { e.preventDefault(); run(0); return; }
    if ((e.ctrlKey || e.metaKey) && e.key === " ") { e.preventDefault(); setForce(true); setClosed(false); return; }
    if (!opts.length) return;
    if (e.key === "ArrowDown") { e.preventDefault(); setHi((h) => (h + 1) % opts.length); }
    else if (e.key === "ArrowUp") { e.preventDefault(); setHi((h) => (h - 1 + opts.length) % opts.length); }
    else if (e.key === "Enter" || e.key === "Tab") { e.preventDefault(); accept(opts[hi]); }
    else if (e.key === "Escape") { e.preventDefault(); setClosed(true); }
  };

  // ---- fixes and jumping to a problem
  const takeFix = (f: { start: number; end: number; text: string }) => { const r = applyFix(text, f); edit(r.text, r.caret); };
  const jump = (p: Problem) => { const t = taRef.current; if (!t) return; t.focus(); t.setSelectionRange(p.start, Math.max(p.end, p.start)); setCaret(p.start); };
  const toggleRules = () => setRulesOpen((o) => !o);
  const openAll = (q = "") => { setSeed(q); setDrawer(true); };
  const insertName = (r: Ratio) => { const t = taRef.current; const s = t?.selectionStart ?? text.length, e = t?.selectionEnd ?? text.length; const next = text.slice(0, s) + r.label + text.slice(e); edit(next, s + r.label.length); };
  const addLine = (cond: string, joiner: "AND" | "OR" = "AND") => { const r = addCondition(text, cond, joiner); edit(r.text, r.caret); };
  /** An example card fills the box and takes the reader to it: the box now sits below the examples (task #84). */
  const pickExample = (q: string) => { loadExample(q); requestAnimationFrame(() => { const t = taRef.current; if (!t) return; t.scrollIntoView?.({ block: "center", behavior: "smooth" }); t.focus({ preventScroll: true }); }); };
  const loadExample = (q: string) => { if (text.trim() && text.trim() !== q) setUndo(text); setText(q); setClosed(true); setRes(null); setBad(null); if (basketId) { setParams({}, { replace: true }); } };

  // ---- running
  const bodyFor = (offset: number, s = sort): RunBody => ({ query: text, sort: s, columns: cols, recent, offset, limit: PAGE });
  const [okFlash, setOkFlash] = useState(false);   // task #501: the Run button's success state, for a moment after a run
  const run = async (offset = 0, s = sort, over?: Partial<RunBody>) => {
    const q = over?.query ?? text;
    if (!q.trim()) { setRunErr("Type a query first, or pick an example."); return; }
    setRunning(true); setRunErr("");
    try {
      const r = await runQuery({ ...bodyFor(offset, s), ...over });
      if (r.ok) { setRes(r); setBad(null); setRanText(q); setPage(Math.floor(r.offset / PAGE)); setOkFlash(true); window.setTimeout(() => setOkFlash(false), 1800); } else { setBad(r); setRes(null); setVal((v) => v); }
    } catch (e) { setRunErr(e instanceof ApiError && e.body.detail ? e.body.detail : "We could not run the query just now. Please try again."); }
    finally { setRunning(false); }
  };
  const sortBy = (key: string) => {
    const next = sort.key === key ? { key, dir: sort.dir === "desc" ? ("asc" as const) : ("desc" as const) } : { key, dir: key === "name" || byKey.get(key)?.better === "lower" ? ("asc" as const) : ("desc" as const) };
    setSort(next); if (res) run(0, next);
  };
  const onSort = useStable(sortBy);
  const openCompany = useCallback((symbol: string) => nav(`/stocks/${symbol}`), [nav]);
  const exportCsv = async () => {
    if (!rat.data?.limits.export) { ask(PLAN_FOR_SCREENER, "Downloading results comes with every paid plan."); return; }
    try {
      const r = await fetch(apiUrl("/api/screener/ql/export"), { method: "POST", credentials: API_BASE ? "include" : "same-origin", headers: { "Content-Type": "application/json", Accept: "text/csv", ...viewAsHeader() }, body: JSON.stringify(bodyFor(0)) });
      if (!r.ok) throw new Error(String(r.status));
      saveFile("FinLit-query.csv", await r.text(), "text/csv;charset=utf-8"); toast("Saved your results as FinLit-query.csv.");
    } catch { toast("We could not prepare the download. Please try again."); }
  };
  const stale = !!res && ranText !== text;

  // ---- baskets
  const existing = (baskets.data?.baskets ?? []).map((b) => b.name);
  const nameBad = saveName.trim() ? basketNameProblem(saveName, existing, basket?.name) : null;
  const dirty = !!basket && (text !== basket.query || recent !== basket.recent || JSON.stringify(cols) !== JSON.stringify(basket.columns) || saveName.trim() !== basket.name || (saveNote.trim() || null) !== (basket.note || null));
  const failSave = (e: unknown) => {
    const b = (e as ApiError).body as { detail?: string; status?: string } | undefined;
    setSaveErr(b?.detail || "We could not save the basket. Please try again.");
  };
  const saveNew = () => {
    setSaveErr("");
    const n = saveName.trim(); if (!n) { setSaveErr("Give the basket a name first."); return; }
    act.create.mutate({ name: n, query: text, note: saveNote.trim() || null, columns: cols, sort, recent }, {
      onSuccess: (r) => { loadedFor.current = r.basket.id; setParams({ basket: r.basket.id }, { replace: true }); toast(`Saved the basket “${r.basket.name}”.`); }, onError: failSave });
  };
  const update = () => {
    if (!basket) return; setSaveErr("");
    act.update.mutate({ id: basket.id, name: saveName.trim(), query: text, note: saveNote.trim() || null, columns: cols, sort, recent }, { onSuccess: (r) => toast(`Updated “${r.basket.name}”.`), onError: failSave });
  };
  const saveBlock = !valid ? (text.trim() ? "Fix the problems above before saving." : "Write a query first.") : nameBad;

  if (DEMO) return (
    <PageHeader wrap plan="free" title="Query builder" art="search" links={[{ to: "/screener", primary: true, label: "Open the screener" }]} description="The query builder runs on the live site. It needs the server's data, so it is not part of this offline preview. The Screener works here." />
  );

  const underline = segments(text, problems);
  const total = res?.total ?? 0;
  const statusLine = !text.trim() ? "Type a query, or pick an example above."
    : netErr ? "We could not check the query just now. You can still run it."
    : checking || !val ? "Checking…"
    : errors.length ? `${errors.length} problem${errors.length > 1 ? "s" : ""} to fix${warnings.length ? `, ${warnings.length} thing${warnings.length > 1 ? "s" : ""} to look at` : ""}`
    : `Looks good: ${val.conditions} condition${val.conditions === 1 ? "" : "s"} using ${val.metrics.length} ratio${val.metrics.length === 1 ? "" : "s"}${warnings.length ? `. ${warnings.length} thing${warnings.length > 1 ? "s" : ""} to look at.` : "."}`;

  const runWhy = running ? "" : !text.trim() ? "Add at least one condition to run." : netErr ? "" : checking || !val ? "Checking your query…"
    : errors.length ? `Fix the ${errors.length === 1 ? "problem" : `${errors.length} problems`} above to run.` : "";
  const examples = rat.data?.examples ?? [];
  const nBaskets = baskets.data?.baskets.length ?? 0;

  return (
    <div className="qbv">
      <div className="wrap qb">
        {/* task #542 (item 18): the screener family's header (the three screener pills and the one date line), in place of the page header's two buttons
            and the "Find stocks" tab strip under it */}
        <ScreenerHead title="Query builder" desc="Build custom stock filters using financial ratios, valuation metrics and business fundamentals. Find companies that match your investment criteria." date={dateLine} />
        {/* task #501 order: the guide, the examples, your query, the results, save as a basket, my saved baskets, then the rules */}
        <QbGuide onTry={pickExample} />

        <section className="card qb-examples" data-open={exOpen ? "yes" : "no"} aria-labelledby="qb-ex-h">
          <div className="qb-sec-h"><div><h2 id="qb-ex-h">Start with an example</h2><p className="qb-sub">Not sure what to search for? Choose a predefined strategy and customise it.</p></div>
            <button type="button" className="btn sm qb-guide-t" aria-expanded={exOpen} aria-controls="qb-ex-b" onClick={() => setExOpen((o) => !o)}>{exOpen ? "Hide examples" : `Show examples${examples.length ? ` · ${capFirst(examples.length)}` : ""}`}<Icon name={exOpen ? "chevronUp" : "chevronDown"} size={16} /></button></div>
          <div id="qb-ex-b" hidden={!exOpen}><div className="qb-exgrid">{examples.map((x) => { const on = text.trim() === x.query.trim(), n = conditionCount(x.query); return (
            <button key={x.id} type="button" className={"qb-ex" + (on ? " on" : "")} aria-pressed={on} onClick={() => pickExample(x.query)} aria-label={`${x.title}: ${x.about} Put it in the query box`}>
              <span className="qb-ex-h"><span className="qb-ex-ic" aria-hidden="true"><Icon name={EX_ICON[x.id] ?? "search"} /></span><b>{x.title}</b>{x.locked && <span className="qb-lk"><Icon name="lock" />{TIER[x.plan].n}</span>}</span>
              <small>{x.about}</small><span className="qb-ex-n">{n} condition{n === 1 ? "" : "s"}{on ? " · In the query box" : ""}</span></button>); })}
            {rat.isLoading && <div className="skeleton" style={{ height: 96, gridColumn: "1 / -1" }} />}
            {rat.isError && <p className="qb-err">The list of ratios did not load. <button className="lnk" onClick={() => rat.refetch()}>Try again</button></p>}</div></div>
        </section>

        <section className="card qb-ed" aria-labelledby="qb-ed-h">
          <div className="qb-sec-h qb-bar">
            <div><h2 id="qb-ed-h"><label htmlFor="qb-text">Build your query</label> <Info g={{ key: "qb-build", label: "Build your query", what: "Write one condition per line: a ratio, a comparison and a value, like ROE > 15. Lines must all match (AND); put OR inside brackets for alternatives. We check the query as you type and offer one-click fixes." }} /></h2>
              <p className="qb-sub">Define the financial conditions a company must meet.</p></div>
            <div className="qb-bar-b">
              <button className={"btn" + (helper ? " on" : "")} aria-expanded={helper} aria-controls="qb-helper" onClick={() => setHelper(!helper)}><Icon name="list" />Add condition</button>
              <button className="btn" onClick={() => openAll()}><Icon name="table" />Browse all ratios</button>
            </div>
          </div>

          {helper && rat.data && <div id="qb-helper"><ConditionHelper ratios={today} hasText={!!text.trim()} onAdd={addLine} onClose={() => setHelper(false)} /></div>}

          {cmpOn && <CompareFigures ratios={ratios} onAdd={(line) => { const next = addCondition(text, line, "AND").text; edit(next); run(0, sort, { query: next }); }}
            onExample={(q) => { loadExample(q); run(0, sort, { query: q }); }} />}

          <div className="qb-box">
            <div className="qb-mirror" ref={mirrorRef} aria-hidden="true">{underline.map((s, i) => s.problem ? <mark key={i} className={"qb-m " + s.problem.severity + (hot === s.problem.code + s.problem.start ? " hot" : "")}>{s.text}</mark> : <Fragment key={i}>{s.text}</Fragment>)}{"\u200b"}</div>
            <textarea id="qb-text" ref={taRef} value={text} rows={4} spellCheck={false} autoCapitalize="off" autoCorrect="off" autoComplete="off" maxLength={rat.data?.limits.chars ?? 2000}
              placeholder={"Market Cap > 500 Cr\nP/E < 15\nROCE > 22%"} aria-describedby="qb-status qb-problems qb-syntax" aria-invalid={errors.length > 0}
              onChange={(e) => { setText(e.target.value); setUndo(null); setClosed(false); setForce(false); setCaret(e.target.selectionStart); }}
              onKeyDown={onKey} onKeyUp={(e) => { if (!["ArrowDown", "ArrowUp", "Enter", "Tab", "Escape"].includes(e.key)) setCaret(e.currentTarget.selectionStart); }}
              onClick={(e) => setCaret(e.currentTarget.selectionStart)} onSelect={(e) => setCaret(e.currentTarget.selectionStart)} onScroll={syncScroll} onBlur={() => setTimeout(() => setForce(false), 150)} />
            <span className="qb-count" aria-label="Characters used">{text.length.toLocaleString("en-IN")} / {(rat.data?.limits.chars ?? 2000).toLocaleString("en-IN")}</span>
          </div>
          <div className="qb-meta"><span id="qb-status" role="status" aria-live="polite" className={errors.length ? "qb-err" : valid ? "qb-ok" : ""}>{valid && <Icon name="check" />}{statusLine}</span></div>

          {opts.length > 0 && <ul className="qb-sugg" role="listbox" aria-label={comp.kind === "metric" ? "Ratio suggestions" : comp.kind === "operator" ? "Comparison suggestions" : "Joiner suggestions"}>
            {opts.map((o, i) => <li key={o.label} role="option" aria-selected={i === hi}><button className={i === hi ? "on" : ""} onMouseDown={(e) => e.preventDefault()} onClick={() => accept(o)}><b>{o.label}</b><small>{o.sub}</small>{o.locked && <span className="qb-lk"><Icon name="lock" />{TIER[o.locked].n}</span>}</button></li>)}
            <li className="qb-hint" aria-hidden="true"><small>↑ ↓ to choose, Enter or Tab to add, Esc to close</small></li>
          </ul>}
          {!opts.length && <div className="qb-syntax" id="qb-syntax">
            <ul>
              {cmpOn ? <li><b>Each line is one condition</b>: a figure, a comparison and a value or another figure, like <code className="qb-inl">ROE &gt; 15</code> or <code className="qb-inl">ROCE &gt; ROE</code>.</li>
                : <li><b>Each line is one condition</b>: a ratio, a comparison and a value, like <code className="qb-inl">ROE &gt; 15</code>.</li>}
              <li><b>AND</b> requires all conditions to match.</li>
              <li><b>OR</b> allows alternative conditions.</li>
              <li><b>Use brackets</b> to group conditions, like <code className="qb-inl">(P/E &lt; 12 OR ROCE &gt; 25%)</code>.</li>
            </ul>
            <details className="qb-synx"><summary>View syntax examples</summary>
              <ul>{[["Market Cap > 500 Cr", "A size limit, in crore"], ["ROE BETWEEN 15 AND 25", "A range, both ends included"], ["Debt to equity < 0.5\nSales growth 5 years > 12", "Two lines: both must match"], ["P/E < 15\nAND (ROCE > 20 OR Dividend yield > 2)", "Brackets keep the OR together"]].map(([q, d]) => (
                <li key={q}><pre>{q}</pre><small>{d}</small><button type="button" className="lnk" onClick={() => { loadExample(q); requestAnimationFrame(() => taRef.current?.focus()); }}>Use this</button></li>))}</ul>
              <p className="qb-sub">Every rule, with a syntax table and ten examples: <button className="lnk" onClick={() => { setRulesOpen(true); requestAnimationFrame(() => document.getElementById("qb-rules")?.scrollIntoView({ block: "nearest", behavior: "smooth" })); }}>Rules for writing a query</button>.</p>
            </details>
          </div>}

          <div id="qb-problems">
            {problems.length > 0 && <ul className="qb-probs" aria-label="Problems with the query">
              {problems.map((p, i) => (
                <li key={p.code + p.start + i} className={"qb-p " + p.severity} onMouseEnter={() => setHot(p.code + p.start)} onMouseLeave={() => setHot("")} onFocus={() => setHot(p.code + p.start)} onBlur={() => setHot("")}>
                  <span className="qb-pi"><Icon name={p.severity === "error" ? "alert" : "info"} /></span>
                  <div>
                    <div className="qb-pw"><button className="lnk" onClick={() => jump(p)} aria-label={`Go to line ${p.line}, column ${p.col}`}>Line {p.line}, column {p.col}</button>{p.text && <code>{p.text}</code>}<span className="qb-kind">{p.severity === "error" ? "Needs fixing" : "Check this"}</span></div>
                    <p>{p.message}</p>
                    {(() => { const r = ruleFor(p); return r && <p className="qb-rule"><b>Rule:</b> {r.rule} <b>Fix:</b> {r.fix}{r.bad && r.good && <> For example <code>{r.bad}</code> becomes <code>{r.good}</code>.</>}</p>; })()}
                    <div className="qb-fx">
                      {p.fixes.map((f) => <button key={f.label} className={"qb-fix" + (onlyFix(p) === f ? " one" : "")} onClick={() => takeFix(f)}>{onlyFix(p) === f ? "Fix it: " : ""}{f.label}</button>)}
                      {p.seeAll && <button className="qb-fix ghost" onClick={() => openAll(p.name || "")}>See all ratios</button>}
                      {p.code === "plan_locked" && p.plan && <button className="qb-fix ghost" onClick={() => ask(p.plan!, p.message)}>See the {TIER[p.plan].n} plan</button>}
                    </div>
                  </div>
                </li>))}
            </ul>}
          </div>

          {valid && val?.reading && <details className="qb-reading" open={val.conditions <= 6}><summary>How we read your query</summary><ReadingTree r={val.reading} />
            {val.canonical && val.canonical !== text && <button className="alx-link" onClick={() => edit(val.canonical!)}>Write the ratio names out in full</button>}</details>}

          {undo != null && <p className="qb-undo">Your earlier query was replaced. <button className="lnk" onClick={() => { setText(undo); setUndo(null); }}>Undo</button></p>}

          <div className="qb-opts-row">
            {rat.data?.recentResults.available && <label className="qb-check"><input type="checkbox" checked={recent} onChange={(e) => setRecent(e.target.checked)} /><span>Show only recent results <Info g={{ key: "qb-recent", label: "Show only recent results", what: "Keeps only the companies that have already reported the latest quarter, so every figure in the results is from the same quarter. The others are counted and named as left out." }} /><small>Only companies that have reported the quarter ended {quarterLabel(rat.data.recentResults.quarterEnd)} ({nf(rat.data.recentResults.companies, 0)} so far)</small></span></label>}
            <div className="qb-run-g">
              {runWhy && <span className="qb-why" aria-live="polite">{runWhy}</span>}
              <div className="scr-cm" ref={colBox}><button ref={colBtn} className="btn" aria-expanded={colMenu} aria-controls="qb-colmenu" aria-haspopup="dialog" onClick={() => setColMenu(!colMenu)}><Icon name="grid" />Columns{cols.length ? ` · +${cols.length}` : ""}</button>
                {colMenu && <div ref={colPop} id="qb-colmenu" className={"qb-colmenu card" + (colPlace.up ? " qb-cm-up" : "")} style={colPlace.max ? { maxHeight: colPlace.max } : undefined} role="dialog" aria-label="Add result columns"><p className="qb-sub">The table always shows market cap, price and the ratios in your query. Add more:</p>
                  <RatioPicker ratios={today.filter((r) => !r.locked && !cols.includes(r.key))} onPick={(r) => { if (cols.length < 12) setCols([...cols, r.key]); else toast("You can add up to 12 extra columns."); }} placeholder="Search a column to add" label="Search columns" />
                  <div className="qb-chips">{cols.map((k) => <button key={k} className="fchip" onClick={() => setCols(cols.filter((c) => c !== k))} aria-label={`Remove the ${byKey.get(k)?.label ?? k} column`}>{byKey.get(k)?.label ?? k}<span aria-hidden="true"> ✕</span></button>)}</div>
                  <button className="alx-link" onClick={() => { setColMenu(false); colBtn.current?.focus(); }}>Done</button></div>}</div>
              <button className={"qb-run" + (running ? " is-busy" : "") + (okFlash ? " is-ok" : "")} onClick={() => run(0)} disabled={running || !text.trim() || (!!val && !val.ok && !checking)} title={errors.length ? "Fix the problems first" : "Ctrl or Cmd + Enter"} aria-busy={running}>
                <Icon name={okFlash ? "check" : "play"} />{running ? "Running…" : okFlash ? `${nf(total, 0)} match${total === 1 ? "" : "es"}` : "Run this query"}</button>
            </div>
          </div>
          {runErr && <p className="qb-err" role="alert">{runErr}</p>}
        </section>

        {(bad || res) && <section className="card qb-res" id="qb-results" aria-label="Results">
          {bad && <div className="state"><h2>The query needs fixing first</h2>{bad.errors.map((e, i) => <p key={i}>{e.message}</p>)}</div>}
          {res && <>
            <div className="scr-top">
              <div aria-live="polite"><b className="scr-count">{nf(total, 0)}</b> <span className="muted">of {nf(res.universe, 0)} listed stocks match · {res.took} ms</span>{cmpOn && <ComparedLines query={ranText} />}</div>
              <div className="scr-tools"><button className="btn" onClick={exportCsv}><Icon name="table" />Download CSV</button></div>
            </div>
            {stale && <p className="qb-stale" role="status">You changed the query after this was run. <button className="lnk" onClick={() => run(0)}>Run it again</button></p>}
            {res.warnings.length > 0 && <ul className="qb-probs">{res.warnings.map((p, i) => <li key={i} className="qb-p warning"><span className="qb-pi"><Icon name="info" /></span><div><p>{p.message}</p></div></li>)}</ul>}
            {res.recent && <p className="qb-sub">Only companies that reported the quarter ended {quarterLabel(res.recent.quarterEnd)} are included. {nf(res.recent.dropped, 0)} other match{res.recent.dropped === 1 ? "" : "es"} left out because that quarter's results are not in yet.</p>}
            <ResultsTable res={res} byKey={byKey} running={running} onSort={onSort} onOpen={openCompany} />
            {res.capped ? (
              <div className="pl-cap"><Icon name="lock" /><span><b>Showing the first {res.limit} of {nf(total, 0)} matches.</b> Every paid plan shows every match and lets you download them.</span>
                <PlanButton tier={PLAN_FOR_SCREENER} anyPaid feature="Query builder, every match" onUnlock={() => ask(PLAN_FOR_SCREENER, "See every match on a paid plan.")} /></div>
            ) : total > PAGE && (
              <div className="pm-pager"><span>{page * PAGE + 1}–{Math.min(total, page * PAGE + PAGE)} of {nf(total, 0)}</span>
                <button className="btn" disabled={page === 0 || running} onClick={() => run((page - 1) * PAGE)}>Previous</button><button className="btn" disabled={(page + 1) * PAGE >= total || running} onClick={() => run((page + 1) * PAGE)}>Next</button></div>)}
            <details className="qb-left" open={res.leftOut.total > 0}>
              <summary>{res.leftOut.total > 0 ? `${nf(res.leftOut.total, 0)} companies were left out because a figure is missing` : "Every company had the figures this query needs"}</summary>
              <p className="qb-sub">A company with no value for a ratio never matches a condition on it, and is never guessed. {nf(res.withReport, 0)} of {nf(res.universe, 0)} listed companies have a full report loaded; the rest have only price and market cap.</p>
              {leftOutLines(res.leftOut.metrics, res.universe).length > 0 && <ul>{leftOutLines(res.leftOut.metrics, res.universe).map((l) => <li key={l}>{l}</li>)}</ul>}
              {res.leftOut.divisionByZero > 0 && <p className="qb-sub">{nf(res.leftOut.divisionByZero, 0)} {res.leftOut.divisionByZero === 1 ? "company was" : "companies were"} left out because the query divides by zero for {res.leftOut.divisionByZero === 1 ? "it" : "them"}.</p>}
            </details>
          </>}
          <Plain>The table lists companies that meet your rules. It does not say what to buy or sell. Open a company's report to see why a number looks the way it does. Figures are as of the last data refresh. General information, not investment advice.</Plain>
        </section>}

        {(res || basket) && <section className="card qb-save" aria-labelledby="qb-save-h">
          <h3 id="qb-save-h">{basket ? `Basket “${basket.name}”` : "Save this query as a basket"}</h3>
          {basket?.converted?.text && <p className="qb-sub qb-conv" role="note">{basket.converted.text}</p>}
          {!user ? <p className="qb-sub">Baskets are saved to your account so you can come back to them. <Link className="alx-link" to="/login">Sign in</Link> or <Link className="alx-link" to="/login">create a free account</Link> to keep up to 3.</p> : <>
            <div className="qb-saveform">
              <label>Basket name<input value={saveName} maxLength={80} onChange={(e) => setSaveName(e.target.value)} placeholder="e.g. Cheap and profitable" aria-invalid={!!nameBad} /></label>
              <label>Note (optional)<input value={saveNote} maxLength={300} onChange={(e) => setSaveNote(e.target.value)} placeholder="Why you made it" /></label>
              <div className="qb-saveb">
                {basket ? <><button className="btn" onClick={update} disabled={!!saveBlock || act.update.isPending || !dirty}>{dirty ? `Update “${basket.name}”` : "Saved"}</button>
                  <button className="btn" onClick={() => { loadedFor.current = null; setParams({}, { replace: true }); setSaveName(saveName + " copy"); }} title="Start a new basket from this query">Save as new</button></>
                  : <button className="btn" onClick={saveNew} disabled={!!saveBlock || act.create.isPending}><Icon name="star" />Save as basket</button>}
                <button type="button" className="btn" onClick={showBaskets}>View my baskets{baskets.data ? ` · ${capFirst(nBaskets)}/${baskets.data.max}` : ""}</button>
              </div>
            </div>
            {(saveBlock && (saveName.trim() || text.trim())) ? <p className="qb-sub" aria-live="polite">{saveBlock}</p> : null}
            {saveErr && <p className="qb-err" role="alert">{saveErr}</p>}
            {basket && dirty && <p className="qb-sub">You have changes that are not saved yet.</p>}
          </>}
        </section>}

        <div ref={bksRef} className="qb-bks-wrap"><BasketsView onOpen={openBasket} onRun={runBasket} onExamples={() => { setExOpen(true); requestAnimationFrame(() => document.getElementById("qb-ex-h")?.scrollIntoView({ block: "start", behavior: "smooth" })); }} current={basketId} /></div>

        <QueryRules open={rulesOpen} onToggle={toggleRules} onInsert={(q) => { loadExample(q); requestAnimationFrame(() => taRef.current?.focus()); }} />

        <div className="qb-foot faint"><Icon name="info" /> {rat.data ? `${nf(rat.data.ratios.length, 0)} ratios, ${nf(rat.data.aliases, 0)} accepted names. ` : ""}Ratios we do not calculate give an error instead of being ignored.</div>
      </div>

      <RatioDrawer ratios={ratios} open={drawer} onClose={() => setDrawer(false)} seed={seed} ask={ask} onInsert={insertName} onAdd={(r) => addLine(r.example)} />
    </div>
  );
}

