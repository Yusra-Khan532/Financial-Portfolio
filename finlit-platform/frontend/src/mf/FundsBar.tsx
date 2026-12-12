// Task #656 (FinLit MF, ETF and SIP Pulse change list, 12 Dec 2026), "Mutual funds page (/funds), 2. Move filters to the top": "The current left panel
// holds Search, Frequently visited funds, Fund type, Fund house, Plan, Option, Return range and Status; all of them move into the bar." The page's row of
// the shared filter bar (components/filterbar), per the "Filters per page" table:
//   quick screen chips  ELSS, Large-Cap, Flexi Cap, Small-Cap, Money Market, Corporate Bonds (the frequently visited funds), with "What are these?"
//   filter row          Search, Fund type, Fund house, Plan, Option, Return range
//   More filters        Status, Fund size, Expense ratio, Fund age, and the Mutual Fund Score range (Gold). Risk-o-meter is named with why it is not
//                       there yet: AMFI's files carry no risk-o-meter, so the site has none to filter on (finlit/mf.py).
// Everything stays in the page address (lib/mf.ts parseQuery / queryToParams), so a screen can be shared or bookmarked.
import { useMemo } from "react";
import { Icon } from "../lib/icons";
import { MORE_RANGES, catCount, cleanNum, tabDefaults, toggleAll, toggleCat, type FundFilters, type ListQuery, type SubCat } from "../lib/mf";
import { TABS, classify, keyLabel, type Card, type TabKey } from "../lib/mfCategories";
import { FbChoices, FbDrop, FbRange, FbSeg, FilterBar, type FbPill } from "../components/filterbar/FilterBar";
import { FrequentFunds, cardOn } from "./Dashboard";
import { Pick, type PickItem } from "./Pick";

const PLAN_OPTS: [string, string][] = [["Direct", "Direct"], ["Regular", "Regular"], ["", "All"]];
const OPTION_OPTS: [string, string][] = [["", "Growth"], ["IDCW", "IDCW"], ["All", "All"]];
const STATUS_WORD: Record<string, string> = { active: "Still publishing", stopped: "Stopped" };
const RET = [{ k: "1y", label: "1 year return (total)", short: "1 year" }, { k: "5y", label: "5 year return, per year (CAGR)", short: "5 years" }] as const;
const pct = (v: string) => `${v}%`;
const between = (lo: string, hi: string, f: (v: string) => string) => (lo && hi ? `${f(lo)} to ${f(hi)}` : lo ? `${f(lo)} or more` : `up to ${f(hi)}`);

export function FundsBar({ q, set, text, setText, filters, subs, loading, total, canScore, onReset, atStart, onScore }: {
  q: ListQuery; set: (p: Partial<ListQuery>) => void; text: string; setText: (t: string) => void; filters?: FundFilters; subs: SubCat[]; loading: boolean;
  /** schemes the list matches (null while loading or on the Ready list / Wishlist) */ total: number | null; canScore: boolean; onReset: () => void; atStart: boolean;
  onScore: (c: Card) => void;
}) {
  const d = tabDefaults(q.tab);
  const tabs: { key: TabKey | "all"; label: string }[] = [{ key: "all", label: "All funds" }, ...TABS];
  // each fund type's count for the plan, option and status chosen (as the ETF type filter shows "Equity 268")
  const tabCount = useMemo(() => {
    const m = new Map<string, number>(); let all = 0;
    for (const c of filters?.categories || []) { const n = catCount(c, q); all += n; const t = classify(c.name).tab; m.set(t, (m.get(t) || 0) + n); }
    m.set("all", all); return m;
  }, [filters, q]);
  const amcs: PickItem[] = useMemo(() => (filters?.amcs || []).map((a) => ({ value: a.name, label: a.name, count: q.status === "active" ? a.active : q.status === "stopped" ? a.total - a.active : a.total }))
    .filter((a) => a.count > 0), [filters, q.status]);
  const t = filters?.totals;
  const keys = subs.map((s) => s.key);
  const typeLabel = tabs.find((x) => x.key === q.tab)?.label ?? "All funds";
  const picked = q.cats === null ? subs.length : subs.filter((s) => q.cats!.includes(s.key)).length;
  const retOn = RET.filter((r) => q[`min${r.k}`] || q[`max${r.k}`]).length;

  const search = (
    <div className="mf-search-w fb-q" role="search" aria-label="Search schemes"><span className="fb-sl" aria-hidden="true">Search</span>
      <label className="mf-search"><Icon name="search" /><span className="sr-only">Search schemes by name or fund house</span>
        <input type="search" value={text} onChange={(e) => setText(e.target.value)} placeholder="Scheme or fund house" autoComplete="off" spellCheck={false} />
        {loading && <span className="mf-busy" role="status">Loading…</span>}</label>
    </div>);

  const row = (<>
    <FbDrop label="Fund type" value={q.tab === "all" ? "All funds" : `${typeLabel}${subs.length && q.cats !== null ? ` · ${picked} of ${subs.length}` : ""}`} on={q.tab === "all" ? 0 : 1} wide>
      <FbChoices name="Fund type" items={tabs.map((x) => ({ value: x.key, label: x.label, count: filters ? tabCount.get(x.key) ?? 0 : null }))} picked={[q.tab]}
        onPick={(tab) => set({ tab, cats: null, ...tabDefaults(tab) })} />
      {q.tab !== "all" && subs.length > 0 && (
        <div className="fb-sub">
          <p className="fb-note">{typeLabel}: {picked} of {subs.length} categories</p>
          <FbChoices name={`${typeLabel} categories`} multi items={[{ value: "__all", label: `All ${typeLabel.toLowerCase()} categories` }, ...subs.map((s) => ({ value: s.key, label: s.label, count: s.count }))]}
            picked={q.cats === null ? ["__all", ...keys] : q.cats} onPick={(k) => set({ cats: k === "__all" ? toggleAll(q.cats) : toggleCat(q.cats, k, keys) })} />
        </div>)}
    </FbDrop>
    <Pick label="Fund house" value={q.amc} items={amcs} any="All fund houses" onChange={(v) => set({ amc: v })} />
    <FbSeg label="Plan" value={q.plan} onChange={(v) => set({ plan: v })} options={PLAN_OPTS} />
    <FbSeg label="Option" value={q.option === "Other" ? "All" : q.option} onChange={(v) => set({ option: v })} options={OPTION_OPTS} />
    <FbDrop label="Return range" value={retOn ? "On" : undefined} on={retOn} wide>
      <div className="fb-stack">
        {RET.map((r) => <FbRange key={r.k} label={r.label} unit="%" lo={q[`min${r.k}`]} hi={q[`max${r.k}`]} clean={cleanNum}
          onPair={(lo, hi) => set({ [`min${r.k}`]: lo, [`max${r.k}`]: hi } as Partial<ListQuery>)} />)}
        <p className="fb-note">Schemes without a figure for a period (younger funds, IDCW options) are left out while a range is set for it.</p>
      </div>
    </FbDrop>
  </>);

  const moreOn = (q.status ? 1 : 0) + MORE_RANGES.filter((r) => q[r.lo] || q[r.hi]).length + (q.minsc || q.maxsc ? 1 : 0);
  const more = (<>
    <fieldset className="fb-range fb-status"><legend>Status</legend>
      <FbChoices name="Status" items={[
        { value: "active", label: "Still publishing", count: t ? t.active : null }, { value: "stopped", label: "Stopped", count: t ? t.schemes - t.active : null }, { value: "", label: "All", count: t ? t.schemes : null },
      ]} picked={[q.status]} onPick={(v) => set({ status: v as ListQuery["status"] })} />
    </fieldset>
    {MORE_RANGES.map((r) => <FbRange key={r.k} label={r.label} unit={r.unit} lo={q[r.lo]} hi={q[r.hi]} clean={cleanNum} onPair={(lo, hi) => set({ [r.lo]: lo, [r.hi]: hi } as Partial<ListQuery>)} />)}
    {canScore ? <FbRange label="Mutual Fund Score" unit="0 to 100" lo={q.minsc} hi={q.maxsc} min={0} max={100}
      clean={(s) => { const v = cleanNum(s); return v === "" ? "" : String(Math.min(100, Math.max(0, Number(v)))); }} onPair={(lo, hi) => set({ minsc: lo, maxsc: hi })} />
      : <div className="fb-range"><span className="fb-sl">Mutual Fund Score</span><p className="fb-note"><Icon name="lock" inline /> A Gold filter: the score range shows with the Gold plan.</p></div>}
    <div className="fb-range"><span className="fb-sl">Risk-o-meter</span><p className="fb-note">Not available yet: AMFI's files carry no risk-o-meter, so there is none to filter on.</p></div>
  </>);

  const pills: FbPill[] = [];
  if (q.q) pills.push({ key: "q", label: `Search: ${q.q}`, onRemove: () => { setText(""); set({ q: "" }); } });
  if (q.tab !== "all") {
    if (q.cats === null) pills.push({ key: "tab", label: typeLabel, onRemove: () => set({ tab: "all", cats: null, ...tabDefaults("all") }) });
    else for (const c of q.cats) pills.push({ key: "cat-" + c, label: keyLabel(c), onRemove: () => set({ cats: q.cats!.filter((x) => x !== c) }) });
  }
  if (q.amc) pills.push({ key: "amc", label: `Fund house: ${q.amc}`, onRemove: () => set({ amc: "" }) });
  if (q.plan !== d.plan) pills.push({ key: "plan", label: `Plan: ${q.plan || "All"}`, onRemove: () => set({ plan: d.plan }) });
  if (q.option !== d.option) pills.push({ key: "option", label: `Option: ${q.option === "" ? "Growth" : q.option === "Other" ? "Not stated" : q.option}`, onRemove: () => set({ option: d.option }) });
  for (const r of RET) { const lo = q[`min${r.k}`], hi = q[`max${r.k}`]; if (lo || hi) pills.push({ key: "r" + r.k, label: `${r.short}: ${between(lo, hi, pct)}`, onRemove: () => set({ [`min${r.k}`]: "", [`max${r.k}`]: "" } as Partial<ListQuery>) }); }
  if (q.status) pills.push({ key: "status", label: `Status: ${STATUS_WORD[q.status]}`, onRemove: () => set({ status: "" }) });
  for (const r of MORE_RANGES) { const lo = q[r.lo], hi = q[r.hi]; if (lo || hi) pills.push({ key: r.k, label: `${r.label}: ${between(lo, hi, (v) => (r.k === "aum" ? `₹${Number(v).toLocaleString("en-IN")} Cr` : r.k === "ter" ? `${v}%` : `${v} yrs`))}`, onRemove: () => set({ [r.lo]: "", [r.hi]: "" } as Partial<ListQuery>) }); }
  if (q.minsc || q.maxsc) pills.push({ key: "sc", label: `Score: ${between(q.minsc, q.maxsc, (v) => v)}`, onRemove: () => set({ minsc: "", maxsc: "" }) });

  const quick = <FrequentFunds bar q={q} onPick={(c) => set(cardOn(q, c) ? { cats: null, view: "" } : { tab: c.tab, cats: [c.key], view: "" })} onScore={onScore} />;
  const count = total == null ? null : <><b>{total.toLocaleString("en-IN")}</b> scheme{total === 1 ? "" : "s"} match</>;
  return <FilterBar id="funds" quick={quick} search={search} row={row} more={more} moreOn={moreOn} pills={pills} count={count} onReset={onReset} canReset={!atStart} />;
}
