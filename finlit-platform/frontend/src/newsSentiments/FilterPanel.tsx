// Task #709 (pack src/components/FilterPanel.jsx): the filter panel and its 56px rail ("Hide filters"). Show and Duration choose one; the
// announcement types are many, each with its exact count from the server. Task #536's Subtype (the exchange's own categories) stays: it appears under
// the types once one is ticked, so nothing the old page offered is lost.
import type { Dispatch, SetStateAction } from "react";
import type { FeedTopic } from "../lib/feed";
import { IconChevronLeft, IconFilter } from "./icons";
import { ANNOUNCEMENT_TYPES, DURATIONS, spanWords, type Filters, type Scope } from "./model";
import { Tip } from "./primitives";

const nf = (n: number) => n.toLocaleString("en-IN");

export function FilterPanel({ filters, setFilters, typeCounts, typesNote, subs, watchCount, portfolioCount, activeCount, onHide, onReset, onPortfolioEmpty }: {
  filters: Filters; setFilters: Dispatch<SetStateAction<Filters>>; typeCounts: Record<string, number> | null; typesNote: string;
  subs: { busy: boolean; list: [string, number][] } | null; watchCount: number; portfolioCount: number; activeCount: number;
  onHide: () => void; onReset: () => void; onPortfolioEmpty: () => void }) {
  const scopes: { id: Scope; label: string; count: string; title: string }[] = [
    { id: "top", label: "Top stories", count: "All", title: "Every listed company" },
    { id: "watch", label: "My watchlist", count: nf(watchCount), title: `${nf(watchCount)} ${watchCount === 1 ? "company" : "companies"} in your watchlists` },
    { id: "portfolio", label: "My portfolio", count: nf(portfolioCount), title: `${nf(portfolioCount)} ${portfolioCount === 1 ? "company" : "companies"} in your portfolio` },
  ];
  const toggleType = (t: FeedTopic) => setFilters((f) => ({ ...f, sub: "", types: f.types.includes(t) ? f.types.filter((x) => x !== t) : f.types.concat(t) }));
  return (
    <aside className="ns-card ns-filters ns-scroll" aria-label="Filters" id="ns-filters">
      <div className="ns-filters__head">
        <h2 className="ns-filters__title">Filters</h2>
        <button type="button" className="ns-btn ns-btn--sm" onClick={onHide} aria-expanded="true" aria-controls="ns-filters"><IconChevronLeft width={13} height={13} />Hide</button>
      </div>

      <fieldset className="ns-fieldset">
        <legend className="ns-label">Show</legend>
        {scopes.map((s) => (
          <button key={s.id} type="button" className={"ns-check" + (filters.scope === s.id ? " is-on" : "")} aria-pressed={filters.scope === s.id} title={s.title}
            onClick={() => (s.id === "portfolio" && portfolioCount === 0 ? onPortfolioEmpty() : setFilters((f) => ({ ...f, scope: s.id })))}>
            <span className="ns-check__box ns-check__box--radio" aria-hidden="true">●</span>
            <span className="ns-check__text">{s.label}</span>
            <span className="ns-check__count ns-num">{s.count}</span>
          </button>
        ))}
      </fieldset>

      <fieldset className="ns-fieldset">
        <legend className="ns-label">Duration</legend>
        <div className="ns-seg" role="group" aria-label="Duration">
          {DURATIONS.map((d) => (
            <button key={d.id} type="button" className={filters.duration === d.id ? "is-on" : ""} aria-pressed={filters.duration === d.id} aria-label={d.full} title={d.full}
              onClick={() => setFilters((f) => ({ ...f, duration: d.id }))}>{d.label}</button>
          ))}
        </div>
      </fieldset>

      <fieldset className="ns-fieldset">
        <legend className="ns-label">Announcement type</legend>
        {ANNOUNCEMENT_TYPES.map((t) => {
          const on = filters.types.includes(t.key);
          return (
            <button key={t.key} type="button" className={"ns-check ns-check--tight" + (on ? " is-on" : "")} aria-pressed={on} onClick={() => toggleType(t.key)}>
              <span className="ns-check__box" aria-hidden="true">✓</span>
              <span className="ns-check__text">{t.label}</span>
              <span className="ns-check__count ns-num">{typeCounts ? nf(typeCounts[t.key] ?? 0) : "…"}</span>
            </button>
          );
        })}
        <p className="ns-note">{typesNote}</p>
      </fieldset>

      {subs && (
        <label className="ns-fieldset ns-sub">
          <span className="ns-label">Subtype</span>
          <select className="ns-select" value={filters.sub} disabled={subs.busy || (!subs.list.length && !filters.sub)} aria-label="Announcement subtype"
            onChange={(e) => setFilters((f) => ({ ...f, sub: e.target.value }))}>
            {subs.busy ? <option value="">Loading the subtypes…</option>
              : !subs.list.length && !filters.sub ? <option value="">No filing of these types {spanWords(filters.duration)}</option>
              : <><option value="">All subtypes ({nf(subs.list.reduce((a, [, n]) => a + n, 0))})</option>
                {(filters.sub && !subs.list.some(([c]) => c === filters.sub) ? [...subs.list, [filters.sub, 0] as [string, number]] : subs.list).map(([c, n]) => <option key={c} value={c}>{c} ({nf(n)})</option>)}</>}
          </select>
          <span className="ns-note">The exchange's own categories (NSE, BSE) within the ticked types, most filed first.</span>
        </label>
      )}

      {activeCount > 0 && <button type="button" className="ns-btn ns-btn--sm ns-btn--block" onClick={onReset}>Reset all filters</button>}
    </aside>
  );
}

export function FilterRail({ activeCount, onShow }: { activeCount: number; onShow: () => void }) {
  return (
    <aside className="ns-card ns-rail" aria-label="Filters hidden">
      <Tip content="Show filters" width={130}>
        <button type="button" className="ns-icon-btn" aria-label="Show filters" aria-expanded="false" onClick={onShow}><IconFilter /></button>
      </Tip>
      {activeCount > 0 && <span className="ns-badge ns-num" aria-label={activeCount + (activeCount === 1 ? " filter active" : " filters active")}>{activeCount}</span>}
      <span className="ns-label ns-rail__label">Filters</span>
    </aside>
  );
}
