// Task #740 (Chinmay Jain, 14 Dec 2026), word for word: "mkae filters in mutual fund screener at top just like we have in mutual fund in sense of ui rest we
// need to have all filter options present / Dont touch or make changes in mutual fund page". The Mutual Fund Screener's filters as the shared filter bar
// above the table (components/filterbar/FilterBar.tsx, the bar /funds, /etfs and the Mutual Fund Score screener use since task #656), used as it is:
//   filter row     Search, Fund type (type and sub-category), Fund house (and the fund house size), Plan, Option, Returns; + More filters, Reset, Hide filters
//   More filters   "Find a filter" and every other group of the old panel under the team's four headings (tasks #358, #372): FinLit Mutual Fund Score,
//                  Instrument and status, Risk, Cost, Size and age, Cap size, Investment style, Debt maturity band, Scheme structure, Portfolio, Theme,
//                  sector and strategy, Category market view, FinLit checklist
//   applied line   every filter on as a removable pill, and the live match count
// Hide filters folds the bar to one line (remembered in this browser, "finlit-fbar-mfscreen"); under 768 px the bar is a "Filters (n)" button opening a
// bottom sheet with every filter. The filters stay in the page address (lib/mfScreen queryToParams). Describes and filters; never advice.
import { Icon } from "../../lib/icons";
import { nf } from "../../lib/format";
import { chipsFor, isDefault, type SQ, type ScreenFacets } from "../../lib/mfScreen";
import { FilterBar, type FbPill } from "../../components/filterbar/FilterBar";
import { useScreenFilters } from "./Panel";
import "../../styles/mfscreen740.css";

export function ScreenBar({ q, set, text, setText, fac, waiting, canScore, total, loading, onReset, subLabel, tagLabel }: {
  q: SQ; set: (fn: (q: SQ) => SQ) => void; text: string; setText: (t: string) => void; fac?: ScreenFacets; waiting: boolean; canScore: boolean;
  /** funds the list matches (null while loading) */ total: number | null; loading: boolean; onReset: () => void;
  subLabel: (k: string) => string; tagLabel: (k: string) => string;
}) {
  const { row, more, moreOn } = useScreenFilters({ q, set, fac, waiting, canScore });
  const search = (
    <div className="mf-search-w fb-q mfs-fb-q" role="search" aria-label="Search funds"><span className="fb-sl" aria-hidden="true">Search</span>
      <label className="mf-search"><Icon name="search" /><span className="sr-only">Search by fund or fund house</span>
        <input type="search" value={text} onChange={(e) => setText(e.target.value)} placeholder="Fund or fund house" autoComplete="off" spellCheck={false} />
        {loading && <span className="mf-busy" role="status">Loading…</span>}</label>
    </div>);
  const pills: FbPill[] = chipsFor(q, subLabel, tagLabel).map((c) => ({ key: c.id, label: c.label, onRemove: () => { if (c.id === "q") setText(""); set((s) => c.clear(s)); } }));
  const count = total == null ? null : <><b>{nf(total, 0)}</b> fund{total === 1 ? "" : "s"} match</>;
  return <FilterBar id="mfscreen" search={search} row={row} more={more} moreOn={moreOn} pills={pills} count={count} onReset={onReset} canReset={!isDefault(q) || text.trim() !== ""} />;
}
