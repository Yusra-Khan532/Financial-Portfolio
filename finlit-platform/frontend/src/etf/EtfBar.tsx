// Task #656 (FinLit MF, ETF and SIP Pulse change list, 12 Dec 2026), ETFs, "Filters move to the top bar": "Move both into the top bar: Type becomes the
// quick screen chips, Category a multi-select dropdown with counts. The search box … stays as the wide search in the filter row." The /etfs row of the
// shared filter bar (components/filterbar), per the "Filters per page" table:
//   quick screen chips  Equity, Gold, Silver, Debt, International, Liquid (Liquid is the Liquid / overnight category; the others are types), one on at a time
//   filter row          Search, Type (every type with its count, Blend too), Category (several, with counts), Fund house
//   More filters        Expense ratio, Traded a day, 1-year return, Premium to NAV; and the 5-year return range the list already had, kept
// "Hide filters" is the bar's own (remembered in this browser). Every filter stays in the page address (lib/etf toParams), so a list can be shared or
// bookmarked. Describes and filters; never advice.
import { useMemo, useState } from "react";
import { FILTERS, type EtfList, type FilterKey, type ListState } from "../lib/etf";
import { FbChoices, FbDrop, FbRange, FilterBar, type FbPill } from "../components/filterbar/FilterBar";
import { FbQuick } from "../components/filterbar/FbQuick";
import { SearchBox } from "../components/screener/FilterGroup";
import { Pick, type PickItem } from "../mf/Pick";

/** The quick screens: five types, and Liquid, which is a category of the Debt type (the list most asked for after the types). */
export const QUICK = [
  { id: "equity", label: "Equity", say: "ETFs that hold shares: an index, a sector, a theme or a strategy." },
  { id: "gold", label: "Gold", say: "ETFs that hold physical gold." },
  { id: "silver", label: "Silver", say: "ETFs that hold physical silver." },
  { id: "debt", label: "Debt", say: "ETFs that hold bonds, government securities or overnight lending (liquid ETFs among them)." },
  { id: "international", label: "International", say: "ETFs that hold shares listed outside India." },
  { id: "liquid", label: "Liquid", say: "Liquid and overnight ETFs: the Liquid / overnight category of the Debt type." },
] as const;
const LIQUID = "liquid";
const isType = (id: string) => id !== LIQUID;

/** The chip that is on: one type alone (and no Liquid), or the Liquid category alone (and no type). Anything else turns no chip on; the pills say what is set. */
export function quickOn(s: ListState): string {
  if (s.asset.length === 1 && !(s.category.length === 1 && s.category[0] === LIQUID)) return QUICK.some((c) => c.id === s.asset[0]) ? s.asset[0] : "";
  if (!s.asset.length && s.category.length === 1 && s.category[0] === LIQUID) return LIQUID;
  return "";
}

/** Picking a chip: one at a time; the chip that is on turns off. A type keeps the categories picked (they narrow it); Liquid replaces them. */
export function withQuick(s: ListState, id: string): Partial<ListState> {
  const on = quickOn(s);
  if (on === id) return isType(id) ? { asset: [] } : { category: [] };
  if (isType(id)) return { asset: [id], category: on === LIQUID ? [] : s.category };
  return { asset: [], category: [LIQUID] };
}

const between = (lo: number | null, hi: number | null, f: (v: number) => string) => (lo != null && hi != null ? `${f(lo)} to ${f(hi)}` : lo != null ? `${f(lo)} or more` : `up to ${f(hi as number)}`);
const unitOf: Record<FilterKey, (v: number) => string> = {
  ter: (v) => `${v}%`, ret1y: (v) => `${v}%`, ret5y: (v) => `${v}%`, premium: (v) => `${v}%`, turnover: (v) => `₹${v.toLocaleString("en-IN")} Cr`,
};
const clean = (s: string) => { const t = s.trim().replace(/,/g, ""); return t === "" || !Number.isFinite(Number(t)) || Math.abs(Number(t)) > 100000 ? "" : String(Number(t)); };
const str = (v: number | null | undefined) => (v == null ? "" : String(v));
const num = (v: string): number | null => (v === "" ? null : Number(v));

export function EtfBar({ state, data, update, onReset, list }: {
  state: ListState; data?: EtfList; /** changes some of the list's state (the page goes back to the first page) */ update: (p: Partial<ListState>) => void; onReset: () => void; list?: Parameters<typeof FilterBar>[0]["list"] }) {
  const [catQ, setCatQ] = useState("");
  const groups = data?.groups ?? [];
  const cats = data?.categories ?? [];
  const typeName = (k: string) => groups.find((g) => g.key === k)?.label ?? k;
  const catName = (k: string) => cats.find((c) => c.key === k)?.label ?? k;
  const catRows = cats.filter((c) => c.label.toLowerCase().includes(catQ.trim().toLowerCase()));
  const houses: PickItem[] = useMemo(() => (data?.fundHouses ?? []).map((h) => ({ value: h.name, label: h.name, count: h.count })), [data?.fundHouses]);
  const toggle = (list: string[], v: string) => (list.includes(v) ? list.filter((x) => x !== v) : [...list, v]);
  const setBound = (k: FilterKey, lo: string, hi: string) => {
    const bounds = { ...state.bounds };
    if (lo === "" && hi === "") delete bounds[k]; else bounds[k] = [num(lo), num(hi)];
    update({ bounds });
  };
  const count = (id: string) => (isType(id) ? groups.find((g) => g.key === id)?.count : cats.find((c) => c.key === id)?.count) ?? null;

  const quick = <FbQuick label="Quick screens" items={QUICK.map((c) => ({ id: c.id, label: c.label, say: c.say, count: data ? count(c.id) ?? 0 : null }))} on={quickOn(state)}
    onPick={(id) => update(withQuick(state, id))}
    about="Each chip keeps one kind of ETF; the number is how many are listed. The type follows from the category its registered name matches; Liquid is a category of the Debt type." />;

  const search = (
    <div className="fb-q" role="search" aria-label="Search ETFs"><span className="fb-sl" aria-hidden="true">Search</span>
      <SearchBox value={state.q} onChange={(v) => update({ q: v.trim() })} placeholder="nifty bank, gold, liquid, HDFC, INF204KB14I2…" label="Search ETFs by name, symbol, fund house or ISIN" delay={250} />
    </div>);

  const row = (<>
    <FbDrop label="Type" value={state.asset.length === 1 ? typeName(state.asset[0]) : state.asset.length ? `${state.asset.length} types` : undefined} on={state.asset.length}>
      <FbChoices name="Type" multi items={groups.filter((g) => g.count || state.asset.includes(g.key)).map((g) => ({ value: g.key, label: g.label, count: g.count }))} picked={state.asset}
        onPick={(k) => update({ asset: toggle(state.asset, k) })} />
      {!groups.length && <p className="fb-note">No types loaded yet.</p>}
    </FbDrop>
    <FbDrop label="Category" value={state.category.length === 1 ? catName(state.category[0]) : state.category.length ? `${state.category.length} categories` : undefined} on={state.category.length} wide>
      <label className="fb-find"><span className="sr-only">Search categories</span><input type="search" value={catQ} onChange={(e) => setCatQ(e.target.value)} placeholder="Search category" /></label>
      <FbChoices name="Category" multi items={catRows.map((c) => ({ value: c.key, label: c.label, count: c.count }))} picked={state.category}
        onPick={(k) => update({ category: toggle(state.category, k) })} />
      {!cats.length && <p className="fb-note">No categories loaded yet.</p>}
      {!!cats.length && !catRows.length && <p className="fb-note">No category matches “{catQ}”.</p>}
      <p className="fb-note">Read from each ETF's registered name (AMFI); where the name does not say clearly, the ETF is under Not classified.</p>
    </FbDrop>
    <Pick label="Fund house" value={state.house} items={houses} any="All fund houses" onChange={(v) => update({ house: v })} />
  </>);

  const moreOn = Object.keys(state.bounds).length;
  const more = (<>
    {FILTERS.map((f) => <FbRange key={f.key} label={f.label} unit={f.unit} lo={str(state.bounds[f.key]?.[0])} hi={str(state.bounds[f.key]?.[1])} min={f.key === "ter" || f.key === "turnover" ? 0 : undefined}
      clean={clean} onPair={(lo, hi) => setBound(f.key, lo, hi)} />)}
    <p className="fb-note fb-full">An ETF with no figure for a chosen range is left out, and counted under the table. Returns are price returns (dividends not included); the 5-year return is the total change, not a yearly rate.</p>
  </>);

  const pills: FbPill[] = [];
  if (state.q) pills.push({ key: "q", label: `Search: ${state.q}`, onRemove: () => update({ q: "" }) });
  for (const k of state.asset) pills.push({ key: "asset-" + k, label: `Type: ${typeName(k)}`, onRemove: () => update({ asset: state.asset.filter((x) => x !== k) }) });
  for (const k of state.category) pills.push({ key: "cat-" + k, label: catName(k), onRemove: () => update({ category: state.category.filter((x) => x !== k) }) });
  if (state.house) pills.push({ key: "house", label: `Fund house: ${state.house}`, onRemove: () => update({ house: "" }) });
  for (const f of FILTERS) {
    const b = state.bounds[f.key];
    if (b) pills.push({ key: f.key, label: `${f.short}: ${between(b[0], b[1], unitOf[f.key])}`, onRemove: () => setBound(f.key, "", "") });
  }

  const total = data?.total;
  const countLine = total == null ? null : <><b>{total.toLocaleString("en-IN")}</b> ETF{total === 1 ? "" : "s"} match</>;
  return <FilterBar id="etfs" quick={quick} search={search} row={row} more={more} moreOn={moreOn} pills={pills} count={countLine} onReset={onReset} canReset={pills.length > 0} list={list} />;
}
