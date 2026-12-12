// Task #616 (dashboard packs of 8 Dec 2026, pack 00): everything around the cards. The greeting header (market status, the date line, Set up for,
// Compact / Detailed, Customise, the tour and Setup), Today in five figures, the sticky numbered section bar, the first-visit tour and the
// before-the-open strip. Each figure says where it is from and when; a figure that is not there yet says why. Describes; never advises.
import { useCallback, useEffect, useLayoutEffect, useRef, useState, type ReactNode } from "react";
import { useQuery } from "@tanstack/react-query";
import { Icon } from "../../../lib/icons";
import { apiGet } from "../../../lib/api";
import { useIndices } from "../../../lib/indices";
import { useFlows } from "../../../lib/flows";
import { inr } from "../../../lib/flowsMath";
import { useIpos } from "../../../lib/ipo";
import { useFeed, who } from "../../../lib/feed";
import type { WorldRow } from "../../../lib/worldRows";
import { useUniverse } from "../../../lib/screener";
import { MINUS, nf } from "../../../lib/format";
import { istToday } from "../../../lib/dashboard";
import { FD_BY, FD_PEOPLE, FD_PERSON_IDS, FD_TOUR, type FdId, type FdLayout, type FdPerson } from "../../../lib/fdLayout";

const sign = (v: number) => (v > 0 ? "+" : v < 0 ? MINUS : "");
const pct = (v: number | null | undefined) => (v == null ? MINUS : sign(v) + nf(Math.abs(v), 2) + "%");
const tone = (v: number | null | undefined) => (v == null || v === 0 ? "fd-fa" : v > 0 ? "fd-up" : "fd-dn");
const rupees = (v: number) => sign(v) + "₹" + Math.round(Math.abs(v)).toLocaleString("en-IN");
const crore = (v: number | null | undefined) => (v == null ? MINUS : sign(v) + inr(Math.abs(v)));
const WD = ["Sun", "Mon", "Tue", "Wed", "Thu", "Fri", "Sat"], MON = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
/** "Fri 4 Dec" for a YYYY-MM-DD date. */
export const shortDate = (iso: string | null | undefined) => { if (!iso) return ""; const d = new Date(iso.slice(0, 10) + "T00:00:00Z"); return `${WD[d.getUTCDay()]} ${d.getUTCDate()} ${MON[d.getUTCMonth()]}`; };

/** Scroll to a section without changing the address, so Back still leaves the dashboard. */
export function fdJump(id: FdId) {
  const el = document.getElementById("fd-" + id);
  if (!el) return false;
  el.scrollIntoView({ behavior: "smooth", block: "start" });
  el.classList.remove("fd-flash"); void el.offsetWidth; el.classList.add("fd-flash");
  return true;
}

/** The dashboard's own width, not the window's (the side menu takes part of it): "l" from 1150 px, "m" from 1040 px, "s" under that.
 *  Half sections sit side by side from "m" (a half is then 510 px or more, room for the widest card inside); Today in five figures is five across at "l", three under it. */
export function useFdSize(): [(el: HTMLElement | null) => void, "s" | "m" | "l"] {
  const [size, setSize] = useState<"s" | "m" | "l">("l");
  const ro = useRef<ResizeObserver | null>(null);
  const ref = useCallback((el: HTMLElement | null) => {
    ro.current?.disconnect(); ro.current = null;
    if (!el) return;
    const read = (w: number) => setSize(w >= 1150 ? "l" : w >= 1040 ? "m" : "s");
    read(el.getBoundingClientRect().width || 1200);
    if (typeof ResizeObserver === "undefined") return;
    ro.current = new ResizeObserver(([e]) => read(e.contentRect.width));
    ro.current.observe(el);
  }, []);
  useEffect(() => () => ro.current?.disconnect(), []);
  return [ref, size];
}

// ------------------------------------------------------------------------------------------------ the header
export function FdHead({ greeting, line, open, layout, onPerson, onDensity, onCustomise, onTour, setup, extra }: {
  greeting: string; line: string; open: boolean | null; layout: FdLayout; onPerson: (k: FdPerson) => void; onDensity: (d: FdLayout["density"]) => void;
  onCustomise: () => void; onTour: () => void; setup: ReactNode; extra?: ReactNode;
}) {
  return (
    <header className="fd-head">
      <div className="fd-head-t">
        <div className="fd-eb">Dashboard</div>
        <h1 className="ui-title fd-serif">{greeting}</h1>
        <p className="fd-sub">
          {open != null && <span className={"fd-live" + (open ? "" : " closed")}><i aria-hidden="true" />{open ? "Market open" : "Market closed"}</span>}
          <span>{line}</span>
        </p>
        <p className="fd-sub fd-sub2"><button type="button" className="fd-tourb" onClick={onTour}>Take the 30-second tour</button>{setup}</p>
      </div>
      <div className="fd-tools">
        {extra}
        <PersonPick value={layout.person} onPick={onPerson} />
        <div className="fd-seg" role="group" aria-label="View" id="fd-density">
          {(["compact", "detailed"] as const).map((d) => <button key={d} type="button" aria-pressed={layout.density === d} onClick={() => onDensity(d)}>{d === "compact" ? "Compact" : "Detailed"}</button>)}
        </div>
        <button type="button" className="fd-btn" id="fd-customise" onClick={onCustomise}><Icon name="sliders" size={16} />Customise</button>
      </div>
    </header>
  );
}

/** "Set up for <persona>": a menu of the six personas (and "My own layout" once the member changes anything by hand). */
export function PersonPick({ value, onPick }: { value: FdLayout["person"]; onPick: (k: FdPerson) => void }) {
  const [open, setOpen] = useState(false);
  const box = useRef<HTMLDivElement>(null), btn = useRef<HTMLButtonElement>(null);
  useEffect(() => {
    if (!open) return;
    const off = (e: MouseEvent) => { if (!box.current?.contains(e.target as Node)) setOpen(false); };
    const key = (e: KeyboardEvent) => { if (e.key === "Escape") { setOpen(false); btn.current?.focus(); } };
    document.addEventListener("mousedown", off); document.addEventListener("keydown", key);
    box.current?.querySelector<HTMLElement>("[aria-checked=true], [role=menuitemradio]")?.focus();
    return () => { document.removeEventListener("mousedown", off); document.removeEventListener("keydown", key); };
  }, [open]);
  return (
    <div className="fd-perw" ref={box}>
      <button ref={btn} type="button" className="fd-per" aria-haspopup="menu" aria-expanded={open} onClick={() => setOpen(!open)}>
        <Icon name="user" size={16} /><span><small>Set up for</small><b>{value === "own" ? "My own layout" : FD_PEOPLE[value].name}</b></span><Icon name="chevronDown" size={16} />
      </button>
      {open && <div className="fd-menu" role="menu" aria-label="Set up the dashboard for">
        {FD_PERSON_IDS.map((k) => (
          <button key={k} type="button" role="menuitemradio" aria-checked={value === k} onClick={() => { onPick(k); setOpen(false); btn.current?.focus(); }}>
            <b>{FD_PEOPLE[k].name}</b><small>{FD_PEOPLE[k].who}</small>
          </button>))}
        {value === "own" && <button type="button" role="menuitemradio" aria-checked disabled><b>My own layout</b><small>Your changes from Customise</small></button>}
      </div>}
    </div>
  );
}

// ------------------------------------------------------------------------------------------------ Today in five figures
/** A small line of the last closes, drawn in the tile's corner. */
function Spark({ v }: { v: number[] }) {
  if (v.length < 2) return null;
  const lo = Math.min(...v), hi = Math.max(...v), w = 64, h = 24, k = (hi - lo) || 1;
  const d = v.map((x, i) => `${i ? "L" : "M"}${((i / (v.length - 1)) * w).toFixed(1)},${(h - 2 - ((x - lo) / k) * (h - 4)).toFixed(1)}`).join("");
  return <svg className="fd-spark" viewBox={`0 0 ${w} ${h}`} aria-hidden="true"><path d={d} fill="none" stroke={v[v.length - 1] >= v[0] ? "var(--gain)" : "var(--loss)"} strokeWidth="1.6" strokeLinejoin="round" /></svg>;
}
/** Up and down bars of the last sessions' net flows. */
function Bars({ v }: { v: number[] }) {
  if (!v.length) return null;
  const mx = Math.max(...v.map(Math.abs)) || 1;
  return <svg className="fd-spark" viewBox="0 0 70 26" aria-hidden="true">{v.map((x, k) => { const h = Math.max(1.5, (Math.abs(x) / mx) * 11); return <rect key={k} x={k * 7 + 1} y={x >= 0 ? 13 - h : 13} width="5" height={h.toFixed(1)} rx="1" fill={x >= 0 ? "var(--gain)" : "var(--loss)"} />; })}<line x1="0" x2="70" y1="13" y2="13" stroke="var(--line)" /></svg>;
}
function Tile({ to, label, value, sub, art, hide, on }: { to: FdId; label: string; value: ReactNode; sub: ReactNode; art?: ReactNode; hide?: boolean; on: (id: FdId) => void }) {
  return (
    <button type="button" className="fd-bt" data-brief={to} onClick={() => on(to)} {...(hide ? { "data-p1-hide": "" } : {})} aria-label={undefined}>
      <span className="fd-blab">{label}</span><span className="fd-bv">{value}</span><span className="fd-bs">{sub}</span>{art}
    </button>
  );
}

type CloseRow = { d: string; c: number };
/** The index's daily closes (FinLit's own, /api/indices/{code}/history). */
export const useIndexCloses = (code: string) =>
  useQuery({ queryKey: ["index-closes", code], queryFn: () => apiGet<{ rows: CloseRow[] }>(`/api/indices/${encodeURIComponent(code)}/history`).then((r) => r.rows), staleTime: 600_000, retry: 1 });

/** Task #616 rework (11 Dec 2026): the money tile reads section 01's own figures and the alerts tile section 03's own count, so a tile and its
 *  section can never disagree (the live check found "−₹385, 1 of your 114 shares rose" beside section 01's −₹57,081, and "79 new" beside "0 new"). */
export type TileMoney = { today: number | null; todayPct: number | null; rose: number; shares: number; known: number; loading: boolean;
  /** task #616 rework 2: section 01's list that could not be loaded ("Your mutual funds could not be loaded"); the total waits for it */ missing?: string | null };
export type TileAlerts = { nNew: number; own: number; ready: boolean; failed?: boolean };
/** "52 of your 114 shares rose", with how many have no figure for the day when some are missing; the reason when nothing is known. */
export function moneySub(m: TileMoney): string {
  if (m.missing) return m.missing;
  if (!m.shares) return m.today != null ? "Your funds and ETFs" : "Add your investments to see this";
  if (!m.known) return m.loading ? "Loading prices…" : "No price for your shares yet";
  const base = `${m.rose} of your ${m.shares} ${m.shares === 1 ? "share" : "shares"} rose`;
  return m.known < m.shares ? `${base} · ${m.shares - m.known} without a figure today` : base;
}

export function FiveFigures({ money: m, alerts: al, follow, shown, onGo }: {
  /** section 01's total for today (shares, funds and ETFs) and its shares' count that rose */ money: TileMoney; /** section 03's "new" count and the alerts set */ alerts: TileAlerts;
  /** every symbol held or followed */ follow: string[];
  /** whether a section is on the page (a tile for a hidden section is left out) */ shown: (id: FdId) => boolean; onGo: (id: FdId) => void;
}) {
  const idx = useIndices(), f = useFlows().data, ipos = useIpos().data;
  const today = istToday();
  const res = useFeed("result", { symbols: follow, scoped: true, limit: 40, upcoming: true });
  const resAll = useFeed("result", { limit: 40, upcoming: true });
  const closes = useIndexCloses("NIF50").data;
  // 1. your money today: section 01's total row (shares, funds and ETFs), and how many of your shares rose
  const money = m.today != null ? <><span className={tone(m.today)}>{rupees(m.today)}</span> <em className={tone(m.today)}>{m.todayPct != null ? pct(m.todayPct) : ""}</em></> : MINUS;
  // 3. results today (yours first, then the whole market) and IPOs closing today
  const todayRes = (list: typeof res.data) => (list || []).filter((i) => i.date === today);
  const mineRes = todayRes(res.data), anyRes = mineRes.length ? mineRes : todayRes(resAll.data);
  const open = (ipos || []).filter((i) => i.status === "open"), closing = open.filter((i) => i.closeDate === today);
  // 4. the Nifty 50, its last closes and the day's breadth (from the index feed)
  const n50 = idx.data?.items?.find((r) => r.code === "NIF50");   // an answer without items is a blank tile, never a broken page
  const asOf = idx.data?.asOf ?? null;
  const last = (closes || []).slice(-22).map((r) => r.c);
  // 5. FII and DII on the latest day with a figure, and the last ten sessions of FII
  const l = f?.latest, run = f?.streaks?.fii, ten = (f?.days || []).slice(-10).map((d) => d.fii?.net ?? 0);
  return (
    <nav className="fd-brief" id="fd-brief" aria-label="Today in five figures">
      <span className="fd-bh">Today in five figures</span>
      {shown("money") && <Tile to="money" on={onGo} hide label="Your money today" value={money} sub={moneySub(m)} />}
      {shown("alerts") && <Tile to="alerts" on={onGo} label="Alerts" value={al.ready && !al.failed ? <><b>{al.nNew}</b> new</> : MINUS} sub={!al.ready ? "Loading…" : al.failed ? "Could not be loaded" : `${al.own} ${al.own === 1 ? "alert" : "alerts"} set`} />}
      {shown("news") && <Tile to="news" on={onGo} label="Results and IPO"
        value={anyRes.length ? <>{who(anyRes[0])} <em className="fd-hot">today</em></> : res.isLoading || resAll.isLoading ? MINUS : "No results today"}
        sub={closing.length ? <>IPO closing today: <b>{closing.length}</b></> : open.length ? <>IPO open now: <b>{open.length}</b></> : ipos ? "No IPO open now" : "Loading IPO…"} />}
      {shown("market") && <Tile to="market" on={onGo} label={`Nifty 50${asOf ? " · " + shortDate(asOf) : ""}`}
        value={n50?.close != null ? <>{nf(n50.close, 2)} <em className={tone(n50.changePct)}>{pct(n50.changePct)}</em></> : MINUS}
        sub={n50?.close != null ? <Breadth /> : idx.isLoading ? "Loading…" : "Not in today's index feed"} art={<Spark v={last} />} />}
      {shown("flows") && <Tile to="flows" on={onGo} label={`FII · DII${l ? " · " + shortDate(l.d) : ""}`}
        value={l ? <><span className={tone(l.fii.net)}>{crore(l.fii.net).replace(/ Cr$/, "")}</span> · <span className={tone(l.dii?.net)}>{crore(l.dii?.net)}</span></> : MINUS}
        sub={l ? (run && run.side !== "flat" && run.days ? `FII ${run.side === "buying" ? "bought" : "sold"} ${run.days} ${run.days === 1 ? "day" : "days running"}` : "₹ crore, net") : "Loads after each trading day"} art={<Bars v={ten} />} />}
    </nav>
  );
}
/** "but 2,775 fell, 2,443 rose": the day's breadth across listed companies with a price (from the company list's day moves). */
function Breadth() {
  const n50 = useIndices().data?.items?.find((r) => r.code === "NIF50");
  const v = useBreadthFromUniverse();
  if (!v) return <>Loading breadth…</>;
  const against = n50?.changePct != null && ((n50.changePct > 0 && v.dn > v.up) || (n50.changePct < 0 && v.up > v.dn));
  const fmt = (n: number) => n.toLocaleString("en-IN");
  return <>{against ? "but " : ""}{v.dn > v.up ? <><span className="fd-dn">{fmt(v.dn)} fell</span>, {fmt(v.up)} rose</> : <><span className="fd-up">{fmt(v.up)} rose</span>, {fmt(v.dn)} fell</>}</>;
}
function useBreadthFromUniverse(): { up: number; dn: number } | null {
  const rows = useUniverse().data?.rows;
  if (!rows?.length) return null;
  let up = 0, dn = 0;
  for (const r of rows) { if (r.change_pct == null || !(r.price ?? 0)) continue; if (r.change_pct > 0) up++; else if (r.change_pct < 0) dn++; }
  return { up, dn };
}

// ------------------------------------------------------------------------------------------------ the section bar
export function SectionBar({ list, only, onOnly }: { list: { id: FdId; n: number }[]; only: FdId | null; onOnly: (id: FdId | null) => void }) {
  const track = useRef<HTMLDivElement>(null);
  const [edge, setEdge] = useState({ l: false, r: false });
  const [here, setHere] = useState<FdId | null>(null);
  const arrows = useCallback(() => { const t = track.current; if (!t) return; setEdge({ l: t.scrollLeft > 4, r: t.scrollLeft + t.clientWidth < t.scrollWidth - 4 }); }, []);
  useLayoutEffect(() => { arrows(); }, [arrows, list.length, only]);
  useEffect(() => {
    const t = track.current; if (!t) return;
    t.addEventListener("scroll", arrows, { passive: true }); window.addEventListener("resize", arrows);
    const ro = typeof ResizeObserver === "undefined" ? null : new ResizeObserver(arrows); ro?.observe(t);   // the bar's width changes as the page settles (fonts, the side menu)
    return () => { t.removeEventListener("scroll", arrows); window.removeEventListener("resize", arrows); ro?.disconnect(); };
  }, [arrows]);
  // the section in view: the last section whose top has passed the bar
  useEffect(() => {
    if (only) { setHere(null); return; }
    let raf = 0;
    const spy = () => { cancelAnimationFrame(raf); raf = requestAnimationFrame(() => {
      const bar = document.getElementById("fd-sbar"); if (!bar) return;
      const top = bar.getBoundingClientRect().bottom + 52; let cur: FdId | null = null;
      for (const s of list) { const el = document.getElementById("fd-" + s.id); if (el && el.getBoundingClientRect().top <= top) cur = s.id; }
      setHere(cur);
    }); };
    spy(); window.addEventListener("scroll", spy, { passive: true });
    return () => { cancelAnimationFrame(raf); window.removeEventListener("scroll", spy); };
  }, [list, only]);
  // the active pill scrolls into view inside the bar (never the page)
  useEffect(() => {
    const t = track.current, id = only ?? here; if (!t || !id) return;
    const b = t.querySelector<HTMLElement>(`[data-sec="${id}"]`); if (!b) return;
    if (b.offsetLeft < t.scrollLeft || b.offsetLeft + b.offsetWidth > t.scrollLeft + t.clientWidth) t.scrollTo?.({ left: b.offsetLeft - 40, behavior: "smooth" });
  }, [here, only]);
  return (
    <nav className="fd-sbar" id="fd-sbar" aria-label="On this page">
      <div className={"fd-sbi" + (edge.l ? " fd-edl" : "") + (edge.r ? " fd-edr" : "")}>
        <button type="button" className="fd-sb-all" aria-pressed={!only} onClick={() => onOnly(null)}><Icon name="grid" size={16} />All sections</button>
        <span className="fd-dv" aria-hidden="true" />
        <button type="button" className="fd-sb-ar l" aria-label="Earlier sections" tabIndex={-1} onClick={() => track.current?.scrollBy?.({ left: -260, behavior: "smooth" })}>‹</button>
        <div className="fd-sbt" ref={track} role="group" aria-label="Show one section">
          {list.map((s) => (
            <button key={s.id} type="button" data-sec={s.id} aria-pressed={only === s.id} className={here === s.id ? "here" : undefined} aria-current={here === s.id ? "location" : undefined}
              onClick={() => onOnly(only === s.id ? null : s.id)}><span className="fd-sn">{s.n}</span>{FD_BY[s.id].short}</button>))}
        </div>
        <button type="button" className="fd-sb-ar r" aria-label="More sections" tabIndex={-1} onClick={() => track.current?.scrollBy?.({ left: 260, behavior: "smooth" })}>›</button>
        {only && <span className="fd-sbh">One section · <button type="button" className="fd-lk" onClick={() => onOnly(null)}>show all</button></span>}
      </div>
    </nav>
  );
}

// ------------------------------------------------------------------------------------------------ the tour
export function Tour({ onEnd }: { onEnd: () => void }) {
  const [i, setI] = useState(0);
  const [box, setBox] = useState<{ ring: DOMRect; top: number; left: number } | null>(null);
  const tip = useRef<HTMLDivElement>(null);
  const steps = FD_TOUR.filter((s) => typeof document === "undefined" || document.querySelector(s.at));
  const st = steps[Math.min(i, steps.length - 1)];
  const place = useCallback(() => {
    if (!st) return; const el = document.querySelector(st.at); if (!el) return;
    const r = el.getBoundingClientRect(), th = tip.current?.offsetHeight ?? 160, tw = tip.current?.offsetWidth ?? 320;
    const below = r.bottom + 14 + th < window.innerHeight;
    setBox({ ring: r, top: below ? r.bottom + 14 : Math.max(10, r.top - th - 14), left: Math.max(12, Math.min(window.innerWidth - tw - 12, r.left)) });
  }, [st]);
  useEffect(() => {
    if (!st) { onEnd(); return; }
    const el = document.querySelector(st.at);
    if (el) { const r = el.getBoundingClientRect(); if (r.top < 80 || r.bottom > window.innerHeight - 40) window.scrollTo({ top: window.scrollY + r.top - 140 }); }
    const t = requestAnimationFrame(() => { place(); tip.current?.querySelector<HTMLElement>("[data-tour=next]")?.focus({ preventScroll: true }); });
    window.addEventListener("scroll", place, true); window.addEventListener("resize", place);
    const again = window.setInterval(place, 400);   // cards still loading move the page under the ring
    return () => { cancelAnimationFrame(t); clearInterval(again); window.removeEventListener("scroll", place, true); window.removeEventListener("resize", place); };
  }, [st, place, onEnd]);
  useEffect(() => { const k = (e: KeyboardEvent) => { if (e.key === "Escape") onEnd(); }; document.addEventListener("keydown", k); return () => document.removeEventListener("keydown", k); }, [onEnd]);
  if (!st) return null;
  const last = i >= steps.length - 1;
  return (
    <div className="fd-tourw" data-testid="fd-tour">
      {box && <div className="fd-tr" style={{ left: box.ring.left - 6, top: box.ring.top - 6, width: box.ring.width + 12, height: box.ring.height + 12 }} />}
      <div className="fd-tt2" ref={tip} role="dialog" aria-modal="false" aria-labelledby="fd-tour-h" style={box ? { top: box.top, left: box.left } : { top: 120, left: 12 }}>
        <small>{i + 1} of {steps.length}</small><b id="fd-tour-h">{st.title}</b><p>{st.text}</p>
        <div className="fd-tb2">
          <button type="button" data-tour="skip" onClick={onEnd}>Skip the tour</button><span />
          {i > 0 && <button type="button" onClick={() => setI(i - 1)}>Back</button>}
          <button type="button" className="pri" data-tour="next" onClick={() => (last ? onEnd() : setI(i + 1))}>{last ? "Done" : "Next"}</button>
        </div>
      </div>
    </div>
  );
}

// ------------------------------------------------------------------------------------------------ before the open
/** Weekdays 6:00 to 9:15 a.m. India time: what moved overnight, from the Global markets data (each figure with its own date).
 *  GIFT Nifty waits for a data feed (pack 00 FINDINGS 6). */
export function PreOpen() {
  const rows = useQuery<{ rows: WorldRow[] }>({ queryKey: ["global-markets"], queryFn: () => apiGet("/api/global-markets"), staleTime: 300_000, retry: 1 }).data?.rows;
  const by = (k: string) => rows?.find((r) => r.key === k);
  const items: { group: string; key: string; name: string }[] = [
    { group: "US, last session", key: "nasdaq", name: "Nasdaq" }, { group: "", key: "dow", name: "Dow Jones" },
    { group: "Asia, this morning", key: "nikkei", name: "Nikkei" }, { group: "", key: "hangseng", name: "Hang Seng" },
    { group: "Commodities", key: "gold", name: "Gold" },
  ];
  const fx = by("usdinr");
  return (
    <div className="fd-pre" role="region" aria-label="Before the open">
      <span className="fd-pl"><b>Before the open</b><small>The market opens at 9:15</small></span>
      {items.map((x) => { const r = by(x.key); return (
        <span key={x.key} className="fd-pi" title={r?.asOf ? `${r.label} · ${shortDate(r.asOf)}` : r?.why ?? undefined}><small>{x.group || "\u00a0"}</small>
          <b>{x.name} <em className={tone(r?.d1)}>{r?.d1 == null ? (rows ? "no figure yet" : MINUS) : pct(r.d1)}</em></b></span>); })}
      <span className="fd-pi" title={fx?.asOf ? `FBIL · ${shortDate(fx.asOf)}` : undefined}><small>Currency</small><b>{fx?.last != null ? `₹${nf(fx.last, 2)} per $` : rows ? "no figure yet" : MINUS}</b></span>
      <span className="fd-pi fd-dev" title="GIFT Nifty is not on FinLit yet"><small>GIFT Nifty</small><b>needs a data feed</b></span>
    </div>
  );
}
