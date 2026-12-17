// Task #714 (the pack's components/FilterBar.jsx): the "All calls" header (Latest / Upcoming with their counts, how many are shown, Sort) and the one row
// of pill filters. Type, Has deck, AI summary, Quarter and Companies run on the server over every call, with the server's counts (each worked out with
// the other filters on); Time stated and "Show only this day" run on the calls loaded on the page (the API has no such filter).
import type { Facets, Sort, Tab } from "../lib/concalls";
import { CALL_TYPES, HAS_FILTERS, SCOPES, SORTS } from "./content";
import { dayLabel, isFiltered, quarterPills, type Filters } from "./calls";
import { Tip } from "./parts";

const nf = (n: number) => n.toLocaleString("en-IN");

export function CallsHeader({ tab, onTab, counts, sort, onSort, shown, total, filtered, note }: {
  tab: Tab; onTab: (t: Tab) => void; counts: { latest: number; upcoming: number } | null; sort: Sort; onSort: (s: Sort) => void;
  shown: number; total: number; filtered: boolean; /** what the page's own filters (one day, time stated) leave, in place of the count line */ note?: string | null;
}) {
  const tabs: [Tab, string][] = [["latest", "Latest"], ["upcoming", "Upcoming"]];
  const which = sort === "az" ? "first" : tab === "upcoming" ? (sort === "old" ? "furthest" : "soonest") : sort === "old" ? "oldest" : "newest";
  return (
    <div className="cdw-sechead">
      <div className="cdw-sechead__left">
        <h2 id="cdw-wall-h" className="cdw-h2">All calls</h2>
        <div className="cdw-seg" role="tablist" aria-label="Which calls">
          {tabs.map(([k, l]) => (
            <button key={k} type="button" role="tab" aria-selected={tab === k} className={tab === k ? "is-on" : ""} onClick={() => onTab(k)}>
              {l}{counts ? <span className="cdw-count cdw-num">{nf(counts[k])}</span> : null}
            </button>
          ))}
        </div>
        {note ? <span className="cdw-hint">{note}</span>
          : total > 0 && <span className="cdw-hint">Showing the {which} {nf(shown)} of {nf(total)}{filtered ? " that match" : ""}</span>}
      </div>
      <div className="cdw-seg" role="group" aria-label="Sort">
        {SORTS.map(([k, l]) => (
          <button key={k} type="button" className={sort === k ? "is-on" : ""} aria-pressed={sort === k} onClick={() => onSort(k)}>{l}</button>
        ))}
      </div>
    </div>
  );
}

export function FilterBar({ f, facets, timeCount, set, reset, signedIn }: {
  f: Filters; facets: Facets | null | undefined; timeCount: number; set: (patch: Partial<Filters>) => void; reset: () => void; signedIn: boolean;
}) {
  const kinds = facets?.kind ?? [];
  const kn = (api: string) => kinds.find((x) => x.v === api)?.n ?? 0;
  const all = kinds.reduce((a, x) => a + x.n, 0);
  const types: [string, string, number | null][] = [["", "All", facets ? all : null], [CALL_TYPES.earnings.api, CALL_TYPES.earnings.short, facets ? kn(CALL_TYPES.earnings.api) : null],
    [CALL_TYPES.investor.api, CALL_TYPES.investor.short, facets ? kn(CALL_TYPES.investor.api) : null]];
  const count = (k: string): number | null => (k === "time" ? timeCount : facets ? facets.has[k as "ppt" | "summary"] ?? null : null);
  const toggleHas = (k: string) => (k === "time" ? set({ time: !f.time }) : set({ has: f.has.includes(k) ? f.has.filter((x) => x !== k) : [...f.has, k] }));
  const isOn = (k: string) => (k === "time" ? f.time : f.has.includes(k));
  const { pills, more } = quarterPills(facets?.quarter, f.quarter);
  return (
    <div className="cdw-filters" role="group" aria-label="Filter calls">
      {types.map(([k, l, n]) => (
        <button key={l} type="button" className={`cdw-pill${f.kind === k ? " is-on" : ""}`} aria-pressed={f.kind === k} onClick={() => set({ kind: k })}>
          {l}{n != null ? <span className="cdw-count cdw-num">{nf(n)}</span> : null}
        </button>
      ))}
      <span className="cdw-divider" aria-hidden="true" />
      {HAS_FILTERS.map((h) => {
        const on = isOn(h.key), n = count(h.key);
        return (
          <Tip key={h.key} text={h.tip}>
            <button type="button" className={`cdw-pill${on ? " is-on" : ""}`} aria-pressed={on} onClick={() => toggleHas(h.key)} disabled={!on && n === 0}>
              {h.label}{n != null ? <span className="cdw-count cdw-num">{nf(n)}</span> : null}
            </button>
          </Tip>
        );
      })}
      <span className="cdw-divider" aria-hidden="true" />
      <button type="button" className={`cdw-pill${!f.quarter ? " is-on" : ""}`} aria-pressed={!f.quarter} onClick={() => set({ quarter: "" })}>Any quarter</button>
      {pills.map((q) => (
        <button key={q} type="button" className={`cdw-pill${f.quarter === q ? " is-on" : ""}`} aria-pressed={f.quarter === q} onClick={() => set({ quarter: q })}>
          {q === "none" ? "Not stated" : q}
        </button>
      ))}
      {more.length > 0 && (
        <label className="cdw-pill cdw-pill--sel">
          <span className="cdw-sr">Other quarter</span>
          <select id="cdw-more-q" value="" onChange={(e) => e.target.value && set({ quarter: e.target.value })}>
            <option value="">More quarters</option>
            {more.map((x) => <option key={x.v} value={x.v}>{x.v} · {nf(x.n)}</option>)}
          </select>
        </label>
      )}
      <span className="cdw-divider" aria-hidden="true" />
      {SCOPES.map(([k, l]) => {
        const n = facets?.scope[k];
        return (
          <button key={k} type="button" className={`cdw-pill${f.scope === k ? " is-on" : ""}`} aria-pressed={f.scope === k} onClick={() => set({ scope: k })}
            title={k !== "all" && !signedIn ? "Sign in to see the calls of the companies in your portfolio and watchlists." : undefined}>
            {l}{n != null ? <span className="cdw-count cdw-num">{nf(n)}</span> : null}
          </button>
        );
      })}
      {f.day && (
        <button type="button" className="cdw-chip-x" onClick={() => set({ day: null })} aria-label={`Remove filter: only ${dayLabel(f.day)}`}>
          Only {dayLabel(f.day)}<span aria-hidden="true">×</span>
        </button>
      )}
      {isFiltered(f) && <button type="button" className="cdw-link cdw-link--clear" onClick={reset}>Clear all</button>}
    </div>
  );
}
