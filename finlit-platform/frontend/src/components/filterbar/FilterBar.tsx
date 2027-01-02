// Task #656 (FinLit MF, ETF and SIP Pulse change list, 12 Dec 2026), "Filter layout: move filters to the top": one shared filter bar for /funds,
// /fund-score-screener and /etfs ("Build it once as a shared component and reuse it on all three pages, and later on the stock screener"), built the
// way the Advanced stock screener's header is built. Top to bottom:
//   quick screens (one row of chips, "What are these?"), the filter row (a wide search, the page's drop-downs and segmented controls, "+ More filters",
//   Reset, Hide filters; it wraps below about 1,280 px), the More filters panel (a grid under the bar, not a side drawer), and the applied filters line
//   (each filter a removable pill, and the live match count).
// Behaviour: Hide filters collapses the bar to one line, "Filters (n) ▾" with the pills, remembered per page in this browser; the collapsed line sticks under
// the site header while the page scrolls. Under 768 px the bar is a "Filters (n)" button that opens a bottom sheet; the quick screens stay a row that
// scrolls sideways. The page keeps its filters in its address (each page's own query), so a screen can be shared or bookmarked.
// Describes and filters; never advice.
import { createContext, useCallback, useContext, useEffect, useId, useRef, useState, type ReactNode } from "react";
import { createPortal } from "react-dom";
import { ListBar, SheetTabs, type SheetTab } from "../listpage/ListPage";
import "../../styles/filterbar656.css";

export type FbPill = { key: string; label: string; onRemove: () => void };

/** Inside the phone's bottom sheet every drop-down is drawn open, in place (a sheet never opens a second sheet). */
const InSheet = createContext(false);

const PHONE = "(max-width: 767px)";
function usePhone(): boolean {
  const get = () => typeof window !== "undefined" && typeof window.matchMedia === "function" && window.matchMedia(PHONE).matches;
  const [p, setP] = useState(get);
  useEffect(() => {
    if (typeof window.matchMedia !== "function") return;
    const m = window.matchMedia(PHONE), on = () => setP(m.matches);
    m.addEventListener?.("change", on);
    return () => m.removeEventListener?.("change", on);
  }, []);
  return p;
}

const KEY = (id: string) => `finlit-fbar-${id}`;
function readHidden(id: string): boolean { try { return localStorage.getItem(KEY(id)) === "hidden"; } catch { return false; } }
function writeHidden(id: string, h: boolean) { try { localStorage.setItem(KEY(id), h ? "hidden" : "open"); } catch { /* a private window: not remembered */ } }

export function FilterBar({ id, label = "Filters", quick, search, row, more, moreOn = 0, pills, count, onReset, canReset, noun = "filters", list, nOn }: {
  /** the page, for the remembered Hide choice (finlit-fbar-<id>) */ id: string; label?: string;
  /** the quick screen chips row */ quick?: ReactNode;
  /** the wide search box */ search?: ReactNode;
  /** the filter row's drop-downs and segmented controls */ row?: ReactNode;
  /** the More filters panel's contents (a grid) */ more?: ReactNode; /** how many of the More filters are set */ moreOn?: number;
  pills: FbPill[]; /** the live match count, e.g. "142 schemes match" */ count?: ReactNode;
  onReset: () => void; canReset: boolean; noun?: string;
  /** task #660 (F1): on a phone this list's Sort and Columns are tabs of the same sheet, opened from the one bar that stays on screen; `show` is the
   *  words of the sheet's button ("Show 373 ETFs") */ list?: { sort: ReactNode; columns?: ReactNode; show: string }; /** how many filters are on, where the page shows no pills for them */ nOn?: number;
}) {
  const phone = usePhone();
  const [hidden, setHiddenRaw] = useState(() => readHidden(id));
  const setHidden = (h: boolean) => { setHiddenRaw(h); writeHidden(id, h); };
  const [moreOpen, setMoreOpen] = useState(moreOn > 0);
  const [sheet, setSheet] = useState(false), [tab, setTab] = useState<SheetTab>("filters");
  const closeSheet = useCallback(() => setSheet(false), []);
  const uid = useId().replace(/:/g, ""), moreId = `fb-more-${uid}`, sheetId = `fb-sheet-${uid}`;
  const n = pills.length;
  const applied = (n > 0 || count) && (
    <div className="fb-applied">
      {n > 0 && <ul className="fb-pills" aria-label={`${label} in use`}>
        {pills.map((p) => <li key={p.key}><button type="button" className="fb-pill" onClick={p.onRemove} aria-label={`Remove ${p.label}`}>{p.label}<span aria-hidden="true">✕</span></button></li>)}
      </ul>}
      {count && <p className="fb-count" role="status" aria-live="polite">{count}</p>}
    </div>);
  const reset = <button type="button" className="btn sm fb-reset" disabled={!canReset} title={canReset ? `Clear every ${noun.replace(/s$/, "")} and the search` : `No ${noun.replace(/s$/, "")} is set`} onClick={onReset}>Reset</button>;

  if (phone && list) {
    const tabs: SheetTab[] = list.columns ? ["filters", "sort", "columns"] : ["filters", "sort"];
    return (
      <>
        <ListBar tabs={tabs} on={nOn ?? n} open={sheet ? tab : null} controls={sheetId} onOpen={(t) => { setTab(t); setSheet(true); }} />
        {n > 0 && <section className="fbar fb-only" aria-label={label}><ul className="fb-pills" aria-label={`${label} in use`}>
          {pills.map((p) => <li key={p.key}><button type="button" className="fb-pill" onClick={p.onRemove} aria-label={`Remove ${p.label}`}>{p.label}<span aria-hidden="true">✕</span></button></li>)}
        </ul></section>}
        {sheet && <Sheet id={sheetId} label="Filters, sort and columns" onClose={closeSheet} reset={tab === "filters" ? reset : null} done={list.show}
          head={<SheetTabs tabs={tabs} tab={tab} onTab={setTab} onClose={closeSheet} />}>
          {tab === "sort" ? list.sort : tab === "columns" ? list.columns : <>
            {search && <div className="fb-search">{search}</div>}
            {quick && <div className="fb-quick">{quick}</div>}
            {row && <div className="fb-srow">{row}</div>}
            {more && <div className="fb-smore"><h3 className="fb-sh">More filters</h3>{more}</div>}
          </>}
        </Sheet>}
      </>);
  }

  if (phone) return (
    <section className="fbar fb-phone" aria-label={label} id={`fbar-${id}`}>
      {quick && <div className="fb-quick">{quick}</div>}
      <div className="fb-line">
        <button type="button" className="btn fb-open" aria-haspopup="dialog" aria-expanded={sheet} aria-controls={sheetId} onClick={() => setSheet(true)}>
          <FunnelIcon />{label}{n ? ` (${n})` : ""}</button>
        {count && <p className="fb-count" role="status" aria-live="polite">{count}</p>}
      </div>
      {n > 0 && <ul className="fb-pills" aria-label={`${label} in use`}>
        {pills.map((p) => <li key={p.key}><button type="button" className="fb-pill" onClick={p.onRemove} aria-label={`Remove ${p.label}`}>{p.label}<span aria-hidden="true">✕</span></button></li>)}
      </ul>}
      {sheet && <Sheet id={sheetId} label={label} onClose={() => setSheet(false)} reset={reset} count={count}>
        {search && <div className="fb-search">{search}</div>}
        {row && <div className="fb-srow">{row}</div>}
        {more && <div className="fb-smore"><h3 className="fb-sh">More filters</h3>{more}</div>}
      </Sheet>}
    </section>);

  if (hidden) return (
    <section className="fbar fb-min" aria-label={label} id={`fbar-${id}`}>
      <button type="button" className="btn sm fb-show" aria-expanded="false" onClick={() => setHidden(false)}><FunnelIcon />{label} ({n}) <span aria-hidden="true">▾</span></button>
      {applied}
    </section>);

  return (
    <section className="fbar" aria-label={label} id={`fbar-${id}`}>
      {quick && <div className="fb-quick">{quick}</div>}
      <div className="fb-row" role="group" aria-label={label}>
        {search && <div className="fb-search">{search}</div>}
        {row}
        <div className="fb-acts">
          {more && <button type="button" className={"btn sm fb-morebtn" + (moreOn ? " on" : "")} aria-expanded={moreOpen} aria-controls={moreId} onClick={() => setMoreOpen((o) => !o)}>
            <span aria-hidden="true">{moreOpen ? "−" : "+"}</span> More filters{moreOn ? <b className="fb-n" aria-label={`${moreOn} on`}>{moreOn}</b> : null}</button>}
          {reset}
          <button type="button" className="btn sm fb-hide" aria-expanded="true" onClick={() => { setMoreOpen(false); setHidden(true); }}>Hide filters</button>
        </div>
      </div>
      {more && moreOpen && <div className="fb-more" id={moreId} role="group" aria-label="More filters">{more}</div>}
      {applied}
    </section>);
}

function FunnelIcon() {
  return <svg className="fb-ic" width="16" height="16" viewBox="0 0 16 16" aria-hidden="true"><path d="M2 3h12l-4.5 5.5V13l-3 1.5V8.5z" fill="none" stroke="currentColor" strokeWidth="1.5" strokeLinejoin="round" /></svg>;
}

/** The phone's bottom sheet: every filter in one scrolling sheet, Reset and Done at its foot. Escape or the scrim closes it. */
export function Sheet({ id, label, onClose, reset, count, children, head, done = "Done" }: { id: string; label: string; onClose: () => void; reset: ReactNode; count?: ReactNode; children: ReactNode;
  /** in place of the title line: the tabs of a list's sheet */ head?: ReactNode; done?: string }) {
  const box = useRef<HTMLDivElement>(null);
  useEffect(() => {
    const prev = document.activeElement as HTMLElement | null;
    box.current?.querySelector<HTMLElement>("button, input, select")?.focus({ preventScroll: true });
    const key = (e: KeyboardEvent) => { if (e.key === "Escape") onClose(); };
    document.addEventListener("keydown", key);
    const ov = document.body.style.overflow; document.body.style.overflow = "hidden";
    return () => { document.removeEventListener("keydown", key); document.body.style.overflow = ov; prev?.focus?.({ preventScroll: true }); };
  }, [onClose]);
  return createPortal(
    <InSheet.Provider value={true}>
      <div className="fb-scrim" aria-hidden="true" onClick={onClose} />
      <div ref={box} className="fb-sheet" id={id} role="dialog" aria-modal="true" aria-label={label}>
        {head ?? <div className="fb-shead"><b>{label}</b><button type="button" className="fb-x" aria-label={`Close ${label.toLowerCase()}`} onClick={onClose}>×</button></div>}
        <div className="fb-sbody">{children}</div>
        <div className="fb-sfoot">{reset}{count && <span className="fb-count">{count}</span>}<button type="button" className="btn primary sm fb-done" onClick={onClose}>{done}</button></div>
      </div>
    </InSheet.Provider>, document.body);
}

/** One drop-down of the filter row: a button naming the filter and its choice, opening a panel under it. In the phone's sheet it is drawn open, in place. */
export function FbDrop({ label, value, on = 0, wide, right, children }: { label: string; value?: string; on?: number; wide?: boolean; right?: boolean; children: ReactNode }) {
  const sheet = useContext(InSheet);
  const [open, setOpen] = useState(false);
  const btn = useRef<HTMLButtonElement>(null), pop = useRef<HTMLDivElement>(null), pid = useId();
  useEffect(() => {
    if (!open) return;
    const out = (e: MouseEvent) => { if (!pop.current?.contains(e.target as Node) && !btn.current?.contains(e.target as Node)) setOpen(false); };
    const key = (e: KeyboardEvent) => { if (e.key === "Escape") { setOpen(false); btn.current?.focus(); } };
    document.addEventListener("mousedown", out); document.addEventListener("keydown", key);
    return () => { document.removeEventListener("mousedown", out); document.removeEventListener("keydown", key); };
  }, [open]);
  if (sheet) return <fieldset className="fb-sset"><legend>{label}{value ? <span className="fb-v">: {value}</span> : null}</legend>{children}</fieldset>;
  return (
    <div className="fb-drop">
      <button ref={btn} type="button" className={"fb-dbtn" + (on ? " on" : "")} aria-expanded={open} aria-controls={pid} onClick={() => setOpen((o) => !o)}>
        <span className="fb-dl">{label}</span>{value ? <span className="fb-v">{value}</span> : null}{on > 1 ? <b className="fb-n" aria-label={`${on} on`}>{on}</b> : null}<span className="fb-car" aria-hidden="true">▾</span>
      </button>
      {open && <div ref={pop} id={pid} className={"fb-pop" + (wide ? " wide" : "") + (right ? " r" : "")} role="group" aria-label={label}>
        {children}
        <div className="fb-pf"><button type="button" className="btn sm" onClick={() => { setOpen(false); btn.current?.focus(); }}>Done</button></div>
      </div>}
    </div>);
}

/** A list of choices with counts inside a drop-down: tick boxes (several) or radio buttons (one). */
export function FbChoices<T extends string>({ name, items, picked, multi, onPick }: {
  name: string; items: { value: T; label: string; count?: number | null }[]; picked: T[]; multi?: boolean; onPick: (v: T) => void;
}) {
  return (
    <div className="fb-list" role="group" aria-label={name}>
      {items.map((o) => (
        <label key={o.value} className={"fb-o" + (o.count === 0 && !picked.includes(o.value) ? " fb-zero" : "")}>
          <input type={multi ? "checkbox" : "radio"} name={multi ? undefined : name} checked={picked.includes(o.value)} onChange={() => onPick(o.value)} />
          <span>{o.label}</span>{o.count != null && <small>{o.count.toLocaleString("en-IN")}</small>}
        </label>))}
    </div>);
}

/** A segmented control in the filter row (Plan: Direct · Regular · All). */
export function FbSeg({ label, value, options, onChange }: { label: string; value: string; options: [string, string][]; onChange: (v: string) => void }) {
  const id = useId();
  return (
    <div className="fb-seg">
      <span className="fb-sl" id={id}>{label}</span>
      <div className="seg" role="group" aria-labelledby={id}>
        {options.map(([v, t]) => <button key={v} type="button" aria-pressed={value === v} onClick={() => onChange(v)}>{t}</button>)}
      </div>
    </div>);
}

/** A from–to pair of number boxes, applied when a box loses focus or Enter is pressed; a "from" above the "to" is not applied and says so. */
export function FbRange({ label, unit, lo, hi, min, max, clean, onPair }: {
  label: string; unit?: string; lo: string; hi: string; min?: number; max?: number; clean: (s: string) => string; onPair: (lo: string, hi: string) => void;
}) {
  const [a, setA] = useState(lo), [b, setB] = useState(hi), [bad, setBad] = useState(false), eid = useId();
  useEffect(() => setA(lo), [lo]);
  useEffect(() => setB(hi), [hi]);
  const go = () => {
    const x = clean(a), y = clean(b);
    if (x !== "" && y !== "" && Number(x) > Number(y)) { setBad(true); return; }
    setBad(false);
    if (x !== lo || y !== hi) onPair(x, y);
  };
  return (
    <fieldset className={"fb-range" + (bad ? " is-bad" : "")}><legend>{label}{unit ? <small> ({unit})</small> : null}</legend>
      <label><span className="sr-only">{label}, at least</span><input inputMode="decimal" value={a} min={min} max={max} placeholder="from" aria-invalid={bad || undefined} aria-describedby={bad ? eid : undefined}
        onChange={(e) => setA(e.target.value)} onBlur={go} onKeyDown={(e) => e.key === "Enter" && go()} /></label>
      <span aria-hidden="true">to</span>
      <label><span className="sr-only">{label}, at most</span><input inputMode="decimal" value={b} min={min} max={max} placeholder="to" aria-invalid={bad || undefined} aria-describedby={bad ? eid : undefined}
        onChange={(e) => setB(e.target.value)} onBlur={go} onKeyDown={(e) => e.key === "Enter" && go()} /></label>
      {bad && <p className="fb-err" id={eid} role="alert">“From” is above “to”; the list is unchanged until it is put right.</p>}
    </fieldset>);
}
