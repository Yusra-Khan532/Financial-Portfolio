// Task #537 (dev pack 47 v4.4, Parts G3 and K1): one stock cell and one rule for a ticker, everywhere on Sector Pulse and Sector Rotation.
//  - G3  one stock cell, one size: a 20 px logo with 5 px corners, the ticker at 14 px / 600; a logo that fails to load (or that the site has none of)
//        shows the ticker's first letter on a neutral tile, never a broken image or an empty square.
//  - K1  every cell shows the ticker only; every ticker is a link to its company report (/stocks/{TICKER}, a new tab); pointing at it, or focusing it
//        with the keyboard, shows a small card: the short name (no "Limited"), the sector and sub-industry, the 6-month return, the quarter in its
//        sector, Leader / In line / Laggard, and "Opens the company report ↗". On a phone a tap opens the report (no card on touch).
// The card reads what the table already holds; what it lacks it fetches once and from the cache (the sector's stock list, NSE's classification),
// and when a figure is not there it says why. Market data only; describes, never advises.
import { createContext, useContext, useEffect, useId, useLayoutEffect, useMemo, useRef, useState, type ReactNode } from "react";
import { createPortal } from "react-dom";
import { Link } from "react-router";
import { useLogoMap } from "../../CoLogo";
import { logoSrc } from "../../search/parts";
import { altOf, isCdnLogo } from "../../../lib/logoCdn";
import { useSearchIndex } from "../../../lib/api";
import { capBucket } from "../../../lib/capBuckets";
import { useSectorPage } from "../../../lib/sectors";
import { useClassification } from "../../../lib/taxonomy";
import { wordsShow } from "../../../lib/groupWords";
import { shortName, titleOf } from "../../../lib/companyLabel";
import { ExtMark } from "../../../lib/icons";
import { capFirst } from "../../../lib/dots";

/** What a stock cell knows of its stock (a RankedStock, a standout flag, a share). */
export type TickStock = { symbol: string; name?: string | null; return_6m_pct?: number | null; quarter?: number | null; quarter_name?: string | null; peer_label?: string | null };
/** What the table around a cell knows: the sector's (or industry's) name and NSE's sub-industry of each stock (undefined while it loads). */
export type StockScope = { sector?: string; sub?: (sym: string) => string | null | undefined };
export const StockCtx = createContext<StockScope>({});

export const signedPct = (v: number | null | undefined) => (v == null ? "–" : `${v > 0 ? "+" : v < 0 ? "−" : ""}${Math.abs(v).toFixed(1)}%`);
export const quarterWord = (q: number | null | undefined) => (q === 1 ? "Top quarter" : q === 2 ? "2nd quarter" : q === 3 ? "3rd quarter" : q === 4 ? "Bottom quarter" : null);

// ------------------------------------------------------------------------------------------------ G3: the logo, or the ticker's first letter
/** The company's logo at 20 px; with none, or one that fails, the ticker's first letter on a neutral tile (span.gs-logo.spx-mono). */
export function StockLogo({ symbol }: { symbol: string }) {
  const m = useLogoMap();
  const src = m?.get(symbol.toUpperCase()) ?? null;
  const [step, setStep] = useState<{ src: string | null; n: 0 | 1 | 2 }>({ src, n: 0 });   // 0 the logo, 1 its backup, 2 none left
  const cur = step.src === src ? step : { src, n: 0 as const };
  const alt = src ? altOf(src) : null;
  const file = !src || cur.n === 2 ? null : cur.n === 1 ? alt : src;
  if (!file) return <span className="gs-logo spx-lg spx-mono" aria-hidden="true">{(symbol.match(/[A-Za-z0-9]/)?.[0] ?? "·").toUpperCase()}</span>;
  return (
    <span className="gs-logo gs-logo-img spx-lg" aria-hidden="true">
      <img key={file} src={logoSrc(file)} alt="" width={20} height={20} loading="lazy" decoding="async" referrerPolicy={isCdnLogo(file) ? "strict-origin" : "no-referrer"}
        onError={() => setStep({ src, n: cur.n === 0 && alt ? 1 : 2 })} />
    </span>
  );
}

// ------------------------------------------------------------------------------------------------ K1: the card on hover or focus

type Pos = { left: number; top: number } | null;
function TickerCard({ id, s, anchor, slug, sector: sectorIn }: { id: string; s: TickStock; anchor: HTMLElement; slug?: string; sector?: string }) {
  const scope = useContext(StockCtx);
  const card = useRef<HTMLDivElement>(null);
  const [pos, setPos] = useState<Pos>(null);
  // the 6-month figures: the cell's own, else the sector's stock list (one request per sector, shared with the rest of the page)
  const need = !!slug && s.return_6m_pct === undefined;
  const page = useSectorPage(need ? slug! : "", wordsShow());
  const hit = need ? page.data?.stocks?.find((x) => x.symbol === s.symbol) : undefined;
  const r6 = need ? hit?.return_6m_pct : s.return_6m_pct;
  const quarter = (need ? hit?.quarter_name : s.quarter_name) ?? quarterWord(need ? hit?.quarter ?? s.quarter : s.quarter);
  const peer = need ? hit?.peer_label : s.peer_label;
  // the sub-industry: the table's own map, else NSE's classification of this one company
  const fromScope = scope.sub ? scope.sub(s.symbol) : undefined;
  const cls = useClassification(fromScope === undefined ? s.symbol : null);
  const sub = fromScope !== undefined ? fromScope : cls.data === undefined ? (cls.isError ? null : undefined) : cls.data?.basic_industry ?? null;
  const sector = sectorIn ?? scope.sector ?? cls.data?.sector ?? null;
  const name = shortName(s.name ?? hit?.name);
  useLayoutEffect(() => {
    const place = () => {
      const el = card.current; if (!el) return;
      const r = anchor.getBoundingClientRect(), cw = el.offsetWidth, ch = el.offsetHeight, vw = document.documentElement.clientWidth || innerWidth, vh = innerHeight;
      let y = r.bottom + 8; if (y + ch > vh - 8) y = Math.max(8, r.top - ch - 8);
      const next = { left: Math.round(Math.min(vw - cw - 8, Math.max(8, r.left))), top: Math.round(y) };
      setPos((p) => (p && p.left === next.left && p.top === next.top ? p : next));
    };
    place();
    addEventListener("scroll", place, { passive: true, capture: true });     // follows its ticker while a focus scrolls it into view
    return () => removeEventListener("scroll", place, { capture: true });
  }, [anchor, r6, sub, sector, name]);
  const figs = r6 != null
    ? <span className="spx-hc-f"><em className={r6 >= 0 ? "up" : "dn"}>{signedPct(r6)}</em> in 6 months{quarter ? ` · ${capFirst(quarter)}` : ""}{peer ? ` · ${capFirst(peer)}` : ""}</span>
    : <span className="spx-hc-f spx-hc-why">{need && page.isLoading ? "Loading its 6-month figures…" : need && page.isError ? "Its 6-month figures could not be loaded just now."
      : need && page.data && page.data.stocks == null ? "Its 6-month figures come with the plans that list each sector's stocks." : "No 6-month figure yet: too recently listed or too thinly traded."}</span>;
  const host = (anchor.closest(".sx-new") as HTMLElement | null) ?? document.body;
  return createPortal(
    <div ref={card} id={id} className="spx-hc" role="tooltip" style={pos ? { left: pos.left, top: pos.top } : { left: -9999, top: 0 }}>
      <b>{titleOf(s)}</b>
      {name && name !== s.symbol ? <span className="spx-hc-n">{name}</span> : null}
      <span className="spx-hc-r">{sector ?? "Sector not on file"}{" · "}{sub === undefined ? "…" : sub ?? "No NSE sub-industry yet"}</span>
      {figs}
      <span className="spx-hc-go">Opens the company report<ExtMark /></span>
    </div>, host);
}

// ------------------------------------------------------------------------------------------------ K1, G3: the ticker
/** A ticker: the link to its company report in a new tab (data-sym), with the logo (G3) and the card on hover or focus (K1).
 *  `children` replaces the default inside (the ticker in bold), e.g. a ticker with its return; `slug` lets the card find the 6-month figures. */
export function Ticker({ s, logo = true, cls = "sp-sym", children, slug, sector }: { s: TickStock; logo?: boolean; cls?: string; children?: ReactNode; slug?: string; sector?: string }) {
  const [open, setOpen] = useState(false);
  const [a, setA] = useState<HTMLAnchorElement | null>(null);
  const touchedAt = useRef(0);                                         // a tap fires mouse events too: no card then, the tap opens the report
  const nearTouch = () => Date.now() - touchedAt.current < 900;
  const id = "spx-hc-" + useId().replace(/:/g, "");
  useEffect(() => {
    if (!open) return;
    const at = Date.now();
    const off = () => { if (Date.now() - at > 300) setOpen(false); };   // a focus that scrolls the ticker into view does not close its own card
    const esc = (e: KeyboardEvent) => { if (e.key === "Escape") setOpen(false); };
    addEventListener("scroll", off, { passive: true, capture: true }); addEventListener("keydown", esc);
    return () => { removeEventListener("scroll", off, { capture: true }); removeEventListener("keydown", esc); };
  }, [open]);
  const sym = s.symbol.toUpperCase();
  return (
    <>
      <Link ref={setA} to={`/stocks/${encodeURIComponent(sym)}`} target="_blank" rel="noopener" className={cls || undefined} data-sym={sym} aria-describedby={open ? id : undefined}
        onTouchStart={() => { touchedAt.current = Date.now(); setOpen(false); }}
        onMouseEnter={() => { if (!nearTouch()) setOpen(true); }} onMouseLeave={() => setOpen(false)}
        onFocus={() => { if (!nearTouch()) setOpen(true); }} onBlur={() => setOpen(false)} onClick={() => setOpen(false)}>
        {logo && <StockLogo symbol={sym} />}{children ?? <b>{titleOf(s)}</b>}
      </Link>
      {open && a && <TickerCard id={id} s={s} anchor={a} slug={slug} sector={sector} />}
    </>
  );
}

// ------------------------------------------------------------------------------------------------ the size word of a stock
/** FinLit's size word of a stock (Large, Mid, Small, Micro) from the search list's market values; null when it has none. */
export function useCapOf() {
  const idx = useSearchIndex(true);
  return useMemo(() => {
    const rows = (idx.data?.rows ?? []) as unknown[][], mc = (idx.data as { mc?: (number | null)[] } | undefined)?.mc, at = new Map(rows.map((x, i) => [x[0] as string, i]));
    return (sym: string) => { const i = at.get(sym); return i != null && mc ? capBucket(mc[i] ?? null)?.label.replace(" cap", "") ?? null : null; };
  }, [idx.data]);
}
