// Task #748 (the Dashboard developer pack of 16 Dec 2026, §07) reworks it: left, "Today's move · 22 sectors" with "3 up · 19 down", diverging bars
// round a centre line, the top 6 and bottom 6 (phone 4) with a dashed "10 sectors in between · See all 22 →" (the side panel), adding rows while
// the right card is taller so the two end on one line; right, "Your sectors, by share of your shares": "x% of your shares sit in sectors that are
// below trend on Sector Pulse.", a table Sector (its industries) | Shares | Share of yours (bar and %) | Sector Pulse tag (i explains the states),
// 6 rows (phone 5) and "See all N of your sectors →". Phone: tabs "Today's move | Your sectors · n". It replaced the pack 08 card below.
// Task #616 (pack 08): Sectors and industries (#fd-sectors). README: left, "Today's move · 22 sectors · companies above ₹100 crore": up/down bars, 5 up + 5 down then
// "Show all 22 sectors". Right: switch Sectors · Industries; your shares by Sector Pulse state vs the market; your sectors with share and state, opening to their
// industries. Chip "Sector Pulse · week to 4 Dec"; "N things to know". qa: Show all 22 sectors; Sectors/Industries switch; sector rows open.
// Today's move is open to every plan (the screener universe); Sector Pulse is Gold, as on /sectors, so Silver sees the move and a line to the plans.
// Describes past prices; never advice.
import { useEffect, useLayoutEffect, useMemo, useRef, useState, type ReactNode } from "react";
import { Link } from "react-router";
import { useQuery } from "@tanstack/react-query";
import { apiGet, useSearchQuotes, type ApiError } from "../../../lib/api";
import { usePortfolio } from "../../../lib/portfolio";
import { sharesBody } from "../../../lib/myInvest";
import { quoteMap } from "../../../lib/globalSearch";
import { useSectorBoard, useSectorsOpen, type Show } from "../../../lib/sectors";
import { useIsPhone } from "../parts";
import { DrawerSearch, FdInfo, SeeAll, useFdDrawer } from "./Kit";
import { useSectorHistory, type PulseInsight } from "../../../lib/sectorHistory";
import { COLOUR, WORD } from "../../../lib/pulsePack";
import { allValued, yourGroups, type HeldShare } from "../../../lib/yourSectors";
import { Icon } from "../../../lib/icons";
import { nseName } from "../../../lib/groupNames";   // #748 rework (17 Dec, point 12): "Media, Entertainment & Publication" with its comma
import type { Row } from "../../../lib/screener";
import { barW, belowShare, myMix, myTree, share, stateTone, todayMoves, weekOf, type Branch, type SecMove } from "../../../lib/fdSectors";
import { Waiting } from "../../LoadState";   // task #660 (SW-28): a wait says when it is slow; a failure offers Retry

const MON = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
const dm = (iso: string) => `${+iso.slice(8, 10)} ${MON[+iso.slice(5, 7) - 1]}`;
const pc = (v: number) => `${v > 0 ? "+" : v < 0 ? "−" : ""}${Math.abs(v).toFixed(2)}%`;
const cls = (v: number) => (v > 0 ? "fd-up" : v < 0 ? "fd-dn" : undefined);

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
      {wk && <Link className="fd-asof" to="/sectors" title={`Sector Pulse reading of the week to ${dm(wk)}. Sector Pulse is read once a week for now; daily updates are planned. Open Sector Pulse`}>Sector Pulse · {dm(wk)}</Link>}
      <div className="fd-m-more" ref={box}>
        <button type="button" className="fd-ib" aria-label="More for Sectors and industries" aria-haspopup="menu" aria-expanded={m} onClick={() => setM(!m)}><Icon name="more" size={16} /></button>
        {m && <div className="fd-menu fd-m-menu" role="menu" onClick={() => setM(false)}>{menu}</div>}
      </div>
    </div>
  );
}

/** The line under the title (the pack's). */
export const SECTORS_NOTE = "Today's move by NSE sector, and Sector Pulse for the sectors and industries you hold";

/** "N things to know": a pill that opens the cards in the side panel (also used by FII / DII flows, pack 09); task 748 P7: nothing opens in place (01 §0 rule 2). */
export function Things({ items, title = "Things to know" }: { items: Pick<PulseInsight, "kind" | "title" | "text">[]; title?: string }) {
  const d = useFdDrawer();
  if (!items.length) return null;
  const dot = (k: PulseInsight["kind"]) => (k === "good" ? "var(--gain)" : k === "warning" ? "var(--loss)" : k === "watch" ? COLOUR.sold_off : "var(--muted)");
  const open = () => d.open({ title: `${title} · ${items.length}`, body: <ul className="fd-sc-tl">{items.map((x, i) => <li key={i}><i aria-hidden="true" style={{ background: dot(x.kind) }} /><span><b>{x.title}</b> {x.text}</span></li>)}</ul> });
  return (
    <button type="button" className="fd-sc-ttk" aria-haspopup="dialog" onClick={open}>
      <span aria-hidden="true">{items.slice(0, 3).map((x, i) => <i key={i} style={{ background: dot(x.kind) }} />)}</span>{items.length} {items.length === 1 ? "thing" : "things"} to know</button>
  );
}

function MoveRow({ s, max, to }: { s: SecMove; max: number; to: string }) {
  const w = barW(s.move, max);
  return (
    <li title={`${nseName(s.sector)}: ${pc(s.move)} today, weighted by market value`}>
      <Link to={to}>{nseName(s.sector)}</Link>
      <span className="fd-sc-bx" aria-hidden="true"><i className={s.move >= 0 ? "fd-up-b" : "fd-dn-b"} style={s.move >= 0 ? { left: "50%", width: `${w}%` } : { right: "50%", width: `${w}%` }} /></span>
      <b className={cls(s.move)}>{pc(s.move)}</b>
    </li>
  );
}

/** The left card. `fill`: rows to add at each end so it ends on the right card's line (worked out by the body). */
function Moves({ rows, asOf, slugs, k }: { rows: readonly Row[]; asOf: string | null; slugs: Map<string, string>; k: number }) {
  const t = useMemo(() => todayMoves(rows), [rows]), d = useFdDrawer();
  const to = (name: string) => (slugs.get(name) ? `/sectors/${slugs.get(name)}?show=sectors` : "/sectors");
  const n = t.list.length, folded = n > 2 * k, top = folded ? t.list.slice(0, k) : t.list, bottom = folded ? t.list.slice(-k) : [];
  const all = () => d.open({ title: `Today's move · ${n} sectors`, body: <div className="fd-sc-l fd-sc-all"><p className="fd-wsh"><b className="fd-up">{t.up} up</b> · <b className="fd-dn">{t.down} down</b></p>
    <DrawerSearch items={t.list} noun="sectors" placeholder="Search sectors" text={(s) => nseName(s.sector)} group={(s) => (s.move > 0 ? "Rising" : s.move < 0 ? "Falling" : "Flat")}
      render={(xs) => <ul className="fd-sc-mv">{xs.map((s) => <MoveRow key={s.sector} s={s} max={t.max} to={to(s.sector)} />)}</ul>} /><p className="fd-wfine">{foot(asOf)}</p></div> });
  return (
    <div className="fd-sc-l">
      <div className="fd-sc-lh"><p className="fd-wsh">Today's move{n ? ` · ${n} sectors` : ""}</p>{n > 0 && <span><b className="fd-up">{t.up} up</b> · <b className="fd-dn">{t.down} down</b></span>}</div>
      {!n ? <p className="fd-wnone">{rows.length ? "No sector has a move yet today." : "Loading today's prices…"}</p> : <>
        <ul className="fd-sc-mv">{top.map((s) => <MoveRow key={s.sector} s={s} max={t.max} to={to(s.sector)} />)}</ul>
        {folded && <button type="button" className="fd-sc-gapbtn" aria-haspopup="dialog" onClick={all}><span>{n - 2 * k} sectors in between</span><b>See all {n} <span aria-hidden="true">→</span></b></button>}
        {bottom.length > 0 && <ul className="fd-sc-mv">{bottom.map((s) => <MoveRow key={s.sector} s={s} max={t.max} to={to(s.sector)} />)}</ul>}
        <p className="fd-wfine">{foot(asOf)}</p>
      </>}
    </div>
  );
}
const foot = (asOf: string | null) => `Each sector's move weights its companies (above ₹100 Cr) by market value · NSE's 22 sectors · ${asOf ? `prices of ${dm(asOf)}` : "today's prices"}.`;

const PULSE_HELP = "Below trend: most stocks are under their trend. Losing steam: a rise has lost breadth. Bouncing back: a broad bounce after a fall. Rising together: most stocks are rising. No clear signal: none of these.";
function Tag({ s }: { s: Branch }) {
  return <span className={"fd-tag " + stateTone(s.key)} title={s.was && s.was !== s.key ? `Last week: ${WORD[s.was]}` : undefined}>{WORD[s.key]}</span>;
}
function SecTable({ list, max }: { list: Branch[]; max: number }) {
  return (
    <table className="fd-sc-t">
      <thead><tr><th scope="col">Sector</th><th scope="col" className="n fd-hs">Shares</th><th scope="col">Share of yours</th><th scope="col">Sector Pulse <FdInfo about="Sector Pulse states" text={PULSE_HELP} /></th></tr></thead>
      <tbody>{list.map((s) => <tr key={s.slug}>
        <td><Link className="fd-sc-nm" to={`/sectors/${s.slug}?show=sectors`}><b>{nseName(s.name)}</b><small>{s.kids.length || 1} {(s.kids.length || 1) === 1 ? "industry" : "industries"}<span className="fd-ss"> · {s.n} {s.n === 1 ? "share" : "shares"}</span></small></Link></td>
        <td className="n fd-hs">{s.n}</td>
        <td><span className="fd-sc-share"><span className="fd-sc-sbar" aria-hidden="true"><i style={{ width: `${max > 0 ? (s.p / max) * 100 : 0}%` }} /></span><b>{share(s.p)}</b></span></td>
        <td><Tag s={s} /></td></tr>)}</tbody>
    </table>
  );
}

/** The right card: your sectors by share of your shares, with their Sector Pulse state. */
function Yours({ compact, phone }: { compact: boolean; phone: boolean }) {
  const open = useSectorsOpen(), d = useFdDrawer();
  const bS = useSectorBoard("sectors", open), hS = useSectorHistory("sectors", open), bI = useSectorBoard("industries", open), hI = useSectorHistory("industries", open);
  const heldS = useHeld("sectors", open), heldI = useHeld("industries", open);
  const view = useMemo(() => {
    if (!bS.data || !heldS.shares) return null;
    const gS = yourGroups(bS.data.rows, heldS.shares, hS.data), gI = bI.data && heldI.shares ? yourGroups(bI.data.rows, heldI.shares, hI.data) : [];
    const mine = myMix(gS, heldS.shares);
    return { total: mine.total, whole: allValued(heldS.shares), tree: myTree(gS, gI, mine.total) };
  }, [bS.data, hS.data, bI.data, hI.data, heldS.shares, heldI.shares]);
  if (!open) return <div className="fd-sc-r"><p className="fd-wnone">Sector Pulse comes with the Gold plan: each sector's state this week, and where your shares sit. <Link to="/plans">See plans →</Link></p></div>;
  const lim = phone ? 5 : compact ? 4 : 6, tree = view?.tree ?? [], max = Math.max(0, ...tree.map((x) => x.p)), below = belowShare(tree);
  const all = () => d.open({ title: `Your ${tree.length} sectors`, body: <div className="fd-sc-r"><DrawerSearch items={tree} noun="sectors" placeholder="Search sectors and industries" text={(b) => [nseName(b.name), ...b.kids.map((k) => nseName(k.name))].join(" ")} group={(b) => WORD[b.key]} render={(xs) => <SecTable list={xs} max={max} />} /></div> });
  return (
    <div className="fd-sc-r">
      <div className="fd-sc-lh"><p className="fd-wsh">Your sectors, by share of your shares</p>{tree.length > 0 && <span className="fd-faint">{tree.length} {tree.length === 1 ? "sector" : "sectors"}</span>}</div>
      {bS.isError ? <p className="fd-wnone">Sector Pulse did not load. <Link to="/sectors">Open Sector Pulse →</Link></p>
        : heldS.n === 0 ? <p className="fd-wnone">Your shares · none added yet. <Link to="/holdings">Add your shares →</Link></p>
        : heldS.failed ? <p className="fd-wnone">Your shares' sectors did not load.</p>
        : !view ? <Waiting className="fd-wnone">Reading your shares…</Waiting>
        : !view.total ? <p className="fd-wnone">Your shares have no last close yet, so their weight cannot be worked out.</p> : <>
          <p className="fd-sc-say">{below >= 0.5 ? <>{Math.round(below)}% of your shares sit in sectors that are <b>below trend</b> on Sector Pulse.</> : <>None of your shares sit in sectors that are <b>below trend</b> on Sector Pulse.</>}</p>
          <SecTable list={tree.slice(0, lim)} max={max} />
          {tree.length > lim && <SeeAll label={`See all ${tree.length} of your sectors`} onClick={all} />}
          {!view.whole && <p className="fd-wfine">Shares without a last close are left out of the weights.</p>}
        </>}
    </div>
  );
}

export function SectorsBody({ rows, asOf, compact }: { rows: readonly Row[]; asOf: string | null; compact: boolean }) {
  const open = useSectorsOpen(), bS = useSectorBoard("sectors", open), phone = useIsPhone();
  const slugs = useMemo(() => new Map((bS.data?.rows ?? []).map((r) => [r.name, r.slug])), [bS.data]);
  const [tab, setTab] = useState<"move" | "yours">("move"), base = phone ? 4 : 6, [k, setK] = useState(base);
  const grid = useRef<HTMLDivElement>(null), n = useMemo(() => todayMoves(rows).list.length, [rows]);
  // the pack: when the right card is taller, the left list adds rows (one at each end) until the two end on one line; never a gap
  useLayoutEffect(() => { setK(base); }, [base, n]);
  useLayoutEffect(() => {
    const g = grid.current; if (!g || phone || typeof ResizeObserver === "undefined") return;
    const fit = () => { const l = g.querySelector<HTMLElement>(".fd-sc-l"), r = g.querySelector<HTMLElement>(".fd-sc-r"), row = l?.querySelector<HTMLElement>(".fd-sc-mv li");
      if (!l || !r || !row || Math.abs(l.offsetTop - r.offsetTop) > 4) return;   // side by side only
      const gap = r.offsetHeight - l.offsetHeight, h = row.offsetHeight || 30;
      setK((c) => (gap >= 2 * h && 2 * c < n ? c + 1 : c)); };
    fit(); const ro = new ResizeObserver(fit); ro.observe(g); return () => ro.disconnect();
  }, [phone, n, k]);
  return (
    <div className="fd-sc">
      {phone && <div className="fd-sc-tabs fd-seg" role="tablist" aria-label="Sectors">
        <button type="button" role="tab" aria-selected={tab === "move"} onClick={() => setTab("move")}>Today's move</button>
        <button type="button" role="tab" aria-selected={tab === "yours"} onClick={() => setTab("yours")}>Your sectors<YoursCount /></button>
      </div>}
      <div className="fd-sc-g" ref={grid} data-st={tab}>
        <Moves rows={rows} asOf={asOf} slugs={slugs} k={k} />
        <Yours compact={compact} phone={phone} />
      </div>
      <div className="fd-ft"><Link to="/sectors">Open Sector Pulse →</Link><Link to="/sectors/rotation">Sector Rotation →</Link></div>
    </div>
  );
}
/** "· 17" on the phone tab: how many sectors the member's shares sit in. */
function YoursCount() {
  const open = useSectorsOpen(), bS = useSectorBoard("sectors", open), heldS = useHeld("sectors", open);
  const n = useMemo(() => (bS.data && heldS.shares ? yourGroups(bS.data.rows, heldS.shares, undefined).length : 0), [bS.data, heldS.shares]);
  return n ? <> · {n}</> : null;
}
