import { useFocusTrap } from "../lib/focusTrap";
import { DEMO } from "../lib/demo";
import { useEffect, useMemo, useRef, useState } from "react";
import { createPortal } from "react-dom";
import { Link } from "react-router";
import { Icon } from "../lib/icons";
import { useAuth } from "../lib/auth";
import { useUI } from "../lib/ui";
import type { SearchRow } from "../lib/api";
import { FilterNote, SearchFilters, useIndexFilter } from "./SearchFilters";
import { useUniverse } from "../lib/screener";
import { useWhatsApp, waBlocked } from "../lib/whatsapp";
import "../styles/whatsapp.css";
import { askBrowserPermission, browserPermission, useAlertLists, useAlerts, useCurrentValue, type Channel, type Created } from "../lib/alerts";
import { DEFAULT_FILING_KINDS, FILING_KINDS, GROUPS, LIVE_NOTE, METRICS, OP_LABEL, TIER_LABEL, describe, fixedTarget, fmtValue, isEvent, tierLocked, type Op } from "../lib/alertCatalog";
import { coTitle, subLine, titleOf } from "../lib/companyLabel";
import "../styles/alerts272.css";
import { newSince } from "../lib/nav";
import { capFirst } from "../lib/dots";

/** Search any listed company by name or ticker and pick one. */
export function StockPicker({ value, onChange, id }: { value: string; onChange: (symbol: string, name?: string) => void; id?: string }) {
  const [q, setQ] = useState(value), [open, setOpen] = useState(false), [sel, setSel] = useState(0);
  const box = useRef<HTMLDivElement>(null);
  const sf = useIndexFilter();
  useEffect(() => setQ(value), [value]);
  useEffect(() => { const h = (e: MouseEvent) => { if (!box.current?.contains(e.target as Node)) setOpen(false); }; document.addEventListener("mousedown", h); return () => document.removeEventListener("mousedown", h); }, []);
  const hits = useMemo<SearchRow[]>(() => (q.trim().toUpperCase() === value ? [] : sf.search(q, 7)), [q, sf.search, value]);   // name, symbol, BSE/NSE code or ISIN that pass the filter

  const pick = (r: SearchRow) => { onChange(r[0], r[1]); setQ(r[0]); setOpen(false); };
  return (
    <div className="alx-pick sf-host" ref={box}>
      <span className="alx-pi"><Icon name="search" /></span>
      <input id={id} value={q} placeholder="Search a company or ticker" autoComplete="off" role="combobox" aria-expanded={open && hits.length > 0} aria-controls={(id || "alx-st") + "-l"} aria-autocomplete="list"
        onChange={(e) => { setQ(e.target.value); setOpen(true); setSel(0); if (value) onChange(""); }} onFocus={() => setOpen(true)}
        onKeyDown={(e) => {
          if (e.key === "ArrowDown") { e.preventDefault(); setSel((s) => Math.min(s + 1, hits.length - 1)); }
          if (e.key === "ArrowUp") { e.preventDefault(); setSel((s) => Math.max(s - 1, 0)); }
          if (e.key === "Enter" && open && hits[sel]) { e.preventDefault(); pick(hits[sel]); }
          if (e.key === "Escape") setOpen(false);
        }} />
      <SearchFilters variant="panel" className="sf-inline" facets={sf.facets} value={sf.filter} onChange={sf.setFilter} count={sf.count} />
      {open && sf.on && !hits.length && q.trim() && q.trim().toUpperCase() !== value && <div className="alx-dd"><FilterNote filter={sf.filter} q={q.trim()} onChange={sf.setFilter} hidden={sf.hidden(q)} /></div>}
      {open && hits.length > 0 && (
        <ul id={(id || "alx-st") + "-l"} className="alx-dd" role="listbox">
          {hits.map((r, i) => <li key={r[0]} role="option" aria-selected={i === sel}><button type="button" className={i === sel ? "on" : ""} onMouseEnter={() => setSel(i)} onClick={() => pick(r)}><b title={coTitle({ symbol: r[0], name: r[1] })}>{titleOf({ symbol: r[0], name: r[1] })}</b><small>{subLine({ symbol: r[0], name: r[1] }, r[1])}</small></button></li>)}
        </ul>
      )}
    </div>
  );
}

/** list / kinds (task #272): "Applies to: A list" and the Discover kinds of "A filing Discover sorts as…". */
export type Preset = Partial<{ symbol: string; metric: string; op: Op; value: number; keyword: string; list: string; kinds: string[] }>;
const num = (s: string) => (s.trim() === "" || isNaN(Number(s)) ? null : Number(s));
// task #660 (07-g1): targets that cannot be zero or negative (a price, a size, a multiple, a number of days), and those that cannot be negative
const ABOVE_ZERO = new Set(["price", "market_cap", "q_revenue", "volume_x", "result_soon"]);
const NOT_NEGATIVE = new Set(["move_abs", "from_high52", "from_low52", "rsi14", "dividend_yield", "prism_final"]);
/** Why a typed target cannot be used, or null when it can. */
export function targetProblem(metric: string, v: number | null): string | null {
  if (v == null) return null;
  if (ABOVE_ZERO.has(metric) && v <= 0) return metric === "price" ? "Enter a price above ₹0." : metric === "result_soon" ? "Enter 1 day or more." : "Enter a value above 0.";
  if (NOT_NEGATIVE.has(metric) && v < 0) return "Enter 0 or more.";
  if ((metric === "rsi14" || metric === "prism_final") && v > 100) return "Enter a value from 0 to 100.";
  return null;
}

export function AlertComposer({ preset, onDone, compact }: { preset?: Preset; onDone?: (a: Created) => void; compact?: boolean }) {
  const { user } = useAuth();
  const { plan, toast, upgrade } = useUI();
  const { data: uni } = useUniverse(DEMO);   // the company list is only needed by the demo (no server to ask)
  const rows = uni?.rows;
  const { create, alerts, limit } = useAlerts(rows);
  const [symbol, setSymbol] = useState(preset?.symbol || "");
  const [metric, setMetric] = useState(preset?.metric || "price");
  const [op, setOp] = useState<Op>(preset?.op || "above");
  const [val, setVal] = useState(preset?.value != null ? String(preset.value) : "");
  const [kw, setKw] = useState(preset?.keyword || "");
  const [ch, setCh] = useState<Channel[]>(["app"]);   // no Email choice: alert emails are off (the owner, 19 Nov 2026; backend mailpolicy.py)
  const [repeat, setRepeat] = useState<"once" | "every">("once");
  const [note, setNote] = useState("");
  const [touched, setTouched] = useState(preset?.value != null);
  const [made, setMade] = useState<Created | null>(null);
  const [err, setErr] = useState<{ status?: string; detail: string; plan?: string } | null>(null);
  // task #272: "Applies to: One stock / A list", and the Discover kinds and "One summary a day" of a filing alert
  const [scope, setScope] = useState<"stock" | "list">(preset?.list ? "list" : "stock");
  const [listRef, setListRef] = useState(preset?.list || "");
  const [kinds, setKinds] = useState<string[]>(preset?.kinds || DEFAULT_FILING_KINDS);
  const [digest, setDigest] = useState(false);
  const { lists } = useAlertLists(scope === "list");
  const pickedList = lists.find((l) => l.ref === listRef) ?? null;
  useEffect(() => { if (scope === "list" && !pickedList && lists.length) setListRef(lists[0].ref); }, [scope, pickedList, lists]);
  const m = METRICS[metric];
  const locked = tierLocked(m.tier, plan), tierName = TIER_LABEL[m.tier];
  const used = alerts.filter((a) => a.status !== "done").length;
  const cur = useCurrentValue(scope === "list" ? "" : symbol, metric, rows), current = cur.value;
  const filing = metric === "discover_filing";

  // a new preset (a quick-alert tile, or "Set alert" from a stock page) replaces the form
  const key = JSON.stringify(preset || {});
  const first = useRef(key);
  useEffect(() => {
    if (first.current === key) return; first.current = key;
    setSymbol(preset?.symbol || symbol); setMetric(preset?.metric || "price"); setOp(preset?.op || METRICS[preset?.metric || "price"].ops[0]); setVal(preset?.value != null ? String(preset.value) : ""); setKw(preset?.keyword || ""); setTouched(preset?.value != null); setMade(null); setErr(null);
    setScope(preset?.list ? "list" : "stock"); if (preset?.list) setListRef(preset.list); setKinds(preset?.kinds || DEFAULT_FILING_KINDS); setDigest(false);
  }, [key]); // eslint-disable-line react-hooks/exhaustive-deps
  const pickScope = (s: "stock" | "list") => { setScope(s); setMade(null); setErr(null); if (s === "list") { setMetric("discover_filing"); setOp("event"); } };
  const flipKind = (k: string) => setKinds((x) => (x.includes(k) ? x.filter((y) => y !== k) : [...x, k]));

  const pickMetric = (k: string) => { setMetric(k); setOp(METRICS[k].ops[0]); setTouched(false); setVal(""); setMade(null); setErr(null); };
  // suggest a sensible target until the member types their own
  useEffect(() => {
    if (touched || isEvent(metric) && metric !== "result_soon") return;
    if (metric === "price") { if (current != null) setVal(String(Math.round(current * (op === "above" ? 1.05 : 0.95) * 100) / 100)); }
    else setVal(String(m.sample * (metric === "rsi14" && op === "above" ? 70 / 30 : 1)));
  }, [metric, op, current, touched]); // eslint-disable-line react-hooks/exhaustive-deps

  const { wa } = useWhatsApp();
  const waNo = waBlocked(wa);
  const toggle = async (c: Channel) => {
    if (c === "app") return;
    if (ch.includes(c)) { setCh(ch.filter((x) => x !== c)); return; }
    if (c === "whatsapp" && waNo) { toast(waNo + "."); return; }
    if (c === "browser") {
      const p = browserPermission();
      if (p === "unsupported") { toast("This browser cannot show notifications. In-app alerts still work."); return; }
      if (p === "denied") { toast("Notifications are blocked for this site. Allow them in the browser's site settings, then try again."); return; }
      if (p === "default" && (await askBrowserPermission()) !== "granted") { toast("Browser notifications were not allowed."); return; }
    }
    setCh([...ch, c]);
  };

  const fixed = fixedTarget(metric, op);
  const v = fixed ?? (isEvent(metric) ? (metric === "result_soon" ? num(val) : null) : num(val));
  const target = scope === "list" ? !!pickedList : !!symbol;
  const bad = fixed == null ? targetProblem(metric, v) : null;
  const ready = target && !locked && !bad && (filing ? kinds.length > 0 : metric === "news_keyword" ? kw.trim().length >= 2 : metric === "new_filing" ? true : v != null);
  // task #660 (07-g2): say why Create alert is off, next to the button (linked to it by aria-describedby); a wrong target is also said under the field
  const why = ready || locked ? null : !target ? (scope === "list" ? "Pick a list to create the alert." : "Pick a stock to create the alert.")
    : bad ? bad : filing ? "Pick at least one kind of filing." : metric === "news_keyword" ? "Type a word or phrase of 2 letters or more." : "Enter a target to create the alert.";
  const who = scope === "list" ? (pickedList?.label ?? "") : symbol;
  const sentence = who && ready ? `${who}: ${describe({ metric, op, value: v, keyword: kw.trim().toLowerCase(), kinds, digest })}` : null;

  const submit = (e: React.FormEvent) => {
    e.preventDefault(); if (!ready || create.isPending) return;
    setErr(null);
    if (!user) { upgrade("basic", "Alerts need a free account."); return; }
    create.mutate({ symbol: scope === "list" ? "" : symbol, metric, op, value: filing ? null : v, keyword: metric === "news_keyword" ? kw.trim() : undefined, channels: ch,
      repeat: filing ? "every" : repeat, note: note.trim() || undefined, ...(filing ? { kinds, digest } : {}), ...(scope === "list" ? { list: listRef } : {}) }, {
      onSuccess: (a) => { setMade(a); toast(scope === "list" ? `Alert created for ${pickedList?.label ?? "the list"}.` : `Alert created for ${symbol}.`); onDone?.(a); },
      onError: (x: unknown) => { const b = (x as { body?: { status?: string; detail?: string; plan?: string } })?.body; setErr({ status: b?.status, detail: b?.detail || "The alert could not be saved. Please try again.", plan: b?.plan }); },
    });
  };

  return (
    <form className={"alx-form" + (compact ? " is-compact" : "")} onSubmit={submit} noValidate>
      <div className="alx-row">
        <span className="alx-lbl" id="alx-applies">Applies to {newSince("2026-11-20") && <em className="alx-new">New</em>}</span>
        <div className="alx-seg" role="group" aria-labelledby="alx-applies">
          <button type="button" aria-pressed={scope === "stock"} onClick={() => pickScope("stock")}>One stock</button>
          <button type="button" aria-pressed={scope === "list"} onClick={() => pickScope("list")}>A list</button>
        </div>
      </div>
      {scope === "stock" ? (
        <div className="alx-row">
          <label htmlFor="alx-stock">Stock</label>
          <StockPicker id="alx-stock" value={symbol} onChange={(s) => { setSymbol(s); setMade(null); }} />
        </div>
      ) : (
        <div className="alx-row">
          <label htmlFor="alx-list">List</label>
          <select id="alx-list" value={listRef} onChange={(e) => { setListRef(e.target.value); setMade(null); }}>
            {!lists.length && <option value="">Loading your lists…</option>}
            {lists.map((l) => <option key={l.ref} value={l.ref}>{l.label} · {l.count} compan{l.count === 1 ? "y" : "ies"}</option>)}
          </select>
          <small className="alx-cur">The companies inside your funds and ETFs join this list when their portfolio pages show them.</small>
        </div>
      )}
      <div className="alx-2">
        <div className="alx-row">
          <label htmlFor="alx-metric">Metric</label>
          <select id="alx-metric" value={metric} onChange={(e) => pickMetric(e.target.value)} disabled={scope === "list"}>
            {scope === "list" ? <option value="discover_filing">{METRICS.discover_filing.label} (new)</option> : GROUPS.map((g) => (
              <optgroup key={g} label={g}>
                {Object.entries(METRICS).filter(([, x]) => x.group === g).map(([k, x]) => <option key={k} value={k}>{x.label}{k === "discover_filing" ? " (new)" : ""}{tierLocked(x.tier, plan) ? ` · ${capFirst(TIER_LABEL[x.tier])}` : ""}</option>)}
              </optgroup>
            ))}
          </select>
        </div>
        <div className="alx-row">
          <label htmlFor="alx-op">Condition</label>
          <select id="alx-op" value={op} onChange={(e) => { setOp(e.target.value as Op); setTouched(false); }} disabled={m.ops.length === 1}>
            {m.ops.map((o) => <option key={o} value={o}>{OP_LABEL(metric, o)}</option>)}
          </select>
        </div>
      </div>
      <p className="alx-hint">{m.hint}</p>
      {filing && (
        <div className="alx-kinds" role="group" aria-label="Kinds of filing">
          {FILING_KINDS.map((k) => <button key={k.k} type="button" aria-pressed={kinds.includes(k.k)} onClick={() => flipKind(k.k)}>{k.chip}</button>)}
          {!kinds.length && <small className="alx-cur">Pick at least one kind of filing.</small>}
        </div>
      )}

      {metric === "news_keyword" && (
        <div className="alx-row"><label htmlFor="alx-kw">Word or phrase</label><input id="alx-kw" value={kw} maxLength={40} placeholder={m.text} onChange={(e) => setKw(e.target.value)} /></div>
      )}
      {fixed != null && symbol && <p className="alx-cur">{current != null ? <>Currently <b>{fmtValue(metric, current)}</b></> : cur.state === "loading" ? "Reading the day's price band…" : "The day's price band is not available for this stock right now, so this alert cannot fire until it is."}</p>}
      {fixed == null && (!isEvent(metric) || metric === "result_soon") ? (
        <div className="alx-row">
          <label htmlFor="alx-val">{metric === "result_soon" ? "Days ahead" : "Target value"}{m.unit && m.unit !== "days" ? <> <span className="alx-u">({m.unit === "₹" ? "₹" : m.unit})</span></> : null}</label>
          <div className="alx-val">
            {m.unit === "₹" && <span className="alx-pre">₹</span>}
            <input id="alx-val" inputMode="decimal" value={val} placeholder={m.unit === "Cr" ? "e.g. 5,000" : "e.g. 30"} aria-invalid={!!bad || undefined} aria-describedby={bad ? "alx-val-why" : undefined}
              onChange={(e) => { setVal(e.target.value.replace(ABOVE_ZERO.has(metric) || NOT_NEGATIVE.has(metric) ? /[^0-9.]/g : /[^0-9.\-]/g, "")); setTouched(true); }} />
            {m.unit && m.unit !== "₹" && <span className="alx-suf">{m.unit}</span>}
          </div>
          {bad && <small className="alx-bad" id="alx-val-why" role="alert">{bad}</small>}
          {symbol && !isEvent(metric) && cur.state !== "none" && <small className="alx-cur" aria-live="polite">{current != null ? <>Currently <b>{fmtValue(metric, current)}</b></>
            : cur.state === "loading" ? "Reading the current value…" : cur.state === "error" ? "The current value could not be read just now. The alert still works." : "This stock has no current value for this metric yet."}</small>}
        </div>
      ) : null}

      <fieldset className="alx-notify">
        <legend>Notify via</legend>
        <label className="alx-ck is-on is-fixed"><input type="checkbox" checked readOnly disabled /><span><Icon name="bell" />In-app</span></label>
        <label className={"alx-ck" + (ch.includes("browser") ? " is-on" : "")}><input type="checkbox" checked={ch.includes("browser")} onChange={() => toggle("browser")} /><span><Icon name="activity" />Browser</span></label>
        {wa?.available && <label className={"alx-ck" + (ch.includes("whatsapp") ? " is-on" : "") + (waNo ? " is-soon" : "")} title={waNo ?? "Also send this alert to your WhatsApp"}>
          <input type="checkbox" checked={ch.includes("whatsapp")} disabled={!!waNo} onChange={() => toggle("whatsapp")} /><span><Icon name="chat" />WhatsApp{waNo && <em className="alx-why">{waNo}</em>}</span></label>}
        <label className="alx-ck is-soon" title="Coming with the FinLit app"><input type="checkbox" disabled /><span><Icon name="panel" />Mobile app<em>Soon</em></span></label>
      </fieldset>

      <div className="alx-2">
        {filing ? (
          <div className="alx-row">
            <span className="alx-lbl" id="alx-often">How often</span>
            <div className="alx-seg" role="group" aria-labelledby="alx-often">
              <button type="button" aria-pressed={!digest} onClick={() => setDigest(false)}>Each filing</button>
              <button type="button" aria-pressed={digest} onClick={() => setDigest(true)}>One summary a day</button>
            </div>
          </div>
        ) : (
          <div className="alx-row">
            <label htmlFor="alx-rep">How often</label>
            <select id="alx-rep" value={repeat} onChange={(e) => setRepeat(e.target.value as "once" | "every")}>
              <option value="once">Tell me once</option>
              <option value="every">{isEvent(metric) ? "Every time something new appears" : "Every time it crosses"}</option>
            </select>
          </div>
        )}
        <div className="alx-row"><label htmlFor="alx-note">Note to self <span className="alx-u">(optional)</span></label><input id="alx-note" value={note} maxLength={140} placeholder="e.g. Add to my portfolio" onChange={(e) => setNote(e.target.value)} /></div>
      </div>

      {sentence && <p className="alx-sentence" role="status"><Icon name="check" /><span>You will be told when <b>{sentence}</b></span></p>}
      <p className="alx-live"><Icon name="activity" /><span>{scope === "list"
        ? `A list alert counts as 1 of ${limit} however many companies the list holds. It is checked on weekday evenings, once the day's filings are in, like every alert that is not on price.`
        : filing ? "Checked on weekday evenings, once the day's filings are in." : m.live ? "Checked every few minutes while the market is open." : "Checked on weekday evenings, once the day's data is in."} Anything that fires lands in your notifications.</span></p>

      {locked && <div className="alx-warn" role="alert"><b>{m.label} alerts are part of {tierName}.</b> <button type="button" className="alx-link" onClick={() => upgrade(m.tier === "gold" ? "gold" : "silver", `${m.label} alerts are part of ${tierName}.`)}>See {tierName}</button></div>}
      {err && <div className="alx-warn" role="alert">{err.detail} {(err.status === "plan_required" || err.status === "plan_limit") && <button type="button" className="alx-link" onClick={() => upgrade((err.plan as "silver" | "gold") || "silver", err.detail)}>See plans</button>}</div>}
      {made && <div className="alx-ok" role="status"><b>Alert saved.</b> {made.alreadyMet ? <>It is already true right now ({fmtValue(made.metric, made.current)}), so you will hear when it next crosses.</> : "We will tell you when it fires."} <Link to="/alerts">View my alerts</Link></div>}

      <div className="alx-foot">
        <button className="btn primary" type="submit" disabled={!ready || create.isPending} aria-describedby={why ? "alx-why" : undefined}><Icon name="bell" /><span>{create.isPending ? "Saving…" : "Create alert"}</span></button>
        <span className="alx-count">{used} of {limit} alerts used</span>
        {why && <small className="alx-why" id="alx-why">{why}</small>}
      </div>
      <p className="alx-fine">{LIVE_NOTE}</p>
    </form>
  );
}

/** Task #660 (07-ab3): where focus goes when the form opens. With the stock already filled in, or on a touch screen, the sheet's heading takes it (a
 *  field would raise the phone keyboard over the form); otherwise the first field, so a keyboard user can type the stock straight away. */
export function focusSheet(box: HTMLElement | null, filled: boolean) {
  const touch = typeof matchMedia === "function" && matchMedia("(pointer: coarse)").matches;
  (filled || touch ? box?.querySelector<HTMLElement>(".alx-mh h2") : box?.querySelector<HTMLElement>("#alx-stock, select, input"))?.focus();
}

/** Dialog form used from stock pages and lists, so an alert is one click away wherever a company appears. */
export function AlertModal({ open, onClose, preset }: { open: boolean; onClose: () => void; preset?: Preset }) {
  const ref = useRef<HTMLDivElement>(null);
  useFocusTrap(ref, open);
  useEffect(() => {
    if (!open) return;
    const k = (e: KeyboardEvent) => e.key === "Escape" && onClose();
    addEventListener("keydown", k); const t = setTimeout(() => focusSheet(ref.current, !!preset?.symbol || !!preset?.list), 40);   // task #660 (07-ab3)
    const prev = document.body.style.overflow; document.body.style.overflow = "hidden";
    return () => { removeEventListener("keydown", k); clearTimeout(t); document.body.style.overflow = prev; };
  }, [open, onClose]); // eslint-disable-line react-hooks/exhaustive-deps
  if (!open) return null;
  // Portalled to <body>: a dialog must not live inside the hero/band that re-themes --s1/--s2 (that made it see-through).
  return createPortal(
    <>
      <div className="scrim" onClick={onClose} />
      <div className="alx-modal" role="dialog" aria-modal="true" aria-label="Create a new alert" ref={ref}>
        <div className="alx-mh"><h2 tabIndex={-1}><Icon name="bell" />Create new alert</h2><button className="alx-x" onClick={onClose} aria-label="Close">✕</button></div>
        <AlertComposer preset={preset} compact onDone={() => setTimeout(onClose, 1600)} />
      </div>
    </>,
    document.body,
  );
}

/** A small bell button that opens the form for one company. */
export function AlertButton({ symbol, className, label }: { symbol: string; className?: string; label?: string }) {
  const [open, setOpen] = useState(false);
  const { user } = useAuth();
  const { upgrade } = useUI();
  return (
    <>
      <button className={className || "alx-bell"} onClick={() => (user ? setOpen(true) : upgrade("basic", "Alerts need a free account."))} aria-label={label ? `${label} for ${symbol}` : `Create an alert for ${symbol}`} title="Create an alert">
        <Icon name="bell" />{label && <span>{label}</span>}
      </button>
      <AlertModal open={open} onClose={() => setOpen(false)} preset={{ symbol }} />
    </>
  );
}
