// Task #722: the company switcher of the Forecast studio pack (TopBar.jsx), moved into the page's intro row because the site's own header stays (the
// pack's PROMPT.md, step 4). It is the page's company picker: the same search (name, NSE symbol, BSE code or ISIN), the same five quick picks and the
// same "Last searched" list as before (lib/outlookPick.ts), and the open company's snapshot. Esc or a click outside closes it.
import { useEffect, useId, useMemo, useRef, useState } from "react";
import { Link, useNavigate } from "react-router";
import { CoLogo } from "../components/CoLogo";
import { useIndexFilter } from "../components/SearchFilters";
import { MINUS, capSize, cr as crFmt, nf } from "../lib/format";
import { QUICK_PICKS, readRecent } from "../lib/outlookPick";
import { useUniverse } from "../lib/screener";
import { I, Icon } from "./ui";

const pct = (v: number | null | undefined) => (v == null ? MINUS : `${v > 0 ? "+" : v < 0 ? MINUS : ""}${nf(Math.abs(v), 2)}%`);
export const initials = (name: string) => name.replace(/\b(Ltd|Limited|The|of|and|&)\b\.?/gi, "").split(/\s+/).filter(Boolean).map((w) => w[0]).join("").slice(0, 2).toUpperCase() || name.slice(0, 2).toUpperCase();

export function Switcher({ current, name }: { current?: string; name?: string | null }) {
  const [open, setOpen] = useState(false);
  const [q, setQ] = useState("");
  const [hi, setHi] = useState(-1);
  const ref = useRef<HTMLDivElement>(null);
  const nav = useNavigate();
  const lid = useId().replace(/:/g, "");
  const sf = useIndexFilter(open || !current);
  const uni = useUniverse(true);
  const by = useMemo(() => new Map((uni.data?.rows ?? []).map((r) => [r.symbol.toUpperCase(), r])), [uni.data]);
  const hits = useMemo(() => (q.trim() ? sf.search(q, 8) : []), [sf.search, q]);   // eslint-disable-line react-hooks/exhaustive-deps
  useEffect(() => { setHi(-1); }, [q]);
  useEffect(() => {
    if (!open) return;
    const close = (e: Event) => { if ((e as KeyboardEvent).key === "Escape" || (e.type === "mousedown" && !ref.current?.contains(e.target as Node))) setOpen(false); };
    document.addEventListener("mousedown", close); document.addEventListener("keydown", close);
    return () => { document.removeEventListener("mousedown", close); document.removeEventListener("keydown", close); };
  }, [open]);
  const go = (s: string) => { setOpen(false); setQ(""); nav(`/outlook/${encodeURIComponent(s)}`); };
  const onKey = (e: React.KeyboardEvent<HTMLInputElement>) => {
    if (!hits.length) return;
    const n = hits.length;
    if (e.key === "ArrowDown" || e.key === "ArrowUp") { e.preventDefault(); setHi(e.key === "ArrowDown" ? (hi + 1) % n : hi <= 0 ? n - 1 : hi - 1); return; }
    if (e.key === "Enter") { e.preventDefault(); go(hits[hi >= 0 ? hi : 0][0]); }
  };
  const sym = current?.toUpperCase();
  const row = sym ? by.get(sym) : undefined;
  const shown = name || row?.name || sym || "Choose a company";
  const sector = row?.cls_sector || row?.nse_sector || row?.sector || null;
  const recent = readRecent().filter((s) => s !== sym);
  return (
    <div ref={ref} className="fcs-cosw-wrap">
      <button type="button" className={`fcs-cosw${open ? " open" : ""}`} aria-expanded={open} aria-haspopup="dialog" onClick={() => setOpen(!open)}>
        <span className="fcs-tile fcs-tile32" aria-hidden="true">{initials(shown)}</span>
        <span className="fcs-cosw-t"><span className="fcs-cosw-n">{shown}</span><span className="fcs-sub">{sym ? `${sector ? `${sector} · ` : ""}NSE: ${sym}` : "Search any listed company"}</span></span>
        <Icon d={I.chev} size={14} className="fcs-chev" />
      </button>
      {open && (
        <div className="fcs-pop" role="dialog" aria-label="Choose a company">
          <label className="fcs-pop-q"><Icon d={I.search} size={14} /><span className="fcs-sr">Search a company by name or NSE symbol</span>
            <input className="fcs-inp" type="search" placeholder="Company name or NSE symbol" autoFocus value={q} onChange={(e) => setQ(e.target.value)} onKeyDown={onKey}
              autoComplete="off" spellCheck={false} maxLength={60} aria-controls={hits.length ? lid : undefined} aria-activedescendant={hi >= 0 ? `${lid}-${hi}` : undefined} /></label>
          {hits.length > 0 && <ul className="fcs-hits" id={lid} aria-label="Matching companies">{hits.map((h, i) => (
            <li key={h[0]}><Link id={`${lid}-${i}`} to={`/outlook/${encodeURIComponent(h[0])}`} className={`fcs-pk${i === hi ? " is-hi" : ""}`} onClick={() => { setOpen(false); setQ(""); }} onMouseEnter={() => setHi(i)}
              aria-current={sym === h[0].toUpperCase() ? "page" : undefined}><CoLogo symbol={h[0]} name={h[1]} size={20} /><span className="fcs-pk-n">{h[1]}</span><span className="fcs-hint">{h[4] || h[0]}</span></Link></li>))}</ul>}
          {q.trim() && sf.idx.data && hits.length === 0 && <p className="fcs-hint fcs-pop-l">No listed company matches “{q.trim()}”.</p>}
          {row && <p className="fcs-hint fcs-pop-snap" aria-label={`${shown} at a glance`}>{row.price == null ? MINUS : `₹${nf(row.price, 2)}`} · today {pct(row.change_pct)} · market cap {row.market_cap == null ? MINUS : `₹${crFmt(row.market_cap)} Cr`}{capSize(row.market_cap) ? ` (${capSize(row.market_cap)!.toLowerCase()})` : ""} · P/E {row.pe == null ? MINUS : `${nf(row.pe, 1)}×`} · 1 year {pct(row.return_1y)}</p>}
          <div className="fcs-lbl fcs-pop-l">Quick picks</div>
          {QUICK_PICKS.map((p) => (
            <Link key={p.symbol} to={`/outlook/${p.symbol}`} className="fcs-pk" aria-current={sym === p.symbol ? "page" : undefined} onClick={() => setOpen(false)}>
              <span className="fcs-tile fcs-tile24">{initials(p.name)}</span>{p.name}</Link>
          ))}
          {recent.length > 0 && <>
            <div className="fcs-lbl fcs-pop-l">Last searched</div>
            {recent.map((s) => <Link key={s} to={`/outlook/${encodeURIComponent(s)}`} className="fcs-pk" onClick={() => setOpen(false)}><span className="fcs-tile fcs-tile24">{initials(by.get(s)?.name ?? s)}</span>{by.get(s)?.name ?? s}</Link>)}
          </>}
        </div>
      )}
    </div>
  );
}
