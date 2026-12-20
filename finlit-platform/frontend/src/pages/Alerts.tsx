import { useFeature } from "../lib/features";
import { BasketAlertsNote } from "../p1/baskets/BasketLog";
import { PageHeader } from "../components/PageHeader";
import { CoLogo } from "../components/CoLogo";
import { useEffect, useMemo, useRef, useState, type ReactNode } from "react";
import { createPortal } from "react-dom";
import { useFocusTrap } from "../lib/focusTrap";
import { Link, useSearchParams } from "react-router";
import { Icon } from "../lib/icons";
import { useAuth } from "../lib/auth";
import { useUI } from "../lib/ui";
import { useDocTitle } from "../lib/title";
import { DEMO } from "../lib/demo";
import { useUniverse } from "../lib/screener";
import { AlertComposer, focusSheet, type Preset } from "../components/AlertComposer";
import { Info } from "../components/Info";
import { WhatsAppAlerts } from "../components/WhatsAppAlerts";
import { RetryButton, Waiting } from "../components/LoadState";
import { demoCheck, demoNudge, demoReset, noticeLabels, timeAgo, useAlertLists, useAlerts, useNotices, type AlertRow, type Channel } from "../lib/alerts";
import { LIVE_NOTE, METRICS, TIER_LABEL, closeness, describe, fixedTarget, fmtValue, isEvent, tierLocked } from "../lib/alertCatalog";
import { codeText } from "../lib/companyLabel";
import { newSince } from "../lib/nav";

// task #660 (SW-2, Alerts part): a list that did not arrive says so, with Retry and the site status; never a 0 or "No alerts yet" in its place
export const STATUS_LINK = "See the site status";
function LoadErr({ children, retry }: { children: ReactNode; retry?: () => unknown }) {
  return <div className="formerr alx-err" role="alert">{children} <RetryButton retry={retry} status={false} /> <Link className="alx-stl" to="/status">{STATUS_LINK}</Link></div>;
}

const QUICK_ADDED = "2026-11-20";   // task #542 item 17: NEW for 14 days from the day added (lib/nav newSince)
// Task #272: two new ones first, marked New, from Discover's What changed: one alert on the member's companies (equity portfolio and every watchlist).
// task #660 (07-i): `i` is the tile's i text (what the alert watches and when it fires; describes, never advises)
const QUICK: { t: string; d: string; i: string; icon: string; p: Preset; added?: string }[] = [
  { t: "Order win at my companies", d: "Any company in my equity portfolio or watchlists files an order win", i: "Fires when a company in your equity portfolio or any watchlist files an order or contract win, as Discover sorts its filings. Checked on weekday evenings.", icon: "medal", p: { metric: "discover_filing", op: "event", list: "mine", kinds: ["order"] }, added: QUICK_ADDED },
  { t: "New capacity at my companies", d: "A new plant, line or capacity is filed", i: "Fires when a company you own or watch files a new plant, production line or added capacity, as Discover sorts its filings. Checked on weekday evenings.", icon: "factory", p: { metric: "discover_filing", op: "event", list: "mine", kinds: ["capacity"] }, added: QUICK_ADDED },
  { t: "Price target", d: "Tell me when the price reaches a level", i: "Fires when the last traded price crosses the level you set. Checked every few minutes while the market is open.", icon: "rupee", p: { metric: "price", op: "above" } },
  { t: "Big move in a day", d: "5% or more, up or down", i: "Fires when the price moves 5% or more from yesterday's close in one session, up or down.", icon: "activity", p: { metric: "move_abs", op: "above", value: 5 } },
  { t: "Volume spike", d: "3× the 20-day average", i: "Fires when the day's traded volume is 3 or more times its average of the last 20 days. It shows unusual trading, not which way the price went.", icon: "bars", p: { metric: "volume_x", op: "above", value: 3 } },
  { t: "Oversold (RSI below 30)", d: "Often a sign of heavy selling", i: "RSI (14) measures how fast the price has moved over the last 14 days, on a 0 to 100 scale. Below 30: the price has fallen fast in the last 14 days.", icon: "gauge", p: { metric: "rsi14", op: "below", value: 30 } },
  { t: "Overbought (RSI above 70)", d: "Often a sign of a stretched rally", i: "RSI (14) measures how fast the price has moved over the last 14 days, on a 0 to 100 scale. Above 70: the price has risen fast in the last 14 days.", icon: "gauge", p: { metric: "rsi14", op: "above", value: 70 } },
  { t: "Near the 52-week high", d: "Within 2% of the yearly peak", i: "Fires when the price is within 2% of its highest level of the last 52 weeks.", icon: "growth", p: { metric: "from_high52", op: "below", value: 2 } },
  { t: "Gets cheap", d: "P/E falls to 15 or lower", i: "Fires when the P/E (the price divided by the last year's earnings per share) falls to 15 or lower. It describes the price against earnings, not the company's quality.", icon: "percent", p: { metric: "pe", op: "below", value: 15 } },
  { t: "Results announced", d: "A results date within 7 days", i: "Fires when the company has a results date within the next 7 days.", icon: "calendar", p: { metric: "result_soon", op: "event", value: 7 } },
  { t: "Dividend or buyback news", d: "A headline mentions “dividend”", i: "Fires when a news headline or filing about the company mentions the word “dividend”. You can change the word in the form.", icon: "notes", p: { metric: "news_keyword", op: "event", keyword: "dividend" } },
  { t: "Promoter holding falls", d: "Down 1 point or more in a quarter", i: "Fires when the promoters' share of the company falls by 1 percentage point or more from one quarter to the next.", icon: "users", p: { metric: "promoter_chg", op: "below", value: -1 } },
  { t: "Profit milestone", d: "Quarterly net profit above a level", i: "Fires when the latest quarter's net profit is above the level you set, in ₹ crore.", icon: "coins", p: { metric: "q_net_profit", op: "above" } },
];
const QUICK_FIRST = 6;   // the two new ones and the first four of the twelve
const METRIC_ICON: Record<string, string> = { discover_filing: "medal", price: "rupee", move_abs: "activity", volume_x: "bars", rsi14: "gauge", from_high52: "growth", overall: "quality", prism_final: "quality", pe: "percent", result_soon: "calendar", news_keyword: "notes", promoter_chg: "users", q_net_profit: "coins" };
/** The channels an alert really uses: never email, which is off (the owner, 19 Nov 2026), even on an alert saved with it before. */
const shown = (chs: Channel[]) => chs.filter((c) => c !== "email");
const CH: Record<Channel, [string, string]> = { app: ["bell", "In-app"], email: ["mail", "Email"], browser: ["activity", "Browser"], whatsapp: ["chat", "WhatsApp"] };
const STATE = { active: ["Active", "ok"], paused: ["Paused", "mute"], done: ["Triggered", "gold"] } as const;
type Tab = "mine" | "fired";
type Filter = "all" | "active" | "paused" | "done";

function AlertCard({ a, onPatch, onRemove, listLabel }: { a: AlertRow; onPatch: (p: { status?: "active" | "paused"; value?: number }) => void; onRemove: () => void; listLabel?: string }) {
  const [edit, setEdit] = useState(false), [v, setV] = useState(String(a.value ?? "")), [sure, setSure] = useState(false);
  const pct = closeness(a), [label, tone] = STATE[a.status];
  const ev = isEvent(a.metric), fixed = fixedTarget(a.metric, a.op) != null;
  return (
    <article className={"card alx-c is-" + a.status}>
      <div className="alx-ch">
        {a.list ? <span className="alx-listname" title="A list alert: 1 alert for the whole list">{listLabel ?? "A list"}</span>
          : <Link className="alx-sym" to={`/stocks/${a.symbol}`}><CoLogo symbol={a.symbol} size={20} inline />{codeText(a.symbol)}</Link>}
        <span className={"alx-st " + tone}><i />{label}</span>
        <span className="alx-grow" />
        <span className="alx-chs" aria-label={"Notifies via " + shown(a.channels).map((c) => CH[c][1]).join(", ")}>{shown(a.channels).map((c) => <span key={c} title={CH[c][1]}><Icon name={CH[c][0]} /></span>)}</span>
      </div>
      <h3><span className="alx-ci"><Icon name={METRIC_ICON[a.metric] || "bell"} /></span>{describe(a)}</h3>
      {!ev && (
        <div className="alx-prog" aria-label={pct != null ? `${pct}% of the way to the trigger` : undefined}>
          <div className="alx-bar"><i style={{ width: `${pct ?? 0}%` }} /></div>
          <div className="alx-pl"><span>{a.lastValue != null ? <>Now <b>{fmtValue(a.metric, a.lastValue)}</b></> : "Waiting for the first check"}</span>{!fixed && <span>Target <b>{fmtValue(a.metric, a.value)}</b></span>}</div>
        </div>
      )}
      <p className="alx-meta">
        <span>Last checked: <b>{a.lastCheckedAt ? timeAgo(a.lastCheckedAt) : "not yet"}</b></span>
        <span>Repeat: <b>{a.repeat === "every" ? "Every time" : "Once"}</b> ({METRICS[a.metric]?.live ? "live check" : "daily check"})</span>
        {a.firedCount > 0 && a.lastFiredAt ? <span className="alx-fired">Fired {a.firedCount}× (last {timeAgo(a.lastFiredAt)})</span> : null}
      </p>
      {a.note && <p className="alx-note">“{a.note}”</p>}
      {/* task #283 PR D: the server's own words for an alert it converted to FinLit Prism, or paused (the two scores' scales differ) */}
      {a.pausedReason && a.status === "paused" && <p className="alx-conv" role="note">{a.pausedReason}</p>}
      {a.converted?.text && !a.pausedReason && <p className="alx-conv" role="note">{a.converted.text}</p>}
      <div className="alx-act">
        {edit && !ev ? (
          <form onSubmit={(e) => { e.preventDefault(); const n = Number(v); if (isFinite(n) && v.trim() !== "") { onPatch({ value: n }); setEdit(false); } }} className="alx-edit">
            <input aria-label="New target value" inputMode="decimal" value={v} onChange={(e) => setV(e.target.value.replace(/[^0-9.\-]/g, ""))} autoFocus />
            <button className="btn primary" type="submit">Save</button><button className="btn" type="button" onClick={() => setEdit(false)}>Cancel</button>
          </form>
        ) : (
          <>
            {a.status === "active" && <button className="btn" onClick={() => onPatch({ status: "paused" })}><Icon name="pause" /><span>Pause</span></button>}
            {a.status === "paused" && !a.retired && <button className="btn" onClick={() => onPatch({ status: "active" })}><Icon name="play" /><span>Resume</span></button>}
            {a.status === "done" && !a.retired && <button className="btn" onClick={() => onPatch({ status: "active" })}><Icon name="play" /><span>Set again</span></button>}
            {!ev && !fixed && !a.retired && <button className="btn" onClick={() => { setV(String(a.value ?? "")); setEdit(true); }}><Icon name="notes" /><span>Edit</span></button>}
            {sure ? <><button className="btn danger" onClick={onRemove}>Delete</button><button className="btn" onClick={() => setSure(false)}>Keep</button></> : <button className="btn alx-del" onClick={() => setSure(true)} aria-label={`Delete the ${a.list ? listLabel ?? "list" : a.symbol} alert`}><Icon name="trash" /><span aria-hidden="true">Delete</span></button>}
          </>
        )}
      </div>
    </article>
  );
}

/** The "Create alert" form, sliding in from the right. Closes with Esc, the ✕, a click outside, or shortly after an alert is saved. */
function AlertDrawer({ open, onClose, preset }: { open: boolean; onClose: () => void; preset: Preset }) {
  const ref = useRef<HTMLDivElement>(null);
  useFocusTrap(ref, open);
  useEffect(() => {
    if (!open) return;
    const k = (e: KeyboardEvent) => e.key === "Escape" && onClose();
    addEventListener("keydown", k); const t = setTimeout(() => focusSheet(ref.current, !!preset.symbol || !!preset.list), 60);   // task #660 (07-ab3)
    const prev = document.body.style.overflow; document.body.style.overflow = "hidden";
    return () => { removeEventListener("keydown", k); clearTimeout(t); document.body.style.overflow = prev; };
  }, [open, onClose]); // eslint-disable-line react-hooks/exhaustive-deps
  if (!open) return null;
  return createPortal(
    <>
      <div className="scrim" onClick={onClose} />
      <div className="alx-drawer" role="dialog" aria-modal="true" aria-label="Create alert" ref={ref}>
        <div className="alx-mh"><h2 tabIndex={-1}><Icon name="bell" />Create alert</h2><button className="alx-x" onClick={onClose} aria-label="Close">✕</button></div>
        <AlertComposer preset={preset} compact onDone={() => setTimeout(onClose, 1600)} />
      </div>
    </>,
    document.body,
  );
}

export function AlertsPage() {
  useDocTitle("Alerts", "Get told when a price, signal, score, ratio, result or filing crosses the line you set: in the app or in your browser.");
  const { user } = useAuth();
  const { plan, upgrade, toast } = useUI();
  const [params] = useSearchParams();
  const { data } = useUniverse(DEMO);   // the company list is only needed by the demo (no server to ask)
  const rows = data?.rows || [];
  const { alerts, limit, basketAlerts, loading, error, failed, refetch, patch, remove } = useAlerts(rows);
  const basketN = useFeature("p1_baskets_log") ? basketAlerts : 0;   // task #621 part F: a saved basket's alert counts as one of the plan's alerts
  const { items, unread, markRead, clear, ready: nReady, failed: nFailed, refetch: nRefetch } = useNotices();
  const { lists } = useAlertLists(alerts.some((a) => !!a.list));
  const listLabel = (ref?: string | null) => lists.find((l) => l.ref === ref)?.label;
  const [preset, setPreset] = useState<Preset>(() => {
    const sym = params.get("symbol"), metric = params.get("metric"), value = Number(params.get("value"));   // e.g. from the quarter results page: /alerts?symbol=DLF&metric=rev_profit_gap&value=15
    if (!sym) return {};
    return { symbol: sym.toUpperCase(), ...(metric && METRICS[metric] ? { metric, op: METRICS[metric].ops[0], ...(Number.isFinite(value) && params.get("value") ? { value } : {}) } : {}) };
  });
  const [tab, setTab] = useState<Tab>("mine"), [f, setF] = useState<Filter>("all"), [q, setQ] = useState(() => params.get("q") || "");   // task #660 (07-ab7): the report's "Alert set · N" opens the list filtered to its share
  const [drawer, setDrawer] = useState(() => !!params.get("symbol")), [allQuick, setAllQuick] = useState(false);
  const closeDrawer = useMemo(() => () => setDrawer(false), []);

  const counts = useMemo(() => ({ all: alerts.length, active: alerts.filter((a) => a.status === "active").length, paused: alerts.filter((a) => a.status === "paused").length, done: alerts.filter((a) => a.status === "done").length }), [alerts]);
  const week = items.filter((n) => Date.now() - new Date(n.createdAt).getTime() < 7 * 86_400_000).length;
  const shown = alerts.filter((a) => (f === "all" || a.status === f) && (!q.trim() || a.symbol.includes(q.trim().toUpperCase()) || a.label.toLowerCase().includes(q.trim().toLowerCase())));
  const used = counts.active + counts.paused + basketN;
  // task #660 (SW-2): counts are shown only once their list has arrived ("–" while it waits or after it failed, never a false 0)
  const aKnown = !loading && !failed, nKnown = nReady !== false && !nFailed;
  const n = (known: boolean, v: number) => (known ? v : <span className="alx-na" title="Not known yet">–</span>);
  const fail = (e: unknown) => toast((e as { body?: { detail?: string } })?.body?.detail || "That did not work. Please try again.");

  if (!user && !DEMO) {
    return (
      <div className="wrap alx">
        <PageHeader plan="free" title="Alerts" art="calendar" links={["/watchlist", "/holdings", "/results"]} description={<>Get told when a <b>price, signal, score, ratio, result or filing</b> crosses the line you set.</>} />
        <section className="card dw-empty"><span className="dw-ei"><Icon name="bell" /></span><b>Sign in to set alerts</b><p>Alerts are free to create. Free includes 3 at a time; the paid plans add every metric and many more alerts.</p><Link className="btn primary" to="/login?next=/alerts">Sign in or create an account</Link></section>
      </div>
    );
  }
  return (
    <div className="wrap alx">
      <PageHeader plan="free" title="Alerts" art="calendar" links={["/watchlist", "/holdings", "/results"]}
        description="Be told in the app or browser when a stock meets your price, technical, ratio, score or news rule."
        actions={<div className="alx-ha">
          <span className="alx-used" title={`${plan[0].toUpperCase() + plan.slice(1)} plan`}><b>{n(aKnown, used)}</b> / {limit} alerts used{basketN > 0 && <BasketAlertsNote n={basketN} />}{plan !== "gold" && aKnown && used >= limit - 1 && <button className="alx-link" onClick={() => upgrade(plan === "basic" ? "silver" : "gold", "More alerts")}>Get more</button>}</span>
          <button className="btn primary alx-new-btn" onClick={() => setDrawer(true)}><span aria-hidden="true">+</span> Create alert</button>
        </div>} />

      <div className="alx-k">
        <div className="card"><span className="alx-ki"><Icon name="bell" /></span><div><b>{n(aKnown, counts.active)}</b><span>Active alerts</span></div></div>
        <div className="card"><span className="alx-ki"><Icon name="activity" /></span><div><b>{n(nKnown, week)}</b><span>Triggered this week</span></div></div>
        <div className="card"><span className="alx-ki"><Icon name="mail" /></span><div><b className={unread ? "gold" : ""}>{n(nKnown, unread)}</b><span>Unread</span></div></div>
      </div>

      <WhatsAppAlerts />

      <div className="alx-main">
          <section className="card alx-list">
            <div className="alx-lh">
              <h2>{tab === "mine" ? "My alerts" : "Triggered alerts"}</h2>
              <div className="alx-tabs" role="tablist" aria-label="Alerts">
                <button role="tab" aria-selected={tab === "mine"} onClick={() => setTab("mine")}>My alerts {aKnown && <span>{alerts.length}</span>}</button>
                <button role="tab" aria-selected={tab === "fired"} onClick={() => setTab("fired")}>History {unread > 0 && <span className="hot">{unread} new</span>}</button>
              </div>
            </div>

            {tab === "mine" ? (
              <>
                <div className="alx-bar2">
                  <div className="alx-ft" role="group" aria-label="Status">{([["all", "All"], ["active", "Active"], ["paused", "Paused"], ["done", "Triggered"]] as const).map(([k, l]) => <button key={k} aria-pressed={f === k} onClick={() => setF(k)}>{l} {counts[k] > 0 && <small>({counts[k]})</small>}</button>)}</div>
                  <label className="alx-search"><Icon name="search" /><input aria-label="Search your alerts" placeholder="Search by stock or metric" value={q} onChange={(e) => setQ(e.target.value)} /></label>
                </div>
                {error && <LoadErr retry={refetch}>Your alerts could not be loaded.</LoadErr>}
                {loading && <><div className="skeleton" style={{ height: 120 }} /><Waiting className="muted alx-wait" role="status" retry={refetch}>Loading your alerts…</Waiting></>}
                {!loading && !error && alerts.length === 0 && <div className="dw-empty"><span className="dw-ei"><Icon name="bell" /></span><b>No alerts yet</b><p>Pick a quick alert below, or press <b>Create alert</b> to build your own. {LIVE_NOTE}</p></div>}
                <div className="alx-cards">
                  {shown.map((a) => <AlertCard key={a.id} a={a} listLabel={listLabel(a.list)} onPatch={(p) => patch.mutate({ id: a.id, ...p }, { onError: fail })} onRemove={() => remove.mutate(a.id, { onError: fail })} />)}
                </div>
                {alerts.length > 0 && !shown.length && <p className="muted" style={{ padding: 24, textAlign: "center" }}>No alerts match these filters.</p>}
              </>
            ) : (
              <>
                <div className="alx-bar2"><span className="muted">{!nKnown ? "" : items.length ? `${items.length} recent` : "Nothing has fired yet"}</span><span className="alx-grow" />
                  {unread > 0 && <button className="btn" onClick={() => markRead()}>Mark all read</button>}{items.length > 0 && <button className="btn" onClick={() => clear()}>Clear all</button>}</div>
                {nFailed && <LoadErr retry={nRefetch}>Your alert history could not be loaded.</LoadErr>}
                {!nKnown && !nFailed && <><div className="skeleton" style={{ height: 120 }} /><Waiting className="muted alx-wait" role="status" retry={nRefetch}>Loading the history…</Waiting></>}
                {nKnown && items.length === 0 && <div className="dw-empty"><span className="dw-ei"><Icon name="bell" /></span><b>All quiet</b><p>When an alert fires, it is kept here with the time and a link to the stock.</p></div>}
                <ul className="alx-hist">
                  {items.map((n) => (
                    <li key={n.id} className={n.read ? "" : "is-new"}>
                      <span className="alx-hd" aria-hidden="true" />
                      <div><b>{n.title}</b><p>{n.body}</p><small>{timeAgo(n.createdAt)}</small></div>
                      <div className="alx-hb">{n.link && <Link className="btn" to={n.link} onClick={() => markRead([n.id])}>{noticeLabels(n).action ?? "Open"} <Icon name="arrow" /></Link>}{!n.read && <button className="alx-link" onClick={() => markRead([n.id])}>Mark read</button>}</div>
                    </li>
                  ))}
                </ul>
              </>
            )}
          </section>

          <section className="card alx-quick" aria-label="Quick alerts">
            <div className="alx-qh"><div><h2>Quick alerts</h2><span className="muted">Set up common alerts in a single click. Two new ones work on whole lists, from Discover's What changed.</span></div>
              <button className="alx-link" aria-expanded={allQuick} onClick={() => setAllQuick((v) => !v)}>{allQuick ? "Show fewer" : `View all (${QUICK.length})`} <Icon name="arrow" /></button></div>
            <div className="alx-qg">
              {(allQuick ? QUICK : QUICK.slice(0, QUICK_FIRST)).map((x) => {
                const isNew = newSince(x.added);   // read at render, so a page left open still drops the tag on day 15
                const lock = tierLocked(METRICS[x.p.metric!].tier, plan);
                // task #660 (07-i): the i sits beside the tile's button (a button cannot hold another), in the tile's corner
                return <div key={x.t} className="alx-qw">
                  <button className={"alx-q" + (isNew ? " is-new" : "")} onClick={() => { setPreset(x.p.list ? { ...x.p } : { ...x.p, symbol: preset.symbol }); setDrawer(true); }}>
                    {isNew && <em className="alx-qn">New</em>}<span className="alx-qi"><Icon name={x.icon} /></span><span><b>{x.t}</b><small>{x.d}</small></span>{lock && <em>{TIER_LABEL[METRICS[x.p.metric!].tier]}</em>}
                  </button>
                  <span className="alx-qinfo"><Info g={{ key: "alx-q-" + x.p.metric, label: x.t, what: x.i }} /></span>
                </div>;
              })}
            </div>
            {!allQuick && <p className="alx-qnote">View all ({QUICK.length}): the {QUICK.length - 2} of today plus these two.</p>}
          </section>

          {DEMO && (
            <section className="card alx-demo">
              <div className="card-h"><h3><span className="ci"><Icon name="spark" /></span>Demo controls</h3><span className="s">Preview only</span></div>
              <p className="muted">On the live site a background job checks your alerts for you. Here you can trigger that check by hand to see what happens.</p>
              <div className="alx-act">
                <button className="btn primary" onClick={() => { demoNudge(rows); const n = demoCheck(rows); toast(n ? `${n} alert${n > 1 ? "s" : ""} fired. See the bell above.` : "Nothing crossed its target this time."); }}>Make my alerts fire</button>
                <button className="btn" onClick={() => { const n = demoCheck(rows); toast(n ? `${n} alert${n > 1 ? "s" : ""} fired.` : "Checked. Nothing crossed its target."); }}>Run a check</button>
                <button className="btn" onClick={() => { demoReset(); toast("Demo alerts cleared."); }}>Start over</button>
              </div>
            </section>
          )}
      </div>
      <AlertDrawer open={drawer} onClose={closeDrawer} preset={preset} />
    </div>
  );
}
