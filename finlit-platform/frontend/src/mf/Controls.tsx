// The list's controls: search, filters, the column picker and the page buttons.
import { useEffect, useMemo, useRef, useState } from "react";
import { Icon } from "../lib/icons";
import { COLUMNS, DEFAULT_COLS, SIZES, tabDefaults, activeFilterCount, cleanNum, pageWindow, type ColId, type FundFilters, type ListQuery } from "../lib/mf";
import { Pick, type PickItem } from "./Pick";
import { buttonClass } from "../components/ui";
import "../styles/mfaudit624b.css";   // task #624 (the Mutual funds QA audit, part 2)
import "../styles/mfaudit624c.css";   // task #624 part 3: the Columns menu (MF-14)

const RANGES: { k: "1y" | "5y"; label: string }[] = [{ k: "1y", label: "1 year return (total)" }, { k: "5y", label: "5 year return, per year (CAGR)" }];

function Seg({ label, value, options, onChange }: { label: string; value: string; options: [string, string][]; onChange: (v: string) => void }) {
  return (
    <div className="mf-seg-w"><span className="label" id={`seg-${label}`}>{label}</span>
      <div className="seg" role="group" aria-labelledby={`seg-${label}`}>{options.map(([v, t]) => <button key={v} type="button" aria-pressed={value === v} onClick={() => onChange(v)}>{t}</button>)}</div></div>
  );
}

function RangeBox({ label, lo, hi, onPair }: { label: string; lo: string; hi: string; onPair: (lo: string, hi: string) => void }) {
  // typed text is kept locally and applied when the box loses focus or Enter is pressed, so every keystroke does not reload the list
  const [a, setA] = useState(lo), [b, setB] = useState(hi), [bad, setBad] = useState(false);
  useEffect(() => setA(lo), [lo]);
  useEffect(() => setB(hi), [hi]);
  // task #624 (MF-15): a "from" above the "to" (50 to 10) is not applied (it could only give an empty list); the boxes say so until it is put right
  const go = () => {
    const x = cleanNum(a), y = cleanNum(b);
    if (x !== "" && y !== "" && Number(x) > Number(y)) { setBad(true); return; }
    setBad(false);
    if (x !== lo || y !== hi) onPair(x, y);
  };
  const id = "mf-rg-" + label.replace(/\W+/g, "");
  return (
    <fieldset className={"mf-range" + (bad ? " is-bad" : "")}><legend>{label}</legend>
      <label><span className="sr-only">{label}, at least</span><input inputMode="decimal" value={a} placeholder="from" aria-invalid={bad || undefined} aria-describedby={bad ? id : undefined} onChange={(e) => setA(e.target.value)} onBlur={go} onKeyDown={(e) => e.key === "Enter" && go()} /></label>
      <span aria-hidden="true">to</span>
      <label><span className="sr-only">{label}, at most</span><input inputMode="decimal" value={b} placeholder="to" aria-invalid={bad || undefined} aria-describedby={bad ? id : undefined} onChange={(e) => setB(e.target.value)} onBlur={go} onKeyDown={(e) => e.key === "Enter" && go()} /></label>
      <span aria-hidden="true">%</span>
      {bad && <p className="mf-range-err" id={id} role="alert">“From” is above “to”. Set a lower “from” or a higher “to”; the list is unchanged until then.</p>}
    </fieldset>
  );
}

/** The filters (task #130 C-6), in two rows since task #341 (the Mutual Funds refinement prompt, section 11): row 1 the main filters, search,
 *  Fund house, Plan (Direct · Regular · All) and Option (Growth · IDCW · Not stated · All), each with its label above it; row 2 the extra ones,
 *  "Return range" (opening in place) and Status (still publishing · stopped · All; task #369, was a tick box), with Clear. Nothing is chosen on arrival
 *  (task #369): every plan, option and status shows.
 *  The categories are chosen above it (mf/Dashboard). */
export function Controls({ q, text, onText, set, filters, loading, part }: { q: ListQuery; text: string; onText: (t: string) => void; set: (p: Partial<ListQuery>) => void; filters?: FundFilters; loading: boolean;
  /** task #347: in the filter panel the search sits at the top on its own ("search") and the other filters under the categories ("rest") */ part?: "search" | "rest" }) {
  const amcs: PickItem[] = useMemo(() => (filters?.amcs || []).map((a) => ({ value: a.name, label: a.name, count: q.status === "active" ? a.active : q.status === "stopped" ? a.total - a.active : a.total }))
    .filter((a) => a.count > 0), [filters, q.status]);
  const n = activeFilterCount(q);
  const ranged = RANGES.some((r) => q[`min${r.k}` as "min1y"] || q[`max${r.k}` as "max1y"]);
  const [more, setMore] = useState(ranged);
  const search = (
        <div className="mf-search-w"><span className="label" aria-hidden="true">Search</span>
        <label className="mf-search"><Icon name="search" /><span className="sr-only">Search schemes by name or fund house</span>
          <input type="search" value={text} onChange={(e) => onText(e.target.value)} placeholder="Scheme or fund house" autoComplete="off" spellCheck={false} />
          {loading && <span className="mf-busy" role="status">Loading…</span>}
        </label></div>);
  if (part === "search") return <div className="mf-ctl mf-ctl-search" role="search" aria-label="Search schemes">{search}</div>;
  return (
    <section className={"mf-ctl" + (part === "rest" ? " mf-ctl-rest" : " card")} aria-label={part === "rest" ? "More filters" : "Search and filters"}>
      <div className="mf-fbar">
        {part !== "rest" && search}
        <Pick label="Fund house" value={q.amc} items={amcs} any="All fund houses" onChange={(v) => set({ amc: v })} />
        <Seg label="Plan" value={q.plan} onChange={(v) => set({ plan: v })} options={[["Direct", "Direct"], ["Regular", "Regular"], ["", "All"]]} />
        <Seg label="Option" value={q.option} onChange={(v) => set({ option: v })} options={[["", "Growth"], ["IDCW", "IDCW"], ["Other", "Not stated"], ["All", "All"]]} />
      </div>
      <div className="mf-fbar mf-fbar2">
        <button type="button" className={"btn mf-rangebtn" + (ranged ? " on" : "")} aria-expanded={more} aria-controls="mf-ranges" onClick={() => setMore((m) => !m)}>Return range{ranged ? " · On" : ""} <span aria-hidden="true">{more ? "▴" : "▾"}</span></button>
        {/* task #369: every scheme is listed on arrival; still publishing or stopped is a filter the user chooses (it was a tick box that added the stopped ones) */}
        <Seg label="Status" value={q.status} onChange={(v) => set({ status: v as ListQuery["status"] })} options={[["active", "Still publishing"], ["stopped", "Stopped"], ["", "All"]]} />
        {/* task #624 (MF-15): the link keeps its place while no filter is set (hidden), so it does not push the boxes down the moment one is typed */}
        <button type="button" className="mf-linkbtn" data-idle={n === 0 || undefined} aria-hidden={n === 0 || undefined} tabIndex={n === 0 ? -1 : undefined} onClick={() => set({ amc: "", ...tabDefaults(q.tab), status: "", min1y: "", max1y: "", min5y: "", max5y: "" })}>Clear {Math.max(n, 1)} filter{n > 1 ? "s" : ""}</button>
      </div>
      {more && (
        <div className="mf-ranges" id="mf-ranges">
          {RANGES.map((r) => <RangeBox key={r.k} label={r.label} lo={q[`min${r.k}` as "min1y"]} hi={q[`max${r.k}` as "max1y"]} onPair={(lo, hi) => set({ [`min${r.k}`]: lo, [`max${r.k}`]: hi } as Partial<ListQuery>)} />)}
          <p className="faint">Schemes without a figure for a period (younger funds, IDCW options) are left out while a range is set for it.</p>
        </div>)}
    </section>
  );
}

/** The Columns menu. Task #624 (MF-14): a header with "Reset to default", one compact line per column with its description behind an (i), a thin
 *  scrollbar, and a "Done" footer that closes the menu and puts focus back on the Columns button. */
export function ColumnPicker({ cols, onChange }: { cols: ColId[]; onChange: (c: ColId[]) => void }) {
  const [open, setOpen] = useState(false);
  const [why, setWhy] = useState<ColId | null>(null);
  const ref = useRef<HTMLDivElement>(null);
  const btn = useRef<HTMLButtonElement>(null);
  const close = (focus: boolean) => { setOpen(false); setWhy(null); if (focus) btn.current?.focus(); };
  useEffect(() => {
    if (!open) return;
    const out = (e: MouseEvent) => { if (!ref.current?.contains(e.target as Node)) { setOpen(false); setWhy(null); } };
    const esc = (e: KeyboardEvent) => { if (e.key === "Escape") { setOpen(false); setWhy(null); btn.current?.focus(); } };
    document.addEventListener("mousedown", out); document.addEventListener("keydown", esc);
    return () => { document.removeEventListener("mousedown", out); document.removeEventListener("keydown", esc); };
  }, [open]);
  const isDefault = cols.length === DEFAULT_COLS.length && DEFAULT_COLS.every((c) => cols.includes(c));
  return (
    <div className="mf-cols" ref={ref}>
      <button ref={btn} type="button" className="btn" aria-haspopup="true" aria-expanded={open} onClick={() => (open ? close(false) : setOpen(true))}><Icon name="table" />Columns</button>
      {open && (
        <div className="mf-cols-pop" role="group" aria-labelledby="mf-cols-h">
          <div className="mf-cols-hd"><b id="mf-cols-h">Choose columns</b>
            <button type="button" className="mf-linkbtn" disabled={isDefault} onClick={() => onChange(DEFAULT_COLS)}>Reset to default</button></div>
          <div className="mf-cols-list">
            {COLUMNS.map((c) => (
              <div className="mf-cols-row" key={c.id}>
                <label><input type="checkbox" checked={cols.includes(c.id)} onChange={() => onChange(cols.includes(c.id) ? cols.filter((x) => x !== c.id) : COLUMNS.map((d) => d.id).filter((id) => id === c.id || cols.includes(id)))} />
                  <span>{c.label}</span></label>
                {c.hint ? <button type="button" className="mf-cols-i" aria-expanded={why === c.id} aria-controls={"mf-cols-w-" + c.id} aria-label={`What ${c.label} shows`}
                  onClick={() => setWhy((w) => (w === c.id ? null : c.id))}><Icon name="info" /></button> : null}
                {c.hint && why === c.id ? <small id={"mf-cols-w-" + c.id} className="mf-cols-w">{c.hint}</small> : null}
              </div>))}
          </div>
          <div className="mf-cols-ft"><button type="button" className={buttonClass("secondary", "sm")} onClick={() => close(true)}>Done</button></div>
        </div>)}
    </div>
  );
}

export function Pager({ q, pages, total, onPage, onSize }: { q: ListQuery; pages: number; total: number; onPage: (p: number) => void; onSize: (n: number) => void }) {
  const from = total ? (q.page - 1) * q.size + 1 : 0, to = Math.min(total, q.page * q.size);
  return (
    <nav className="mf-pager" aria-label="Pages">
      <span className="muted">{from.toLocaleString("en-IN")}–{to.toLocaleString("en-IN")} of {total.toLocaleString("en-IN")}</span>
      <div className="mf-pages">
        <button className="btn" disabled={q.page <= 1} onClick={() => onPage(q.page - 1)} aria-label="Previous page"><Icon name="chevronLeft" inline /></button>
        {pageWindow(q.page, pages).map((p, i) => p === "…" ? <span key={"g" + i} aria-hidden="true">…</span> : <button key={p} className={"btn" + (p === q.page ? " on" : "")} aria-current={p === q.page ? "page" : undefined} onClick={() => onPage(p)}>{p}</button>)}
        <button className="btn" disabled={q.page >= pages} onClick={() => onPage(q.page + 1)} aria-label="Next page"><Icon name="chevronRight" inline /></button>
      </div>
      <label className="mf-size"><span className="label">Per page</span><select value={q.size} onChange={(e) => onSize(Number(e.target.value))}>{SIZES.map((s) => <option key={s}>{s}</option>)}</select></label>
    </nav>
  );
}
