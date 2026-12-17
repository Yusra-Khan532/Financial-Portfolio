// The small pieces every Sector Pulse and Sector Rotation section of the "FinLit final pages" pack (13 Nov 2026) is built from: the (i) button, the insight cards, the state and
// box chips, the 6-month sparkline and the section frame with Hide. Styles: styles/sectors-pack.css (sp- prefix). Describes, never advises.
import { SecH } from "./SecHead";
import { createContext, useCallback, useContext, useEffect, useId, useRef, useState, type ReactNode } from "react";
import { createPortal } from "react-dom";
import { Hideable } from "../../Hideable";
import { TAP_MS, placeFloating } from "../../../lib/floating";
import { BOX, COLOUR, STATE_HELP, WORD, accountFor, type Card } from "../../../lib/pulsePack";
import { useTaxonomyIndex } from "../../../lib/taxonomy";
import { BOX_HELP } from "../../../lib/rotationPack";
import type { Board } from "../../../lib/sectors";
import type { CornerCode } from "../../../lib/sectors";
import type { StateKey } from "../../../lib/sectorHistory";
import { tw } from "../../../lib/groupWords";
import { InfoButton } from "../../InfoButton";

/** The pack's (i): a small round button that opens a short explanation on hover, focus or tap; Escape or a click elsewhere closes it. */
/** An ⓘ popover. With `how` it reads as two lines, "What it shows" and "How to read it" (task #183, START-HERE 3); without, one line as before. */
export function Tip({ text, how, label = "What does this mean?" }: { text: string; how?: string; label?: string }) {
  const [open, setOpen] = useState(false), [pos, setPos] = useState<{ left: number; top: number; maxH: number } | null>(null);
  const leave = useRef(0);
  const btn = useRef<HTMLButtonElement>(null), pop = useRef<HTMLDivElement>(null), id = "sp-tip-" + useId().replace(/[^a-zA-Z0-9_-]/g, "");
  const place = useCallback(() => { if (btn.current && pop.current) { const p = placeFloating(btn.current, pop.current); setPos({ left: p.left, top: p.top, maxH: p.maxH }); } }, []);
  useEffect(() => {
    if (!open) return;
    requestAnimationFrame(place);
    const key = (e: KeyboardEvent) => { if (e.key === "Escape") { setOpen(false); btn.current?.focus(); } };
    const away = (e: MouseEvent) => { const t = e.target as Node; if (!btn.current?.contains(t) && !pop.current?.contains(t)) setOpen(false); };
    const off = (e: Event) => { if (!pop.current?.contains(e.target as Node)) setOpen(false); };   // scrolling the tip itself keeps it open (task #204)
    const shut = () => setOpen(false);
    addEventListener("keydown", key); addEventListener("mousedown", away); addEventListener("scroll", off, true); addEventListener("resize", shut);
    return () => { removeEventListener("keydown", key); removeEventListener("mousedown", away); removeEventListener("scroll", off, true); removeEventListener("resize", shut); };
  }, [open, place]);
  useEffect(() => () => window.clearTimeout(leave.current), []);
  // task #204: a short wait before closing, cancelled while the pointer is on the tip, so it can be reached and scrolled
  // task #660 (16-ph5, 05-ph1, 03-ph5, 04-ph6): a tap or click first focuses (or hovers) the i, which opens the tip, and then clicks it. The click
  // used to flip the tip straight back shut, so on Android Chrome and on a desktop click nothing opened. A click within TAP_MS of that opening keeps it open.
  const isOpen = useRef(open), openedAt = useRef(0);
  isOpen.current = open;
  const hold = () => { window.clearTimeout(leave.current); if (!isOpen.current) openedAt.current = Date.now(); isOpen.current = true; setOpen(true); };
  // A finger has no hover: a tip a touch opened stays until a tap outside it, a scroll or Escape (the browser's "mouse left" after a tap does not close it)
  const touch = useRef(false);
  const release = () => { window.clearTimeout(leave.current); if (touch.current) return; leave.current = window.setTimeout(() => setOpen(false), 160); };
  return (
    <>
      <InfoButton ref={btn} className="sp-i" label={label} aria-expanded={open} aria-describedby={open ? id : undefined}
        onPointerDown={(e) => { touch.current = e.pointerType === "touch" || e.pointerType === "pen"; }}
        onClick={() => setOpen((v) => !v || Date.now() - openedAt.current < TAP_MS)} onMouseEnter={hold} onMouseLeave={release} onFocus={hold} onBlur={release} />
      {open && createPortal(<div ref={pop} id={id} role="tooltip" className="sp-pop" onMouseEnter={hold} onMouseLeave={release}
        style={pos ? { left: pos.left, top: pos.top, maxHeight: pos.maxH } : { visibility: "hidden" }}>{how ? <><span className="sp-pop-l"><b>What it shows</b> {text}</span><span className="sp-pop-l"><b>How to read it</b> {how}</span></> : text}</div>, document.body)}
    </>
  );
}

export const KIND_WORD = { good: "Good sign", watch: "Watch out", insight: "Insight", warning: "Warning" } as const;
/** The kind of a note on the sector pages (Sector Pulse, Sector Rotation, /sectors/{slug}): calmer words (dev-47 G7, task #537). The kind codes, colours and
 *  icons stay; only the word a reader sees changes. Every other page keeps KIND_WORD. */
export const SECTOR_KIND_WORD: Record<Card["kind"], string> = { good: "Good sign", watch: "Worth watching", insight: "Insight", warning: "Heads-up" };
const KindWords = createContext<Record<Card["kind"], string>>(KIND_WORD);
/** The word for a note's kind where the card is shown: the sector pages' words inside <SectorKindWords>, KIND_WORD elsewhere. */
export const useKindWord = () => useContext(KindWords);
/** Wraps a sector page so its notes read Heads-up and Worth watching. */
export function SectorKindWords({ children }: { children: ReactNode }) {
  return <KindWords.Provider value={SECTOR_KIND_WORD}>{children}</KindWords.Provider>;
}
export const KIND_ICON: Record<Card["kind"], ReactNode> = {
  good: <path d="M4 14l4-4 3 3 5-6M12 7h4v4" />, watch: <><path d="M10 3l8 14H2z" /><path d="M10 8v4M10 14.5v.5" /></>,
  insight: <><path d="M10 3a5 5 0 0 0-3 9v2h6v-2a5 5 0 0 0-3-9z" /><path d="M8 17h4" /></>, warning: <><circle cx="10" cy="10" r="7" /><path d="M10 6v5M10 13.5v.5" /></>,
};
/** One insight card: the round icon, the kind in small capitals, the title and the text, in the pack's four tones. */
export function InsightCard({ c }: { c: Card }) {
  const kw = useKindWord();
  return (
    <div className={"sp-card sp-" + c.kind}>
      <span className="sp-card-ic" aria-hidden="true"><svg viewBox="0 0 20 20" width="16" height="16" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round">{KIND_ICON[c.kind]}</svg></span>
      <div><p className="sp-kind">{kw[c.kind]}</p><h3 className="sp-ct"><MoreText text={tw(c.title)} more={c.more} /></h3><p className="sp-cx"><MoreText text={tw(c.text)} more={c.more} /></p></div>
    </div>
  );
}
export function Cards({ items, cols }: { items: Card[]; cols?: number }) {
  const mode = useContext(TtkMode), slot = useContext(TtkSlot);
  if (!items.length) return null;
  if (mode === "pill") return slot ? createPortal(<TtkPill items={items} />, slot) : <TtkPill items={items} />;   // task #448: in the section's title row
  return <div className="sp-cards" style={{ ["--cols" as string]: cols ?? items.length }}>{items.map((c) => <InsightCard key={c.title} c={c} />)}</div>;
}

/** Task #448 (developer file 42, 01 §4): on Sector Pulse the callout cards no longer sit open on the page. The page provides "pill": each section's cards become one
 *  "N things to know" button at the right end of its title row (TtkSlot), and Today shows them as a quiet list (QuietList). Without a provider (Sector Rotation, a
 *  group's page, a stock page) the cards stay open as before. */
export const TtkMode = createContext<"open" | "pill">("open");
/** The title row's place for the things-to-know button (and the order: title, Why it matters, Alert, things to know). */
export const TtkSlot = createContext<HTMLElement | null>(null);
const KIND_DOT: Record<Card["kind"], string> = { good: "good", watch: "watch", insight: "info", warning: "bad" };

/** One row per card: a coloured dot, the kind in small capitals, the title in bold and ▸; pressing the row opens the card's text under it. "Open all" with two or more. */
export function QuietList({ items, label = "Things to know" }: { items: Card[]; label?: string }) {
  const kw = useKindWord();
  const [open, setOpen] = useState<Set<number>>(() => new Set());
  if (!items.length) return null;
  const all = open.size === items.length;
  const flip = (i: number) => setOpen((o) => { const n = new Set(o); if (n.has(i)) n.delete(i); else n.add(i); return n; });
  return (
    <div className="sx-ql" role="group" aria-label={label}>
      {items.length > 1 && <div className="sx-ql-top"><button type="button" className="sx-ql-all" onClick={() => setOpen(all ? new Set() : new Set(items.map((_, i) => i)))}>{all ? "Close all" : "Open all"}</button></div>}
      <ul>{items.map((c, i) => (
        <li key={c.title} className={"sx-ql-r sx-k-" + KIND_DOT[c.kind]}>
          <button type="button" className="sx-ql-b" aria-expanded={open.has(i)} onClick={() => flip(i)}>
            <i className="sx-ql-dot" aria-hidden="true" /><span className="sx-ql-k">{kw[c.kind]}</span><b className="sx-ql-t">{tw(c.title).replace("{more}", "")}</b><span className="sx-ql-ar" aria-hidden="true">{open.has(i) ? "▾" : "▸"}</span>
          </button>
          {open.has(i) && <p className="sx-ql-x"><MoreText text={tw(c.text)} more={c.more} /></p>}
        </li>))}</ul>
    </div>
  );
}

/** The things-to-know button: one coloured dot per card and "N things to know"; it opens a small popover with the same list, titled, with a ×. */
export function TtkPill({ items }: { items: Card[] }) {
  const [open, setOpen] = useState(false);
  const btn = useRef<HTMLButtonElement>(null), pop = useRef<HTMLDivElement>(null), id = "sx-ttk-" + useId().replace(/[^a-zA-Z0-9_-]/g, "");
  useEffect(() => {
    if (!open) return;
    const key = (e: KeyboardEvent) => { if (e.key === "Escape") { setOpen(false); btn.current?.focus(); } };
    const away = (e: MouseEvent) => { const t = e.target as Node; if (!btn.current?.contains(t) && !pop.current?.contains(t)) setOpen(false); };
    addEventListener("keydown", key); addEventListener("mousedown", away);
    return () => { removeEventListener("keydown", key); removeEventListener("mousedown", away); };
  }, [open]);
  const word = items.length === 1 ? "One thing to know" : `${items.length} things to know`;
  return (
    <span className="sx-ttk">
      <button type="button" ref={btn} className="sx-ttk-b" aria-expanded={open} aria-controls={id} onClick={() => setOpen((v) => !v)}>
        <span className="sx-ttk-dots" aria-hidden="true">{items.map((c, i) => <i key={i} className={"sx-k-" + KIND_DOT[c.kind]} />)}</span>{items.length === 1 ? "1 thing to know" : `${items.length} things to know`}
      </button>
      {open && <div ref={pop} id={id} className="sx-ttk-pop" role="dialog" aria-label={word}>
        <div className="sx-ttk-h"><b>{word}</b><button type="button" className="sx-x" aria-label="Close" onClick={() => { setOpen(false); btn.current?.focus(); }}>×</button></div>
        <QuietList items={items} label={word} />
      </div>}
    </span>
  );
}

const STATE_ICON: Record<StateKey, ReactNode> = {
  crash: <path d="M3 4l4 8 3-4 4 6M14 14h3v-3" />, bouncing: <path d="M3 13l4-4 3 3 5-6M12 6h3v3" />, rising: <path d="M3 14l5-5 3 3 6-6M13 6h4v4" />,
  losing: <path d="M3 13c3-6 6-8 7-8s4 2 7 8" />, sold_off: <path d="M3 6l5 5 3-3 6 6M13 14h4v-4" />, no_signal: <path d="M3 10h14" />,
};
/** A state's icon alone, as the chip draws it (task #537 T: the State column's chip, whose meaning is its title). */
export const StateIcon = ({ k }: { k: StateKey }) => <svg viewBox="0 0 20 20" width="13" height="13" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">{STATE_ICON[k]}</svg>;
/** A state chip with its small arrow, as the pack draws it; `help` adds the (i) beside it, `more` a line after its meaning (task #537: "What to watch next"). */
export function StateChip({ k, help, more }: { k: StateKey; help?: boolean; more?: string }) {
  return (
    <span className="sp-chipw">
      <span className={"sp-chip sp-st-" + k}><svg viewBox="0 0 20 20" width="13" height="13" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">{STATE_ICON[k]}</svg>{WORD[k]}</span>
      {help && <Tip text={more ? `${STATE_HELP[k]} ${more}` : STATE_HELP[k]} label={`About “${WORD[k]}”`} />}
    </span>
  );
}
/** The Sector Rotation box chip (Ahead and gaining ...). */
export function BoxChip({ corner, help }: { corner: CornerCode | null | undefined; help?: boolean }) {
  if (!corner || corner === "middle") return <span className="sp-nil">No box yet</span>;
  const b = BOX[corner];
  return (
    <span className="sp-chipw">
      <span className={"sp-chip sp-box-" + b.tone}><b aria-hidden="true">{b.arrow}</b>{b.word}</span>
      {help && <Tip text={BOX_HELP[corner]} label={`About “${b.word}”`} />}
    </span>
  );
}
/** Task #448 (developer file 42, 04 §1): the wallet mark, "in your portfolio": a sector, industry, group or stock the member holds shares in (it does not follow the
 *  portfolio / watchlist switch). A 20 px gold circle with the side menu's Portfolio icon, drawn as an inline box right after the name, so a line can never break
 *  between the name's last word and the mark. Mid-sentence (a subtitle or a key line) it is spoken as "The wallet mark". `small`: the 13 px icon in the text's own
 *  colour, before the label of a "My sectors" filter pill. */
export function Wallet({ spoken = false, small = false, title = "In your portfolio" }: { spoken?: boolean; small?: boolean; title?: string }) {
  if (small) return <span className="sp-wal-s" aria-hidden="true" />;
  return <span className="sp-wal" role="img" aria-label={spoken ? "The wallet mark" : title} title={title} />;
}

/** The square swatch of a state (legends, the squares). */
export const Swatch = ({ k }: { k: StateKey }) => <i className="sp-sw" style={{ background: COLOUR[k] }} aria-hidden="true" />;

/** A 6-month line of how many of every 100 stocks were rising, with the half line dashed; `states` shades each day by its state (the full table). */
export function Spark({ values, states, label, w = 170, h = 42, last, mark }: { values: (number | null)[]; states?: (StateKey | null)[]; label: string; w?: number; h?: number; last?: boolean; mark?: number | null }) {
  const n = values.length;
  if (!n || values.every((v) => v == null)) return <span className="sp-nil">No history yet</span>;
  const x = (i: number) => (i / Math.max(1, n - 1)) * (w - 4) + 2, y = (v: number) => h - 2 - (v / 100) * (h - 4);
  const d = values.map((v, i) => (v == null ? "" : `${i && values[i - 1] != null ? "L" : "M"}${x(i).toFixed(1)},${y(v).toFixed(1)}`)).join("");
  const cw = (w - 4) / n, lv = [...values].reverse().find((v) => v != null) as number;
  return (
    <svg className="sp-spark" viewBox={`0 0 ${w} ${h}`} width={w} height={h} role="img" aria-label={`${label}: ${Math.round(lv)} of every 100 rising at the latest close`}>
      {states && states.map((s, i) => s && <rect key={i} x={2 + i * cw} y={0} width={cw + 0.3} height={h} fill={COLOUR[s]} opacity={0.28} />)}
      {!states && <rect x={0} y={y(50)} width={w} height={h - y(50)} className="sp-spark-lo" />}
      <line x1={2} x2={w - 2} y1={y(50)} y2={y(50)} className="sp-spark-half" />
      <path d={d} className="sp-spark-l" fill="none" />
      {last !== false && <circle cx={x(n - 1)} cy={y(lv)} r={2.6} className="sp-spark-dot" />}
      {mark != null && mark >= 0 && mark < n && <path d={`M${x(mark) - 4},${h - 1} L${x(mark)},${h - 8} L${x(mark) + 4},${h - 1} Z`} className="sp-spark-mark" />}
    </svg>
  );
}

/** Task #333 (file 30, fix 3): on the new Sector Pulse each "Why it matters" line is a small button that opens it (details.sx-why), open on a member's first visit
 *  to the page and closed after. The page provides true (first visit) or false; without a provider (Sector Rotation, the industry page) the line stays as it was. */
export const WhyFold = createContext<boolean | null>(null);
/** True on the first visit to `page` in this browser, false after (read once per page load, saved after the first render). */
export function useFirstVisit(page: string): boolean {
  const key = "finlit-seen-" + page;
  const [first] = useState(() => { try { return localStorage.getItem(key) !== "1"; } catch { return false; } });
  useEffect(() => { try { localStorage.setItem(key, "1"); } catch { /* private window: the line opens each time */ } }, [key]);
  return first;
}
export function Why({ children }: { children: ReactNode }) {
  const fold = useContext(WhyFold);
  if (fold == null) return <p className="sp-why"><b>Why it matters</b> {children}</p>;
  return <details className="sx-why" open={fold}><summary>Why it matters</summary><p>{children}</p></details>;
}

/** A pack section: the white rounded panel, the serif title with its (i), the line under it, and Hide / Show when `hide` names it. */
/** Task #542 (R4): a section title with its i: the title stays one piece of text, and .sp-h2-end glues the i to its last word (a word joiner drawn by the
 *  sheet, sectors-pack.css, so the text stays the title's), so the i sits 6 px after the title's last word on every width and never drops to a line of its own. */
export function TitleI({ title, i }: { title: string; i?: ReactNode }) {
  if (!i) return <>{title}</>;
  return <>{title}<span className="sp-h2-end">{i}</span></>;
}

export function Section({ id, title, help, how, sub, why, hide, right, info, follow, bar, children }: { id: string; title: string; help?: string; how?: string; sub?: ReactNode; why?: ReactNode; hide?: boolean; right?: ReactNode;
  /** task #537 (B11): a toolbar row in the header, under the title row (Your sectors: Sectors of, Count by) */ bar?: ReactNode;
  /** task #537 (S1): a second section in the same view (spx-follow: a smaller header, no step number) */ follow?: boolean;
  /** task #391: the page's own i button in place of this plain i (All my investments) */ info?: ReactNode; children: ReactNode }) {
  const fold = useContext(WhyFold), mode = useContext(TtkMode);
  const [slot, setSlot] = useState<HTMLElement | null>(null);
  const [whyOpen, setWhyOpen] = useState(!!fold);
  // task #448 (01 §5): on Sector Pulse "Why it matters" is a small outlined button at the right end of the title row (title, Why it matters, Alert, things to know);
  // its text opens below the title
  const tools = mode === "pill";
  const body = (
    <section className={"sp-sec" + (follow ? " spx-follow" : "")} aria-labelledby={id}>
      <SecH id={id} title={<TitleI title={title} i={info ?? (help && <Tip text={help} how={how} label={`About “${title}”`} />)} />} sub={sub && <p className="sp-sub">{sub}</p>}
        tools={tools ? <div className="sx-tools">{why && <button type="button" className="sx-whyb" aria-expanded={whyOpen} aria-controls={id + "-why"} onClick={() => setWhyOpen(!whyOpen)}>Why it matters {whyOpen ? "▴" : "▾"}</button>}{right}<span className="sx-ttk-slot" ref={setSlot} /></div> : right} after={bar} />
      {why && (tools ? whyOpen && <p className="sx-why-x" id={id + "-why"}>{why}</p> : <Why>{why}</Why>)}
      <TtkSlot.Provider value={slot}>{children}</TtkSlot.Provider>
    </section>
  );
  return hide ? <Hideable id={"pack." + id} title={title} sub={typeof sub === "string" ? sub : undefined}>{body}</Hideable> : body;
}

/** Task #192 (T5): the industries inside a too-small sector group, and the line that accounts for all of NSE's industries, from GET /api/taxonomy. */
export function useAccount(b: Pick<Board, "rows" | "too_few_stocks">) {
  const t = useTaxonomyIndex();
  return t.data ? accountFor(b, t.data.industries) : null;
}
/** "Sector group: Engineering Services, Transport Infrastructure and Public Services (no listed company)". */
export function InsideLine({ list }: { list: { industry: string; companies: number | null }[] | undefined }) {
  if (!list?.length) return null;
  const names = list.map((x) => x.industry + (x.companies === 0 ? " (no listed company)" : ""));
  return <small className="sp-inside">Sector group of {names.length > 1 ? `${names.slice(0, -1).join(", ")} and ${names[names.length - 1]}` : names[0]}</small>;
}

/** A card text with the token {more} where a cut list goes on: "+N more ▾" opens the rest in place, "show fewer ▴" closes it (task #192, SECTOR-PAGES.md 6). */
export function MoreText({ text, more }: { text: string; more?: string[] }) {
  const [open, setOpen] = useState(false), pill = useContext(TtkMode) === "pill";
  if (!text.includes("{more}")) return <>{text}</>;
  const [a, b] = text.split("{more}");
  if (!more?.length) return <>{a.replace(/[, ]+$/, "")}{b}</>;
  return <>{a}{open && <>{more.join(", ")} </>}<button type="button" className="sp-more-in" aria-expanded={open} onClick={() => setOpen(!open)}>{open ? "show fewer ▴" : pill ? `and ${more.length} more ▸` : `+${more.length} more ▾`}</button>{b}</>;
}

/** "Show all N ▾" under a list that starts short (task #192, SECTOR-PAGES.md 5): the first `first` rows, the rest one click away. */
export function useShowAll<T>(rows: T[], first: number): { shown: T[]; button: ReactNode } {
  const [all, setAll] = useState(false);
  return {
    shown: all ? rows : rows.slice(0, first),
    button: rows.length > first ? <button type="button" className="sp-showall" aria-expanded={all} onClick={() => setAll(!all)}>{all ? "Show fewer ▴" : `Show all ${rows.length} ▾`}</button> : null,
  };
}

/** A table that scrolls sideways on a narrow screen, with no extra buttons (the pack's tables have none); keyboard users can scroll it once it has the focus. */
export function Scroll({ label, children }: { label: string; children: ReactNode }) {
  return <div className="sp-scroll" role="region" aria-label={label} tabIndex={0}>{children}</div>;
}
