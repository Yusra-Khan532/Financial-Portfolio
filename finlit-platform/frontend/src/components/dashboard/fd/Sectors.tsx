// Task #616 (pack 08): Sectors and industries (#fd-sectors). README: left, "Today's move · 22 sectors · companies above ₹100 crore": up/down bars, 5 up + 5 down then
// "Show all 22 sectors". Right: switch Sectors · Industries; your shares by Sector Pulse state vs the market; your sectors with share and state, opening to their
// industries. Chip "Sector Pulse · week to 4 Dec"; "N things to know". qa: Show all 22 sectors; Sectors/Industries switch; sector rows open.
// Today's move is open to every plan (the screener universe); Sector Pulse is Gold, as on /sectors, so Silver sees the move and a line to the plans.
// Describes past prices; never advice.
import { useEffect, useMemo, useRef, useState, type ReactNode } from "react";
import { Link } from "react-router";
import { useQuery } from "@tanstack/react-query";
import { apiGet, useSearchQuotes, type ApiError } from "../../../lib/api";
import { usePortfolio } from "../../../lib/portfolio";
import { sharesBody } from "../../../lib/myInvest";
import { quoteMap } from "../../../lib/globalSearch";
import { useSectorBoard, useSectorsOpen, type Show } from "../../../lib/sectors";
import { useSectorHistory, type PulseInsight, type StateKey } from "../../../lib/sectorHistory";
import { COLOUR, WORD, groupsParen, sectorsLine } from "../../../lib/pulsePack";
import { allValued, yourGroups, type HeldShare } from "../../../lib/yourSectors";
import { Icon } from "../../../lib/icons";
import type { Row } from "../../../lib/screener";
import { barW, edges, leadWords, marketMix, myIndustries, myMix, myTree, partWord, share, todayMoves, weekOf, type Branch, type Leaf, type Part } from "../../../lib/fdSectors";
import { Waiting } from "../../LoadState";   // task #660 (SW-28): a wait says when it is slow; a failure offers Retry

const MON = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
const dm = (iso: string) => `${+iso.slice(8, 10)} ${MON[+iso.slice(5, 7) - 1]}`;
const pc = (v: number) => `${v > 0 ? "+" : v < 0 ? "−" : ""}${Math.abs(v).toFixed(2)}%`;
const cls = (v: number) => (v > 0 ? "fd-up" : v < 0 ? "fd-dn" : undefined);
const KEY = "fd-sectors-v1";
const readShow = (): Show => { try { return localStorage.getItem(KEY) === "industries" ? "industries" : "sectors"; } catch { return "sectors"; } };

/** The member's shares (those still held), with their group in the chosen view and their last close; the same reading as Alerts and /sectors. */
function useHeld(show: Show, on: boolean) {
  const held = usePortfolio().holdings;
  const book = useMemo(() => sharesBody(held).shares, [held]);
  const symbols = useMemo(() => { const left = new Set(book.map((x) => x.symbol)); return [...new Set(held.filter((x) => x.owned !== false).map((x) => x.symbol.toUpperCase()))].filter((s) => left.has(s)); }, [held, book]);
  const key = [...symbols].sort().join(",");
  const mem = useQuery<{ groups: Record<string, { slug: string }> }, ApiError>({ queryKey: ["sectors", "membership", key, show], enabled: on && symbols.length > 0, staleTime: 600_000, retry: 1,
    queryFn: () => apiGet(`/api/sectors/membership?symbols=${encodeURIComponent(key)}${show === "sectors" ? "&show=sectors" : ""}`) });
  const quotes = useSearchQuotes(on && symbols.length > 0);
  const shares = useMemo<HeldShare[] | null>(() => {
    if (!mem.data || (!quotes.data && !quotes.isError)) return null;   // wait for the last closes, or a value of 0 would read as "no price"
    const qm = quoteMap(quotes.data), qty = new Map(book.map((x) => [x.symbol, x.qty ?? 0]));
    return symbols.map((s) => ({ symbol: s, qty: qty.get(s) ?? 0, price: qm.get(s)?.price ?? null, slug: mem.data.groups[s]?.slug ?? null }));
  }, [mem.data, quotes.data, quotes.isError, book, symbols]);
  return { n: symbols.length, shares, failed: mem.isError, loading: symbols.length > 0 && on && !mem.data && !mem.isError };
}

/** The chip "Sector Pulse · week to 4 Dec" (Gold) and the ⋯ menu. */
export function SectorsTools({ menu }: { menu: ReactNode }) {
  const open = useSectorsOpen(), b = useSectorBoard("sectors", open), h = useSectorHistory("sectors", open);
  const [m, setM] = useState(false), box = useRef<HTMLDivElement>(null);
  useEffect(() => { if (!m) return; const f = (e: MouseEvent) => { if (!box.current?.contains(e.target as Node)) setM(false); }; const k = (e: KeyboardEvent) => { if (e.key === "Escape") setM(false); };
    document.addEventListener("mousedown", f); document.addEventListener("keydown", k); return () => { document.removeEventListener("mousedown", f); document.removeEventListener("keydown", k); }; }, [m]);
  const wk = open ? weekOf(h.data, b.data?.date) : null;
  return (
    <div className="fd-m-tools fd-w-tools fd-sc-tools">
      {wk && <Link className="fd-asof" to="/sectors" title={`Figures to the close of ${dm(wk)}, from the latest Sector Pulse build (the same week Sector Pulse shows). Open Sector Pulse`}>Sector Pulse · week to {dm(wk)}</Link>}
      <div className="fd-m-more" ref={box}>
        <button type="button" className="fd-ib" aria-label="More for Sectors and industries" aria-haspopup="menu" aria-expanded={m} onClick={() => setM(!m)}><Icon name="more" size={16} /></button>
        {m && <div className="fd-menu fd-m-menu" role="menu" onClick={() => setM(false)}>{menu}</div>}
      </div>
    </div>
  );
}

/** The line under the title (the pack's). */
export const SECTORS_NOTE = "Today's move by NSE sector, and Sector Pulse for the sectors and industries you hold";

function MoveRow({ s, max, to }: { s: { sector: string; move: number }; max: number; to: string }) {
  const w = barW(s.move, max);
  return (
    <li title={`${s.sector}: ${pc(s.move)} today, weighted by size`}>
      <Link to={to}>{s.sector}</Link>
      <span className="fd-sc-bx" aria-hidden="true"><i className={s.move >= 0 ? "fd-up-b" : "fd-dn-b"} style={s.move >= 0 ? { left: "50%", width: `${w}%` } : { right: "50%", width: `${w}%` }} /></span>
      <b className={cls(s.move)}>{pc(s.move)}</b>
    </li>
  );
}

function Moves({ rows, asOf, slugs }: { rows: readonly Row[]; asOf: string | null; slugs: Map<string, string> }) {
  const [all, setAll] = useState(false);
  const t = useMemo(() => todayMoves(rows), [rows]), e = edges(t.list, all);
  const to = (name: string) => (slugs.get(name) ? `/sectors/${slugs.get(name)}?show=sectors` : "/sectors");
  const n = t.list.length;
  return (
    <div className="fd-sc-l">
      <p className="fd-wsh">Today's move · {n ? `${n} sectors · ` : ""}companies above ₹100 crore</p>
      {!n ? <p className="fd-wnone">{rows.length ? "No sector has a move yet today." : "Loading today's prices…"}</p> : <>
        <div className="fd-sc-ud">
          <span className="fd-sc-st" role="img" aria-label={`${t.up} sectors up, ${t.down} down`}><i className="fd-up-b" style={{ flexGrow: t.up }} /><i className="fd-dn-b" style={{ flexGrow: t.down }} /></span>
          <span><b className="fd-up">{t.up}</b> up · <b className="fd-dn">{t.down}</b> down</span>
        </div>
        <ul className="fd-sc-mv">{e.top.map((s) => <MoveRow key={s.sector} s={s} max={t.max} to={to(s.sector)} />)}</ul>
        {e.bottom.length > 0 && <ul className="fd-sc-mv fd-sc-gap">{e.bottom.map((s) => <MoveRow key={s.sector} s={s} max={t.max} to={to(s.sector)} />)}</ul>}
        {n > 10 && <button type="button" className="fd-more" aria-expanded={all} onClick={() => setAll(!all)}>{all ? "Show top and bottom 5 ▴" : `Show all ${n} sectors ▾`}</button>}
        <p className="fd-wfine">Each sector's move is its companies' moves weighted by market cap · NSE's 22 sectors · {asOf ? `prices of ${dm(asOf)}` : "today's prices"}</p>
      </>}
    </div>
  );
}

function Chip({ k }: { k: StateKey }) { return <span className="fd-st" style={{ ["--fd-dot" as string]: COLOUR[k] }}><i aria-hidden="true" />{WORD[k]}</span>; }

function Stack({ parts, label }: { parts: { key: StateKey | "none"; v: number; tip: string }[]; label: string }) {
  return <span className="fd-sc-sb" role="img" aria-label={label}>{parts.filter((x) => x.v > 0).map((x) => <i key={x.key} title={x.tip} style={{ flexGrow: x.v, background: x.key === "none" ? "var(--fd-line)" : COLOUR[x.key] }} />)}</span>;
}

/** "N things to know": a pill that opens the cards (also used by FII / DII flows, pack 09). */
export function Things({ items }: { items: Pick<PulseInsight, "kind" | "title" | "text">[] }) {
  const [open, setOpen] = useState(false);
  if (!items.length) return null;
  const dot = (k: PulseInsight["kind"]) => (k === "good" ? "var(--gain)" : k === "warning" ? "var(--loss)" : k === "watch" ? COLOUR.sold_off : "var(--muted)");
  return <>
    <button type="button" className="fd-sc-ttk" aria-expanded={open} aria-controls="fd-sc-ttk" onClick={() => setOpen(!open)}>
      <span aria-hidden="true">{items.slice(0, 3).map((x, i) => <i key={i} style={{ background: dot(x.kind) }} />)}</span>{items.length} {items.length === 1 ? "thing" : "things"} to know</button>
    {open && <ul className="fd-sc-tl" id="fd-sc-ttk">{items.map((x, i) => <li key={i}><i aria-hidden="true" style={{ background: dot(x.kind) }} /><span><b>{x.title}</b> {x.text}</span></li>)}</ul>}
  </>;
}

function Tree({ list, compact }: { list: Branch[]; compact: boolean }) {
  const [open, setOpen] = useState<Record<string, boolean>>({}), [all, setAll] = useState(false), n = compact ? 4 : 6;
  const rows = all ? list : list.slice(0, n);
  return <>
    <ul className="fd-sc-tree">{rows.map((s) => {
      const o = !!open[s.slug];
      return (
        <li key={s.slug}>
          <button type="button" className="fd-sc-th" aria-expanded={o} onClick={() => setOpen({ ...open, [s.slug]: !o })}>
            <span className="fd-sc-car" aria-hidden="true">{o ? "▾" : "▸"}</span>
            <span className="fd-sc-nm"><b>{s.name}</b><small>{s.kids.length} {s.kids.length === 1 ? "industry" : "industries"}{s.was && s.was !== s.key ? ` · was ${WORD[s.was].toLowerCase()}` : ""}</small></span>
            <span className="fd-sc-p">{share(s.p)}</span><Chip k={s.key} />
          </button>
          {o && <ul className="fd-sc-ind">{s.kids.length ? s.kids.map((x) => <IndRow key={x.slug} x={x} />) : <li className="fd-wnone">Its industries are too small for a reading of their own.</li>}</ul>}
        </li>);
    })}</ul>
    {list.length > n && <button type="button" className="fd-more" aria-expanded={all} onClick={() => setAll(!all)}>{all ? "Show fewer ▴" : `Show all ${list.length} of your sectors ▾`}</button>}
  </>;
}
function IndRow({ x, sector = false }: { x: Leaf; sector?: boolean }) {
  return (
    <li>
      <Link className="fd-sc-nm" to={`/sectors/${x.slug}`}><b>{x.name}</b>{(sector || (x.was && x.was !== x.key)) && <small>{[sector && x.sector !== x.name ? x.sector : "", x.was && x.was !== x.key ? `was ${WORD[x.was].toLowerCase()}` : ""].filter(Boolean).join(" · ")}</small>}</Link>
      <span className="fd-sc-p">{share(x.p)}</span><Chip k={x.key} />
    </li>);
}

/** The Sector Pulse half: the switch, your shares by state against the market, and your sectors (or industries). */
function Pulse({ compact }: { compact: boolean }) {
  const open = useSectorsOpen(), [show, setShowRaw] = useState<Show>(readShow);
  const setShow = (s: Show) => { setShowRaw(s); try { localStorage.setItem(KEY, s); } catch { /* private window */ } };
  const bS = useSectorBoard("sectors", open), hS = useSectorHistory("sectors", open), bI = useSectorBoard("industries", open), hI = useSectorHistory("industries", open);
  const heldS = useHeld("sectors", open), heldI = useHeld("industries", open);
  const b = show === "sectors" ? bS : bI, h = show === "sectors" ? hS : hI, held = show === "sectors" ? heldS : heldI;
  const view = useMemo(() => {
    if (!b.data) return null;
    const gS = bS.data && heldS.shares ? yourGroups(bS.data.rows, heldS.shares, hS.data) : [], gI = bI.data && heldI.shares ? yourGroups(bI.data.rows, heldI.shares, hI.data) : [];
    const mine = held.shares ? myMix(show === "sectors" ? gS : gI, held.shares) : null;
    return { mine, nGroups: (show === "sectors" ? gS : gI).length, whole: held.shares ? allValued(held.shares) : true,
      market: marketMix(b.data.rows, h.data), tree: mine ? myTree(gS, gI, mine.total) : [], inds: mine ? myIndustries(gI, mine.total) : [] };
  }, [show, b.data, h.data, bS.data, hS.data, bI.data, hI.data, heldS.shares, heldI.shares, held.shares]);

  if (!open) return <div className="fd-sc-r"><p className="fd-wnone">Sector Pulse comes with the Gold plan: each sector's and industry's state this week, and where your shares sit. <Link to="/plans">See plans →</Link></p></div>;
  const noun = show === "sectors" ? "sectors" : "industries";
  const mkt = view?.market ?? [];
  return (
    <div className="fd-sc-r">
      <div className="fd-sc-rh">
        <div className="fd-seg fd-sm" role="group" aria-label="Sectors or industries">
          <button type="button" aria-pressed={show === "sectors"} onClick={() => setShow("sectors")}>Sectors</button>
          <button type="button" aria-pressed={show === "industries"} onClick={() => setShow("industries")}>Industries</button>
        </div>
        <Things items={h.data?.insights?.strip ?? []} />
      </div>
      {b.isError ? <p className="fd-wnone">Sector Pulse did not load. <Link to="/sectors">Open Sector Pulse →</Link></p> : !view ? <Waiting className="fd-wnone">Loading Sector Pulse…</Waiting> : <>
        {held.n === 0 ? <p className="fd-wsh">Your shares · none added yet. <Link to="/holdings">Add your shares →</Link></p>
          : held.failed ? <p className="fd-wnone">Your shares' {noun} did not load.</p>
          : !view.mine ? <p className="fd-wnone">Reading your shares…</p>
          : !view.mine.total ? <p className="fd-wnone">Your shares have no last close yet, so their weight cannot be worked out.</p> : <>
            <p className="fd-wsh">Your {held.n} {held.n === 1 ? "share" : "shares"}, in {view.nGroups} {view.nGroups === 1 ? noun.replace(/ies$/, "y").replace(/s$/, "") : noun} · {leadWords(view.mine.lead)}</p>
            <Stack label={view.mine.parts.map((x) => `${partWord(x.key)} ${x.p}%`).join(", ")} parts={view.mine.parts.map((x: Part) => ({ key: x.key, v: x.p, tip: `${partWord(x.key)}: ${x.p}% of your shares by value` }))} />
          </>}
        <p className="fd-wsh fd-sc-mk">The market · {show === "sectors" ? sectorsLine(b.data!) : groupsParen(b.data!.rows)}</p>
        <Stack label={mkt.map((x) => `${WORD[x.key]} ${x.now}`).join(", ")} parts={mkt.map((x) => ({ key: x.key, v: x.now, tip: `${WORD[x.key]}: ${x.now} this week${x.was != null ? ` · last week ${x.was}` : ""}` }))} />
        <div className="fd-sc-keys">{mkt.map((x) => <span key={x.key}><i aria-hidden="true" style={{ background: COLOUR[x.key] }} />{WORD[x.key]} {x.now}{x.was != null && x.was !== x.now ? <small> (last week {x.was})</small> : null}</span>)}</div>
        {view.mine && view.mine.total > 0 && <>
          <p className="fd-wsh fd-sc-mk">Your {show === "sectors" ? "sectors and their industries" : "industries"}, by share of your portfolio</p>
          {show === "sectors" ? <Tree list={view.tree} compact={compact} /> : <IndList list={view.inds} compact={compact} />}
          {!view.whole && <p className="fd-wfine">Shares without a last close are left out of the weights.</p>}
        </>}
      </>}
    </div>
  );
}
function IndList({ list, compact }: { list: Leaf[]; compact: boolean }) {
  const [all, setAll] = useState(false), n = compact ? 4 : 6;
  return <>
    <ul className="fd-sc-ind fd-sc-flat">{(all ? list : list.slice(0, n)).map((x) => <IndRow key={x.slug} x={x} sector />)}</ul>
    {list.length > n && <button type="button" className="fd-more" aria-expanded={all} onClick={() => setAll(!all)}>{all ? "Show fewer ▴" : `Show all ${list.length} of your industries ▾`}</button>}
  </>;
}

export function SectorsBody({ rows, asOf, compact }: { rows: readonly Row[]; asOf: string | null; compact: boolean }) {
  const open = useSectorsOpen(), bS = useSectorBoard("sectors", open);
  const slugs = useMemo(() => new Map((bS.data?.rows ?? []).map((r) => [r.name, r.slug])), [bS.data]);
  return (
    <div className="fd-sc">
      <div className="fd-sc-g">
        <Moves rows={rows} asOf={asOf} slugs={slugs} />
        <Pulse compact={compact} />
      </div>
      <div className="fd-ft"><Link to="/sectors">Open Sector Pulse →</Link><Link to="/sectors/rotation">Sector Rotation →</Link></div>
    </div>
  );
}
