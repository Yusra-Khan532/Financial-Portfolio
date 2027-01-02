// Task #716: the page head (breadcrumb, title, search with Type / Exchange / Sort, the meta line), the status tabs and the quick filters, as the pack's
// src/components/Toolbar.jsx draws them. The site's header already has the site search, the theme switch and Sign in, so they are not drawn again.
// "Add IPO dates to Google Calendar" is the site's own calendar feed (components/CalendarSync, task #297): a visitor is sent to sign in; a member
// opens the same panel as before (Add to Google Calendar, other calendar apps, copy or replace the address).
import { HeadFigures, type HeadFigure } from "../components/HeadFigures";
import { useEffect, useRef, useState, type ReactNode } from "react";
import { Link, useLocation } from "react-router";
import { useAuthMaybe } from "../lib/auth";
import { CalendarSync } from "../components/CalendarSync";
import { GMP_NOTE, TABS } from "./content";
import { QUICK, QUICK_KEYS, SORTS, type Filters, type QuickKey, type TabKey } from "./model";
import { I, Icon, Tip, useNarrow } from "./parts";

const Select = ({ label, value, onChange, options, id }: { label: string; value: string; onChange: (v: string) => void; options: [string, string][]; id: string }) => (
  <label className="ipd-flt__sel">
    <span className="ipd-sr">{label}</span>
    <select id={id} className="ipd-sel" value={value} onChange={(e) => onChange(e.target.value)}>
      {options.map(([v, l]) => <option key={v} value={v}>{l}</option>)}
    </select>
  </label>
);

/** "Add IPO dates to Google Calendar": sign in first as a visitor; a member gets the calendar panel. */
export function CalendarLink() {
  const auth = useAuthMaybe();
  const loc = useLocation();
  const [open, setOpen] = useState(false);
  const box = useRef<HTMLSpanElement>(null);
  useEffect(() => {
    if (!open) return;
    const away = (e: MouseEvent) => { if (box.current && !box.current.contains(e.target as Node)) setOpen(false); };
    const esc = (e: KeyboardEvent) => { if (e.key === "Escape") setOpen(false); };
    document.addEventListener("mousedown", away); document.addEventListener("keydown", esc);
    return () => { document.removeEventListener("mousedown", away); document.removeEventListener("keydown", esc); };
  }, [open]);
  const label = <><Icon d={I.cal} size={13} />Add IPO dates to Google Calendar</>;
  if (!auth?.user) {
    return <Tip text="Sign in to add IPO and results dates to your Google Calendar." short={false}>
      <Link className="ipd-lnk ipd-meta__lnk" to={`/login?next=${encodeURIComponent(loc.pathname)}`}>{label}</Link></Tip>;
  }
  return (
    <span className="ipd-cal" ref={box}>
      <button type="button" className="ipd-lnk ipd-meta__lnk" aria-expanded={open} aria-controls="ipd-cal-panel" onClick={() => setOpen((v) => !v)}>{label}</button>
      {open && <span className="ipd-cal__panel" id="ipd-cal-panel" role="region" aria-label="Your FinLit calendar"><CalendarSync /></span>}
    </span>
  );
}

export function PageHead({ filters, set, tab, typeCounts, exchCounts, updatedLabel, showFilters, crumb, figures }: {
  filters: Filters; set: (p: Partial<Filters>) => void; tab: TabKey; typeCounts: Record<"all" | "mainboard" | "sme", number>; exchCounts: Record<"NSE" | "BSE", number>;
  updatedLabel: string | null; showFilters: boolean; crumb?: ReactNode; figures?: HeadFigure[];
}) {
  // below 761px the site makes every field 16px (no zoom on a phone): a shorter placeholder fits whole there
  const phone = useNarrow(760);
  return (
    <section className={"ipd-head" + (figures ? " ipd-head--figs" : "")}>
      <nav aria-label="Breadcrumb" className="ipd-crumbs"><Link className="ipd-lnk" to="/">Home</Link><span aria-hidden="true">›</span>{crumb ?? <span>IPO</span>}</nav>
      <h1 className="ui-title ipd-h1">IPO dashboard</h1>
      {figures && <div className="ipd-figs"><HeadFigures items={figures} /></div>}
      {showFilters && (
        <div className="ipd-flt">
          <label className="ipd-flt__q">
            <Icon d={I.search} />
            <span className="ipd-sr">Search for any IPO</span>
            <input id="ipd-q" className="ipd-inp" type="search" placeholder={phone ? "Search an IPO" : "Search for any IPO"} value={filters.q} autoComplete="off"
              onChange={(e) => set({ q: e.target.value })} onKeyDown={(e) => { if (e.key === "Escape") set({ q: "" }); }} />
          </label>
          <Select id="ipd-type" label="Type" value={filters.board} onChange={(board) => set({ board: board as Filters["board"] })}
            options={[["all", `All types (${typeCounts.all})`], ["mainboard", `Mainboard (${typeCounts.mainboard})`], ["sme", `SME (${typeCounts.sme})`]]} />
          <Select id="ipd-ex" label="Exchange" value={filters.exchange} onChange={(exchange) => set({ exchange: exchange as Filters["exchange"] })}
            options={[["all", "All exchanges"], ["NSE", `NSE (${exchCounts.NSE})`], ["BSE", `BSE (${exchCounts.BSE})`]]} />
          <Select id="ipd-sort" label="Sort by" value={filters.sort} onChange={(sort) => set({ sort, dir: 1 })} options={SORTS[tab]} />
        </div>
      )}
      <div className="ipd-meta">
        <span className="ipd-meta__item"><Icon d={I.clock} size={13} />Last updated <b className="ipd-num">{updatedLabel ?? "time not recorded by the source"}</b></span>
        <CalendarLink />
        <Tip text={GMP_NOTE} focusable><span className="ipd-help"><Icon d={I.info} size={13} />About GMP</span></Tip>
      </div>
    </section>
  );
}

export function StatusTabs({ tab, counts, onTab, loading }: { tab: TabKey | null; counts: Record<TabKey, number>; onTab: (k: TabKey) => void; loading: boolean }) {
  return (
    <div className="ipd-stabs" role="tablist" aria-label="IPO status">
      {TABS.map((t) => (
        <button key={t.key} type="button" role="tab" id={`ipd-tab-${t.key}`} aria-selected={tab === t.key} aria-controls="ipd-panel" className={`ipd-stab ${tab === t.key ? "is-on" : ""}`} onClick={() => onTab(t.key)}>
          {t.label}<span className="ipd-stab__c ipd-num">{loading ? "…" : counts[t.key]}</span>
        </button>
      ))}
    </div>
  );
}

export function QuickFilters({ active, counts, onToggle, onClear }: { active: QuickKey[]; counts: Record<QuickKey, number>; onToggle: (k: QuickKey) => void; onClear: () => void }) {
  return (
    <div className="ipd-quick">
      <span className="ipd-lbl">Quick filters</span>
      {QUICK_KEYS.map((k) => (
        <Tip key={k} text={QUICK[k].tip}>
          <button type="button" className={`ipd-qc ${active.includes(k) ? "is-on" : ""}`} aria-pressed={active.includes(k)} onClick={() => onToggle(k)}>
            {QUICK[k].label}<span className="ipd-qc__c ipd-num">{counts[k]}</span>
          </button>
        </Tip>
      ))}
      {active.length > 0 && <button type="button" className="ipd-lnk" onClick={onClear}>Clear</button>}
      <span className="ipd-tiph">Tip: tick “Compare” on up to 3 cards</span>
    </div>
  );
}
