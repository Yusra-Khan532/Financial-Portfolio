// Task #709 (pack src/components/Feed.jsx): the filings grouped by day, in a fixed-column table (Tone 26% · Company 22% · Filing 52%, table-layout:
// fixed) so every day's columns line up; 15 rows a day, then "Show all N"; "Load older filings" at the end, 60 at a time.
import { useState } from "react";
import { IconClose, IconFilter } from "./icons";
import { ROWS_PER_DAY, dayLabel, type NsItem } from "./model";
import { Tip, ToneLabel } from "./primitives";
import { scoreLine, toneTooltip } from "./tone";

export type Token = { key: string; label: string; remove: () => void };

export function Feed({ groups, selectedId, onSelect, today, filtersOpen, onToggleFilters, activeCount, countText, tokens, state, emptyText, onReset,
  more, loadingMore, onLoadMore, onRetry }: {
  groups: { date: string; rows: NsItem[] }[]; selectedId: string | null; onSelect: (id: string) => void; today: string; filtersOpen: boolean; onToggleFilters: () => void;
  activeCount: number; countText: string; tokens: Token[]; state: "loading" | "error" | "ready"; emptyText: string; onReset: () => void;
  more: boolean; loadingMore: boolean; onLoadMore: () => void; onRetry: () => void }) {
  const [expanded, setExpanded] = useState<Record<string, boolean>>({});
  let rowIndex = 0;
  return (
    <section className="ns-card ns-feed" aria-label="Filings">
      <div className="ns-feed__bar">
        <div className="ns-feed__bar-left">
          <button type="button" className="ns-btn ns-btn--sm" onClick={onToggleFilters} aria-expanded={filtersOpen} aria-controls="ns-filters">
            <IconFilter width={13} height={13} />{filtersOpen ? "Hide filters" : "Show filters" + (activeCount ? " · " + activeCount : "")}
          </button>
          <span className="ns-num ns-feed__count" aria-live="polite">{state === "ready" ? countText : state === "loading" ? "Loading the filings…" : ""}</span>
        </div>
        {tokens.length > 0 && <div className="ns-tokens">
          {tokens.map((t) => <button key={t.key} type="button" className="ns-token" onClick={t.remove} aria-label={"Remove filter " + t.label}>{t.label}<IconClose width={12} height={12} /></button>)}
        </div>}
      </div>

      <div className="ns-feed__scroll ns-scroll" id="ns-feed-scroll">
        {state === "loading" && <div className="ns-skel" aria-busy="true" aria-label="Loading the filings">{Array.from({ length: 6 }, (_, i) => <i key={i} />)}</div>}
        {state === "error" && (
          <div className="ns-empty" role="alert">
            <div className="ns-empty__title">The filings could not be loaded</div>
            <div className="ns-empty__text">The feed did not answer just now. Please try again shortly.</div>
            <button type="button" className="ns-btn ns-btn--sm" onClick={onRetry}>Try again</button>
          </div>
        )}
        {state === "ready" && groups.map((g) => {
          const open = !!expanded[g.date];
          const rows = open ? g.rows : g.rows.slice(0, ROWS_PER_DAY);
          return (
            <div key={g.date} id={"ns-day-" + g.date} className="ns-day">
              <div className="ns-day__head"><span>{dayLabel(g.date, today)}</span><span className="ns-num">{g.rows.length} {g.rows.length === 1 ? "filing" : "filings"}</span></div>
              <table className="ns-table">
                <thead>
                  <tr><th scope="col" style={{ width: "26%" }}>Tone</th><th scope="col" style={{ width: "22%" }}>Company</th><th scope="col" style={{ width: "52%" }}>Filing</th></tr>
                </thead>
                <tbody>
                  {rows.map((it) => {
                    const delay = Math.min(rowIndex++, 14) * 25;
                    const sel = it.id === selectedId;
                    return (
                      <tr key={it.id} className={sel ? "is-selected" : undefined} style={{ animationDelay: delay + "ms" }} onClick={() => onSelect(it.id)} tabIndex={0} aria-selected={sel}
                        data-id={it.id} onKeyDown={(e) => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); onSelect(it.id); } }}>
                        <td>
                          <Tip content={toneTooltip(it)} width={it.score === null ? 280 : undefined}><ToneLabel tone={it.tone} /></Tip>
                          <div className="ns-score ns-num">{scoreLine(it)}</div>
                        </td>
                        <td>
                          <div className="ns-cell-strong ns-ellipsis" title={it.symbol || undefined}>{it.symbol || "Market"}</div>
                          <div className="ns-cell-sub ns-ellipsis" title={it.company}>{it.company}</div>
                        </td>
                        <td>
                          <div className="ns-clamp-2 ns-cell-body">{it.headline}</div>
                          <div className="ns-cell-sub ns-ellipsis">{it.type}{it.subtype ? " · " + it.subtype : ""}</div>
                        </td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
              {g.rows.length > ROWS_PER_DAY && (
                <button type="button" className="ns-more" aria-expanded={open} onClick={() => setExpanded((e) => ({ ...e, [g.date]: !open }))}>
                  {open ? "Show fewer ↑" : `Show all ${g.rows.length} ↓`}
                </button>
              )}
            </div>
          );
        })}
        {state === "ready" && groups.length === 0 && (
          <div className="ns-empty">
            <div className="ns-empty__title">Nothing here yet</div>
            <div className="ns-empty__text">{emptyText}</div>
            {activeCount > 0 && <button type="button" className="ns-btn ns-btn--sm" onClick={onReset}>Reset filters</button>}
          </div>
        )}
        {state === "ready" && more && (
          <button type="button" className="ns-more ns-more--older" disabled={loadingMore} onClick={onLoadMore}>{loadingMore ? "Loading older filings…" : "Load older filings ↓"}</button>
        )}
      </div>
    </section>
  );
}
