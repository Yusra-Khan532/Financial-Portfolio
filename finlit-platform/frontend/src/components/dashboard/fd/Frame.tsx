// Task #748 (dashboard developer pack of 16 Dec 2026, 01 §1): the top box, Today in five figures, the section bar and its All sections panel;
// before it, task #616 (dashboard packs of 8 Dec 2026, pack 00): everything around the cards. The greeting header (market status, the date line, Set up for,
// Compact / Detailed, Customise, the tour and Setup), Today in five figures, the sticky numbered section bar, the first-visit tour and the
// before-the-open strip. Each figure says where it is from and when; a figure that is not there yet says why. Describes; never advises.
import { useCallback, useEffect, useLayoutEffect, useRef, useState, type ReactNode } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { Icon } from "../../../lib/icons";
import { apiGet } from "../../../lib/api";
import { useIndexCloses as useIndexClosesShared } from "../../../lib/fdMarket";
import { isLive, useIndices } from "../../../lib/indices";
import { useFlows } from "../../../lib/flows";
import { inr } from "../../../lib/flowsMath";
import { useIpos } from "../../../lib/ipo";
import { feedKey, useFeed, who } from "../../../lib/feed";
import type { WorldRow } from "../../../lib/worldRows";
import { useUniverse } from "../../../lib/screener";
import { MINUS, nf } from "../../../lib/format";
import { istToday } from "../../../lib/dashboard";
import { FD_BY, FD_OWN_NAME, FD_PEOPLE, FD_PERSON_IDS, FD_TOUR, type FdId, type FdLayout, type FdPerson } from "../../../lib/fdLayout";
import { FdInfo } from "./Kit";
import { RetryButton, Waiting } from "../../LoadState";   // task #660 (01-1): a tile's waiting line says when it is slow and offers Retry, as the boxes do

const sign = (v: number) => (v > 0 ? "+" : v < 0 ? MINUS : "");
const pct = (v: number | null | undefined) => (v == null ? MINUS : sign(v) + nf(Math.abs(v), 2) + "%");
const tone = (v: number | null | undefined) => (v == null || v === 0 ? "fd-fa" : v > 0 ? "fd-up" : "fd-dn");
const rupees = (v: number) => sign(v) + "₹" + Math.round(Math.abs(v)).toLocaleString("en-IN");
const crore = (v: number | null | undefined) => (v == null ? MINUS : sign(v) + inr(Math.abs(v)));
const WD = ["Sun", "Mon", "Tue", "Wed", "Thu", "Fri", "Sat"], MON = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
/** "Fri 4 Dec" for a YYYY-MM-DD date. */
export const shortDate = (iso: string | null | undefined) => { if (!iso) return ""; const d = new Date(iso.slice(0, 10) + "T00:00:00Z"); return `${WD[d.getUTCDay()]} ${d.getUTCDate()} ${MON[d.getUTCMonth()]}`; };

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

// ------------------------------------------------------------------------------------------------ the top box (01 §1.3)
/** Task #748: the two-row top box. Row 1: the greeting and the market pill; Layout, Compact | Detailed and Customise in one group, all 34 px tall.
 *  Row 2, under a fine line: "Tue, 15 Dec · Live 10:25 IST · 114 shares · 7 funds · 4 ETFs · 2 followed" (numbers bold), the 30-second tour and the
 *  setup chip. On a phone the date and "followed" are dropped (fd.css). */
export function FdHead({ greeting, name, line, open, layout, onPerson, onDensity, onCustomise, onTour, setup }: {
  greeting: string; /** the member's first name: after the greeting on wide screens; a phone shows the greeting alone (pack 01 §1.3) */ name?: string | null; /** the parts of row 2, each `{ b, t }`: b in bold, then t */ line: { b?: string | number; t: string }[]; open: boolean | null; layout: FdLayout;
  onPerson: (k: FdPerson | "own") => void; onDensity: (d: FdLayout["density"]) => void; onCustomise: () => void; onTour: () => void; setup: ReactNode;
}) {
  return (
    <header className="fd-head" id="fd-head">
      <div className="fd-h-top">
        <div className="fd-h-title">
          <h1 className="ui-title fd-serif">{greeting}{name && <span className="fd-h-nm">, {name}</span>}</h1>
          {open != null && <span className={"fd-open" + (open ? "" : " closed")}><i aria-hidden="true" />{open ? "Market open" : "Market closed"}</span>}
        </div>
        <div className="fd-tools">
          <PersonPick value={layout.person} onPick={onPerson} />
          <div className="fd-seg fd-dens" role="group" aria-label="Density" id="fd-density">
            {(["compact", "detailed"] as const).map((d) => <button key={d} type="button" aria-pressed={layout.density === d} onClick={() => onDensity(d)}>{d === "compact" ? "Compact" : "Detailed"}</button>)}
          </div>
          <button type="button" className="fd-btn fd-cbtn" id="fd-customise" onClick={onCustomise} aria-label="Customise your dashboard"><Icon name="sliders" size={15} /><span>Customise</span></button>
        </div>
      </div>
      <div className="fd-h-sub">
        <p className="fd-h-line">{line.map((x, i) => <span key={i}>{x.b != null && <b>{typeof x.b === "number" ? x.b.toLocaleString("en-IN") : x.b}</b>}{x.b != null ? " " : ""}{x.t}</span>)}</p>
        <div className="fd-h-act">
          <button type="button" className="fd-tourb" onClick={onTour}><svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" aria-hidden="true"><circle cx="12" cy="12" r="9" /><path d="M10 8l6 4-6 4z" fill="currentColor" /></svg>30-second tour</button>
          {setup}
        </div>
      </div>
    </header>
  );
}

/** "Layout · My own layout ▾": the menu "Set up the dashboard for" with My own layout and the three presets (01 §5). */
export function PersonPick({ value, onPick }: { value: FdLayout["person"]; onPick: (k: FdPerson | "own") => void }) {
  const [open, setOpen] = useState(false);
  const box = useRef<HTMLDivElement>(null), btn = useRef<HTMLButtonElement>(null);
  useEffect(() => {
    if (!open) return;
    const off = (e: PointerEvent) => { if (!box.current?.contains(e.target as Node)) setOpen(false); };
    const key = (e: KeyboardEvent) => { if (e.key === "Escape") { setOpen(false); btn.current?.focus(); } };
    document.addEventListener("pointerdown", off); document.addEventListener("keydown", key);
    box.current?.querySelector<HTMLElement>("[aria-checked=true]")?.focus();
    return () => { document.removeEventListener("pointerdown", off); document.removeEventListener("keydown", key); };
  }, [open]);
  const opts: { k: FdPerson | "own"; name: string; who: string }[] = [{ k: "own", ...FD_OWN_NAME }, ...FD_PERSON_IDS.map((k) => ({ k, name: FD_PEOPLE[k].name, who: FD_PEOPLE[k].who }))];
  const cur = opts.find((o) => o.k === value) ?? opts[0];
  return (
    <div className="fd-perw" ref={box}>
      <button ref={btn} type="button" className="fd-per" aria-haspopup="menu" aria-expanded={open} onClick={() => setOpen(!open)}>
        <span className="fd-per-l">Layout</span><b>{cur.name}</b><Icon name="chevronDown" size={14} />
      </button>
      {open && <div className="fd-menu" role="menu" aria-label="Set up the dashboard for">
        <span className="fd-menu-g" aria-hidden="true">Set up the dashboard for</span>
        {opts.map((o) => (
          <button key={o.k} type="button" role="menuitemradio" aria-checked={value === o.k} onClick={() => { onPick(o.k); setOpen(false); btn.current?.focus(); }}>
            <span><b>{o.name}</b><small>{o.who}</small></span>{value === o.k && <span aria-hidden="true">✓</span>}
          </button>))}
      </div>}
    </div>
  );
}

// ------------------------------------------------------------------------------------------------ Today in five figures (01 §1.4)
/** A small line of the last closes and today's level. */
function Spark({ v }: { v: number[] }) {
  if (v.length < 2) return null;
  const lo = Math.min(...v), hi = Math.max(...v), w = 60, h = 18, k = (hi - lo) || 1;
  const d = v.map((x, i) => `${i ? "L" : "M"}${((i / (v.length - 1)) * w).toFixed(1)},${(h - 2 - ((x - lo) / k) * (h - 4)).toFixed(1)}`).join("");
  return <svg className="fd-mini" width={w} height={h} viewBox={`0 0 ${w} ${h}`} aria-hidden="true"><path d={d} fill="none" stroke="var(--green)" strokeWidth="1.6" strokeLinejoin="round" /></svg>;
}
/** The last sessions' FII net: blue up, red down, around a neutral line. */
function Bars({ v }: { v: number[] }) {
  if (!v.length) return null;
  const mx = Math.max(...v.map(Math.abs)) || 1;
  return <svg className="fd-mini" width="60" height="18" viewBox="0 0 60 18" aria-hidden="true"><line x1="0" x2="60" y1="9" y2="9" stroke="var(--neutral)" />
    {v.map((x, k) => { const h = Math.max(0.8, (Math.abs(x) / mx) * 8); return <rect key={k} x={k * 5} y={x >= 0 ? 9 - h : 9} width="3.4" height={h.toFixed(1)} fill={x >= 0 ? "var(--fii)" : "var(--red)"} />; })}</svg>;
}
function Tile({ to, label, value, sub, art, info, hide, on }: { to: FdId; label: string; value: ReactNode; sub: ReactNode; art?: ReactNode; info?: ReactNode; hide?: boolean; on: (id: FdId) => void }) {
  return (
    <div className="fd-bt" data-brief={to} {...(hide ? { "data-p1-hide": "" } : {})}>
      <button type="button" className="fd-bt-go" onClick={() => on(to)} aria-label={`${label}: go to ${FD_BY[to].title}`} />
      <span className="fd-blab"><span>{label}</span>{art}{info}</span><span className="fd-bv">{value}</span><span className="fd-bs">{sub}</span>
    </div>
  );
}

/** The index's daily closes (FinLit's own, /api/indices/{code}/history). */
export const useIndexCloses = (code: string) => useIndexClosesShared(code);   // task #748 rework: the chart's own query, asked once (lib/fdMarket)

/** The money tile reads section 01's own figures and the alerts tile section 02's own counts, so a tile and its section never disagree. */
export type TileMoney = { /** task #660 (W1): shares, funds or ETFs are still on their way, so no total is shown */ adding?: boolean; today: number | null; todayPct: number | null; rose: number; shares: number; known: number; loading: boolean; /** the total of every holding */ total?: number | null;
  /** the prices were asked for and did not come (a refusal, a server fault) */ failed?: boolean;
  /** the funds' NAV date ("14 Dec"), for the i */ navOn?: string | null;
  /** section 01's list that could not be loaded ("Your mutual funds could not be loaded"); the total waits for it */ missing?: string | null };
/** `month`: alert groups this month (one per stock and kind, U-18: the same count as section 02). */
export type TileAlerts = { /** task #660 (W7): the unread notices, the bell's and the Alerts page's own count */ unread: number; own: number; month: number; ready: boolean; failed?: boolean };
/** "43 of your 114 shares are up · total ₹2,03,16,326"; the reason when nothing is known. */
export function moneySub(m: TileMoney): string {
  if (m.missing) return m.missing;
  if (m.adding) return "Adding up…";
  if (!m.shares) return m.today != null ? "Your funds and ETFs" : "Add your investments to see this";
  if (!m.known) return m.loading ? "Loading prices…" : m.failed ? "Prices could not be loaded just now" : "No price for your shares yet";
  const base = `${m.rose} of your ${m.shares} ${m.shares === 1 ? "share is" : "shares are"} up`;
  if (m.today == null && m.total == null) return `${base} · add how many you hold to see the amount`;   // names only (23 Dec 2026): the amount stayed "–" with no reason
  const miss = m.known < m.shares ? ` · ${m.shares - m.known} without a figure today` : "";
  return base + miss + (m.total != null ? ` · total ${rupees(m.total).replace(/^\+/, "")}` : "");
}

/** How soon the results are asked for again after they could not be loaded. */
export const RESULTS_AGAIN_MS = 30_000;

export function FiveFigures({ money: m, alerts: al, follow, shown, onGo }: {
  money: TileMoney; alerts: TileAlerts; /** every symbol held or followed */ follow: string[];
  /** whether a section is on the page (a tile for a switched-off section is left out) */ shown: (id: FdId) => boolean; onGo: (id: FdId) => void;
}) {
  const idx = useIndices(), f = useFlows().data, ipos = useIpos().data;
  const today = istToday();
  const resMine = { symbols: follow, scoped: true, limit: 40, upcoming: true }, resAny = { limit: 40, upcoming: true };
  const res = useFeed("result", resMine);
  const resAll = useFeed("result", resAny);
  // task #660 (01-1): Retry asks again even while the first request still hangs (a refetch alone would wait on that request: there is no data yet)
  const qc = useQueryClient();
  const askResults = async () => { for (const o of [resMine, resAny]) await qc.cancelQueries({ queryKey: feedKey("result", o), exact: true }); await Promise.all([res.refetch(), resAll.refetch()]); };
  const closes = useIndexCloses("NIF50").data;
  const breadth = useBreadthFromUniverse();
  // 23 Dec 2026: a refused or failed answer read as "No results from your stocks today", and nothing asked again. Now the tile says it could not load them and
  // asks again by itself: after RESULTS_AGAIN_MS, or as long as the server said to wait (Retry-After) when that is longer.
  const resFailed = [res, resAll].filter((q) => q.isError && !q.data), failedAt = Math.max(0, ...resFailed.map((q) => q.errorUpdatedAt));
  const told = Math.max(0, ...resFailed.map((q) => (q.error as { body?: { retryAfter?: number } } | null)?.body?.retryAfter || 0)) * 1000;
  const askFailed = useRef(() => {});
  useEffect(() => { askFailed.current = () => resFailed.forEach((q) => void q.refetch()); });
  useEffect(() => {
    if (!failedAt) return;
    const t = window.setTimeout(() => askFailed.current(), Math.max(RESULTS_AGAIN_MS, told));
    return () => window.clearTimeout(t);
  }, [failedAt, told]);
  // 1. your money today: section 01's total row, and how many of your shares are up
  const money = m.today != null ? <><span className={tone(m.today)}>{rupees(m.today)}</span> <small className={tone(m.today)}>{m.todayPct != null ? pct(m.todayPct) : ""}</small></> : MINUS;
  // 2. the Nifty 50: live (or the close it shows), its last closes and the whole market's up and down counts
  const n50 = idx.data?.items?.find((r) => r.code === "NIF50");
  const asOf = n50?.date ?? idx.data?.asOf ?? null, live = isLive(idx.data, n50);   // task #748 rework: yesterday's close is never labelled live
  const last = [...(closes || []).slice(-20).map((r) => r.c), ...(n50?.close != null && live ? [n50.close] : [])];
  // task #660 (W6): the feed holds notices (a filing, a board meeting, a press release), not companies that reported, so the whole market's count says so
  // 4. results today (yours first, then the whole market) and IPOs closing today
  const todayRes = (list: typeof res.data) => (list || []).filter((i) => i.date === today);
  const mineRes = todayRes(res.data).filter((i, k, l) => l.findIndex((x) => (x.symbol || x.company) === (i.symbol || i.company)) === k), anyRes = todayRes(resAll.data);
  const open = (ipos || []).filter((i) => i.status === "open"), closing = open.filter((i) => i.closeDate === today);
  const resValue = mineRes.length ? `${mineRes.length} of your ${mineRes.length === 1 ? "companies reports" : "companies report"} today` : closing.length ? `IPO closing today: ${closing.length}`
    : open.length ? `IPO open now: ${open.length}` : anyRes.length ? `${anyRes.length} ${anyRes.length === 1 ? "notice" : "notices"} about results` : ipos && res.data && resAll.data ? "No results or IPO today" : MINUS;   // "none" only once every answer is in
  const resSub = !res.data ? (res.isError ? <span className="ls-note ls-failed" role="alert">Results could not be loaded just now. <RetryButton retry={askResults} status={false} /></span> : <Waiting as="span" retry={askResults}>Loading results…</Waiting>) : mineRes.length ? mineRes.slice(0, 2).map(who).join(" · ") + (mineRes.length > 2 ? ` · ${mineRes.length - 2} more` : "")
    : follow.length ? "No results from your stocks today" : anyRes.length ? `${anyRes.length} ${anyRes.length === 1 ? "notice" : "notices"} about results in the whole market` : "No results today";
  // 5. FII and DII on the latest day with a figure, how long each has bought or sold, and the last 12 sessions of FII
  const l = f?.latest, rf = f?.streaks?.fii, rd = f?.streaks?.dii, bars = (f?.days || []).slice(-12).map((d) => d.fii?.net ?? 0);
  const run = (r: typeof rf, who: string) => r && r.side !== "flat" && r.days ? `${who} ${r.side === "buying" ? "bought" : "sold"} for ${r.days} ${r.days === 1 ? "day" : "days"}` : null;
  const runs = [run(rf, "FII"), run(rd, "DII")].filter(Boolean).join(" · ").replace(/ · DII (bought|sold)/, (_m, v) => (rf?.side === rd?.side ? " · DII" : ` · DII ${v}`));
  return (
    <div className="fd-brief-w">
      <span className="fd-bh">Today in five figures</span>
      <nav className="fd-brief" id="fd-five" aria-label="Today in five figures">
        {shown("money") && <Tile to="money" on={onGo} hide label="Your money today" value={money} sub={m.adding && !m.missing ? <Waiting as="span">Adding up…</Waiting> : m.loading && moneySub(m) === "Loading prices…" ? <Waiting as="span">Loading prices…</Waiting> : moneySub(m)}
          info={<FdInfo about="Your money today" text={`Shares and ETFs at live prices; funds at the NAV of ${m.navOn ?? "their latest day"}.`} />} />}
        {shown("market") && <Tile to="market" on={onGo} label={live ? "Nifty 50 · live" : `Nifty 50${asOf ? " · close of " + dm(asOf) : ""}`} art={<Spark v={last} />}
          value={n50?.close != null ? <>{nf(n50.close, 2)} <small className={tone(n50.changePct)}>{pct(n50.changePct)}</small></> : MINUS}
          sub={breadth ? <>Whole market: {breadth.up.toLocaleString("en-IN")} up · {breadth.dn.toLocaleString("en-IN")} down</> : idx.isLoading ? <Waiting as="span" retry={() => idx.refetch()}>Loading…</Waiting> : "Not in today's index feed"} />}
        {shown("alerts") && <Tile to="alerts" on={onGo} label="Alerts" value={al.ready && !al.failed ? `${al.unread} unread` : MINUS}
          sub={!al.ready ? <Waiting as="span">Loading…</Waiting> : al.failed ? "Could not be loaded" : `${al.month} this month · ${al.own} set by you`} />}
        {shown("news") && <Tile to="news" on={onGo} label="Results and IPO" value={resValue} sub={resSub} />}
        {shown("flows") && <Tile to="flows" on={onGo} label={`FII · DII${l ? " · " + dm(l.d) : ""}`} art={<Bars v={bars} />}
          value={l ? <><span className={tone(l.fii.net)}>{crore(l.fii.net).replace(/ Cr$/, "")}</span> · <span className={tone(l.dii?.net)}>{crore(l.dii?.net).replace(/ Cr$/, "")}</span> <small className="fd-fa">Cr</small></> : MINUS}
          sub={l ? runs || "₹ crore, net" : "Loads after each trading day"} />}
      </nav>
    </div>
  );
}
const dm = (iso: string) => `${+iso.slice(8, 10)} ${MON[+iso.slice(5, 7) - 1]}`;
function useBreadthFromUniverse(): { up: number; dn: number } | null {
  const rows = useUniverse().data?.rows;
  if (!rows?.length) return null;
  let up = 0, dn = 0;
  for (const r of rows) { if (r.change_pct == null || !(r.price ?? 0)) continue; if (r.change_pct > 0.004) up++; else if (r.change_pct < -0.004) dn++; }
  return { up, dn };
}

// ------------------------------------------------------------------------------------------------ the section bar (01 §1.5)
/** Task #748: the sticky bar in its own card. "All sections" first (opens the panel of every section with its one-line summary, Fold all, Open all
 *  and Customise), then the numbered pills; a pill jumps to its section (opening it when folded). When the pills overflow: edge fades and round ‹ ›
 *  arrows (desktop). Scroll-spy marks the section in view and scrolls only the bar, never the page (U-07), from one rAF-throttled scroll handler. */
export function SectionBar({ list, onJump, onAll }: { list: { id: FdId; n: number }[]; onJump: (id: FdId) => void; onAll: () => void }) {
  const track = useRef<HTMLDivElement>(null);
  const [edge, setEdge] = useState({ l: false, r: false });
  const [here, setHere] = useState<FdId | null>(null);
  const arrows = useCallback(() => { const t = track.current; if (!t) return; setEdge({ l: t.scrollLeft > 4, r: t.scrollLeft + t.clientWidth < t.scrollWidth - 4 }); }, []);
  useLayoutEffect(() => { arrows(); }, [arrows, list.length]);
  useEffect(() => {
    const t = track.current; if (!t) return;
    t.addEventListener("scroll", arrows, { passive: true }); window.addEventListener("resize", arrows);
    const ro = typeof ResizeObserver === "undefined" ? null : new ResizeObserver(arrows); ro?.observe(t);
    return () => { t.removeEventListener("scroll", arrows); window.removeEventListener("resize", arrows); ro?.disconnect(); };
  }, [arrows]);
  useEffect(() => {
    let raf = 0;
    const spy = () => { if (raf) return; raf = requestAnimationFrame(() => {
      raf = 0;
      const bar = document.getElementById("fd-sbar"); if (!bar) return;
      bar.classList.toggle("stuck", bar.getBoundingClientRect().top <= (parseFloat(getComputedStyle(bar).top) || 0) + 1);   // the box lifts with a shadow once it sticks
      const top = bar.getBoundingClientRect().bottom + 52; let cur: FdId | null = null;
      for (const s of list) { const el = document.getElementById("fd-" + s.id); if (el && el.getBoundingClientRect().top <= top) cur = s.id; }
      setHere(cur);
    }); };
    spy(); window.addEventListener("scroll", spy, { passive: true });
    return () => { cancelAnimationFrame(raf); window.removeEventListener("scroll", spy); };
  }, [list]);
  // the active pill comes into view inside the bar: the bar's own scrollLeft, never scrollIntoView (which would move the page)
  useEffect(() => {
    const t = track.current; if (!t || !here) return;
    const b = t.querySelector<HTMLElement>(`[data-sec="${here}"]`); if (!b) return;
    if (b.offsetLeft < t.scrollLeft || b.offsetLeft + b.offsetWidth > t.scrollLeft + t.clientWidth) t.scrollTo?.({ left: Math.max(0, b.offsetLeft - 48), behavior: "smooth" });
  }, [here]);
  return (
    <nav className="fd-sbar" id="fd-sbar" aria-label="Sections on this page">
      <div className={"fd-navbox" + (edge.l ? " fl" : "") + (edge.r ? " fr" : "")}>
        <button type="button" className="fd-nvarr l" aria-label="Scroll sections left" tabIndex={-1} onClick={() => track.current?.scrollBy?.({ left: -260, behavior: "smooth" })}><Icon name="chevronLeft" size={16} /></button>
        <div className="fd-sbt" ref={track}>
          <button type="button" className="fd-sb-all" onClick={onAll} aria-haspopup="dialog"><Icon name="grid" size={14} />All sections</button>
          {list.map((s) => (
            <button key={s.id} type="button" data-sec={s.id} className={here === s.id ? "on" : undefined} aria-current={here === s.id ? "location" : undefined}
              onClick={() => onJump(s.id)}><span className="fd-sn">{s.n}</span>{FD_BY[s.id].short}</button>))}
        </div>
        <button type="button" className="fd-nvarr r" aria-label="Scroll sections right" tabIndex={-1} onClick={() => track.current?.scrollBy?.({ left: 260, behavior: "smooth" })}><Icon name="chevronRight" size={16} /></button>
      </div>
    </nav>
  );
}

/** The "All sections" panel (U-16): every section on the page with what it says right now, then Fold all, Open all and Customise. */
export function AllSections({ list, sums, onJump, onFoldAll, onCustomise }: { list: { id: FdId; n: number }[]; sums: Partial<Record<FdId, string>>;
  onJump: (id: FdId) => void; onFoldAll: (fold: boolean) => void; onCustomise: () => void }) {
  return (
    <div className="fd-allsec">
      <p className="fd-dl-i">Jump to a section. Each line is what it says right now.</p>
      {list.map((s) => (
        <button key={s.id} type="button" className="fd-jump" data-jump={s.id} onClick={() => onJump(s.id)} {...(s.n === list[0]?.n ? { "data-fd-first": "" } : {})}>
          <span className="fd-jn">{String(s.n).padStart(2, "0")}</span><span className="fd-jt"><b>{FD_BY[s.id].title}</b>{sums[s.id] && <small>{sums[s.id]}</small>}</span><span className="fd-jg" aria-hidden="true">›</span>
        </button>))}
      <div className="fd-allsec-f">
        <button type="button" className="fd-btn fd-sm" onClick={() => onFoldAll(true)}>Fold all</button>
        <button type="button" className="fd-btn fd-sm" onClick={() => onFoldAll(false)}>Open all</button>
        <button type="button" className="fd-btn fd-sm" onClick={onCustomise}>Customise <span aria-hidden="true">→</span></button>
      </div>
    </div>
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
    <div className="fd-tok fd-tourw" data-testid="fd-tour">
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
