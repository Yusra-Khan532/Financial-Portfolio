// Task #748 P3 (the Dashboard developer pack of 16 Dec, 01 spec §02): 02 Alerts is a summary bar (Results with profit up / down, Industry moves,
// Set by you, Newest), the filter All · Results · Industry moves · Set by you with Order: Biggest holding | Newest (remembered), a ranked list of
// 5 rows (phone 4; one row per stock and kind) with See all opening the side panel (search, groups by holding size or by day, each alert's detail
// with "← All alerts"), and the member's industries that changed state as a table. Folding is the section bar's chevron (P1).
// Before: Task #616 (pack 03): 03 Alerts. Folds to one line; opens by itself only when an alert arrived since the last look (the member's last visit to this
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
import { nseName } from "../../../lib/groupNames";
import { Icon } from "../../../lib/icons";
import { useCo } from "../../../lib/fdNames";
import { CoName } from "./CoName";   // task #748 (18 Dec): the company name first, the code on the small line
import { alertSummary, bucketOf, BUCKETS, fired, groupAlerts, indMove, isNew, KIND_TAG, orderGroups, quarterOf, rankLine, stateRead, whenWord, type AGroup, type AKind, type AOrder, type Fired } from "../../../lib/fdAlerts";
import { DrawerList, DrawerSearch, SeeAll, useFdDrawer } from "./Kit";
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

export type Held = { value: ReadonlyMap<string, number>; names: ReadonlyMap<string, { name: string | null; ind: string | null }> };
const MINUS = "−";
const rs = (v: number) => "₹" + Math.round(v).toLocaleString("en-IN");
const pc0 = (v: number) => `${v > 0 ? "+" : v < 0 ? MINUS : ""}${Math.abs(Math.round(v))}%`;
const tone = (v: number | null) => (v == null || v === 0 ? "fd-fa" : v > 0 ? "fd-up" : "fd-dn");
const ORDER_KEY = "fd748-alert-order";
const readOrder = (): AOrder => { try { return localStorage.getItem(ORDER_KEY) === "new" ? "new" : "held"; } catch { return "held"; } };

/** The header's tools: Create an alert, All alerts → and the menu (01 spec §2 table: "Create an alert · All alerts →"). */
export function AlertsTools({ menu }: { menu: ReactNode }) {
  const [m, setM] = useState(false), box = useRef<HTMLDivElement>(null);
  useEffect(() => { if (!m) return; const f = (e: MouseEvent) => { if (!box.current?.contains(e.target as Node)) setM(false); }; const k = (e: KeyboardEvent) => { if (e.key === "Escape") setM(false); };
    document.addEventListener("mousedown", f); document.addEventListener("keydown", k); return () => { document.removeEventListener("mousedown", f); document.removeEventListener("keydown", k); }; }, [m]);
  return (
    <div className="fd-m-tools fd-a-tools">
      <Link className="fd-btn fd-sm" to="/alerts"><Icon name="bell" size={14} />Create an alert</Link>
      <Link className="fd-hgo" to="/alerts">All alerts <span aria-hidden="true">→</span></Link>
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

const nameOf = (g: AGroup, h: Held) => (g.sym ? h.names.get(g.sym)?.name ?? null : null);
/** The panel row's small line: profit and revenue when the alert gives them, else its own line. */
const lineOf = (x: AGroup) => (x.profit != null ? `Profit ${pc0(x.profit)}${x.rev != null ? ` · revenue ${pc0(x.rev)}` : ""}` : panelLine(x));
const tagCls = (k: AKind) => "fd-tag fd-atag " + (k === "res" ? "a" : k === "ind" ? "b" : k === "mine" ? "g" : "");

/** The panel's one line for a group without profit figures: an industry move as "Now <state> · Rank n of N industries", else the alert's line. */
const panelLine = (x: AGroup) => { const mv = x.kind === "ind" ? indMove(x.items[0]) : null; return mv ? [mv.line, rankLine(mv)].filter(Boolean).join(" · ") : x.head; };

/** What happened: profit and revenue when the alert gives them (profit coloured by its sign), else the alert's own line; and its note. */
function What({ g }: { g: AGroup }) {
  const n = g.items.length;
  const mv = g.kind === "ind" ? indMove(g.items[0]) : null;
  const note = (g.kind === "res" ? `${quarterOf(g.at)}, year on year` : mv ? rankLine(mv) ?? KIND_TAG[g.kind] : KIND_TAG[g.kind]) + (n > 1 ? ` · ${n} alerts` : "");
  return (
    <span className="fd-aw">
      {g.profit != null || g.rev != null
        ? <b>{g.profit != null && <span className={tone(g.profit)}>Profit {pc0(g.profit)}</span>}{g.profit != null && g.rev != null && <span className="fd-fa"> · </span>}{g.rev != null && <span className="fd-fa">revenue {pc0(g.rev)}</span>}</b>
        : mv?.now ? <b className="fd-a1"><span className="fd-fa">Now</span> {mv.now}</b>
        : <b className="fd-a1">{mv?.line ?? g.head}</b>}
      <small>{note}</small>
    </span>
  );
}
function Hold({ g, h }: { g: AGroup; h: Held }) {
  const v = g.sym ? h.value.get(g.sym) : undefined;
  return v != null && v > 0 ? <span className="fd-ah"><b data-p1-hide="">{rs(v)}</b><small>you hold</small></span> : <span className="fd-ah fd-fa">{g.sym ? "Following" : MINUS}</span>;
}

/** One alert group's detail in the side panel, with "← All alerts". */
function Detail({ g, h, onBack }: { g: AGroup; h: Held; onBack: () => void }) {
  const name = nameOf(g, h);
  return (
    <div className="fd-adt">
      <button type="button" className="fd-btn fd-sm" onClick={onBack} data-fd-first=""><span aria-hidden="true">← </span>All alerts</button>
      <p className="fd-adt-h"><span className={tagCls(g.kind)}>{KIND_TAG[g.kind]}</span>{g.sym ? <span className="fd-nm"><CoName sym={g.sym} name={name} /></span> : <b>{g.head}</b>}</p>
      <ul className="fd-adt-l">{g.items.map((f) => (
        <li key={f.id}><span className="fd-fa">{whenWord(f.at)}</span><b>{f.title}</b>{f.body && <span>{f.body}</span>}{f.link && <Link to={f.link}>Open <span aria-hidden="true">→</span></Link>}</li>))}</ul>
      {g.sym && <Link className="fd-hgo" to={`/stocks/${encodeURIComponent(g.sym)}`}>Company report <span aria-hidden="true">→</span></Link>}
    </div>
  );
}

/** The side panel: every alert, searchable, in groups by holding size (Biggest holding) or by day (Newest); a row opens its detail. */
function AllAlerts({ groups, order, h, start }: { groups: AGroup[]; order: AOrder; h: Held; start?: string }) {
  const [sel, setSel] = useState<string | null>(start ?? null), co = useCo();
  const g = sel ? groups.find((x) => x.key === sel) : undefined;
  if (g) return <Detail g={g} h={h} onBack={() => setSel(null)} />;
  const rows = groups.map((x) => ({ key: x.key, group: order === "held" ? bucketOf(x.sym ? h.value.get(x.sym) : undefined) : whenWord(x.at),
    search: [x.sym, nameOf(x, h), x.sym ? co(x.sym, nameOf(x, h)).full : null, x.head, KIND_TAG[x.kind]].filter(Boolean).join(" "),
    node: <button type="button" className="fd-arow" onClick={() => setSel(x.key)}><span className={tagCls(x.kind)}>{KIND_TAG[x.kind]}</span>
      <span className="fd-an2">{x.sym ? <CoName sym={x.sym} name={nameOf(x, h)} line={lineOf(x)} /> : <><b>{x.head}</b><small>{lineOf(x)}</small></>}</span>
      <span className="fd-fa">{whenWord(x.at)}</span><span aria-hidden="true">›</span></button> }));
  if (order === "held") rows.sort((a, b) => BUCKETS.indexOf(a.group as (typeof BUCKETS)[number]) - BUCKETS.indexOf(b.group as (typeof BUCKETS)[number]));
  return <DrawerList rows={rows} placeholder="Search alerts by stock or what happened" noun="alerts" />;
}

const SHOW = 5;
/** Section 02: the summary bar, the filter and order, the ranked list (5 rows, phone 4) and See all, the industries table and the note. */
export function AlertsBody({ d, h }: { d: AlertsData; h: Held }) {
  const [f, setF] = useState<"all" | AKind>("all"), [order, setOrderS] = useState<AOrder>(readOrder);
  const setOrder = (o: AOrder) => { setOrderS(o); try { localStorage.setItem(ORDER_KEY, o); } catch { /* the choice still holds for this visit */ } };
  const drw = useFdDrawer();
  const groups = useMemo(() => orderGroups(groupAlerts(d.list), order, h.value), [d.list, order, h.value]);
  const s = alertSummary(groups, d.nNew);
  const n = { all: groups.length, res: s.res, ind: s.ind, mine: groups.filter((x) => x.kind === "mine").length };
  const list = f === "all" ? groups : groups.filter((x) => x.kind === f);
  const open = (start?: string) => drw.open({ title: "All alerts", body: <AllAlerts groups={list} order={order} h={h} start={start} /> });
  const resN = s.up + s.down, known = d.ready && !d.failed;
  const own = Math.max(d.own, n.mine);   // an alert the member removed may still have triggered; the cell never says fewer than the list shows
  return (
    <div id="fd-alerts-body">
      {/* task #616 rework 2 kept: never "0" before the alerts have arrived, and a failure says so */}
      {!known ? <div className="fd-sumbar fd-asum">{["Results", "Industry moves", "Set by you", "Newest"].map((k, i) => <div key={k} className={"fd-sumc" + (i ? "" : " fd-sumc1")}><span className="k">{k}</span><b>{MINUS}</b><small>{d.ready ? "Could not be loaded" : "Loading…"}</small></div>)}</div>
        : <div className="fd-sumbar fd-asum">
        <div className="fd-sumc fd-sumc1"><span className="k">Results</span><b>{s.res}</b>
          {resN > 0 ? <><span className="fd-udb" aria-hidden="true"><i className="u" style={{ width: `${(s.up / resN) * 100}%` }} /><i className="d" style={{ width: `${(s.down / resN) * 100}%` }} /></span>
            <small><span className="fd-up">{s.up} profit up</span> · <span className="fd-dn">{s.down} down</span></small></> : <small>{s.res ? "Profit change not in the alert" : "None this time"}</small>}</div>
        <div className="fd-sumc"><span className="k">Industry moves</span><b>{s.ind}</b><small>{s.ind ? "in industries you hold" : "none this month"}</small></div>
        <div className="fd-sumc"><span className="k">Set by you</span>{own ? <><b>{own}</b><small>{n.mine} triggered</small></> : <><b>0</b><small><Link to="/alerts">Create one</Link></small></>}</div>
        <div className="fd-sumc"><span className="k">Newest</span><b>{s.newest ? whenWord(s.newest) : MINUS}</b><small>{s.newest ? s.newestSub : "No alert has triggered yet"}</small></div>
      </div>}
      <div className="fd-tbar fd-abar">
        <div className="fd-seg fd-sm" role="group" aria-label="Which alerts">
          {([["all", "All"], ["res", "Results"], ["ind", "Industry moves"], ["mine", "Set by you"]] as const).map(([k, l]) => <button key={k} type="button" aria-pressed={f === k} onClick={() => setF(k)}>{l}{known ? ` · ${n[k]}` : ""}</button>)}
        </div>
        <span className="fd-aord"><span className="fd-fa">Order:</span>
          <span className="fd-seg fd-sm" role="group" aria-label="Order">{([["held", "Biggest holding"], ["new", "Newest"]] as const).map(([k, l]) => <button key={k} type="button" aria-pressed={order === k} onClick={() => setOrder(k)}>{l}</button>)}</span></span>
      </div>
      {!d.ready ? <Waiting className="fd-wnone">Loading your alerts…</Waiting> : d.failed ? <p className="fd-wnone">Your triggered alerts could not be loaded. <RetryButton /></p>
        : !list.length ? <p className="fd-empty fd-aempty"><Icon name="bell" size={16} />{f === "mine" ? "None set by you has triggered yet. An alert can watch a price, a Prism Fundamental score, a results date or a new filing." : "No alert has triggered yet."} {f === "mine" || !d.own ? <Link to="/alerts">Create one</Link> : null}</p> : <>
          <div className="fd-tbl fd-atb"><table aria-label="Your alerts">
            <thead><tr><th scope="col" className="l">Type</th><th scope="col" className="l">Stock</th><th scope="col" className="l">What happened</th><th scope="col" className="fd-hs">What you hold</th><th scope="col">Date</th><th scope="col"><span className="fd-sr">Open</span></th></tr></thead>
            <tbody>{list.slice(0, SHOW).map((g) => (
              <tr key={g.key} className="fd-clk" tabIndex={0} onClick={() => open(g.key)} onKeyDown={(e) => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); open(g.key); } }}>
                <td className="l"><span className={tagCls(g.kind)}>{KIND_TAG[g.kind]}</span></td>
                <td className="l"><span className="fd-nm">{g.sym ? <CoName sym={g.sym} name={nameOf(g, h)} /> : <b>{g.head}</b>}</span></td>
                <td className="l"><What g={g} /></td>
                <td className="fd-hs"><Hold g={g} h={h} /></td>
                <td className="fd-fa">{whenWord(g.at)}</td>
                <td aria-hidden="true" className="fd-fa">›</td></tr>))}</tbody></table></div>
          {list.length > SHOW && <div className="fd-morerow"><SeeAll label={`See all ${list.length} alerts`} onClick={() => open()} /><span className="fd-fa fd-amore">{list.length - SHOW} more · search and filter in the panel</span></div>}
        </>}
      <IndTable i={d.inds} />
      <p className="fd-wfine">Alerts describe reported numbers and past price moves. They are information, not investment advice.</p>
    </div>
  );
}

const READ = { up: ["fd-up", "▲ Improved"], down: ["fd-dn", "▼ Weakened"], mixed: ["fd-fa", "● Mixed"] } as const;
function IndRows({ rows, total }: { rows: YourGroup[]; total: number }) {
  return (
    <div className="fd-tbl fd-itb"><table aria-label="Your industries that changed state">
      <thead><tr><th scope="col" className="l">Industry</th><th scope="col">Your share</th><th scope="col" className="fd-hs">Last week</th><th scope="col" className="fd-hs fd-iar"><span className="fd-sr">to</span></th><th scope="col" className="fd-hs">This week</th><th scope="col" className="fd-hs">Read</th></tr></thead>
      <tbody>{rows.map((g) => { const r = READ[stateRead(g.was, g.key)]; return (
        <tr key={g.row.slug}>
          <td className="l"><Link to={`/sectors/${g.row.slug}`} className="fd-nm"><b>{nseName(g.row.name)}</b><span className="fd-ss fd-ichg"><Chip k={g.was} /> → <Chip k={g.key} /></span></Link></td>
          <td>{total > 0 ? pct((g.value / total) * 100) : MINUS}</td>
          <td className="fd-hs"><Chip k={g.was} /></td><td className="fd-hs fd-fa fd-iar" aria-hidden="true">→</td><td className="fd-hs"><Chip k={g.key} /></td>
          <td className={"fd-hs " + r[0]}>{r[1]}</td></tr>); })}</tbody></table></div>
  );
}

/** "Your industries that changed state · week to 11 Dec": sorted by the member's share, 4 rows and See all (the side panel). */
function IndTable({ i }: { i: Inds }) {
  const drw = useFdDrawer();
  const rows = useMemo(() => [...i.changed].sort((a, b) => b.value - a.value), [i.changed]);
  return (
    <>
      <div className="fd-lblrow"><span className="fd-lbl">Your industries that changed state{i.week ? ` · week to ${dm(i.week)}` : ""}</span>
        {i.state === "ok" && <span className="fd-fa fd-asub">{i.changed.length} of your {i.n} · % = share of your shares</span>}</div>
      {i.state === "locked" ? <p className="fd-wnone">How your industries moved comes with FinLit Sector Pulse, on the Gold plan. <Link to="/plans">See plans</Link></p>
        : i.state === "loading" ? <Waiting className="fd-wnone">Loading your industries…</Waiting>
          : i.state === "failed" ? <p className="fd-wnone">Your industries could not be loaded. <RetryButton /></p>
            : i.state === "none" ? <p className="fd-wnone">Add shares with a quantity to see how their industries moved.</p>
              : !rows.length ? <p className="fd-wnone">None of your {i.n} industries changed state this week; each is where it was a week ago.</p> : <>
                <IndRows rows={rows.slice(0, 4)} total={i.total} />
                {rows.length > 4 && <div className="fd-morerow"><SeeAll label={`See all ${rows.length} industries`} onClick={() => drw.open({ title: "Your industries that changed state", body: <DrawerSearch items={rows} noun="industries" placeholder="Search industries" text={(g) => `${g.row.name} ${g.row.sector ?? ""}`} group={(g) => READ[stateRead(g.was, g.key)][1].slice(2)} render={(xs) => <IndRows rows={xs} total={i.total} />} /> })} /><Link to="/sectors">Sector Pulse: your industries →</Link></div>}
              </>}
    </>
  );
}
