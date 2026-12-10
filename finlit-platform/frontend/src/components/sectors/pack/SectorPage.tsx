// Task #537 (dev pack 47 v4.4, README K5 and L7; markup K1–K6): the sector page and the industry page, /sectors/{slug}, in the pack's design system (the page
// wrapper carries .sx-new; styles/sectors-premium.css draws the markup below, its "K5" block and the "Task #537 sector page" block at its end).
//  - header.spx-sh: the facts line, the name, the state chip with how long, the box chip and the rank, the member's mark (signed in only), the select and Alert me,
//    one sentence on the state, the "both pages" reading and four figures (.spx-sk); the sector's industries (div.spx-indl.spx-indl-page, L3 up / L7);
//  - the page's own nav (.spx-snavw > nav.spx-snav), sticky, with the site header's fill once it sticks (4.3e);
//  - A year of {name}, Against other sectors / industries, Its stocks (filters, sub-industry, sorting, first 15) and Sub-industries (the K3 panel or the one line).
// Every figure is the server's: /api/sectors/{slug}, /year, /api/rotation/{slug}, the boards, /api/taxonomy/companies; nothing is typed in. A blank says why.
// Describes past prices; never advises. The words are the calmer ones (G7), the server's moments and notes included.
import { useEffect, useLayoutEffect, useMemo, useRef, useState, type ReactNode, type RefObject } from "react";
import { Link, useNavigate } from "react-router";
import { useQuery } from "@tanstack/react-query";
import { ApiError, apiGet, useSearchIndex, useSearchQuotes } from "../../../lib/api";
import { capBucket } from "../../../lib/capBuckets";
import { useAuth } from "../../../lib/auth";
import { usePortfolio } from "../../../lib/portfolio";
import { sharesBody } from "../../../lib/myInvest";
import { quoteMap } from "../../../lib/globalSearch";
import { prefs, usePrefs } from "../../../lib/prefs";
import { useClassifications } from "../../../lib/taxonomy";
import { BARS_MOVED, usePinnedHead } from "../../../lib/pinnedHead";
import { showQuery, useSectorBoard, type GroupRow, type IndustryPage, type RankedStock, type Show } from "../../../lib/sectors";
import type { IndustryYear } from "../../../lib/sectorExtra";
import type { RankPoint, RotationCard } from "../../../lib/rotation";
import type { StateKey } from "../../../lib/sectorHistory";
import { BOX, MEANING, WORD, howStrong, keyOf, short } from "../../../lib/pulsePack";
import { CAN_COME_NEXT, STATE_LEGEND } from "../../../lib/industryPack";
import { titleOf } from "../../../lib/companyLabel";
import { pct as weightPct } from "../../../lib/yourSectors";
import { CoLogo } from "../../CoLogo";
import { LockedBlock } from "../Parts";
import { BoxChip, SECTOR_KIND_WORD, StateChip, Tip, Wallet } from "./Common";
import { FewInds, LETTER, OneSub, PEER_ORDER, fewIn, type Few, QUARTER_ORDER, Rb, SIZE_ORDER, SubPanel, maxAbs, signedPct, subReading, useSort, type SortCol } from "./FullParts";
import { AlertBell } from "./SectorAlert";
import { ExtMark } from "../../../lib/icons";
import { afterDot, capFirst } from "../../../lib/dots";

// ------------------------------------------------------------------------------------------------ kinds, links and words
export type Kind = "sector" | "industry";
/** The address of a sector or industry page. The route is the same for both, so the kind rides along: ?show=sectors | ?show=industries (the app's own
 *  parameter since task #192; the page also reads the pack's ?kind=sector | ?kind=industry). A slug that is both (Realty, Power…) opens the kind asked for. */
export const pageLink = (slug: string, kind: Kind): string => `/sectors/${slug}?show=${kind === "sector" ? "sectors" : "industries"}`;
/** The kind an address asks for: ?show=sectors or ?kind=sector is a sector page; anything else (no parameter included) the industry page, as before. */
export const kindOf = (p: URLSearchParams): Kind => (p.get("show") === "sectors" || p.get("kind") === "sector" ? "sector" : "industry");

/** G7, the calmer words, applied to the text the server writes (moments, notes, box names). The definitions do not change, only the names. */
export function calm(s: string | null | undefined): string {
  return String(s ?? "")
    .replace(/\b(was |were )?[Ss]ol[d][ -]of[f] on (\d+) of (?:the last )?(\d+) (?:trading )?days\b/g, "$1below trend on $2 of the last $3 trading days")
    .replace(/\bDays [Ss]ol[d][ -]of[f]\b/g, "Days below trend")
    .replace(/(^|[.:!?]\s+)[Ss]ol[d][ -]of[f]\b/g, "$1Below trend").replace(/\b[Ss]ol[d][ -]of[f]\b/g, "below trend")
    .replace(/\b([Aa]) bounce after a cr[a]sh\b/g, "$1 bounce after a deep fall").replace(/\bafter a cr[a]sh\b/gi, "after a deep fall").replace(/\bcr[a]sh(es)?\b/gi, "deep fall")
    .replace(/\b([Aa])fter a sel[l]-of[f]/g, "$1fter a fall").replace(/\bsel[l]-of[f]s?\b/gi, "fall")
    .replace(/\bThe sel[l]ing is spreading\./g, "More are below trend this week.").replace(/\bbein[g] sold\b/g, "below trend")
    .replace(/\bBehind and slip[p]ing\b/g, "Behind and slowing").replace(/\bslip[p]ing\b/g, "slowing")
    .replace(/\bLead los[t] quickly\./g, "Lead faded quickly.").replace(/\bis slid[i]ng fast\b/g, "is losing ground fast")
    .replace(/\bcapitul[a]tion\b/gi, "deep fall").replace(/\bwash[o]ut\b/gi, "below trend").replace(/\b[Hh]eavil[y] sold\b/g, "well below trend");
}

const MON = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"], WD = ["Sun", "Mon", "Tue", "Wed", "Thu", "Fri", "Sat"];
const day = (iso: string, y = false) => { const p = iso.split("-"); return `${+p[2]} ${MON[+p[1] - 1]}${y ? " " + p[0] : ""}`; };
const longDay = (iso: string) => `${WD[new Date(iso + "T00:00:00Z").getUTCDay()]} ${day(iso, true)}`;
const pts = (v: number) => `${v > 0 ? "+" : v < 0 ? "−" : ""}${Math.abs(v).toFixed(1)}`;
const f1 = (v: number) => v.toFixed(1);
const plural = (n: number, one: string, many = one + "s") => `${n} ${n === 1 ? one : many}`;
/** The state's sentence after "{name} is …" (the pack's wording; "after a deep fall" says it in full). */
const DESC: Record<StateKey, string> = { ...MEANING, crash: "After a deep fall, most of its stocks turned up together." };
const WATCH: Record<StateKey, string> = {
  crash: "Whether the bounce holds and moves on to Rising together, or turns to Losing steam.", bouncing: "Whether the bounce holds and moves on to Rising together, or turns to Losing steam.",
  rising: "Fewer of its stocks rising: the first sign of Losing steam.", losing: "Whether it steadies, or most of its stocks fall below their trend.",
  sold_off: "Most of its stocks turning up together within a few days: that would be a bounce.", no_signal: "A broad move either way.",
};
const CYCLE: StateKey[] = ["sold_off", "bouncing", "rising", "losing"];
const BOX_INK: Record<string, string> = { good: "var(--ui-r49-good)", watch: "var(--ui-r49-watch)", info: "var(--ui-r49-info)", bad: "var(--ui-r49-bad)" };
const boxInk = (c: string | null | undefined) => (c && c !== "middle" && BOX[c as keyof typeof BOX] ? BOX_INK[BOX[c as keyof typeof BOX].tone] : "var(--spx-faint)");
const Q_WORD = ["", "Top quarter", "2nd quarter", "3rd quarter", "Bottom quarter"];
const peerCode = (p: string | null | undefined) => (!p ? "" : /leader/i.test(p) ? "Le" : /laggard/i.test(p) ? "La" : "In");

/** The words of the two kinds of page (L7). */
type Words = { kind: Kind; one: string; many: string; Avg: string; avg: string; others: string };
const wordsOf = (kind: Kind): Words => (kind === "industry"
  ? { kind, one: "industry", many: "industries", Avg: "Against the average group", avg: "the average industry group", others: "other industries" }
  : { kind, one: "sector", many: "sectors", Avg: "Against the average sector", avg: "the average sector", others: "other sectors" });

/** "Strong on both pages", "Weak on both pages" or "Mixed": Sector Pulse's state now against Sector Rotation's 6 months. */
export function bothPages(k: StateKey, corner: string | null | undefined, others: string): { tone: "good" | "bad" | "mixed"; b: string; t: string } {
  const up = k === "crash" || k === "bouncing" || k === "rising", dn = k === "losing" || k === "sold_off", ahead = /^ahead/.test(corner ?? "");
  if (up && ahead) return { tone: "good", b: "Strong on both pages", t: `turning up now, and ahead of ${others} over 6 months` };
  if (dn && !ahead) return { tone: "bad", b: "Weak on both pages", t: `${k === "losing" ? "losing steam" : "below trend"} now, and behind ${others} over 6 months` };
  if (up) return { tone: "mixed", b: "Mixed", t: `turning up now, but still behind ${others} over 6 months: early, and less proven` };
  if (dn) return { tone: "mixed", b: "Mixed", t: `ahead over 6 months, but ${k === "losing" ? "losing steam" : "below trend"} now` };
  return { tone: "mixed", b: "No clear signal", t: `no broad move on Sector Pulse; ${ahead ? "ahead" : "behind"} over 6 months on Sector Rotation` };
}

// ------------------------------------------------------------------------------------------------ the member's shares (signed in only)
export type Mine = { held: Set<string>; here: string[]; weight: number | null };
/** The member's shares (as Sector Pulse reads them) and which of them sit in this group; nothing at all when signed out. */
export function useMine(slug: string, show: Show): Mine {
  const { user } = useAuth();
  const holdings = usePortfolio().holdings;
  const book = useMemo(() => sharesBody(holdings).shares, [holdings]);
  const symbols = useMemo(() => {
    if (!user) return [] as string[];
    const left = new Set(book.map((x) => x.symbol));
    return [...new Set(holdings.filter((x) => x.owned !== false).map((x) => x.symbol.toUpperCase()))].filter((s) => left.has(s));
  }, [user, holdings, book]);
  const key = [...symbols].sort().join(",");
  const mem = useQuery<{ groups: Record<string, { slug: string }> }, ApiError>({ queryKey: ["sectors", "membership", key, show], queryFn: () => apiGet(`/api/sectors/membership?symbols=${encodeURIComponent(key)}` + showQuery(show, false)), enabled: symbols.length > 0, staleTime: 3_600_000, retry: false });
  const quotes = useSearchQuotes(symbols.length > 0);
  return useMemo(() => {
    const qm = quoteMap(quotes.data), qty = new Map(book.map((x) => [x.symbol, x.qty ?? 0]));
    const val = (s: string) => { const p = qm.get(s)?.price ?? null, q = qty.get(s) ?? 0; return p != null && q > 0 ? p * q : 0; };
    const here = symbols.filter((s) => mem.data?.groups[s]?.slug === slug);
    const tot = symbols.reduce((a, s) => a + val(s), 0), mine = here.reduce((a, s) => a + val(s), 0);
    return { held: new Set(symbols), here, weight: here.length && tot > 0 && here.every((s) => val(s) > 0) ? (mine / tot) * 100 : null };
  }, [symbols, book, quotes.data, mem.data, slug]);
}

// ------------------------------------------------------------------------------------------------ small hooks
/** A box's width, for charts drawn at their real size (960 until it is measured). */
function useWidth(ref: RefObject<HTMLElement | null>): number {
  const [w, setW] = useState(0);
  useLayoutEffect(() => {
    const el = ref.current;
    if (!el) return;
    const m = () => setW(Math.round(el.clientWidth));
    m();
    if (typeof ResizeObserver === "undefined") return;
    const ro = new ResizeObserver(m); ro.observe(el);
    return () => ro.disconnect();
  }, [ref]);
  return w || 960;
}
/** 4.3e: the page's nav has no fill at rest; once it sticks under the site header it takes the header's own colour, from the main column's edge to the
 *  window's edge and up to the header (the pack's .spx-stuck::before reads --spx-bt, --spx-bl, --spx-br, --spx-bbg). On a phone it does not stick. */
function useStuckBand(ref: RefObject<HTMLElement | null>) {
  useEffect(() => {
    const band = ref.current;
    if (!band || typeof window === "undefined") return;
    let raf = 0;
    const one = () => {
      raf = 0;
      const cs = getComputedStyle(band);
      if (cs.position !== "sticky" || !band.getClientRects().length) { if (band.classList.contains("spx-stuck")) { band.classList.remove("spx-stuck"); window.dispatchEvent(new Event(BARS_MOVED)); } return; }
      const r = band.getBoundingClientRect(), stuck = r.top <= (parseFloat(cs.top) || 0) + 0.5 && r.bottom > 0 && window.scrollY > 0;
      if (band.classList.contains("spx-stuck") !== stuck) { band.classList.toggle("spx-stuck", stuck); window.dispatchEvent(new Event(BARS_MOVED)); }
      if (!stuck) return;
      const hd = document.querySelector<HTMLElement>("header.top"), hs = hd ? getComputedStyle(hd) : null, hr = hd?.getBoundingClientRect();
      const main = band.closest(".shell-main") ?? band.closest(".wrap") ?? document.body, mr = main.getBoundingClientRect(), vw = document.documentElement.clientWidth, st = band.style;
      st.setProperty("--spx-bt", `${Math.max(0, Math.round(r.top - (hr && hs && hs.position !== "static" ? hr.bottom : 0)))}px`);
      st.setProperty("--spx-bl", `${Math.max(0, Math.round(r.left - Math.max(0, mr.left)))}px`);
      st.setProperty("--spx-br", `${Math.max(0, Math.round(vw - r.right))}px`);
      if (hs) { st.setProperty("--spx-bbg", hs.backgroundColor); st.setProperty("--spx-bsh", hs.boxShadow === "none" ? "0 0 0 transparent" : hs.boxShadow); }
    };
    const ask = () => { if (!raf) raf = requestAnimationFrame(one); };
    one();
    addEventListener("scroll", ask, { passive: true }); addEventListener("resize", ask);
    const mo = typeof MutationObserver !== "undefined" ? new MutationObserver(ask) : null;
    mo?.observe(document.documentElement, { attributes: true, attributeFilter: ["data-theme", "class"] });
    return () => { removeEventListener("scroll", ask); removeEventListener("resize", ask); mo?.disconnect(); if (raf) cancelAnimationFrame(raf); };
  }, [ref]);
}

// ------------------------------------------------------------------------------------------------ K1: the ticker card
type CardInfo = { tick: string; name: string; group: string; sub: string | null; r6: number | null; q: string | null; peer: string | null };
/** One shared card for every ticker on the page (data-sym): its short name, the group and sub-industry, the 6-month return, its quarter, its peer label
 *  and "Opens the company report ↗". It shows on hover and on keyboard focus; a tap on a phone just opens the report. */
function TickerCard({ info, root }: { info: Map<string, CardInfo>; root: RefObject<HTMLElement | null> }) {
  const [c, setC] = useState<{ sym: string; x: number; y: number } | null>(null);
  const box = useRef<HTMLDivElement>(null);
  useEffect(() => {
    const el = root.current;
    if (!el) return;
    const show = (t: EventTarget | null) => {
      const a = (t as HTMLElement | null)?.closest?.<HTMLElement>("[data-sym]");
      if (!a || !el.contains(a)) return;
      const r = a.getBoundingClientRect();
      setC({ sym: a.dataset.sym!, x: r.left, y: r.bottom });
    };
    const hide = (e: Event) => { const a = (e.target as HTMLElement | null)?.closest?.("[data-sym]"), to = (e as MouseEvent).relatedTarget as Node | null; if (a && !(to && a.contains(to))) setC(null); };
    const over = (e: Event) => show(e.target), gone = () => setC(null);
    el.addEventListener("mouseover", over); el.addEventListener("focusin", over); el.addEventListener("mouseout", hide); el.addEventListener("focusout", gone);
    addEventListener("scroll", gone, { passive: true });
    return () => { el.removeEventListener("mouseover", over); el.removeEventListener("focusin", over); el.removeEventListener("mouseout", hide); el.removeEventListener("focusout", gone); removeEventListener("scroll", gone); };
  }, [root]);
  useLayoutEffect(() => {
    const b = box.current;
    if (!b || !c) return;
    const w = b.offsetWidth, h = b.offsetHeight;
    let y = c.y + 8;
    if (y + h > innerHeight - 8) y = c.y - h - 40;
    b.style.left = `${Math.max(8, Math.min(innerWidth - w - 8, c.x))}px`; b.style.top = `${Math.max(8, y)}px`;
  }, [c]);
  const s = c ? info.get(c.sym) : undefined;
  return (
    <div ref={box} className="spx-hc" role="tooltip" id="spx-hc" hidden={!c}>
      {c && <><b>{s?.tick ?? c.sym.replace(/^\d+$/, "")}</b>{s?.name && <span className="spx-hc-n">{s.name}</span>}
        {s && <span className="spx-hc-r">{s.group}{s.sub ? ` · ${capFirst(s.sub)}` : ""}</span>}
        {s && s.r6 != null && <span className="spx-hc-f"><em className={s.r6 >= 0 ? "up" : "dn"}>{signedPct(s.r6)}</em> in 6 months{s.q ? ` · ${capFirst(s.q)}` : ""}{s.peer ? ` · ${capFirst(s.peer)}` : ""}</span>}
        <span className="spx-hc-go">Opens the company report<ExtMark /></span></>}
    </div>
  );
}
const shortCo = (n: string | null | undefined) => String(n ?? "").replace(/\s+(Limited|Ltd)\.?\s*$/i, "").trim();
/** K1: the ticker only, a link to its company report in a new tab (the card above carries the name). */
function StockLink({ s }: { s: RankedStock }) {
  return <Link to={`/stocks/${s.symbol}`} target="_blank" rel="noopener" className="spx-sym" data-sym={s.symbol} aria-describedby="spx-hc"><CoLogo symbol={s.symbol} name={s.name} size={20} inline /><b>{titleOf(s)}</b></Link>;
}

// ------------------------------------------------------------------------------------------------ the header
const DvBar = ({ v, max }: { v: number; max: number }) => { const w = Math.min(50, (Math.abs(v) / max) * 50); return <i className={v < 0 ? "dn" : "up"} style={v < 0 ? { right: "50%", width: `${f1(w)}%` } : { left: "50%", width: `${f1(w)}%` }} />; };
const moveText = (v: number | null | undefined, span: string) => (v ? `${v > 0 ? "▲" : "▼"}${Math.abs(v)} ${span}` : null);

export type PageProps = { p: IndustryPage; y: IndustryYear | undefined; yErr: boolean; rot: RotationCard | undefined; rotNote: string | null; kind: Kind; show: Show };

function Head({ p, rot, kind, show, mine, parent, inds }: { p: IndustryPage; rot: RotationCard | undefined; kind: Kind; show: Show; mine: Mine; parent: { slug: string; name: string } | null; inds: ReactNode }) {
  const W = wordsOf(kind), k = keyOf(p), name = short(p.name), cnt = p.stocks_counted, navigate = useNavigate();
  const board = useSectorBoard(show);
  const opts = useMemo(() => [...(board.data?.rows ?? [])].map((r) => ({ slug: r.slug, name: short(r.name) })).sort((a, b) => a.name.localeCompare(b.name)), [board.data]);
  const br = p.breadth ?? { above_9: null, above_20: null, above_50: null }, n = (v: number | null) => (v == null ? null : Math.round((v * cnt) / 100));
  const rising = n(br.above_20), shortN = n(br.above_9), longN = n(br.above_50);
  const weeks = p.since ? Math.max(1, Math.round((Date.parse(p.date + "T00:00:00Z") - Date.parse(p.since + "T00:00:00Z")) / 6048e5)) : null;
  const both = bothPages(k, rot?.corner, W.others), corner = rot?.corner && rot.corner !== "middle" ? rot.corner : null;
  const hi = p.index_vs_52w_high, inds2 = p.industries?.length ?? 0;
  // the industries' weekly Sector Rotation alerts ("Add to watch", an industry page's own since task #192) stay beside Alert me
  const { user } = useAuth(), watch = usePrefs().sectorWatch, on = watch.includes(p.slug);
  return (
    <header className="spx-sh card">
      <div className="spx-sh-top"><div className="spx-sh-id">
        <p className="spx-sh-k">{kind === "industry"
          ? <>NSE industry{p.sector && <> · In {parent ? <Link to={pageLink(parent.slug, "sector")}>{parent.name}</Link> : p.sector}</>}{inds2 > 1 && ` · ${capFirst(inds2)} NSE industries read together`}</>
          : `NSE sector · ${capFirst(plural(inds2, "industry", "industries"))}`} · {cnt} counted stocks · Data to <time dateTime={p.date}>{longDay(p.date)}</time></p>
        <h1 className="ui-title">{name}</h1>
        <div className="spx-sh-chips">
          <StateChip k={k} help />{weeks != null && p.since && <span className="spx-sh-m">for {plural(weeks, "week")}, since {day(p.since)}</span>}
          <i className="spx-sh-sep" aria-hidden="true" />
          {corner ? <><BoxChip corner={corner} help />{rot?.rank != null && <span className="spx-sh-m">rank <b>{rot.rank}</b> of {rot.ranked}</span>}</> : <span className="spx-sh-m">{rot ? "No box yet" : "Not ranked on Sector Rotation yet"}</span>}
          {mine.here.length > 0 && <><i className="spx-sh-sep" aria-hidden="true" /><span className="spx-sh-mine"><Wallet />{mine.weight != null ? `${weightPct(mine.weight)} of your portfolio · ${capFirst(plural(mine.here.length, "share"))}` : `${mine.here.length} of your shares`}</span></>}
        </div>
      </div>
        <div className="spx-sh-act">
          <label className="spx-sh-sel"><span>{kind === "industry" ? "Industry" : "Sector"}</span>
            <select aria-label={kind === "industry" ? "Choose an industry" : "Choose a sector"} value={p.slug} onChange={(e) => navigate(pageLink(e.target.value, kind))}>
              {!opts.some((o) => o.slug === p.slug) && <option value={p.slug}>{name}</option>}
              {opts.map((o) => <option key={o.slug} value={o.slug}>{o.name}</option>)}
            </select></label>
          <AlertBell slug={p.slug} name={name} />
          {kind === "industry" && (user
            ? <button type="button" className="spx-sh-btn" aria-pressed={on} onClick={() => prefs.set({ sectorWatch: on ? watch.filter((s) => s !== p.slug) : [...watch, p.slug] })} title={on ? "You get this industry's weekly Sector Rotation alerts" : "Get this industry's weekly Sector Rotation alerts: when it changes box, or climbs or falls 5 places"}>{on ? "Watching ✓" : "Add to watch"}</button>
            : <Link to={`/login?next=${encodeURIComponent(pageLink(p.slug, "industry"))}`} className="spx-sh-btn">Add to watch</Link>)}
        </div></div>
      <p className="spx-sh-lead"><b>{name} {k === "no_signal" ? "has no clear signal" : `is ${WORD[k].toLowerCase()}`}.</b> {DESC[k]}</p>
      <p className={`spx-both spx-both-${both.tone} spx-sh-both`}><i aria-hidden="true" /><b>{both.b}:</b> {both.t}.</p>
      <div className="spx-sk">
        <div className="spx-sk-t"><span className="spx-sk-k">Stocks rising now</span>
          {rising != null ? <><b>{rising}<small> of {cnt}</small></b><span className="spx-sk-s">above their medium trend</span>
            <span className="spx-sk-tr" role="img" aria-label={`Short trend ${shortN ?? "–"}, medium ${rising}, longer ${longN ?? "–"} of ${cnt}`}>{([["Short", shortN], ["Medium", rising], ["Longer", longN]] as [string, number | null][]).map(([t, v]) => <span key={t}><em>{t}</em><i><s style={{ width: `${v == null ? 0 : Math.round((v / Math.max(1, cnt)) * 100)}%` }} /></i><b>{v ?? "–"}</b></span>)}</span></>
            : <><b>–</b><span className="spx-sk-s">no breadth reading today</span></>}</div>
        <div className="spx-sk-t"><span className="spx-sk-k">Below its 1‑year high</span>
          {hi != null ? <><b>{hi >= 0 ? "0.0" : Math.abs(hi).toFixed(1)}<small>%</small></b><span className="spx-sk-s">the typical {name.toLowerCase()} stock, equal‑weighted</span>
            <span className="spx-sk-bar is-below" aria-hidden="true"><s style={{ width: `${Math.min(100, (Math.abs(Math.min(0, hi)) / 40) * 100).toFixed(0)}%` }} /></span><span className="spx-sk-sc" aria-hidden="true"><span>at its high</span><span>40% below</span></span></>
            : <><b>–</b><span className="spx-sk-s">no 1-year index for it yet</span></>}</div>
        <div className="spx-sk-t"><span className="spx-sk-k">Rank among {W.many}</span>
          {rot?.rank != null ? <><b>{rot.rank}<small> of {rot.ranked}</small></b><span className="spx-sk-s">{[moveText(rot.rank_change_1w, "on the week") ?? "same as last week", moveText(rot.rank_change_4w, "in 4 weeks")].filter(Boolean).map(afterDot).join(" · ")}</span>
            <RankChart rot={rot} spark /></>
            : <><b>–</b><span className="spx-sk-s">not ranked on Sector Rotation this week</span></>}</div>
        <div className="spx-sk-t"><span className="spx-sk-k">{W.Avg}</span>
          {rot?.strength_pts != null ? <><b className={rot.strength_pts >= 0 ? "up" : "dn"}>{pts(rot.strength_pts)}<small> pts</small></b>
            <span className="spx-sk-s">over 6 months{rot.change_pts != null && <> · Last month <b className={rot.change_pts >= 0 ? "up" : "dn"}>{pts(rot.change_pts)}</b></>}</span>
            <span className="spx-sk-dv" aria-hidden="true"><DvBar v={rot.strength_pts} max={20} /></span></>
            : <><b>–</b><span className="spx-sk-s">no Sector Rotation reading this week</span></>}</div>
      </div>
      {inds}
    </header>
  );
}

/** L3 (up) and L7: the sector's industries, each with its state and its box and rank on the Industries ranking, each opening its own page; on an industry's
 *  page this one is marked. Only when the sector has 2 or more. */
function IndustriesHere({ sector, here, rows, few }: { sector: string; here: string | null; rows: GroupRow[]; few?: Few[] }) {
  const list = rows.filter((r) => r.sector === sector).sort((a, b) => b.stocks_counted - a.stocks_counted || a.name.localeCompare(b.name));
  if (list.length < 2) return null;
  return (
    <div className="spx-indl spx-indl-page">
      <p className="spx-indl-k">{list.length} industries in {short(sector)}<small>{here ? "this industry and the others in its sector · " : ""}each with its own state this week and its box on the Industries ranking · Select one to open its page</small></p>
      <ul>{list.map((g) => { const me = g.slug === here, rk = g.rotation?.rank; return (
        <li key={g.slug} className={me ? "is-here" : undefined} aria-current={me ? "page" : undefined}>
          <Link to={pageLink(g.slug, "industry")} data-ind={g.slug}><b>{short(g.name)}</b><small>{g.stocks_counted} stocks{rk != null ? ` · Rank ${rk}` : ""}{me ? " · This page" : ""}</small></Link>
          <span className="spx-indl-c"><StateChip k={keyOf(g)} />{g.rotation?.corner && g.rotation.corner !== "middle" ? <BoxChip corner={g.rotation.corner} /> : <span className="sp-nil">No box yet</span>}</span></li>); })}</ul>
      <FewInds few={few} />
    </div>
  );
}

// ------------------------------------------------------------------------------------------------ the page's own nav
const PARTS = (name: string, W: Words) => [["year", `A year of ${name}`], ["rotation", `Against ${W.others}`], ["stocks", "Its stocks"], ["subs", "Sub-industries"]] as const;
function SNav({ name, W }: { name: string; W: Words }) {
  const band = useRef<HTMLDivElement>(null), nav = useRef<HTMLElement>(null);
  const [cur, setCur] = useState("year");
  useStuckBand(band);
  useEffect(() => {
    let raf = 0;
    const spy = () => { raf = 0; const y = (nav.current?.getBoundingClientRect().bottom ?? 0) + 40; let c = "year"; for (const [k] of PARTS(name, W)) { const s = document.getElementById("spx-s-" + k); if (s && s.getBoundingClientRect().top < y) c = k; } setCur(c); };
    const ask = () => { if (!raf) raf = requestAnimationFrame(spy); };
    addEventListener("scroll", ask, { passive: true });
    return () => { removeEventListener("scroll", ask); if (raf) cancelAnimationFrame(raf); };
  }, [name, W]);
  const go = (e: React.MouseEvent, k: string) => {
    e.preventDefault();
    const t = document.getElementById("spx-s-" + k);
    setCur(k);
    if (t && typeof window.scrollTo === "function") window.scrollTo({ top: Math.max(0, t.getBoundingClientRect().top + window.scrollY - (nav.current?.offsetHeight ?? 0) - 86), behavior: "smooth" });
  };
  return (
    <div ref={band} className="spx-snavw" data-stuck="">
      <nav ref={nav} className="spx-snav" aria-label="On this page">
        {PARTS(name, W).map(([k, label]) => <a key={k} href={`#spx-s-${k}`} data-to={`spx-s-${k}`} className={cur === k ? "on" : undefined} aria-current={cur === k ? "location" : undefined} onClick={(e) => go(e, k)}>{label}</a>)}
      </nav>
    </div>
  );
}

// ------------------------------------------------------------------------------------------------ charts, drawn at their real width
function YearChart({ y, name, hl, onHl }: { y: IndustryYear; name: string; hl: number | null; onHl: (n: number | null) => void }) {
  const box = useRef<HTMLDivElement>(null), w = useWidth(box);
  const [at, setAt] = useState<number | null>(null);
  const N = y.dates.length, narrow = w < 640, L = narrow ? 30 : 38, Rr = narrow ? 34 : 56, T = 14, ph = narrow ? 180 : 230, SB = 12, B = 30, Hh = T + ph + 8 + SB + B, pw = w - L - Rr;
  const sx = (i: number) => L + (i / Math.max(1, N - 1)) * pw, sy = (v: number) => T + ((100 - v) / 100) * ph;
  const line = y.rising.map((v, i) => (v == null ? "" : `${i && y.rising[i - 1] != null ? "L" : "M"}${f1(sx(i))} ${f1(sy(v))}`)).join("");
  const firstI = y.rising.findIndex((v) => v != null), lastI = (() => { for (let i = N - 1; i >= 0; i--) if (y.rising[i] != null) return i; return -1; })();
  const area = line && firstI >= 0 ? `${line}L${f1(sx(lastI))} ${f1(sy(0))}L${f1(sx(firstI))} ${f1(sy(0))}Z` : "";
  const sy0 = T + ph + 8, cw = pw / Math.max(1, N);
  const runs: { k: StateKey; i: number; j: number }[] = [];
  for (let i = 0, j; i < N; i = j) { const k = y.states[i]; for (j = i + 1; j < N && y.states[j] === k; j++); if (k) runs.push({ k, i, j }); }
  const months: { x: number; t: string }[] = [];
  let lastM = -1, lastX = -99;
  y.dates.forEach((dt, i) => { const m = +dt.slice(5, 7); if (m !== lastM) { lastM = m; const x = sx(i); if (i > 3 && i < N - 6 && x - lastX > (narrow ? 44 : 30)) { lastX = x; months.push({ x, t: MON[m - 1] + (m === 1 ? ` ${dt.slice(2, 4)}` : "") }); } } });
  const lv = lastI >= 0 ? y.rising[lastI]! : null;
  const pick = (clientX: number) => { const r = box.current?.querySelector("svg")?.getBoundingClientRect(); if (!r) return; setAt(Math.max(0, Math.min(N - 1, Math.round(((clientX - r.left - L) / pw) * (N - 1))))); };
  const key = (e: React.KeyboardEvent) => {
    const d = e.key === "ArrowRight" ? 1 : e.key === "ArrowLeft" ? -1 : e.key === "End" ? N : e.key === "Home" ? -N : 0;
    if (!d) { if (e.key === "Escape") setAt(null); return; }
    e.preventDefault(); setAt((a) => Math.max(0, Math.min(N - 1, (a ?? lastI) + d)));
  };
  const tipK = at != null ? y.states[at] : null, tipX = at != null ? sx(at) : 0;
  return (
    <div ref={box} className="spx-yc" data-chart="year">
      <svg width={w} height={Hh} viewBox={`0 0 ${w} ${Hh}`} role="img" tabIndex={0} aria-label={`How many of every 100 ${name} stocks were rising each day, ${day(y.dates[0], true)} to ${day(y.dates[N - 1], true)}${lv != null ? `; now ${Math.round(lv)}` : ""}. Arrow keys read each day.`}
        onMouseMove={(e) => pick(e.clientX)} onMouseLeave={() => setAt(null)} onKeyDown={key} onBlur={() => setAt(null)}>
        <rect className="spx-yb-up" x={L} y={f1(sy(100))} width={pw} height={f1(sy(80) - sy(100))} /><rect className="spx-yb-dn" x={L} y={f1(sy(20))} width={pw} height={f1(sy(0) - sy(20))} />
        {[0, 50, 100].map((v) => <g key={v}><line className={v === 50 ? "spx-yl-half" : "spx-mg"} x1={L} x2={L + pw} y1={f1(sy(v))} y2={f1(sy(v))} /><text className="spx-mt" x={L - 8} y={f1(sy(v) + 4)} textAnchor="end">{v}</text></g>)}
        {!narrow && lv != null && <>
          {Math.abs(lv - 90) > 9 && <text className="spx-yb-t up" x={L + pw + 8} y={f1(sy(90) + 4)}>most rising</text>}
          {Math.abs(lv - 50) > 9 && <text className="spx-yb-t" x={L + pw + 8} y={f1(sy(50) + 4)}>half</text>}
          {Math.abs(lv - 10) > 9 && <text className="spx-yb-t dn" x={L + pw + 8} y={f1(sy(10) + 4)}>most falling</text>}</>}
        {area && <path className="spx-yl-a" d={area} />}<path className="spx-yl" d={line} />
        {runs.map((r) => <rect key={r.i} className={"spx-s-" + LETTER[r.k]} x={f1(sx(r.i) - cw / 2)} y={sy0} width={f1((r.j - r.i) * cw)} height={SB}><title>{`${WORD[r.k]}: ${day(y.dates[r.i])} to ${day(y.dates[r.j - 1])}`}</title></rect>)}
        {months.map((m) => <text key={m.x} className="spx-mt" x={f1(m.x)} y={sy0 + SB + 18} textAnchor="middle">{m.t}</text>)}
        {y.moments.filter((m) => m.i != null && y.rising[m.i] != null).map((m) => { const cx = sx(m.i), cy = sy(y.rising[m.i]!); return (
          <g key={m.n} className={"spx-ym" + (hl === m.n ? " is-hl" : "")} data-n={m.n} onMouseEnter={() => onHl(m.n)} onMouseLeave={() => onHl(null)}><circle cx={f1(cx)} cy={f1(cy)} r={9} /><text x={f1(cx)} y={f1(cy + 4)} textAnchor="middle">{m.n}</text></g>); })}
        {lv != null && <><circle className="spx-yl-now" cx={f1(sx(lastI))} cy={f1(sy(lv))} r={4} /><text className="spx-yl-nt" x={f1(sx(lastI) + (narrow ? 6 : 8))} y={f1(sy(lv) + 4)}>{Math.round(lv)}{narrow ? "" : " now"}</text></>}
        {at != null && <line className="spx-yx" x1={f1(tipX)} x2={f1(tipX)} y1={T} y2={sy0 + SB} />}
      </svg>
      {at != null && <div className="spx-ytip" role="status" style={{ left: tipX + 12 + 190 > w ? Math.max(0, tipX - 12 - 190) : tipX + 12, top: T }}>
        <b>{day(y.dates[at], true)}</b><span>{y.rising[at] == null ? "no reading that day" : `${Math.round(y.rising[at]!)} of every 100 rising`}</span>
        {tipK && <span><i className={"spx-sw spx-s-" + LETTER[tipK]} />{WORD[tipK]}</span>}</div>}
    </div>
  );
}

function RankChart({ rot, spark }: { rot: RotationCard; spark?: boolean }) {
  const box = useRef<HTMLSpanElement & HTMLDivElement>(null), w = useWidth(box);
  const RH = (rot.rank_history ?? []).filter((p): p is RankPoint & { rank: number } => p.rank != null), N = RH.length, max = rot.ranked || 19;
  const h = spark ? 34 : 200, L = spark ? 2 : 34, Rr = spark ? 2 : 14, T = spark ? 3 : 12, B = spark ? 3 : 26, ph = h - T - B, pw = (spark ? Math.min(w, 400) : w) - L - Rr;
  const sx = (i: number) => L + (i / Math.max(1, N - 1)) * pw, sy = (r: number) => T + ((r - 1) / Math.max(1, max - 1)) * ph;
  const Tag = spark ? "span" : "div";
  if (N < 2) return <Tag ref={box} className={spark ? "spx-sk-spark" : "spx-rkc"} data-chart={spark ? "rankspark" : "rank"}>{!spark && <span className="spx-faint">Not enough weekly ranks to draw yet.</span>}</Tag>;
  const d = RH.map((p, i) => `${i ? "L" : "M"}${f1(sx(i))} ${f1(sy(p.rank))}`).join(""), last = RH[N - 1];
  const cw = spark ? Math.min(w, 400) : w;
  return (
    <Tag ref={box} className={spark ? "spx-sk-spark" : "spx-rkc"} data-chart={spark ? "rankspark" : "rank"}>
      <svg width={cw} height={h} viewBox={`0 0 ${cw} ${h}`} role="img" aria-label={`Rank over ${N} weeks, from ${RH[0].rank} to ${last.rank} of ${max}`}>
        {!spark && <>
          {[1, Math.round(max / 2), max].map((r) => <g key={r}><line className="spx-mg" x1={L} x2={L + pw} y1={f1(sy(r))} y2={f1(sy(r))} /><text className="spx-mt" x={L - 8} y={f1(sy(r) + 4)} textAnchor="end">{r}</text></g>)}
          {[0, Math.round((N - 1) / 2), N - 1].map((i) => <text key={i} className="spx-mt" x={f1(sx(i))} y={h - 6} textAnchor={i === 0 ? "start" : i === N - 1 ? "end" : "middle"}>{day(RH[i].date)}</text>)}</>}
        <path className="spx-rk-l" d={d} />
        {spark ? <circle className="spx-rk-d" cx={f1(sx(N - 1))} cy={f1(sy(last.rank))} r={3} style={{ fill: boxInk(last.corner) }} />
          : RH.map((p, i) => <circle key={p.date} className="spx-rk-d" cx={f1(sx(i))} cy={f1(sy(p.rank))} r={i === N - 1 ? 5.5 : 3.5} style={{ fill: boxInk(p.corner) }}><title>{`${day(p.date)}: rank ${p.rank}${p.corner && p.corner !== "middle" ? `, ${BOX[p.corner].word}` : ""}`}</title></circle>)}
      </svg>
    </Tag>
  );
}

// ------------------------------------------------------------------------------------------------ A year of {name}
function YearSec({ p, y, yErr, name }: { p: IndustryPage; y: IndustryYear | undefined; yErr: boolean; name: string }) {
  const [hl, setHl] = useState<number | null>(null);
  const k = keyOf(p), here = k === "crash" ? "bouncing" : k, idx = CYCLE.indexOf(here);
  const dis = y?.days_in_state ?? ({} as Record<StateKey, number>), order = (Object.keys(dis) as StateKey[]).filter((s) => dis[s]).sort((a, b) => dis[b] - dis[a]);
  const kind = (x: string) => (x === "watch" ? "watch" : x === "good" ? "good" : x === "warning" ? "watch" : "insight");
  return (
    <section className="spx-ss" id="spx-s-year" aria-labelledby="spx-h-year">
      <div className="spx-ss-h"><div><h2 id="spx-h-year">A year of {name}</h2><p>Out of every 100 counted {name.toLowerCase()} stocks, how many were rising each day; under it, the state Sector Pulse gave it that day.</p></div></div>
      {y && y.dates.length > 1 ? <>
        <YearChart y={y} name={name} hl={hl} onHl={setHl} />
        <ul className="spx-yk">{STATE_LEGEND.map((s) => <li key={s}><i className={"spx-sw spx-s-" + LETTER[s]} />{WORD[s]}</li>)}</ul>
      </> : <p className="spx-faint">{yErr ? "The year's daily readings could not be read just now; the state, the box and the stocks below are today's." : y ? "There is not a year of readings for it yet." : "Reading the year…"}</p>}
      <div className="spx-yg">
        <div className="spx-yg-l"><h3>What happened, in order</h3>
          {y?.moments.length ? <ol className="spx-mom">{y.moments.map((m) => <li key={m.n} data-n={m.n} className={hl === m.n ? "is-hl" : undefined} onMouseEnter={() => setHl(m.n)} onMouseLeave={() => setHl(null)}><b>{m.n}</b><span>{calm(m.text)}</span></li>)}</ol>
            : <p className="spx-faint">{y ? "No turning points in the last 12 months." : "The moments come with the year's readings."}</p>}</div>
        <div className="spx-yg-r"><h3>Where it is in the cycle</h3>
          <ol className="spx-cyc">{CYCLE.map((c, i) => { const isHere = i === idx, next = idx > -1 && i === (idx + 1) % 4; return (
            <li key={c} className={isHere ? "is-here" : next ? "is-next" : undefined} aria-current={isHere ? "step" : undefined}><i className={"spx-sw spx-s-" + LETTER[c]} /><b>{WORD[c]}</b>{isHere ? <em>{name} is here</em> : next ? <em>{CAN_COME_NEXT}</em> : null}</li>); })}</ol>
          {idx < 0 && <p className="spx-watch">{name} is in none of the four now: {WORD[k].toLowerCase()}.</p>}
          <p className="spx-watch"><b>What to watch:</b> {WATCH[k]}</p>
          {order.length > 0 && <>
            <h3>Days in each state, last 12 months</h3>
            <div className="spx-dis" role="img" aria-label={order.map((s) => `${WORD[s]} ${dis[s]} days`).join(", ")}>{order.map((s) => <i key={s} className={"spx-s-" + LETTER[s]} style={{ flex: `${dis[s]} 1 0` }} title={`${WORD[s]}: ${dis[s]} days`} />)}</div>
            <ul className="spx-dis-k">{order.map((s) => <li key={s}><i className={"spx-sw spx-s-" + LETTER[s]} />{WORD[s]}<b>{dis[s]}</b></li>)}</ul></>}
        </div>
      </div>
      {(y?.insights?.length ?? 0) > 0 && <div className="spx-snotes">{y!.insights.map((x, i) => { const kk = kind(x.kind); return (
        <div key={i} className={`spx-note spx-note-${kk}`}><span className="spx-note-k">{SECTOR_KIND_WORD[x.kind] ?? SECTOR_KIND_WORD[kk]}</span><b>{calm(x.title)}</b><p>{calm(x.text)}</p></div>); })}</div>}
    </section>
  );
}

// ------------------------------------------------------------------------------------------------ Against other sectors / industries
function RotSec({ p, rot, rotNote, W, name }: { p: IndustryPage; rot: RotationCard | undefined; rotNote: string | null; W: Words; name: string }) {
  const va = rot?.vs_average ?? {}, spans: [string, string][] = [["21d", "Last month"], ["63d", "3 months"], ["126d", "6 months"], ["252d", "12 months"]];
  const vaMax = Math.max(5, ...spans.map(([k]) => Math.abs(va[k] ?? 0)));
  const corner = rot?.corner && rot.corner !== "middle" ? rot.corner : null;
  const open = W.kind === "industry" ? `/sectors/rotation?show=industries&view=full&open=${encodeURIComponent(p.slug)}` : "/sectors/rotation?show=sectors";
  return (
    <section className="spx-ss" id="spx-s-rotation" aria-labelledby="spx-h-rot">
      <div className="spx-ss-h"><div><h2 id="spx-h-rot">Against {W.others}</h2><p>From Sector Rotation, updated each Friday: how {name} has done against {W.avg}.</p></div><Link className="spx-ss-link" to={open}>Open Sector Rotation →</Link></div>
      {!rot ? <p className="spx-faint">{calm(rotNote) || `${name} has no Sector Rotation reading this week: a group needs 8 or more counted stocks for one.`}</p> : (
        <div className="spx-rg">
          <div className="spx-rg-l">
            <p className="spx-rg-box">{corner ? <BoxChip corner={corner} help /> : <span className="sp-nil">No box yet</span>}<span>for {plural(rot.weeks_in_corner, "week")}{rot.corner_since ? `, since ${day(rot.corner_since)}` : ""}{rot.previous_corner_name ? `; before that ${calm(rot.previous_corner_name)}` : ""}</span></p>
            {rot.corner_meaning && <p className="spx-rg-mean">{calm(rot.corner_meaning)}.</p>}
            <h3>{W.Avg}, in points</h3>
            <div className="spx-va">{spans.map(([k, label]) => { const v = va[k]; return (
              <div key={k} className="spx-va-r"><span>{label}</span><span className="spx-va-b" aria-hidden="true">{v != null && <DvBar v={v} max={vaMax} />}</span><b className={v == null ? undefined : v >= 0 ? "up" : "dn"}>{v == null ? "–" : pts(v)}</b></div>); })}</div>
            <p className="spx-rg-tp"><b>Stocks taking part:</b> {rot.breadth_name ? `${rot.breadth_name}, ` : ""}{rot.breadth_above_50 != null ? `${Math.round(rot.breadth_above_50)}% above their longer trend` : "no reading"}</p>
          </div>
          <div className="spx-rg-r"><h3>Rank over {rot.rank_history?.length ?? 26} weeks <small>1 is the strongest{rot.rank_best_26w != null ? ` · Best ${rot.rank_best_26w}, worst ${rot.rank_worst_26w}` : ""}</small></h3>
            <RankChart rot={rot} />
            <ul className="spx-yk">{(Object.keys(BOX) as (keyof typeof BOX)[]).map((c) => <li key={c}><i className="spx-sw" style={{ background: BOX_INK[BOX[c].tone] }} />{BOX[c].word}</li>)}</ul></div>
        </div>)}
    </section>
  );
}

// ------------------------------------------------------------------------------------------------ Its stocks
type Row = RankedStock & { sub: string | null; size: string | null; mine: boolean };
type Filter = "all" | "Le" | "La" | "std" | "mine";
const LIM = 15;
function StocksSec({ p, rows, subs, oneSub, W, name, locked }: { p: IndustryPage; rows: Row[]; subs: string[]; oneSub: ReactNode; W: Words; name: string; locked: ReactNode }) {
  const [f, setF] = useState<Filter>("all"), [sub, setSub] = useState(""), [all, setAll] = useState(false);
  const table = useRef<HTMLTableElement>(null);
  const showSub = subs.length > 1, max = maxAbs(rows.map((s) => s.return_6m_pct));
  const cols: SortCol<Row>[] = [
    { key: "rank", label: "#", get: (s) => s.rank_6m ?? null, best: "asc" },
    { key: "stock", label: "Stock", get: (s) => s.symbol, best: "asc" },
    { key: "sub", label: "Sub-industry", get: (s) => s.sub, best: "asc" },
    { key: "r6", label: "6 months", get: (s) => s.return_6m_pct, best: "desc" },
    { key: "q", label: `In its ${W.one}`, get: (s) => QUARTER_ORDER(s.quarter_name ?? (s.quarter ? Q_WORD[s.quarter] : null)), best: "asc" },
    { key: "peer", label: "Against its peers", get: (s) => PEER_ORDER(s.peer_label), best: "asc" },
    { key: "size", label: "Size", get: (s) => SIZE_ORDER(s.size), best: "asc" },
    { key: "std", label: "Standout", get: (s) => (s.leader_flag ? (howStrong(s.leader_flag) === "Strong" ? 1 : 2) : null), best: "asc" },
  ];
  const so = useSort(rows, cols);
  const ok = (s: Row) => (f === "all" || (f === "std" ? !!s.leader_flag : f === "mine" ? s.mine : peerCode(s.peer_label) === f)) && (!sub || s.sub === sub);
  const vis = so.rows.filter(ok), shown = all ? vis : vis.slice(0, LIM);           // sorting keeps the filter, the sub-industry and the first 15 (K8)
  usePinnedHead(table, [shown.length, f, sub, so.sorted]);
  const n = (g: (s: Row) => boolean) => rows.filter(g).length, mineN = n((s) => s.mine);
  const filters: [Filter, string, number][] = [["all", "All", rows.length], ["Le", "Leaders", n((s) => peerCode(s.peer_label) === "Le")], ["La", "Laggards", n((s) => peerCode(s.peer_label) === "La")], ["std", "Standouts", n((s) => !!s.leader_flag)]];
  if (mineN > 0) filters.push(["mine", "Your shares", mineN]);
  const nc = Math.max(0, (p.stocks_listed ?? p.stocks_counted) - p.stocks_counted);
  const lockedPeer = !!p.locked?.peer_label;
  return (
    <section className="spx-ss" id="spx-s-stocks" aria-labelledby="spx-h-stocks">
      <div className="spx-ss-h"><div><h2 id="spx-h-stocks">Its {p.stocks?.length ?? p.stocks_counted} counted stocks</h2><p>Strongest over 6 months first. Each ticker opens its company report.</p></div></div>
      {locked ?? <>
        <div className="spx-sf">
          <div className="sx-fl" role="group" aria-label="Show">{filters.map(([k, label, c]) => <button key={k} type="button" data-f={k} aria-pressed={f === k} onClick={() => { setF(k); setAll(false); }}>{k === "mine" && <Wallet small />}{label} <small>{c}</small></button>)}</div>
          {showSub && <label className="spx-sh-sel spx-sf-sub"><span>Sub-industry</span><select aria-label="Sub-industry" value={sub} onChange={(e) => { setSub(e.target.value); setAll(false); }}><option value="">All {subs.length}</option>{subs.map((s) => <option key={s} value={s}>{s}</option>)}</select></label>}
        </div>
        {oneSub}
        <div className="spx-st-w"><table ref={table} className="spx-st spx-sortable">
          <thead><tr>
            {so.th("rank", { tip: <Tip label="About “#”" text={`Its place among the ${W.one}'s counted stocks by 6-month return, 1 the highest.`} /> })}{so.th("stock")}
            {showSub && so.th("sub", { className: "spx-st-bh" })}
            {so.th("r6", { tip: <Tip label="About “6 months”" text="The share price change over the last 6 months." /> })}
            {so.th("q", { tip: <Tip label={`About “In its ${W.one}”`} text={`Where the stock's 6-month return falls among the ${W.one}'s counted stocks. Top quarter: the strongest 25%. Bottom quarter: the weakest 25%.`} /> })}
            {so.th("peer", { tip: <Tip label="About “Against its peers”" text="Leader, In line, Laggard: each share's price over the last 12 months against similar companies and its sector index. It describes the past, not the future. A dash means the stock is not in a FinLit peer group." /> })}
            {so.th("size", { tip: <Tip label="About “Size”" text="FinLit's size scale: Large above ₹75,000 Cr, Mid ₹25,000–75,000 Cr, Small ₹10,000–25,000 Cr, Micro below ₹10,000 Cr." /> })}
            {so.th("std", { tip: <Tip label="About “Standout”" text={`At a new 1-year high while its ${W.one} is still well below its own high. Strong: the ${W.one} is far below its high. Early: a little less far.`} /> })}
          </tr></thead>
          <tbody>{shown.map((s) => { const v = s.return_6m_pct, pc = peerCode(s.peer_label); return (
            <tr key={s.symbol} data-p={pc} className={s.mine ? "is-mine" : undefined}>
              <td className="spx-st-n">{s.rank_6m ?? "–"}</td>
              <td className="spx-st-s"><StockLink s={s} />{s.mine && <Wallet />}</td>
              {showSub && <td className="spx-st-b">{s.sub ?? "–"}</td>}
              <td className="spx-st-v"><b className={(v ?? 0) >= 0 ? "up" : "dn"}>{signedPct(v)}</b><Rb v={v} max={max} /></td>
              <td>{s.quarter_name ?? (s.quarter ? Q_WORD[s.quarter] : "–")}</td>
              <td>{s.peer_label ? <span className={"spx-peer spx-peer-" + pc}>{s.peer_label}</span> : lockedPeer ? <span className="sp-nil" title="Part of the Gold plan">Gold</span> : <span className="spx-faint">–</span>}</td>
              <td>{s.size ?? <span className="spx-faint">–</span>}</td>
              <td>{s.leader_flag ? <span className={"spx-std" + (howStrong(s.leader_flag) === "Strong" ? " is-strong" : "")}>{howStrong(s.leader_flag)}</span> : null}</td></tr>); })}
            {!vis.length && <tr><td colSpan={showSub ? 8 : 7} className="spx-faint">No {name.toLowerCase()} stock matches this filter.</td></tr>}</tbody>
        </table></div>
        {vis.length > LIM && <button type="button" className="spx-more" aria-expanded={all} onClick={() => setAll(!all)}>{all ? `Show the first ${LIM} ▴` : `Show all ${vis.length} ▾`}</button>}
      </>}
      {nc > 0 && <>
        <p className="spx-nc">{nc} more {name.toLowerCase()} {nc === 1 ? "stock is" : "stocks are"} not counted: too small, too thinly traded or too recently listed for a steady reading.</p>
        {p.not_counted && p.not_counted.stocks.length > 0 && <details className="spx-ncl"><summary>Their names ▾</summary><ul>{p.not_counted.stocks.map((s) => <li key={s.symbol}><Link to={`/stocks/${s.symbol}`} target="_blank" rel="noopener" data-sym={s.symbol}>{titleOf(s)}</Link></li>)}</ul></details>}
      </>}
    </section>
  );
}

// ------------------------------------------------------------------------------------------------ the page
export function SectorPage({ p, y, yErr, rot, rotNote, kind, show }: PageProps) {
  const W = wordsOf(kind), name = short(p.name), root = useRef<HTMLDivElement>(null);
  const mine = useMine(p.slug, show);
  const indBoard = useSectorBoard("industries");
  const secBoard = useSectorBoard("sectors", kind === "industry");
  const parent = useMemo(() => { const r = secBoard.data?.rows.find((x) => x.name === p.sector); return r ? { slug: r.slug, name: short(r.name) } : null; }, [secBoard.data, p.sector]);
  const sectorName = kind === "sector" ? p.name : p.sector;
  const sectorIndustries = kind === "sector" ? p.industries : secBoard.data?.rows.find((x) => x.name === p.sector)?.industries;
  // the stocks, each with its NSE sub-industry and its size
  const stocks = useMemo(() => (p.stocks ?? []) as RankedStock[], [p.stocks]);
  const cq = useClassifications(stocks.map((s) => s.symbol));
  const basic = useMemo(() => (cq.data ? (sym: string) => cq.data![sym.toUpperCase()]?.basic_industry ?? null : undefined), [cq.data]);
  const idx = useSearchIndex(stocks.length > 0);
  const capOf = useMemo(() => {
    const rows = (idx.data?.rows ?? []) as unknown[][], mc = (idx.data as { mc?: (number | null)[] } | undefined)?.mc, at = new Map(rows.map((x, i) => [x[0] as string, i]));
    return (sym: string) => { const i = at.get(sym); return i != null && mc ? capBucket(mc[i] ?? null)?.label.replace(" cap", "") ?? null : null; };
  }, [idx.data]);
  const rows: Row[] = useMemo(() => stocks.map((s) => ({ ...s, sub: basic?.(s.symbol) ?? null, size: capOf(s.symbol), mine: mine.held.has(s.symbol.toUpperCase()) })), [stocks, basic, capOf, mine.held]);
  const subs = useMemo(() => { const c = new Map<string, number>(); for (const r of rows) if (r.sub) c.set(r.sub, (c.get(r.sub) ?? 0) + 1); return [...c.entries()].sort((a, b) => b[1] - a[1] || a[0].localeCompare(b[0])).map(([k]) => k); }, [rows]);
  const sr = useMemo(() => (basic && stocks.length ? subReading(stocks, basic) : null), [basic, stocks]);
  const info = useMemo(() => new Map<string, CardInfo>(rows.map((s) => [s.symbol, { tick: titleOf(s), name: shortCo(s.name), group: name, sub: s.sub, r6: s.return_6m_pct, q: s.quarter_name ?? (s.quarter ? Q_WORD[s.quarter] : null), peer: s.peer_label }])), [rows, name]);
  const lockedStocks = p.stocks == null
    ? <LockedBlock plan={p.locked?.stocks ?? "silver"} title={`The stocks of each ${W.one} are part of every paid plan`}>{`The state, the trends and the year are open to everyone. Silver lists every counted stock, strongest 6 months first, with where it falls inside its ${W.one}.`}</LockedBlock>
    : null;
  const subBlank = p.stocks == null ? `The sub-industries are read from the stock list, which is part of every paid plan.`
    : !stocks.length ? `No counted stocks to group.` : cq.isError ? "The NSE sub-industries could not be read just now." : !sr ? "Reading each stock's NSE sub-industry…" : sr.all === 0 ? "None of its counted stocks has an NSE sub-industry yet." : null;
  return (
    <div ref={root} className="spx-secpage">
      <nav className="spx-crumb" aria-label="Breadcrumb">
        <Link to="/markets">Markets</Link><span aria-hidden="true">›</span>
        <Link to={kind === "industry" ? "/sectors?show=industries" : "/sectors?show=sectors"}>{kind === "industry" ? "Sector Pulse · Industries" : "Sector Pulse"}</Link><span aria-hidden="true">›</span>
        {kind === "industry" && p.sector && <>{parent ? <Link to={pageLink(parent.slug, "sector")}>{parent.name}</Link> : <span>{short(p.sector)}</span>}<span aria-hidden="true">›</span></>}
        <span aria-current="page">{name}</span>
      </nav>
      <Head p={p} rot={rot} kind={kind} show={show} mine={mine} parent={parent}
        inds={sectorName ? <IndustriesHere sector={sectorName} here={kind === "industry" ? p.slug : null} rows={indBoard.data?.rows ?? []} few={fewIn(indBoard.data, sectorIndustries)} /> : null} />
      <SNav name={name} W={W} />
      <YearSec p={p} y={y} yErr={yErr} name={name} />
      <RotSec p={p} rot={rot} rotNote={rotNote} W={W} name={name} />
      <StocksSec p={p} rows={rows} subs={subs} W={W} name={name} locked={lockedStocks} oneSub={sr?.one ? <OneSub sr={sr} total={stocks.length} /> : null} />
      <section className="spx-ss" id="spx-s-subs" aria-labelledby="spx-h-subs">
        <div className="spx-ss-h"><div><h2 id="spx-h-subs">Sub-industries</h2><p>NSE splits each {W.one} into basic industries. Select one to see its stocks.</p></div></div>
        {subBlank ? <p className="spx-faint">{subBlank}</p> : sr!.one ? <OneSub sr={sr!} total={stocks.length} /> : <div className="spx-sbw"><SubPanel id={"spx-sb-" + p.slug} name={name} sr={sr!} size={capOf} /></div>}
      </section>
      <TickerCard info={info} root={root} />
    </div>
  );
}
