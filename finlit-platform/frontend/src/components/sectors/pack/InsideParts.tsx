// Task #448 (developer file 42): the parts of "Inside a sector" that are new. The technical chip (04 §3), the "rising on both" rule, and the
// sector / industry list drawn as a list box with the wallet (04 §5). Styles: styles/pulse448.css (.sx-tech, .sx-slb).
// Task #537 (dev pack 47 v4.4): Inside a sector on both pages gets the opened full-table row's parts: Strongest stocks | Sub-industries (J2), the sub-industry
// panel of the sector picked or its one line (H6, K3), the columns that sort (K8) and the stock cells with their card (K1, G3; Stock537.tsx).
import { useEffect, useId, useMemo, useRef, useState, type ReactNode } from "react";
import { fmtScore, ratingWord, scoreBand, type TrendTone } from "../../../lib/prismTechnical";
import type { PrismScore, TechScore } from "../../../lib/prismScores";
import type { RankedStock } from "../../../lib/sectors";
import { useClassifications } from "../../../lib/taxonomy";
import { Wallet } from "./Common";
import { OneSub, PEER_ORDER, SubPanel, XTabs, subReading, type SortCol, type XTab } from "./FullParts";
import { StockCtx, useCapOf } from "./Stock537";

const MARK: Record<Exclude<TrendTone, "na">, string> = { strongpos: "▲▲", pos: "▲", neutral: "◆", neg: "▼", strongneg: "▼▼" };
const BAND_WORD: Record<Exclude<TrendTone, "na">, string> = { strongpos: "strong uptrend", pos: "uptrend", neutral: "sideways", neg: "downtrend", strongneg: "strong downtrend" };

/** One chip: the band's mark, the site's word and the signed score ("▲ Uptrend +39"). No score keeps the site's "–". */
export function TechChip({ t, term }: { t: TechScore | null | undefined; term: "Short" | "Long" }) {
  if (!t || t.score == null || !Number.isFinite(t.score)) return <>–</>;
  const tone = scoreBand(t.score) as Exclude<TrendTone, "na">, word = ratingWord(t.word, t.score).word, s = fmtScore(t.score);
  const tip = `${term} term technical score ${s} on a scale from minus 100 to plus 100: ${BAND_WORD[tone]}. It describes past prices only.`;
  return <span className={"sx-tech sx-tech-" + tone} title={tip} role="img" aria-label={`${word} ${s}. ${tip}`}><span aria-hidden="true">{MARK[tone]} </span><span className="sx-tech-w">{word} </span>{s}</span>;
}

/** "Rising on both": short-term and long-term scores both +20 or more (the site's own rule). */
export const risingOnBoth = (st: TechScore | null | undefined, lt: TechScore | null | undefined) =>
  st?.score != null && lt?.score != null && st.score >= 20 && lt.score >= 20;

export type ListItem = { value: string; label: string; mine: boolean };

/** The sector list as a list box. The native select stays (hidden) and keeps the value; choosing sets it and fires `change`. */
export function SectorListBox({ label, items, value, onChange }: { label: string; items: ListItem[]; value: string; onChange: (v: string) => void }) {
  const id = useId().replace(/:/g, ""), lid = `sx-slb-l-${id}`, bid = `sx-slb-b-${id}`, listId = `sx-slb-u-${id}`;
  const [open, setOpen] = useState(false), [act, setAct] = useState(0);
  const sel = useRef<HTMLSelectElement>(null), btn = useRef<HTMLButtonElement>(null), box = useRef<HTMLDivElement>(null), ul = useRef<HTMLUListElement>(null);
  const typed = useRef({ s: "", t: 0 });
  const cur = items.find((x) => x.value === value) ?? items[0];
  const idx = Math.max(0, items.findIndex((x) => x.value === value));
  useEffect(() => {
    if (!open) return;
    const away = (e: MouseEvent) => { if (box.current && !box.current.contains(e.target as Node)) setOpen(false); };
    document.addEventListener("mousedown", away);
    return () => document.removeEventListener("mousedown", away);
  }, [open]);
  useEffect(() => { if (open) { ul.current?.focus(); ul.current?.querySelector<HTMLElement>(`[data-i="${act}"]`)?.scrollIntoView?.({ block: "nearest" }); } }, [open, act]);
  const openAt = (i: number) => { setAct(i); setOpen(true); };
  const choose = (i: number) => {
    const v = items[i]?.value;
    setOpen(false); btn.current?.focus();
    if (v == null || v === value) return;
    const s = sel.current;
    if (s) { s.value = v; s.dispatchEvent(new Event("change", { bubbles: true })); }
    onChange(v);
  };
  const jump = (ch: string) => {
    const now = Date.now(), t = typed.current;
    t.s = now - t.t < 700 ? t.s + ch.toLowerCase() : ch.toLowerCase(); t.t = now;
    const i = items.findIndex((x) => x.label.toLowerCase().startsWith(t.s));
    if (i >= 0) setAct(i);
  };
  const keys = (e: React.KeyboardEvent) => {
    const last = items.length - 1, mv = (i: number) => { e.preventDefault(); setAct(Math.max(0, Math.min(last, i))); };
    switch (e.key) {
      case "ArrowDown": return mv(act + 1);
      case "ArrowUp": return mv(act - 1);
      case "Home": return mv(0);
      case "End": return mv(last);
      case "PageDown": return mv(act + 10);
      case "PageUp": return mv(act - 10);
      case "Enter": case " ": e.preventDefault(); return choose(act);
      case "Escape": e.preventDefault(); setOpen(false); btn.current?.focus(); return;
      case "Tab": setOpen(false); return;
      default: if (e.key.length === 1 && /\S/.test(e.key)) { e.preventDefault(); jump(e.key); }
    }
  };
  return (
    <div className="sx-slb" ref={box}>
      <span id={lid} className="sx-slb-k">{label}</span>
      <select ref={sel} className="sr-only" tabIndex={-1} aria-hidden="true" value={value} onChange={(e) => onChange(e.target.value)}>
        {items.map((x) => <option key={x.value} value={x.value}>{x.label}</option>)}</select>
      <button ref={btn} id={bid} type="button" className="sx-slb-b" aria-haspopup="listbox" aria-expanded={open} aria-controls={listId} aria-labelledby={`${lid} ${bid}`}
        onClick={() => (open ? setOpen(false) : openAt(idx))}
        onKeyDown={(e) => { if (["ArrowDown", "ArrowUp", "Enter", " "].includes(e.key)) { e.preventDefault(); openAt(idx); } }}>
        <span className="sx-slb-v">{cur?.label}</span>{cur?.mine && <> <Wallet /></>}
      </button>
      {open && <ul ref={ul} id={listId} role="listbox" tabIndex={-1} className="sx-slb-u" aria-labelledby={lid} aria-activedescendant={`${listId}-${act}`} onKeyDown={keys}>
        {items.map((x, i) => <li key={x.value} id={`${listId}-${i}`} data-i={i} role="option" aria-selected={x.value === value}
          className={(i === act ? "act" : "") + (x.value === value ? " on" : "")} onMouseEnter={() => setAct(i)} onMouseDown={(e) => e.preventDefault()} onClick={() => choose(i)}>
          <span className="sx-slb-ck" aria-hidden="true">{x.value === value ? "✓" : ""}</span>{x.label}{x.mine && <> <Wallet /></>}</li>)}
      </ul>}
    </div>
  );
}

// ------------------------------------------------------------------------------------------------ task #537: Inside a sector, as an opened sector reads
/** K8: the columns of Inside a sector that sort: stock, 6-month return, against its peers, FinLit Prism and both technical scores.
 *  The first press puts the best first (A to Z, the largest return, Leader, the highest score); rows with no value go last either way. */
export function insideCols(prismOf: (sym: string) => PrismScore | null): SortCol<RankedStock>[] {
  return [
    { key: "stock", label: "Stock", get: (s) => s.symbol, best: "asc" },
    { key: "r6", label: "6-month return", get: (s) => s.return_6m_pct, best: "desc" },
    { key: "peer", label: "Against its peers", get: (s) => PEER_ORDER(s.peer_label), best: "asc" },
    { key: "prism", label: "Prism Fundamental", get: (s) => { const p = prismOf(s.symbol); return p?.rated && p.final != null ? p.final : null; }, best: "desc" },
    { key: "st", label: "Short-term technical", get: (s) => prismOf(s.symbol)?.shortTerm?.score ?? null, best: "desc" },
    { key: "lt", label: "Long-term technical", get: (s) => prismOf(s.symbol)?.longTerm?.score ?? null, best: "desc" },
  ];
}

const ORDER_WORDS: Record<string, [string, string]> = { stock: ["A to Z", "Z to A"], r6: ["highest first", "lowest first"], peer: ["Leaders first", "Laggards first"], prism: ["highest first", "lowest first"], st: ["highest first", "lowest first"], lt: ["highest first", "lowest first"] };
/** K8 on a phone: the table reads as cards with no header row, so a select offers the same orders as the column titles. */
export function InsideSortSel({ cols, value, onPick }: { cols: SortCol<RankedStock>[]; value: string; onPick: (v: string) => void }) {
  return (
    <label className="sx-so-sel">Sort by<select value={value} onChange={(e) => onPick(e.target.value)}>
      <option value="">Strongest first (the list's own order)</option>
      {cols.flatMap((c) => { const first = c.best === "asc" ? 1 : -1; return [[first, 0], [-first, 1]].map(([d, i]) => <option key={c.key + d} value={`${c.key}:${d}`}>{c.label}: {ORDER_WORDS[c.key]?.[i] ?? (i ? "reversed" : "best first")}</option>); })}
    </select></label>
  );
}

/** J2, H6, K3: under the sector picker, "Strongest stocks | Sub-industries" (arrow keys switch them) over the sector's NSE sub-industries, or, when one
 *  sub-industry is the whole sector (Realty, Construction, Construction Materials), its one line and no tab. `stocks` are all the sector's counted stocks;
 *  `children` is the strongest-stocks table. Every stock cell inside knows the sector and each stock's sub-industry for its card (K1). */
export function InsideTabs({ id, name, unit, stocks, tab, onTab, children }: { id: string; name: string; unit: "sector" | "industry"; stocks: RankedStock[]; tab: XTab; onTab: (t: XTab) => void; children: ReactNode }) {
  const cq = useClassifications(stocks.map((s) => s.symbol));
  const data = cq.data;
  const basic = useMemo(() => (data ? (sym: string) => data[sym.toUpperCase()]?.basic_industry ?? null : undefined), [data]);
  const sr = useMemo(() => (basic && stocks.length ? subReading(stocks, basic) : null), [basic, stocks]);
  const size = useCapOf();
  const subTab = !!sr && !sr.one && sr.all > 0;
  const cur: XTab = subTab ? tab : "stocks";
  const scope = useMemo(() => ({ sector: name, sub: basic }), [name, basic]);
  return (
    <StockCtx.Provider value={scope}><div className="spx-inside">
      {sr?.one && <OneSub sr={sr} total={stocks.length} />}
      {cq.isError && <p className="sp-note spx-in-why">{`The ${unit}'s sub-industries could not be loaded just now, so only its strongest stocks show.`}</p>}
      {sr && sr.all === 0 && <p className="sp-note spx-in-why">{`No counted stock of this ${unit} has an NSE sub-industry yet, so there is no sub-industry reading.`}</p>}
      {subTab && sr && <XTabs id={id} tab={cur} onTab={onTab} stocks={null} subs={sr.all} label={`Inside this ${unit}`} first="Strongest stocks" />}
      <div id={`${id}-p-stocks`} role={subTab ? "tabpanel" : undefined} aria-labelledby={subTab ? `${id}-t-stocks` : undefined} hidden={cur !== "stocks"} className="spx-inpanel">{children}</div>
      {subTab && sr && <div id={`${id}-p-sub`} role="tabpanel" aria-labelledby={`${id}-t-sub`} hidden={cur !== "sub"} className="spx-sub spx-tabbed spx-sub10 spx-insub">
        {cur === "sub" && <SubPanel id={id + "-sb"} name={name} sr={sr} size={size} pin />}</div>}
    </div></StockCtx.Provider>
  );
}
