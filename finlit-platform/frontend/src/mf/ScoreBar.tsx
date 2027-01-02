// Task #656 (FinLit MF, ETF and SIP Pulse change list, 12 Dec 2026), Mutual Fund Score screener, "2. Filters on top, presets reworked": "Apply the top
// bar. The preset screens become the quick screen chips in the first row, and the score filters (score range, score label: Strong / Healthy / Average /
// Weak) move into the filter row. Re-check each preset's rules so it still returns a sensible list once combined with bar filters, and show the match
// count." The page's row of the shared filter bar (components/filterbar), per the "Filters per page" table:
//   quick screen chips  the present preset screens (lib/mfScoreUp VIEWS), one on at a time; each now keeps the other filters (withView)
//   filter row          Search, Score range, Score label, Category, Plan, Fund house
//   More filters        Returns (1, 3 and 5 years), Fund size, Expense ratio, Status; and the screener's other filters, kept: each of the score's four
//                       parts (Weak, Fair or Strong), Fund age, and "Only funds with full data"
// Every filter stays in the page address (lib/mfScoreUp queryToParams), so a screen can be shared or bookmarked. Describes and filters; never advice.
import { useMemo, useState } from "react";
import { cleanNum } from "../lib/mf";
import { LABELS, VIEWS, activeView, withView, type Facets, type SQuery } from "../lib/mfScoreUp";
import { FbChoices, FbDrop, FbRange, FbSeg, FilterBar, type FbPill } from "../components/filterbar/FilterBar";
import { FbQuick } from "../components/filterbar/FbQuick";
import { SearchBox } from "../components/screener/FilterGroup";
import { Pick, type PickItem } from "./Pick";

export const PARTS = ["perf", "risk", "cost", "quality"] as const;
const PART_NAME: Record<(typeof PARTS)[number], string> = { perf: "Performance", risk: "Risk", cost: "Cost", quality: "Quality" };
/** A part filters by band only (the server refuses an exact part range: it would let repeated filtering recover the part's figure). */
export const BANDS = [["weak", "Weak", ["", "49.9"]], ["fair", "Fair", ["50", "69.9"]], ["strong", "Strong", ["70", ""]]] as const;
export const bandOfRange = (r: [string, string]) => BANDS.find(([, , b]) => b[0] === r[0] && b[1] === r[1])?.[0] ?? "";
const bandWord = (r: [string, string]) => BANDS.find(([id]) => id === bandOfRange(r))?.[1] ?? "";
const PLANS: [string, string][] = [["Direct", "Direct"], ["Regular", "Regular"], ["all", "All"]];
const STATUSES = [{ value: "", label: "Rated and provisional" }, { value: "RATED", label: "Rated" }, { value: "PROVISIONAL", label: "Provisional" }];
const RET = [["r1y", "1 year return", "1Y"], ["r3y", "3 year return, per year", "3Y"], ["r5y", "5 year return, per year", "5Y"]] as const;
const between = (lo: string, hi: string, f: (v: string) => string) => (lo && hi ? `${f(lo)} to ${f(hi)}` : lo ? `${f(lo)} or more` : `up to ${f(hi)}`);
const pct = (v: string) => `${v}%`;
const score = (s: string) => { const v = cleanNum(s); return v === "" ? "" : String(Math.min(100, Math.max(0, Number(v)))); };
const planN = (n: Record<string, number> | undefined, plan: string) => (!n ? 0 : plan === "all" ? Object.values(n).reduce((a, b) => a + b, 0) : n[plan] ?? 0);

export function ScoreBar({ q, set, setQ, facets, total, onReset, list }: {
  q: SQuery; set: (p: Partial<SQuery>) => void; /** replaces the whole query (a preset, a removed preset pill) */ setQ: (n: SQuery) => void;
  facets?: Facets; /** funds the list matches (null while loading) */ total: number | null; onReset: () => void; list?: Parameters<typeof FilterBar>[0]["list"];
}) {
  const [catQ, setCatQ] = useState("");
  const view = activeView(q);
  const cats = useMemo(() => (facets?.categories || []).filter((c) => q.plan === "all" || (c.n[q.plan] ?? 0) > 0), [facets, q.plan]);
  const catRows = cats.filter((c) => c.label.toLowerCase().includes(catQ.trim().toLowerCase()));
  const catName = (sub: string) => facets?.categories.find((c) => c.sub === sub)?.label ?? sub;
  const amcs: PickItem[] = useMemo(() => (facets?.amcs || []).map((a) => ({ value: a.name, label: a.name.replace(/\s*mutual fund\s*$/i, ""), count: planN(a.n, q.plan) })).filter((a) => a.count > 0),
    [facets, q.plan]);
  const scoreOn = q.min || q.max ? 1 : 0;

  const quick = <FbQuick label="Quick screens" items={VIEWS.map((v) => ({ id: v.id, label: v.label, say: v.say }))} on={view} onPick={(id) => setQ(withView(q, id))}
    about="Ready-made rules on the score and its four parts. Each one keeps the other filters you set, so it can be narrowed to a category, a plan or a fund house." />;

  const search = (
    <div className="fb-q" role="search" aria-label="Search funds"><span className="fb-sl" aria-hidden="true">Search</span>
      <SearchBox value={q.q} onChange={(v) => set({ q: v })} placeholder="Fund name" label="Search in results by fund name" delay={250} />
    </div>);

  const row = (<>
    <FbDrop label="Score range" value={scoreOn ? between(q.min, q.max, (v) => v) : undefined} on={scoreOn}>
      <FbRange label="Mutual Fund Score" unit="0 to 100" lo={q.min} hi={q.max} min={0} max={100} clean={score} onPair={(lo, hi) => set({ min: lo, max: hi })} />
    </FbDrop>
    <FbDrop label="Score label" value={q.labels.length === 1 ? q.labels[0] : q.labels.length ? `${q.labels.length} labels` : undefined} on={q.labels.length}>
      <FbChoices name="Score label" multi items={LABELS.map((l) => ({ value: l, label: l, count: facets?.labels ? planN(facets.labels[l], q.plan) : null }))} picked={q.labels}
        onPick={(l) => set({ labels: q.labels.includes(l) ? q.labels.filter((x) => x !== l) : [...q.labels, l] })} />
    </FbDrop>
    <FbDrop label="Category" value={q.subs.length === 1 ? catName(q.subs[0]) : q.subs.length ? `${q.subs.length} categories` : undefined} on={q.subs.length} wide>
      <label className="fb-find"><span className="sr-only">Search categories</span><input type="search" value={catQ} onChange={(e) => setCatQ(e.target.value)} placeholder="Search category" /></label>
      <FbChoices name="Category" multi items={catRows.map((c) => ({ value: c.sub, label: c.label, count: planN(c.n, q.plan) }))} picked={q.subs}
        onPick={(sub) => set({ subs: q.subs.includes(sub) ? q.subs.filter((x) => x !== sub) : [...q.subs, sub] })} />
      {!cats.length && <p className="fb-note">No categories loaded yet.</p>}
      {!!cats.length && !catRows.length && <p className="fb-note">No category matches “{catQ}”.</p>}
    </FbDrop>
    <FbSeg label="Plan" value={q.plan === "ETF" ? "all" : q.plan} onChange={(v) => set({ plan: v })} options={PLANS} />
    <Pick label="Fund house" value={q.amc} items={amcs} any="All fund houses" onChange={(v) => set({ amc: v })} />
  </>);

  const preset = VIEWS.find((v) => v.id === view);
  // a part the preset on sets is the preset's (its chip and pill say so), not one of More filters'
  const partsOn = PARTS.filter((k) => (q[k][0] || q[k][1]) && !(preset && k in preset.set)).length;
  const moreOn = RET.filter(([k]) => q[k][0] || q[k][1]).length + (q.aum[0] || q.aum[1] ? 1 : 0) + (q.terMin || q.terMax ? 1 : 0) + (q.status ? 1 : 0) + partsOn
    + (q.age[0] || q.age[1] ? 1 : 0) + (q.full ? 1 : 0);
  const more = (<>
    <fieldset className="fb-range fb-stack fb-rets"><legend>Returns</legend>
      {RET.map(([k, label]) => <FbRange key={k} label={label} unit="%" lo={q[k][0]} hi={q[k][1]} clean={cleanNum} onPair={(lo, hi) => set({ [k]: [lo, hi] } as Partial<SQuery>)} />)}
    </fieldset>
    <FbRange label="Fund size" unit="₹ Cr" lo={q.aum[0]} hi={q.aum[1]} min={0} clean={cleanNum} onPair={(lo, hi) => set({ aum: [lo, hi] })} />
    <FbRange label="Expense ratio" unit="%" lo={q.terMin} hi={q.terMax} min={0} max={20} clean={cleanNum} onPair={(lo, hi) => set({ terMin: lo, terMax: hi })} />
    <fieldset className="fb-range fb-status"><legend>Status</legend>
      <FbChoices name="Status" items={STATUSES} picked={[q.status]} onPick={(v) => set({ status: v })} />
    </fieldset>
    <fieldset className="fb-range fb-parts"><legend>Score parts</legend>
      {PARTS.map((k) => <FbSeg key={k} label={PART_NAME[k]} value={bandOfRange(q[k])} options={[["", "Any"], ...BANDS.map(([id, t]) => [id, t] as [string, string])]}
        onChange={(id) => set({ [k]: id ? [...BANDS.find(([b]) => b === id)![2]] : ["", ""] } as Partial<SQuery>)} />)}
    </fieldset>
    <FbRange label="Fund age" unit="years" lo={q.age[0]} hi={q.age[1]} min={0} clean={cleanNum} onPair={(lo, hi) => set({ age: [lo, hi] })} />
    <label className="fb-o fb-full"><input type="checkbox" checked={q.full} onChange={() => set({ full: !q.full })} /><span>Only funds with full data</span></label>
  </>);

  const pills: FbPill[] = [];
  if (q.q) pills.push({ key: "q", label: `Search: ${q.q}`, onRemove: () => set({ q: "" }) });
  if (preset) pills.push({ key: "view", label: preset.label, onRemove: () => setQ(withView(q, preset.id)) });
  if (!preset && scoreOn) pills.push({ key: "score", label: `Score: ${between(q.min, q.max, (v) => v)}`, onRemove: () => set({ min: "", max: "" }) });
  for (const l of q.labels) pills.push({ key: "label-" + l, label: `Label: ${l}`, onRemove: () => set({ labels: q.labels.filter((x) => x !== l) }) });
  for (const s of q.subs) pills.push({ key: "sub-" + s, label: catName(s), onRemove: () => set({ subs: q.subs.filter((x) => x !== s) }) });
  if (q.plan !== "all") pills.push({ key: "plan", label: `Plan: ${q.plan}`, onRemove: () => set({ plan: "all" }) });
  if (q.amc) pills.push({ key: "amc", label: `Fund house: ${q.amc.replace(/\s*mutual fund\s*$/i, "")}`, onRemove: () => set({ amc: "" }) });
  for (const [k, , short] of RET) if (q[k][0] || q[k][1]) pills.push({ key: k, label: `${short} return: ${between(q[k][0], q[k][1], pct)}`, onRemove: () => set({ [k]: ["", ""] } as Partial<SQuery>) });
  if (q.aum[0] || q.aum[1]) pills.push({ key: "aum", label: `Fund size: ${between(q.aum[0], q.aum[1], (v) => `₹${Number(v).toLocaleString("en-IN")} Cr`)}`, onRemove: () => set({ aum: ["", ""] }) });
  if (q.terMin || q.terMax) pills.push({ key: "ter", label: `Expense ratio: ${between(q.terMin, q.terMax, pct)}`, onRemove: () => set({ terMin: "", terMax: "" }) });
  if (q.status) pills.push({ key: "status", label: `Status: ${q.status === "RATED" ? "Rated" : "Provisional"}`, onRemove: () => set({ status: "" }) });
  if (!preset) for (const k of PARTS) if (q[k][0] || q[k][1]) pills.push({ key: k, label: `${PART_NAME[k]}: ${bandWord(q[k]) || between(q[k][0], q[k][1], (v) => v)}`, onRemove: () => set({ [k]: ["", ""] } as Partial<SQuery>) });
  if (q.age[0] || q.age[1]) pills.push({ key: "age", label: `Fund age: ${between(q.age[0], q.age[1], (v) => `${v} yrs`)}`, onRemove: () => set({ age: ["", ""] }) });
  if (q.full) pills.push({ key: "full", label: "Full data only", onRemove: () => set({ full: false }) });

  const count = total == null ? null : <><b>{total.toLocaleString("en-IN")}</b> fund{total === 1 ? "" : "s"} match</>;
  return <FilterBar id="fund-score" quick={quick} search={search} row={row} more={more} moreOn={moreOn} pills={pills} count={count} onReset={onReset} canReset={pills.length > 0} list={list} />;
}
