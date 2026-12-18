// "Ready-made screens" on the Basic and Advanced stock screeners.
// Task #243 (screeners update pack v4, 18 Nov 2026), section R, replaces the strip of task #64 (N-38):
//   R1 one header row: "Ready-made screens", one short line (hidden on a phone) and "Updated after the {day} close";
//   R2 every tab in view, wrapping, in two groups: FEATURED (Top rated · Momentum · Growth · Themes, and on Advanced Sectors) in a gold pill, each a light-gold
//      tab with a gold crown that glows and has a light pass over it (still with reduced motion), the selected one filled gold; then MORE (Prism views on
//      Advanced · Setups · Chart patterns · Top gainers · Value and income · Safety · Ownership), the selected one gold-tinted;
//   R3 compact cards (about 58 px): the name and one line of figures (the API's listText where there is one, else "N match · +N joined") with → on the right;
//      cards in a featured group are tinted gold; a Top 10 screen has a crown, a TOP 10 tag and a gold rule; the open screen's card has a gold rule and ●;
//   R4 a tab shows every one of its cards. No "First 3", no "Start here", no star, no gold card fill.
// Task #504 (developer file 45, S5 / S9 / S11 / S13 / S16 / S18): every category in even rows that reach both edges (columns = ceil(n / ceil(n / fit)),
//   worked out from the box width), cards in even rows too (minimum 236 px), 54 px cards (the name, then the count line), the "Top 10" tag with its crown at the
//   start of the count line and NEW at its end; the "Updated after the {day} close" pill goes (the page's status line says that close once); up to 760 px the
//   category row scrolls sideways and the cards become one sideways row; featured tabs not picked are framed in gold instead of filled yellow (styles/rms45.css).
// Task #542 (premium pass 5.4.2, items 9, 42 and 46, R3 and R7): no crown on the featured tabs and no count line on the cards (no "Top 10" tag, crown or
//   "N pass"); the card is the name, centred in one row, and →; the featured cards carry the featured tabs' gold ring and a gold arrow (styles/rms45.css).
// Task #555 (advanced-screener v6, A1 and A2): the page opens with no group lit and no cards row; one click on a group opens its first list at once (the
//   first card that is not "None tonight") and lights its cards one after another, with a line that says how many lists the group has; each card says
//   what a click does ("Open list", "● Showing", "None tonight"). A ?preset= link lights its group and card with no light-up. B1: a NEW tag on a new
//   list's card, and the broad market line above the Sectors and Momentum cards.
// Every figure comes from the stored lists the preset API serves; a card without a stored list says why. Describes the lists; never advises.
import { useEffect, useLayoutEffect, useRef, useState, useSyncExternalStore, type CSSProperties, type RefObject } from "react";
import { nf, MINUS, dateFormat } from "../../../lib/format";
import { PLAN_OF, type MarketLine, type Preset, type PresetGroup } from "../../../lib/presets";
import { useUI } from "../../../lib/ui";
import { gateTag, partOf } from "../../../lib/planNames";
import type { PresetRoute } from "./usePresetRoute";
import { Icon } from "../../../lib/icons";
import "../../../styles/presets.css";
import "../../../styles/readyScreens.css";
import "../../../styles/rms45.css";
import "../../../styles/screener555.css";
import "../../../styles/adv659.css";
import { GroupLine } from "../../../p1/track/GroupLine";

// task #542 R3: no crown on the ready-made screens (the shining crown on the featured lists, their top 10 rows and their titles is gone)

/** The featured groups (pack R2): the most used, first and crowned. Sectors is Advanced only and arrives with its screens. */
export const FEATURED = ["top-rated", "trend", "combined", "sectors", "growth", "themes"];   // task #659: All-rounders (combined) is featured, third
export const isFeatured = (g: { id: string; featured?: boolean }) => g.featured ?? FEATURED.includes(g.id);

/** Each group's icon (the featured groups have none: their gold frame marks them). Keyed by the group's id and its name, so a renamed id keeps its icon. */
/** Task #626: each group's icon from the shared set (lib/icons); the size snaps to the set's 16 / 20 / 24. */
const GI: Record<string, string> = {
  "prism views": "prism",
  setups: "growth",
  "new highs": "growth",
  "chart patterns": "bars",
  "value and income": "coins",
  safety: "quality",
  ownership: "users",
  "top gainers": "arrowUpRight",
};
export function GroupIcon({ group, size = 15 }: { group: PresetGroup; size?: number }) {
  const name = GI[group.name.trim().toLowerCase()];
  if (!name) return null;
  return <Icon name={name} size={size} className="rms-gic" />;
}

/** "12 Nov" from "2026-11-12". */
export function closeDay(iso: string | null | undefined): string | null {
  if (!iso) return null;
  const d = new Date(`${iso.slice(0, 10)}T00:00:00Z`);
  return Number.isNaN(d.getTime()) ? null : dateFormat({ day: "numeric", month: "short", timeZone: "UTC" }).format(d);
}

/** The figure beside a company on a list: the score as a whole number; for Setups the distance from the 52-week high ("at high" or "−2.4%"); for Top gainers
 *  the change since it joined ("+4.8%"). `up` marks the green chip. A missing figure is a dash with its reason. */
export function figureText(figure: string | undefined, v: number | null): { t: string; up: boolean; why?: string } {
  if (v == null) return { t: "—", up: false, why: "Not available for this company on the latest close" };
  if (figure === "From 52-week high") { const off = Math.abs(v); return off < 0.05 ? { t: "at high", up: true } : { t: `${MINUS}${nf(off, 1)}%`, up: false }; }
  if (figure === "Since it joined") return { t: `${v > 0 ? "+" : v < 0 ? MINUS : ""}${nf(Math.abs(v), 1)}%`, up: v > 0 };
  return { t: nf(v, 0), up: false };
}

/** A Top 10 screen: the API names it so ("Top 10 of 40 that pass"), or flags it. */
export const isTop10 = (p: Preset) => !!p.top10 || (/^Top \d+ of /.test(p.listText ?? "") || /[Tt]he top \d+ first/.test(p.listText ?? ""));

/** S5: how many to a row so the rows come out even and the last one never leaves a gap: ceil(n / ceil(n / fit)), where fit is how many items of the
 *  minimum width fit in the box (12 tabs: 6 + 6 at 1,100 px, 4 + 4 + 4 at 860 px; 2 cards halves, 3 thirds, 6 three and three, 12 four a row). */
export function balancedCols(n: number, boxWidth: number, minWidth: number, gap: number): number {
  if (n <= 0) return 1;
  const fit = Math.max(1, Math.floor((boxWidth + gap) / (minWidth + gap)));
  return Math.ceil(n / Math.ceil(n / fit));
}
/** S5 / S11 (A5): up to this width the category row scrolls sideways and the cards are one sideways row. */
export const PHONE_MAX = 760;
const TAB_GAP = 6;
/** Task #659 (A4): cards fill the row. Up to 6 lists: one row of that many; more: even rows (7 is 4 + 3, 12 is 6 + 6). Below 1200 px at most 4 a row,
 *  below 900 px at most 3. The last row's cards stretch, so every row ends at the right edge (styles/adv659.css). */
export function cardCols(n: number, width: number): number {
  if (n <= 0) return 1;
  const max = width < 900 ? 3 : width < 1200 ? 4 : 6;
  return n <= max ? n : Math.ceil(n / Math.ceil(n / max));
}
type Layout = { phone: boolean; tabCols: number | null; cardCols: number | null; ovf: boolean };
/** The even rows, kept up to date as the box changes width or another category is shown. The widest tab is measured at its natural width. */
function useBalanced(tabs: RefObject<HTMLDivElement | null>, cards: RefObject<HTMLDivElement | null>, key: string): Layout {
  const [l, setL] = useState<Layout>({ phone: false, tabCols: null, cardCols: null, ovf: false });
  useLayoutEffect(() => {
    const t = tabs.current; if (!t) return;
    const run = () => {
      const phone = typeof window !== "undefined" && window.innerWidth <= PHONE_MAX, c = cards.current;
      if (phone) { setL((o) => (o.phone && o.tabCols == null ? o : { ...o, phone, tabCols: null, cardCols: null })); return; }
      const had = t.classList.contains("is-bal"); t.classList.remove("is-bal");       // the widest tab at its natural width
      const items = [...t.children].filter((e) => (e as HTMLElement).offsetParent !== null || e.getBoundingClientRect().width > 0);
      const tabMin = Math.max(0, ...items.map((e) => Math.ceil(e.getBoundingClientRect().width)));
      if (had) t.classList.add("is-bal");
      const w = t.clientWidth, nCards = c ? c.children.length : 0;
      setL({ phone, ovf: false, tabCols: w > 0 && tabMin > 0 ? balancedCols(items.length, w, tabMin, TAB_GAP) : null, cardCols: nCards ? cardCols(nCards, window.innerWidth) : null });
    };
    run();
    if (typeof ResizeObserver === "undefined") return;
    const ro = new ResizeObserver(run); ro.observe(t.parentElement ?? t); return () => ro.disconnect();
  }, [tabs, cards, key]);
  // on a phone the row scrolls sideways: fade its right edge while more tabs are out of view (measured once the sideways layout is on)
  useLayoutEffect(() => {
    const t = tabs.current; if (!t || !l.phone) return;
    const ovf = () => { const v = t.scrollWidth > t.clientWidth + 1 && t.scrollLeft < t.scrollWidth - t.clientWidth - 1; setL((o) => (o.ovf === v ? o : { ...o, ovf: v })); };
    ovf(); t.addEventListener("scroll", ovf, { passive: true }); return () => t.removeEventListener("scroll", ovf);
  }, [tabs, l.phone, key]);
  return l;
}

/** One card: the name, then a pill that says what a click does (task #555, A2): "Open list →", "● Showing" on the open list, "None tonight" on an empty
 *  one (task #542 took the count line, the "Top 10" tag, the crown and "N pass" off the card). The card's title still carries the screen's own text. A card
 *  that cannot show a list says why to a screen reader and in its title ("Coming soon", "Part of Gold", "Built after the close", "None tonight"); it is
 *  greyed (not built, empty) or shows a lock in place of the pill (outside the member's plan). The card keeps aria-pressed; the pill is aria-hidden. */
export function Card({ p, group, on, planName, onPick, i = 0 }: { p: Preset; group: PresetGroup; on: boolean; planName: string; onPick: () => void; /** its place, for the light-up's delay */ i?: number }) {
  // task #659 (A5): the card is the title, then one line: "NN pass" and what a click does; an All-rounders card is numbered ("1. Quality momentum")
  const num: number | null = null;       // task #659 (fault 33): no card is numbered (All-rounders had 1 to 4 on four of its cards only)
  const pass = typeof p.count === "number" && p.count > 0 && !p.locked && p.status !== "blocked" ? `${nf(p.count, 0)} pass` : null;
  const blocked = p.status === "blocked", feat = isFeatured(group), empty = p.count === 0 && !blocked && !p.locked;
  const state = blocked ? "Coming soon" : p.locked ? `Part of ${planName}` : p.count == null ? "Built after the close" : p.count === 0 ? "None tonight" : null;
  return (
    <button type="button" className={"rms-card" + (empty ? " is-empty" : "") + (feat ? " is-feat" : "") + (on ? " is-on" : "") + (blocked ? " is-blocked" : "")}
      aria-pressed={blocked ? undefined : on} aria-disabled={blocked || undefined} title={blocked ? p.blockedReason || "Coming soon" : state && !empty ? `${state}. ${p.cardText}` : p.cardText} onClick={onPick}
      style={{ "--i": i } as CSSProperties}>
      <span className="rms-t">{num != null && `${num}. `}{p.name}{p.isNew && <span className="rms-new">New</span>}</span>
      {state && !empty && <span className="sr">{state}</span>}
      <span className="fl-cline">{pass && <span className="fl-pass">{pass}</span>}
      {p.locked && !blocked ? <Icon name="lock" className="rms-go rms-lock" />
        : <span className={"rms-go fl-cta" + (blocked ? " is-off" : "")} aria-hidden={empty ? undefined : true}><span className="fl-cta-o">{blocked ? "Coming soon" : empty ? "None tonight" : "Open list"}</span><span className="fl-cta-s">Showing</span><span className="fl-cta-a">→</span></span>}</span>
    </button>);
}

/** Task #659 (fault 65): on a phone the sideways rows slide so the open group and the open card are in view (their rows only: the page does not move). */
function slide(row: HTMLElement | null, sel: string) {
  const el = row?.querySelector<HTMLElement>(sel);
  if (!row || !el || row.scrollWidth <= row.clientWidth) return;
  const to = el.offsetLeft - row.offsetLeft - (row.clientWidth - el.offsetWidth) / 2;
  row.scrollLeft = Math.max(0, Math.min(to, row.scrollWidth - row.clientWidth));
}
export function useSlideTo(tabs: RefObject<HTMLDivElement | null>, cards: RefObject<HTMLDivElement | null>, phone: boolean, key: string) {
  useLayoutEffect(() => { if (!phone) return; slide(tabs.current, ".rms-tab.is-on"); slide(cards.current, ".rms-card.is-on"); }, [tabs, cards, phone, key]);
}

/** Task #555 (A1): the list a click on a group opens: its first card that has companies tonight and that the member can open. */
export const firstList = (g: PresetGroup): Preset | null => g.presets.find((p) => p.status !== "blocked" && !p.locked && p.count !== 0) ?? null;

/** Task #555 (A2): the light-up after a group click, kept outside the strip: opening the first list swaps the page (the main table for the list's page),
 *  which mounts the strip again. `n` restarts the animation on every group click; `opened` is whether that click opened a list. */
type Invite = { group: string; n: number; opened: boolean } | null;
let invite: Invite = null;
const inviteSubs = new Set<() => void>();
export const setInvite = (v: Invite) => { invite = v; inviteSubs.forEach((f) => f()); };
const useInvite = () => useSyncExternalStore((f) => { inviteSubs.add(f); return () => { inviteSubs.delete(f); }; }, () => invite, () => null);

/** B1 (sector-screen/broad_market_line.json): the line above the Sectors and Momentum cards. It reads the whole market, not one list. */
/** Task #659 (A3): All-rounders, Momentum, Sectors and Themes carry the market line after the group hint. */
export const MARKET_GROUPS = ["combined", "trend", "sectors", "themes"];
export function marketText(m: MarketLine): { strong: boolean; text: string; second: string } {
  const v = m.median63, value = `${v > 0 ? "+" : v < 0 ? MINUS : ""}${nf(Math.abs(v), 1)}%`, strong = typeof m.strong === "boolean" ? m.strong : v > m.line;   // the server's rule (median above the line), worked out once
  return { strong, text: `Broad market: ${strong ? "strong" : "weak"} · The middle stock is ${value} over 3 months (reads strong above +${nf(m.line, 0)}%)`,
    second: "How the typical NSE stock is doing, beside the index. The lists below read each industry and company; this line reads the whole market." };
}

/** Task #621 (pack 01): `oneLine` (switch p1_track, passed by the Advanced stock screener) puts each group's hint, its intro and the broad market
 *  line on one line, the longer words in an (i); without it the strip is exactly as before. */
/** Task #659: the hint and market line are always on one line now (the A3 look), so `oneLine` no longer changes the strip; it is kept for callers. */
export function ScreensStrip({ route }: { route: PresetRoute; oneLine?: boolean }) {
  const { upgrade } = useUI();
  const [picked, setPicked] = useState<string | null>(null);
  const inv = useInvite();
  const plan = PLAN_OF[route.tab], planLabel = gateTag(plan);
  const groups = route.groups;
  const activeGroup = groups.find((g) => g.presets.some((p) => p.id === route.id))?.id ?? null;
  // A1: with no list open and no group picked, no group is lit and the cards row is hidden (Top rated used to be lit while the table showed every company)
  const shown = groups.find((g) => g.id === (picked ?? activeGroup)) ?? null;
  const lit = !!inv && !!shown && inv.group === shown.id;
  // A1: Clear screen and Back to no list return to the first load: no group lit, no light-up. A list opened from elsewhere (Back to an earlier list)
  // lights its own group.
  useEffect(() => { if (!route.id) { if (invite) setInvite(null); setPicked(null); } else setPicked((g) => (g && groups.find((x) => x.id === g)?.presets.some((p) => p.id === route.id) ? g : null)); }, [route.id]);   // eslint-disable-line react-hooks/exhaustive-deps
  const pick = (p: Preset) => {
    if (p.status === "blocked") return;
    if (p.locked) { upgrade(plan, `Prebuilt screens on this page are part of ${partOf(plan)}.`); return; }
    setInvite(null);                                     // A1/A2: picking a card ends the light-up
    route.choose(p.id);
  };
  // A1: one click on a group lights it, opens its first list at once and lights its cards
  const pickGroup = (g: PresetGroup) => {
    setPicked(g.id);
    const first = firstList(g);
    setInvite({ group: g.id, n: (invite?.n ?? 0) + 1, opened: !!first });
    if (first && first.id !== route.id) route.choose(first.id);
  };
  const tabsRef = useRef<HTMLDivElement>(null), cardsRef = useRef<HTMLDivElement>(null);
  // S9: the close the lists were built on is said once, in the page's status line, not again in a pill here
  const head = (
    <div className="rms-hd">
      <div><h2>Ready-made screens</h2><p>{shown ? "Lists FinLit builds after every close." : "Lists FinLit builds after every close. Pick a group and its first list opens below."}</p></div>
    </div>);
  const shownId = shown?.id ?? "";
  const lay = useBalanced(tabsRef, cardsRef, `${groups.length}:${shownId}`);
  useSlideTo(tabsRef, cardsRef, lay.phone, `${shownId}:${route.id ?? ""}`);
  if (route.list.isError) return <section className="card rms" aria-label="Ready-made screens">{head}<p className="psx-note" role="status">Ready-made screens are unavailable right now. Please try again in a minute.</p></section>;
  if (!groups.length) return route.list.isLoading ? <section className="card rms" aria-label="Ready-made screens">{head}<p className="psx-note" role="status">Loading ready-made screens…</p></section> : null;
  const tab = (g: PresetGroup) => {
    const sel = shown?.id === g.id;
    return <button key={g.id} type="button" role="tab" id={`rms-gt-${g.id}`} aria-selected={sel} aria-controls={sel ? "rms-panel" : undefined}
      className={"rms-tab fl-tab1" + (sel ? " is-on" : "") + (g.id === activeGroup ? " has-open" : "")} onClick={() => pickGroup(g)}>
      {g.name} <b>{g.presets.length}</b>{/* task #542 item 17: the server says (14 days from the day added), no fallback for ever */}{g.isNew && <span className="rms-newtab">New</span>}</button>;
  };
  const ordered = groups;   // task #659 (A1): the server's order (lib/presets GROUP_ORDER): Top rated, Momentum, All-rounders, Sectors, Growth, Themes, then the rest
  const market = route.list.data?.market ?? null, n = shown?.presets.length ?? 0;
  return (
    <section className={"card rms" + (shown ? "" : " fl-none") + (lit ? " fl-invite" : "")} aria-label="Ready-made screens">
      {head}
      {/* task #325 (file 25, section 1 row 9): one row of the twelve groups, the featured first with their crowns; the "Featured / More" labels are gone */}
      <div ref={tabsRef} className={"rms-tabs rms-tabs1" + (lay.phone ? " is-scroll" + (lay.ovf ? " is-ovf" : "") : " is-bal")} role="tablist" aria-label="Screen groups"
        style={lay.tabCols ? ({ "--cols": lay.tabCols } as CSSProperties) : undefined}>{ordered.map(tab)}</div>
      {/* task #659 (A3): the hint line above the cards whenever a group shows its cards, then the market line on the same row (All-rounders, Momentum,
          Sectors, Themes); the group's intro is in its (i) */}
      {shown && <GroupLine group={shown} n={n} open={shown.presets.find((p) => p.id === route.id)?.name ?? null} hint={(lit && inv.opened) || activeGroup === shown.id} market={market && MARKET_GROUPS.includes(shown.id) ? market : null} />}
      {shown && <div key={lit ? `lit-${inv.n}` : "rest"} ref={cardsRef} id="rms-panel" role="tabpanel" aria-labelledby={`rms-gt-${shown.id}`} className={"rms-cards" + (lay.phone ? "" : " is-bal") + (lit ? " fl-lit" : "")}
        style={lay.cardCols ? ({ "--cols": lay.cardCols } as CSSProperties) : undefined}>
        {shown.presets.map((p, i) => <Card key={p.id} p={p} group={shown} on={route.id === p.id} planName={planLabel} onPick={() => pick(p)} i={i} />)}
      </div>}
    </section>);
}
