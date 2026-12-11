// The top of Sector Pulse and Sector Rotation as the "FinLit final pages" pack draws it (13 Nov 2026): the eyebrow, the title, the line under it, the date line, a right-hand card
// (Market backdrop / The yardstick), the two page tabs, Simple / Full table, and Find (every sector and stock; on Industries, the page's industries too). Styles:
// styles/sectors-pack.css, and sectors-premium.css (task #537).
import { useEffect, useMemo, useState, type KeyboardEvent, type ReactNode } from "react";
import { Link, useNavigate } from "react-router";
import { useQuery } from "@tanstack/react-query";
import { PageTabs } from "../../PageTabs";
import { ApiError, apiGet, useSearchIndex } from "../../../lib/api";
import { nameKey, type TaxonomyIndex } from "../../../lib/taxonomy";
import { short } from "../../../lib/pulsePack";
import { Tip } from "./Common";
import type { Board, Show } from "../../../lib/sectors";
import { gl, tw } from "../../../lib/groupWords";
import { afterDot } from "../../../lib/dots";

export type View = "simple" | "full";

export function PackHead({ title, desc, meta, side, view, onView, industries, findHint, show, onShow, more }: {
  page: "pulse" | "rotation"; title: string; desc: string; meta: ReactNode; side: ReactNode; view: View; onView: (v: View) => void;
  industries: PageRow[]; findHint?: string; show?: Show; onShow?: (s: Show) => void;
  /** task #448 (01 §3): the ⋯ button after Find, with the page's reference blocks */ more?: ReactNode;
}) {
  const keep = show ? `?show=${show}` : "";             // the two pages share the view, and the link keeps it
  return (
    <header className="sp-head card">
      <div className="sp-head-top">
        <div>
          <p className="sp-eyebrow">Markets · Sectors</p>
          <h1 className="ui-title">{title}</h1>
          <p className="sp-desc">{desc}</p>
          <div className="sp-meta">{meta}</div>
        </div>
        {side}
      </div>
      <div className="sp-head-bar">
        <PageTabs set="sectors" keep={keep} className="sp-tabs" />{/* task #310 part D: sibling pages are the shared page tabs (ui-tabs) */}
        {show && onShow && <div className="sp-view sp-show-sw" role="group" aria-label="Show sectors or industries"><span>Show<Tip label="About “Show”" text="Sectors: NSE's 22 sectors, each read as one group. Industries: NSE's industries, with the small ones of a sector read together as one sector group. Both are measured against the same average industry." /></span>
          {(["sectors", "industries"] as const).map((v) => <button key={v} type="button" className={"sp-vbtn" + (show === v ? " on" : "")} aria-pressed={show === v} onClick={() => onShow(v)}>{v === "sectors" ? "Sectors" : "Industries"}</button>)}
        </div>}
        <div className="sp-view" role="group" aria-label="View"><span>View</span>
          {(["simple", "full"] as const).map((v) => <button key={v} type="button" className={"sp-vbtn" + (view === v ? " on" : "")} aria-pressed={view === v} onClick={() => onView(v)}>{v === "simple" ? "Simple" : "Full table"}</button>)}
        </div>
        <Find industries={industries} hint={findHint} show={show} full={view === "full"} />
        {more}
      </div>
    </header>
  );
}

/** Task #537 (dev-47 4.4, L2): one group in Find's list, a sector or an industry, and one stock, as `findHits` reads them. */
export type FindGroup = { k: "sec" | "ind"; name: string; slug: string; sub: string };
export type FindStock = { symbol: string; name: string; sector: string | null };
export type FindHit = { key: string; k: "sec" | "ind" | "stk"; label: string; sub: string; slug?: string; to?: string };
/** Up to this many items in the list, of which up to FIND_GROUPS sectors or industries (pack L2; markup L2: "up to 8 items"). */
export const FIND_MAX = 8, FIND_GROUPS = 4;

/** How well a name matches: 0 it starts with the text (or the text is its initials: "it" for Information Technology), 1 a word in it starts with the text, 2 the
 *  text is inside a word (only from 3 letters on, so "it" does not find every "Capital" and "Limited"), -1 no match. */
function nameMatch(name: string, t: string): number {
  const n = name.toLowerCase(), at = n.indexOf(t), words = n.split(/[^a-z0-9]+/).filter((w) => w && w !== "and");
  if (at === 0 || (t.length >= 2 && words.length >= 2 && words.map((w) => w[0]).join("") === t)) return 0;
  if (at < 0) return -1;
  return words.some((w) => w.startsWith(t)) ? 1 : t.length >= 3 ? 2 : -1;
}

/** Task #537 (L2): what Find lists for the text typed. Up to 4 sectors or industries (those whose name starts with the text first), then stocks: the tickers that
 *  start with the text (the exact ticker first, then shorter tickers, then A to Z), then the stocks whose name has the text (a word starting with it first, in the
 *  list's own order), FIND_MAX items in all. A sector opens its sector page; a stock its company report; an industry its row on the page. */
export function findHits(q: string, groups: FindGroup[], stocks: FindStock[]): FindHit[] {
  const t = q.trim().toLowerCase();
  if (!t) return [];
  const g = groups.map((x, i) => ({ x, i, m: Math.min(...[x.name, short(x.name)].map((n) => nameMatch(n, t)).map((m) => (m < 0 ? 9 : m))) }))
    .filter((o) => o.m < 9).sort((a, b) => a.m - b.m || a.i - b.i).slice(0, FIND_GROUPS)
    .map(({ x }): FindHit => ({ key: x.k + ":" + x.slug, k: x.k, label: short(x.name), sub: x.sub, slug: x.slug, to: x.k === "sec" ? `/sectors/${encodeURIComponent(x.slug)}?show=sectors` : undefined }));
  const room = FIND_MAX - g.length, seen = new Set<string>();
  const tick = stocks.filter((s) => s.symbol.toLowerCase().startsWith(t))
    .sort((a, b) => Number(b.symbol.toLowerCase() === t) - Number(a.symbol.toLowerCase() === t) || a.symbol.length - b.symbol.length || (a.symbol < b.symbol ? -1 : a.symbol > b.symbol ? 1 : 0));
  tick.forEach((s) => seen.add(s.symbol));
  const named = stocks.map((s, i) => ({ s, i, m: seen.has(s.symbol) ? -1 : nameMatch(s.name, t) })).filter((o) => o.m >= 0).sort((a, b) => Number(a.m === 2) - Number(b.m === 2) || a.i - b.i).map((o) => o.s);
  const st = [...tick, ...named].slice(0, Math.max(0, room)).map((s): FindHit => ({ key: "stk:" + s.symbol, k: "stk", label: s.symbol, sub: [s.name || "Stock", s.sector].filter(Boolean).map(afterDot).join(" · "), to: `/stocks/${encodeURIComponent(s.symbol)}` }));
  return [...g, ...st];
}

/** The row of an industry on the page, one on screen: its line in the Full table (the button that opens it), else a line of a table or a list that links to it.
 *  None when the view shows no line for it (a Simple step that is closed). */
function rowOf(slug: string): HTMLElement | null {
  const root = document.querySelector(".wrap.sx") ?? document;
  const sel = [`[aria-controls="sp-x-${slug}"]`, `[aria-controls="rp-x-${slug}"]`, `a[href="/sectors/${slug}"]`, `a[href^="/sectors/${slug}?"]`].join(", ");
  const rows = [...root.querySelectorAll<HTMLElement>(sel)].filter((el) => !el.closest(".sp-head") && el.getClientRects().length > 0).map((el) => el.closest<HTMLElement>("tr, li") ?? el);
  return rows.find((r) => r.tagName === "TR") ?? rows[0] ?? null;
}

type PageRow = { name: string; slug: string; kind?: string; few?: boolean; stocks_counted?: number; rank?: number | null; ranked?: number | null; rotation?: { rank: number | null; ranked: number | null } | null };
const countText = (n: number | null | undefined) => (n == null ? null : `${n.toLocaleString("en-IN")} counted ${n === 1 ? "stock" : "stocks"}`);
const rankOf = (r: PageRow) => (r.rank !== undefined ? { rank: r.rank, ranked: r.ranked ?? null } : { rank: r.rotation?.rank ?? null, ranked: r.rotation?.ranked ?? null });
function sectorSub(r: PageRow): string {
  const { rank, ranked } = rankOf(r);
  return ["Sector", countText(r.stocks_counted), rank != null ? `rank ${rank}${ranked ? ` of ${ranked}` : ""}` : r.few ? "too few stocks for a rank" : "no rank yet"].filter(Boolean).map(afterDot).join(" · ");
}

/** Find (task #537, dev-47 4.4 L2): every sector and every stock, not only what is on the page, and on the Industries view every industry on it too. The lists come
 *  the first time Find is used (the sectors board, NSE's industries with their sector, the site's list of every stock), each cached. A sector opens its sector page,
 *  a stock its company report in a new tab, an industry scrolls to its row and flashes it. ↑ ↓ move through the list, Enter opens the choice, Esc closes it. */
function Find({ industries, hint = tw("An industry or a stock, e.g. INFY"), show, full }: { industries: PageRow[]; hint?: string; show?: Show; full: boolean }) {
  const [q, setQ] = useState(""), [open, setOpen] = useState(false), [act, setAct] = useState(-1), [armed, setArmed] = useState(false);
  const nav = useNavigate();
  const idx = useSearchIndex(armed);
  const board = useQuery<Board, ApiError>({ queryKey: ["sectors", "board", "sectors"], queryFn: () => apiGet<Board>("/api/sectors?show=sectors"), staleTime: 5 * 60_000, retry: 1, enabled: armed });
  const tax = useQuery<TaxonomyIndex, ApiError>({ queryKey: ["taxonomy-index"], queryFn: () => apiGet<TaxonomyIndex>("/api/taxonomy"), staleTime: 30 * 60_000, retry: 1, enabled: armed });
  const sectorsView = show === "sectors";
  const groups = useMemo((): FindGroup[] => {
    const own = new Map(sectorsView ? industries.map((r) => [r.slug, r]) : []);   // the Sectors view's own rows (Rotation: the rotation rank)
    const sec: FindGroup[] = [];
    const add = (r: PageRow) => { if (!sec.some((x) => x.slug === r.slug)) sec.push({ k: "sec", name: r.name, slug: r.slug, sub: sectorSub(own.get(r.slug) ?? r) }); };
    if (sectorsView) industries.forEach(add);
    (board.data?.rows ?? []).forEach(add);
    (board.data?.too_few_stocks ?? []).forEach((r) => add({ ...r, rank: null, few: true }));
    const ind: FindGroup[] = sectorsView ? [] : industries.map((r) => ({ k: "ind", name: r.name, slug: r.slug, sub: `${r.kind === "sector" ? "Sector group" : "Industry"}${full ? " on this page · Go to its row" : " · Go to it"}` }));
    return [...ind, ...sec];
  }, [industries, sectorsView, board.data, full]);
  const stocks = useMemo((): FindStock[] => {
    const d = idx.data;
    if (!d) return [];
    const secOf = new Map((tax.data?.industries ?? []).map((i) => [nameKey(i.industry), i.sector ?? null]));
    return d.rows.map((r, i) => {
      const ind = d.industries && d.ind && d.ind[i] >= 0 ? d.industries[d.ind[i]] : null;
      const sector = ind ? secOf.get(nameKey(ind)) ?? null : null;
      return { symbol: String(r[0]), name: String(r[1] ?? ""), sector: sector ? short(sector) : null };
    });
  }, [idx.data, tax.data]);
  const hits = useMemo(() => findHits(q, groups, stocks), [q, groups, stocks]);
  const shown = open && q.trim().length > 0;
  const close = () => { setOpen(false); setAct(-1); };
  const flash = (h: FindHit) => {
    const tr = h.slug ? rowOf(h.slug) : null;
    if (!tr) { if (h.slug) nav(gl(h.slug)); return; }   // no line for it in this view (a Simple step that is closed): its own page
    tr.scrollIntoView?.({ block: "center", behavior: "smooth" });
    tr.classList.add("spx-find-hit");
    window.setTimeout(() => tr.classList.remove("spx-find-hit"), 2200);
  };
  const choose = (h: FindHit, how: "key" | "click") => {
    close();
    if (h.k === "ind") { setQ(h.label); flash(h); return; }
    setQ("");
    if (how === "click") return;                       // the link itself opens it
    if (h.k === "stk" && h.to) window.open(h.to, "_blank", "noopener,noreferrer");
    else if (h.to) nav(h.to);
  };
  const onKey = (e: KeyboardEvent<HTMLInputElement>) => {
    if (e.key === "Escape") { if (shown) e.preventDefault(); close(); return; }
    if (e.key === "ArrowDown" || e.key === "ArrowUp") {
      if (!hits.length) return;
      e.preventDefault(); setOpen(true);
      setAct((a) => (a + (e.key === "ArrowDown" ? 1 : -1) + hits.length + (a < 0 && e.key === "ArrowUp" ? 1 : 0)) % hits.length);
      return;
    }
    if (e.key === "Enter" && shown && hits.length) { e.preventDefault(); choose(hits[act >= 0 && act < hits.length ? act : 0], "key"); }
  };
  const loading = armed && (idx.isLoading || board.isLoading);
  useEffect(() => { if (shown && act >= 0) document.getElementById(`sp-find-o${act}`)?.scrollIntoView?.({ block: "nearest" }); }, [shown, act]);   // the choice stays in view
  return (
    <div className="sp-find">
      <label htmlFor="sp-find-in">Find</label>
      <div className="sp-find-box">
        <input id="sp-find-in" type="search" value={q} placeholder={hint} autoComplete="off" role="combobox" aria-autocomplete="list" aria-expanded={shown} aria-controls="sp-find-list"
          aria-activedescendant={shown && act >= 0 && act < hits.length ? `sp-find-o${act}` : undefined}
          onFocus={() => { setArmed(true); if (q.trim()) setOpen(true); }}
          onChange={(e) => { setArmed(true); setQ(e.target.value); setOpen(true); setAct(-1); }} onKeyDown={onKey}
          onBlur={() => setTimeout(close, 150)} />
        {shown && <ul id="sp-find-list" role="listbox" aria-label="Find" className="sp-find-list">
          {hits.map((h, i) => <li key={h.key} id={`sp-find-o${i}`} role="option" aria-selected={i === act} onMouseDown={(e) => e.preventDefault()}>
            {h.k === "stk" ? <a className="spx-find-stk" href={h.to} target="_blank" rel="noopener noreferrer" aria-label={`${h.label}, ${h.sub}, opens the company report in a new tab`} onClick={() => choose(h, "click")}><b>{h.label}</b><small>{h.sub}</small></a>
              : h.k === "sec" ? <Link className="spx-find-sec" to={h.to ?? "/sectors"} onClick={() => choose(h, "click")}><b>{h.label}</b><small>{h.sub}</small></Link>
              : <a className="spx-find-ind" href={gl(h.slug ?? "")} onClick={(e) => { e.preventDefault(); choose(h, "click"); }}><b>{h.label}</b><small>{h.sub}</small></a>}
          </li>)}
          {hits.length > 0 && armed && idx.isLoading && <li className="spx-find-none" role="status">Looking through every stock…</li>}
          {!hits.length && <li className="spx-find-none" role="status">{loading ? "Looking through every sector and stock…" : `No ${sectorsView ? "sector" : "sector, industry"} or stock matches “${q.trim()}”.`}</li>}
        </ul>}
      </div>
    </div>
  );
}

const MON = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
/** "4 Dec 2026" from "2026-12-04" (the Nifty 50 reading's own close date); null when the board gives none. */
export function closeLabel(iso: string | null | undefined): string | null {
  const m = /^(\d{4})-(\d{2})-(\d{2})/.exec(iso ?? "");
  return m ? `${Number(m[3])} ${MON[Number(m[2]) - 1]} ${m[1]}` : null;
}

/** Task #448 (developer file 42, 01 §2): the Market backdrop as one line under the page's facts, "Market backdrop: +7.3% Nifty 50 above its long-term average",
 *  with an i that keeps the side box's own explanation. 6 Dec 2026 (founder's signed-in check): the reading's own close date is shown, "at the 4 Dec 2026 close",
 *  so a Nifty 50 reading a session behind the board can be seen at once. */
export function BackdropLine({ pct, above, date, level }: { pct: number | null; above: boolean | null; date?: string | null; level?: number | null }) {
  const on = closeLabel(date);
  const help = "Market backdrop. Whether the Nifty 50 is above or below its long-term average price. Above it, the market as a whole is in an uptrend. " +
    (on ? `Nifty 50 close of ${on}${level != null ? `: ${level.toLocaleString("en-IN", { minimumFractionDigits: 2, maximumFractionDigits: 2 })}` : ""}. ` : "") +
    (above === false ? tw("The market as a whole is in a downtrend. Read each industry against it.") : tw("The market as a whole is in an uptrend. Read each industry against it."));
  if (pct == null) return <p className="sx-ml"><b>Market backdrop:</b> the Nifty 50 reading is not in this data set yet.</p>;
  return <p className="sx-ml"><b>Market backdrop: {pct > 0 ? "+" : pct < 0 ? "−" : ""}{Math.abs(pct).toFixed(1)}%</b> Nifty 50 {pct >= 0 ? "above" : "below"} its long-term average{on && <>, at the <time dateTime={date ?? undefined}>{on}</time> close</>}<Tip text={help} label="About “Market backdrop”" /></p>;
}

/** The Market backdrop card (Sector Pulse). */
export function Backdrop({ pct, above }: { pct: number | null; above: boolean | null }) {
  if (pct == null) return <aside className="sp-side"><p className="sp-side-k">Market backdrop</p><p className="sp-side-x">The Nifty 50 reading is not in this data set yet.</p></aside>;
  return (
    <aside className={"sp-side" + (above === false ? " dn" : "")} aria-label="Market backdrop">
      <p className="sp-side-k">Market backdrop<Tip label="About “Market backdrop”" text="Market backdrop. Whether the Nifty 50 is above or below its long-term average price. Above it, the market as a whole is in an uptrend." /></p>
      <p className="sp-side-v"><b>{pct > 0 ? "+" : pct < 0 ? "−" : ""}{Math.abs(pct).toFixed(1)}%</b> Nifty 50 {pct >= 0 ? "above" : "below"} its long-term average</p>
      <p className="sp-side-x">{above === false ? tw("The market as a whole is in a downtrend. Read each industry against it.") : tw("The market as a whole is in an uptrend. Read each industry against it.")}</p>
    </aside>
  );
}
