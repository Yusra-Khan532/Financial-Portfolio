// Task #616 (pack 03): 03 Alerts. Folds to one line; opens by itself only when an alert arrived since the last look (the member's last visit to this
// section, kept per account by the server), otherwise it stays as the member left it (Hide / Show, saved with the dashboard layout). Two columns:
// Triggered (FinLit's automatic alerts and the member's own, with their dates) and the member's industries that changed state this week (Sector Pulse,
// Gold), with the share of their shares. Phone: a switch shows one column. Describes what happened; never advice.
import { useEffect, useMemo, useRef, useState, type ReactNode } from "react";
import { Link } from "react-router";
import { useQuery } from "@tanstack/react-query";
import { apiGet, useSearchQuotes, type ApiError } from "../../../lib/api";
import { useAlertNotices, useAlerts } from "../../../lib/alerts";
import { useLastVisit } from "../../../lib/whatChanged";
import { usePortfolio } from "../../../lib/portfolio";
import { sharesBody } from "../../../lib/myInvest";
import { quoteMap } from "../../../lib/globalSearch";
import { useSectorBoard, useSectorsOpen } from "../../../lib/sectors";
import { useSectorHistory } from "../../../lib/sectorHistory";
import { COLOUR, WORD } from "../../../lib/pulsePack";
import { forYou, pct, yourGroups, type HeldShare, type YourGroup } from "../../../lib/yourSectors";
import type { StateKey } from "../../../lib/sectorHistory";
import { Icon } from "../../../lib/icons";
import { codeLabel } from "../../../lib/fdWeek";
import { badge, counts, fired, isNew, SHOWN, whenWord, type AlertPanel, type Fired } from "../../../lib/fdAlerts";
import { Waiting, RetryButton } from "../../LoadState";   // task #660 (SW-28): a wait says when it is slow; a failure offers Retry

export type Inds = { state: "locked" | "loading" | "failed" | "none" | "ok"; n: number; changed: YourGroup[]; total: number; week: string | null };
export type AlertsData = { list: Fired[]; nNew: number; own: number; ready: boolean; /** task #616 rework: the alerts could not be loaded */ failed?: boolean; inds: Inds; /** task #616 (pack 13): the member's own alerts have arrived */ ownReady?: boolean };

/** The member's triggered alerts, how many are new since the last look, and their industries that changed state. */
export function useAlertsSection(): AlertsData {
  const notes = useAlertNotices(), previous = useLastVisit("dash-alerts"), { alerts, loading: alertsLoading, error: alertsError } = useAlerts();
  const list = useMemo(() => fired(notes.items), [notes.items]);
  const nNew = list.filter((f) => isNew(f, previous)).length;
  // the member's industries, exactly as Sector Pulse reads them (pages/SectorPulse.tsx): shares held, their quantity, last close and industry
  const open = useSectorsOpen();
  const held = usePortfolio().holdings;
  const book = useMemo(() => sharesBody(held).shares, [held]);
  const symbols = useMemo(() => { const left = new Set(book.map((x) => x.symbol)); return [...new Set(held.filter((x) => x.owned !== false).map((x) => x.symbol.toUpperCase()))].filter((s) => left.has(s)); }, [held, book]);
  const key = [...symbols].sort().join(",");
  const mem = useQuery<{ groups: Record<string, { slug: string }> }, ApiError>({ queryKey: ["sectors", "membership", key, "industries"], enabled: open && symbols.length > 0, staleTime: 600_000, retry: 1,
    queryFn: () => apiGet(`/api/sectors/membership?symbols=${encodeURIComponent(key)}`) });
  const board = useSectorBoard("industries", open && symbols.length > 0), hist = useSectorHistory("industries", open && symbols.length > 0);
  const quotes = useSearchQuotes(open && symbols.length > 0);
  const inds = useMemo<Inds>(() => {
    const none: Inds = { state: "none", n: 0, changed: [], total: 0, week: null };
    if (!open) return { ...none, state: "locked" };
    if (!symbols.length) return none;
    if (board.isError || hist.isError || mem.isError) return { ...none, state: "failed" };
    if (!board.data || !hist.data || !mem.data) return { ...none, state: "loading" };
    const qm = quoteMap(quotes.data), qty = new Map(book.map((x) => [x.symbol, x.qty ?? 0]));
    const shares: HeldShare[] = symbols.map((s) => ({ symbol: s, qty: qty.get(s) ?? 0, price: qm.get(s)?.price ?? null, slug: mem.data.groups[s]?.slug ?? null }));
    const groups = yourGroups(board.data.rows, shares, hist.data), f = forYou(groups, shares, "industry");
    const h = hist.data, last = h.week_ends?.length ? h.week_ends[h.week_ends.length - 1] : h.dates.length - 1;
    return { state: groups.length ? "ok" : "none", n: groups.length, changed: f.changed, total: f.total, week: h.dates[last] ?? null };
  }, [open, symbols, book, board.data, board.isError, hist.data, hist.isError, mem.data, mem.isError, quotes.data]);
  return { list, nNew, own: alerts.length, ready: !notes.loading, failed: notes.failed && !notes.items.length, inds, ownReady: !alertsLoading && !alertsError };
}

const MON = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
const dm = (iso: string) => `${+iso.slice(8, 10)} ${MON[+iso.slice(5, 7) - 1]}`;
export const indsHead = (i: Inds) => `${i.changed.length} of your ${i.n} ${i.n === 1 ? "industry" : "industries"} changed state` + (i.week ? ` · week to ${dm(i.week)}` : "");

/** The title's badge and the header's counts, Create an alert, Hide / Show and the menu. */
export function AlertsTools({ d, open, onToggle, menu }: { d: AlertsData; open: boolean; onToggle: () => void; menu: ReactNode }) {
  const [m, setM] = useState(false), box = useRef<HTMLDivElement>(null);
  useEffect(() => { if (!m) return; const f = (e: MouseEvent) => { if (!box.current?.contains(e.target as Node)) setM(false); }; const k = (e: KeyboardEvent) => { if (e.key === "Escape") setM(false); };
    document.addEventListener("mousedown", f); document.addEventListener("keydown", k); return () => { document.removeEventListener("mousedown", f); document.removeEventListener("keydown", k); }; }, [m]);
  const c = counts(d.list);
  return (
    <div className="fd-m-tools fd-a-tools">
      {/* task #616 rework 2: the same state as the five figures' Alerts tile; never "0 new" before the alerts have arrived */}
      <span className={"fd-a-new" + (d.ready && !d.failed && d.nNew ? "" : " fd-quiet")}>{!d.ready ? "Loading…" : d.failed ? "Could not be loaded" : badge(d.nNew)}</span>
      {open && d.ready && !d.failed && <span className="fd-a-cnt">Automatic <b>{c.auto}</b></span>}
      {open && d.ready && !d.failed && <span className="fd-a-cnt">Set by you <b>{c.mine}</b></span>}
      <Link className="fd-btn fd-sm" to="/alerts"><Icon name="bell" size={14} />Create an alert</Link>
      <button type="button" className="fd-btn fd-sm" aria-expanded={open} aria-controls="fd-alerts-body" onClick={onToggle}>{open ? "Hide" : "Show"}<span aria-hidden="true">{open ? " ▴" : " ▾"}</span></button>
      <div className="fd-m-more" ref={box}>
        <button type="button" className="fd-ib" aria-label="More for Alerts" aria-haspopup="menu" aria-expanded={m} onClick={() => setM(!m)}><Icon name="more" size={16} /></button>
        {m && <div className="fd-menu fd-m-menu" role="menu" onClick={() => setM(false)}>{menu}</div>}
      </div>
    </div>
  );
}

function Chip({ k }: { k: StateKey | null }) {
  if (!k) return <span className="fd-st">{"Not known"}</span>;
  return <span className="fd-st" style={{ ["--fd-dot" as string]: COLOUR[k] }}><i aria-hidden="true" />{WORD[k]}</span>;
}

function FiredList({ d }: { d: AlertsData }) {
  const [all, setAll] = useState(false);
  const rows = all ? d.list : d.list.slice(0, SHOWN);
  return (
    <div className="fd-ac" data-p="fired">
      <p className="fd-wsh">Triggered</p>
      {!d.ready ? <Waiting className="fd-wnone">Loading your alerts…</Waiting> : d.failed ? <p className="fd-wnone">Your triggered alerts could not be loaded. <RetryButton /></p> : d.list.length ? <>
        <ul className="fd-al">{rows.map((f) => (
          <li key={f.id}><Link to={f.link || "/alerts"}>
            <span className="fd-al-h"><span className="fd-tg">{f.tag}</span>{f.symbol && <b>{codeLabel(f.symbol, null)}</b>}<em className="fd-pill">{whenWord(f.at)}</em></span>
            <span className="fd-al-t">{f.body || f.title}</span></Link></li>))}</ul>
        {d.list.length > SHOWN && <button type="button" className="fd-more" aria-expanded={all} onClick={() => setAll(!all)}>{all ? "Show fewer ▴" : `Show all ${d.list.length} ▾`}</button>}
      </> : <p className="fd-wnone">No alert has triggered yet.</p>}
      {d.own === 0 && <p className="fd-wfine fd-a-none"><Icon name="bell" size={14} />None set by you yet. An alert can watch a price, a FinLit Prism score, a results date or a new filing.</p>}
      <div className="fd-ft"><Link to="/alerts">Open alerts →</Link></div>
    </div>
  );
}

function IndList({ i }: { i: Inds }) {
  const [all, setAll] = useState(false);
  const rows = all ? i.changed : i.changed.slice(0, SHOWN);
  return (
    <div className="fd-ac" data-p="inds">
      <p className="fd-wsh">{i.state === "ok" ? indsHead(i) : "Your industries"}</p>
      {i.state === "locked" ? <p className="fd-wnone">How your industries moved comes with FinLit Sector Pulse, on the Gold plan. <Link to="/plans">See plans</Link></p>
        : i.state === "loading" ? <Waiting className="fd-wnone">Loading your industries…</Waiting>
          : i.state === "failed" ? <p className="fd-wnone">Your industries could not be loaded. <RetryButton /></p>
            : i.state === "none" ? <p className="fd-wnone">Add shares with a quantity to see how their industries moved.</p>
              : !i.changed.length ? <p className="fd-wnone">None of your {i.n} industries changed state this week; each is where it was a week ago.</p> : <>
                <ul className="fd-ch">{rows.map((g) => (
                  <li key={g.row.slug}><Link to={`/sectors/${g.row.slug}`}>
                    <span className="fd-wn"><b>{g.row.name}</b><small>{i.total > 0 ? `${pct((g.value / i.total) * 100)} of your shares` : `${g.shares.length} of your shares`}</small></span>
                    <span className="fd-ch-s"><Chip k={g.was} /><span aria-hidden="true">→</span><span className="fd-sr">changed to</span><Chip k={g.key} /></span></Link></li>))}</ul>
                {i.changed.length > SHOWN && <button type="button" className="fd-more" aria-expanded={all} onClick={() => setAll(!all)}>{all ? "Show fewer ▴" : `Show all ${i.changed.length} ▾`}</button>}
              </>}
      {i.state !== "locked" && <div className="fd-ft"><Link to="/sectors">Sector Pulse: your industries →</Link></div>}
    </div>
  );
}

/** The one line when folded: each triggered alert's tag and company, and the industries line. Clicking it opens the section. */
export function AlertsFolded({ d, onOpen }: { d: AlertsData; onOpen: () => void }) {
  return (
    <button type="button" className="fd-a-sum" aria-expanded="false" aria-controls="fd-alerts-body" onClick={onOpen}>
      {d.list.length ? d.list.slice(0, 3).map((f) => <span key={f.id}><span className="fd-tg">{f.tag}</span>{f.symbol && <b>{codeLabel(f.symbol, null)}</b>}<small>{whenWord(f.at)}</small></span>)
        : <span><small>{!d.ready ? "Loading your alerts…" : d.failed ? "Your alerts could not be loaded" : "No alert has triggered yet"}</small></span>}
      {d.inds.state === "ok" && <span><span><b>{d.inds.changed.length}</b> of your {d.inds.n} industries changed state</span></span>}
    </button>
  );
}

/** The open section: two columns; on a phone the switch shows one. */
export function AlertsBody({ d }: { d: AlertsData }) {
  const [ph, setPh] = useState<AlertPanel>("fired");
  return (
    <div id="fd-alerts-body">
      <div className="fd-m-tabs fd-wsw" role="tablist" aria-label="Which part of Alerts">
        {([["fired", "Triggered"], ["inds", "Your industries"]] as const).map(([k, l]) => <button key={k} type="button" role="tab" aria-selected={ph === k} onClick={() => setPh(k)}>{l}</button>)}
      </div>
      <div className="fd-a2" data-ph={ph}><FiredList d={d} /><IndList i={d.inds} /></div>
    </div>
  );
}
